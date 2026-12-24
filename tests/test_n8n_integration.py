"""Phase 2.1 tests for n8n Service Authentication and Integration Foundation."""

import hashlib
import hmac
import logging
import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.logging_config import RedactingFilter
from app.main import create_app


def _build_settings(
    tmp_path: Path,
    *,
    n8n_enabled: bool = True,
    n8n_service_token: str | None = "n8n-test-service-token-987654",
    n8n_webhook_signing_secret: str | None = None,
) -> Settings:
    db_file = tmp_path / "n8n_phase2_1.db"
    return Settings(
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{db_file.as_posix()}",
        storage_backend="local",
        evidence_storage_dir=str(tmp_path / "evidence"),
        media_storage_dir=str(tmp_path / "media"),
        telegram_bot_token=None,
        gmail_enabled=False,
        n8n_enabled=n8n_enabled,
        n8n_service_token=n8n_service_token,
        n8n_webhook_signing_secret=n8n_webhook_signing_secret,
        ollama_chat_model="qwen3:8b",
        whisper_model="small",
    )


def test_n8n_status_valid_missing_invalid_disabled_and_no_secrets(tmp_path: Path) -> None:
    token = "n8n-test-service-token-987654"
    settings = _build_settings(tmp_path, n8n_enabled=True, n8n_service_token=token)
    app = create_app(settings)

    with TestClient(app) as client:
        # 1. Valid service token returns HTTP 200
        ok_resp = client.get(
            "/api/v1/n8n/status",
            headers={"X-N8N-Service-Token": token},
        )
        assert ok_resp.status_code == 200
        body = ok_resp.json()
        assert body["status"] == "ok"
        assert body["n8n_enabled"] is True
        assert body["service"] == "cipher-n8n-gateway"
        assert body["database_configured"] is True

        # 5. Status response contains no secrets or database URLs
        serialized = ok_resp.text
        assert token not in serialized
        assert "sqlite" not in serialized
        assert "postgresql" not in serialized
        assert "sb_secret" not in serialized

        # 2. Missing token returns HTTP 401
        missing_resp = client.get("/api/v1/n8n/status")
        assert missing_resp.status_code == 401

        # 3. Invalid token returns HTTP 401 (including admin role header or citizen token)
        invalid_resp = client.get(
            "/api/v1/n8n/status",
            headers={"X-N8N-Service-Token": "wrong-token"},
        )
        assert invalid_resp.status_code == 401

        admin_header_resp = client.get(
            "/api/v1/n8n/status",
            headers={"X-CIPHER-Role": "admin"},
        )
        assert admin_header_resp.status_code == 401

        auth_res = client.post(
            "/api/v1/citizen/auth/session",
            json={"full_name": "Test Citizen", "email": "citizen@gmail.com"},
        )
        assert auth_res.status_code == 200
        citizen_tok = auth_res.json()["session_token"]
        citizen_header_resp = client.get(
            "/api/v1/n8n/status",
            headers={"Authorization": f"Bearer {citizen_tok}"},
        )
        assert citizen_header_resp.status_code == 401

        # 6. Existing Web Portal routes continue working
        modes_resp = client.get("/api/v1/citizen/modes/status")
        assert modes_resp.status_code == 200

        # 7. Existing Telegram and Gmail routes remain unaffected
        tg_resp = client.get("/telegram/status")
        assert tg_resp.status_code == 200
        gmail_resp = client.get("/api/v1/gmail/status")
        assert gmail_resp.status_code == 200


def test_n8n_disabled_returns_403(tmp_path: Path) -> None:
    token = "n8n-test-service-token-987654"
    settings = _build_settings(tmp_path, n8n_enabled=False, n8n_service_token=token)
    app = create_app(settings)

    with TestClient(app) as client:
        # 4. Disabled integration returns HTTP 403 even with valid token
        resp = client.get(
            "/api/v1/n8n/status",
            headers={"X-N8N-Service-Token": token},
        )
        assert resp.status_code == 403


def test_n8n_hmac_signing_and_replay_protection(tmp_path: Path) -> None:
    token = "n8n-test-service-token-987654"
    secret = "hmac-signing-secret-abcdef"
    settings = _build_settings(
        tmp_path,
        n8n_enabled=True,
        n8n_service_token=token,
        n8n_webhook_signing_secret=secret,
    )
    app = create_app(settings)

    with TestClient(app) as client:
        # Missing signature -> 401
        no_sig = client.get("/api/v1/n8n/status", headers={"X-N8N-Service-Token": token})
        assert no_sig.status_code == 401

        # Valid timestamp + signature -> 200
        ts = str(int(time.time()))
        canonical = f"{ts}.GET./api/v1/n8n/status.".encode("utf-8")
        sig = hmac.new(secret.encode("utf-8"), canonical, hashlib.sha256).hexdigest()
        ok_resp = client.get(
            "/api/v1/n8n/status",
            headers={
                "X-N8N-Service-Token": token,
                "X-N8N-Timestamp": ts,
                "X-N8N-Signature": f"sha256={sig}",
            },
        )
        assert ok_resp.status_code == 200
        assert ok_resp.json()["hmac_signing_enabled"] is True

        # Expired timestamp (replay attempt) -> 401
        old_ts = str(int(time.time()) - 900)
        old_canonical = f"{old_ts}.GET./api/v1/n8n/status.".encode("utf-8")
        old_sig = hmac.new(secret.encode("utf-8"), old_canonical, hashlib.sha256).hexdigest()
        replay_resp = client.get(
            "/api/v1/n8n/status",
            headers={
                "X-N8N-Service-Token": token,
                "X-N8N-Timestamp": old_ts,
                "X-N8N-Signature": old_sig,
            },
        )
        assert replay_resp.status_code == 401

        # Exact same signed request replayed within skew window -> 401
        same_replay = client.get(
            "/api/v1/n8n/status",
            headers={
                "X-N8N-Service-Token": token,
                "X-N8N-Timestamp": ts,
                "X-N8N-Signature": f"sha256={sig}",
            },
        )
        assert same_replay.status_code == 401

    # Simulated second Uvicorn worker / restart on the same DB must ALSO reject the replay!
    app_worker_2 = create_app(settings)
    with TestClient(app_worker_2) as client_w2:
        worker2_replay = client_w2.get(
            "/api/v1/n8n/status",
            headers={
                "X-N8N-Service-Token": token,
                "X-N8N-Timestamp": ts,
                "X-N8N-Signature": f"sha256={sig}",
            },
        )
        assert worker2_replay.status_code == 401


def test_n8n_full_intake_context_evidence_ai_failure_and_confirmation_flow(tmp_path: Path) -> None:
    import asyncio
    from sqlalchemy import func, select
    from app.db.models import EvidenceAccessLog, GrievanceRecord, OrchestratorOutboxRecord

    token = "n8n-test-service-token-987654"
    settings = _build_settings(tmp_path, n8n_enabled=True, n8n_service_token=token)
    app = create_app(settings)
    headers = {"X-N8N-Service-Token": token}

    with TestClient(app) as client:
        # 1. Ingestion: Telegram message + duplicate + namespace isolation + Gmail message
        tg_payload = {
            "event_id": "evt-1",
            "channel": "telegram",
            "external_account_id": "tg-bot1-chat10",
            "external_message_id": "101",
            "external_user_id": "tg-user-10",
            "external_chat_id": "chat-10",
            "citizen_language": "English",
            "citizen_message": "I lost Rs 15,000 via unauthorized UPI transaction yesterday.",
            "input_type": "text",
            "n8n_workflow_id": "00-core",
            "n8n_execution_id": "exec-1",
        }
        r1 = client.post("/api/v1/n8n/intake/ingest", headers=headers, json=tg_payload)
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["duplicate"] is False
        msg_id = d1["message_id"]
        conv_id = d1["conversation_id"]
        draft_id = d1["draft_id"]

        # Duplicate delivery returns same IDs
        r1_dup = client.post(
            "/api/v1/n8n/intake/ingest",
            headers=headers,
            json={**tg_payload, "citizen_message": "MODIFIED MUST BE IGNORED"},
        )
        assert r1_dup.status_code == 200
        assert r1_dup.json()["duplicate"] is True
        assert r1_dup.json()["message_id"] == msg_id

        # Same external_message_id in different account does NOT collide
        r_other = client.post(
            "/api/v1/n8n/intake/ingest",
            headers=headers,
            json={**tg_payload, "external_account_id": "tg-bot1-chat99", "external_chat_id": "chat-99"},
        )
        assert r_other.status_code == 200
        assert r_other.json()["duplicate"] is False
        assert r_other.json()["conversation_id"] != conv_id

        # Invalid channel rejected
        assert (
            client.post(
                "/api/v1/n8n/intake/ingest",
                headers=headers,
                json={**tg_payload, "channel": "sms"},
            ).status_code
            == 422
        )

        # 2. Context retrieval & isolation
        ctx_ok = client.get(
            "/api/v1/n8n/conversations/context",
            headers=headers,
            params={
                "conversation_id": conv_id,
                "channel": "telegram",
                "external_account_id": "tg-bot1-chat10",
            },
        )
        assert ctx_ok.status_code == 200
        assert ctx_ok.json()["messages"][0]["content"] == tg_payload["citizen_message"]

        # Cross-account & cross-channel denied (403)
        assert (
            client.get(
                "/api/v1/n8n/conversations/context",
                headers=headers,
                params={
                    "conversation_id": conv_id,
                    "channel": "telegram",
                    "external_account_id": "tg-bot1-chat99",
                },
            ).status_code
            == 403
        )
        assert (
            client.get(
                "/api/v1/n8n/conversations/context",
                headers=headers,
                params={
                    "conversation_id": conv_id,
                    "channel": "gmail",
                    "external_account_id": "tg-bot1-chat10",
                },
            ).status_code
            == 403
        )

        # 3. Evidence upload (valid PDF, rejected EXE, malware EICAR)
        ev_pdf = client.post(
            "/api/v1/n8n/evidence",
            headers=headers,
            data={
                "channel": "telegram",
                "external_account_id": "tg-bot1-chat10",
                "conversation_id": conv_id,
                "draft_id": draft_id,
                "message_id": msg_id,
            },
            files={"file": ("receipt.pdf", b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n", "application/pdf")},
        )
        assert ev_pdf.status_code == 200
        ev_data = ev_pdf.json()
        assert ev_data["evidence_id"].startswith("ev-")
        assert "url" not in ev_data

        assert (
            client.post(
                "/api/v1/n8n/evidence",
                headers=headers,
                data={
                    "channel": "telegram",
                    "external_account_id": "tg-bot1-chat10",
                    "conversation_id": conv_id,
                    "draft_id": draft_id,
                    "message_id": msg_id,
                },
                files={"file": ("bad.exe", b"MZ\x90\x00exe", "application/octet-stream")},
            ).status_code
            == 400
        )

        assert (
            client.post(
                "/api/v1/n8n/evidence",
                headers=headers,
                data={
                    "channel": "telegram",
                    "external_account_id": "tg-bot1-chat10",
                    "conversation_id": conv_id,
                    "draft_id": draft_id,
                    "message_id": msg_id,
                },
                files={
                    "file": (
                        "eicar.txt",
                        b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*",
                        "text/plain",
                    )
                },
            ).status_code
            == 400
        )

        # 4. AI Failure & Retry tracking (original message preserved, duplicate failure idempotent)
        fail1 = client.post(
            "/api/v1/n8n/intake/ai-failure",
            headers=headers,
            json={
                "event_id": "fail-1",
                "message_id": msg_id,
                "conversation_id": conv_id,
                "draft_id": draft_id,
                "n8n_workflow_id": "00-core",
                "n8n_execution_id": "exec-fail-1",
                "provider": "sarvam",
                "model": "sarvam-105b",
                "error_code": "TIMEOUT",
                "error_message": "Sarvam API timed out",
                "retryable": True,
                "attempt_number": 1,
            },
        )
        assert fail1.status_code == 200
        assert fail1.json()["processing_status"] == "FAILED"
        assert fail1.json()["processing_attempts"] == 1

        fail1_dup = client.post(
            "/api/v1/n8n/intake/ai-failure",
            headers=headers,
            json={
                "event_id": "fail-1",
                "message_id": msg_id,
                "conversation_id": conv_id,
                "draft_id": draft_id,
                "n8n_workflow_id": "00-core",
                "n8n_execution_id": "exec-fail-1",
                "provider": "sarvam",
                "model": "sarvam-105b",
                "error_code": "TIMEOUT",
                "error_message": "Sarvam API timed out",
                "retryable": True,
                "attempt_number": 1,
            },
        )
        assert fail1_dup.status_code == 200
        assert fail1_dup.json()["duplicate_callback"] is True
        assert fail1_dup.json()["processing_attempts"] == 1

        # 5. AI Result callback (validates, enforces 1-time ledger, records discrepancies, NO registration)
        ai_res = client.post(
            "/api/v1/n8n/intake/ai-result",
            headers=headers,
            json={
                "event_id": "ai-ok-1",
                "message_id": msg_id,
                "conversation_id": conv_id,
                "draft_id": draft_id,
                "n8n_workflow_id": "00-core",
                "n8n_execution_id": "exec-ok-1",
                "ai_provider": "sarvam",
                "ai_model": "sarvam-105b",
                "prompt_version": "v1",
                "structured_grievance": {
                    "complaint_narrative": "Unauthorized UPI debit of Rs 15,000 yesterday.",
                    "financial_loss_amount": "15000",
                    "incident_date": "yesterday",
                },
                "citizen_response": "I recorded the Rs 15,000 debit. What is your name?",
                "follow_up": {
                    "field_key": "citizen_name",  # Must be suppressed!
                    "question_text": "What is your name?",
                },
                "missing_fields": [],  # Contradicts backend missing fields!
            },
        )
        assert ai_res.status_code == 200
        res_body = ai_res.json()
        assert res_body["suppressed_question_field"] == "citizen_name"
        assert res_body["next_question_key"] == "incident_time"
        assert len(res_body["validation_discrepancies"]) == 1
        assert res_body["official_grievance_registered"] is False

        # Duplicate AI result callback is idempotent
        ai_dup = client.post(
            "/api/v1/n8n/intake/ai-result",
            headers=headers,
            json={
                "event_id": "ai-ok-1",
                "message_id": msg_id,
                "conversation_id": conv_id,
                "draft_id": draft_id,
                "n8n_workflow_id": "00-core",
                "n8n_execution_id": "exec-ok-1",
                "ai_provider": "sarvam",
                "ai_model": "sarvam-105b",
                "prompt_version": "v1",
                "structured_grievance": {},
                "citizen_response": "Duplicate",
            },
        )
        assert ai_dup.status_code == 200
        assert ai_dup.json()["duplicate_callback"] is True

        # Verify ZERO official GrievanceRecords or OrchestratorOutboxRecords yet!
        async def _check_pre_confirm():
            async with app.state.session_factory() as s:
                g_cnt = (await s.execute(select(func.count(GrievanceRecord.grievance_id)))).scalar_one()
                o_cnt = (await s.execute(select(func.count(OrchestratorOutboxRecord.outbox_id)))).scalar_one()
                log_cnt = (await s.execute(select(func.count(EvidenceAccessLog.id)))).scalar_one()
                assert g_cnt == 0
                assert o_cnt == 0
                assert log_cnt >= 1

        asyncio.run(_check_pre_confirm())

        # 6. Explicit citizen confirmation safeguards
        # 6a. Non-confirmation complaint message CANNOT authorize registration (400)
        assert (
            client.post(
                "/api/v1/n8n/intake/confirm",
                headers=headers,
                json={
                    "channel": "telegram",
                    "external_account_id": "tg-bot1-chat10",
                    "conversation_id": conv_id,
                    "draft_id": draft_id,
                    "expected_draft_version": res_body["draft_version"],
                    "explicit_confirmation": True,
                    "confirmation_source_message_id": msg_id,
                },
            ).status_code
            == 400
        )

        # 6b. Failure callback CANNOT overwrite an already COMPLETED message (409)
        assert (
            client.post(
                "/api/v1/n8n/intake/ai-failure",
                headers=headers,
                json={
                    "event_id": "fail-late",
                    "message_id": msg_id,
                    "conversation_id": conv_id,
                    "draft_id": draft_id,
                    "n8n_workflow_id": "00-core",
                    "n8n_execution_id": "exec-fail-late",
                    "error_code": "LATE",
                    "error_message": "Late failure",
                    "retryable": True,
                    "attempt_number": 2,
                },
            ).status_code
            == 409
        )

        # 6c. Ingest an explicit citizen confirmation message ("Yes, confirm")
        confirm_ingest = client.post(
            "/api/v1/n8n/intake/ingest",
            headers=headers,
            json={
                **tg_payload,
                "event_id": "evt-confirm-1",
                "external_message_id": "102",
                "citizen_message": "Yes, please confirm and submit",
            },
        )
        assert confirm_ingest.status_code == 200
        confirm_msg_id = confirm_ingest.json()["message_id"]

        # 6d. Stale expected_draft_version rejected (409)
        assert (
            client.post(
                "/api/v1/n8n/intake/confirm",
                headers=headers,
                json={
                    "channel": "telegram",
                    "external_account_id": "tg-bot1-chat10",
                    "conversation_id": conv_id,
                    "draft_id": draft_id,
                    "expected_draft_version": res_body["draft_version"] + 99,
                    "explicit_confirmation": True,
                    "confirmation_source_message_id": confirm_msg_id,
                },
            ).status_code
            == 409
        )

        reg_ok = client.post(
            "/api/v1/n8n/intake/confirm",
            headers=headers,
            json={
                "channel": "telegram",
                "external_account_id": "tg-bot1-chat10",
                "conversation_id": conv_id,
                "draft_id": draft_id,
                "expected_draft_version": res_body["draft_version"],
                "explicit_confirmation": True,
                "confirmation_source_message_id": confirm_msg_id,
            },
        )
        assert reg_ok.status_code == 200
        gid = reg_ok.json()["grievance_id"]
        assert gid.startswith("CIPHER-")
        assert reg_ok.json()["already_registered"] is False

        # Repeated confirmation is idempotent
        reg_dup = client.post(
            "/api/v1/n8n/intake/confirm",
            headers=headers,
            json={
                "channel": "telegram",
                "external_account_id": "tg-bot1-chat10",
                "conversation_id": conv_id,
                "draft_id": draft_id,
                "expected_draft_version": res_body["draft_version"],
                "explicit_confirmation": True,
                "confirmation_source_message_id": confirm_msg_id,
            },
        )
        assert reg_dup.status_code == 200
        assert reg_dup.json()["grievance_id"] == gid
        assert reg_dup.json()["already_registered"] is True


def test_n8n_multipart_evidence_with_hmac_signature(tmp_path: Path) -> None:
    import httpx

    token = "n8n-test-service-token-987654"
    secret = "hmac-multipart-secret-xyz"
    settings = _build_settings(
        tmp_path,
        n8n_enabled=True,
        n8n_service_token=token,
        n8n_webhook_signing_secret=secret,
    )
    app = create_app(settings)

    def _signed_headers(method: str, path: str, body: bytes) -> dict[str, str]:
        ts = str(int(time.time()))
        canonical = f"{ts}.{method}.{path}.".encode("utf-8") + body
        sig = hmac.new(secret.encode("utf-8"), canonical, hashlib.sha256).hexdigest()
        return {
            "X-N8N-Service-Token": token,
            "X-N8N-Timestamp": ts,
            "X-N8N-Signature": f"sha256={sig}",
        }

    with TestClient(app) as client:
        ingest_req = httpx.Request(
            "POST",
            "http://testserver/api/v1/n8n/intake/ingest",
            json={
                "event_id": "evt-mp-1",
                "channel": "telegram",
                "external_account_id": "tg-mp-acc",
                "external_message_id": "501",
                "external_chat_id": "chat-mp",
                "citizen_message": "Evidence upload with HMAC test.",
            },
        )
        ing = client.post(
            "/api/v1/n8n/intake/ingest",
            content=ingest_req.content,
            headers={
                "Content-Type": "application/json",
                **_signed_headers("POST", "/api/v1/n8n/intake/ingest", ingest_req.content),
            },
        )
        assert ing.status_code == 200
        d = ing.json()

        mp_req = httpx.Request(
            "POST",
            "http://testserver/api/v1/n8n/evidence",
            data={
                "channel": "telegram",
                "external_account_id": "tg-mp-acc",
                "conversation_id": d["conversation_id"],
                "draft_id": d["draft_id"],
                "message_id": d["message_id"],
            },
            files={"file": ("proof.pdf", b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n", "application/pdf")},
        )
        mp_body = mp_req.read()
        ev_resp = client.post(
            "/api/v1/n8n/evidence",
            content=mp_body,
            headers={
                "Content-Type": mp_req.headers["Content-Type"],
                **_signed_headers("POST", "/api/v1/n8n/evidence", mp_body),
            },
        )
        assert ev_resp.status_code == 200
        assert ev_resp.json()["evidence_id"].startswith("ev-")


def test_n8n_oversized_request_413_retry_exhaustion_and_workflow_json(tmp_path: Path) -> None:
    import json

    token = "n8n-test-service-token-987654"
    settings = Settings(
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{(tmp_path / 'limit_test.db').as_posix()}",
        storage_backend="local",
        evidence_storage_dir=str(tmp_path / "evidence"),
        media_storage_dir=str(tmp_path / "media"),
        telegram_bot_token=None,
        gmail_enabled=False,
        n8n_enabled=True,
        n8n_service_token=token,
        n8n_webhook_signing_secret=None,
        n8n_max_request_bytes=65536,
        ollama_chat_model="qwen3:8b",
        whisper_model="small",
    )
    app = create_app(settings)
    headers = {"X-N8N-Service-Token": token}

    with TestClient(app) as client:
        oversized_payload = {
            "event_id": "evt-big",
            "channel": "telegram",
            "external_account_id": "tg-big",
            "external_message_id": "1",
            "external_chat_id": "c1",
            "citizen_message": "A" * 80000,
        }
        big_resp = client.post("/api/v1/n8n/intake/ingest", headers=headers, json=oversized_payload)
        assert big_resp.status_code == 413

        # Retry exhaustion cap (MAX_N8N_RETRY_ATTEMPTS = 5)
        ing = client.post(
            "/api/v1/n8n/intake/ingest",
            headers=headers,
            json={
                "event_id": "evt-retry-cap",
                "channel": "telegram",
                "external_account_id": "tg-cap",
                "external_message_id": "2",
                "external_chat_id": "c2",
                "citizen_message": "Retry exhaustion test.",
            },
        )
        assert ing.status_code == 200
        d = ing.json()
        for attempt in range(1, 7):
            f_resp = client.post(
                "/api/v1/n8n/intake/ai-failure",
                headers=headers,
                json={
                    "event_id": f"fail-{attempt}",
                    "message_id": d["message_id"],
                    "conversation_id": d["conversation_id"],
                    "draft_id": d["draft_id"],
                    "n8n_workflow_id": "00-core",
                    "n8n_execution_id": f"exec-fail-{attempt}",
                    "error_code": "TIMEOUT",
                    "error_message": "Timed out",
                    "retryable": True,
                    "attempt_number": attempt,
                },
            )
            assert f_resp.status_code == 200
            if attempt < 5:
                assert f_resp.json()["retry_allowed"] is True
            else:
                assert f_resp.json()["retry_allowed"] is False

    # Validate importable n8n staging workflow JSON contains no secrets and all required nodes
    wf_path = Path("docs/integrations/n8n/workflows/01_cipher_api_integration_staging.json")
    wf = json.loads(wf_path.read_text(encoding="utf-8"))
    node_names = {n["name"] for n in wf["nodes"]}
    for expected in (
        "01 - Receive Test Event",
        "02 - Validate Test Event",
        "03 - FastAPI - Persist Original Message",
        "04 - FastAPI - Retrieve Context",
        "05 - Prepare AI Input",
        "06 - Execute Core Grievance Processor",
        "07 - Validate AI Result",
        "08 - FastAPI - Persist AI Result",
        "09 - Return Validated Result",
        "10 - FastAPI - Report AI Failure",
        "11 - Return Controlled Error",
    ):
        assert expected in node_names
    wf_raw = wf_path.read_text(encoding="utf-8")
    assert "swKU9s5I" not in wf_raw
    assert "GOCSPX-" not in wf_raw



def test_logging_redacts_n8n_and_supabase_credentials() -> None:
    flt = RedactingFilter(secrets=["my-n8n-token-xyz", "my-hmac-secret-123"])
    rec = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Authorization: Bearer secret-jwt-val X-N8N-Service-Token: my-n8n-token-xyz sb_secret_abc1234567890",
        args=(),
        exc_info=None,
    )
    flt.filter(rec)
    assert "secret-jwt-val" not in rec.msg
    assert "my-n8n-token-xyz" not in rec.msg
    assert "sb_secret_abc1234567890" not in rec.msg


def test_n8n_attachment_only_concurrent_chat_and_proxy_allowlist(tmp_path: Path) -> None:
    import asyncio
    from sqlalchemy import select
    from app.db.models import ConversationRecord, GrievanceDraftRecord
    from scripts.n8n_webhook_proxy import is_allowed_webhook_path

    # 1. Proxy path allowlisting (strictly blocks traversal, encoded bypasses, editor, REST, API, assets)
    assert is_allowed_webhook_path("/webhook/cipher-staging-intake") is True
    assert is_allowed_webhook_path("/webhook-test/abc", allow_test=True) is True
    assert is_allowed_webhook_path("/webhook-test/abc", allow_test=False) is False
    assert is_allowed_webhook_path("/") is False
    assert is_allowed_webhook_path("/rest/workflows") is False
    assert is_allowed_webhook_path("/api/v1/workflows") is False
    assert is_allowed_webhook_path("/assets/index.js") is False
    assert is_allowed_webhook_path("/signin") is False
    assert is_allowed_webhook_path("/credentials") is False
    assert is_allowed_webhook_path("/webhook/../rest/workflows") is False
    assert is_allowed_webhook_path("/webhook/%2e%2e/rest/workflows") is False
    assert is_allowed_webhook_path("/webhook//double") is False
    assert is_allowed_webhook_path("/webhook\\backslash") is False

    token = "n8n-test-service-token-987654"
    settings = _build_settings(
        tmp_path,
        n8n_enabled=True,
        n8n_service_token=token,
        n8n_webhook_signing_secret=None,
    )
    app = create_app(settings)
    headers = {"X-N8N-Service-Token": token}

    with TestClient(app) as client:
        # 2. Empty text without attachments is rejected (422)
        bad_text = client.post(
            "/api/v1/n8n/intake/ingest",
            headers=headers,
            json={
                "event_id": "evt-empty-text",
                "channel": "telegram",
                "external_account_id": "123456",
                "external_message_id": "m-empty",
                "external_chat_id": "c-empty",
                "citizen_message": "   ",
                "input_type": "text",
            },
        )
        assert bad_text.status_code == 422

        # 3. Attachment-only message succeeds with preserved empty original_text
        att_only = client.post(
            "/api/v1/n8n/intake/ingest",
            headers=headers,
            json={
                "event_id": "evt-att-only",
                "channel": "telegram",
                "external_account_id": "123456",
                "external_message_id": "m-att-1",
                "external_chat_id": "c-att",
                "citizen_message": "",
                "input_type": "image",
                "has_attachments": True,
            },
        )
        assert att_only.status_code == 200
        assert att_only.json()["duplicate"] is False

        # 4. Simultaneous first messages from the same new Telegram chat resolve to ONE conversation & draft
        async def _concurrent_ingest() -> tuple[dict, dict]:
            from app.n8n.schemas import N8nIngestRequest
            svc = app.state.n8n_service
            sf = app.state.session_factory

            async def _one(idx: int) -> dict:
                async with sf() as sess:
                    res = await svc.ingest_external_message(
                        sess,
                        N8nIngestRequest(
                            event_id=f"evt-conc-{idx}",
                            channel="telegram",
                            external_account_id="999000",
                            external_message_id=f"conc-msg-{idx}",
                            external_user_id="u-conc",
                            external_chat_id="chat-conc-1",
                            citizen_language="English",
                            citizen_message=f"Concurrent message {idx}",
                        ),
                    )
                    return res.model_dump()

            r1, r2 = await asyncio.gather(_one(1), _one(2))
            async with sf() as sess:
                convs = (
                    await sess.execute(
                        select(ConversationRecord).where(
                            ConversationRecord.external_chat_id == "telegram:999000:chat-conc-1"
                        )
                    )
                ).scalars().all()
                drafts = (
                    await sess.execute(
                        select(GrievanceDraftRecord).where(
                            GrievanceDraftRecord.telegram_chat_id == "telegram:999000:chat-conc-1"
                        )
                    )
                ).scalars().all()
                assert len(convs) == 1
                assert len(drafts) == 1
            return r1, r2

        r1, r2 = asyncio.run(_concurrent_ingest())
        assert r1["conversation_id"] == r2["conversation_id"]
        assert r1["draft_id"] == r2["draft_id"]
