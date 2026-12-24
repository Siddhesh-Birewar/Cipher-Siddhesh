"""Typed Pydantic v2 contracts for the CIPHER Predictive Intelligence Agent."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

CapabilityStatus = Literal[
    "AVAILABLE",
    "INSUFFICIENT_DATA",
    "SLA_UNCONFIGURED",
    "MODEL_UNAVAILABLE",
    "NOT_APPLICABLE",
    "PREDICTION_FAILED",
]

SlaRiskState = Literal[
    "ON_TRACK",
    "AT_RISK",
    "BREACH_IMMINENT",
    "BREACHED",
    "PAUSED",
    "SLA_UNCONFIGURED",
    "INSUFFICIENT_DATA",
]

AlertStatus = Literal[
    "GENERATED",
    "ACKNOWLEDGED",
    "SUPERSEDED",
    "RESOLVED",
    "DISMISSED",
]

RULE_ENGINE_VERSION = "cipher-pred-rules-v1.0"
MIN_COHORT_COMPLETED_RECORDS = 30
MIN_RECURRENCE_INCIDENTS = 2


class SlaConfigSpec(BaseModel):
    sla_config_id: str
    config_version: str = "1.0"
    category_code: str
    subcategory_code: str | None = None
    department_code: str = "UNCONFIGURED"
    stage_name: str = "RESOLUTION"
    target_hours: int = Field(gt=0)
    calendar_mode: str = "CALENDAR_24X7"
    at_risk_threshold_pct: float = Field(default=0.75, gt=0.0, lt=1.0)
    imminent_threshold_pct: float = Field(default=0.90, gt=0.0, le=1.0)
    pause_allowed: bool = False
    max_extension_hours: int = Field(default=0, ge=0)
    approval_status: str = "PENDING_APPROVAL"
    effective_from: datetime
    effective_to: datetime | None = None
    source_reference: str | None = None


class SlaRiskResult(BaseModel):
    capability_status: CapabilityStatus
    risk_state: SlaRiskState
    is_actual_breach: bool = False
    is_predicted_risk: bool = False
    stage_name: str = "RESOLUTION"
    sla_config_id: str | None = None
    sla_config_version: str | None = None
    target_hours: int | None = None
    approved_extension_hours: float = 0.0
    elapsed_hours: float | None = None
    active_working_hours: float | None = None
    paused_hours: float = 0.0
    remaining_hours: float | None = None
    deadline_at: datetime | None = None
    time_consumed_pct: float | None = None
    rule_version: str = RULE_ENGINE_VERSION
    reason_codes: list[str] = Field(default_factory=list)
    contributing_features: dict[str, Any] = Field(default_factory=dict)
    explanation: str
    evaluated_at: datetime


class ResolutionTimeResult(BaseModel):
    capability_status: CapabilityStatus
    method: str = "cohort_statistical_baseline"
    model_version: str = "disabled-insufficient-data"
    cohort_domain: str | None = None
    cohort_subcategory: str | None = None
    sample_size_completed: int = 0
    min_required_sample_size: int = MIN_COHORT_COMPLETED_RECORDS
    median_hours: float | None = None
    p25_hours: float | None = None
    p75_hours: float | None = None
    p90_hours: float | None = None
    uncertainty_note: str
    is_estimate_not_promise: bool = True
    evaluated_at: datetime


class RecurrencePatternFinding(BaseModel):
    pattern_key: str
    domain_id: str
    subcategory_code: str | None = None
    relationship_type: str
    distinct_root_incidents: int
    total_linked_grievances: int
    duplicate_submissions_excluded_from_recurrence: int
    observation_window_days: int
    root_incident_ids: list[str] = Field(default_factory=list)
    grievance_ids_masked: list[str] = Field(default_factory=list)
    is_restricted_masked: bool = False
    uncertainty_note: str
    explanation: str


class RecurrenceIntelligenceResult(BaseModel):
    capability_status: CapabilityStatus
    observation_window_days: int = 30
    min_evidence_threshold: int = MIN_RECURRENCE_INCIDENTS
    total_root_incidents_observed: int = 0
    total_grouped_grievances: int = 0
    duplicate_submissions_count: int = 0
    findings: list[RecurrencePatternFinding] = Field(default_factory=list)
    reason_codes: list[str] = Field(default_factory=list)
    explanation: str
    evaluated_at: datetime


class PriorityAssessmentResult(BaseModel):
    capability_status: CapabilityStatus
    recommended_priority: Literal["P1", "P2", "P3", "P4", "NOT_ASSESSED"] = "NOT_ASSESSED"
    severity_input: str | None = None
    urgency_input: str | None = None
    emergency_flag: bool = False
    sensitive_safeguarding: bool = False
    distinct_affected_grievances: int = 1
    duplicate_submissions_ignored: int = 0
    affected_population_verified: int | None = None
    human_review_required: bool = True
    confidence: float | None = None
    uncertainty_note: str
    reason_codes: list[str] = Field(default_factory=list)
    rule_version: str = RULE_ENGINE_VERSION
    explanation: str
    evaluated_at: datetime


class BottleneckFinding(BaseModel):
    scope_key: str
    domain_id: str | None = None
    department_code: str | None = None
    stage_name: str | None = None
    active_grievances: int = 0
    unassigned_count: int = 0
    capacity_denominator: int | None = None
    utilization_pct: float | None = None
    note: str


class BottleneckAnalysisResult(BaseModel):
    capability_status: CapabilityStatus
    department_configured_subcategories: int = 0
    department_unconfigured_subcategories: int = 0
    findings: list[BottleneckFinding] = Field(default_factory=list)
    reason_codes: list[str] = Field(default_factory=list)
    explanation: str
    evaluated_at: datetime


class PredictiveAlertOut(BaseModel):
    alert_id: str
    idempotency_key: str
    alert_type: str
    grievance_id: str | None = None
    root_incident_id: str | None = None
    domain_id: str | None = None
    severity: str
    status: AlertStatus
    recipient_scope: str
    reason_codes: list[str] = Field(default_factory=list)
    evidence: dict[str, Any] = Field(default_factory=dict)
    audit_actor: str = "AI_SYSTEM"
    created_at: datetime


class GrievancePredictionResponse(BaseModel):
    grievance_id: str
    domain_id: str | None = None
    subcategory_code: str | None = None
    ai_generated_disclaimer: str = (
        "AI-generated analytical output for human review; not a verified fact, SLA promise, or automated action."
    )
    sla_risk: SlaRiskResult
    resolution_time: ResolutionTimeResult
    priority_assessment: PriorityAssessmentResult
    alerts_generated: list[PredictiveAlertOut] = Field(default_factory=list)
    persisted: bool = False
    trace_id: str | None = None
    evaluated_at: datetime


class PredictiveSummaryResponse(BaseModel):
    total_authorized_grievances: int
    sla_risk_counts: dict[str, int]
    actual_breached_count: int
    predicted_at_risk_count: int
    predicted_imminent_count: int
    sla_unconfigured_count: int
    completed_grievances_count: int
    resolution_model_status: CapabilityStatus
    recurrence: RecurrenceIntelligenceResult
    bottlenecks: BottleneckAnalysisResult
    active_alerts_count: int
    persisted_assessments_count: int
    last_evaluated_at: datetime
    ai_generated_disclaimer: str = (
        "All predictive outputs are analytical signals for human review; no automated actions or notifications are dispatched."
    )


class AlertAcknowledgeRequest(BaseModel):
    status: Literal["ACKNOWLEDGED", "DISMISSED", "RESOLVED"]
    reason: str = Field(min_length=3, max_length=500)


class SlaConfigCreateRequest(BaseModel):
    category_code: str = Field(min_length=2, max_length=64)
    subcategory_code: str | None = Field(default=None, max_length=128)
    department_code: str = Field(default="UNCONFIGURED", max_length=64)
    stage_name: str = Field(default="RESOLUTION", max_length=64)
    target_hours: int = Field(gt=0, le=8760)
    calendar_mode: Literal["CALENDAR_24X7", "BUSINESS_HOURS"] = "CALENDAR_24X7"
    at_risk_threshold_pct: float = Field(default=0.75, gt=0.0, lt=1.0)
    imminent_threshold_pct: float = Field(default=0.90, gt=0.0, le=1.0)
    pause_allowed: bool = False
    max_extension_hours: int = Field(default=0, ge=0, le=720)
    source_reference: str = Field(min_length=3, max_length=500)
