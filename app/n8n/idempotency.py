"""DB-enforced idempotency and retry tracking for external n8n channel messages."""

import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import IntakeMessageRecord


async def ingest_or_get_external_message(
    session: AsyncSession,
    *,
    conversation_id: str,
    draft_id: str,
    channel: str,
    external_account_id: str,
    external_message_id: str,
    original_text: str,
    selected_language: str = "English",
    input_type: str = "text",
    n8n_workflow_id: str | None = None,
    n8n_execution_id: str | None = None,
    idempotency_key: str | None = None,
) -> tuple[IntakeMessageRecord, bool]:
    """Persist an external message before AI processing, relying on DB unique indexes for deduplication.

    Returns ``(record, was_duplicate)``. Original ``original_text`` is never overwritten on duplicates.
    """
    channel_clean = channel.strip().lower()
    account_clean = external_account_id.strip()
    ext_msg_clean = external_message_id.strip()

    record = IntakeMessageRecord(
        message_id=f"msg-{uuid.uuid4().hex[:12]}",
        conversation_id=conversation_id,
        draft_id=draft_id,
        role="citizen",
        input_type=input_type,
        processing_mode="online",
        original_text=original_text,
        selected_language=selected_language,
        processing_status="RECEIVED",
        idempotency_key=idempotency_key,
        channel=channel_clean,
        external_account_id=account_clean,
        external_message_id=ext_msg_clean,
        n8n_workflow_id=n8n_workflow_id,
        n8n_execution_id=n8n_execution_id,
        processing_attempts=0,
    )

    try:
        async with session.begin_nested():
            session.add(record)
            await session.flush()
        return record, False
    except IntegrityError:
        existing_stmt = select(IntakeMessageRecord).where(
            IntakeMessageRecord.channel == channel_clean,
            IntakeMessageRecord.external_account_id == account_clean,
            IntakeMessageRecord.external_message_id == ext_msg_clean,
        )
        existing = (await session.execute(existing_stmt)).scalar_one_or_none()
        if existing is None and idempotency_key:
            existing = (
                await session.execute(
                    select(IntakeMessageRecord).where(IntakeMessageRecord.idempotency_key == idempotency_key)
                )
            ).scalar_one_or_none()
        if existing is None:
            raise
        return existing, True


async def record_processing_attempt(
    session: AsyncSession,
    *,
    message: IntakeMessageRecord,
    n8n_execution_id: str | None = None,
    n8n_workflow_id: str | None = None,
) -> IntakeMessageRecord:
    """Increment processing_attempts and mark status PROCESSING without mutating original_text."""
    message.processing_attempts = int(message.processing_attempts or 0) + 1
    message.processing_status = "PROCESSING"
    if n8n_execution_id:
        message.n8n_execution_id = n8n_execution_id
    if n8n_workflow_id:
        message.n8n_workflow_id = n8n_workflow_id
    await session.flush()
    return message


async def mark_processing_completed(
    session: AsyncSession,
    *,
    message: IntakeMessageRecord,
    ai_provider: str,
    ai_model: str,
    prompt_version: str | None = None,
    raw_transcript: str | None = None,
) -> IntakeMessageRecord:
    """Record AI completion metadata separately from immutable original_text."""
    message.processing_status = "COMPLETED"
    message.ai_provider = ai_provider
    message.ai_model = ai_model
    message.prompt_version = prompt_version
    if raw_transcript is not None and message.raw_transcript is None:
        message.raw_transcript = raw_transcript
    message.error_details = None
    await session.flush()
    return message


async def mark_processing_failure(
    session: AsyncSession,
    *,
    message: IntakeMessageRecord,
    error_details: str,
    ai_provider: str | None = None,
    ai_model: str | None = None,
) -> IntakeMessageRecord:
    """Record explicit failure state for safe retry without losing original_text."""
    message.processing_status = "FAILED"
    message.error_details = error_details
    if ai_provider:
        message.ai_provider = ai_provider
    if ai_model:
        message.ai_model = ai_model
    await session.flush()
    return message
