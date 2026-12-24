"""Canonical Women Safety models: safe contact, safety context, chronology, digital identity,
restricted evidence boundary, Child Safety safeguarding referral, and readiness.

Reuses CIPHER's shared `FieldDefinition`, `ConditionRule`, `FieldConflict`, and
`SubcategoryBlueprint` primitives from `app.intake.cybercrime.schema_types`.
"""

from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.intake.cybercrime.schema_types import FieldConflict

WOMEN_SAFETY_SCHEMA_VERSION = "CIPHER-WOMEN-SAFETY-V1.0.0"

SafeChannel = Literal["web_portal", "telegram", "email", "phone_callback", "none_in_person_only"]
NotificationDetailLevel = Literal["neutral_minimal", "reference_only", "standard"]
ContactPermission = Literal["SAFE", "RESTRICTED", "UNSAFE_DO_NOT_CONTACT", "UNKNOWN"]

WSChronologyStage = Literal[
    "first_contact_or_incident",
    "first_unwanted_action",
    "subsequent_incident",
    "escalation_or_frequency_change",
    "explicit_objection_if_supplied",
    "threat_or_coercive_demand",
    "publication_or_distribution",
    "discovery_by_victim",
    "platform_or_authority_report",
    "action_taken_by_affected_person",
    "most_recent_development",
]

NCRPRouteType = Literal[
    "WOMEN_CHILDREN_REPORT_AND_TRACK",
    "WOMEN_CHILDREN_ANONYMOUS_ELIGIBLE",
    "OTHER_CYBERCRIME_ONLINE_SOCIAL_MEDIA",
    "LOCAL_POLICE_EMERGENCY_PRIMARY",
]


class SafeContactPreference(BaseModel):
    """Safe communication preferences enforced before Telegram/email follow-ups."""

    preferred_channel: SafeChannel = "web_portal"
    current_channel_safe: ContactPermission = "UNKNOWN"
    notification_detail_level: NotificationDetailLevel = "neutral_minimal"
    communication_restrictions: str | None = None
    allow_third_party_contact: bool = False
    third_party_authorization_verified: bool = False
    safe_time_window: str | None = None


class SafetyContextAssessment(BaseModel):
    """Activated only when incident context suggests possible physical or escalating risk."""

    activated: bool = False
    immediate_danger_reported: bool = False
    physical_harm_threat_reported: bool = False
    location_exposed_or_known: bool = False
    offline_following_or_contact: bool = False
    escalating_or_ongoing: bool = False
    safe_communication_available: bool | None = None
    emergency_pathway_triggered: bool = False
    financial_extortion_linked: bool = False
    helplines_surfaced: list[str] = Field(default_factory=list)
    advisory_message: str = ""
    disclaimer: str = (
        "CIPHER records your report and surfaces official helplines (112 / 181 / 1930) "
        "immediately when warranted. CIPHER cannot dispatch police, rescue a person, or guarantee protection."
    )


class WomenSafetyChronologyEntry(BaseModel):
    """Separates occurrence time, discovery time, and evidence submission time."""

    event_id: str = Field(default_factory=lambda: f"ws-evt-{uuid.uuid4().hex[:10]}")
    stage: WSChronologyStage = "subsequent_incident"
    description_safe: str = ""
    occurred_at_text: str | None = None
    discovered_at_text: str | None = None
    evidence_supplied_at_text: str | None = None
    is_approximate: bool = True
    uncertainty_note: str | None = None
    source_evidence_ref: str | None = None


class DigitalIdentityRecord(BaseModel):
    """Structured digital identity record preserving uncertainty and distinguishing ownership claims."""

    identity_id: str = Field(default_factory=lambda: f"ws-id-{uuid.uuid4().hex[:10]}")
    platform_or_service: str | None = None
    suspect_profile_url: str | None = None
    username: str | None = None
    display_name: str | None = None
    platform_user_id: str | None = None
    phone_or_messaging_id: str | None = None
    email_address: str | None = None
    post_message_group_or_media_url: str | None = None
    website_domain: str | None = None
    sender_identifier: str | None = None
    recipient_identifier: str | None = None
    observed_at: str | None = None
    ownership_status: Literal["ALLEGED_UNVERIFIED", "UNCERTAIN", "PLATFORM_VERIFIED"] = "ALLEGED_UNVERIFIED"
    note: str | None = None


class RestrictedEvidenceBoundary(BaseModel):
    """Isolates intimate/explicit or CSAM-suspected media from standard LLM, OCR, preview, and logs."""

    intimate_media_involved: bool = False
    distribution_state: Literal[
        "NOT_APPLICABLE",
        "THREATENED_DISTRIBUTION",
        "ACTUAL_DISTRIBUTION",
        "PRIVATE_RECEIPT",
        "PUBLIC_CIRCULATION",
        "UNKNOWN",
    ] = "NOT_APPLICABLE"
    quarantined_attachment_refs: list[str] = Field(default_factory=list)
    inline_preview_blocked: bool = False
    standard_ai_processing_blocked: bool = False
    notification_forwarding_blocked: bool = False
    restricted_handling_reasons: list[str] = Field(default_factory=list)
    retention_policy_note: str = (
        "Restricted evidence follows approved legal and organizational policy. "
        "No ad-hoc retention period is invented by the intake engine."
    )


class ChildSafetyReferralFlag(BaseModel):
    """Strict safeguarding boundary when victim/depicted individual may be under 18 or CSAM is suspected."""

    referral_required: bool = False
    target_domain: str | None = None
    trigger_reasons: list[str] = Field(default_factory=list)
    block_women_safety_case_memory: bool = False
    block_standard_ai_and_ocr: bool = False
    human_oversight_required: bool = False
    safe_routing_note: str = ""


class WomenSafetyNCRPPackage(BaseModel):
    """Separate NCRP reporting route package (never claims external submission)."""

    cipher_grievance_id: str | None = None
    cipher_subcategory_code: str
    ncrp_category_mapping: str
    ncrp_route: NCRPRouteType = "WOMEN_CHILDREN_REPORT_AND_TRACK"
    anonymous_route_eligible: bool = False
    anonymous_route_note: str = (
        "Anonymous reporting on NCRP is limited to specific CSAM, RGR sexually abusive-content, "
        "and sexually explicit-content categories. Authenticated Telegram/email intake is NOT anonymous."
    )
    submission_status: Literal["NOT_SUBMITTED_MANUAL_CITIZEN_ACTION_REQUIRED"] = (
        "NOT_SUBMITTED_MANUAL_CITIZEN_ACTION_REQUIRED"
    )
    official_portal_url: str = "https://www.cybercrime.gov.in/"
    helplines: list[str] = Field(default_factory=lambda: ["112", "181", "1930 (if financial cyber fraud)"])
    populated_ncrp_fields: dict[str, Any] = Field(default_factory=dict)
    missing_ncrp_fields: list[str] = Field(default_factory=list)
    safe_evidence_refs: list[str] = Field(default_factory=list)
    restricted_evidence_count: int = 0
    disclaimer: str = (
        "Prepared for manual citizen review and official submission on https://www.cybercrime.gov.in/. "
        "CIPHER has NOT submitted this complaint to NCRP or local police, and does not bypass government OTP/identity checks."
    )


class WomenSafetyReadiness(BaseModel):
    """Nine separate readiness metrics for Women Safety grievance completion."""

    subcategory_code: str
    schema_version: str = WOMEN_SAFETY_SCHEMA_VERSION
    internal_registration_ready: bool = False
    subcategory_completeness_pct: float = 0.0
    chronology_completeness: Literal["NONE", "PARTIAL", "SUFFICIENT"] = "NONE"
    digital_identity_availability: Literal["NONE", "PARTIAL", "AVAILABLE", "NOT_APPLICABLE"] = "NONE"
    evidence_availability: Literal["NONE", "PARTIAL", "ATTACHED", "RESTRICTED_METADATA_ONLY"] = "NONE"
    safety_context_status: Literal["NOT_ACTIVATED", "ASSESSED", "EMERGENCY_PATHWAY_ACTIVE"] = "NOT_ACTIVATED"
    citizen_confirmation_status: Literal["PENDING", "PARTIAL", "CONFIRMED"] = "PENDING"
    restricted_evidence_handling: Literal["NOT_REQUIRED", "METADATA_ONLY_SAFE", "QUARANTINED_RESTRICTED"] = "NOT_REQUIRED"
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
    safety_context: SafetyContextAssessment = Field(default_factory=SafetyContextAssessment)
    safe_contact: SafeContactPreference = Field(default_factory=SafeContactPreference)
    restricted_evidence: RestrictedEvidenceBoundary = Field(default_factory=RestrictedEvidenceBoundary)
    child_safety_referral: ChildSafetyReferralFlag = Field(default_factory=ChildSafetyReferralFlag)
    linked_online_fraud_activated: bool = False
    is_externally_submitted_to_ncrp: bool = False
