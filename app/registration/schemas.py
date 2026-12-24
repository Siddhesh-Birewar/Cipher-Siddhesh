"""Pydantic schemas for Phase 2.11 Citizen Confirmation & Official Grievance Registration."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

DraftLifecycleState = Literal[
    "DRAFT",
    "NEEDS_CLARIFICATION",
    "READY_FOR_REVIEW",
    "AWAITING_CONFIRMATION",
    "CONFIRMATION_EXPIRED",
    "CONFIRMED",
    "REGISTRATION_PENDING",
    "REGISTERED",
    "CANCELLED",
    "REGISTRATION_FAILED",
]


class ReviewSummaryResponse(BaseModel):
    draft_id: str
    conversation_id: str
    draft_version: int
    snapshot_digest: str
    originating_channel: str
    lifecycle_state: str
    confirmation_status: str
    registration_status: str
    official_grievance_id: str | None = None

    title_or_subject: str
    citizen_description: str
    category: str | None = None
    subcategory: str | None = None
    taxonomy_version: str | None = None
    classification_status: str = "UNCONFIGURED"
    classification_provisional: bool = True

    incident_date: str | None = None
    incident_time: str | None = None
    incident_location: str | None = None
    department_or_authority: str | None = None
    financial_loss: str | None = None
    affected_property: str | None = None

    evidence_references: list[dict[str, Any]] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    uncertain_fields: list[str] = Field(default_factory=list)
    ai_extracted_fields: dict[str, Any] = Field(default_factory=dict)
    citizen_corrected_fields: dict[str, Any] = Field(default_factory=dict)

    confirmation_notice: str = (
        "Please review all details carefully. Confirming will officially register your grievance."
    )
    created_at: datetime
    updated_at: datetime


class DraftCorrectionRequest(BaseModel):
    field_key: str = Field(..., min_length=1, max_length=64)
    value: str = Field(..., max_length=4000)
    change_source: Literal["citizen_correction", "clarification_answer"] = "citizen_correction"


class ConfirmationChallengeRequest(BaseModel):
    channel: Literal["telegram", "gmail", "web_portal"] = "web_portal"
    external_account_id: str | None = Field(default=None, max_length=128)
    external_participant_id: str | None = Field(default=None, max_length=128)


class ConfirmationChallengeResponse(BaseModel):
    challenge_id: str
    draft_id: str
    draft_version: int
    snapshot_digest: str
    channel: str
    status: str
    delivery_status: str
    expires_at: datetime
    instructions: str


class PortalConfirmRegisterRequest(BaseModel):
    expected_draft_version: int = Field(..., ge=1)
    snapshot_digest: str = Field(..., min_length=16, max_length=64)
    explicit_confirmation: bool


class ChannelConfirmChallengeRequest(BaseModel):
    channel: Literal["telegram", "gmail"]
    external_account_id: str = Field(..., min_length=1, max_length=128)
    external_participant_id: str = Field(..., min_length=1, max_length=128)
    confirmation_text: str = Field(..., min_length=1, max_length=256)
    expected_draft_version: int | None = Field(default=None, ge=1)


class RegistrationResultResponse(BaseModel):
    success: bool
    grievance_id: str
    draft_id: str
    conversation_id: str
    draft_version: int
    snapshot_digest: str
    lifecycle_state: str
    already_registered: bool = False
    originating_channel: str
    outbound_notification_status: str = "NOT_APPLICABLE"
    message: str


class DraftAuditHistoryResponse(BaseModel):
    draft_id: str
    conversation_id: str
    revisions: list[dict[str, Any]] = Field(default_factory=list)
    audit_events: list[dict[str, Any]] = Field(default_factory=list)
