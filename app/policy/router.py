"""Authenticated FastAPI routes for Case Memory, Policy Agent, and Combined Read-Only Investigation."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.case_memory.retrieval import CaseMemoryRetrievalService
from app.failures.auth import OperatorPrincipal, require_operator_mutation, require_operator_read
from app.policy.agent import PolicyDecisionResponse, PolicyEnforcementAgent, PolicyEvaluationRequest
from app.policy.investigation import (
    CombinedInvestigationRequest,
    CombinedInvestigationResponse,
    CombinedInvestigationService,
)
from app.policy.master import CategoryPolicyMasterService
from app.policy.opa_client import OPAClient

router = APIRouter(prefix="/api/v1", tags=["case-memory-and-policy"])


class CaseMemoryRetrieveApiRequest(BaseModel):
    grievance_id: str | None = None
    complaint_text: str = Field(min_length=3, max_length=8000)
    cipher_domain: str | None = None
    category_validated: bool = True
    query_language: str = "unknown"
    top_k: int = Field(default=5, ge=1, le=20)
    include_auxiliary: bool = True
    trace_id: str | None = None


class PolicyEvaluateApiRequest(BaseModel):
    grievance_id: str = Field(min_length=1, max_length=64)
    category_id: str | None = None
    subcategory_id: str | None = None
    classification_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    classification_source: str = "intake"
    sensitive: bool = False
    identity_hiding: bool = False
    proposed_action: str | None = None
    citizen_confirmed: bool = True
    dispute_open: bool = False
    resolution_conditions_met: bool = False
    has_human_approval: bool = False
    trace_id: str | None = None


class CombinedInvestigateApiRequest(BaseModel):
    grievance_id: str = Field(min_length=1, max_length=64)
    complaint_text: str = Field(min_length=3, max_length=8000)
    category_id: str | None = None
    subcategory_id: str | None = None
    category_validated: bool = False
    classification_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    sensitive: bool = False
    identity_hiding: bool = False
    proposed_action: str | None = None
    query_language: str = "unknown"
    top_k: int = Field(default=5, ge=1, le=20)
    include_auxiliary: bool = True
    trace_id: str | None = None


class PolicyApproveApiRequest(BaseModel):
    policy_id: str = Field(min_length=1, max_length=128)
    rationale: str | None = Field(default=None, max_length=1000)


@router.get("/policy/health")
async def policy_health(request: Request) -> dict[str, Any]:
    opa_ok = await OPAClient().health()
    return {
        "opa_reachable": opa_ok,
        "case_memory_model": "bge-m3",
        "status": "ready" if opa_ok else "degraded_opa_unreachable",
    }


@router.get("/policy/categories")
async def list_policy_categories(
    request: Request,
    principal: OperatorPrincipal = Depends(require_operator_read),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    master = CategoryPolicyMasterService()
    async with sf() as session:
        rows = await master.list_categories(session)
    return {"actor": principal.actor_ref, "count": len(rows), "categories": rows}


@router.get("/policy/audit")
async def get_policy_audit(
    request: Request,
    principal: OperatorPrincipal = Depends(require_operator_read),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    master = CategoryPolicyMasterService()
    async with sf() as session:
        audit = await master.list_policy_audit(session)
    return {"actor": principal.actor_ref, **audit}


@router.post("/policy/approve")
async def approve_policy_entry(
    payload: PolicyApproveApiRequest,
    request: Request,
    principal: OperatorPrincipal = Depends(require_operator_mutation),
) -> dict[str, Any]:
    if principal.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admin may approve policies.")
    sf = request.app.state.session_factory
    master = CategoryPolicyMasterService()
    async with sf() as session:
        ok = await master.approve_policy(
            session,
            policy_id=payload.policy_id,
            approved_by=principal.actor_ref,
            rationale=payload.rationale,
        )
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pending policy not found.")
    return {"approved": True, "policy_id": payload.policy_id, "approved_by": principal.actor_ref}


class PolicyReviewSettingRequest(BaseModel):
    policy_id: str = Field(min_length=1, max_length=128)
    human_review_required: bool
    reason: str = Field(min_length=10, max_length=500)
    confirmed: bool = False


@router.post("/policy/review-setting")
async def update_policy_review_setting_endpoint(
    payload: PolicyReviewSettingRequest,
    request: Request,
    principal: OperatorPrincipal = Depends(require_operator_read),
) -> dict[str, Any]:
    """Governed admin update for policy human_review_required with confirmation & immutable audit."""
    if principal.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admin may update policy review settings.")
    sf = request.app.state.session_factory
    master = CategoryPolicyMasterService()
    async with sf() as session:
        try:
            return await master.update_policy_review_setting(
                session,
                policy_id=payload.policy_id,
                human_review_required=payload.human_review_required,
                reason=payload.reason,
                updated_by=principal.actor_ref,
                confirmed=payload.confirmed,
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        except LookupError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


class EmergencyStopControlRequest(BaseModel):
    control_key: str = Field(default="global", min_length=1, max_length=64)
    reason: str = Field(min_length=3, max_length=300)


class CredentialRevocationRequest(BaseModel):
    scope_key: str = Field(min_length=1, max_length=160)
    revoked: bool = True
    reason: str = Field(min_length=3, max_length=300)


def _extract_operator_permissions(principal: OperatorPrincipal) -> frozenset[str]:
    perms = getattr(principal, "permissions", None)
    if perms:
        return frozenset(str(p) for p in perms)
    return frozenset()


@router.get("/policy/security-controls/status")
async def get_security_controls_status_endpoint(
    request: Request,
    principal: OperatorPrincipal = Depends(require_operator_read),
) -> dict[str, Any]:
    """Read-only status of shared DB emergency-stop controls and active scope revocations."""
    from app.policy.security_controls import get_security_controls_snapshot

    sf = request.app.state.session_factory
    try:
        snap = await get_security_controls_snapshot(sf)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "SECURITY_STATE_DB_UNAVAILABLE", "message": type(exc).__name__},
        ) from exc
    return {"actor": principal.actor_ref, **snap}


@router.post("/policy/security-controls/emergency-stop")
async def activate_emergency_stop_endpoint(
    payload: EmergencyStopControlRequest,
    request: Request,
    principal: OperatorPrincipal = Depends(require_operator_read),
) -> dict[str, Any]:
    from app.policy.security_controls import set_emergency_stop

    try:
        return await set_emergency_stop(
            request.app.state.session_factory,
            control_key=payload.control_key,
            paused=True,
            reason=payload.reason,
            actor_ref=principal.actor_ref,
            actor_permissions=_extract_operator_permissions(principal),
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.post("/policy/security-controls/emergency-stop/clear")
async def clear_emergency_stop_endpoint(
    payload: EmergencyStopControlRequest,
    request: Request,
    principal: OperatorPrincipal = Depends(require_operator_read),
) -> dict[str, Any]:
    from app.policy.security_controls import set_emergency_stop

    try:
        return await set_emergency_stop(
            request.app.state.session_factory,
            control_key=payload.control_key,
            paused=False,
            reason=payload.reason,
            actor_ref=principal.actor_ref,
            actor_permissions=_extract_operator_permissions(principal),
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.post("/policy/security-controls/revocations")
async def update_credential_revocation_endpoint(
    payload: CredentialRevocationRequest,
    request: Request,
    principal: OperatorPrincipal = Depends(require_operator_read),
) -> dict[str, Any]:
    from app.policy.security_controls import set_credential_revocation

    try:
        return await set_credential_revocation(
            request.app.state.session_factory,
            scope_key=payload.scope_key,
            revoked=payload.revoked,
            reason=payload.reason,
            actor_ref=principal.actor_ref,
            actor_permissions=_extract_operator_permissions(principal),
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.post("/case-memory/retrieve")
async def retrieve_case_memory(
    payload: CaseMemoryRetrieveApiRequest,
    request: Request,
    principal: OperatorPrincipal = Depends(require_operator_read),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    service = CaseMemoryRetrievalService()
    async with sf() as session:
        res = await service.retrieve_unified(
            session,
            query_text=payload.complaint_text,
            cipher_domain=payload.cipher_domain,
            category_validated=payload.category_validated,
            grievance_id=payload.grievance_id,
            actor_role=principal.role,
            query_language=payload.query_language,
            top_k=payload.top_k,
            include_auxiliary=payload.include_auxiliary,
            trace_id=payload.trace_id,
        )
    return asdict(res)


@router.post("/policy/evaluate", response_model=PolicyDecisionResponse)
async def evaluate_policy(
    payload: PolicyEvaluateApiRequest,
    request: Request,
    principal: OperatorPrincipal = Depends(require_operator_read),
) -> PolicyDecisionResponse:
    sf = request.app.state.session_factory
    agent = PolicyEnforcementAgent()
    req = PolicyEvaluationRequest(
        grievance_id=payload.grievance_id,
        category_id=payload.category_id,
        subcategory_id=payload.subcategory_id,
        classification_confidence=payload.classification_confidence,
        classification_source=payload.classification_source,
        sensitive=payload.sensitive,
        identity_hiding=payload.identity_hiding,
        proposed_action=payload.proposed_action,  # type: ignore[arg-type]
        actor_id=principal.subject,
        actor_role=principal.role,
        citizen_confirmed=payload.citizen_confirmed,
        dispute_open=payload.dispute_open,
        resolution_conditions_met=payload.resolution_conditions_met,
        has_human_approval=payload.has_human_approval,
        trace_id=payload.trace_id,
    )
    async with sf() as session:
        return await agent.evaluate(session, req)


@router.post("/investigations/read-only", response_model=CombinedInvestigationResponse)
async def investigate_read_only(
    payload: CombinedInvestigateApiRequest,
    request: Request,
    principal: OperatorPrincipal = Depends(require_operator_read),
) -> CombinedInvestigationResponse:
    sf = request.app.state.session_factory
    service = CombinedInvestigationService()
    req = CombinedInvestigationRequest(
        grievance_id=payload.grievance_id,
        complaint_text=payload.complaint_text,
        category_id=payload.category_id,
        subcategory_id=payload.subcategory_id,
        category_validated=payload.category_validated,
        classification_confidence=payload.classification_confidence,
        sensitive=payload.sensitive,
        identity_hiding=payload.identity_hiding,
        proposed_action=payload.proposed_action,
        query_language=payload.query_language,
        actor_id=principal.subject,
        actor_role=principal.role,
        top_k=payload.top_k,
        include_auxiliary=payload.include_auxiliary,
        trace_id=payload.trace_id,
    )
    return await service.investigate(req=req, session_factory=sf)
