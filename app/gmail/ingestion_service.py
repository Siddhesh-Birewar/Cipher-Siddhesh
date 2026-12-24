"""Ingests parsed Gmail messages into CIPHER conversations, drafts, and private evidence."""

import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.conversation.manager import ConversationManager
from app.db.models import ConversationRecord, GmailMessageRecord, GrievanceDraftRecord
from app.evidence.service import EvidenceService
from app.gmail.attachments import ingest_gmail_attachments
from app.gmail.client import GmailAPIClient
from app.gmail.parser import ParsedGmailMessage, parse_gmail_message
from app.governance.security import record_audit_event, sanitize_untrusted_text


class GmailIngestionService:
    """Persists incoming Gmail messages idempotently and routes them through CIPHER intake."""

    def __init__(
        self,
        settings: Settings,
        client: GmailAPIClient,
        conversation_manager: ConversationManager,
        evidence_service: EvidenceService,
    ) -> None:
        self._settings = settings
        self._client = client
        self._conversation_manager = conversation_manager
        self._evidence_service = evidence_service

    async def ingest_raw_message(
        self,
        session: AsyncSession,
        *,
        mailbox_account: str,
        raw_message: dict,
        access_token: str | None,
    ) -> tuple[GmailMessageRecord, bool]:
        """Persist and process one Gmail message idempotently. Returns (record, was_duplicate)."""
        parsed = parse_gmail_message(raw_message)

        existing_stmt = select(GmailMessageRecord).where(
            GmailMessageRecord.mailbox_account == mailbox_account,
            GmailMessageRecord.gmail_message_id == parsed.gmail_message_id,
        )
        existing = (await session.execute(existing_stmt)).scalar_one_or_none()
        if existing is not None:
            return existing, True

        msg_record = GmailMessageRecord(
            mailbox_account=mailbox_account,
            gmail_message_id=parsed.gmail_message_id,
            gmail_thread_id=parsed.gmail_thread_id,
            history_id=parsed.history_id,
            sender_email=parsed.sender_email,
            sender_name=parsed.sender_name,
            sender_verified=False,
            subject=parsed.subject,
            body_text=parsed.body_text,
            body_html_sanitized=parsed.body_html_sanitized,
            snippet=parsed.snippet,
            internal_date=parsed.internal_date,
            header_date=parsed.header_date,
            label_ids_json=json.dumps(parsed.label_ids),
            raw_headers_json=json.dumps(parsed.raw_headers),
            processing_status="RECEIVED",
        )
        session.add(msg_record)
        await session.flush()

        await self._process_persisted_message(
            session,
            msg_record=msg_record,
            parsed=parsed,
            access_token=access_token,
        )
        return msg_record, False

    async def retry_message(
        self,
        session: AsyncSession,
        *,
        msg_record: GmailMessageRecord,
    ) -> GmailMessageRecord:
        """Re-run CIPHER intake/LLM structuring on an existing persisted Gmail message."""
        parsed = ParsedGmailMessage(
            gmail_message_id=msg_record.gmail_message_id,
            gmail_thread_id=msg_record.gmail_thread_id,
            history_id=msg_record.history_id,
            sender_email=msg_record.sender_email,
            sender_name=msg_record.sender_name,
            sender_verified=msg_record.sender_verified,
            subject=msg_record.subject,
            body_text=msg_record.body_text,
            body_html_sanitized=msg_record.body_html_sanitized,
            snippet=msg_record.snippet,
            internal_date=msg_record.internal_date,
            header_date=msg_record.header_date,
            label_ids=json.loads(msg_record.label_ids_json or "[]"),
            raw_headers=json.loads(msg_record.raw_headers_json or "{}"),
            attachments=[],
        )
        await self._process_persisted_message(
            session,
            msg_record=msg_record,
            parsed=parsed,
            access_token=None,
        )
        return msg_record

    async def _resolve_thread_conversation(
        self,
        session: AsyncSession,
        *,
        parsed: ParsedGmailMessage,
    ) -> tuple[ConversationRecord, GrievanceDraftRecord]:
        thread_chat_id = f"gmail_thread:{parsed.gmail_thread_id}"
        sender_ref = parsed.sender_email or "gmail_unverified_sender"

        existing_conv_stmt = (
            select(ConversationRecord)
            .where(
                ConversationRecord.channel == "gmail",
                ConversationRecord.external_chat_id == thread_chat_id,
                ConversationRecord.state != "registered",
            )
            .order_by(ConversationRecord.created_at.desc())
            .limit(1)
        )
        conversation = (await session.execute(existing_conv_stmt)).scalar_one_or_none()
        if conversation is None:
            from app.intake.mandatory_identity import extract_gmail_sender_identity

            sender_id = extract_gmail_sender_identity(
                sender_email=parsed.sender_email,
                sender_verified=bool(parsed.sender_verified),
            )
            prov_init = {}
            if sender_id["email"]:
                prov_init["citizen_email"] = sender_id["provenance"]
                prov_init["email_source"] = sender_id["source"]
            conversation = ConversationRecord(
                conversation_id=f"conv-{uuid.uuid4().hex[:12]}",
                channel="gmail",
                external_user_id=sender_ref,
                external_chat_id=thread_chat_id,
                citizen_email=sender_id["email"],
                email_verification_status="VERIFIED" if sender_id["verified"] else "UNVERIFIED",
                field_provenance_json=json.dumps(prov_init) if prov_init else None,
                preferred_language="English",
                state="collecting",
            )
            session.add(conversation)
            await session.flush()
        elif conversation.state == "awaiting_confirmation":
            # Never auto-register official grievances from an incoming email reply.
            conversation.state = "collecting"
            await session.flush()

        draft_stmt = (
            select(GrievanceDraftRecord)
            .where(GrievanceDraftRecord.conversation_id == conversation.conversation_id)
            .order_by(GrievanceDraftRecord.updated_at.desc())
            .limit(1)
        )
        draft = (await session.execute(draft_stmt)).scalar_one_or_none()
        if draft is None:
            draft = GrievanceDraftRecord(
                draft_id=f"draft-{uuid.uuid4().hex[:12]}",
                conversation_id=conversation.conversation_id,
                telegram_user_id=sender_ref,
                telegram_chat_id=thread_chat_id,
                draft_version=1,
                processing_status="DRAFTING",
                citizen_confirmation_status="PENDING",
            )
            session.add(draft)
            await session.flush()

        return conversation, draft

    def _compose_intake_text(self, parsed: ParsedGmailMessage) -> str:
        parts: list[str] = []
        if parsed.subject:
            parts.append(f"Email Subject: {parsed.subject}")
        if parsed.body_text:
            parts.append(f"Email Body:\n{parsed.body_text}")
        if parsed.attachments:
            names = ", ".join(att.filename for att in parsed.attachments)
            parts.append(f"Email Attachments: {names}")
        combined = "\n\n".join(parts).strip()
        return sanitize_untrusted_text(combined)

    async def _process_persisted_message(
        self,
        session: AsyncSession,
        *,
        msg_record: GmailMessageRecord,
        parsed: ParsedGmailMessage,
        access_token: str | None,
    ) -> None:
        subject_clean = (parsed.subject or "").strip()
        if subject_clean.upper().startswith("[CIPHER SYSTEM TEST]"):
            msg_record.processing_status = "SYSTEM_TEST_VERIFIED"
            msg_record.error_details = None
            msg_record.processed_at = datetime.now(timezone.utc)
            await session.flush()
            await record_audit_event(
                session,
                event_type="gmail_system_test_received",
                actor_ref=parsed.sender_email or "gmail_system_test_sender",
                details={
                    "gmail_message_id": msg_record.gmail_message_id,
                    "gmail_thread_id": msg_record.gmail_thread_id,
                    "processing_status": "SYSTEM_TEST_VERIFIED",
                },
            )
            return

        conversation, draft = await self._resolve_thread_conversation(session, parsed=parsed)
        msg_record.conversation_id = conversation.conversation_id
        msg_record.draft_id = draft.draft_id

        if parsed.attachments:
            await ingest_gmail_attachments(
                session,
                settings=self._settings,
                gmail_client=self._client,
                evidence_service=self._evidence_service,
                gmail_message=msg_record,
                parsed_attachments=parsed.attachments,
                conversation_id=conversation.conversation_id,
                draft_id=draft.draft_id,
                access_token=access_token,
            )

        intake_text = self._compose_intake_text(parsed)
        if not intake_text:
            msg_record.processing_status = "SKIPPED_EMPTY"
            msg_record.processed_at = datetime.now(timezone.utc)
            await session.flush()
            return

        try:
            # Ensure state never triggers automatic official grievance registration from email.
            if conversation.state == "awaiting_confirmation":
                conversation.state = "collecting"
                await session.flush()

            await self._conversation_manager.handle_text_or_transcript(
                session,
                channel="gmail",
                external_user_id=parsed.sender_email or "gmail_unverified_sender",
                external_chat_id=f"gmail_thread:{parsed.gmail_thread_id}",
                raw_text=intake_text,
                provenance_source="gmail_email_unverified",
                update_id=None,
            )
            msg_record.processing_status = "AI_COMPLETED"
            msg_record.error_details = None
        except Exception as exc:
            msg_record.processing_status = "AI_FAILED"
            msg_record.error_details = str(exc)

        msg_record.processed_at = datetime.now(timezone.utc)
        await session.flush()

        await record_audit_event(
            session,
            event_type="gmail_message_processed",
            conversation_id=conversation.conversation_id,
            actor_ref=parsed.sender_email or "gmail_unverified_sender",
            details={
                "gmail_message_id": msg_record.gmail_message_id,
                "gmail_thread_id": msg_record.gmail_thread_id,
                "draft_id": draft.draft_id,
                "processing_status": msg_record.processing_status,
                "sender_verified": False,
            },
        )
