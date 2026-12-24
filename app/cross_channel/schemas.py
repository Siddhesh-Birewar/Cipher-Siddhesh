"""Pydantic schemas for Phase 2.10 Unified Cross-Channel Conversation Management."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

SupportedChannel = Literal["telegram", "gmail", "web_portal"]
IdentityVerificationState = Literal[
    "PENDING_VERIFICATION",
    "VERIFIED",
    "REVOKED",
    "NEEDS_REVIEW",
]


class ChannelIdentityOut(BaseModel):
    identity_id: str
    citizen_id: str | None = None
    channel: SupportedChannel
    external_account_id: str
    external_participant_id: str
    verification_state: str
    verification_method: str | None = None
    created_at: datetime
    last_verified_at: datetime | None = None
    revoked_at: datetime | None = None


class ChannelIdentityListResponse(BaseModel):
    count: int
    identities: list[ChannelIdentityOut] = Field(default_factory=list)


class ChannelLinkRequest(BaseModel):
    channel: Literal["telegram", "gmail"]
    external_account_id: str = Field(..., min_length=1, max_length=128)
    external_participant_id: str = Field(..., min_length=1, max_length=128)


class ChannelLinkChallengeResponse(BaseModel):
    challenge_id: str
    channel: str
    external_account_id: str
    external_participant_id: str
    status: str
    delivery_status: str
    expires_at: datetime
    instructions: str


class ChannelLinkVerifyRequest(BaseModel):
    challenge_id: str = Field(..., min_length=1, max_length=64)
    verification_code: str = Field(..., min_length=4, max_length=64)


class ChannelProofVerifyRequest(BaseModel):
    channel: Literal["telegram", "gmail"]
    external_account_id: str = Field(..., min_length=1, max_length=128)
    external_participant_id: str = Field(..., min_length=1, max_length=128)
    verification_code: str = Field(..., min_length=4, max_length=64)


class CrossChannelConversationSummary(BaseModel):
    conversation_id: str
    canonical_conversation_id: str
    channel: str
    external_account_id: str | None = None
    state: str
    draft_status: str
    grievance_id: str | None = None
    preferred_language: str
    created_at: datetime
    updated_at: datetime


class CrossChannelConversationListResponse(BaseModel):
    count: int
    total: int
    conversations: list[CrossChannelConversationSummary] = Field(default_factory=list)


class TimelineEventItem(BaseModel):
    event_id: str
    event_kind: Literal["citizen_message", "assistant_response", "evidence_upload", "evidence_extraction", "audit_event", "grievance_registered"]
    source_channel: str
    conversation_id: str
    timestamp: datetime | None = None
    is_ai_generated: bool = False
    is_system_generated: bool = False
    content_summary: str
    untrusted: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class UnifiedTimelineResponse(BaseModel):
    canonical_conversation_id: str
    requested_conversation_id: str
    grievance_id: str | None = None
    channels_involved: list[str] = Field(default_factory=list)
    total: int
    limit: int
    offset: int
    events: list[TimelineEventItem] = Field(default_factory=list)


class CrossChannelEvidenceRef(BaseModel):
    evidence_id: str
    source_channel: str
    conversation_id: str
    file_name: str
    mime_type: str
    sha256_hash: str
    processing_status: str
    extraction_status: str | None = None
    extracted_text_preview: str | None = None
    extracted_text_untrusted: bool = True


class SharedContextResponse(BaseModel):
    citizen_id: str | None = None
    canonical_conversation_id: str
    conversation_id: str
    grievance_id: str | None = None
    linked_channels: list[str] = Field(default_factory=list)
    verified_citizen_statements: list[dict[str, Any]] = Field(default_factory=list)
    ai_generated_summaries: list[dict[str, Any]] = Field(default_factory=list)
    extracted_evidence: list[CrossChannelEvidenceRef] = Field(default_factory=list)
    officer_updates: list[dict[str, Any]] = Field(default_factory=list)
    confirmation_required_for_registration: bool = True


class AssociateConversationRequest(BaseModel):
    source_conversation_id: str = Field(..., min_length=1, max_length=64)
    target_conversation_id: str | None = Field(default=None, max_length=64)
    grievance_id: str | None = Field(default=None, max_length=64)


class AssociateConversationResponse(BaseModel):
    associated: bool
    clarification_required: bool = False
    canonical_conversation_id: str | None = None
    source_conversation_id: str
    target_conversation_id: str | None = None
    grievance_id: str | None = None
    candidate_conversations: list[CrossChannelConversationSummary] = Field(default_factory=list)
    message: str
