"""Comprehensive tests for the CIPHER Gmail Citizen Grievance Intake Backend."""

import asyncio
import base64
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.config import Settings
from app.db.models import (
    ConversationRecord,
    GmailAccountRecord,
    GmailAttachmentRecord,
    GmailMessageRecord,
    GrievanceDraftRecord,
    GrievanceRecord,
)
from app.gmail.client import OAuthTokenBundle
from app.gmail.exceptions import GmailHistoryExpiredError
from app.main import create_app


def _b64u(raw: bytes | str) -> str:
    data = raw.encode("utf-8") if isinstance(raw, str) else raw
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _make_raw_gmail_message(
    *,
    msg_id: str,
    thread_id: str,
    history_id: str = "2001",
    sender: str = "Citizen User <citizen@example.com>",
    subject: str = "Road pothole complaint",
    plain_body: str = "Huge pothole near MG Road metro station causing accidents.",
    html_body: str | None = "<p>Huge pothole</p><script>alert(1)</script><a href='javascript:evil()'>x</a>",
    labels: list[str] | None = None,
    attachment_meta: dict | None = None,
) -> dict:
    parts = [
        {
            "mimeType": "text/plain",
            "headers": [{"name": "Content-Type", "value": "text/plain; charset=utf-8"}],
            "body": {"data": _b64u(plain_body), "size": len(plain_body)},
        }
    ]
    if html_body is not None:
        parts.append(
            {
                "mimeType": "text/html",
                "headers": [{"name": "Content-Type", "value": "text/html; charset=utf-8"}],
                "body": {"data": _b64u(html_body), "size": len(html_body)},
            }
        )
    payload: dict = {
        "mimeType": "multipart/mixed",
        "headers": [
            {"name": "From", "value": sender},
            {"name": "Subject", "value": subject},
            {"name": "Date", "value": "Sun, 06 Dec 2026 09:00:00 +0530"},
        ],
        "parts": [{"mimeType": "multipart/alternative", "parts": parts}],
    }
    if attachment_meta is not None:
        payload["parts"].append(attachment_meta)
    return {
        "id": msg_id,
        "threadId": thread_id,
        "historyId": history_id,
        "labelIds": labels if labels is not None else ["INBOX", "UNREAD"],
        "snippet": plain_body[:80],
        "internalDate": "1796547600000",
        "payload": payload,
    }


def _build_test_settings(tmp_path: Path) -> Settings:
    db_file = tmp_path / "gmail_test.db"
    return Settings(
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{db_file.as_posix()}",
        storage_backend="local",
        evidence_storage_dir=str(tmp_path / "evidence"),
        media_storage_dir=str(tmp_path / "media"),
        telegram_bot_token=None,
        gmail_enabled=False,
        gmail_intake_address="thecoresapiens@gmail.com",
        gmail_client_id="test-client-id.apps.googleusercontent.com",
        gmail_client_secret="GOCSPX-test-secret-123456",
        gmail_redirect_uri="http://localhost:8010/api/v1/gmail/oauth/callback",
        gmail_token_encryption_key=Fernet.generate_key().decode("utf-8"),
        ollama_chat_model="qwen3:8b",
        whisper_model="small",
    )


def _mock_ai_runtime(app, *, fail_llm: bool = False) -> None:
    if fail_llm:
        app.state.ai_runtime.ollama.chat_json = AsyncMock(side_effect=RuntimeError("Ollama unavailable"))
    else:
        app.state.ai_runtime.ollama.chat_json = AsyncMock(
            return_value={
                "incident_summary": "Pothole near MG Road metro station causing accidents.",
                "category": "Civic Infrastructure",
                "sub_category": "Road Damage",
                "location": "MG Road Metro Station",
                "incident_date_or_time": "2026-12-06",
                "involved_parties": "Municipal Corporation",
                "financial_loss_amount": "",
                "language": "English",
                "urgency_level": "high",
                "missing_fields": [],
            }
        )


def test_gmail_oauth_mailbox_verification_and_encryption(tmp_path: Path) -> None:
    settings = _build_test_settings(tmp_path)
    app = create_app(settings)

    with TestClient(app) as client:
        _mock_ai_runtime(app)
        gmail_client = app.state.gmail_client
        gmail_client.exchange_code = AsyncMock(
            return_value=OAuthTokenBundle(
                access_token="ya29.fake-access-token",
                refresh_token="1//fake-refresh-token-value",
                scopes=["https://www.googleapis.com/auth/gmail.readonly"],
            )
        )

        # Wrong mailbox must be rejected with 403
        start_resp = client.get("/api/v1/gmail/oauth/start")
        assert start_resp.status_code == 200
        state1 = start_resp.json()["state"]
        gmail_client.get_profile = AsyncMock(
            return_value={"emailAddress": "wronguser@gmail.com", "historyId": "1000"}
        )
        bad_cb = client.get(f"/api/v1/gmail/oauth/callback?code=abc&state={state1}")
        assert bad_cb.status_code == 403

        # Correct mailbox succeeds and encrypts refresh token
        state2 = client.get("/api/v1/gmail/oauth/start").json()["state"]
        gmail_client.get_profile = AsyncMock(
            return_value={"emailAddress": "thecoresapiens@gmail.com", "historyId": "1005"}
        )
        ok_cb = client.get(f"/api/v1/gmail/oauth/callback?code=xyz&state={state2}")
        assert ok_cb.status_code == 200
        body = ok_cb.json()
        assert body["status"] == "connected"
        assert body["mailbox_address"] == "thecoresapiens@gmail.com"
        assert body["last_history_id"] == "1005"

        # Status endpoint reports connected
        status_resp = client.get("/api/v1/gmail/status")
        assert status_resp.status_code == 200
        assert status_resp.json()["connected"] is True

        # Verify refresh token is encrypted at rest in DB
        async def _check_db():
            async with app.state.session_factory() as session:
                acc = (
                    await session.execute(
                        select(GmailAccountRecord).where(
                            GmailAccountRecord.email_address == "thecoresapiens@gmail.com"
                        )
                    )
                ).scalar_one()
                assert acc.encrypted_refresh_token is not None
                assert "1//fake-refresh-token-value" not in acc.encrypted_refresh_token

        import asyncio

        asyncio.run(_check_db())


def test_gmail_incremental_sync_pagination_threads_attachments_and_idempotency(
    tmp_path: Path,
) -> None:
    settings = _build_test_settings(tmp_path)
    app = create_app(settings)

    with TestClient(app) as client:
        _mock_ai_runtime(app)
        gmail_client = app.state.gmail_client
        gmail_client.exchange_code = AsyncMock(
            return_value=OAuthTokenBundle(
                access_token="ya29.fake-access",
                refresh_token="1//fake-refresh",
                scopes=["https://www.googleapis.com/auth/gmail.readonly"],
            )
        )
        gmail_client.get_profile = AsyncMock(
            return_value={"emailAddress": "thecoresapiens@gmail.com", "historyId": "500"}
        )
        gmail_client.refresh_access_token = AsyncMock(return_value="ya29.refreshed-token")

        state = client.get("/api/v1/gmail/oauth/start").json()["state"]
        assert client.get(f"/api/v1/gmail/oauth/callback?code=ok&state={state}").status_code == 200

        # Admin auth enforced on /sync and /messages (unauthenticated -> 401)
        assert client.post("/api/v1/gmail/sync").status_code == 401
        assert client.get("/api/v1/gmail/messages").status_code == 401

        # Paginated history.list across 2 pages:
        # - msg-1 (thread-A) with valid PDF attachment
        # - msg-2 (thread-A reply) saying "yes" (must NOT auto-register!)
        # - msg-3 (thread-B) with rejected .exe attachment
        # - msg-spam (SPAM) skipped
        gmail_client.list_history = AsyncMock(
            side_effect=[
                {
                    "historyId": "510",
                    "nextPageToken": "page-2",
                    "history": [
                        {
                            "messagesAdded": [
                                {"message": {"id": "msg-1", "labelIds": ["INBOX"]}},
                                {"message": {"id": "msg-spam", "labelIds": ["SPAM"]}},
                            ]
                        }
                    ],
                },
                {
                    "historyId": "520",
                    "history": [
                        {
                            "messagesAdded": [
                                {"message": {"id": "msg-2", "labelIds": ["INBOX"]}},
                                {"message": {"id": "msg-3", "labelIds": ["INBOX"]}},
                            ]
                        }
                    ],
                },
            ]
        )

        msg1 = _make_raw_gmail_message(
            msg_id="msg-1",
            thread_id="thread-A",
            subject="रस्त्यावरील खड्डा तक्रार",
            plain_body="कृपया एमजी रोडवरील मोठा खड्डा दुरुस्त करा.",
            attachment_meta={
                "filename": "evidence.pdf",
                "mimeType": "application/pdf",
                "body": {"attachmentId": "att-pdf-1", "size": 128},
            },
        )
        msg2 = _make_raw_gmail_message(
            msg_id="msg-2",
            thread_id="thread-A",
            subject="Re: रस्त्यावरील खड्डा तक्रार",
            plain_body="yes please confirm and fix it soon.",
        )
        msg3 = _make_raw_gmail_message(
            msg_id="msg-3",
            thread_id="thread-B",
            subject="Streetlight broken",
            plain_body="Streetlights near Sector 5 have been off for 10 days.",
            attachment_meta={
                "filename": "payload.exe",
                "mimeType": "application/octet-stream",
                "body": {"attachmentId": "att-exe-1", "size": 64},
            },
        )
        msg_map = {"msg-1": msg1, "msg-2": msg2, "msg-3": msg3}
        gmail_client.get_message = AsyncMock(side_effect=lambda _tok, mid: msg_map[mid])
        gmail_client.get_attachment = AsyncMock(
            side_effect=lambda access_token, message_id, attachment_id: (
                b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n"
                if attachment_id == "att-pdf-1"
                else b"MZ\x90\x00fake-exe"
            )
        )

        # Spoofed X-CIPHER-Role without Bearer JWT must fail with 401
        assert client.post("/api/v1/gmail/sync", headers={"X-CIPHER-Role": "admin"}).status_code == 401

        from unittest.mock import patch
        with patch(
            "app.failures.auth.fetch_supabase_user",
            new=AsyncMock(
                return_value={
                    "id": "op-gmail-admin-1",
                    "email": "admin@cipher.gov.in",
                    "email_confirmed_at": "2026-01-01T00:00:00Z",
                    "app_metadata": {"cipher_role": "admin"},
                }
            ),
        ):
            headers = {"Authorization": "Bearer verified-admin-jwt"}
            sync1 = client.post("/api/v1/gmail/sync", headers=headers)
            assert sync1.status_code == 200
            s1 = sync1.json()
            assert s1["sync_mode"] == "incremental_history"
            assert s1["new_history_id"] == "520"
            assert s1["ingested_count"] == 3
            assert s1["failed_count"] == 0

            # Re-syncing same message IDs must be idempotent (duplicate_count == 1)
            gmail_client.list_history = AsyncMock(
                return_value={
                    "historyId": "521",
                    "history": [{"messagesAdded": [{"message": {"id": "msg-1", "labelIds": ["INBOX"]}}]}],
                }
            )
            sync2 = client.post("/api/v1/gmail/sync", headers=headers)
            assert sync2.status_code == 200
            assert sync2.json()["duplicate_count"] == 1
            assert sync2.json()["ingested_count"] == 0

            # Check messages list & detail (HTML script stripped, attachments recorded)
            list_resp = client.get("/api/v1/gmail/messages", headers=headers)
            assert list_resp.status_code == 200
            assert list_resp.json()["total"] == 3

            d1 = client.get("/api/v1/gmail/messages/msg-1", headers=headers).json()
            assert d1["sender_verified"] is False
            assert "<script>" not in (d1["body_html_sanitized"] or "")
            assert d1["attachments"][0]["storage_status"] == "STORED"
            assert d1["attachments"][0]["evidence_id"] is not None

            d3 = client.get("/api/v1/gmail/messages/msg-3", headers=headers).json()
            assert d3["attachments"][0]["storage_status"] == "REJECTED"

        # Verify thread-A has 1 conversation and 1 draft (version >= 2), and ZERO official GrievanceRecords
        async def _verify_db_state():
            async with app.state.session_factory() as session:
                conv_count = (await session.execute(select(func.count(ConversationRecord.conversation_id)))).scalar_one()
                draft_count = (await session.execute(select(func.count(GrievanceDraftRecord.draft_id)))).scalar_one()
                griev_count = (await session.execute(select(func.count(GrievanceRecord.grievance_id)))).scalar_one()
                assert conv_count == 2
                assert draft_count == 2
                assert griev_count == 0

        import asyncio

        asyncio.run(_verify_db_state())


def test_gmail_history_404_recovery_and_llm_retry(tmp_path: Path) -> None:
    settings = _build_test_settings(tmp_path)
    app = create_app(settings)

    with TestClient(app) as client:
        _mock_ai_runtime(app, fail_llm=False)
        orig_handler = app.state.conversation_manager.handle_text_or_transcript
        app.state.conversation_manager.handle_text_or_transcript = AsyncMock(
            side_effect=RuntimeError("Ollama unavailable")
        )
        gmail_client = app.state.gmail_client
        gmail_client.exchange_code = AsyncMock(
            return_value=OAuthTokenBundle(
                access_token="ya29.fake",
                refresh_token="1//fake",
                scopes=["https://www.googleapis.com/auth/gmail.readonly"],
            )
        )
        gmail_client.get_profile = AsyncMock(
            return_value={"emailAddress": "thecoresapiens@gmail.com", "historyId": "900"}
        )
        gmail_client.refresh_access_token = AsyncMock(return_value="ya29.refreshed")

        state = client.get("/api/v1/gmail/oauth/start").json()["state"]
        assert client.get(f"/api/v1/gmail/oauth/callback?code=ok&state={state}").status_code == 200

        # History API returns 404 -> falls back to profile + messages.list(INBOX)
        gmail_client.list_history = AsyncMock(side_effect=GmailHistoryExpiredError("expired"))
        gmail_client.list_inbox_messages = AsyncMock(return_value={"messages": [{"id": "msg-retry-1"}]})
        gmail_client.get_message = AsyncMock(
            return_value=_make_raw_gmail_message(
                msg_id="msg-retry-1",
                thread_id="thread-retry",
                plain_body="Water supply contaminated in Ward 12.",
            )
        )

        from unittest.mock import patch
        with patch(
            "app.failures.auth.fetch_supabase_user",
            new=AsyncMock(
                return_value={
                    "id": "op-gmail-admin-1",
                    "email": "admin@cipher.gov.in",
                    "email_confirmed_at": "2026-01-01T00:00:00Z",
                    "app_metadata": {"cipher_role": "admin"},
                }
            ),
        ):
            headers = {"Authorization": "Bearer verified-admin-jwt"}
            sync_res = client.post("/api/v1/gmail/sync", headers=headers)
            assert sync_res.status_code == 200
            assert sync_res.json()["sync_mode"] == "history_reset_resync"
            assert sync_res.json()["failed_count"] == 1

            detail_failed = client.get("/api/v1/gmail/messages/msg-retry-1", headers=headers).json()
            assert detail_failed["processing_status"] == "AI_FAILED"

            # Now recover intake LLM handler and retry
            app.state.conversation_manager.handle_text_or_transcript = orig_handler
            retry_res = client.post("/api/v1/gmail/messages/msg-retry-1/retry", headers=headers)
            assert retry_res.status_code == 200
            assert retry_res.json()["processing_status"] == "AI_COMPLETED"


def test_gmail_auth_expired_status_and_system_test_exclusion(tmp_path: Path) -> None:
    from unittest.mock import patch
    from app.gmail.exceptions import GmailOAuthError

    settings = _build_test_settings(tmp_path)
    app = create_app(settings)
    with TestClient(app) as client:
        gmail_client = app.state.gmail_client
        gmail_client.exchange_code = AsyncMock(
            return_value=OAuthTokenBundle(
                access_token="ya29.fake",
                refresh_token="1//fake-refresh",
                scopes=["https://www.googleapis.com/auth/gmail.modify"],
            )
        )
        gmail_client.get_profile = AsyncMock(
            return_value={"emailAddress": "thecoresapiens@gmail.com", "historyId": "900"}
        )
        state = client.get("/api/v1/gmail/oauth/start").json()["state"]
        assert client.get(f"/api/v1/gmail/oauth/callback?code=ok&state={state}").status_code == 200

        # 1. [CIPHER SYSTEM TEST] email is persisted with SYSTEM_TEST_VERIFIED and creates zero grievances/conversations
        gmail_client.refresh_access_token = AsyncMock(return_value="ya29.valid")
        gmail_client.list_history = AsyncMock(
            return_value={
                "historyId": "901",
                "history": [{"messagesAdded": [{"message": {"id": "msg-sys-test", "labelIds": ["INBOX"]}}]}],
            }
        )
        gmail_client.get_message = AsyncMock(
            return_value=_make_raw_gmail_message(
                msg_id="msg-sys-test",
                thread_id="thread-sys-test",
                subject="[CIPHER SYSTEM TEST] Official Gmail Integration Verification",
                plain_body="Synthetic test only. Not a real citizen grievance.",
            )
        )
        with patch(
            "app.failures.auth.fetch_supabase_user",
            new=AsyncMock(
                return_value={
                    "id": "op-gmail-admin-2",
                    "email": "admin@cipher.gov.in",
                    "email_confirmed_at": "2026-01-01T00:00:00Z",
                    "app_metadata": {"cipher_role": "admin"},
                }
            ),
        ):
            headers = {"Authorization": "Bearer verified-admin-jwt"}
            sync_res = client.post("/api/v1/gmail/sync", headers=headers)
            assert sync_res.status_code == 200
            detail = client.get("/api/v1/gmail/messages/msg-sys-test", headers=headers).json()
            assert detail["processing_status"] == "SYSTEM_TEST_VERIFIED"

        async def _check_zero_conv():
            async with app.state.session_factory() as s:
                convs = (await s.execute(select(ConversationRecord))).scalars().all()
                grievs = (await s.execute(select(GrievanceRecord))).scalars().all()
                assert len(convs) == 0
                assert len(grievs) == 0

        asyncio.run(_check_zero_conv())

        # 2. Expired/revoked refresh token transitions account status to AUTH_EXPIRED
        gmail_client.refresh_access_token = AsyncMock(side_effect=GmailOAuthError("invalid_grant"))
        with pytest.raises(GmailOAuthError):
            async def _run_sync_fail():
                async with app.state.session_factory() as s:
                    try:
                        await app.state.gmail_sync_service.sync_mailbox(s)
                    except GmailOAuthError:
                        await s.commit()
                        raise

            asyncio.run(_run_sync_fail())

        async def _check_auth_expired():
            async with app.state.session_factory() as s:
                acc = (await s.execute(select(GmailAccountRecord))).scalar_one()
                assert acc.last_sync_status == "AUTH_EXPIRED"

        asyncio.run(_check_auth_expired())
