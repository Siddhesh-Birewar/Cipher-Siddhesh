"""Unified Intake Gateway connecting channel adapters to the CIPHER Intake Agent."""

import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ConversationRecord, GrievanceRecord
from app.intake.agent import IntakeAgent
from app.intake.schemas import GrievanceDraft, UnifiedIntakeRequest, UnifiedIntakeResponse


def _generate_conversation_id() -> str:
    return f"conv-{uuid.uuid4().hex[:12]}"


def _generate_grievance_id() -> str:
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    return f"CIPHER-{date_part}-{uuid.uuid4().hex[:6].upper()}"


class UnifiedIntakeGateway:
    """Single entry point for all citizen intake channels (Telegram, Web, API)."""

    def __init__(self, agent: IntakeAgent | None = None) -> None:
        self._agent = agent or IntakeAgent()

    async def get_or_create_conversation(
        self,
        session: AsyncSession,
        *,
        channel: str,
        external_user_id: str | None,
        external_chat_id: str,
        preferred_language: str | None = None,
    ) -> ConversationRecord:
        stmt = (
            select(ConversationRecord)
            .where(
                ConversationRecord.channel == channel,
                ConversationRecord.external_chat_id == external_chat_id,
                ConversationRecord.state != "registered",
            )
            .order_by(ConversationRecord.created_at.desc())
            .limit(1)
        )
        result = await session.execute(stmt)
        conversation = result.scalar_one_or_none()
        if conversation is None:
            conversation = ConversationRecord(
                conversation_id=_generate_conversation_id(),
                channel=channel,
                external_user_id=external_user_id,
                external_chat_id=external_chat_id,
                preferred_language=preferred_language or "English",
                state="idle",
            )
            session.add(conversation)
            await session.flush()
        return conversation

    async def handle_intake(
        self,
        session: AsyncSession,
        request: UnifiedIntakeRequest,
    ) -> UnifiedIntakeResponse:
        conversation = await self.get_or_create_conversation(
            session,
            channel=request.channel,
            external_user_id=request.external_user_id,
            external_chat_id=request.external_chat_id,
            preferred_language=request.preferred_language,
        )

        current_draft: GrievanceDraft | None = None
        if conversation.draft_json:
            current_draft = GrievanceDraft.model_validate_json(conversation.draft_json)

        (
            reply_text,
            detected_language,
            normalized_text,
            intent,
            updated_draft,
            should_register,
        ) = self._agent.process_turn(
            original_text=request.original_text,
            preferred_language=request.preferred_language or conversation.preferred_language,
            current_state=conversation.state,
            current_draft=current_draft,
            media=request.media,
        )

        grievance_id: str | None = None
        if should_register:
            grievance_id = _generate_grievance_id()
            grievance = GrievanceRecord(
                grievance_id=grievance_id,
                conversation_id=conversation.conversation_id,
                status="registered",
                category=updated_draft.category or "General Civic Grievance",
                location=updated_draft.location or "Unspecified",
                description=updated_draft.description or normalized_text,
                language=detected_language,
                original_text=request.original_text,
                normalized_text=normalized_text,
            )
            session.add(grievance)
            conversation.state = "registered"
            conversation.grievance_id = grievance_id
            reply_text = (
                f"Your grievance has been registered.\n"
                f"Grievance ID: {grievance_id}\n"
                f"Conversation ID: {conversation.conversation_id}"
            )
        elif intent == "confirmation_no":
            conversation.state = "idle"
            conversation.draft_json = None
        elif intent == "greeting" and conversation.state == "idle":
            conversation.state = "idle"
        elif updated_draft.description and updated_draft.location and updated_draft.category:
            conversation.state = "awaiting_confirmation"
            conversation.draft_json = json.dumps(updated_draft.model_dump())
        else:
            conversation.state = "collecting"
            conversation.draft_json = json.dumps(updated_draft.model_dump())

        conversation.preferred_language = detected_language
        await session.flush()

        # Non-blocking Duplicate Detection hook on newly registered grievances (zero silent drops)
        if should_register and grievance_id:
            try:
                import asyncio as _asyncio
                from app.duplicate_detection.service import DuplicateDetectionRequest, DuplicateDetectionService

                _dup_svc = DuplicateDetectionService()
                await _asyncio.wait_for(
                    _dup_svc.analyze_and_group(
                        session,
                        DuplicateDetectionRequest(
                            grievance_id=grievance_id,
                            complaint_text=updated_draft.description or normalized_text,
                            domain_id=updated_draft.category,
                            category_validated=False,
                            user_location_text=updated_draft.location,
                            actor_id="AI_SYSTEM",
                            actor_role="system",
                        ),
                        persist=True,
                    ),
                    timeout=15.0,
                )
            except Exception:
                # Original grievance is always preserved; matching can be retried safely later.
                pass

        return UnifiedIntakeResponse(
            conversation_id=conversation.conversation_id,
            reply_text=reply_text,
            detected_language=detected_language,
            normalized_text=normalized_text,
            intent=intent,
            state=conversation.state,  # type: ignore[arg-type]
            draft=updated_draft,
            grievance_id=grievance_id,
        )
