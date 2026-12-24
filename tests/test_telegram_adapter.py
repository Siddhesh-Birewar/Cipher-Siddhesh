"""Integration tests for upgraded TelegramAdapter, DB persistence, media, and webhook security."""

import json
import logging
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.classification.classifier import CrimeClassifier
from app.classification.taxonomy_loader import load_taxonomy_bundle
from app.config import Settings
from app.conversation.manager import ConversationManager
from app.db.database import create_engine_and_sessionmaker, init_db
from app.db.models import ConversationRecord, EvidenceRecord, GrievanceRecord, TelegramUpdateRecord
from app.evidence.service import EvidenceService
from app.intake.question_engine import DynamicQuestionEngine
from app.intake.voice import TranscriptionResult, VoiceService
from app.logging_config import RedactingFilter
from app.main import create_app
from app.notifications.i18n import LANGUAGES
from app.storage.local_private import LocalPrivateStorage
from app.telegram.adapter import TelegramAdapter
from app.telegram.client import TelegramClient
from app.telegram.rate_limit import SlidingWindowRateLimiter


class _MockSTT:
    async def transcribe(self, audio_bytes: bytes, mime_type: str, language_hint: str) -> TranscriptionResult:
        return TranscriptionResult(
            available=True,
            transcript="Someone cheated me of Rs 25000 on Google Pay in Pune yesterday.",
            detected_language="English",
            confidence=0.94,
            provider="mock_stt",
        )


def _make_mock_transport(
    sent_messages: list[dict],
    fail_send: bool = False,
    file_bytes: bytes = b"%PDF-1.4\nmock-pdf-content",
) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("/getMe"):
            return httpx.Response(
                200,
                json={"ok": True, "result": {"id": 9198862030, "username": "CIPHER_Intake_Bot"}},
            )
        if url.endswith("/sendMessage"):
            if fail_send:
                return httpx.Response(500, json={"ok": False, "description": "Telegram down"})
            body = json.loads(request.content.decode("utf-8"))
            sent_messages.append(body)
            return httpx.Response(200, json={"ok": True, "result": {"message_id": 999}})
        if url.endswith("/answerCallbackQuery"):
            return httpx.Response(200, json={"ok": True, "result": True})
        if url.endswith("/getFile"):
            body = json.loads(request.content.decode("utf-8"))
            fid = body.get("file_id", "unknown")
            ext = "jpg" if "photo" in fid else ("pdf" if "doc" in fid else "ogg")
            return httpx.Response(
                200,
                json={
                    "ok": True,
                    "result": {"file_id": fid, "file_size": len(file_bytes), "file_path": f"files/{fid}.{ext}"},
                },
            )
        if "/file/bot" in url:
            return httpx.Response(200, content=file_bytes)
        return httpx.Response(404, json={"ok": False, "description": "Not found"})

    return httpx.MockTransport(handler)


def _build_adapter(
    tmp_path: Path,
    tg_client: TelegramClient,
    session_factory,
    *,
    with_stt: bool = False,
) -> TelegramAdapter:
    bundle = load_taxonomy_bundle(str(tmp_path / "missing_tax"), str(tmp_path / "missing_rep"))
    classifier = CrimeClassifier(taxonomy_bundle=bundle)
    q_engine = DynamicQuestionEngine(taxonomy_bundle=bundle)
    storage = LocalPrivateStorage(base_dir=str(tmp_path / "private_ev"), signing_secret="test-secret-key")
    ev_service = EvidenceService(storage=storage)
    voice_service = VoiceService(
        stt_provider_name="mock" if with_stt else "none",
        stt_provider=_MockSTT() if with_stt else None,
    )
    conv_mgr = ConversationManager(
        classifier=classifier,
        question_engine=q_engine,
        evidence_service=ev_service,
    )
    return TelegramAdapter(
        client=tg_client,
        conversation_manager=conv_mgr,
        evidence_service=ev_service,
        voice_service=voice_service,
        session_factory=session_factory,
        max_media_size_bytes=5 * 1024 * 1024,
        rate_limiter=SlidingWindowRateLimiter(max_per_minute=50),
    )


@pytest.mark.asyncio
async def test_full_conversational_grievance_flow(tmp_path: Path) -> None:
    db_path = tmp_path / "conv_test.db"
    sent_messages: list[dict] = []
    http_client = httpx.AsyncClient(transport=_make_mock_transport(sent_messages))
    tg_client = TelegramClient(bot_token="9198862030:TEST_TOKEN_SECRET_VALUE_12345", http_client=http_client)
    engine, session_factory = create_engine_and_sessionmaker(f"sqlite+aiosqlite:///{db_path}")
    await init_db(engine)
    adapter = _build_adapter(tmp_path, tg_client, session_factory, with_stt=True)

    try:
        # 1. /start welcome + inline keyboard
        r1 = await adapter.process_update({
            "update_id": 201,
            "message": {"message_id": 1, "from": {"id": 111}, "chat": {"id": 222, "type": "private"}, "text": "/start"},
        })
        assert r1["status"] == "responded"
        assert "CIPHER Citizen Grievance Assistance" in sent_messages[-1]["text"]
        assert "reply_markup" in sent_messages[-1]

        # 2. Select language callback (Marathi) -> asks for full name in Marathi
        r2 = await adapter.process_update({
            "update_id": 202,
            "callback_query": {
                "id": "cq-1",
                "from": {"id": 111},
                "message": {"message_id": 2, "chat": {"id": 222, "type": "private"}},
                "data": "lang:mr",
            },
        })
        assert r2["status"] == "responded"
        assert "मराठी" in sent_messages[-1]["text"]

        # Switch back to English mid-conversation without losing draft
        await adapter.process_update({
            "update_id": 203,
            "callback_query": {
                "id": "cq-2",
                "from": {"id": 111},
                "message": {"message_id": 3, "chat": {"id": 222, "type": "private"}},
                "data": "lang:en",
            },
        })

        # 3. Provide Name & Email (with invalid email validation first)
        await adapter.process_update({
            "update_id": 204,
            "message": {"message_id": 4, "from": {"id": 111}, "chat": {"id": 222, "type": "private"}, "text": "Rahul Sharma"},
        })
        assert "email address" in sent_messages[-1]["text"].lower()

        await adapter.process_update({
            "update_id": 205,
            "message": {"message_id": 5, "from": {"id": 111}, "chat": {"id": 222, "type": "private"}, "text": "not-an-email"},
        })
        assert "valid email" in sent_messages[-1]["text"].lower()

        await adapter.process_update({
            "update_id": 206,
            "message": {"message_id": 6, "from": {"id": 111}, "chat": {"id": 222, "type": "private"}, "text": "rahul@example.com"},
        })
        assert "describe the incident" in sent_messages[-1]["text"].lower()

        # 4. Voice note intake -> STT transcript -> classification proposal
        await adapter.process_update({
            "update_id": 207,
            "message": {
                "message_id": 7,
                "from": {"id": 111},
                "chat": {"id": 222, "type": "private"},
                "voice": {"file_id": "voice_1", "file_unique_id": "uv1", "mime_type": "audio/ogg", "file_size": 23},
            },
        })
        assert "Online Financial Fraud" in sent_messages[-1]["text"]

        # 5. Confirm classification -> dynamic question (incident_datetime)
        await adapter.process_update({
            "update_id": 208,
            "callback_query": {
                "id": "cq-3",
                "from": {"id": 111},
                "message": {"message_id": 8, "chat": {"id": 222, "type": "private"}},
                "data": "clf:yes",
            },
        })
        assert "when did this incident occur" in sent_messages[-1]["text"].lower()

        # Answer dynamic questions
        await adapter.process_update({
            "update_id": 209,
            "message": {"message_id": 9, "from": {"id": 111}, "chat": {"id": 222, "type": "private"}, "text": "Yesterday 4 PM"},
        })
        # Next question: is_ongoing -> skip
        await adapter.process_update({
            "update_id": 210,
            "callback_query": {
                "id": "cq-4",
                "from": {"id": 111},
                "message": {"message_id": 10, "chat": {"id": 222, "type": "private"}},
                "data": "skip:unknown",
            },
        })
        # Payment platform
        await adapter.process_update({
            "update_id": 211,
            "message": {"message_id": 11, "from": {"id": 111}, "chat": {"id": 222, "type": "private"}, "text": "Google Pay"},
        })
        # Transaction reference -> skip
        await adapter.process_update({
            "update_id": 212,
            "callback_query": {
                "id": "cq-5",
                "from": {"id": 111},
                "message": {"message_id": 12, "chat": {"id": 222, "type": "private"}},
                "data": "skip:unknown",
            },
        })
        assert "upload supporting evidence" in sent_messages[-1]["text"].lower()

        # 6. Upload PDF evidence
        await adapter.process_update({
            "update_id": 213,
            "message": {
                "message_id": 13,
                "from": {"id": 111},
                "chat": {"id": 222, "type": "private"},
                "document": {
                    "file_id": "doc_1",
                    "file_unique_id": "ud1",
                    "file_name": "receipt.pdf",
                    "mime_type": "application/pdf",
                    "file_size": 23,
                },
            },
        })
        assert "stored securely" in sent_messages[-1]["text"].lower()

        # 7. Request read-back
        await adapter.process_update({
            "update_id": 214,
            "callback_query": {
                "id": "cq-6",
                "from": {"id": 111},
                "message": {"message_id": 14, "chat": {"id": 222, "type": "private"}},
                "data": "evidence:done",
            },
        })
        assert "Rahul Sharma" in sent_messages[-1]["text"]
        assert "rahul@example.com (UNVERIFIED)" in sent_messages[-1]["text"]

        # 8. Confirm submission + idempotency check on duplicate confirmation
        r_sub1 = await adapter.process_update({
            "update_id": 215,
            "callback_query": {
                "id": "cq-7",
                "from": {"id": 111},
                "message": {"message_id": 15, "chat": {"id": 222, "type": "private"}},
                "data": "confirm:submit",
            },
        })
        assert r_sub1["grievance_id"].startswith("CIPHER-")

        # Duplicate update_id skipped
        r_dup = await adapter.process_update({
            "update_id": 215,
            "callback_query": {
                "id": "cq-7",
                "from": {"id": 111},
                "message": {"message_id": 15, "chat": {"id": 222, "type": "private"}},
                "data": "confirm:submit",
            },
        })
        assert r_dup["status"] == "duplicate"

        async with session_factory() as session:
            grievances = (await session.execute(select(GrievanceRecord))).scalars().all()
            assert len(grievances) == 1
            assert grievances[0].citizen_name == "Rahul Sharma"
            assert grievances[0].email_verification_status == "UNVERIFIED"
            assert grievances[0].group_id == "ONLINE_FINANCIAL_FRAUD"
            assert grievances[0].subgroup_id is None

            ev_rows = (await session.execute(select(EvidenceRecord))).scalars().all()
            assert len(ev_rows) == 2
            assert all(e.grievance_id == grievances[0].grievance_id for e in ev_rows)
    finally:
        await http_client.aclose()
        await engine.dispose()


@pytest.mark.asyncio
async def test_outgoing_failure_handled_gracefully(tmp_path: Path) -> None:
    db_path = tmp_path / "fail_test.db"
    http_client = httpx.AsyncClient(transport=_make_mock_transport([], fail_send=True))
    tg_client = TelegramClient(bot_token="9198862030:TEST_TOKEN_SECRET_VALUE_12345", http_client=http_client)
    engine, session_factory = create_engine_and_sessionmaker(f"sqlite+aiosqlite:///{db_path}")
    await init_db(engine)
    adapter = _build_adapter(tmp_path, tg_client, session_factory)

    try:
        res = await adapter.process_update({
            "update_id": 501,
            "message": {"message_id": 1, "from": {"id": 11}, "chat": {"id": 22, "type": "private"}, "text": "/start"},
        })
        assert res["status"] == "failed"
    finally:
        await http_client.aclose()
        await engine.dispose()


def test_webhook_secret_verification_and_redacted_logging(tmp_path: Path) -> None:
    secret_token = "9198862030:SECRET_TOKEN_NEVER_LOGGED_999"
    redactor = RedactingFilter(secrets=[secret_token])
    rec = logging.LogRecord("test", logging.INFO, "", 0, f"https://api.telegram.org/bot{secret_token}/getMe", (), None)
    redactor.filter(rec)
    assert secret_token not in rec.msg
    assert "[REDACTED_TOKEN]" in rec.msg

    settings = Settings(
        telegram_bot_token=None,
        telegram_webhook_secret="my-webhook-secret",
        telegram_mode="webhook",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'wh.db'}",
    )
    app = create_app(settings=settings)
    with TestClient(app) as client:
        resp_forbidden = client.post(
            "/telegram/webhook",
            json={"update_id": 1},
            headers={"X-Telegram-Bot-Api-Secret-Token": "wrong-secret"},
        )
        assert resp_forbidden.status_code == 403
