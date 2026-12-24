"""Authenticated FastAPI routes for the CIPHER Predictive Intelligence Agent."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request

from app.admin_dashboard.authz import AdminScope, require_admin_mutation, require_admin_scope
from app.predictive_intelligence.schemas import (
    AlertAcknowledgeRequest,
    GrievancePredictionResponse,
    PredictiveAlertOut,
    PredictiveSummaryResponse,
    SlaConfigCreateRequest,
)
from app.predictive_intelligence.service import PredictiveIntelligenceService

router = APIRouter(prefix="/api/v1/predictive-intelligence", tags=["predictive-intelligence"])
_service = PredictiveIntelligenceService()


@router.get("/health")
async def predictive_health() -> dict[str, Any]:
    return {
        "status": "ready",
        "module": "predictive_intelligence",
        "resolution_ml_model": "disabled_insufficient_completed_data",
        "action_dispatch": "disabled_phase6_boundary",
    }


@router.get("/summary", response_model=PredictiveSummaryResponse)
async def get_predictive_summary(
    request: Request,
    domain: str | None = Query(default=None),
    scope: AdminScope = Depends(require_admin_scope),
) -> PredictiveSummaryResponse:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.get_summary(session, scope, domain=domain)


@router.get("/grievances/{grievance_id}", response_model=GrievancePredictionResponse)
async def evaluate_grievance_prediction(
    grievance_id: str,
    request: Request,
    persist: bool = Query(default=False),
    scope: AdminScope = Depends(require_admin_scope),
) -> GrievancePredictionResponse:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.evaluate_grievance(session, scope, grievance_id, persist=persist)


@router.get("/alerts", response_model=list[PredictiveAlertOut])
async def list_predictive_alerts(
    request: Request,
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    scope: AdminScope = Depends(require_admin_scope),
) -> list[PredictiveAlertOut]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.list_alerts(session, scope, status_filter=status, limit=limit)


@router.post("/alerts/{alert_id}/acknowledge")
async def acknowledge_predictive_alert(
    alert_id: str,
    payload: AlertAcknowledgeRequest,
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.acknowledge_alert(session, scope, alert_id, payload)


@router.post("/evaluate-batch")
async def evaluate_batch_predictions(
    request: Request,
    limit: int = Query(default=50, ge=1, le=100),
    persist: bool = Query(default=True),
    domain: str | None = Query(default=None),
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    """Bounded periodic/on-demand SLA risk evaluation (skips SLA_UNCONFIGURED rows honestly)."""
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.evaluate_batch(
            session,
            scope,
            limit=limit,
            persist=persist,
            domain=domain,
        )


@router.get("/sla-configs")
async def list_sla_configs(
    request: Request,
    scope: AdminScope = Depends(require_admin_scope),
) -> list[dict[str, Any]]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.list_sla_configs(session, scope)


@router.post("/sla-configs")
async def create_sla_config(
    payload: SlaConfigCreateRequest,
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        res = await _service.create_sla_config(session, scope, payload)
    from app.admin_dashboard.service import invalidate_dashboard_caches

    invalidate_dashboard_caches()
    return res


@router.post("/sla-configs/seed-statutory")
async def seed_statutory_sla_configs(
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        res = await _service.seed_statutory_sla_configs(session, scope)
    from app.admin_dashboard.service import invalidate_dashboard_caches

    invalidate_dashboard_caches()
    return res


@router.post("/escalate-overdue")
async def escalate_overdue_slas(
    request: Request,
    limit: int = Query(default=50, ge=1, le=100),
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    """Generate idempotent escalation recommendation alerts for breached/imminent SLA cases."""
    sf = request.app.state.session_factory
    async with sf() as session:
        res = await _service.run_sla_escalation_check(session, scope, limit=limit)
    return res
