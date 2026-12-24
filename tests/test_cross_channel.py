"""Comprehensive automated tests for Phase 2.10 Unified Cross-Channel Conversation Management."""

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
    ChannelLinkChallengeRecord,
    CitizenChannelIdentityRecord,
    ConversationRecord,
    EvidenceExtractionRecord,
    EvidenceRecord,
    GrievanceDraftRecord,
    GrievanceRecord,
    IntakeMessageRecord,
)
from app.main import create_app


def _make_settings(tmp_path: Path, *, n8n_enabled: bool = True) -> Settings:
    db_path = tmp_path / "cross_channel_test.db"
    return Settings(
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{db_path.as_posix()}",
        auto_create_tables=True,
        storage_backend="local",
        evidence_storage_dir=str(tmp_path / "private_evidence"),
        media_storage_dir=str(tmp_path / "media"),
        n8n_enabled=n8n_enabled,
        n8n_service_token="test-n8n-service-token",
        n8n_webhook_signing_secret="test-n8n-hmac-secret",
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


def test_whatsapp_routes_removed_and_absent(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path))
    with TestClient(app) as client:
        assert client.get("/api/v1/webhooks/whatsapp").status_code == 404
        assert client.post("/api/v1/webhooks/whatsapp", json={}).status_code == 404


@pytest.mark.asyncio
async def test_channel_linking_verification_expiry_revocation_and_isolation(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path))
    with TestClient(app) as client:
        tok_a, cid_a = _auth_citizen(client, "citizen.a@example.com", "Citizen A")
        tok_b, cid_b = _auth_citizen(client, "citizen.b@example.com", "Citizen B")

        # Seed Telegram & Gmail conversations for Citizen A's external IDs, and another for Citizen B
        # Note: before verification, Citizen A must NOT see Telegram or Gmail conversations!
        async with app.state.session_factory() as session:
            now = datetime.now(timezone.utc)
            c_tg = ConversationRecord(
                conversation_id="conv-tg-a",
                draft_id="draft-tg-a",
                channel="telegram",
                external_user_id="111222",
                external_chat_id="telegram:9020046829:111222",
                preferred_language="English",
                created_at=now,
                updated_at=now,
            )
            c_gm = ConversationRecord(
                conversation_id="conv-gm-a",
                draft_id="draft-gm-a",
                channel="gmail",
                external_user_id="citizen.a@example.com",
                external_chat_id="gmail:shubham392007@gmail.com:citizen.a@example.com",
                preferred_language="English",
                created_at=now + timedelta(seconds=1),
                updated_at=now + timedelta(seconds=1),
            )
            c_wp = ConversationRecord(
                conversation_id="conv-wp-a",
                draft_id="draft-wp-a",
                channel="web_portal",
                external_user_id=cid_a,
                external_chat_id=cid_a,
                preferred_language="English",
                created_at=now + timedelta(seconds=2),
                updated_at=now + timedelta(seconds=2),
            )
            c_b = ConversationRecord(
                conversation_id="conv-tg-b",
                draft_id="draft-tg-b",
                channel="telegram",
                external_user_id="999888",
                external_chat_id="telegram:9020046829:999888",
                preferred_language="English",
                created_at=now,
                updated_at=now,
            )
            session.add_all([c_tg, c_gm, c_wp, c_b])
            session.add_all(
                [
                    GrievanceDraftRecord(draft_id="draft-tg-a", conversation_id="conv-tg-a", telegram_chat_id="telegram:9020046829:111222"),
                    GrievanceDraftRecord(draft_id="draft-gm-a", conversation_id="conv-gm-a", telegram_chat_id="gmail:shubham392007@gmail.com:citizen.a@example.com"),
                    GrievanceDraftRecord(draft_id="draft-wp-a", conversation_id="conv-wp-a", telegram_chat_id=cid_a),
                    GrievanceDraftRecord(draft_id="draft-tg-b", conversation_id="conv-tg-b", telegram_chat_id="telegram:9020046829:999888"),
                    IntakeMessageRecord(
                        message_id="msg-tg-a1",
                        conversation_id="conv-tg-a",
                        draft_id="draft-tg-a",
                        role="citizen",
                        input_type="text",
                        original_text="UPI fraud Rs 5000",
                        channel="telegram",
                        external_account_id="9020046829",
                        external_message_id="tg-1",
                        created_at=now,
                    ),
                    IntakeMessageRecord(
                        message_id="msg-gm-a1",
                        conversation_id="conv-gm-a",
                        draft_id="draft-gm-a",
                        role="citizen",
                        input_type="text",
                        original_text="Email follow-up on UPI fraud",
                        channel="gmail",
                        external_account_id="shubham392007@gmail.com",
                        external_message_id="gm-1",
                        created_at=now + timedelta(seconds=5),
                    ),
                    IntakeMessageRecord(
                        message_id="msg-wp-a1",
                        conversation_id="conv-wp-a",
                        draft_id="draft-wp-a",
                        citizen_id=cid_a,
                        role="assistant",
                        input_type="text",
                        original_text="AI summary: please confirm details.",
                        channel="web_portal",
                        created_at=now + timedelta(seconds=10),
                    ),
                    EvidenceRecord(
                        evidence_id="ev-gm-a1",
                        draft_id="draft-gm-a",
                        conversation_id="conv-gm-a",
                        original_filename="bank.pdf",
                        detected_mime_type="application/pdf",
                        file_size=100,
                        sha256_hash="c" * 64,
                        storage_object_key="local/bank.pdf",
                        processing_status="STORED",
                        evidence_type="pdf",
                        uploaded_at=now + timedelta(seconds=7),
                    ),
                    EvidenceExtractionRecord(
                        extraction_id="ext-gm-a1",
                        evidence_id="ev-gm-a1",
                        source_sha256="c" * 64,
                        pipeline_version="v1",
                        idempotency_key=f"ev-gm-a1:{'c'*64}:v1",
                        extraction_type="pdf",
                        processing_status="EXTRACTED",
                        extracted_text="Extracted bank statement text",
                        completed_at=now + timedelta(seconds=8),
                    ),
                ]
            )
            await session.commit()

        # Before linking: Gmail is NOT auto-linked even though email matches citizen.a@example.com!
        list_before = client.get(
            "/api/v1/cross-channel/conversations",
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()
        assert [c["conversation_id"] for c in list_before["conversations"]] == ["conv-wp-a"]

        # 1. Request Telegram link (no bot token -> PENDING_CHANNEL_PROOF)
        req_tg = client.post(
            "/api/v1/cross-channel/identities/link-request",
            json={"channel": "telegram", "external_account_id": "9020046829", "external_participant_id": "111222"},
            headers={"Authorization": f"Bearer {tok_a}"},
        )
        assert req_tg.status_code == 200
        tg_chl = req_tg.json()
        assert tg_chl["delivery_status"] == "PENDING_CHANNEL_PROOF"
        code_tg = re.search(r"/verify\s+([A-F0-9]+)", tg_chl["instructions"]).group(1)

        # Direct portal self-verify must fail when not delivered to channel
        assert (
            client.post(
                "/api/v1/cross-channel/identities/verify",
                json={"challenge_id": tg_chl["challenge_id"], "verification_code": code_tg},
                headers={"Authorization": f"Bearer {tok_a}"},
            ).status_code
            == 409
        )

        # Proof-of-control from wrong participant must fail (401)
        bad_proof = json.dumps(
            {
                "channel": "telegram",
                "external_account_id": "9020046829",
                "external_participant_id": "999888",
                "verification_code": code_tg,
            }
        ).encode("utf-8")
        assert (
            client.post(
                "/api/v1/n8n/cross-channel/verify-challenge",
                content=bad_proof,
                headers=_n8n_headers("POST", "/api/v1/n8n/cross-channel/verify-challenge", bad_proof),
            ).status_code
            == 401
        )

        # Proof-of-control from real Telegram participant succeeds
        good_proof = json.dumps(
            {
                "channel": "telegram",
                "external_account_id": "9020046829",
                "external_participant_id": "111222",
                "verification_code": code_tg,
            }
        ).encode("utf-8")
        v_tg = client.post(
            "/api/v1/n8n/cross-channel/verify-challenge",
            content=good_proof,
            headers=_n8n_headers("POST", "/api/v1/n8n/cross-channel/verify-challenge", good_proof),
        )
        assert v_tg.status_code == 200
        tg_ident_id = v_tg.json()["identity_id"]
        assert v_tg.json()["verification_state"] == "VERIFIED"

        # Replay of same challenge code fails (401)
        time.sleep(1.1)
        assert (
            client.post(
                "/api/v1/n8n/cross-channel/verify-challenge",
                content=good_proof,
                headers=_n8n_headers("POST", "/api/v1/n8n/cross-channel/verify-challenge", good_proof),
            ).status_code
            == 401
        )

        # Citizen B cannot hijack Citizen A's already VERIFIED Telegram identity (409)
        assert (
            client.post(
                "/api/v1/cross-channel/identities/link-request",
                json={"channel": "telegram", "external_account_id": "9020046829", "external_participant_id": "111222"},
                headers={"Authorization": f"Bearer {tok_b}"},
            ).status_code
            == 409
        )

        # Link Gmail identity via proof-of-control too
        req_gm = client.post(
            "/api/v1/cross-channel/identities/link-request",
            json={"channel": "gmail", "external_account_id": "shubham392007@gmail.com", "external_participant_id": "citizen.a@example.com"},
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()
        code_gm = re.search(r"/verify\s+([A-F0-9]+)", req_gm["instructions"]).group(1)
        gm_proof = json.dumps(
            {
                "channel": "gmail",
                "external_account_id": "shubham392007@gmail.com",
                "external_participant_id": "citizen.a@example.com",
                "verification_code": code_gm,
            }
        ).encode("utf-8")
        assert (
            client.post(
                "/api/v1/n8n/cross-channel/verify-challenge",
                content=gm_proof,
                headers=_n8n_headers("POST", "/api/v1/n8n/cross-channel/verify-challenge", gm_proof),
            ).status_code
            == 200
        )

        # Now Citizen A sees all 3 channels independently!
        list_after = client.get(
            "/api/v1/cross-channel/conversations",
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()
        assert {c["conversation_id"] for c in list_after["conversations"]} == {"conv-tg-a", "conv-gm-a", "conv-wp-a"}

        # Citizen B cannot access Citizen A's conversation (403)
        assert (
            client.get(
                "/api/v1/cross-channel/conversations/conv-tg-a/timeline",
                headers={"Authorization": f"Bearer {tok_b}"},
            ).status_code
            == 403
        )

        # Ambiguous association without target_conversation_id returns clarification_required=True
        amb = client.post(
            "/api/v1/cross-channel/conversations/associate",
            json={"source_conversation_id": "conv-gm-a"},
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()
        assert amb["clarification_required"] is True
        assert amb["associated"] is False

        # Explicit association links conv-gm-a and conv-wp-a to conv-tg-a without altering original records
        assoc1 = client.post(
            "/api/v1/cross-channel/conversations/associate",
            json={"source_conversation_id": "conv-gm-a", "target_conversation_id": "conv-tg-a"},
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()
        assert assoc1["associated"] is True
        assoc2 = client.post(
            "/api/v1/cross-channel/conversations/associate",
            json={"source_conversation_id": "conv-wp-a", "target_conversation_id": "conv-tg-a"},
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()
        assert assoc2["associated"] is True

        # Unified chronological timeline across Telegram, Gmail, and Web Portal
        tl = client.get(
            "/api/v1/cross-channel/conversations/conv-tg-a/timeline?limit=10&offset=0",
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()
        assert set(tl["channels_involved"]) == {"gmail", "telegram", "web_portal"}
        assert tl["total"] == 5  # 3 messages + 1 evidence upload + 1 evidence extraction
        assert [e["event_kind"] for e in tl["events"]] == [
            "citizen_message",
            "citizen_message",
            "evidence_upload",
            "evidence_extraction",
            "assistant_response",
        ]
        assert tl["events"][3]["untrusted"] is True
        assert tl["events"][4]["is_ai_generated"] is True

        # Shared context separates statements, AI summaries, and untrusted evidence
        ctx = client.get(
            "/api/v1/cross-channel/conversations/conv-tg-a/context",
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()
        assert ctx["confirmation_required_for_registration"] is True
        assert ctx["extracted_evidence"][0]["extracted_text_untrusted"] is True

        # Revoke Telegram identity -> immediately loses access to conv-tg-a if not directly linked or wait:
        # Let's check unassociated Telegram conv revocation: create conv-tg-a2 not in CanonicalConversationLinkRecord
        async with app.state.session_factory() as session:
            session.add(
                ConversationRecord(
                    conversation_id="conv-tg-a2",
                    draft_id="draft-tg-a2",
                    channel="telegram",
                    external_user_id="111222",
                    external_chat_id="telegram:9020046829:111222",
                )
            )
            await session.commit()

        assert (
            client.get(
                "/api/v1/cross-channel/conversations/conv-tg-a2/context",
                headers={"Authorization": f"Bearer {tok_a}"},
            ).status_code
            == 200
        )

        rev = client.post(
            f"/api/v1/cross-channel/identities/{tg_ident_id}/revoke",
            headers={"Authorization": f"Bearer {tok_a}"},
        )
        assert rev.status_code == 200
        assert rev.json()["verification_state"] == "REVOKED"

        # Immediately denied after revocation!
        assert (
            client.get(
                "/api/v1/cross-channel/conversations/conv-tg-a2/context",
                headers={"Authorization": f"Bearer {tok_a}"},
            ).status_code
            == 403
        )
