"""Pydantic request and response schemas for the Gmail intake channel."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class GmailOAuthStartResponse(BaseModel):
    authorization_url: str
    state: str
    mailbox_address: str
    redirect_uri: str
    scopes: list[str]


class GmailOAuthCallbackResponse(BaseModel):
    status: Literal["connected"]
    mailbox_address: str
    oauth_scope: str
    last_history_id: str | None = None
    connected_at: datetime


class GmailStatusResponse(BaseModel):
    enabled: bool
    configured: bool
    connected: bool
    mailbox_address: str
    oauth_scope: str | None = None
    last_history_id: str | None = None
    last_sync_at: datetime | None = None
    last_sync_status: str
    last_error: str | None = None
    total_messages: int = 0
    failed_messages: int = 0
    polling_interval_seconds: int


class GmailSyncResponse(BaseModel):
    mailbox_address: str
    sync_mode: Literal["initial_checkpoint", "incremental_history", "history_reset_resync", "skipped_locked"]
    previous_history_id: str | None = None
    new_history_id: str | None = None
    discovered_count: int = 0
    ingested_count: int = 0
    duplicate_count: int = 0
    skipped_count: int = 0
    failed_count: int = 0
    errors: list[str] = Field(default_factory=list)


class GmailAttachmentSummary(BaseModel):
    id: int
    gmail_attachment_id: str
    filename: str
    mime_type: str
    size_bytes: int
    sha256: str | None = None
    evidence_id: str | None = None
    storage_status: str
    error_details: str | None = None


class GmailMessageSummary(BaseModel):
    id: int
    mailbox_account: str
    gmail_message_id: str
    gmail_thread_id: str
    sender_email: str | None = None
    sender_name: str | None = None
    sender_verified: bool
    subject: str
    snippet: str | None = None
    internal_date: datetime | None = None
    conversation_id: str | None = None
    draft_id: str | None = None
    processing_status: str
    error_details: str | None = None
    received_at: datetime
    processed_at: datetime | None = None


class GmailMessageDetail(GmailMessageSummary):
    history_id: str | None = None
    body_text: str
    body_html_sanitized: str | None = None
    header_date: str | None = None
    label_ids: list[str] = Field(default_factory=list)
    attachments: list[GmailAttachmentSummary] = Field(default_factory=list)


class GmailMessageListResponse(BaseModel):
    total: int
    items: list[GmailMessageSummary] = Field(default_factory=list)


class GmailRetryResponse(BaseModel):
    gmail_message_id: str
    processing_status: str
    conversation_id: str | None = None
    draft_id: str | None = None
    error_details: str | None = None
