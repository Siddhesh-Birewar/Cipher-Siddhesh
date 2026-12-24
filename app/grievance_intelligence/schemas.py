"""Pydantic schemas for historical grievance AI analysis, dry-run, and dashboard APIs."""

from typing import Any

from pydantic import BaseModel, Field


class DryRunReport(BaseModel):
    total_records: int
    eligible_records: int
    already_processed_records: int
    sensitive_restricted_records: int
    missing_description_records: int
    invalid_records: int
    expected_processing_count: int


class BatchExecutionReport(BaseModel):
    total_scanned: int
    processed_success: int
    review_required: int
    skipped: int
    failed: int
    total_duration_ms: float
    avg_inference_ms: float | None = None
    model_tag: str = "qwen3:8b"
    prompt_version: str
    taxonomy_version: str


class DashboardIntelligenceSummary(BaseModel):
    total_grievances: int
    ai_processed_grievances: int
    pending_grievances: int
    failed_processing: int
    human_review_required: int
    classification_distribution: dict[str, int] = Field(default_factory=dict)
    group_distribution: dict[str, int] = Field(default_factory=dict)
    language_distribution: dict[str, int] = Field(default_factory=dict)
    missing_information_distribution: dict[str, int] = Field(default_factory=dict)
    evidence_availability: dict[str, int] = Field(default_factory=dict)
    related_case_suggestions_count: int = 0
    note: str = "AI-derived proposals only; not officer-confirmed."


class DashboardAnalysisItem(BaseModel):
    analysis_id: str
    grievance_id: str
    model_name: str
    model_version: str
    prompt_version: str
    taxonomy_version: str
    detected_language: str | None
    structured_summary: str | None
    classification_status: str | None
    processing_status: str
    human_review_status: str
    is_officer_confirmed: bool = False
    incident_facts: dict[str, Any] = Field(default_factory=dict)
    classification_result: dict[str, Any] = Field(default_factory=dict)
    missing_fields: list[str] = Field(default_factory=list)
    evidence_references: list[dict[str, Any]] = Field(default_factory=list)
