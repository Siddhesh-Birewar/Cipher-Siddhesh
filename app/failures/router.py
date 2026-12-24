"""Human operator failure visibility and controlled manual recovery router (Phase 2.9.1)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.failures.auth import (
    OPERATOR_MUTATION_ROLES,
    OperatorPrincipal,
    require_operator_read,
)
from app.failures.schemas import (
    FailureListResponse,
    FailureRecordResponse,
    FailureSummaryResponse,
    OperatorFailureActionRequest,
)

router = APIRouter(prefix="/api/v1/failures/operator", tags=["failure-operator"])


async def _get_session(request: Request):
    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        yield session


@router.get("/summary", response_model=FailureSummaryResponse)
async def operator_failures_summary(
    request: Request,
    _principal: OperatorPrincipal = Depends(require_operator_read),
    session: AsyncSession = Depends(_get_session),
) -> FailureSummaryResponse:
    """Return aggregate operational failure counts for authenticated operators."""
    svc = request.app.state.failure_service
    return await svc.get_summary(session)


@router.get("", response_model=FailureListResponse)
async def operator_list_failures(
    request: Request,
    channel: str | None = Query(default=None, max_length=32),
    operation_type: str | None = Query(default=None, max_length=64),
    failure_category: str | None = Query(default=None, max_length=48),
    state: str | None = Query(default=None, max_length=32),
    from_time: datetime | None = Query(default=None),
    to_time: datetime | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    _principal: OperatorPrincipal = Depends(require_operator_read),
    session: AsyncSession = Depends(_get_session),
) -> FailureListResponse:
    """List sanitized failure records for authenticated operators."""
    svc = request.app.state.failure_service
    return await svc.list_failures(
        session,
        channel=channel,
        operation_type=operation_type,
        failure_category=failure_category,
        state=state,
        from_time=from_time,
        to_time=to_time,
        limit=limit,
    )


@router.get("/{failure_id}", response_model=FailureRecordResponse)
async def operator_get_failure(
    failure_id: str,
    request: Request,
    _principal: OperatorPrincipal = Depends(require_operator_read),
    session: AsyncSession = Depends(_get_session),
) -> FailureRecordResponse:
    """Inspect a single sanitized failure record for authenticated operators."""
    svc = request.app.state.failure_service
    return await svc.get_failure(session, failure_id=failure_id)


@router.post("/{failure_id}/action", response_model=FailureRecordResponse)
async def operator_failure_action(
    failure_id: str,
    payload: OperatorFailureActionRequest,
    request: Request,
    principal: OperatorPrincipal = Depends(require_operator_read),
    session: AsyncSession = Depends(_get_session),
) -> FailureRecordResponse:
    """Execute controlled manual operator recovery with server-verified identity & role enforcement."""
    if payload.action != "inspect" and principal.role not in OPERATOR_MUTATION_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Supervisor or admin role required for operator failure mutations.",
        )
    svc = request.app.state.failure_service
    return await svc.operator_action(
        session,
        failure_id=failure_id,
        principal=principal,
        payload=payload,
    )
