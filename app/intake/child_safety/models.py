"""Canonical Child Safety models: reporter/child identity separation, safe guardian contact,
safety context, POCSO escalation boundary, restricted CSAM evidence barrier, chronology,
readiness, official Indian reporting route package, and strict LLM turn output contract.

Reuses CIPHER's shared `FieldConflict` primitive from `app.intake.cybercrime.schema_types`.
"""

from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.intake.cybercrime.schema_types import FieldConflict

CHILD_SAFETY_SCHEMA_VERSION = "CIPHER-CHILD-SAFETY-V1.0.0"

ChildReporterRole = Literal[
    "direct_child",
    "parent",
    "guardian",
    "trusted_adult",
    "relative",
    "teacher",
    "professional",
    "other_reporter",
    "unknown",
]

SafeChannel = Literal[
    "web_portal",
    "telegram",
    "whatsapp",
    "email",
    "phone_callback",
    "none_in_person_only",
]

ContactPermission = Literal["SAFE", "RESTRICTED", "UNSAFE_DO_NOT_CONTACT", "UNKNOWN"]
NotificationDetailLevel = Literal["neutral_minimal", "reference_only"]

CSChronologyStage = Literal[
    "first_contact_or_incident",
    "subsequent_incident",
    "threat_or_coercion",
    "discovery_by_child_or_reporter",
    "reporting_attempt",
    "platform_or_authority_response",
    "most_recent_development",
]

OfficialChildRouteType = Literal[
    "NCRP_ANONYMOUS_ELIGIBLE_SPECIFIED_CATEGORIES",
    "NCRP_REPORT_AND_TRACK",
    "NCRP_OTHER_CYBERCRIMES",
    "NCPCR_POCSO_EBOX",
    "SJPU_LOCAL_POLICE_PRIMARY",
    "CHILD_HELPLINE_1098_ERSS_112",
]

ProvenanceSource = Literal[
    "CITIZEN_PROVIDED",
    "EVIDENCE_EXTRACTED",
    "AI_DERIVED",
    "EXTERNALLY_VERIFIED",
]

FieldState = Literal[
    "MISSING",
    "EXTRACTED_UNCONFIRMED",
    "CITIZEN_CONFIRMED",
    "UNKNOWN_DECLARED",
    "NOT_APPLICABLE",
    "CONFLICT",
]


class ChildIdentityBoundary(BaseModel):
    """Strict separation between reporter identity and affected child identity (POCSO Sec 23 / JJ Act Sec 74)."""

    child_ref_id: str = Field(default_factory=lambda: f"CS-REF-{uuid.uuid4().hex[:10].upper()}")
    reporter_is_affected_child: bool | None = None
    reporter_role: ChildReporterRole = "unknown"
    relationship_to_child: str | None = None
    child_age_band: Literal["under_10", "10_to_12", "13_to_15", "16_to_17", "minor_exact_unknown", "unknown"] = "unknown"
    direct_child_pathway_active: bool = False
    reporter_authorized_for_full_case_info: bool = False
    identity_confidentiality_enforced: bool = True
    restricted_identity_mapping_ref: str | None = None


class SafeGuardianContactPreference(BaseModel):
    """Safe communication preferences enforced across notifications, email, Telegram, WhatsApp, and admin views.

    Never assumes a parent or guardian is safe to contact.
    """

    preferred_channel: SafeChannel = "web_portal"
    current_channel_safe: ContactPermission = "UNKNOWN"
    guardian_safe_to_contact: ContactPermission = "UNKNOWN"
    parent_or_guardian_suspected_or_unsafe: bool = False
    allow_third_party_contact: bool = False
    auto_notify_guardian: bool = False  # Always False by default; requires approved safeguarding decision
    notification_detail_level: NotificationDetailLevel = "neutral_minimal"
    communication_restrictions: str | None = None
    safe_time_window: str | None = None


class ChildSafetyContextAssessment(BaseModel):
    """Immediate danger, safeguarding, and POCSO reporting escalation boundary.

    The LLM MUST NOT independently declare criminal liability or establish a POCSO offence.
    """

    activated: bool = False
    immediate_danger_reported: bool = False
    ongoing_abuse_reported: bool = False
    missing_child_reported: bool = False
    planned_meeting_with_suspect: bool = False
    immediate_physical_threat: bool = False
    child_currently_safe: Literal["YES", "NO", "UNCERTAIN", "UNKNOWN"] = "UNKNOWN"
    emergency_pathway_triggered: bool = False
    pocso_escalation_review_required: bool = False
    sjpu_or_local_police_review_flagged: bool = False
    pocso_legal_determination_made_by_ai: bool = False  # Always False
    helplines_surfaced: list[str] = Field(default_factory=lambda: ["112", "1098"])
    official_portal_url: str = "https://www.cybercrime.gov.in/"
    pocso_ebox_url: str = "https://pocso.ncpcr.gov.in/"
    advisory_message: str = ""
    disclaimer: str = (
        "Child Helpline 1098 is a 24-hour service integrated with ERSS 112 under Mission Vatsalya. "
        "CIPHER surfaces official assistance information and routes reports for authorized human "
        "safeguarding review. CIPHER cannot dispatch police, rescue a child, or make legal determinations."
    )


class RestrictedChildEvidenceBarrier(BaseModel):
    """Non-negotiable barrier preventing CSAM/unlawful sexual content involving minors from entering
    general AI, OCR, transcription, embedding, Case Memory, storage, previews, or developer streams.
    """

    prohibited_content_suspected: bool = False
    quarantine_status: Literal[
        "CLEAR_SAFE_METADATA",
        "BLOCKED_PENDING_LEGAL_SAFEGUARDING_REVIEW",
        "QUARANTINED_NO_AI_NO_PREVIEW",
        "UNKNOWN_HELD_FROM_AUTOMATION",
    ] = "CLEAR_SAFE_METADATA"
    allow_ocr: bool = True
    allow_llm_processing: bool = True
    allow_vision_model: bool = True
    allow_transcription: bool = True
    allow_embedding_or_case_memory: bool = False  # Always False for Child Safety
    allow_inline_preview_or_thumbnail: bool = False
    allow_ordinary_download: bool = False
    allow_notification_forwarding: bool = False
    blocked_evidence_refs: list[str] = Field(default_factory=list)
    safe_metadata_only_refs: list[str] = Field(default_factory=list)
    legal_safeguarding_review_required: bool = False
    handling_note: str = ""


class ChildSafetyChronologyEntry(BaseModel):
    """Separates occurrence time, discovery time, and submission time."""

    event_id: str = Field(default_factory=lambda: f"cs-evt-{uuid.uuid4().hex[:10]}")
    stage: CSChronologyStage = "subsequent_incident"
    description_safe: str = ""
    occurred_at_text: str | None = None
    discovered_at_text: str | None = None
    submitted_at_text: str | None = None
    is_approximate: bool = True
    uncertainty_note: str | None = None
    source_evidence_ref: str | None = None


class ChildSafetyReadiness(BaseModel):
    """Nine separate explicit readiness dimensions; optional gaps NEVER delay urgent safeguarding."""

    cipher_registration_ready: bool = False
    subcategory_completeness_status: Literal["INITIAL", "PARTIAL", "COMPLETE_FOR_SUBCATEGORY"] = "INITIAL"
    chronology_completeness: Literal["EMPTY", "PARTIAL", "SUFFICIENT"] = "EMPTY"
    safety_context_status: Literal["NOT_ASSESSED", "EMERGENCY_FLAGGED", "SAFEGUARDING_REVIEW", "ASSESSED"] = "NOT_ASSESSED"
    evidence_metadata_status: Literal["NONE_PROVIDED", "SAFE_METADATA_RECORDED", "QUARANTINED_RESTRICTED"] = "NONE_PROVIDED"
    restricted_evidence_status: str = "CLEAR_SAFE_METADATA"
    citizen_or_reporter_confirmation: Literal["PENDING", "CONFIRMED", "UNKNOWN"] = "PENDING"
    human_safeguarding_review_status: Literal["REQUIRED_PENDING", "URGENT_ESCALATION_PENDING"] = "REQUIRED_PENDING"
    official_reporting_package_ready: bool = False
    case_memory_status: Literal["NO_CORPUS_AVAILABLE"] = "NO_CORPUS_AVAILABLE"
    missing_mandatory_fields: list[str] = Field(default_factory=list)
    missing_conditional_fields: list[str] = Field(default_factory=list)
    missing_optional_fields: list[str] = Field(default_factory=list)
    recommended_batch: list[str] = Field(default_factory=list)
    conflicts: list[FieldConflict] = Field(default_factory=list)
    safety_context: ChildSafetyContextAssessment = Field(default_factory=ChildSafetyContextAssessment)
    evidence_barrier: RestrictedChildEvidenceBarrier = Field(default_factory=RestrictedChildEvidenceBarrier)


class ChildSafetyOfficialRoutePackage(BaseModel):
    """Sanitized official reporting route mapping kept strictly separate from CIPHER registration."""

    primary_route: OfficialChildRouteType = "SJPU_LOCAL_POLICE_PRIMARY"
    secondary_routes: list[OfficialChildRouteType] = Field(default_factory=list)
    ncrp_anonymous_eligible: bool = False
    ncrp_anonymous_note: str = (
        "NCRP anonymous reporting applies ONLY to the specified CSAM, Rape/Gang Rape (RGR), "
        "and sexually explicit content categories on https://www.cybercrime.gov.in/. "
        "Telegram, WhatsApp, and Gmail intake are NOT anonymous simply because a name is omitted."
    )
    external_submission_status: Literal["NOT_SUBMITTED_MANUAL_ACTION_REQUIRED"] = "NOT_SUBMITTED_MANUAL_ACTION_REQUIRED"
    official_urls: list[str] = Field(
        default_factory=lambda: [
            "https://www.cybercrime.gov.in/",
            "https://pocso.ncpcr.gov.in/",
        ]
    )
    helplines: list[str] = Field(default_factory=lambda: ["112", "1098"])
    sanitized_fields_summary: dict[str, Any] = Field(default_factory=dict)


class ChildSafetyLLMTurnOutput(BaseModel):
    """Strict structured LLM output contract (requirement #23); zero chain-of-thought exposed."""

    domain: Literal["CHILD_SAFETY"] = "CHILD_SAFETY"
    subcategory_code: str
    classification_confidence: float = Field(ge=0.0, le=1.0)
    schema_version: str = CHILD_SAFETY_SCHEMA_VERSION
    updated_structured_fields: dict[str, Any] = Field(default_factory=dict)
    newly_extracted_fields: list[str] = Field(default_factory=list)
    field_provenance: dict[str, dict[str, Any]] = Field(default_factory=dict)
    missing_mandatory_fields: list[str] = Field(default_factory=list)
    missing_conditional_fields: list[str] = Field(default_factory=list)
    optional_recommended_fields: list[str] = Field(default_factory=list)
    safety_assessment_indicators: dict[str, Any] = Field(default_factory=dict)
    immediate_danger: bool = False
    immediate_danger_supporting_facts: list[str] = Field(default_factory=list)
    safe_contact_restrictions: dict[str, Any] = Field(default_factory=dict)
    relevant_evidence_references: list[str] = Field(default_factory=list)
    unresolved_contradictions: list[str] = Field(default_factory=list)
    human_review_required: bool = True
    grievance_readiness: dict[str, Any] = Field(default_factory=dict)
    follow_up_message: str = ""
    decision_reasons: list[str] = Field(default_factory=list)
