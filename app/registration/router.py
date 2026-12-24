"""FastAPI routers for Phase 2.11 Citizen Confirmation & Official Grievance Registration."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.citizen.auth import get_authenticated_citizen
from app.db.models import CitizenProfileRecord
from app.n8n.auth import N8nServiceContext, require_n8n_service_auth
from app.registration.schemas import (
    ChannelConfirmChallengeRequest,
    ConfirmationChallengeRequest,
    ConfirmationChallengeResponse,
    DraftAuditHistoryResponse,
    DraftCorrectionRequest,
    PortalConfirmRegisterRequest,
    RegistrationResultResponse,
    ReviewSummaryResponse,
)

portal_registration_router = APIRouter(prefix="/api/v1/registration", tags=["grievance-registration"])
n8n_registration_router = APIRouter(prefix="/api/v1/n8n/registration", tags=["n8n-grievance-registration"])


async def _get_session(request: Request):
    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        yield session


@portal_registration_router.get("/drafts/{draft_id}/summary", response_model=ReviewSummaryResponse)
async def portal_get_draft_summary(
    draft_id: str,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> ReviewSummaryResponse:
    """Retrieve citizen-reviewable grievance summary for an authorized draft."""
    svc = request.app.state.registration_service
    return await svc.get_review_summary(session, draft_id=draft_id, citizen_id=citizen.citizen_id)


@portal_registration_router.post("/drafts/{draft_id}/correct", response_model=ReviewSummaryResponse)
async def portal_correct_draft(
    draft_id: str,
    payload: DraftCorrectionRequest,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> ReviewSummaryResponse:
    """Apply a citizen correction/clarification, incrementing version and invalidating prior challenges."""
    svc = request.app.state.registration_service
    return await svc.apply_correction(
        session,
        draft_id=draft_id,
        actor_ref=citizen.citizen_id,
        payload=payload,
        citizen_id=citizen.citizen_id,
    )


@portal_registration_router.post("/drafts/{draft_id}/cancel", response_model=ReviewSummaryResponse)
async def portal_cancel_draft(
    draft_id: str,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> ReviewSummaryResponse:
    """Explicitly withdraw/cancel an authorized grievance draft."""
    svc = request.app.state.registration_service
    return await svc.cancel_draft(
        session,
        draft_id=draft_id,
        actor_ref=citizen.citizen_id,
        citizen_id=citizen.citizen_id,
    )


@portal_registration_router.post("/drafts/{draft_id}/challenge", response_model=ConfirmationChallengeResponse)
async def portal_issue_confirmation_challenge(
    draft_id: str,
    payload: ConfirmationChallengeRequest,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> ConfirmationChallengeResponse:
    """Issue a single-use confirmation challenge bound to the current draft revision and digest."""
    svc = request.app.state.registration_service
    return await svc.issue_confirmation_challenge(
        session,
        draft_id=draft_id,
        payload=payload,
        actor_ref=citizen.citizen_id,
        citizen_id=citizen.citizen_id,
    )


@portal_registration_router.post("/drafts/{draft_id}/confirm", response_model=RegistrationResultResponse)
async def portal_confirm_and_register(
    draft_id: str,
    payload: PortalConfirmRegisterRequest,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> RegistrationResultResponse:
    """Explicitly confirm a reviewed draft revision and execute idempotent official registration."""
    svc = request.app.state.registration_service
    return await svc.confirm_and_register_portal(
        session,
        draft_id=draft_id,
        citizen=citizen,
        payload=payload,
    )


@portal_registration_router.get("/drafts/{draft_id}/result", response_model=RegistrationResultResponse)
async def portal_get_registration_result(
    draft_id: str,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> RegistrationResultResponse:
    """View official grievance ID and registration status even if outbound delivery failed."""
    svc = request.app.state.registration_service
    summary = await svc.get_review_summary(session, draft_id=draft_id, citizen_id=citizen.citizen_id)
    return RegistrationResultResponse(
        success=bool(summary.official_grievance_id),
        grievance_id=summary.official_grievance_id or "",
        draft_id=summary.draft_id,
        conversation_id=summary.conversation_id,
        draft_version=summary.draft_version,
        snapshot_digest=summary.snapshot_digest,
        lifecycle_state=summary.lifecycle_state,
        already_registered=bool(summary.official_grievance_id),
        originating_channel=summary.originating_channel,
        outbound_notification_status="AVAILABLE_IN_PORTAL",
        message=(
            f"Official grievance ID: {summary.official_grievance_id}"
            if summary.official_grievance_id
            else f"Draft is currently {summary.lifecycle_state}."
        ),
    )


@portal_registration_router.get("/drafts/{draft_id}/audit", response_model=DraftAuditHistoryResponse)
async def portal_get_draft_audit(
    draft_id: str,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> DraftAuditHistoryResponse:
    """Retrieve immutable revision and confirmation audit history for an authorized draft."""
    svc = request.app.state.registration_service
    return await svc.get_audit_history(session, draft_id=draft_id, citizen_id=citizen.citizen_id)


@n8n_registration_router.get("/drafts/{draft_id}/summary", response_model=ReviewSummaryResponse)
async def n8n_get_draft_summary(
    draft_id: str,
    request: Request,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> ReviewSummaryResponse:
    """Retrieve reviewable summary for Telegram/Gmail channel orchestration."""
    svc = request.app.state.registration_service
    return await svc.get_review_summary(session, draft_id=draft_id)


@n8n_registration_router.post("/drafts/{draft_id}/correct", response_model=ReviewSummaryResponse)
async def n8n_correct_draft(
    draft_id: str,
    payload: DraftCorrectionRequest,
    request: Request,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> ReviewSummaryResponse:
    """Apply channel-relayed citizen correction/clarification without inferring consent."""
    svc = request.app.state.registration_service
    return await svc.apply_correction(
        session,
        draft_id=draft_id,
        actor_ref="n8n:channel-correction",
        payload=payload,
    )


@n8n_registration_router.post("/drafts/{draft_id}/challenge", response_model=ConfirmationChallengeResponse)
async def n8n_issue_confirmation_challenge(
    draft_id: str,
    payload: ConfirmationChallengeRequest,
    request: Request,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> ConfirmationChallengeResponse:
    """Issue a channel-bound cryptographic confirmation challenge for Telegram/Gmail."""
    svc = request.app.state.registration_service
    return await svc.issue_confirmation_challenge(
        session,
        draft_id=draft_id,
        payload=payload,
        actor_ref=f"n8n:{payload.channel}",
    )


@n8n_registration_router.post("/drafts/{draft_id}/confirm-challenge", response_model=RegistrationResultResponse)
async def n8n_confirm_channel_challenge(
    draft_id: str,
    payload: ChannelConfirmChallengeRequest,
    request: Request,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> RegistrationResultResponse:
    """Verify explicit `CONFIRM <code>` from Telegram/Gmail and register idempotently."""
    svc = request.app.state.registration_service
    return await svc.confirm_and_register_channel(session, draft_id=draft_id, payload=payload)


@n8n_registration_router.get("/drafts/{draft_id}/audit", response_model=DraftAuditHistoryResponse)
async def n8n_get_draft_audit(
    draft_id: str,
    request: Request,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> DraftAuditHistoryResponse:
    """Retrieve immutable revision and confirmation audit history for n8n orchestration."""
    svc = request.app.state.registration_service
    return await svc.get_audit_history(session, draft_id=draft_id)
