"""Typed Pydantic schemas for the live CIPHER Administrator Queue Dashboard."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.admin_dashboard.resolution_prediction import (
    CaseCompletenessOut,
    ResolutionTimelinePredictionOut,
)
from app.predictive_intelligence.schemas import GrievancePredictionResponse


class AdminPrincipalOut(BaseModel):
    subject: str
    email: str
    display_name: str
    role: str
    allowed_domains: list[str]
    sensitive_clearance: bool
    can_view_restricted_content: bool
    can_view_cross_domain_aggregates: bool
    can_mutate: bool
    is_read_only: bool
    department_code: str | None = None
    jurisdiction_scope: str | None = None
    workspace_slug: str = "district"
    profile_label: str = "Administrator"
    auth_source: str = "supabase_jwt"


class AdminLoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)
    expected_domain: str | None = Field(default=None, max_length=32)


class AdminLoginResponse(BaseModel):
    access_token: str
    refresh_token: str | None = None
    expires_in: int | None = None
    principal: AdminPrincipalOut
    redirect_path: str


class AdminRefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=4096)


class AdminProvisionRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str | None = Field(default=None, min_length=8, max_length=256)
    display_name: str | None = Field(default=None, max_length=160)
    cipher_role: Literal[
        "admin",
        "district_admin",
        "cybercrime_admin",
        "online_fraud_admin",
        "women_safety_admin",
        "child_safety_admin",
        "supervisor",
        "intake_officer",
        "restricted_specialist",
        "auditor",
    ]
    cipher_domains: list[str] | None = None
    cipher_sensitive_clearance: bool | None = None
    department_code: str | None = Field(default=None, max_length=64)
    jurisdiction_scope: str | None = Field(default=None, max_length=128)


class AdminProvisionResponse(BaseModel):
    user_id: str
    email: str
    cipher_role: str
    cipher_domains: list[str]
    cipher_sensitive_clearance: bool
    action: Literal["CREATED", "INVITED", "UPDATED"]
    audit_event_recorded: bool


class AdminOptionItem(BaseModel):
    value: str
    label: str
    domain_id: str | None = None
    count: int | None = None
    is_restricted: bool = False


class AdminFilterOptionsResponse(BaseModel):
    domains: list[AdminOptionItem]
    subcategories: list[AdminOptionItem]
    statuses: list[AdminOptionItem]
    channels: list[AdminOptionItem]
    departments: list[AdminOptionItem]
    sla_states: list[AdminOptionItem]
    taxonomy_source: str = "public.cipher_category_master"
    department_configuration_status: str = "UNCONFIGURED"
    sla_configuration_status: str = "UNCONFIGURED"


class AdminKpisResponse(BaseModel):
    total_accessible_grievances: int
    open_grievances: int
    emergency_flagged: int
    emergency_assessment_status: Literal["ASSESSED", "NOT_ASSESSED"]
    unassigned_grievances: int
    sla_at_risk: int
    sla_breached: int
    sla_unconfigured_count: int
    sla_provenance_status: Literal["CONFIGURED", "UNCONFIGURED", "MIXED"]
    resolved_in_period: int
    period_start: datetime
    period_end: datetime
    period_days: int
    human_review_required_count: int
    duplicate_or_grouped_grievances: int
    unique_root_incidents: int
    policy_decisions_count: int
    last_refreshed_at: datetime
    scope_domains: list[str]
    restricted_content_included: bool
    kpi_definitions: dict[str, str]


class AdminDuplicateLinkSummary(BaseModel):
    root_incident_id: str
    relationship_type: str
    similarity_score: float | None = None
    decision_status: str | None = None
    confidence: float | None = None
    human_approval_status: str | None = None
    active: bool = True


class AdminPolicySummary(BaseModel):
    decision_id: str
    decision: str
    policy_version: str | None = None
    sensitive: bool
    identity_hiding: bool
    human_review_required: bool
    reason_codes: list[str] = Field(default_factory=list)
    decision_rationale: str | None = None
    created_at: datetime


class AdminQueueItem(BaseModel):
    grievance_id: str
    primary_domain: str | None = None
    category: str
    subcategory_code: str | None = None
    summary: str | None = None
    description_snippet: str | None = None
    summary_status: Literal["AVAILABLE", "UNAVAILABLE"] = "UNAVAILABLE"
    status: str
    status_label: str
    originating_channel: str
    language: str
    location: str | None = None
    created_at: datetime
    severity: str | None = None
    urgency: str | None = None
    priority: str | None = None
    is_emergency: bool = False
    emergency_source: str | None = None
    sensitivity_flag: bool = False
    identity_hiding: bool = False
    human_review_required: bool = False
    assigned_department: str | None = None
    assigned_officer: str | None = None
    assigned_officer_label: str | None = None
    assigned_role: str | None = None
    sla_status: Literal["ON_TRACK", "AT_RISK", "BREACHED", "UNCONFIGURED", "NOT_APPLICABLE"] = "UNCONFIGURED"
    sla_hours: int | None = None
    sla_remaining_hours: float | None = None
    duplicate_link: AdminDuplicateLinkSummary | None = None
    policy_summary: AdminPolicySummary | None = None
    policy_reason_code: str | None = None
    ai_confidence: float | None = None
    ai_model_name: str | None = None
    needs_attention: bool = False
    attention_reasons: list[str] = Field(default_factory=list)
    priority_score: float = 0.0
    priority_level: Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"] = "MEDIUM"
    priority_reasons: list[str] = Field(default_factory=list)
    is_overdue: bool = False
    cluster_size: int = 1
    recommended_next_action: str | None = None
    evidence_count: int = 0
    is_restricted_masked: bool = False


class AdminQueueResponse(BaseModel):
    items: list[AdminQueueItem]
    total: int
    active_count: int = 0
    resolved_count: int = 0
    page: int
    page_size: int
    total_pages: int
    sort_by: str
    sort_dir: Literal["asc", "desc"]
    last_refreshed_at: datetime
    applied_scope_domains: list[str]


class AdminAnalyticsBucket(BaseModel):
    key: str
    label: str
    count: int
    is_restricted: bool = False


class AdminAnalyticsResponse(BaseModel):
    total_grievances: int
    by_domain: list[AdminAnalyticsBucket]
    by_status: list[AdminAnalyticsBucket]
    by_channel: list[AdminAnalyticsBucket]
    by_review_state: list[AdminAnalyticsBucket]
    by_policy_approval: list[AdminAnalyticsBucket]
    by_duplicate_relationship: list[AdminAnalyticsBucket]
    unique_root_incidents: int
    sla_configured_subcategories: int
    sla_unconfigured_subcategories: int
    restricted_aggregate_note: str | None = None
    last_refreshed_at: datetime


class AdminStatusEventOut(BaseModel):
    id: int
    from_state: str | None = None
    to_state: str
    reason: str | None = None
    created_at: datetime | None = None
    timestamp_status: Literal["VALID", "MISSING", "INVALID"] = "VALID"


class AdminEvidenceItemOut(BaseModel):
    evidence_id: str
    original_filename: str
    detected_mime_type: str
    file_size: int
    malware_scan_status: str
    processing_status: str
    evidence_type: str
    uploaded_at: datetime


class AdminAuditItemOut(BaseModel):
    id: int
    event_type: str
    actor_ref: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime | None = None
    timestamp_status: Literal["VALID", "MISSING", "INVALID"] = "VALID"


class AdminRelatedCaseItemOut(BaseModel):
    case_id: str
    source_record_id: str | None = None
    domain: str | None = None
    subcategory: str | None = None
    jurisdiction: str | None = None
    similarity_score: float | None = None
    summary: str | None = None
    source_dataset: str | None = None
    has_documented_resolution: bool = False


class AdminCaseDetailResponse(BaseModel):
    grievance: AdminQueueItem
    description: str | None = None
    original_text: str | None = None
    normalized_text: str | None = None
    citizen_name: str | None = None
    citizen_email_masked: str | None = None
    email_verification_status: str | None = None
    classification_status: str | None = None
    taxonomy_version: str | None = None
    missing_fields: list[str] = Field(default_factory=list)
    policy_history: list[AdminPolicySummary] = Field(default_factory=list)
    match_events: list[dict[str, Any]] = Field(default_factory=list)
    evidence: list[AdminEvidenceItemOut] = Field(default_factory=list)
    status_events: list[AdminStatusEventOut] = Field(default_factory=list)
    recent_audit: list[AdminAuditItemOut] = Field(default_factory=list)
    ai_analysis_status: Literal["AVAILABLE", "NOT_ASSESSED"] = "NOT_ASSESSED"
    case_memory_status: Literal["READY", "NO_CORPUS_AVAILABLE", "ACCESS_RESTRICTED"] = "READY"
    related_cases: list[AdminRelatedCaseItemOut] = Field(default_factory=list)
    allowed_triage_actions: list[str] = Field(default_factory=list)


class AdminAssignableAdminOut(BaseModel):
    identifier: str
    display_name: str
    email: str | None = None
    role: str
    allowed_domains: list[str] = Field(default_factory=list)
    department_code: str | None = None
    source: Literal["supabase_auth", "cipher_officers", "domain_role_queue"] = "supabase_auth"
    is_domain_match: bool = False


class AdminAssignableOptionsResponse(BaseModel):
    admins: list[AdminAssignableAdminOut] = Field(default_factory=list)
    departments: list[AdminOptionItem] = Field(default_factory=list)
    domain_filter: str | None = None
    note: str | None = None


class AdminTriageActionRequest(BaseModel):
    action: Literal[
        "acknowledge_review",
        "update_status",
        "record_note",
        "assign_admin",
        "override_priority",
        "reassign_department",
    ]
    new_status: str | None = Field(default=None, max_length=32)
    assigned_officer: str | None = Field(default=None, max_length=254)
    assigned_department: str | None = Field(default=None, max_length=64)
    override_priority: Literal["P1", "P2", "P3", "P4"] | None = None
    target_department: str | None = Field(default=None, max_length=128)
    target_domain: str | None = Field(default=None, max_length=64)
    reason: str | None = Field(default=None, max_length=1000)
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _validate_justification_and_override(self) -> "AdminTriageActionRequest":
        justification = (self.notes or self.reason or "").strip()
        if len(justification) < 3:
            raise ValueError("A reason or notes justification (at least 3 characters) is required.")
        if self.action == "override_priority" and self.override_priority is None:
            raise ValueError("override_priority ('P1'|'P2'|'P3'|'P4') is required when action is 'override_priority'.")
        if self.action == "reassign_department" and not (
            (self.target_department or "").strip() or (self.target_domain or "").strip()
        ):
            raise ValueError("target_department or target_domain is required when action is 'reassign_department'.")
        return self


class AdminTriageActionResponse(BaseModel):
    grievance_id: str
    action: str
    status: str
    human_review_required: bool
    assigned_officer: str | None = None
    assigned_officer_label: str | None = None
    assigned_role: str | None = None
    assigned_department: str | None = None
    actor_ref: str
    audit_event_recorded: bool
    executed_at: datetime
    message: str
    priority: str | None = None
    priority_score: int | None = None
    priority_reasons: list[str] | None = None
    assigned_department: str | None = None


class AdminAiBriefOut(BaseModel):
    available: bool = False
    model_name: str | None = None
    model_version: str | None = None
    detected_language: str | None = None
    structured_summary: str | None = None
    normalized_description: str | None = None
    incident_facts: dict[str, Any] = Field(default_factory=dict)
    confidence_metadata: dict[str, Any] = Field(default_factory=dict)
    sensitivity_flags: list[str] = Field(default_factory=list)
    related_case_suggestions: list[dict[str, Any]] = Field(default_factory=list)
    suggested_clarification_questions: list[str] = Field(default_factory=list)
    human_review_status: str | None = None
    processing_status: str | None = None
    error_details: str | None = None
    severity: str | None = None
    urgency: str | None = None
    affected_population: str | None = None
    recommended_next_action: str | None = None
    llm_mode: str | None = None
    processing_completed_at: datetime | None = None


class AdminBulkTriageRequest(BaseModel):
    grievance_ids: list[str] = Field(min_length=1, max_length=50)
    action: Literal["acknowledge_review", "update_status", "assign_admin"]
    new_status: str | None = Field(default=None, max_length=32)
    assigned_officer: str | None = Field(default=None, max_length=254)
    assigned_department: str | None = Field(default=None, max_length=64)
    reason: str = Field(min_length=3, max_length=1000)


class AdminBulkTriageResponse(BaseModel):
    requested: int
    succeeded: int
    failed: int
    results: list[dict[str, Any]] = Field(default_factory=list)


class AdminRelatedIncidentMemberOut(BaseModel):
    grievance_id: str
    root_incident_id: str
    primary_domain: str | None = None
    status: str
    relationship_type: str
    similarity_score: float | None = None
    location: str | None = None
    created_at: datetime
    is_current: bool = False


class AdminActivityItemOut(BaseModel):
    id: str
    category: Literal[
        "SUBMISSION",
        "AI_ANALYSIS",
        "POLICY",
        "DUPLICATE",
        "STATUS",
        "COMMUNICATION",
        "AUDIT",
    ]
    actor_kind: Literal["AI_SYSTEM", "HUMAN_ADMIN", "CITIZEN", "SYSTEM"]
    actor_label: str
    title: str
    summary: str | None = None
    timestamp: datetime | None = None
    timestamp_status: Literal["VALID", "MISSING", "INVALID"] = "VALID"
    metadata: dict[str, Any] = Field(default_factory=dict)


class AdminTimelinePaginationOut(BaseModel):
    total_count: int
    limit: int
    has_more: bool
    next_cursor: str | None = None


class AdminCaseDashboardResponse(BaseModel):
    detail: AdminCaseDetailResponse
    resolution_prediction: ResolutionTimelinePredictionOut
    predictive_intelligence: GrievancePredictionResponse | None = None
    predictive_intelligence_error: str | None = None
    completeness: CaseCompletenessOut
    assignable_admins: AdminAssignableOptionsResponse
    ai_brief: AdminAiBriefOut = Field(default_factory=AdminAiBriefOut)
    related_incident_members: list[AdminRelatedIncidentMemberOut] = Field(default_factory=list)
    activity_feed: list[AdminActivityItemOut] = Field(default_factory=list)
    activity_pagination: AdminTimelinePaginationOut | None = None
    generated_at: datetime


class GovernanceFlagItemOut(BaseModel):
    node_name: str
    is_enabled: bool
    fallback_mode: str
    updated_by: str | None = None
    updated_at: datetime | None = None
    reason: str | None = None


class GovernanceFlagListResponse(BaseModel):
    flags: list[GovernanceFlagItemOut]
    count: int


class GovernanceFlagUpdateRequest(BaseModel):
    is_enabled: bool
    reason: str = Field(min_length=3, max_length=500)
    fallback_mode: str = Field(default="DETERMINISTIC", min_length=1, max_length=64)


class DepartmentRegistryItemOut(BaseModel):
    department_id: str
    display_name: str
    clearance_level: str
    config_json: dict[str, Any] = Field(default_factory=dict)
    sop_doc_ids: list[str] = Field(default_factory=list)
    sop_chunk_count: int = 0
    evidence_sha256: str | None = None
    is_active: bool = True
    created_at: datetime | None = None
    updated_at: datetime | None = None


class DepartmentListResponse(BaseModel):
    departments: list[DepartmentRegistryItemOut]
    count: int


class AdminCaseDecisionTraceResponse(BaseModel):
    grievance_id: str
    primary_domain: str | None = None
    subcategory_code: str | None = None
    status: str
    priority: str | None = None
    priority_score: int | None = None
    priority_reasons: list[str] = Field(default_factory=list)
    is_ood: bool = False
    prompt_injection_flag: bool = False
    syndicate_cluster_id: str | None = None
    evidence_sha256: str | None = None
    secondary_domains: list[str] = Field(default_factory=list)
    status_events: list[AdminStatusEventOut] = Field(default_factory=list)
    recent_audit: list[AdminAuditItemOut] = Field(default_factory=list)
