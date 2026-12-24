"""Machine-readable data contracts for CIPHER's Subcategory Grievance Schema Registry.

Schemas describe INFORMATION REQUIREMENTS, validation rules, conditional dependencies,
provenance, sensitivity, and NCRP mapping — NEVER fixed question wording or scripts.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field

CYBERCRIME_SCHEMA_VERSION = "CIPHER-CYBERCRIME-V1.0.0"

FieldImportance = Literal[
    "mandatory",
    "conditionally_mandatory",
    "recommended",
    "optional",
]

FieldState = Literal[
    "MISSING",
    "EXTRACTED_UNCONFIRMED",
    "CITIZEN_CONFIRMED",
    "UNKNOWN_DECLARED",
    "NOT_APPLICABLE",
    "CONFLICT",
]

FieldSource = Literal[
    "CITIZEN_PROVIDED",
    "EVIDENCE_EXTRACTED",
    "AI_DERIVED",
    "EXTERNALLY_VERIFIED",
]

SensitivityClass = Literal[
    "PUBLIC",
    "INTERNAL",
    "PII",
    "FINANCIAL",
    "RESTRICTED_SENSITIVE",
    "NEVER_COLLECT_SECRET",
]

FieldGroup = Literal[
    "complainant_and_affected",
    "incident_identification",
    "date_time_chronology",
    "channel_platform_app",
    "affected_account_or_asset",
    "attack_technique",
    "suspect_identifiers",
    "financial_and_impact",
    "compromised_data_or_access",
    "citizen_actions_taken",
    "recovery_and_reporting",
    "location_and_jurisdiction",
    "digital_evidence",
    "subcategory_specific",
]

DataType = Literal[
    "string",
    "text",
    "boolean",
    "integer",
    "number",
    "date",
    "time",
    "url",
    "enum",
    "list",
    "transaction_list",
]


class ConditionRule(BaseModel):
    """Machine-readable condition controlling when a field becomes active."""

    expression: str = Field(..., description="Short human/audit-readable rule description")
    trigger_any_field_present: list[str] = Field(default_factory=list)
    trigger_field_equals: dict[str, list[str]] = Field(default_factory=dict)
    trigger_keywords_in_narrative: list[str] = Field(default_factory=list)
    always_active: bool = False


class FieldDefinition(BaseModel):
    """Schema specification for a single grievance field (zero hardcoded question text)."""

    field_id: str
    canonical_key: str
    field_group: FieldGroup
    semantic_description: str
    data_type: DataType = "string"
    expected_format: str = "free_text"
    importance: FieldImportance
    condition: ConditionRule | None = None
    allowed_values: list[str] = Field(default_factory=list)
    validation_rule: str = "non_empty_string"
    normalization_rule: str = "strip_whitespace"
    permitted_evidence_sources: list[str] = Field(
        default_factory=lambda: ["citizen_text", "voice_transcript", "document_ocr", "email_body"]
    )
    requires_citizen_confirmation: bool = False
    supports_evidence_extraction: bool = False
    sensitivity: SensitivityClass = "INTERNAL"
    internal_cipher_required: bool = False
    ncrp_relevant: bool = False
    ncrp_field_ref: str | None = None
    batch_group: str = "core_incident"


class TransactionRecord(BaseModel):
    """Structured per-transaction record for financial cybercrime incidents."""

    transaction_date: str | None = None
    transaction_time: str | None = None
    amount: float | None = Field(default=None, ge=0.0)
    currency: str = "INR"
    transaction_id_or_utr: str | None = None
    originating_bank_or_method: str | None = None
    beneficiary_info: str | None = None
    upi_id_or_wallet: str | None = None
    merchant_or_gateway: str | None = None
    transaction_status: Literal["DEBITED", "FAILED", "PENDING", "REVERSED", "UNKNOWN"] = "UNKNOWN"
    bank_complaint_ref: str | None = None
    source_evidence_ref: str | None = None
    externally_verified: bool = False


class FieldCorrectionRecord(BaseModel):
    previous_value: Any = None
    new_value: Any = None
    previous_source: FieldSource | None = None
    new_source: FieldSource
    reason: str | None = None
    changed_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class FieldProvenanceEntry(BaseModel):
    field_key: str
    value: Any = None
    normalized_value: Any = None
    source: FieldSource = "CITIZEN_PROVIDED"
    state: FieldState = "MISSING"
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    evidence_ref: str | None = None
    evidence_location: str | None = None
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    correction_history: list[FieldCorrectionRecord] = Field(default_factory=list)


class FieldConflict(BaseModel):
    field_key: str
    existing_value: Any
    existing_source: str
    conflicting_value: Any
    conflicting_source: str
    evidence_ref: str | None = None
    reason: str


class SubcategoryBlueprint(BaseModel):
    """Complete, independently designed schema blueprint for one CIPHER Cybercrime subcategory."""

    subcategory_code: str
    subcategory_id: str
    primary_domain: Literal["CYBERCRIME", "ONLINE_FRAUD", "WOMEN_SAFETY", "CHILD_SAFETY"] = "CYBERCRIME"
    display_name: str
    description: str
    schema_version: str = CYBERCRIME_SCHEMA_VERSION
    is_financial: bool = False
    supports_conditional_financial: bool = False
    sensitive_by_default: bool = False
    identity_hiding_recommended: bool = False
    ncrp_category_mapping: str
    ncrp_submission_note: str = (
        "Prepared for citizen review only. No live NCRP submission API is connected; "
        "citizens must authenticate and submit directly on https://cybercrime.gov.in/."
    )
    recommended_evidence: list[str] = Field(default_factory=list)
    fields: list[FieldDefinition] = Field(default_factory=list)
    notes: str = ""

    def field_map(self) -> dict[str, FieldDefinition]:
        return {f.canonical_key: f for f in self.fields}


class CompletionReadiness(BaseModel):
    """Six independent readiness metrics derived deterministically from the active blueprint."""

    subcategory_code: str
    schema_version: str = CYBERCRIME_SCHEMA_VERSION
    internal_registration_ready: bool = False
    subcategory_completeness_pct: float = 0.0
    evidence_availability: Literal["NONE", "PARTIAL", "ATTACHED"] = "NONE"
    citizen_confirmation_status: Literal["PENDING", "PARTIAL", "CONFIRMED"] = "PENDING"
    optional_investigation_pct: float = 0.0
    ncrp_reporting_readiness: Literal["INCOMPLETE", "PARTIAL", "READY_FOR_MANUAL_SUBMISSION"] = "INCOMPLETE"
    missing_mandatory: list[str] = Field(default_factory=list)
    missing_conditional_mandatory: list[str] = Field(default_factory=list)
    missing_recommended: list[str] = Field(default_factory=list)
    activated_conditional_fields: list[str] = Field(default_factory=list)
    unknown_declared_fields: list[str] = Field(default_factory=list)
    pending_confirmation_fields: list[str] = Field(default_factory=list)
    conflicts: list[FieldConflict] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)
    readiness_reasons: list[str] = Field(default_factory=list)
    total_reported_loss: float = 0.0
    transaction_count: int = 0
    is_externally_submitted_to_ncrp: bool = False


class DynamicCompletionLLMOutput(BaseModel):
    """Validated JSON output contract returned by the LLM on every dynamic intake turn.

    Contains NO internal chain-of-thought — only structured extraction, dependency reasons,
    decision summary, and the consolidated multilingual batch follow-up message.
    """

    primary_category: str = "CYBERCRIME"
    subcategory_code: str = "OTHER_SUPPORTED_NON_FINANCIAL_DIGITAL_OFFENCES"
    secondary_categories: list[str] = Field(default_factory=list)
    classification_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    classification_reason: str = ""
    multiple_incidents_detected: bool = False
    extracted_fields: dict[str, Any] = Field(default_factory=dict)
    transactions: list[TransactionRecord] = Field(default_factory=list)
    unknown_fields: list[str] = Field(default_factory=list)
    activated_conditions: list[str] = Field(default_factory=list)
    missing_batch_fields: list[str] = Field(default_factory=list)
    batch_follow_up_message: str = ""
    ready_for_review: bool = False
    decision_summary: str = ""
    field_reasons: dict[str, str] = Field(default_factory=dict)
    detected_language: str = "en"
    citizen_narrative: str = ""


class NCRPReportingPackage(BaseModel):
    """Honest, citizen-reviewable NCRP-aligned reporting package (no automated submission)."""

    cipher_grievance_id: str | None = None
    cipher_subcategory_code: str
    ncrp_category_mapping: str
    submission_status: Literal["NOT_SUBMITTED_MANUAL_CITIZEN_ACTION_REQUIRED"] = (
        "NOT_SUBMITTED_MANUAL_CITIZEN_ACTION_REQUIRED"
    )
    official_portal_url: str = "https://cybercrime.gov.in/"
    helpline: str = "1930 (financial cyber fraud) / 112 (emergency)"
    populated_ncrp_fields: dict[str, Any] = Field(default_factory=dict)
    missing_ncrp_fields: list[str] = Field(default_factory=list)
    evidence_checklist: list[str] = Field(default_factory=list)
    attached_evidence_refs: list[str] = Field(default_factory=list)
    transactions: list[TransactionRecord] = Field(default_factory=list)
    total_reported_loss: float = 0.0
    disclaimer: str = (
        "This package is prepared from citizen-supplied and evidence-extracted information "
        "for manual submission on NCRP. CIPHER has NOT submitted this complaint to NCRP or lodged an FIR."
    )
