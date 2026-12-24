"""Pydantic v2 contracts for the CIPHER Developer Observatory API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class DeveloperLoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=128)
    password: str = Field(..., min_length=1, max_length=256)


class DeveloperSessionResponse(BaseModel):
    authenticated: bool = True
    username: str
    role: Literal["developer_observer_readonly"] = "developer_observer_readonly"
    expires_at: str
    csrf_token: str


class DeveloperLogoutResponse(BaseModel):
    logged_out: bool = True


class PipelineStageSummary(BaseModel):
    stage: str
    label: str
    status: str
    agent_name: str | None = None
    event_count: int = 0
    duration_ms: int | None = None
    provider_name: str | None = None
    model_name: str | None = None
    runtime_mode: str | None = None
    started_at: str | None = None
    completed_at: str | None = None
    error_detail: str | None = None
    explanation: str | None = None


class ExecutionEventOut(BaseModel):
    event_id: str
    execution_id: str
    grievance_id: str | None = None
    sequence_no: int
    created_at: str
    stage: str
    agent_name: str
    event_type: str
    status: str
    duration_ms: int | None = None
    provider_name: str | None = None
    model_name: str | None = None
    runtime_mode: str | None = None
    sanitized_input: Any = None
    sanitized_output: Any = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    error_detail: str | None = None


class ExecutionRunSummary(BaseModel):
    execution_id: str
    grievance_id: str | None = None
    conversation_id: str | None = None
    trace_id: str | None = None
    channel: str
    status: str
    primary_domain: str | None = None
    subcategory: str | None = None
    detected_language: str | None = None
    preferred_language: str | None = None
    runtime_mode: str | None = None
    provider_name: str | None = None
    model_name: str | None = None
    is_restricted_domain: bool = False
    event_count: int = 0
    created_at: str
    updated_at: str
    completed_at: str | None = None


class ExecutionStatsSummary(BaseModel):
    total: int = 0
    running: int = 0
    completed: int = 0
    approved_by_human: int = 0
    rejected_by_human: int = 0
    awaiting_citizen: int = 0
    failed_or_degraded: int = 0
    awaiting_human_or_review: int = 0


class ExecutionListResponse(BaseModel):
    items: list[ExecutionRunSummary]
    total: int
    limit: int
    offset: int
    stats: ExecutionStatsSummary


class ExecutionTraceInfo(BaseModel):
    execution_id: str
    grievance_id: str | None = None
    conversation_id: str | None = None
    trace_id: str | None = None
    langsmith_enabled: bool = False
    langsmith_project: str | None = None
    langsmith_url: str | None = None


class DecisionExplanationItem(BaseModel):
    stage: str
    title: str
    status: str
    summary: str
    details: list[str] = Field(default_factory=list)


class GovernanceHitlSummary(BaseModel):
    grievance_status: str | None = None
    policy_decision_id: str | None = None
    policy_status: str | None = None
    policy_version: str | None = None
    policy_reason_codes: list[str] = Field(default_factory=list)
    classification_confidence: float | None = None
    recommended_department: str | None = None
    assigned_officer_id: str | None = None
    work_order_id: str | None = None
    work_order_status: str | None = None
    last_hitl_decision: str | None = None
    decided_by: str | None = None


class ExecutionRunDetail(BaseModel):
    run: ExecutionRunSummary
    metadata: dict[str, Any] = Field(default_factory=dict)
    governance_summary: GovernanceHitlSummary | None = None
    stages: list[PipelineStageSummary]
    explanations: list[DecisionExplanationItem]
    trace: ExecutionTraceInfo
    events: list[ExecutionEventOut]
    available_artifacts: list[str]


class ArtifactTabPayload(BaseModel):
    key: str
    label: str
    stage: str
    event_type: str
    sequence_no: int
    created_at: str
    provider_name: str | None = None
    model_name: str | None = None
    runtime_mode: str | None = None
    redaction_applied: bool = False
    redacted_fields: list[str] = Field(default_factory=list)
    truncated: bool = False
    data: Any


class ExecutionArtifactsResponse(BaseModel):
    execution_id: str
    grievance_id: str | None = None
    is_restricted_domain: bool = False
    artifacts: list[ArtifactTabPayload]


class ComponentHealthStatus(BaseModel):
    component: str
    status: Literal["OK", "DEGRADED", "UNAVAILABLE", "UNCONFIGURED"]
    detail: str
    metrics: dict[str, Any] = Field(default_factory=dict)


class DeveloperHealthResponse(BaseModel):
    checked_at: str
    overall_status: Literal["OK", "DEGRADED"]
    components: list[ComponentHealthStatus]


def iso_or_none(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.isoformat()
