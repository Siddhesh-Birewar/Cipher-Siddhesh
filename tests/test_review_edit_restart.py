"""Comprehensive tests for grievance review, specific field editing, and start-again flows."""

import json
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select

from app.classification.classifier import CrimeClassifier
from app.classification.taxonomy_loader import load_taxonomy_bundle
from app.conversation.manager import ConversationManager
from app.db.database import create_engine_and_sessionmaker, init_db
from app.db.models import AuditEventRecord, ConversationRecord, EvidenceRecord, GrievanceRecord
from app.evidence.service import EvidenceService
from app.intake.question_engine import DynamicQuestionEngine
from app.intake.voice import TranscriptionResult, VoiceService
from app.storage.local_private import LocalPrivateStorage
from app.telegram.adapter import TelegramAdapter
from app.telegram.client import TelegramClient
from app.telegram.rate_limit import SlidingWindowRateLimiter


class _VoiceCorrectionSTT:
    def __init__(self, text: str) -> None:
        self._text = text

    async def transcribe(self, audio_bytes: bytes, mime_type: str, language_hint: str) -> TranscriptionResult:
        return TranscriptionResult(
            available=True,
            transcript=self._text,
            detected_language=language_hint,
            confidence=0.95,
            provider="mock_stt",
        )


def _mock_transport(sent: list[dict], file_bytes: bytes = b"%PDF-1.4\nadditional-evidence") -> httpx.MockTransport:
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
        return httpx.Response(404, json={"ok": False})

    return httpx.MockTransport(handler)


def _make_adapter(
    tmp_path: Path,
    session_factory,
    sent: list[dict],
    *,
    stt_text: str | None = None,
) -> tuple[TelegramAdapter, httpx.AsyncClient]:
    http_client = httpx.AsyncClient(transport=_mock_transport(sent))
    tg_client = TelegramClient(bot_token="9198862030:TEST_TOKEN_SECRET_VALUE_12345", http_client=http_client)
    bundle = load_taxonomy_bundle(str(tmp_path / "missing_t"), str(tmp_path / "missing_r"))
    ev = EvidenceService(storage=LocalPrivateStorage(str(tmp_path / "ev"), "secret"))
    voice = VoiceService(
        stt_provider_name="mock" if stt_text else "none",
        stt_provider=_VoiceCorrectionSTT(stt_text) if stt_text else None,
    )
    conv = ConversationManager(
        classifier=CrimeClassifier(taxonomy_bundle=bundle),
        question_engine=DynamicQuestionEngine(taxonomy_bundle=bundle),
        evidence_service=ev,
    )
    adapter = TelegramAdapter(
        client=tg_client,
        conversation_manager=conv,
        evidence_service=ev,
        voice_service=voice,
        session_factory=session_factory,
        max_media_size_bytes=5 * 1024 * 1024,
        rate_limiter=SlidingWindowRateLimiter(100),
    )
    return adapter, http_client


async def _drive_to_draft_ready(adapter: TelegramAdapter, *, chat_id: int = 500, lang_code: str = "en", uid_start: int = 1) -> int:
    uid = uid_start
    steps = [
        {"update_id": uid, "message": {"message_id": uid, "from": {"id": chat_id}, "chat": {"id": chat_id, "type": "private"}, "text": "/start"}},
        {"update_id": uid + 1, "callback_query": {"id": f"c{uid+1}", "from": {"id": chat_id}, "message": {"message_id": uid + 1, "chat": {"id": chat_id, "type": "private"}}, "data": f"lang:{lang_code}"}},
        {"update_id": uid + 2, "message": {"message_id": uid + 2, "from": {"id": chat_id}, "chat": {"id": chat_id, "type": "private"}, "text": "Rahul Sharma"}},
        {"update_id": uid + 3, "message": {"message_id": uid + 3, "from": {"id": chat_id}, "chat": {"id": chat_id, "type": "private"}, "text": "rahul@example.com"}},
        {"update_id": uid + 4, "message": {"message_id": uid + 4, "from": {"id": chat_id}, "chat": {"id": chat_id, "type": "private"}, "text": "Someone cheated me of Rs 25000 via UPI in Pune."}},
    ]
    for s in steps:
        await adapter.process_update(s)
    uid += 5
    # If classification confirmation is prompted (English), confirm it
    if lang_code == "en":
        await adapter.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": chat_id}, "message": {"message_id": uid, "chat": {"id": chat_id, "type": "private"}}, "data": "clf:yes"}})
        uid += 1
    # Answer incident_datetime
    await adapter.process_update({"update_id": uid, "message": {"message_id": uid, "from": {"id": chat_id}, "chat": {"id": chat_id, "type": "private"}, "text": "Yesterday 4 PM"}})
    uid += 1
    # Skip is_ongoing
    await adapter.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": chat_id}, "message": {"message_id": uid, "chat": {"id": chat_id, "type": "private"}}, "data": "skip:unknown"}})
    uid += 1
    if lang_code == "en":
        # payment_platform
        await adapter.process_update({"update_id": uid, "message": {"message_id": uid, "from": {"id": chat_id}, "chat": {"id": chat_id, "type": "private"}, "text": "Google Pay"}})
        uid += 1
        # skip transaction_reference
        await adapter.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": chat_id}, "message": {"message_id": uid, "chat": {"id": chat_id, "type": "private"}}, "data": "skip:unknown"}})
        uid += 1
    # Move to review screen
    await adapter.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": chat_id}, "message": {"message_id": uid, "chat": {"id": chat_id, "type": "private"}}, "data": "evidence:done"}})
    return uid + 1


@pytest.mark.asyncio
async def test_multi_field_editing_voice_restart_and_resume(tmp_path: Path) -> None:
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'edit_test.db'}"
    engine, session_factory = create_engine_and_sessionmaker(db_url)
    await init_db(engine)
    sent: list[dict] = []
    adapter, http_client = _make_adapter(tmp_path, session_factory, sent, stt_text="Mumbai, Andheri West")

    try:
        uid = await _drive_to_draft_ready(adapter, chat_id=501, lang_code="en", uid_start=100)
        review_msg = sent[-1]
        assert "Rahul Sharma" in review_msg["text"]
        assert "rahul@example.com (UNVERIFIED)" in review_msg["text"]
        btn_texts = [b["text"] for row in review_msg["reply_markup"]["inline_keyboard"] for b in row]
        assert any("Confirm" in t for t in btn_texts)
        assert any("Edit Information" in t for t in btn_texts)
        assert any("Start Again" in t for t in btn_texts)

        # Edit 1: Full Name
        await adapter.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "confirm:edit"}})
        uid += 1
        assert "What information would you like to change" in sent[-1]["text"]

        await adapter.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "editfield:citizen_name"}})
        uid += 1
        await adapter.process_update({"update_id": uid, "message": {"message_id": uid, "from": {"id": 501}, "chat": {"id": 501}, "text": "Rahul Verma"}})
        uid += 1
        assert "Would you like to change anything else" in sent[-1]["text"]

        # Edit 2: Email Address
        await adapter.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "confirm:edit"}})
        uid += 1
        await adapter.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "editfield:citizen_email"}})
        uid += 1
        await adapter.process_update({"update_id": uid, "message": {"message_id": uid, "from": {"id": 501}, "chat": {"id": 501}, "text": "rahul.verma@example.com"}})
        uid += 1

        # Edit 3: Incident Location via VOICE note!
        await adapter.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "confirm:edit"}})
        uid += 1
        await adapter.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "editfield:incident_location"}})
        uid += 1
        await adapter.process_update({"update_id": uid, "message": {"message_id": uid, "from": {"id": 501}, "chat": {"id": 501}, "voice": {"file_id": "voice_loc", "file_unique_id": "uvl", "mime_type": "audio/ogg", "file_size": 27}}})
        uid += 1
        assert "Mumbai, Andheri West" in sent[-1]["text"]

        # Simulate backend restart mid-editing: create a fresh adapter instance against the same DB
        await http_client.aclose()
        adapter2, http_client2 = _make_adapter(tmp_path, session_factory, sent)
        try:
            # Edit 4: Incident Date
            await adapter2.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "confirm:edit"}})
            uid += 1
            await adapter2.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "editfield:incident_datetime"}})
            uid += 1
            await adapter2.process_update({"update_id": uid, "message": {"message_id": uid, "from": {"id": 501}, "chat": {"id": 501}, "text": "2026-12-04 16:30"}})
            uid += 1

            # Edit 5: Incident Description (re-evaluates classification)
            await adapter2.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "confirm:edit"}})
            uid += 1
            await adapter2.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "editfield:incident_description"}})
            uid += 1
            await adapter2.process_update({"update_id": uid, "message": {"message_id": uid, "from": {"id": 501}, "chat": {"id": 501}, "text": "My email account was hacked and unauthorized UPI fraud occurred."}})
            uid += 1

            # Edit 6: Crime Category
            await adapter2.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "confirm:edit"}})
            uid += 1
            await adapter2.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "editfield:classification"}})
            uid += 1
            await adapter2.process_update({"update_id": uid, "message": {"message_id": uid, "from": {"id": 501}, "chat": {"id": 501}, "text": "Account compromise and UPI fraud"}})
            uid += 1

            # Edit 7: Upload additional PDF evidence
            await adapter2.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "confirm:edit"}})
            uid += 1
            await adapter2.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "editfield:evidence"}})
            uid += 1
            await adapter2.process_update({"update_id": uid, "message": {"message_id": uid, "from": {"id": 501}, "chat": {"id": 501}, "document": {"file_id": "doc_extra", "file_unique_id": "udx", "file_name": "bank_stmt.pdf", "mime_type": "application/pdf", "file_size": 27}}})
            uid += 1

            # Test Back to Grievance Summary from Edit Field Selection
            await adapter2.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "confirm:edit"}})
            uid += 1
            await adapter2.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "edit:review"}})
            uid += 1
            updated_summary = sent[-1]["text"]
            assert "Rahul Verma" in updated_summary
            assert "rahul.verma@example.com (UNVERIFIED)" in updated_summary
            assert "Mumbai, Andheri West" in updated_summary
            assert "2026-12-04 16:30" in updated_summary
            assert "bank_stmt.pdf" in updated_summary

            # Test Start Again -> Cancel (Keep Current Draft)
            await adapter2.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "confirm:restart"}})
            uid += 1
            assert "Are you sure you want to start a new grievance" in sent[-1]["text"]
            await adapter2.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "restart:no"}})
            uid += 1
            assert "Rahul Verma" in sent[-1]["text"]

            # Test Final Confirmation + Repeated Confirmation Callback (Idempotent)
            r_sub1 = await adapter2.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "confirm:submit"}})
            uid += 1
            r_sub2 = await adapter2.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 501}, "message": {"message_id": uid, "chat": {"id": 501}}, "data": "confirm:submit"}})
            assert r_sub1["grievance_id"] == r_sub2["grievance_id"]

            async with session_factory() as session:
                grievances = (await session.execute(select(GrievanceRecord))).scalars().all()
                assert len(grievances) == 1
                conv = (await session.execute(select(ConversationRecord).where(ConversationRecord.grievance_id.is_not(None)))).scalar_one()
                history = json.loads(conv.change_history_json or "[]")
                assert len(history) >= 6
        finally:
            await http_client2.aclose()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_start_again_confirmed_in_marathi_preserves_language_and_evidence(tmp_path: Path) -> None:
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'restart_mr.db'}"
    engine, session_factory = create_engine_and_sessionmaker(db_url)
    await init_db(engine)
    sent: list[dict] = []
    adapter, http_client = _make_adapter(tmp_path, session_factory, sent)

    try:
        uid = await _drive_to_draft_ready(adapter, chat_id=700, lang_code="mr", uid_start=300)
        assert "तुमचा तक्रार मसुदा तयार आहे" in sent[-1]["text"]

        # Edit name in Marathi
        await adapter.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 700}, "message": {"message_id": uid, "chat": {"id": 700}}, "data": "confirm:edit"}})
        uid += 1
        assert "कोणती माहिती बदलायची" in sent[-1]["text"]
        await adapter.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 700}, "message": {"message_id": uid, "chat": {"id": 700}}, "data": "editfield:citizen_name"}})
        uid += 1
        await adapter.process_update({"update_id": uid, "message": {"message_id": uid, "from": {"id": 700}, "chat": {"id": 700}, "text": "राहुल पाटील"}})
        uid += 1
        assert "तुमची माहिती अपडेट केली आहे" in sent[-1]["text"]

        # Start Again -> Confirm in Marathi
        await adapter.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 700}, "message": {"message_id": uid, "chat": {"id": 700}}, "data": "confirm:restart"}})
        uid += 1
        assert "खरोखर नवीन तक्रार सुरू करायची" in sent[-1]["text"]

        await adapter.process_update({"update_id": uid, "callback_query": {"id": f"c{uid}", "from": {"id": 700}, "message": {"message_id": uid, "chat": {"id": 700}}, "data": "restart:yes"}})
        assert "CIPHER नागरिक तक्रार सहाय्यामध्ये आपले स्वागत आहे" in sent[-1]["text"]

        async with session_factory() as session:
            conv = (await session.execute(select(ConversationRecord))).scalar_one()
            assert conv.preferred_language == "Marathi"
            assert conv.citizen_name is None
            assert conv.state == "welcome"
            audits = (await session.execute(select(AuditEventRecord).where(AuditEventRecord.event_type == "draft_abandoned"))).scalars().all()
            assert len(audits) == 1
    finally:
        await http_client.aclose()
        await engine.dispose()
