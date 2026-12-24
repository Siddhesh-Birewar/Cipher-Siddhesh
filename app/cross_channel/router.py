"""FastAPI routers for Phase 2.10 Unified Cross-Channel Conversation Management."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.citizen.auth import get_authenticated_citizen
from app.cross_channel.schemas import (
    AssociateConversationRequest,
    AssociateConversationResponse,
    ChannelIdentityListResponse,
    ChannelIdentityOut,
    ChannelLinkChallengeResponse,
    ChannelLinkRequest,
    ChannelLinkVerifyRequest,
    ChannelProofVerifyRequest,
    CrossChannelConversationListResponse,
    SharedContextResponse,
    UnifiedTimelineResponse,
)
from app.db.models import CitizenProfileRecord
from app.n8n.auth import N8nServiceContext, require_n8n_service_auth

citizen_cross_channel_router = APIRouter(prefix="/api/v1/cross-channel", tags=["cross-channel"])
n8n_cross_channel_router = APIRouter(prefix="/api/v1/n8n/cross-channel", tags=["n8n-cross-channel"])


async def _get_session(request: Request):
    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        yield session


@citizen_cross_channel_router.get("/identities", response_model=ChannelIdentityListResponse)
async def list_my_channel_identities(
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> ChannelIdentityListResponse:
    """List channel identities linked to the authenticated citizen."""
    svc = request.app.state.cross_channel_service
    return await svc.list_identities(session, citizen.citizen_id)


@citizen_cross_channel_router.post("/identities/link-request", response_model=ChannelLinkChallengeResponse)
async def request_channel_identity_link(
    payload: ChannelLinkRequest,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> ChannelLinkChallengeResponse:
    """Initiate a cryptographically random, single-use challenge to link Telegram or Gmail."""
    svc = request.app.state.cross_channel_service
    return await svc.request_channel_link(session, citizen=citizen, payload=payload)


@citizen_cross_channel_router.post("/identities/verify", response_model=ChannelIdentityOut)
async def verify_channel_identity_link(
    payload: ChannelLinkVerifyRequest,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> ChannelIdentityOut:
    """Verify a delivered channel-link challenge from the Web Portal."""
    svc = request.app.state.cross_channel_service
    return await svc.verify_channel_link_portal(session, citizen=citizen, payload=payload)


@citizen_cross_channel_router.post("/identities/{identity_id}/revoke", response_model=ChannelIdentityOut)
async def revoke_channel_identity(
    identity_id: str,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> ChannelIdentityOut:
    """Revoke a previously linked channel identity, immediately removing cross-channel access."""
    svc = request.app.state.cross_channel_service
    return await svc.revoke_channel_identity(session, citizen=citizen, identity_id=identity_id)


@citizen_cross_channel_router.get("/conversations", response_model=CrossChannelConversationListResponse)
async def list_my_cross_channel_conversations(
    request: Request,
    channel: str | None = Query(default=None, max_length=32),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> CrossChannelConversationListResponse:
    """List authorized conversations for the authenticated citizen across Telegram, Gmail, and Web Portal."""
    svc = request.app.state.cross_channel_service
    return await svc.list_citizen_conversations(
        session, citizen_id=citizen.citizen_id, channel=channel, limit=limit, offset=offset
    )


@citizen_cross_channel_router.get("/conversations/{conversation_id}/timeline", response_model=UnifiedTimelineResponse)
async def get_my_unified_timeline(
    conversation_id: str,
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> UnifiedTimelineResponse:
    """Retrieve a paginated, chronological cross-channel timeline for an authorized conversation."""
    svc = request.app.state.cross_channel_service
    return await svc.get_unified_timeline(
        session,
        citizen_id=citizen.citizen_id,
        conversation_id=conversation_id,
        limit=limit,
        offset=offset,
    )


@citizen_cross_channel_router.get("/conversations/{conversation_id}/context", response_model=SharedContextResponse)
async def get_my_shared_context(
    conversation_id: str,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> SharedContextResponse:
    """Retrieve authorized shared context separating citizen text, AI summaries, and untrusted evidence."""
    svc = request.app.state.cross_channel_service
    return await svc.get_shared_context(
        session, citizen_id=citizen.citizen_id, conversation_id=conversation_id
    )


@citizen_cross_channel_router.post("/conversations/associate", response_model=AssociateConversationResponse)
async def associate_my_conversation(
    payload: AssociateConversationRequest,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> AssociateConversationResponse:
    """Explicitly associate two citizen-owned conversations or return clarification candidates."""
    svc = request.app.state.cross_channel_service
    return await svc.associate_to_conversation(session, citizen_id=citizen.citizen_id, payload=payload)


@n8n_cross_channel_router.post("/verify-challenge", response_model=ChannelIdentityOut)
async def n8n_verify_channel_proof(
    payload: ChannelProofVerifyRequest,
    request: Request,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> ChannelIdentityOut:
    """Verify channel-side proof-of-control when a citizen sends a challenge code from Telegram/Gmail."""
    svc = request.app.state.cross_channel_service
    return await svc.verify_challenge_from_channel(session, payload=payload)


@n8n_cross_channel_router.get("/context", response_model=SharedContextResponse)
async def n8n_get_cross_channel_context(
    request: Request,
    conversation_id: str = Query(..., min_length=1, max_length=64),
    channel: str = Query(..., min_length=1, max_length=32),
    external_account_id: str = Query(..., min_length=1, max_length=128),
    external_participant_id: str = Query(..., min_length=1, max_length=128),
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> SharedContextResponse:
    """Retrieve bounded cross-channel context for n8n workflows ONLY when channel identity is VERIFIED."""
    svc = request.app.state.cross_channel_service
    return await svc.get_shared_context(
        session,
        conversation_id=conversation_id,
        channel=channel,
        external_account_id=external_account_id,
        external_participant_id=external_participant_id,
    )
