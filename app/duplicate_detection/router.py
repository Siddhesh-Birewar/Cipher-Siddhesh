"""Authenticated FastAPI routes for CIPHER Duplicate Detection & Incident Grouping."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.duplicate_detection.service import (
    DuplicateDetectionRequest,
    DuplicateDetectionResponse,
    DuplicateDetectionService,
)
from app.failures.auth import OperatorPrincipal, require_operator_read

router = APIRouter(prefix="/api/v1/duplicate-detection", tags=["duplicate-detection"])


class DuplicateAnalyzeApiRequest(BaseModel):
    grievance_id: str = Field(min_length=1, max_length=64)
    complaint_text: str = Field(min_length=3, max_length=12000)
    domain_id: Optional[str] = None
    subgroup_id: Optional[str] = None
    category_validated: bool = False
    submitted_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    user_location_text: Optional[str] = None
    evidence_fingerprints: list[str] = Field(default_factory=list)
    sensitive: bool = False
    identity_hiding: bool = False
    persist: bool = True
    idempotency_key: Optional[str] = None
    trace_id: Optional[str] = None


@router.get("/health")
async def duplicate_detection_health() -> dict[str, Any]:
    return {"status": "ready", "embedding_model": "bge-m3", "module": "duplicate_detection"}


@router.post("/analyze", response_model=DuplicateDetectionResponse)
async def analyze_duplicate(
    payload: DuplicateAnalyzeApiRequest,
    request: Request,
    principal: OperatorPrincipal = Depends(require_operator_read),
) -> DuplicateDetectionResponse:
    sf = request.app.state.session_factory
    svc = DuplicateDetectionService()
    req = DuplicateDetectionRequest(
        grievance_id=payload.grievance_id,
        complaint_text=payload.complaint_text,
        domain_id=payload.domain_id,
        subgroup_id=payload.subgroup_id,
        category_validated=payload.category_validated,
        submitted_at=payload.submitted_at,
        user_location_text=payload.user_location_text,
        evidence_fingerprints=payload.evidence_fingerprints,
        sensitive=payload.sensitive,
        identity_hiding=payload.identity_hiding,
        actor_id=principal.subject,
        actor_role=principal.role,
        idempotency_key=payload.idempotency_key,
        trace_id=payload.trace_id,
    )
    async with sf() as session:
        return await svc.analyze_and_group(session, req, persist=payload.persist)
