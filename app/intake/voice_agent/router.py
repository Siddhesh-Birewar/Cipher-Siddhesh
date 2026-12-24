"""Authenticated FastAPI router for Dograh <-> n8n <-> CIPHER Voice Intake."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.intake.voice_agent.schemas import (
    VoiceIntakeEvaluateRequest,
    VoiceIntakeEvaluateResponse,
    VoiceRegistrationRequest,
    VoiceRegistrationResponse,
)
from app.intake.voice_agent.service import (
    evaluate_voice_turn,
    list_voice_taxonomy,
    register_voice_grievance,
)
from app.n8n.auth import N8nServiceContext, require_n8n_service_auth

router = APIRouter(prefix="/api/v1/n8n/voice", tags=["voice-intake-agent"])


@router.get("/taxonomy")
async def get_voice_taxonomy(
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
) -> dict[str, Any]:
    """Return all 4 domains, 59 authoritative subcategories, and 10 supported CIPHER languages."""
    return list_voice_taxonomy()


@router.post("/evaluate-turn", response_model=VoiceIntakeEvaluateResponse)
async def post_evaluate_voice_turn(
    payload: VoiceIntakeEvaluateRequest,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
) -> VoiceIntakeEvaluateResponse:
    """Evaluate collected voice-call facts against the exact subcategory blueprint."""
    return evaluate_voice_turn(payload)


@router.post("/register", response_model=VoiceRegistrationResponse)
async def post_register_voice_grievance(
    payload: VoiceRegistrationRequest,
    request: Request,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
) -> VoiceRegistrationResponse:
    """Idempotently persist a confirmed voice grievance via CIPHER's authoritative DB session."""
    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database session factory is unavailable.",
        )
    async with session_factory() as session:
        return await register_voice_grievance(session, payload)
