"""Telegram Adapter: idempotency, persistence, evidence, voice, and conversational routing."""

import asyncio
import logging
from collections import defaultdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.conversation.manager import ConversationManager
from app.db.models import TelegramUpdateRecord
from app.evidence.service import EvidenceQuarantineError, EvidenceService
from app.intake.voice import VoiceService
from app.notifications.i18n import t
from app.telegram.client import TelegramAPIError, TelegramClient
from app.telegram.media import MediaValidationError, download_media_bytes
from app.telegram.parser import parse_telegram_update
from app.telegram.rate_limit import SlidingWindowRateLimiter

logger = logging.getLogger(__name__)


class TelegramAdapter:
    """Bridges raw Telegram updates to the CIPHER Conversational Intake Manager."""

    def __init__(
        self,
        *,
        client: TelegramClient,
        conversation_manager: ConversationManager,
        evidence_service: EvidenceService,
        voice_service: VoiceService,
        session_factory: async_sessionmaker[AsyncSession],
        max_media_size_bytes: int,
        rate_limiter: SlidingWindowRateLimiter | None = None,
    ) -> None:
        self._client = client
        self._conv = conversation_manager
        self._evidence = evidence_service
        self._voice = voice_service
        self._session_factory = session_factory
        self._max_media_size_bytes = max_media_size_bytes
        self._rate_limiter = rate_limiter or SlidingWindowRateLimiter()
        self._chat_locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def process_update(self, raw_update: dict[str, Any]) -> dict[str, Any]:
        """Process a single Telegram update idempotently under a per-chat lock."""
        parsed = parse_telegram_update(raw_update)
        if parsed is None:
            return {"status": "ignored", "reason": "unsupported_or_invalid_update"}

        async with self._chat_locks[parsed.telegram_chat_id]:
            return await self._process_parsed_locked(parsed)

    async def _process_parsed_locked(self, parsed: Any) -> dict[str, Any]:

        async with self._session_factory() as session:
            # 1. Idempotency check by update_id
            existing = await session.execute(
                select(TelegramUpdateRecord).where(
                    TelegramUpdateRecord.update_id == parsed.update_id
                )
            )
            if existing.scalar_one_or_none() is not None:
                logger.info("Duplicate Telegram update_id=%s skipped", parsed.update_id)
                return {"status": "duplicate", "update_id": parsed.update_id}

            # 2. Rate limit per chat
            if not self._rate_limiter.allow(parsed.telegram_chat_id):
                logger.warning(
                    "Rate limit exceeded for chat_id=%s update_id=%s",
                    parsed.telegram_chat_id,
                    parsed.update_id,
                )
                return {"status": "rate_limited", "update_id": parsed.update_id}

            # 3. Persist incoming update record immediately
            record = TelegramUpdateRecord(
                update_id=parsed.update_id,
                telegram_user_id=parsed.telegram_user_id,
                telegram_chat_id=parsed.telegram_chat_id,
                message_id=parsed.message_id,
                callback_query_id=parsed.callback_query_id,
                message_type=parsed.message_type,
                original_text=parsed.text or None,
                media_file_id=parsed.media.file_id if parsed.media else None,
                media_unique_id=parsed.media.file_unique_id if parsed.media else None,
                media_mime_type=parsed.media.mime_type if parsed.media else None,
                media_file_name=parsed.media.file_name if parsed.media else None,
                media_file_size=parsed.media.file_size if parsed.media else None,
                processing_status="received",
            )
            session.add(record)
            await session.flush()

            ext_user = str(parsed.telegram_user_id) if parsed.telegram_user_id is not None else None
            ext_chat = str(parsed.telegram_chat_id)
            inline_keyboard: list[list[dict[str, str]]] | None = None

            try:
                # 4. Handle inline-keyboard callback queries
                if parsed.message_type == "callback_query" and parsed.callback_data:
                    if parsed.callback_query_id:
                        try:
                            await self._client.answer_callback_query(parsed.callback_query_id)
                        except TelegramAPIError:
                            pass
                    turn = await self._conv.handle_callback(
                        session,
                        channel="telegram",
                        external_user_id=ext_user,
                        external_chat_id=ext_chat,
                        callback_data=parsed.callback_data,
                    )
                    reply_text = turn.reply_text
                    inline_keyboard = turn.inline_keyboard
                    record.conversation_id = turn.conversation_id
                    record.grievance_id = turn.grievance_id
                    record.selected_response_language = turn.selected_language
                    record.processing_status = "routed"

                # 5. Handle bot commands (/start, /help, /language)
                elif parsed.message_type == "command" and parsed.command:
                    turn = await self._conv.handle_command(
                        session,
                        channel="telegram",
                        external_user_id=ext_user,
                        external_chat_id=ext_chat,
                        command=parsed.command,
                        args=parsed.command_args,
                    )
                    reply_text = turn.reply_text
                    inline_keyboard = turn.inline_keyboard
                    record.conversation_id = turn.conversation_id
                    record.selected_response_language = turn.selected_language
                    record.detected_language = turn.selected_language
                    record.normalized_text = parsed.text
                    record.processing_status = "routed"

                # 6. Handle media / voice / audio / photo / PDF / video
                elif parsed.media is not None:
                    conv = await self._conv.get_or_create_active(
                        session,
                        channel="telegram",
                        external_user_id=ext_user,
                        external_chat_id=ext_chat,
                    )
                    lang_code = conv.preferred_language_code or "en"
                    record.conversation_id = conv.conversation_id
                    record.selected_response_language = conv.preferred_language

                    try:
                        content, safe_name, mime = await download_media_bytes(
                            client=self._client,
                            media=parsed.media,
                            max_size_bytes=self._max_media_size_bytes,
                        )
                        ev_record = await self._evidence.ingest_evidence(
                            session,
                            conversation_id=conv.conversation_id,
                            draft_id=conv.draft_id or conv.conversation_id,
                            evidence_type=parsed.media.media_type,
                            original_filename=safe_name,
                            mime_type=mime,
                            data=content,
                            telegram_message_id=str(parsed.message_id) if parsed.message_id else None,
                            telegram_file_id=parsed.media.file_id,
                            uploaded_by_ref=f"telegram:{ext_user or ext_chat}",
                        )
                        record.media_local_path = ev_record.storage_object_key
                    except (MediaValidationError, EvidenceQuarantineError, TelegramAPIError) as exc:
                        logger.warning(
                            "Evidence rejected/failed for update_id=%s: %s",
                            parsed.update_id,
                            exc,
                        )
                        reply_text = t("evidence_rejected", lang_code, reason=str(exc))
                        await self._send_safe(
                            record,
                            parsed.telegram_chat_id,
                            reply_text,
                            parsed.message_id,
                            None,
                        )
                        await session.commit()
                        return {
                            "status": record.processing_status,
                            "update_id": parsed.update_id,
                            "error": str(exc),
                        }

                    # Voice or audio -> attempt STT transcription
                    if parsed.media.media_type in ("voice", "audio"):
                        stt = await self._voice.transcribe(
                            content,
                            mime_type=mime,
                            language_hint=conv.preferred_language,
                        )
                        if stt.available and stt.transcript.strip():
                            record.raw_transcript = stt.transcript
                            record.detected_language = stt.detected_language
                            await self._evidence.attach_derived_artifact(
                                session,
                                ev_record.evidence_id,
                                artifact_type="transcript",
                                payload={
                                    "raw_transcript": stt.transcript,
                                    "detected_language": stt.detected_language,
                                    "confidence": stt.confidence,
                                    "provider": stt.provider,
                                },
                            )
                            turn = await self._conv.handle_text_or_transcript(
                                session,
                                channel="telegram",
                                external_user_id=ext_user,
                                external_chat_id=ext_chat,
                                raw_text=stt.transcript,
                                provenance_source="VOICE_TRANSCRIBED",
                                update_id=parsed.update_id,
                            )
                            reply_text = (
                                f"{t('voice_ack', lang_code)}\n"
                                f"Transcript ({stt.detected_language}): \"{stt.transcript}\"\n\n"
                                f"{turn.reply_text}"
                            )
                            inline_keyboard = turn.inline_keyboard
                            record.grievance_id = turn.grievance_id
                            record.normalized_text = turn.normalized_text
                        else:
                            reply_text = t("voice_unavailable", lang_code)
                    else:
                        saved_msg = t(
                            "evidence_saved",
                            lang_code,
                            filename=ev_record.original_filename,
                            sha_short=ev_record.sha256_hash[:12],
                        )
                        if parsed.text.strip():
                            turn = await self._conv.handle_text_or_transcript(
                                session,
                                channel="telegram",
                                external_user_id=ext_user,
                                external_chat_id=ext_chat,
                                raw_text=parsed.text,
                                provenance_source="CITIZEN_PROVIDED",
                                update_id=parsed.update_id,
                            )
                            reply_text = f"{saved_msg}\n\n{turn.reply_text}"
                            inline_keyboard = turn.inline_keyboard
                            record.grievance_id = turn.grievance_id
                        elif conv.state == "EDITING_FIELD" and conv.editing_field_key == "evidence":
                            turn = await self._conv.mark_evidence_edit_complete(
                                session,
                                conv,
                                filename=ev_record.original_filename,
                            )
                            reply_text = f"{saved_msg}\n\n{turn.reply_text}"
                            inline_keyboard = turn.inline_keyboard
                        elif conv.state in ("COLLECTING_EVIDENCE", "evidence_prompt"):
                            draft = await self._conv._sync_grievance_draft(
                                session, conv, update_id=parsed.update_id
                            )
                            preview = self._conv._format_live_preview(conv, draft, lang_code)
                            reply_text = f"{saved_msg}\n\n{preview}\n\n{t('evidence_prompt', lang_code)}" if preview else f"{saved_msg}\n\n{t('evidence_prompt', lang_code)}"
                            inline_keyboard = [[
                                {"text": t("btn_review", lang_code), "callback_data": "evidence:done"}
                            ]]
                        else:
                            await self._conv._sync_grievance_draft(
                                session, conv, update_id=parsed.update_id
                            )
                            reply_text = saved_msg

                    record.processing_status = "routed"

                # 7. Handle text messages
                elif parsed.message_type == "text":
                    turn = await self._conv.handle_text_or_transcript(
                        session,
                        channel="telegram",
                        external_user_id=ext_user,
                        external_chat_id=ext_chat,
                        raw_text=parsed.text,
                        provenance_source="CITIZEN_PROVIDED",
                        update_id=parsed.update_id,
                    )
                    reply_text = turn.reply_text
                    inline_keyboard = turn.inline_keyboard
                    record.conversation_id = turn.conversation_id
                    record.grievance_id = turn.grievance_id
                    record.detected_language = turn.detected_language
                    record.selected_response_language = turn.selected_language
                    record.normalized_text = turn.normalized_text
                    record.processing_status = "routed"

                else:
                    reply_text = (
                        "Unsupported message type. Please send text, a voice note, "
                        "a photograph, a PDF document, or use /start."
                    )
                    record.processing_status = "parsed"

                # 8. Send outgoing response via Telegram
                await self._send_safe(
                    record,
                    parsed.telegram_chat_id,
                    reply_text,
                    parsed.message_id,
                    inline_keyboard,
                )
                await session.commit()

                return {
                    "status": record.processing_status,
                    "update_id": parsed.update_id,
                    "conversation_id": record.conversation_id,
                    "grievance_id": record.grievance_id,
                }

            except Exception as exc:  # pragma: no cover - defensive guard
                logger.exception("Unexpected error processing update_id=%s", parsed.update_id)
                record.processing_status = "failed"
                record.error_message = str(exc)
                await session.commit()
                return {
                    "status": "failed",
                    "update_id": parsed.update_id,
                    "error": str(exc),
                }

    async def _send_safe(
        self,
        record: TelegramUpdateRecord,
        chat_id: int,
        text: str,
        reply_to_message_id: int | None,
        inline_keyboard: list[list[dict[str, str]]] | None,
    ) -> None:
        last_exc: Exception | None = None
        for attempt in range(3):
            try:
                await self._client.send_message(
                    chat_id=chat_id,
                    text=text,
                    reply_to_message_id=reply_to_message_id,
                    inline_keyboard=inline_keyboard,
                )
                record.processing_status = "responded"
                return
            except TelegramAPIError as exc:
                last_exc = exc
                if attempt < 2:
                    await asyncio.sleep(0.4 * (attempt + 1))
        logger.error(
            "Failed sending Telegram response for update_id=%s after retries: %s",
            record.update_id,
            last_exc,
        )
        record.processing_status = "failed"
        record.error_message = str(last_exc)
