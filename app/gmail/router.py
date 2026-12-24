"""FastAPI router for Gmail OAuth, status, manual sync, and message inspection/retry."""

import json

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import GmailAccountRecord, GmailAttachmentRecord, GmailMessageRecord
from app.gmail.exceptions import (
    GmailConfigError,
    GmailIntegrationError,
    GmailMailboxMismatchError,
    GmailOAuthError,
)
from app.gmail.schemas import (
    GmailAttachmentSummary,
    GmailMessageDetail,
    GmailMessageListResponse,
    GmailMessageSummary,
    GmailOAuthCallbackResponse,
    GmailOAuthStartResponse,
    GmailRetryResponse,
    GmailStatusResponse,
    GmailSyncResponse,
)
from app.gmail.security import require_gmail_admin

router = APIRouter(prefix="/api/v1/gmail", tags=["gmail"])


async def _get_session(request: Request):
    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        yield session


@router.get("/oauth/start", response_model=GmailOAuthStartResponse)
async def gmail_oauth_start(
    request: Request,
    redirect: bool = Query(default=False),
) -> GmailOAuthStartResponse | RedirectResponse:
    oauth_service = request.app.state.gmail_oauth_service
    try:
        res = oauth_service.start_oauth()
        if redirect:
            return RedirectResponse(url=res.authorization_url, status_code=302)
        return res
    except GmailConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/oauth/callback", response_model=GmailOAuthCallbackResponse)
async def gmail_oauth_callback(
    request: Request,
    code: str = Query(..., min_length=1),
    state: str | None = Query(default=None),
    session: AsyncSession = Depends(_get_session),
) -> GmailOAuthCallbackResponse:
    oauth_service = request.app.state.gmail_oauth_service
    try:
        res = await oauth_service.handle_callback(session, code=code, state=state)
        await session.commit()
        return res
    except GmailMailboxMismatchError as exc:
        await session.commit()
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except (GmailOAuthError, GmailConfigError) as exc:
        await session.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/status", response_model=GmailStatusResponse)
async def gmail_status(
    request: Request,
    session: AsyncSession = Depends(_get_session),
) -> GmailStatusResponse:
    settings = request.app.state.settings
    mailbox = settings.gmail_intake_address.strip().lower()
    configured = bool((settings.gmail_client_id or "").strip() and settings.get_gmail_client_secret())

    account = (
        await session.execute(
            select(GmailAccountRecord).where(GmailAccountRecord.email_address == mailbox)
        )
    ).scalar_one_or_none()

    total_messages = (
        await session.execute(
            select(func.count(GmailMessageRecord.id)).where(
                GmailMessageRecord.mailbox_account == mailbox
            )
        )
    ).scalar_one()

    failed_messages = (
        await session.execute(
            select(func.count(GmailMessageRecord.id)).where(
                GmailMessageRecord.mailbox_account == mailbox,
                GmailMessageRecord.processing_status == "AI_FAILED",
            )
        )
    ).scalar_one()

    return GmailStatusResponse(
        enabled=settings.gmail_enabled,
        configured=configured,
        connected=bool(account and account.encrypted_refresh_token),
        mailbox_address=mailbox,
        oauth_scope=account.oauth_scope if account else None,
        last_history_id=account.last_history_id if account else None,
        last_sync_at=account.last_sync_at if account else None,
        last_sync_status=account.last_sync_status if account else "NOT_CONNECTED",
        last_error=account.last_error if account else None,
        total_messages=int(total_messages or 0),
        failed_messages=int(failed_messages or 0),
        polling_interval_seconds=settings.gmail_poll_interval_seconds,
    )


@router.post("/sync", response_model=GmailSyncResponse)
async def gmail_manual_sync(
    request: Request,
    _role: str = Depends(require_gmail_admin),
    session: AsyncSession = Depends(_get_session),
) -> GmailSyncResponse:
    sync_service = request.app.state.gmail_sync_service
    try:
        res = await sync_service.sync_mailbox(session)
        await session.commit()
        return res
    except (GmailIntegrationError, RuntimeError) as exc:
        await session.commit()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/messages", response_model=GmailMessageListResponse)
async def gmail_list_messages(
    request: Request,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    status: str | None = Query(default=None),
    _role: str = Depends(require_gmail_admin),
    session: AsyncSession = Depends(_get_session),
) -> GmailMessageListResponse:
    settings = request.app.state.settings
    mailbox = settings.gmail_intake_address.strip().lower()

    base_stmt = select(GmailMessageRecord).where(GmailMessageRecord.mailbox_account == mailbox)
    count_stmt = select(func.count(GmailMessageRecord.id)).where(
        GmailMessageRecord.mailbox_account == mailbox
    )
    if status:
        base_stmt = base_stmt.where(GmailMessageRecord.processing_status == status)
        count_stmt = count_stmt.where(GmailMessageRecord.processing_status == status)

    total = int((await session.execute(count_stmt)).scalar_one() or 0)
    rows = (
        await session.execute(
            base_stmt.order_by(GmailMessageRecord.received_at.desc()).offset(offset).limit(limit)
        )
    ).scalars().all()

    items = [
        GmailMessageSummary(
            id=row.id,
            mailbox_account=row.mailbox_account,
            gmail_message_id=row.gmail_message_id,
            gmail_thread_id=row.gmail_thread_id,
            sender_email=row.sender_email,
            sender_name=row.sender_name,
            sender_verified=row.sender_verified,
            subject=row.subject,
            snippet=row.snippet,
            internal_date=row.internal_date,
            conversation_id=row.conversation_id,
            draft_id=row.draft_id,
            processing_status=row.processing_status,
            error_details=row.error_details,
            received_at=row.received_at,
            processed_at=row.processed_at,
        )
        for row in rows
    ]
    return GmailMessageListResponse(total=total, items=items)


@router.get("/messages/{message_id}", response_model=GmailMessageDetail)
async def gmail_get_message(
    message_id: str,
    _role: str = Depends(require_gmail_admin),
    session: AsyncSession = Depends(_get_session),
) -> GmailMessageDetail:
    row = (
        await session.execute(
            select(GmailMessageRecord).where(GmailMessageRecord.gmail_message_id == message_id)
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Gmail message not found.")

    att_rows = (
        await session.execute(
            select(GmailAttachmentRecord).where(GmailAttachmentRecord.gmail_message_id_fk == row.id)
        )
    ).scalars().all()

    return GmailMessageDetail(
        id=row.id,
        mailbox_account=row.mailbox_account,
        gmail_message_id=row.gmail_message_id,
        gmail_thread_id=row.gmail_thread_id,
        history_id=row.history_id,
        sender_email=row.sender_email,
        sender_name=row.sender_name,
        sender_verified=row.sender_verified,
        subject=row.subject,
        body_text=row.body_text,
        body_html_sanitized=row.body_html_sanitized,
        snippet=row.snippet,
        internal_date=row.internal_date,
        header_date=row.header_date,
        label_ids=json.loads(row.label_ids_json or "[]"),
        conversation_id=row.conversation_id,
        draft_id=row.draft_id,
        processing_status=row.processing_status,
        error_details=row.error_details,
        received_at=row.received_at,
        processed_at=row.processed_at,
        attachments=[
            GmailAttachmentSummary(
                id=att.id,
                gmail_attachment_id=att.gmail_attachment_id,
                filename=att.filename,
                mime_type=att.mime_type,
                size_bytes=att.size_bytes,
                sha256=att.sha256,
                evidence_id=att.evidence_id,
                storage_status=att.storage_status,
                error_details=att.error_details,
            )
            for att in att_rows
        ],
    )


@router.post("/messages/{message_id}/retry", response_model=GmailRetryResponse)
async def gmail_retry_message(
    message_id: str,
    request: Request,
    _role: str = Depends(require_gmail_admin),
    session: AsyncSession = Depends(_get_session),
) -> GmailRetryResponse:
    row = (
        await session.execute(
            select(GmailMessageRecord).where(GmailMessageRecord.gmail_message_id == message_id)
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Gmail message not found.")

    ingestion_service = request.app.state.gmail_ingestion_service
    updated = await ingestion_service.retry_message(session, msg_record=row)
    await session.commit()

    return GmailRetryResponse(
        gmail_message_id=updated.gmail_message_id,
        processing_status=updated.processing_status,
        conversation_id=updated.conversation_id,
        draft_id=updated.draft_id,
        error_details=updated.error_details,
    )
