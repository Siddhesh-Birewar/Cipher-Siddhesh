"""Comprehensive automated tests for Phase 2.9 Centralized Failure Management & Recovery."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import Settings
from app.db.models import (
    AuditEventRecord,
    ConversationRecord,
    EvidenceExtractionRecord,
    EvidenceRecord,
    GrievanceDraftRecord,
    IntakeMessageRecord,
    ProcessingFailureRecord,
    TelegramNotificationRecord,
)
from app.failures.classifier import (
    classify_failure,
    compute_retry_delay_seconds,
    sanitize_diagnostic_message,
    sanitize_safe_context,
)
from app.main import create_app


def _make_settings(
    tmp_path: Path,
    *,
    n8n_enabled: bool = True,
    supabase_url: str | None = "https://example.supabase.co",
    supabase_key: str | None = "sb_publishable_test",
) -> Settings:
    db_path = tmp_path / "failure_mgmt_test.db"
    return Settings(
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{db_path.as_posix()}",
        auto_create_tables=True,
        storage_backend="local",
        evidence_storage_dir=str(tmp_path / "private_evidence"),
        media_storage_dir=str(tmp_path / "media"),
        supabase_url=supabase_url,
        supabase_publishable_key=supabase_key,
        n8n_enabled=n8n_enabled,
        n8n_service_token="test-n8n-service-token",
        n8n_webhook_signing_secret="test-n8n-hmac-secret",
        n8n_hmac_max_skew_seconds=300,
        failure_max_retry_attempts=3,
        failure_retry_delays_seconds="30,120,600",
        failure_max_retry_delay_seconds=1800,
        gmail_enabled=False,
        telegram_bot_token=None,
    )


def _signed_headers(
    method: str,
    path: str,
    body_bytes: bytes = b"",
    *,
    token: str = "test-n8n-service-token",
    secret: str = "test-n8n-hmac-secret",
    ts: int | None = None,
    extra: dict[str, str] | None = None,
) -> dict[str, str]:
    req_ts = str(ts if ts is not None else int(time.time()))
    canonical = f"{req_ts}.{method.upper()}.{path}.".encode("utf-8") + body_bytes
    sig = hmac.new(secret.encode("utf-8"), canonical, hashlib.sha256).hexdigest()
    headers = {
        "X-N8N-Service-Token": token,
        "X-N8N-Timestamp": req_ts,
        "X-N8N-Signature": f"sha256={sig}",
    }
    if body_bytes:
        headers["Content-Type"] = "application/json"
    if extra:
        headers.update(extra)
    return headers


def test_classification_policy_sanitization_and_backoff(tmp_path: Path) -> None:
    cfg = _make_settings(tmp_path)

    # Classification categories
    assert classify_failure(operation_type="sarvam_processing", error_code="TIMEOUT", http_status=503).failure_category == "TRANSIENT"
    assert classify_failure(operation_type="sarvam_processing", error_code="HTTP_429", http_status=429).failure_category == "RATE_LIMIT"
    auth = classify_failure(operation_type="gmail_intake", error_code="OAUTH_REVOKED", http_status=401)
    assert auth.failure_category == "AUTH_CONFIG"
    assert auth.retryable is False
    assert auth.initial_state == "NEEDS_OPERATOR"

    val = classify_failure(operation_type="telegram_intake", error_code="MALFORMED_PAYLOAD", http_status=400)
    assert val.failure_category == "VALIDATION"
    assert val.retryable is False

    ev_perm = classify_failure(operation_type="evidence_extraction", error_code="CORRUPT_PDF")
    assert ev_perm.failure_category == "EVIDENCE_PERMANENT"
    assert ev_perm.retryable is False

    dup = classify_failure(operation_type="telegram_intake", error_code="DUPLICATE", is_duplicate=True)
    assert dup.failure_category == "DUPLICATE_NOOP"
    assert dup.initial_state == "RESOLVED"

    amb = classify_failure(operation_type="outbound_delivery", error_code="ACK_LOST", delivery_ambiguous=True)
    assert amb.failure_category == "OUTBOUND_AMBIGUOUS"
    assert amb.retryable is False
    assert amb.initial_state == "NEEDS_OPERATOR"

    # Backoff & Retry-After cap
    assert compute_retry_delay_seconds(cfg, attempt_number=1) == 30
    assert compute_retry_delay_seconds(cfg, attempt_number=2) == 120
    assert compute_retry_delay_seconds(cfg, attempt_number=3) == 600
    assert compute_retry_delay_seconds(cfg, attempt_number=1, retry_after_seconds=90) == 90
    assert compute_retry_delay_seconds(cfg, attempt_number=1, retry_after_seconds=99999) == 1800

    # Sanitization
    dirty = "Authorization: Bearer secret-tok-12345 failed for citizen user@example.com phone +91 9876543210 sk-abcd1234567890"
    cleaned = sanitize_diagnostic_message(dirty)
    assert "secret-tok-12345" not in cleaned
    assert "user@example.com" not in cleaned
    assert "9876543210" not in cleaned
    assert "sk-abcd1234567890" not in cleaned

    ctx = sanitize_safe_context({"message_id": "msg-1", "raw_citizen_text": "SECRET", "access_token": "tok"})
    assert ctx == {"message_id": "msg-1"}


def test_failure_auth_isolation_and_replay_protection(tmp_path: Path) -> None:
    disabled_app = create_app(_make_settings(tmp_path, n8n_enabled=False))
    with TestClient(disabled_app) as client:
        path = "/api/v1/n8n/failures/summary"
        res = client.get(path, headers=_signed_headers("GET", path))
        assert res.status_code == 403

    enabled_app = create_app(_make_settings(tmp_path, n8n_enabled=True))
    with TestClient(enabled_app) as client:
        path = "/api/v1/n8n/failures/summary"
        # Invalid token
        res = client.get(path, headers=_signed_headers("GET", path, token="wrong"))
        assert res.status_code == 401
        # Expired timestamp
        res = client.get(path, headers=_signed_headers("GET", path, ts=int(time.time()) - 900))
        assert res.status_code == 401
        # Valid signed request, then replay rejection
        headers = _signed_headers("GET", path)
        assert client.get(path, headers=headers).status_code == 200
        assert client.get(path, headers=headers).status_code == 401


def test_idempotent_reporting_atomic_claim_exhaustion_and_restart_persistence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _fake_admin(token: str, _settings: Settings) -> dict:
        if token != "valid-admin-jwt":
            from fastapi import HTTPException
            raise HTTPException(status_code=401, detail="Invalid token")
        return {
            "id": "usr-admin-real",
            "email": "admin@cipher.gov.in",
            "email_confirmed_at": "2026-12-01T00:00:00Z",
            "app_metadata": {"cipher_role": "admin"},
        }

    monkeypatch.setattr("app.failures.auth.fetch_supabase_user", _fake_admin)
    app = create_app(_make_settings(tmp_path))
    report_path = "/api/v1/n8n/failures/report"

    with TestClient(app) as client:
        payload = {
            "operation_type": "sarvam_processing",
            "source_channel": "telegram",
            "source_record_ref": "msg-sarvam-1",
            "workflow_id": "wf-02",
            "execution_id": "exec-991",
            "error_code": "TIMEOUT",
            "diagnostic_message": "Sarvam upstream timed out",
            "http_status": 504,
            "retry_after_seconds": 1,
        }
        body = json.dumps(payload).encode("utf-8")
        r1 = client.post(report_path, content=body, headers=_signed_headers("POST", report_path, body))
        assert r1.status_code == 200
        f1 = r1.json()
        assert f1["state"] == "RETRY_SCHEDULED"
        assert f1["retryable"] is True
        assert f1["duplicate_report"] is False
        failure_id = f1["failure_id"]

        # Duplicate report via same workflow_id + execution_id (e.g. Error Trigger after explicit branch)
        dup_payload = {**payload, "idempotency_key": "different-branch-key"}
        dup_body = json.dumps(dup_payload).encode("utf-8")
        r2 = client.post(report_path, content=dup_body, headers=_signed_headers("POST", report_path, dup_body))
        assert r2.status_code == 200
        assert r2.json()["failure_id"] == failure_id
        assert r2.json()["duplicate_report"] is True

    # Simulate FastAPI restart against same DB and wait briefly for 1s retry_after
    time.sleep(1.1)
    app2 = create_app(_make_settings(tmp_path))
    with TestClient(app2) as client:
        due_path = "/api/v1/n8n/failures/due"
        due = client.get(due_path, headers=_signed_headers("GET", due_path)).json()
        assert any(item["failure_id"] == failure_id for item in due["failures"])

        # Exhaust 3 retries
        for attempt in range(1, 4):
            claim_path = f"/api/v1/n8n/failures/{failure_id}/claim"
            claim_body = json.dumps({"worker_id": f"wrk-{attempt}"}).encode("utf-8")
            c_res = client.post(claim_path, content=claim_body, headers=_signed_headers("POST", claim_path, claim_body))
            assert c_res.status_code == 200
            assert c_res.json()["state"] == "RETRYING"

            # Concurrent second claim from another worker must fail with 409
            dup_claim_body = json.dumps({"worker_id": f"wrk-{attempt}-b"}).encode("utf-8")
            c_dup = client.post(
                claim_path,
                content=dup_claim_body,
                headers=_signed_headers("POST", claim_path, dup_claim_body),
            )
            assert c_dup.status_code == 409

            res_path = f"/api/v1/n8n/failures/{failure_id}/retry-result"
            res_body = json.dumps(
                {
                    "success": False,
                    "error_code": "TIMEOUT",
                    "diagnostic_message": f"Attempt {attempt} timed out",
                    "http_status": 504,
                    "retry_after_seconds": 1,
                }
            ).encode("utf-8")
            rr = client.post(res_path, content=res_body, headers=_signed_headers("POST", res_path, res_body))
            assert rr.status_code == 200
            expected_state = "EXHAUSTED" if attempt == 3 else "RETRY_SCHEDULED"
            assert rr.json()["state"] == expected_state
            if attempt < 3:
                time.sleep(1.1)

        # Claiming an EXHAUSTED failure must fail
        claim_path = f"/api/v1/n8n/failures/{failure_id}/claim"
        claim_body = json.dumps({"worker_id": "wrk-extra"}).encode("utf-8")
        assert client.post(claim_path, content=claim_body, headers=_signed_headers("POST", claim_path, claim_body)).status_code == 409

        # Operator manual retry -> resolve -> invalid cancel (verified human Bearer JWT, headers ignored)
        op_path = f"/api/v1/failures/operator/{failure_id}/action"
        op_res = client.post(
            op_path,
            json={"action": "retry", "note": "Manual retry after outage"},
            headers={
                "Authorization": "Bearer valid-admin-jwt",
                "X-CIPHER-Role": "intake_officer",
                "X-CIPHER-Operator-Id": "spoofed-other-op",
            },
        )
        assert op_res.status_code == 200
        assert op_res.json()["state"] == "RETRY_SCHEDULED"
        assert op_res.json()["last_operator_actor"] == "admin:usr-admin-real"

        res_ok = client.post(
            op_path,
            json={"action": "resolve", "note": "Resolved manually"},
            headers={"Authorization": "Bearer valid-admin-jwt"},
        )
        assert res_ok.status_code == 200
        assert res_ok.json()["state"] == "RESOLVED"

        cancel_path = f"/api/v1/n8n/failures/{failure_id}/cancel"
        assert (
            client.post(
                cancel_path,
                headers={"Authorization": "Bearer valid-admin-jwt"},
            ).status_code
            == 409
        )


@pytest.mark.asyncio
async def test_domain_recovery_adapters_and_safety_guards(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _fake_supervisor(token: str, _settings: Settings) -> dict:
        if token != "valid-supervisor-jwt":
            from fastapi import HTTPException
            raise HTTPException(status_code=401, detail="Invalid token")
        return {
            "id": "usr-sup-1",
            "email": "sup@cipher.gov.in",
            "email_confirmed_at": "2026-12-01T00:00:00Z",
            "app_metadata": {"cipher_role": "supervisor"},
        }

    monkeypatch.setattr("app.failures.auth.fetch_supabase_user", _fake_supervisor)
    app = create_app(_make_settings(tmp_path))
    with TestClient(app) as client:
        sf = app.state.session_factory
        async with sf() as session:
            conv = ConversationRecord(
                conversation_id="conv-rec-1",
                draft_id="draft-rec-1",
                channel="telegram",
                external_user_id="u1",
                external_chat_id="telegram:acct1:chat1",
                preferred_language="English",
            )
            draft = GrievanceDraftRecord(
                draft_id="draft-rec-1",
                conversation_id="conv-rec-1",
                telegram_chat_id="telegram:acct1:chat1",
                original_complaint_text="UPI fraud",
            )
            msg = IntakeMessageRecord(
                message_id="msg-rec-1",
                conversation_id="conv-rec-1",
                draft_id="draft-rec-1",
                role="citizen",
                input_type="text",
                original_text="UPI fraud Rs 15000",
                selected_language="English",
                processing_status="FAILED",
                channel="telegram",
                external_account_id="acct1",
                external_message_id="ext-1",
            )
            ev = EvidenceRecord(
                evidence_id="ev-rec-1",
                draft_id="draft-rec-1",
                conversation_id="conv-rec-1",
                original_filename="doc.pdf",
                detected_mime_type="application/pdf",
                file_size=123,
                sha256_hash="a" * 64,
                storage_object_key="local/doc.pdf",
                processing_status="STORED",
                evidence_type="pdf",
            )
            ext = EvidenceExtractionRecord(
                extraction_id="ext-rec-1",
                evidence_id="ev-rec-1",
                source_sha256="a" * 64,
                pipeline_version="v1",
                idempotency_key=f"ev-rec-1:{'a'*64}:v1",
                extraction_type="pdf",
                processing_status="EXTRACTED",
            )
            session.add_all([conv, draft, msg, ev, ext])
            await session.commit()

        # 1. Stored-message replay for Sarvam/Telegram
        report_path = "/api/v1/n8n/failures/report"
        b1 = json.dumps(
            {
                "operation_type": "sarvam_processing",
                "source_channel": "telegram",
                "source_record_ref": "msg-rec-1",
                "conversation_id": "conv-rec-1",
                "draft_id": "draft-rec-1",
                "error_code": "SARVAM_TRANSIENT",
                "diagnostic_message": "502 Bad Gateway",
                "http_status": 502,
                "safe_context": {"message_id": "msg-rec-1"},
            }
        ).encode("utf-8")
        f_sarvam = client.post(report_path, content=b1, headers=_signed_headers("POST", report_path, b1)).json()
        rec_path = f"/api/v1/n8n/failures/{f_sarvam['failure_id']}/recover"
        plan = client.post(rec_path, headers=_signed_headers("POST", rec_path)).json()
        assert plan["recovery_action"] == "replay_stored_message_via_workflow_00"
        assert plan["can_execute"] is True
        assert plan["replay_payload"]["message_id"] == "msg-rec-1"

        # 2. Evidence already EXTRACTED -> resolved_idempotent_noop (no competing queue)
        b2 = json.dumps(
            {
                "operation_type": "evidence_extraction",
                "source_channel": "system",
                "source_record_ref": "ev-rec-1",
                "conversation_id": "conv-rec-1",
                "error_code": "EXTRACTION_TIMEOUT",
                "diagnostic_message": "Timed out",
                "safe_context": {"evidence_id": "ev-rec-1"},
            }
        ).encode("utf-8")
        f_ev = client.post(report_path, content=b2, headers=_signed_headers("POST", report_path, b2)).json()
        rec_ev_path = f"/api/v1/n8n/failures/{f_ev['failure_id']}/recover"
        ev_plan = client.post(rec_ev_path, headers=_signed_headers("POST", rec_ev_path)).json()
        assert ev_plan["recovery_action"] == "resolved_idempotent_noop"
        assert ev_plan["can_execute"] is False

        # 3. Outbound ambiguous delivery -> operator_required & operator retry blocked
        b3 = json.dumps(
            {
                "operation_type": "outbound_delivery",
                "source_channel": "telegram",
                "source_record_ref": "notif-amb-1",
                "error_code": "ACK_LOST",
                "diagnostic_message": "Response sent but ack lost",
                "delivery_ambiguous": True,
            }
        ).encode("utf-8")
        f_amb = client.post(report_path, content=b3, headers=_signed_headers("POST", report_path, b3)).json()
        assert f_amb["state"] == "NEEDS_OPERATOR"
        rec_amb_path = f"/api/v1/n8n/failures/{f_amb['failure_id']}/recover"
        amb_plan = client.post(rec_amb_path, headers=_signed_headers("POST", rec_amb_path)).json()
        assert amb_plan["recovery_action"] == "operator_required"
        assert amb_plan["can_execute"] is False

        op_path = f"/api/v1/failures/operator/{f_amb['failure_id']}/action"
        op_retry = client.post(
            op_path,
            json={"action": "retry"},
            headers={"Authorization": "Bearer valid-supervisor-jwt"},
        )
        assert op_retry.status_code == 409

        # Summary & filtering
        list_path = "/api/v1/n8n/failures"
        listed = client.get(
            f"{list_path}?channel=telegram",
            headers=_signed_headers("GET", list_path),
        ).json()
        assert listed["count"] >= 2
        assert listed["summary"]["total"] >= 3


def test_workflow_06_json_contract() -> None:
    wf_path = Path("docs/integrations/n8n/workflows/06_failure_management_staging.json")
    assert wf_path.exists()
    wf = json.loads(wf_path.read_text(encoding="utf-8"))
    assert wf["name"] == "06 - CIPHER Failure Management - Staging"
    node_types = {n["type"] for n in wf["nodes"]}
    assert "n8n-nodes-base.errorTrigger" in node_types
    assert "n8n-nodes-base.scheduleTrigger" in node_types
    assert "n8n-nodes-base.executeWorkflow" in node_types
    wf00_nodes = [n for n in wf["nodes"] if n["type"] == "n8n-nodes-base.executeWorkflow"]
    assert wf00_nodes[0]["parameters"]["workflowId"]["value"] == "7DpqDH9ickxCQH5I"


@pytest.mark.asyncio
async def test_operator_auth_and_privilege_escalation_boundaries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "unconf").mkdir(parents=True, exist_ok=True)
    (tmp_path / "auth").mkdir(parents=True, exist_ok=True)
    # 1. Fail-closed 503 when identity provider (Supabase Auth) is unconfigured
    unconfigured_app = create_app(_make_settings(tmp_path / "unconf", supabase_url=None, supabase_key=None))
    with TestClient(unconfigured_app) as client:
        res_503 = client.post(
            "/api/v1/failures/operator/fail-any/action",
            json={"action": "resolve"},
            headers={
                "Authorization": "Bearer any-token",
                "X-CIPHER-Role": "admin",
                "X-CIPHER-Operator-Id": "spoofed",
            },
        )
        assert res_503.status_code == 503

    # 2. Full boundary matrix with verified Supabase Auth user claims
    users = {
        "jwt-citizen": {
            "id": "usr-cit-1",
            "email": "cit@example.com",
            "email_confirmed_at": "2026-12-01T00:00:00Z",
            "user_metadata": {"cipher_role": "admin"},  # user_metadata must NEVER grant role
            "app_metadata": {"cipher_role": "citizen"},
        },
        "jwt-officer": {
            "id": "usr-off-1",
            "email": "officer@cipher.gov.in",
            "email_confirmed_at": "2026-12-01T00:00:00Z",
            "app_metadata": {"cipher_role": "intake_officer"},
        },
        "jwt-supervisor": {
            "id": "usr-sup-9",
            "email": "supervisor@cipher.gov.in",
            "email_confirmed_at": "2026-12-01T00:00:00Z",
            "app_metadata": {"cipher_role": "supervisor"},
        },
    }

    async def _fake_supabase(token: str, _settings: Settings) -> dict:
        if token not in users:
            from fastapi import HTTPException
            raise HTTPException(status_code=401, detail="Invalid Supabase token")
        return users[token]

    monkeypatch.setattr("app.failures.auth.fetch_supabase_user", _fake_supabase)
    app = create_app(_make_settings(tmp_path / "auth"))
    with TestClient(app) as client:
        # Seed a failure via machine auth
        report_path = "/api/v1/n8n/failures/report"
        body = json.dumps(
            {
                "operation_type": "telegram_intake",
                "source_channel": "telegram",
                "source_record_ref": "msg-priv-1",
                "error_code": "MALFORMED_PAYLOAD",
                "diagnostic_message": "Bad payload",
                "http_status": 400,
            }
        ).encode("utf-8")
        fid = client.post(report_path, content=body, headers=_signed_headers("POST", report_path, body)).json()["failure_id"]

        op_action_path = f"/api/v1/failures/operator/{fid}/action"
        # Unauthenticated caller -> 401
        assert client.post(op_action_path, json={"action": "resolve"}).status_code == 401

        # Spoofed X-CIPHER-Role: admin without Bearer JWT -> 401
        assert (
            client.post(
                op_action_path,
                json={"action": "resolve"},
                headers={"X-CIPHER-Role": "admin", "X-CIPHER-Operator-Id": "attacker"},
            ).status_code
            == 401
        )

        # n8n machine auth CANNOT impersonate human operator on operator endpoints or /resolve
        n8n_op_path = f"/api/v1/n8n/failures/{fid}/operator-action"
        n8n_op_body = json.dumps({"action": "resolve"}).encode("utf-8")
        assert (
            client.post(
                n8n_op_path,
                content=n8n_op_body,
                headers=_signed_headers(
                    "POST",
                    n8n_op_path,
                    n8n_op_body,
                    extra={"X-CIPHER-Role": "admin", "X-CIPHER-Operator-Id": "n8n-bot"},
                ),
            ).status_code
            == 401
        )

        # Authenticated citizen (even with user_metadata.cipher_role=admin) -> 403
        assert (
            client.get(
                "/api/v1/failures/operator/summary",
                headers={"Authorization": "Bearer jwt-citizen"},
            ).status_code
            == 403
        )

        # intake_officer: read & inspect allowed, mutation (resolve) -> 403
        assert (
            client.get(
                "/api/v1/failures/operator/summary",
                headers={"Authorization": "Bearer jwt-officer"},
            ).status_code
            == 200
        )
        assert (
            client.post(
                op_action_path,
                json={"action": "inspect"},
                headers={"Authorization": "Bearer jwt-officer"},
            ).status_code
            == 200
        )
        assert (
            client.post(
                op_action_path,
                json={"action": "resolve"},
                headers={"Authorization": "Bearer jwt-officer"},
            ).status_code
            == 403
        )

        # supervisor: mutation allowed, spoofed X-CIPHER-Operator-Id ignored in audit trail
        res = client.post(
            op_action_path,
            json={"action": "resolve", "note": "Verified by supervisor"},
            headers={
                "Authorization": "Bearer jwt-supervisor",
                "X-CIPHER-Role": "admin",
                "X-CIPHER-Operator-Id": "impersonated-other-operator",
            },
        )
        assert res.status_code == 200
        assert res.json()["state"] == "RESOLVED"
        assert res.json()["last_operator_actor"] == "supervisor:usr-sup-9"

        # Verify audit event actor_ref is verified principal, NOT spoofed header
        async with app.state.session_factory() as session:
            audits = (
                await session.execute(
                    select(AuditEventRecord).where(AuditEventRecord.event_type == "failure_resolved")
                )
            ).scalars().all()
            assert audits
            assert audits[-1].actor_ref == "supervisor:usr-sup-9"
            assert "impersonated-other-operator" not in str(audits[-1].actor_ref)

