"""Pydantic schemas for the rebuilt CIPHER Citizen Web Portal Intake."""

import json
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.citizen.schemas import CitizenProfileOut

ProcessingMode = Literal["online", "offline"]
IntakeMode = Literal["FREEFORM", "GUIDED"]
QuestionStatus = Literal[
    "NOT_ASKED",
    "ASKED",
    "ANSWERED",
    "ANSWERED_PARTIALLY",
    "CITIZEN_DOES_NOT_KNOW",
    "CITIZEN_DECLINED",
    "AMBIGUOUS",
    "REVIEW_REQUIRED",
]
ProvenanceSource = Literal[
    "citizen_provided",
    "ai_extracted",
    "transcript_derived",
    "document_derived",
    "backend_validated",
    "unknown",
]


class ClassificationProposalOut(BaseModel):
    domain_id: str | None = None
    group_id: str | None = None
    subgroup_id: str | None = None
    display_label: str = "Pending Classification"
    status: str = "REQUIRES_CLARIFICATION"
    confidence: float = 0.0
    human_review_required: bool = True
    taxonomy_configured: bool = False
    is_supported: bool = True
    primary_category: str | None = None
    subcategory: str | None = None
    secondary_categories: list[str] = Field(default_factory=list)
    classification_reason: str | None = None
    safety_flags: list[str] = Field(default_factory=list)
    emergency_guidance: str | None = None
    evidence_recommendations: list[str] = Field(default_factory=list)
    missing_clarification: str | None = None
    assessment_disclaimer: str = (
        "AI intake assessment for routing only; not a legal finding, police FIR, or official agency report."
    )


class QuestionLedgerEntryOut(BaseModel):
    field_key: str
    question_status: str
    asked_count: int
    asked_at: datetime | None = None
    answer_received: bool
    answer_status: str
    last_question_text: str | None = None


class EvidenceItemOut(BaseModel):
    evidence_id: str
    original_filename: str
    mime_type: str
    file_size: int
    sha256_hash: str
    evidence_type: str
    processing_status: str
    malware_scan_status: str
    extraction_status: str = "NOT_CONFIGURED"
    extracted_text: str | None = None
    extraction_provider: str | None = None
    created_at: datetime


class IntakeMessageOut(BaseModel):
    message_id: str
    role: str
    input_type: str
    processing_mode: str
    original_text: str
    raw_transcript: str | None = None
    corrected_transcript: str | None = None
    transcription_language: str | None = None
    selected_language: str
    transcription_provider: str | None = None
    stt_request_id: str | None = None
    audio_evidence_id: str | None = None
    processing_status: str
    error_details: str | None = None
    created_at: datetime


class StructuredFieldsOut(BaseModel):
    complaint_narrative: str | None = None
    incident_date: str | None = None
    incident_time: str | None = None
    is_ongoing: str | None = None
    incident_location: str | None = None
    state: str | None = None
    district: str | None = None
    city: str | None = None
    locality: str | None = None
    landmark: str | None = None
    involved_entities: str | None = None
    transaction_or_ref_id: str | None = None
    financial_loss_amount: str | None = None
    financial_currency: str | None = "INR"
    impact_summary: str | None = None
    prior_action_taken: str | None = None
    desired_assistance: str | None = None
    payment_platform: str | None = None
    platform_name: str | None = None
    impersonated_handle: str | None = None
    affected_account_or_service: str | None = None
    is_currently_safe: str | None = None
    is_child_safe: str | None = None
    child_context_setting: str | None = None
    reporter_relationship: str | None = None
    victim_details: str | None = None
    suspect_details: str | None = None


class CompletenessSummaryOut(BaseModel):
    populated_fields: list[str] = Field(default_factory=list)
    remaining_unasked_fields: list[str] = Field(default_factory=list)
    asked_unanswered_fields: list[str] = Field(default_factory=list)
    unknown_fields: list[str] = Field(default_factory=list)
    review_required_fields: list[str] = Field(default_factory=list)
    completeness_status: Literal[
        "INITIAL",
        "PARTIAL",
        "READY_FOR_REVIEW",
        "INCOMPLETE_REVIEW_REQUIRED",
        "REGISTERED",
    ] = "INITIAL"


class PortalDraftSessionOut(BaseModel):
    conversation_id: str
    draft_id: str
    draft_version: int
    processing_mode: ProcessingMode
    intake_mode: IntakeMode = "FREEFORM"
    online_consent_given: bool
    selected_language: str
    selected_language_code: str
    state: str
    session_state: str = "NEW"
    draft_status: str = "ACTIVE"
    blocking_artifacts: int = 0
    grievance_id: str | None = None
    profile: CitizenProfileOut
    fields: StructuredFieldsOut
    localized_fields: dict[str, Any] = Field(default_factory=dict)
    field_provenance: dict[str, str] = Field(default_factory=dict)
    classification: ClassificationProposalOut
    completeness: CompletenessSummaryOut
    question_ledger: list[QuestionLedgerEntryOut] = Field(default_factory=list)
    current_question_key: str | None = None
    messages: list[IntakeMessageOut] = Field(default_factory=list)
    evidence: list[EvidenceItemOut] = Field(default_factory=list)
    category_details: dict[str, Any] = Field(default_factory=dict)
    provider_status: dict[str, Any] = Field(default_factory=dict)
    cybercrime_schema: dict[str, Any] | None = None
    online_fraud_schema: dict[str, Any] | None = None
    women_safety_schema: dict[str, Any] | None = None


class CreateIntakeSessionRequest(BaseModel):
    processing_mode: ProcessingMode = "offline"
    intake_mode: IntakeMode = "FREEFORM"
    online_consent_given: bool = False
    preferred_language: str = "English"


class SwitchModeRequest(BaseModel):
    processing_mode: ProcessingMode
    online_consent_given: bool = False


class SwitchIntakeMethodRequest(BaseModel):
    intake_mode: IntakeMode


class UpdateLanguagePortalRequest(BaseModel):
    preferred_language: str = Field(..., min_length=2, max_length=32)


class SendPortalMessageRequest(BaseModel):
    message_text: str = Field(..., min_length=1, max_length=8000)
    idempotency_key: str | None = Field(default=None, max_length=128)
    input_type: Literal["text", "voice"] = "text"
    raw_transcript: str | None = None
    corrected_transcript: str | None = None
    transcription_language: str | None = None
    transcription_provider: str | None = None
    stt_request_id: str | None = None
    audio_evidence_id: str | None = None


class EditFieldRequest(BaseModel):
    field_key: str = Field(..., min_length=2, max_length=64)
    value: str | None = Field(default=None, max_length=4000)


class ConfirmRegistrationRequest(BaseModel):
    confirmed: bool = True
    acknowledgement_note: str | None = Field(default=None, max_length=500)


class RegistrationResponseOut(BaseModel):
    grievance_id: str
    conversation_id: str
    draft_id: str
    status: str
    already_registered: bool = False
    outbox_id: str | None = None
    session: PortalDraftSessionOut


class DualAIExtractionOutput(BaseModel):
    citizen_response: str = ""
    extracted_fields: dict[str, str | None] = Field(default_factory=dict)
    localized_extracted_fields: dict[str, str | None] = Field(default_factory=dict)
    proposed_next_question_field: str | None = None
    proposed_next_question_text: str | None = None
    detected_language: str | None = None
    uncertain_fields: list[str] = Field(default_factory=list)
    is_supported: bool | None = None
    primary_category: str | None = None
    subcategory: str | None = None
    secondary_categories: list[str] = Field(default_factory=list)
    classification_confidence: float | None = None
    classification_reason: str | None = None
    safety_flags: list[str] = Field(default_factory=list)
    missing_clarification: str | None = None
    classification_status: str | None = None

    @field_validator("secondary_categories", "safety_flags", mode="before")
    @classmethod
    def _coerce_str_lists(cls, value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(x).strip() for x in value if x is not None and str(x).strip()]

    @field_validator("extracted_fields", "localized_extracted_fields", mode="before")
    @classmethod
    def _coerce_extracted_fields(cls, value: Any) -> dict[str, str | None]:
        if not isinstance(value, dict):
            return {}
        out: dict[str, str | None] = {}
        for k, v in value.items():
            key = str(k)
            if v is None:
                out[key] = None
            elif isinstance(v, bool):
                out[key] = "Yes" if v else "No"
            elif isinstance(v, (int, float)):
                out[key] = str(v)
            elif isinstance(v, list):
                joined = ", ".join(str(x).strip() for x in v if x is not None and str(x).strip())
                out[key] = joined or None
            elif isinstance(v, dict):
                out[key] = json.dumps(v, ensure_ascii=False)
            else:
                s = str(v).strip()
                out[key] = s if s else None
        return out

    @field_validator("uncertain_fields", mode="before")
    @classmethod
    def _coerce_uncertain_fields(cls, value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(x) for x in value if x is not None]
