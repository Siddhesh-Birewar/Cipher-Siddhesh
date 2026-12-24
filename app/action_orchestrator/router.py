"""Authenticated FastAPI routes for the CIPHER Action Orchestrator & Ops Governance."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request

from app.action_orchestrator.department_officer_service import DepartmentOfficerManagementService
from app.action_orchestrator.schemas import (
    ActionExecutionResult,
    ActionRequest,
    CitizenResolutionReviewRequest,
    DepartmentCreateRequest,
    ExecutionDecisionRequest,
    OfficerCreateRequest,
    OfficerUpdateRequest,
    ProposalReviewRequest,
    ResolutionProposalCreateRequest,
    WorkOrderCreateRequest,
    WorkOrderUpdateRequest,
)
from app.action_orchestrator.service import ActionOrchestratorService
from app.admin_dashboard.authz import AdminScope, require_admin_mutation, require_admin_scope
from app.citizen.auth import get_authenticated_citizen

router = APIRouter(prefix="/api/v1/actions", tags=["action-orchestrator"])
_service = ActionOrchestratorService()
_dept_service = DepartmentOfficerManagementService()


@router.get("/health")
async def actions_health() -> dict[str, Any]:
    return {
        "status": "ready",
        "module": "action_orchestrator",
        "external_delivery_mode": "SIMULATED_LOCAL_OUTBOX",
    }


@router.get("/ops-summary")
async def ops_summary(
    request: Request,
    scope: AdminScope = Depends(require_admin_scope),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.get_ops_summary(session, scope)


@router.post("/execute", response_model=ActionExecutionResult)
async def execute_action(
    payload: ActionRequest,
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> ActionExecutionResult:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.execute_action(session, scope, payload)


@router.post("/work-orders")
async def create_work_order(
    payload: WorkOrderCreateRequest,
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.create_work_order(session, scope, payload)


@router.post("/resolution-proposals")
async def create_resolution_proposal(
    payload: ResolutionProposalCreateRequest,
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.create_resolution_proposal(session, scope, payload)


@router.post("/citizen/resolution-review")
async def citizen_resolution_review(
    payload: CitizenResolutionReviewRequest,
    request: Request,
    citizen=Depends(get_authenticated_citizen),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.citizen_review_resolution(
            session,
            citizen_id=citizen.citizen_id,
            citizen_email=citizen.email,
            req=payload,
        )


@router.post("/ops/departments")
async def register_department(
    payload: DepartmentCreateRequest,
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.register_department(session, scope, payload)


@router.post("/ops/officers")
async def register_officer(
    payload: OfficerCreateRequest,
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.register_officer(session, scope, payload)


# --- DepartmentOfficerManagementService routes ---

@router.post("/ops/sync-verified")
async def sync_verified_registry(
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    """Sync canonical departments from cipher_category_master and real admins from Supabase Auth."""
    sf = request.app.state.session_factory
    settings = request.app.state.settings
    async with sf() as session:
        res = await _dept_service.sync_verified_registry(session, settings, scope)
    from app.admin_dashboard.service import invalidate_dashboard_caches

    invalidate_dashboard_caches()
    return res


@router.get("/ops/departments")
async def list_departments(
    request: Request,
    scope: AdminScope = Depends(require_admin_scope),
) -> list[dict[str, Any]]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _dept_service.list_departments(session, scope)


@router.get("/ops/officers")
async def list_officers(
    request: Request,
    domain: str | None = Query(default=None),
    active_only: bool = Query(default=False),
    scope: AdminScope = Depends(require_admin_scope),
) -> list[dict[str, Any]]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _dept_service.list_officers(session, scope, domain=domain, active_only=active_only)


@router.patch("/ops/officers/{officer_id}")
async def update_officer(
    officer_id: str,
    payload: OfficerUpdateRequest,
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        res = await _dept_service.update_officer(
            session,
            scope,
            officer_id,
            is_active=payload.is_active,
            capacity_limit=payload.capacity_limit,
            department_code=payload.department_code,
        )
    from app.admin_dashboard.service import invalidate_dashboard_caches

    invalidate_dashboard_caches()
    return res


@router.get("/ops/recommendations/{grievance_id}")
async def recommend_officer_assignment(
    grievance_id: str,
    request: Request,
    scope: AdminScope = Depends(require_admin_scope),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _dept_service.recommend_assignment(session, scope, grievance_id)


@router.get("/ops/assignment-history/{grievance_id}")
async def assignment_history(
    grievance_id: str,
    request: Request,
    scope: AdminScope = Depends(require_admin_scope),
) -> list[dict[str, Any]]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _dept_service.get_assignment_history(session, scope, grievance_id)


# --- ActionOrchestratorService workflow routes ---

@router.get("/work-orders")
async def list_work_orders(
    request: Request,
    grievance_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    scope: AdminScope = Depends(require_admin_scope),
) -> list[dict[str, Any]]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.list_work_orders(
            session, scope, grievance_id=grievance_id, status_filter=status, limit=limit
        )


@router.patch("/work-orders/{work_order_id}")
async def update_work_order(
    work_order_id: str,
    payload: WorkOrderUpdateRequest,
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.update_work_order(session, scope, work_order_id, payload)


@router.get("/resolution-proposals")
async def list_resolution_proposals(
    request: Request,
    grievance_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    scope: AdminScope = Depends(require_admin_scope),
) -> list[dict[str, Any]]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.list_resolution_proposals(
            session, scope, grievance_id=grievance_id, limit=limit
        )


@router.post("/resolution-proposals/{proposal_id}/review")
async def review_resolution_proposal(
    proposal_id: str,
    payload: ProposalReviewRequest,
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.review_resolution_proposal(session, scope, proposal_id, payload)


@router.get("/executions")
async def list_action_executions(
    request: Request,
    grievance_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    scope: AdminScope = Depends(require_admin_scope),
) -> list[dict[str, Any]]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.list_executions(
            session, scope, grievance_id=grievance_id, limit=limit
        )


@router.post("/executions/{action_id}/decision", response_model=ActionExecutionResult)
async def decide_action_execution(
    action_id: str,
    payload: ExecutionDecisionRequest,
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> ActionExecutionResult:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.approve_or_retry_execution(session, scope, action_id, payload)


# --- Single-round-trip Ops Bundle, Action Plans, Routing Automation & Health ---

@router.get("/cases/{grievance_id}/ops-bundle")
async def get_case_ops_bundle(
    grievance_id: str,
    request: Request,
    scope: AdminScope = Depends(require_admin_scope),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.get_case_ops_bundle(session, scope, grievance_id)


@router.get("/cases/{grievance_id}/action-plan")
async def get_case_action_plan(
    grievance_id: str,
    request: Request,
    scope: AdminScope = Depends(require_admin_scope),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.get_case_action_plan(session, scope, grievance_id)


@router.post("/cases/{grievance_id}/auto-work-order")
async def create_auto_work_order(
    grievance_id: str,
    request: Request,
    human_approved: bool = Query(default=False),
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.create_auto_work_order(
            session, scope, grievance_id, human_approved=human_approved
        )


@router.post("/work-orders/check-reminders")
async def check_work_order_reminders(
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.check_work_order_reminders(session, scope)


@router.patch("/ops/departments/{department_code}/routing")
async def update_department_routing(
    department_code: str,
    request: Request,
    auto_assign_enabled: bool | None = Query(default=None),
    max_officer_load: int | None = Query(default=None, ge=1, le=500),
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _dept_service.update_department_routing(
            session,
            scope,
            department_code,
            auto_assign_enabled=auto_assign_enabled,
            max_officer_load=max_officer_load,
        )


@router.post("/ops/auto-route/{grievance_id}")
async def auto_route_grievance(
    grievance_id: str,
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        res = await _dept_service.auto_route_grievance(session, scope, grievance_id)
    from app.admin_dashboard.service import invalidate_dashboard_caches

    invalidate_dashboard_caches()
    return res


@router.post("/ops/auto-route-unassigned")
async def auto_route_unassigned(
    request: Request,
    limit: int = Query(default=20, ge=1, le=100),
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        res = await _dept_service.auto_route_unassigned(session, scope, limit=limit)
    from app.admin_dashboard.service import invalidate_dashboard_caches

    invalidate_dashboard_caches()
    return res


@router.get("/ops/health-signals")
async def get_ops_health_signals(
    request: Request,
    scope: AdminScope = Depends(require_admin_scope),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _dept_service.get_ops_health_signals(session, scope)
