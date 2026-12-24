"""Automated tests for offline AI runtime guards, LangGraph orchestrator, and notifications."""

import json
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select

from app.ai_runtime.inference_scheduler import InferenceQueueFullError, InferenceScheduler
from app.ai_runtime.ollama_client import OllamaQwenClient
from app.ai_runtime.whisper_service import WhisperSmallService
from app.classification.classifier import CrimeClassifier
from app.config import Settings
from app.conversation.manager import ConversationManager
from app.db.database import create_engine_and_sessionmaker, init_db
from app.db.models import OrchestratorOutboxRecord, TelegramNotificationRecord
from app.intake.question_engine import DynamicQuestionEngine
from app.notifications.dispatcher import DownstreamNotificationDispatcher
from app.orchestrator.master_graph import MasterOrchestrator
from app.telegram.client import TelegramClient


def test_strict_model_guards_qwen3_8b_and_whisper_small() -> None:
    with pytest.raises(ValueError):
        OllamaQwenClient(model="qwen3:4b")
    with pytest.raises(ValueError):
        OllamaQwenClient(model="llama3:8b")
    with pytest.raises(ValueError):
        WhisperSmallService(model_name="small.en")
    with pytest.raises(ValueError):
        WhisperSmallService(model_name="large-v3")
    with pytest.raises(ValueError):
        Settings(ollama_chat_model="qwen3:4b", telegram_bot_token=None)
    with pytest.raises(ValueError):
        Settings(whisper_model="large-v3", telegram_bot_token=None)


@pytest.mark.asyncio
async def test_ollama_qwen3_8b_structured_extraction_mocked() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        assert body["model"] == "qwen3:8b"
        assert body["options"]["num_ctx"] == 4096
        return httpx.Response(
            200,
            json={
                "message": {
                    "content": json.dumps(
                        {
                            "intent": "grievance_report",
                            "incident_summary": "UPI fraud of Rs 25000 via Google Pay in Pune.",
                            "incident_datetime": "Yesterday 4 PM",
                            "incident_location": "Pune",
                            "platform_or_service": "Google Pay",
                            "financial_loss_amount": "Rs 25000",
                            "provisional_group_id": "ONLINE_FINANCIAL_FRAUD",
                            "missing_fields": ["transaction_reference"],
                        }
                    )
                }
            },
        )

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client = OllamaQwenClient(http_client=http_client)
    try:
        res = await client.extract_grievance_structure(
            complaint_text="Someone cheated me of Rs 25000 on Google Pay in Pune yesterday 4 PM."
        )
        assert res.provisional_group_id == "ONLINE_FINANCIAL_FRAUD"
        assert res.financial_loss_amount == "Rs 25000"
        assert res.incident_location == "Pune"
    finally:
        await http_client.aclose()


@pytest.mark.asyncio
async def test_langgraph_master_orchestrator_selective_routing_and_notifications(tmp_path: Path) -> None:
    sent: list[dict] = []

    def tg_handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/sendMessage"):
            sent.append(json.loads(request.content.decode("utf-8")))
            return httpx.Response(200, json={"ok": True, "result": {"message_id": len(sent)}})
        return httpx.Response(404)

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(tg_handler))
    tg_client = TelegramClient(bot_token="9198862030:TEST_TOKEN_SECRET_VALUE_12345", http_client=http_client)

    classifier = CrimeClassifier()
    orchestrator = MasterOrchestrator(classifier=classifier)
    notifier = DownstreamNotificationDispatcher(client=tg_client)
    conv_mgr = ConversationManager(
        classifier=classifier,
        question_engine=DynamicQuestionEngine(),
        orchestrator=orchestrator,
        notification_dispatcher=notifier,
    )

    engine, session_factory = create_engine_and_sessionmaker(f"sqlite+aiosqlite:///{tmp_path / 'orch.db'}")
    await init_db(engine)
    try:
        async with session_factory() as session:
            await conv_mgr.handle_callback(session, channel="telegram", external_user_id="10", external_chat_id="999", callback_data="lang:en")
            await conv_mgr.handle_text_or_transcript(session, channel="telegram", external_user_id="10", external_chat_id="999", raw_text="Asha Joshi")
            await conv_mgr.handle_text_or_transcript(session, channel="telegram", external_user_id="10", external_chat_id="999", raw_text="asha@example.com")
            await conv_mgr.handle_text_or_transcript(session, channel="telegram", external_user_id="10", external_chat_id="999", raw_text="Someone cheated me of Rs 15000 via UPI in Pune.")
            await conv_mgr.handle_callback(session, channel="telegram", external_user_id="10", external_chat_id="999", callback_data="clf:yes")
            await conv_mgr.handle_text_or_transcript(session, channel="telegram", external_user_id="10", external_chat_id="999", raw_text="Today 10 AM")
            await conv_mgr.handle_callback(session, channel="telegram", external_user_id="10", external_chat_id="999", callback_data="skip:unknown")
            await conv_mgr.handle_text_or_transcript(session, channel="telegram", external_user_id="10", external_chat_id="999", raw_text="PhonePe")
            await conv_mgr.handle_callback(session, channel="telegram", external_user_id="10", external_chat_id="999", callback_data="skip:unknown")
            await conv_mgr.handle_callback(session, channel="telegram", external_user_id="10", external_chat_id="999", callback_data="evidence:done")
            sub = await conv_mgr.handle_callback(session, channel="telegram", external_user_id="10", external_chat_id="999", callback_data="confirm:submit")
            await session.commit()

            assert sub.grievance_id is not None
            outbox_rows = (await session.execute(select(OrchestratorOutboxRecord))).scalars().all()
            assert len(outbox_rows) == 1
            assert outbox_rows[0].status == "DISPATCHED"

            notif_rows = (await session.execute(select(TelegramNotificationRecord))).scalars().all()
            assert len(notif_rows) >= 1
            assert all(n.delivery_status == "DELIVERED" for n in notif_rows)
            assert any(sub.grievance_id in m["text"] for m in sent)
    finally:
        await http_client.aclose()
        await engine.dispose()
