"""Strict Pydantic v2 contracts for the CIPHER Action Orchestrator Agent."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

ActionType = Literal[
    "ACKNOWLEDGE_GRIEVANCE",
    "ASSIGN_DEPARTMENT",
    "ASSIGN_OFFICER",
    "REASSIGN_GRIEVANCE",
    "UPDATE_GRIEVANCE_STATUS",
    "CREATE_WORK_ORDER",
    "RECORD_INVESTIGATION_NOTE",
    "REQUEST_CLARIFICATION",
    "REQUEST_HUMAN_REVIEW",
    "GENERATE_RESOLUTION_PROPOSAL",
    "APPROVE_RESOLUTION",
    "REJECT_RESOLUTION_PROPOSAL",
    "REOPEN_GRIEVANCE",
    "CREATE_ESCALATION",
    "DISPATCH_NOTIFICATION",
]

ActionStatus = Literal[
    "AUTHORIZED",
    "REQUIRES_HUMAN_APPROVAL",
    "DENIED",
    "EXECUTED",
    "RETRY_PENDING",
    "FAILED",
    "NOT_CONFIGURED",
]

# Absolute universal prohibitions — never allowed regardless of approval or confidence
PROHIBITED_ACTIONS: frozenset[str] = frozenset(
    {
        "AI_REJECT",
        "AI_DETERMINE_LIABILITY",
        "DELETE_GRIEVANCE",
        "SILENT_DROP",
    }
)


class ActionRequest(BaseModel):
    action_id: str | None = None
    grievance_id: str = Field(min_length=1, max_length=64)
    root_incident_id: str | None = None
    action_type: str = Field(min_length=1, max_length=64)
    payload: dict[str, Any] = Field(default_factory=dict)
    requested_actor_kind: Literal["AI_SYSTEM", "HUMAN"] = "HUMAN"
    policy_decision_id: str | None = None
    human_approved: bool = False
    trace_id: str | None = None
    idempotency_key: str = Field(min_length=4, max_length=180)


class ActionAuthorization(BaseModel):
    authorization_status: Literal["AUTHORIZED", "REQUIRES_HUMAN_APPROVAL", "DENIED", "NOT_CONFIGURED"]
    policy_decision_id: str | None = None
    policy_version: str | None = None
    permitted_scope: str | None = None
    human_approval_required: bool = True
    reason_codes: list[str] = Field(default_factory=list)
    rationale: str


class ActionExecutionResult(BaseModel):
    action_id: str
    grievance_id: str
    action_type: str
    status: ActionStatus
    authorization: ActionAuthorization
    persisted_state_ref: str | None = None
    actor_ref: str
    audit_event_recorded: bool = False
    idempotent_replay: bool = False
    error_detail: str | None = None
    trace_id: str | None = None
    executed_at: datetime


class DepartmentCreateRequest(BaseModel):
    department_code: str = Field(min_length=2, max_length=64)
    department_name: str = Field(min_length=2, max_length=255)
    supported_domains: list[str] = Field(default_factory=list)
    supported_subcategories: list[str] = Field(default_factory=list)
    jurisdiction_scope: str = "UNCONFIGURED"
    provenance: str = "CIPHER_ADMIN_GOVERNED"


class OfficerCreateRequest(BaseModel):
    officer_id: str = Field(min_length=2, max_length=96)
    identity_ref: str = Field(min_length=3, max_length=255)
    display_name: str = Field(min_length=2, max_length=255)
    department_code: str | None = None
    allowed_domains: list[str] = Field(default_factory=list)
    jurisdiction_scope: str = "UNCONFIGURED"
    sensitive_clearance: bool = False
    capacity_limit: int | None = Field(default=None, gt=0)


class WorkOrderCreateRequest(BaseModel):
    grievance_id: str = Field(min_length=1, max_length=64)
    root_incident_id: str | None = None
    department_code: str | None = None
    assigned_officer_id: str | None = None
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=3, max_length=4000)
    priority: Literal["P1", "P2", "P3", "P4"] = "P3"
    due_at: datetime | None = None
    trace_id: str | None = None


class ResolutionProposalCreateRequest(BaseModel):
    grievance_id: str = Field(min_length=1, max_length=64)
    outcome_summary: str = Field(min_length=5, max_length=4000)
    proposal_source: Literal["AI_SUGGESTION", "OFFICER"] = "OFFICER"
    evidence_refs: list[str] = Field(default_factory=list)
    trace_id: str | None = None


class CitizenResolutionReviewRequest(BaseModel):
    grievance_id: str = Field(min_length=1, max_length=64)
    decision: Literal["CONFIRM", "DISPUTE"]
    reason: str = Field(min_length=3, max_length=2000)
    evidence_refs: list[str] = Field(default_factory=list)
    idempotency_key: str = Field(min_length=4, max_length=180)


class WorkOrderUpdateRequest(BaseModel):
    status: Literal["OPEN", "IN_PROGRESS", "COMPLETED", "CANCELLED"] | None = None
    assigned_officer_id: str | None = None
    department_code: str | None = None
    reason: str = Field(min_length=3, max_length=500)


class ProposalReviewRequest(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    reason: str = Field(min_length=3, max_length=1000)


class ExecutionDecisionRequest(BaseModel):
    mode: Literal["approve", "retry"]
    reason: str = Field(min_length=3, max_length=1000)


class OfficerUpdateRequest(BaseModel):
    is_active: bool | None = None
    capacity_limit: int | None = Field(default=None, gt=0, le=500)
    department_code: str | None = None
