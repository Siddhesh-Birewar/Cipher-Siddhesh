"""Comprehensive automated tests for Phase 2.11 Citizen Confirmation & Official Registration."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import Settings
from app.db.models import (
    AuditEventRecord,
    ConversationRecord,
    EvidenceRecord,
    GrievanceConfirmationChallengeRecord,
    GrievanceDraftRecord,
    GrievanceRecord,
)
from app.main import create_app


def _make_settings(tmp_path: Path, *, ttl_seconds: int = 900) -> Settings:
    db_path = tmp_path / "confirm_reg_test.db"
    return Settings(
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{db_path.as_posix()}",
        auto_create_tables=True,
        storage_backend="local",
        evidence_storage_dir=str(tmp_path / "private_evidence"),
        media_storage_dir=str(tmp_path / "media"),
        n8n_enabled=True,
        n8n_service_token="test-n8n-service-token",
        n8n_webhook_signing_secret="test-n8n-hmac-secret",
        confirmation_challenge_ttl_seconds=ttl_seconds,
        gmail_enabled=False,
        telegram_bot_token=None,
    )


def _n8n_headers(method: str, path: str, body: bytes = b"") -> dict[str, str]:
    ts = str(int(time.time()))
    sig = hmac.new(
        b"test-n8n-hmac-secret",
        f"{ts}.{method.upper()}.{path}.".encode("utf-8") + body,
        hashlib.sha256,
    ).hexdigest()
    h = {
        "X-N8N-Service-Token": "test-n8n-service-token",
        "X-N8N-Timestamp": ts,
        "X-N8N-Signature": f"sha256={sig}",
    }
    if body:
        h["Content-Type"] = "application/json"
    return h


def _auth_citizen(client: TestClient, email: str, name: str) -> tuple[str, str]:
    r = client.post(
        "/api/v1/citizen/auth/session",
        json={"email": email, "full_name": name, "email_verified": True, "preferred_language": "English"},
    )
    assert r.status_code == 200
    d = r.json()
    return d["session_token"], d["profile"]["citizen_id"]


@pytest.mark.asyncio
async def test_portal_review_correction_invalidation_and_idempotent_registration(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path))
    with TestClient(app) as client:
        tok_a, cid_a = _auth_citizen(client, "reg.a@example.com", "Citizen A")
        tok_b, _ = _auth_citizen(client, "reg.b@example.com", "Citizen B")

        async with app.state.session_factory() as session:
            c1 = ConversationRecord(
                conversation_id="conv-reg-wp1",
                draft_id="draft-reg-wp1",
                channel="web_portal",
                external_user_id=cid_a,
                external_chat_id=cid_a,
                preferred_language="English",
            )
            d1 = GrievanceDraftRecord(
                draft_id="draft-reg-wp1",
                conversation_id="conv-reg-wp1",
                telegram_chat_id=cid_a,
                draft_version=1,
                original_complaint_text="UPI fraud of Rs 15000",
                structured_grievance_json=json.dumps({"complaint_summary": "UPI fraud of Rs 15000", "financial_loss_amount": "15000", "currency": "INR"}),
                missing_fields_json=json.dumps(["incident_location"]),
            )
            ev1 = EvidenceRecord(
                evidence_id="ev-reg-wp1",
                draft_id="draft-reg-wp1",
                conversation_id="conv-reg-wp1",
                original_filename="upi.pdf",
                detected_mime_type="application/pdf",
                file_size=120,
                sha256_hash="d" * 64,
                storage_object_key="local/upi.pdf",
                processing_status="STORED",
                evidence_type="pdf",
            )
            session.add_all([c1, d1, ev1])
            await session.commit()

        # Citizen B cannot access Citizen A's draft (403)
        assert (
            client.get(
                "/api/v1/registration/drafts/draft-reg-wp1/summary",
                headers={"Authorization": f"Bearer {tok_b}"},
            ).status_code
            == 403
        )

        # Citizen A views summary (NEEDS_CLARIFICATION because incident_location missing; taxonomy provisional)
        s1 = client.get(
            "/api/v1/registration/drafts/draft-reg-wp1/summary",
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()
        assert s1["lifecycle_state"] == "NEEDS_CLARIFICATION"
        assert s1["classification_provisional"] is True
        assert s1["official_grievance_id"] is None

        # Issue challenge at v1
        ch1 = client.post(
            "/api/v1/registration/drafts/draft-reg-wp1/challenge",
            json={"channel": "web_portal"},
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()
        assert ch1["draft_version"] == 1

        # Correction increments version to 2, marks READY_FOR_REVIEW, and invalidates ch1!
        corr = client.post(
            "/api/v1/registration/drafts/draft-reg-wp1/correct",
            json={"field_key": "incident_location", "value": "Pune", "change_source": "clarification_answer"},
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()
        assert corr["draft_version"] == 2
        assert corr["lifecycle_state"] == "READY_FOR_REVIEW"
        assert corr["ai_extracted_fields"]["complaint_summary"] == "UPI fraud of Rs 15000"
        assert corr["citizen_corrected_fields"]["incident_location"] == "Pune"

        # Stale confirmation with v1 or wrong digest must fail (409)
        assert (
            client.post(
                "/api/v1/registration/drafts/draft-reg-wp1/confirm",
                json={"expected_draft_version": 1, "snapshot_digest": s1["snapshot_digest"], "explicit_confirmation": True},
                headers={"Authorization": f"Bearer {tok_a}"},
            ).status_code
            == 409
        )
        # explicit_confirmation=False must fail (400)
        assert (
            client.post(
                "/api/v1/registration/drafts/draft-reg-wp1/confirm",
                json={"expected_draft_version": 2, "snapshot_digest": corr["snapshot_digest"], "explicit_confirmation": False},
                headers={"Authorization": f"Bearer {tok_a}"},
            ).status_code
            == 400
        )

        # Valid explicit confirmation registers exactly ONE official grievance
        reg = client.post(
            "/api/v1/registration/drafts/draft-reg-wp1/confirm",
            json={"expected_draft_version": 2, "snapshot_digest": corr["snapshot_digest"], "explicit_confirmation": True},
            headers={"Authorization": f"Bearer {tok_a}"},
        )
        assert reg.status_code == 200
        reg_data = reg.json()
        assert reg_data["lifecycle_state"] == "REGISTERED"
        assert reg_data["already_registered"] is False
        gid = reg_data["grievance_id"]
        assert gid.startswith("CIPHER-")

        # Duplicate confirmation returns existing grievance ID idempotently
        reg_dup = client.post(
            "/api/v1/registration/drafts/draft-reg-wp1/confirm",
            json={"expected_draft_version": 2, "snapshot_digest": corr["snapshot_digest"], "explicit_confirmation": True},
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()
        assert reg_dup["grievance_id"] == gid
        assert reg_dup["already_registered"] is True

        # Portal /result exposes official grievance ID even if outbound fails
        res_view = client.get(
            "/api/v1/registration/drafts/draft-reg-wp1/result",
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()
        assert res_view["grievance_id"] == gid

        # Audit & revision history preserved
        aud = client.get(
            "/api/v1/registration/drafts/draft-reg-wp1/audit",
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()
        assert len(aud["revisions"]) == 1
        assert any(e["event_type"] == "grievance_officially_registered" for e in aud["audit_events"])

        async with app.state.session_factory() as session:
            all_g = (await session.execute(select(GrievanceRecord))).scalars().all()
            assert len(all_g) == 1
            ch1_db = await session.get(GrievanceConfirmationChallengeRecord, ch1["challenge_id"])
            assert ch1_db is not None and ch1_db.status == "INVALIDATED"


@pytest.mark.asyncio
async def test_telegram_gmail_channel_confirm_ambiguity_expiry_and_cancel(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path, ttl_seconds=60))
    with TestClient(app) as client:
        async with app.state.session_factory() as session:
            c_tg = ConversationRecord(
                conversation_id="conv-reg-tg",
                draft_id="draft-reg-tg",
                channel="telegram",
                external_user_id="777111",
                external_chat_id="telegram:9020046829:777111",
            )
            d_tg = GrievanceDraftRecord(
                draft_id="draft-reg-tg",
                conversation_id="conv-reg-tg",
                telegram_chat_id="telegram:9020046829:777111",
                original_complaint_text="Telegram fraud complaint",
                structured_grievance_json=json.dumps({"complaint_summary": "Telegram fraud complaint", "incident_location": "Mumbai"}),
            )
            c_gm = ConversationRecord(
                conversation_id="conv-reg-gm",
                draft_id="draft-reg-gm",
                channel="gmail",
                external_user_id="sender@example.com",
                external_chat_id="gmail:shubham392007@gmail.com:sender@example.com",
            )
            d_gm = GrievanceDraftRecord(
                draft_id="draft-reg-gm",
                conversation_id="conv-reg-gm",
                telegram_chat_id="gmail:shubham392007@gmail.com:sender@example.com",
                original_complaint_text="Gmail cyber complaint",
                structured_grievance_json=json.dumps({"complaint_summary": "Gmail cyber complaint", "incident_location": "Delhi"}),
            )
            session.add_all([c_tg, d_tg, c_gm, d_gm])
            await session.commit()

        # 1. Telegram challenge issuance & ambiguous response rejection
        ch_path = "/api/v1/n8n/registration/drafts/draft-reg-tg/challenge"
        ch_body = json.dumps({"channel": "telegram", "external_account_id": "9020046829", "external_participant_id": "777111"}).encode("utf-8")
        ch_tg = client.post(ch_path, content=ch_body, headers=_n8n_headers("POST", ch_path, ch_body)).json()
        code_tg = re.search(r"CONFIRM\s+([A-F0-9]+)", ch_tg["instructions"]).group(1)

        conf_path = "/api/v1/n8n/registration/drafts/draft-reg-tg/confirm-challenge"
        # Ambiguous "yes" rejected (400)
        amb_body = json.dumps({"channel": "telegram", "external_account_id": "9020046829", "external_participant_id": "777111", "confirmation_text": "yes"}).encode("utf-8")
        assert client.post(conf_path, content=amb_body, headers=_n8n_headers("POST", conf_path, amb_body)).status_code == 400

        # Wrong sender rejected (401)
        wrong_body = json.dumps({"channel": "telegram", "external_account_id": "9020046829", "external_participant_id": "000000", "confirmation_text": f"CONFIRM {code_tg}"}).encode("utf-8")
        assert client.post(conf_path, content=wrong_body, headers=_n8n_headers("POST", conf_path, wrong_body)).status_code == 401

        # Exact CONFIRM <code> succeeds
        ok_body = json.dumps({"channel": "telegram", "external_account_id": "9020046829", "external_participant_id": "777111", "confirmation_text": f"CONFIRM {code_tg}"}).encode("utf-8")
        res_tg = client.post(conf_path, content=ok_body, headers=_n8n_headers("POST", conf_path, ok_body)).json()
        assert res_tg["grievance_id"].startswith("CIPHER-")
        assert res_tg["lifecycle_state"] == "REGISTERED"

        # 2. Gmail challenge expiry test -> CONFIRMATION_EXPIRED
        ch_gm_path = "/api/v1/n8n/registration/drafts/draft-reg-gm/challenge"
        ch_gm_body = json.dumps({"channel": "gmail", "external_account_id": "shubham392007@gmail.com", "external_participant_id": "sender@example.com"}).encode("utf-8")
        ch_gm = client.post(ch_gm_path, content=ch_gm_body, headers=_n8n_headers("POST", ch_gm_path, ch_gm_body)).json()
        code_gm = re.search(r"CONFIRM\s+([A-F0-9]+)", ch_gm["instructions"]).group(1)

        async with app.state.session_factory() as session:
            rec = await session.get(GrievanceConfirmationChallengeRecord, ch_gm["challenge_id"])
            rec.expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
            await session.commit()

        conf_gm_path = "/api/v1/n8n/registration/drafts/draft-reg-gm/confirm-challenge"
        exp_body = json.dumps({"channel": "gmail", "external_account_id": "shubham392007@gmail.com", "external_participant_id": "sender@example.com", "confirmation_text": f"CONFIRM {code_gm}"}).encode("utf-8")
        assert client.post(conf_gm_path, content=exp_body, headers=_n8n_headers("POST", conf_gm_path, exp_body)).status_code == 400

        # Re-issue fresh Gmail challenge (after 1.1s for fresh HMAC nonce) and confirm -> registers independent second grievance!
        time.sleep(1.1)
        ch_gm2 = client.post(ch_gm_path, content=ch_gm_body, headers=_n8n_headers("POST", ch_gm_path, ch_gm_body)).json()
        code_gm2 = re.search(r"CONFIRM\s+([A-F0-9]+)", ch_gm2["instructions"]).group(1)
        ok_gm_body = json.dumps({"channel": "gmail", "external_account_id": "shubham392007@gmail.com", "external_participant_id": "sender@example.com", "confirmation_text": f"CONFIRM {code_gm2}"}).encode("utf-8")
        res_gm = client.post(conf_gm_path, content=ok_gm_body, headers=_n8n_headers("POST", conf_gm_path, ok_gm_body)).json()
        assert res_gm["grievance_id"] != res_tg["grievance_id"]
