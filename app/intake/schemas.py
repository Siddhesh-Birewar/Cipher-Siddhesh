"""Pydantic schemas for the Unified Intake Interface and Intake Agent."""

from typing import Literal

from pydantic import BaseModel, Field


class MediaAttachment(BaseModel):
    """Metadata and secure local reference for an uploaded/received media item."""

    media_type: Literal["photo", "document", "voice"]
    file_id: str
    file_unique_id: str | None = None
    mime_type: str | None = None
    file_name: str | None = None
    file_size: int | None = None
    local_path: str | None = None


class UnifiedIntakeRequest(BaseModel):
    """Channel-agnostic intake payload passed to the CIPHER Unified Intake Gateway."""

    channel: str = Field(default="telegram")
    external_user_id: str | None = None
    external_chat_id: str
    message_id: str | None = None
    message_type: Literal["text", "command", "photo", "document", "voice", "unknown"] = "text"
    original_text: str = ""
    media: MediaAttachment | None = None
    preferred_language: str | None = None


class GrievanceDraft(BaseModel):
    """Structured grievance draft awaiting citizen read-back and confirmation."""

    category: str | None = None
    location: str | None = None
    description: str | None = None
    language: str = "English"
    attachments: list[str] = Field(default_factory=list)


class UnifiedIntakeResponse(BaseModel):
    """Structured response returned by the CIPHER Intake Agent."""

    conversation_id: str
    reply_text: str
    detected_language: str
    normalized_text: str
    intent: str
    state: Literal["idle", "collecting", "awaiting_confirmation", "registered"]
    draft: GrievanceDraft | None = None
    grievance_id: str | None = None
