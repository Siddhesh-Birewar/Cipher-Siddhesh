"""Strict request/response contracts for Dograh <-> n8n <-> CIPHER Voice Intake."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

VOICE_SUPPORTED_LANGUAGES: dict[str, dict[str, str]] = {
    "en-IN": {"name": "English", "native": "English"},
    "hi-IN": {"name": "Hindi", "native": "हिन्दी"},
    "mr-IN": {"name": "Marathi", "native": "मराठी"},
    "ta-IN": {"name": "Tamil", "native": "தமிழ்"},
    "te-IN": {"name": "Telugu", "native": "తెలుగు"},
    "gu-IN": {"name": "Gujarati", "native": "ગુજરાતી"},
    "ml-IN": {"name": "Malayalam", "native": "മലയാളം"},
    "bn-IN": {"name": "Bengali", "native": "বাংলা"},
    "pa-IN": {"name": "Punjabi", "native": "ਪੰਜਾਬੀ"},
    "kn-IN": {"name": "Kannada", "native": "ಕನ್ನಡ"},
}

VoiceDomain = Literal["CYBERCRIME", "ONLINE_FRAUD", "WOMEN_SAFETY", "CHILD_SAFETY"]
FieldProvenanceSource = Literal[
    "CITIZEN_PROVIDED",
    "EVIDENCE_EXTRACTED",
    "AI_DERIVED",
    "EXTERNALLY_VERIFIED",
]
FieldStateValue = Literal[
    "MISSING",
    "EXTRACTED_UNCONFIRMED",
    "CITIZEN_CONFIRMED",
    "UNKNOWN_DECLARED",
    "NOT_APPLICABLE",
    "CONFLICT",
]


class VoiceTransactionItem(BaseModel):
    """Individual transaction entry for multi-transaction Online Fraud calls."""

    amount: float | None = Field(default=None, ge=0)
    currency: str = Field(default="INR", max_length=8)
    transaction_date: str | None = Field(default=None, max_length=64)
    payment_method: str | None = Field(default=None, max_length=64)
    utr_or_reference: str | None = Field(default=None, max_length=128)
    beneficiary_or_vpa: str | None = Field(default=None, max_length=128)
    bank_or_app: str | None = Field(default=None, max_length=128)
    notes: str | None = Field(default=None, max_length=500)


class VoiceIntakeEvaluateRequest(BaseModel):
    """Turn-by-turn evaluation against CIPHER's authoritative 59-subcategory blueprints."""

    call_id: str = Field(..., min_length=1, max_length=128)
    session_id: str = Field(..., min_length=1, max_length=128)
    citizen_language: str = Field(default="en-IN", max_length=32)
    domain: str = Field(..., min_length=2, max_length=64)
    subcategory: str | None = Field(default=None, max_length=128)
    original_complaint: str = Field(default="", max_length=16000)
    english_complaint: str = Field(default="", max_length=16000)
    citizen_name: str | None = Field(default=None, max_length=160)
    mobile_number: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=254)
    location: str | None = Field(default=None, max_length=255)
    incident_date: str | None = Field(default=None, max_length=64)
    incident_time: str | None = Field(default=None, max_length=64)
    incident_duration: str | None = Field(default=None, max_length=128)
    structured_fields: dict[str, Any] = Field(default_factory=dict)
    field_provenance: dict[str, str] = Field(default_factory=dict)
    field_states: dict[str, str] = Field(default_factory=dict)
    evidence_metadata: list[dict[str, Any]] = Field(default_factory=list)
    multiple_transactions: list[VoiceTransactionItem] = Field(default_factory=list)
    asked_fields: list[str] = Field(default_factory=list)


class VoiceIntakeEvaluateResponse(BaseModel):
    domain: str
    subcategory: str
    schema_version: str
    citizen_language: str
    ready_for_confirmation: bool
    missing_mandatory_fields: list[str] = Field(default_factory=list)
    missing_conditional_fields: list[str] = Field(default_factory=list)
    missing_optional_fields: list[str] = Field(default_factory=list)
    recommended_follow_up_batch: list[str] = Field(default_factory=list)
    validation_errors: dict[str, str] = Field(default_factory=dict)
    field_states: dict[str, str] = Field(default_factory=dict)
    field_provenance: dict[str, str] = Field(default_factory=dict)
    secret_redacted: bool = False
    immediate_danger: bool = False
    emergency_advisory: str | None = None
    helplines: list[str] = Field(default_factory=list)
    restricted_access: bool = False
    human_review_required: bool = True
    case_memory_status: str = "SCOPED_AVAILABLE"
    evidence_quarantine_status: str | None = None
    external_reporting_note: str = (
        "No automatic external government/police filing is performed. "
        "Official portal: https://www.cybercrime.gov.in/ | Emergency: 112"
    )


class VoiceRegistrationRequest(BaseModel):
    """Canonical Voice Agent submission contract (requirement #18)."""

    source: Literal["VOICE"] = "VOICE"
    call_id: str = Field(..., min_length=1, max_length=128)
    session_id: str = Field(..., min_length=1, max_length=128)
    submission_id: str = Field(..., min_length=1, max_length=128)
    citizen_language: str = Field(default="en-IN", max_length=32)
    original_complaint: str = Field(default="", max_length=16000)
    english_complaint: str = Field(default="", max_length=16000)
    domain: str = Field(..., min_length=2, max_length=64)
    subcategory: str | None = Field(default=None, max_length=128)
    citizen_name: str | None = Field(default=None, max_length=160)
    mobile_number: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=254)
    location: str | None = Field(default=None, max_length=255)
    incident_date: str | None = Field(default=None, max_length=64)
    incident_time: str | None = Field(default=None, max_length=64)
    incident_duration: str | None = Field(default=None, max_length=128)
    structured_fields: dict[str, Any] = Field(default_factory=dict)
    field_provenance: dict[str, str] = Field(default_factory=dict)
    field_states: dict[str, str] = Field(default_factory=dict)
    evidence_metadata: list[dict[str, Any]] = Field(default_factory=list)
    multiple_transactions: list[VoiceTransactionItem] = Field(default_factory=list)
    citizen_confirmation: bool = False
    confirmation_timestamp: datetime | None = None
    call_disconnected_before_confirmation: bool = False
    n8n_execution_id: str | None = Field(default=None, max_length=128)


class VoiceRegistrationResponse(BaseModel):
    status: Literal[
        "registered",
        "already_registered",
        "incomplete_call_disconnected",
        "validation_failed",
    ]
    registered: bool
    grievance_id: str | None = None
    conversation_id: str
    draft_id: str
    already_registered: bool = False
    domain: str
    subcategory: str
    citizen_language: str
    policy_decision: str = "ALLOW_WITH_HUMAN_REVIEW"
    human_review_required: bool = True
    sensitivity_flag: bool = False
    case_memory_status: str = "SCOPED_AVAILABLE"
    secret_redacted: bool = False
    missing_fields: list[str] = Field(default_factory=list)
    validation_errors: dict[str, str] = Field(default_factory=dict)
    emergency_advisory: str | None = None
    spoken_confirmation_hint: str = ""
