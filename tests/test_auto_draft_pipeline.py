"""Tests for automatic Qwen3 8B draft generation, progressive updates, and live Telegram previews."""

import json
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select

from app.ai_runtime.model_manager import AIRuntimeManager
from app.ai_runtime.ollama_client import OllamaQwenClient
from app.classification.classifier import CrimeClassifier
from app.config import Settings
from app.conversation.manager import ConversationManager
from app.db.database import create_engine_and_sessionmaker, init_db
from app.db.models import (
    GrievanceDraftRecord,
    GrievanceRecord,
    OrchestratorOutboxRecord,
    TelegramNotificationRecord,
)
from app.evidence.service import EvidenceService
from app.intake.question_engine import DynamicQuestionEngine
from app.intake.voice import TranscriptionResult, VoiceService
from app.notifications.dispatcher import DownstreamNotificationDispatcher
from app.orchestrator.master_graph import MasterOrchestrator
from app.storage.local_private import LocalPrivateStorage
from app.telegram.adapter import TelegramAdapter
from app.telegram.client import TelegramClient
from app.telegram.rate_limit import SlidingWindowRateLimiter


class _MockVoice:
    async def transcribe(self, audio_bytes: bytes, mime_type: str, language_hint: str) -> TranscriptionResult:
        return TranscriptionResult(
            available=True,
            transcript="Yesterday around 4 PM in Pune using Google Pay.",
            detected_language="English",
            confidence=0.95,
            provider="faster-whisper-small-int8",
        )


def _mock_tg(sent: list[dict], file_bytes: bytes = b"%PDF-1.4\nreceipt") -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("/sendMessage"):
            sent.append(json.loads(request.content.decode("utf-8")))
            return httpx.Response(200, json={"ok": True, "result": {"message_id": len(sent)}})
        if url.endswith("/answerCallbackQuery"):
            return httpx.Response(200, json={"ok": True, "result": True})
        if url.endswith("/getFile"):
            fid = json.loads(request.content.decode("utf-8")).get("file_id", "f")
            ext = "ogg" if "voice" in fid else "pdf"
            return httpx.Response(200, json={"ok": True, "result": {"file_id": fid, "file_size": len(file_bytes), "file_path": f"files/{fid}.{ext}"}})
        if "/file/bot" in url:
            return httpx.Response(200, content=file_bytes)
        return httpx.Response(404)

    return httpx.MockTransport(handler)


def _mock_ollama(tmp_path: Path) -> tuple[AIRuntimeManager, httpx.AsyncClient]:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        assert body["model"] == "qwen3:8b"
        msg = body["messages"][-1]["content"]
        if "Google Pay" in msg or "Pune" in msg:
            payload = {
                "intent": "grievance_report",
                "incident_title": "Suspected UPI Financial Fraud",
                "incident_summary": "Suspected UPI fraud of Rs 25000 via Google Pay in Pune.",
                "incident_datetime": "Yesterday around 4 PM",
                "incident_location": "Pune",
                "platform_or_service": "Google Pay",
                "financial_loss_amount": "25000",
                "provisional_group_id": "ONLINE_FINANCIAL_FRAUD",
                "missing_fields": ["transaction_reference"],
            }
        else:
            payload = {
                "intent": "grievance_report",
                "incident_title": "Suspected UPI Financial Fraud",
                "incident_summary": "Citizen reports losing Rs 25000 in an online UPI fraud.",
                "platform_or_service": "UPI",
                "financial_loss_amount": "25000",
                "provisional_group_id": "ONLINE_FINANCIAL_FRAUD",
                "missing_fields": ["incident_datetime", "incident_location"],
            }
        return httpx.Response(200, json={"message": {"content": json.dumps(payload)}})

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    cfg = Settings(telegram_bot_token=None, database_url=f"sqlite+aiosqlite:///{tmp_path / 'unused.db'}")
    mgr = AIRuntimeManager(cfg)
    mgr.ollama = OllamaQwenClient(http_client=http_client)
    return mgr, http_client


@pytest.mark.asyncio
async def test_automatic_progressive_draft_voice_evidence_and_orchestration(tmp_path: Path) -> None:
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'auto_draft.db'}"
    engine, session_factory = create_engine_and_sessionmaker(db_url)
    await init_db(engine)

    sent: list[dict] = []
    tg_http = httpx.AsyncClient(transport=_mock_tg(sent))
    tg_client = TelegramClient(bot_token="9198862030:TEST_TOKEN_SECRET_VALUE_12345", http_client=tg_http)
    ai_mgr, ai_http = _mock_ollama(tmp_path)

    classifier = CrimeClassifier()
    ev_service = EvidenceService(storage=LocalPrivateStorage(str(tmp_path / "ev"), "sec"))
    conv_mgr = ConversationManager(
        classifier=classifier,
        question_engine=DynamicQuestionEngine(),
        evidence_service=ev_service,
        ai_runtime=ai_mgr,
        orchestrator=MasterOrchestrator(classifier=classifier),
        notification_dispatcher=DownstreamNotificationDispatcher(client=tg_client),
    )
    adapter = TelegramAdapter(
        client=tg_client,
        conversation_manager=conv_mgr,
        evidence_service=ev_service,
        voice_service=VoiceService(stt_provider_name="mock", stt_provider=_MockVoice()),
        session_factory=session_factory,
        max_media_size_bytes=5 * 1024 * 1024,
        rate_limiter=SlidingWindowRateLimiter(100),
    )

    try:
        # 1. Citizen sends meaningful text immediately -> Qwen3 8B runs -> Draft v1 saved & preview sent!
        await adapter.process_update({
            "update_id": 1001,
            "message": {
                "message_id": 1,
                "from": {"id": 42},
                "chat": {"id": 42, "type": "private"},
                "text": "I want to report an online UPI fraud. I lost around 25,000 rupees.",
            },
        })
        assert "What I understood so far (Draft v1):" in sent[-1]["text"]
        assert "Suspected UPI Financial Fraud" in sent[-1]["text"]
        assert "25000" in sent[-1]["text"]

        # Duplicate update_id skipped
        dup = await adapter.process_update({
            "update_id": 1001,
            "message": {"message_id": 1, "from": {"id": 42}, "chat": {"id": 42, "type": "private"}, "text": "dup"},
        })
        assert dup["status"] == "duplicate"

        # Provide name & email
        await adapter.process_update({"update_id": 1002, "message": {"message_id": 2, "from": {"id": 42}, "chat": {"id": 42}, "text": "Asha Patil"}})
        await adapter.process_update({"update_id": 1003, "message": {"message_id": 3, "from": {"id": 42}, "chat": {"id": 42}, "text": "asha@example.com"}})

        # 2. Voice message -> Whisper transcribes -> Qwen3 8B updates SAME draft -> preview sent!
        await adapter.process_update({
            "update_id": 1004,
            "message": {
                "message_id": 4,
                "from": {"id": 42},
                "chat": {"id": 42},
                "voice": {"file_id": "voice_1", "file_unique_id": "uv1", "mime_type": "audio/ogg", "file_size": 16},
            },
        })
        assert "What I understood so far (Draft v" in sent[-1]["text"]
        assert "Pune" in sent[-1]["text"]

        # Confirm classification -> skip remaining optional -> upload PDF evidence
        await adapter.process_update({"update_id": 1005, "callback_query": {"id": "c1", "from": {"id": 42}, "message": {"message_id": 5, "chat": {"id": 42}}, "data": "clf:yes"}})
        await adapter.process_update({"update_id": 1006, "callback_query": {"id": "c2", "from": {"id": 42}, "message": {"message_id": 6, "chat": {"id": 42}}, "data": "skip:unknown"}})
        await adapter.process_update({"update_id": 1007, "callback_query": {"id": "c3", "from": {"id": 42}, "message": {"message_id": 7, "chat": {"id": 42}}, "data": "skip:unknown"}})
        await adapter.process_update({
            "update_id": 1008,
            "message": {
                "message_id": 8,
                "from": {"id": 42},
                "chat": {"id": 42},
                "document": {"file_id": "doc_1", "file_unique_id": "ud1", "file_name": "upi_receipt.pdf", "mime_type": "application/pdf", "file_size": 16},
            },
        })
        assert "Evidence attached: 2 file(s)" in sent[-1]["text"]

        # Review & Confirm submission -> 1 GrievanceRecord + Outbox DISPATCHED + Telegram Notifications DELIVERED
        await adapter.process_update({"update_id": 1009, "callback_query": {"id": "c4", "from": {"id": 42}, "message": {"message_id": 9, "chat": {"id": 42}}, "data": "evidence:done"}})
        sub = await adapter.process_update({"update_id": 1010, "callback_query": {"id": "c5", "from": {"id": 42}, "message": {"message_id": 10, "chat": {"id": 42}}, "data": "confirm:submit"}})
        assert sub["grievance_id"].startswith("CIPHER-")

        async with session_factory() as session:
            drafts = (await session.execute(select(GrievanceDraftRecord))).scalars().all()
            assert len(drafts) == 1
            assert drafts[0].draft_version >= 4
            assert drafts[0].processing_status == "CONFIRMED"
            assert drafts[0].citizen_confirmation_status == "CONFIRMED"

            grievances = (await session.execute(select(GrievanceRecord))).scalars().all()
            assert len(grievances) == 1

            outbox = (await session.execute(select(OrchestratorOutboxRecord))).scalars().all()
            assert len(outbox) == 1
            assert outbox[0].status == "DISPATCHED"

            notifs = (await session.execute(select(TelegramNotificationRecord))).scalars().all()
            assert len(notifs) >= 1
            assert all(n.delivery_status == "DELIVERED" for n in notifs)
    finally:
        await tg_http.aclose()
        await ai_http.aclose()
        await engine.dispose()
