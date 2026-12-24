"""Pydantic schemas for Phase 2.9 Centralized Failure Management & Recovery."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

FailureOperationType = Literal[
    "telegram_intake",
    "gmail_intake",
    "sarvam_processing",
    "evidence_extraction",
    "outbound_delivery",
    "n8n_execution",
]

FailureState = Literal[
    "OPEN",
    "RETRY_SCHEDULED",
    "RETRYING",
    "RESOLVED",
    "EXHAUSTED",
    "NEEDS_OPERATOR",
    "CANCELLED",
]

OperatorActionType = Literal["inspect", "retry", "resolve", "cancel"]


class FailureReportRequest(BaseModel):
    operation_type: FailureOperationType
    source_channel: str = Field(..., min_length=1, max_length=32)
    source_record_ref: str = Field(..., min_length=1, max_length=128)
    conversation_id: str | None = Field(default=None, max_length=64)
    draft_id: str | None = Field(default=None, max_length=64)
    workflow_id: str | None = Field(default=None, max_length=128)
    execution_id: str | None = Field(default=None, max_length=128)
    error_code: str = Field(..., min_length=1, max_length=64)
    diagnostic_message: str = Field(..., min_length=1, max_length=2000)
    http_status: int | None = Field(default=None, ge=100, le=599)
    retry_after_seconds: int | None = Field(default=None, ge=1, le=86400)
    retryable_hint: bool | None = None
    delivery_ambiguous: bool = False
    is_duplicate: bool = False
    idempotency_key: str | None = Field(default=None, max_length=192)
    safe_context: dict[str, Any] = Field(default_factory=dict)


class FailureRecordResponse(BaseModel):
    failure_id: str
    operation_type: str
    source_channel: str
    source_record_ref: str
    conversation_id: str | None = None
    draft_id: str | None = None
    workflow_id: str | None = None
    execution_id: str | None = None
    failure_category: str
    error_code: str
    sanitized_diagnostic_message: str
    retryable: bool
    state: str
    attempt_count: int
    max_attempts: int
    next_retry_at: datetime | None = None
    first_failure_at: datetime
    last_failure_at: datetime
    resolved_at: datetime | None = None
    idempotency_key: str
    safe_context: dict[str, Any] = Field(default_factory=dict)
    worker_id: str | None = None
    last_operator_actor: str | None = None
    last_operator_action: str | None = None
    resolution_note: str | None = None
    duplicate_report: bool = False


class FailureSummaryResponse(BaseModel):
    open: int = 0
    retry_scheduled: int = 0
    retrying: int = 0
    exhausted: int = 0
    needs_operator: int = 0
    resolved: int = 0
    cancelled: int = 0
    total: int = 0


class FailureListResponse(BaseModel):
    count: int
    summary: FailureSummaryResponse
    failures: list[FailureRecordResponse] = Field(default_factory=list)


class FailureDueListResponse(BaseModel):
    count: int
    failures: list[FailureRecordResponse] = Field(default_factory=list)


class FailureClaimRequest(BaseModel):
    worker_id: str = Field(default="n8n-workflow-06", min_length=1, max_length=64)


class FailureRetryResultRequest(BaseModel):
    success: bool
    error_code: str | None = Field(default=None, max_length=64)
    diagnostic_message: str | None = Field(default=None, max_length=2000)
    http_status: int | None = Field(default=None, ge=100, le=599)
    retry_after_seconds: int | None = Field(default=None, ge=1, le=86400)
    delivery_ambiguous: bool = False
    resolution_note: str | None = Field(default=None, max_length=500)


class FailureResolveRequest(BaseModel):
    resolution_note: str | None = Field(default=None, max_length=500)
    actor_ref: str = Field(default="n8n:workflow-06", min_length=1, max_length=128)


class FailureCancelRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)
    actor_ref: str = Field(default="n8n:workflow-06", min_length=1, max_length=128)


class FailureRecoveryPlanResponse(BaseModel):
    failure_id: str
    operation_type: str
    recovery_action: Literal[
        "replay_stored_message_via_workflow_00",
        "delegate_to_evidence_worker",
        "check_outbound_delivery",
        "resolved_idempotent_noop",
        "operator_required",
        "unsupported",
    ]
    can_execute: bool
    reason: str
    replay_payload: dict[str, Any] = Field(default_factory=dict)


class OperatorFailureActionRequest(BaseModel):
    action: OperatorActionType
    note: str | None = Field(default=None, max_length=500)
