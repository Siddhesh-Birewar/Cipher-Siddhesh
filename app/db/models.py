"""Database models for Telegram updates, conversations, evidence, audit, and grievances."""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Uuid, false, text, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base

_JSONB_COMPAT = JSON().with_variant(JSONB(), "postgresql")


def utc_now() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)


class TelegramUpdateRecord(Base):
    """Persisted record of an incoming Telegram update for tracking & idempotency."""

    __tablename__ = "telegram_updates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    update_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True, nullable=False)
    telegram_user_id: Mapped[int | None] = mapped_column(BigInteger, index=True, nullable=True)
    telegram_chat_id: Mapped[int] = mapped_column(BigInteger, index=True, nullable=False)
    message_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    callback_query_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    message_type: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")

    original_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    normalized_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    translated_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    detected_language: Mapped[str | None] = mapped_column(String(32), nullable=True)
    selected_response_language: Mapped[str | None] = mapped_column(String(32), nullable=True)

    media_file_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    media_unique_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    media_mime_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    media_file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    media_file_size: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    media_local_path: Mapped[str | None] = mapped_column(String(512), nullable=True)

    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    processing_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="received"
    )

    conversation_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    grievance_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class ConversationRecord(Base):
    """Persistent multi-turn conversational intake state for a citizen."""

    __tablename__ = "conversations"

    conversation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    draft_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    channel: Mapped[str] = mapped_column(String(32), nullable=False, default="telegram")
    external_user_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    external_chat_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)

    preferred_language: Mapped[str] = mapped_column(String(32), nullable=False, default="English")
    preferred_language_code: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    detected_input_language: Mapped[str | None] = mapped_column(String(32), nullable=True)

    citizen_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    citizen_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    email_verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="UNVERIFIED"
    )

    state: Mapped[str] = mapped_column(String(48), nullable=False, default="welcome")
    state_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    draft_status: Mapped[str] = mapped_column(String(32), nullable=False, default="ACTIVE")
    current_question_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    editing_field_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    draft_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    collected_fields_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    missing_fields_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    field_provenance_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    change_history_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    provisional_classification_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    compact_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    voice_response_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    grievance_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    intake_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="FREEFORM")
    session_state: Mapped[str] = mapped_column(String(32), index=True, nullable=False, default="NEW")
    processing_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="online")
    domain_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    session_lock_token: Mapped[str | None] = mapped_column(String(64), nullable=True)
    session_lock_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    provider_reply_context_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_execution_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class GrievanceRecord(Base):
    """Registered grievance, created ONLY after explicit citizen confirmation."""

    __tablename__ = "grievances"

    grievance_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    draft_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    conversation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("conversations.conversation_id", ondelete="RESTRICT"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="registered")

    citizen_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    citizen_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    email_verification_status: Mapped[str | None] = mapped_column(String(32), nullable=True)

    category: Mapped[str] = mapped_column(String(128), nullable=False)
    domain_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    group_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    subgroup_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    classification_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    taxonomy_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    human_review_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sensitivity_flag: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    location: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(32), nullable=False, default="English")
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_text: Mapped[str] = mapped_column(Text, nullable=False)
    provenance_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_ids_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    originating_channel: Mapped[str] = mapped_column(String(32), nullable=False, default="telegram")
    originating_chat_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)

    priority_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    priority_reasons: Mapped[list[Any]] = mapped_column(
        _JSONB_COMPAT, nullable=False, default=list, server_default="[]"
    )
    is_ood: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    prompt_injection_flag: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    syndicate_cluster_id: Mapped[str | None] = mapped_column(String(96), index=True, nullable=True)
    evidence_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    secondary_domains: Mapped[list[Any]] = mapped_column(
        _JSONB_COMPAT, nullable=False, default=list, server_default="[]"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class OrchestratorOutboxRecord(Base):
    """Transactional outbox for durable dispatch to the CIPHER Master Orchestrator."""

    __tablename__ = "orchestrator_outbox"

    outbox_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("grievances.grievance_id", ondelete="CASCADE"), index=True, nullable=False
    )
    correlation_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TelegramNotificationRecord(Base):
    """Idempotent delivery log for downstream updates sent back to the citizen's Telegram chat."""

    __tablename__ = "telegram_notifications"

    notification_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("grievances.grievance_id", ondelete="CASCADE"), index=True, nullable=False
    )
    telegram_chat_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    language_code: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    message_text: Mapped[str] = mapped_column(Text, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    delivery_status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    telegram_message_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EvidenceRecord(Base):
    """Metadata for securely stored citizen evidence (actual bytes live in private storage)."""

    __tablename__ = "evidence_records"

    evidence_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    draft_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    grievance_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("grievances.grievance_id", ondelete="SET NULL"), index=True, nullable=True
    )
    conversation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("conversations.conversation_id", ondelete="RESTRICT"), index=True, nullable=False
    )

    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    detected_mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    storage_object_key: Mapped[str] = mapped_column(String(512), nullable=False)

    telegram_message_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    telegram_file_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    uploaded_by_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)

    malware_scan_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    processing_status: Mapped[str] = mapped_column(String(32), nullable=False, default="quarantined")
    evidence_type: Mapped[str] = mapped_column(String(32), nullable=False)
    access_scope: Mapped[str] = mapped_column(String(64), nullable=False, default="intake_officer")
    retention_metadata: Mapped[str | None] = mapped_column(String(128), nullable=True)
    derived_artifacts_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class EvidenceAccessLog(Base):
    """Audit log of all authorized and denied evidence access attempts."""

    __tablename__ = "evidence_access_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    evidence_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("evidence_records.evidence_id", ondelete="CASCADE"), index=True, nullable=False
    )
    actor_id: Mapped[str] = mapped_column(String(128), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    accessed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class EvidenceExtractionRecord(Base):
    """Versioned, idempotent extraction job and extracted content for immutable EvidenceRecord."""

    __tablename__ = "evidence_extractions"

    extraction_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    evidence_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("evidence_records.evidence_id", ondelete="CASCADE"), index=True, nullable=False
    )
    source_sha256: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    pipeline_version: Mapped[str] = mapped_column(String(32), nullable=False, default="v1")
    idempotency_key: Mapped[str] = mapped_column(String(160), unique=True, index=True, nullable=False)

    extraction_type: Mapped[str] = mapped_column(String(32), nullable=False)
    processing_status: Mapped[str] = mapped_column(String(32), index=True, nullable=False, default="PENDING")

    engine_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    engine_version: Mapped[str | None] = mapped_column(String(128), nullable=True)
    detected_language: Mapped[str | None] = mapped_column(String(64), nullable=True)
    language_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    ocr_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    page_metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    audio_segments_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    safe_error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    safe_error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    worker_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    processing_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="online")
    provider_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    model_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    artifact_status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    visual_analysis_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    translated_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class AuditEventRecord(Base):
    """Immutable security and intake governance audit trail."""

    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    conversation_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    grievance_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    actor_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    details_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class GrievanceAIAnalysisRecord(Base):
    """Versioned, derived AI-analysis layer for historical and registered grievances."""

    __tablename__ = "grievance_ai_analyses"

    analysis_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("grievances.grievance_id", ondelete="CASCADE"), index=True, nullable=False
    )
    model_name: Mapped[str] = mapped_column(String(64), nullable=False, default="qwen3:8b")
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    taxonomy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    source_record_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)

    detected_language: Mapped[str | None] = mapped_column(String(32), nullable=True)
    normalized_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    structured_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    incident_facts_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    classification_result_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    classification_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    confidence_metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    missing_fields_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    suggested_clarification_questions_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    sensitivity_flags_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_references_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    related_case_suggestions_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    processing_status: Mapped[str] = mapped_column(String(32), index=True, nullable=False, default="PENDING")
    human_review_status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING_REVIEW")
    processing_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    processing_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class GrievanceDraftRecord(Base):
    """Persistent, versioned structured grievance draft updated on every meaningful input."""

    __tablename__ = "grievance_drafts"

    draft_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("conversations.conversation_id", ondelete="CASCADE"), index=True, nullable=False
    )
    telegram_user_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    telegram_chat_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    draft_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    original_complaint_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    normalized_complaint_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    structured_grievance_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    provisional_classification_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_references_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    missing_fields_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")

    processing_status: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFTING")
    citizen_confirmation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    last_processed_update_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )



class GmailAccountRecord(Base):
    """Persisted Gmail OAuth mailbox state and incremental History API cursor."""

    __tablename__ = "gmail_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email_address: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    encrypted_refresh_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    oauth_scope: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_history_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sync_status: Mapped[str] = mapped_column(String(32), nullable=False, default="NEVER_SYNCED")
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    sync_locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    connected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class GmailMessageRecord(Base):
    """Persisted Gmail message metadata, sanitized body, and CIPHER processing state."""

    __tablename__ = "gmail_messages"
    __table_args__ = (
        UniqueConstraint("mailbox_account", "gmail_message_id", name="uq_gmail_mailbox_message"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mailbox_account: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    gmail_message_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    gmail_thread_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    history_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    sender_email: Mapped[str | None] = mapped_column(String(320), index=True, nullable=True)
    sender_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sender_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    subject: Mapped[str] = mapped_column(Text, nullable=False, default="")
    body_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    body_html_sanitized: Mapped[str | None] = mapped_column(Text, nullable=True)
    snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    internal_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    header_date: Mapped[str | None] = mapped_column(String(128), nullable=True)
    label_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    raw_headers_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")

    conversation_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("conversations.conversation_id", ondelete="SET NULL"), index=True, nullable=True
    )
    draft_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("grievance_drafts.draft_id", ondelete="SET NULL"), index=True, nullable=True
    )
    processing_status: Mapped[str] = mapped_column(String(32), nullable=False, default="RECEIVED")
    error_details: Mapped[str | None] = mapped_column(Text, nullable=True)

    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class GmailAttachmentRecord(Base):
    """Persisted Gmail attachment linked to private Supabase evidence storage."""

    __tablename__ = "gmail_attachments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    gmail_message_id_fk: Mapped[int] = mapped_column(
        Integer, ForeignKey("gmail_messages.id", ondelete="CASCADE"), index=True, nullable=False
    )
    gmail_attachment_id: Mapped[str] = mapped_column(String(255), nullable=False)
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    evidence_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("evidence_records.evidence_id", ondelete="SET NULL"), index=True, nullable=True
    )
    storage_object_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    storage_status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    error_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class CitizenProfileRecord(Base):
    """Authenticated citizen identity profile linked to Supabase Auth or verified session."""

    __tablename__ = "citizen_profiles"

    citizen_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    auth_provider: Mapped[str] = mapped_column(String(32), nullable=False, default="supabase")
    auth_subject: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    email: Mapped[str] = mapped_column(String(320), index=True, nullable=False)
    email_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    account_identity_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(32), nullable=False, default="English")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )



class IntakeQuestionLedgerRecord(Base):
    """Persistent One-Time Follow-Up Question Ledger enforced by the backend per draft."""

    __tablename__ = "intake_question_ledger"
    __table_args__ = (
        UniqueConstraint("draft_id", "field_key", name="uq_intake_ledger_draft_field"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    draft_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("grievance_drafts.draft_id", ondelete="CASCADE"), index=True, nullable=False
    )
    conversation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("conversations.conversation_id", ondelete="CASCADE"), index=True, nullable=False
    )
    field_key: Mapped[str] = mapped_column(String(64), nullable=False)
    question_status: Mapped[str] = mapped_column(String(32), nullable=False, default="NOT_ASKED")
    asked_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    asked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    answer_received: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    answer_status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    last_question_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class IntakeMessageRecord(Base):
    """Durable conversational message & voice transcript log for web portal and n8n channel intake.

    External account identity semantics (``external_account_id``):
      A stable, opaque identifier for the source namespace in which ``external_message_id`` is unique:
      - Gmail: opaque mailbox/account identifier (e.g. ``gmail:<account_ref>``)
      - Telegram: bot+chat namespace (e.g. ``telegram:<bot_id>:<chat_id>``)
      - WhatsApp: business phone-number ID namespace (e.g. ``whatsapp:<phone_number_id>``)
    """

    __tablename__ = "intake_messages"
    __table_args__ = (
        Index(
            "uq_intake_messages_channel_account_external",
            "channel",
            "external_account_id",
            "external_message_id",
            unique=True,
            postgresql_where=text(
                "channel IS NOT NULL AND external_account_id IS NOT NULL AND external_message_id IS NOT NULL"
            ),
            sqlite_where=text(
                "channel IS NOT NULL AND external_account_id IS NOT NULL AND external_message_id IS NOT NULL"
            ),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    message_id: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    conversation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("conversations.conversation_id", ondelete="CASCADE"), index=True, nullable=False
    )
    draft_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("grievance_drafts.draft_id", ondelete="CASCADE"), index=True, nullable=False
    )
    citizen_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="citizen")
    input_type: Mapped[str] = mapped_column(String(16), nullable=False, default="text")
    processing_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="offline")
    original_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    raw_transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    corrected_transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    transcription_language: Mapped[str | None] = mapped_column(String(32), nullable=True)
    selected_language: Mapped[str] = mapped_column(String(32), nullable=False, default="English")
    transcription_provider: Mapped[str | None] = mapped_column(String(64), nullable=True)
    stt_request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    audio_evidence_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    processing_status: Mapped[str] = mapped_column(String(32), nullable=False, default="RECEIVED")
    error_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, index=True, nullable=True)

    channel: Mapped[str | None] = mapped_column(String(32), nullable=True)
    external_account_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    external_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    n8n_workflow_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    n8n_execution_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    processing_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    ai_provider: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ai_model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(32), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class N8nReplayNonceRecord(Base):
    """Durable, database-enforced HMAC replay protection nonce store."""

    __tablename__ = "n8n_replay_nonces"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nonce_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ProcessingFailureRecord(Base):
    """Centralized, idempotent failure ledger for Phase 2.9 bounded recovery."""

    __tablename__ = "processing_failures"
    __table_args__ = (
        Index("ix_processing_failures_state_next_retry", "state", "next_retry_at"),
        Index("ix_processing_failures_source_ref", "source_channel", "source_record_ref"),
        Index("ix_processing_failures_workflow_exec", "workflow_id", "execution_id"),
    )

    failure_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    operation_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    source_channel: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    source_record_ref: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    conversation_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    draft_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    workflow_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    execution_id: Mapped[str | None] = mapped_column(String(128), nullable=True)

    failure_category: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    error_code: Mapped[str] = mapped_column(String(64), nullable=False)
    sanitized_diagnostic_message: Mapped[str] = mapped_column(String(500), nullable=False)
    retryable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    state: Mapped[str] = mapped_column(String(32), index=True, nullable=False, default="OPEN")

    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True, nullable=True)
    first_failure_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    last_failure_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    idempotency_key: Mapped[str] = mapped_column(String(192), unique=True, index=True, nullable=False)
    safe_context_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    worker_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_operator_actor: Mapped[str | None] = mapped_column(String(128), nullable=True)
    last_operator_action: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resolution_note: Mapped[str | None] = mapped_column(String(500), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class CitizenChannelIdentityRecord(Base):
    """Canonical cross-channel identity mapping for Telegram, Gmail, and Web Portal (Phase 2.10)."""

    __tablename__ = "citizen_channel_identities"
    __table_args__ = (
        UniqueConstraint(
            "channel",
            "external_account_id",
            "external_participant_id",
            name="uq_channel_account_participant",
        ),
        Index("ix_cci_citizen_state", "citizen_id", "verification_state"),
    )

    identity_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    citizen_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("citizen_profiles.citizen_id", ondelete="SET NULL"), index=True, nullable=True
    )
    channel: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    external_account_id: Mapped[str] = mapped_column(String(128), nullable=False)
    external_participant_id: Mapped[str] = mapped_column(String(128), nullable=False)

    verification_state: Mapped[str] = mapped_column(
        String(32), index=True, nullable=False, default="PENDING_VERIFICATION"
    )
    verification_method: Mapped[str | None] = mapped_column(String(64), nullable=True)
    initiated_by_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    verified_by_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class ChannelLinkChallengeRecord(Base):
    """Cryptographically random, single-use, short-lived channel-link verification challenge."""

    __tablename__ = "channel_link_challenges"
    __table_args__ = (
        Index("ix_clc_citizen_status", "citizen_id", "status"),
    )

    challenge_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    citizen_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("citizen_profiles.citizen_id", ondelete="CASCADE"), index=True, nullable=False
    )
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    external_account_id: Mapped[str] = mapped_column(String(128), nullable=False)
    external_participant_id: Mapped[str] = mapped_column(String(128), nullable=False)
    allowed_action: Mapped[str] = mapped_column(String(32), nullable=False, default="link_channel")

    challenge_code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False, default="PENDING")
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    delivery_status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING_CHANNEL_PROOF")

    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class CanonicalConversationLinkRecord(Base):
    """Explicit canonical case grouping across verified channel conversations without merging source records."""

    __tablename__ = "canonical_conversation_links"

    link_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    canonical_conversation_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    conversation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("conversations.conversation_id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    citizen_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("citizen_profiles.citizen_id", ondelete="CASCADE"), index=True, nullable=False
    )
    grievance_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    association_method: Mapped[str] = mapped_column(String(64), nullable=False)
    associated_by_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class GrievanceConfirmationChallengeRecord(Base):
    """Cryptographic single-use confirmation challenge bound to draft revision & snapshot digest (Phase 2.11)."""

    __tablename__ = "grievance_confirmation_challenges"
    __table_args__ = (
        Index("ix_gcc_draft_status", "draft_id", "status"),
    )

    challenge_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    draft_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("grievance_drafts.draft_id", ondelete="CASCADE"), index=True, nullable=False
    )
    conversation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("conversations.conversation_id", ondelete="CASCADE"), index=True, nullable=False
    )
    citizen_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    external_account_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    external_participant_id: Mapped[str | None] = mapped_column(String(128), nullable=True)

    draft_version: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    challenge_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    purpose: Mapped[str] = mapped_column(String(32), nullable=False, default="register_grievance")
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False, default="PENDING")
    delivery_status: Mapped[str] = mapped_column(String(32), nullable=False, default="PORTAL_SESSION")
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=5)

    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class GrievanceDraftRevisionRecord(Base):
    """Immutable revision & correction history for versioned grievance drafts (Phase 2.11)."""

    __tablename__ = "grievance_draft_revisions"

    revision_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    draft_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("grievance_drafts.draft_id", ondelete="CASCADE"), index=True, nullable=False
    )
    draft_version: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    change_source: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    changed_fields_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class GrievanceFieldValueRecord(Base):
    """Structured grievance field value, requirement level, status, and artifact provenance."""

    __tablename__ = "grievance_field_values"
    __table_args__ = (
        Index("ix_gfv_conversation_field", "conversation_id", "field_key"),
    )

    field_value_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("conversations.conversation_id", ondelete="CASCADE"), nullable=False
    )
    draft_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    field_key: Mapped[str] = mapped_column(String(64), nullable=False)
    requirement_level: Mapped[str] = mapped_column(String(16), nullable=False, default="mandatory")
    value_status: Mapped[str] = mapped_column(String(32), nullable=False, default="PROVIDED")
    value_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_artifact_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    original_value_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    provenance_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class GrievanceStatusEventRecord(Base):
    """Durable session and grievance state-transition audit history."""

    __tablename__ = "grievance_status_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("conversations.conversation_id", ondelete="CASCADE"), index=True, nullable=False
    )
    grievance_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    from_state: Mapped[str] = mapped_column(String(32), nullable=False)
    to_state: Mapped[str] = mapped_column(String(32), nullable=False)
    execution_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class DeliveryOutboxRecord(Base):
    """Channel-preserving transactional notification outbox with idempotency key."""

    __tablename__ = "delivery_outbox"
    __table_args__ = (
        Index("ix_do_status_channel", "status", "channel"),
    )

    outbox_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    conversation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("conversations.conversation_id", ondelete="CASCADE"), nullable=False
    )
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    recipient_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    reply_context_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    provider_message_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CitizenPortalProfileRecord(Base):
    """Isolated citizen portal profile table keyed by Supabase Auth user UUID."""

    __tablename__ = "citizen_portal_profiles"
    __table_args__ = (
        Index("ix_cpp_country_status", "country_code", "profile_status"),
    )

    auth_user_id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True)
    full_name: Mapped[str] = mapped_column(Text, nullable=False)
    gender: Mapped[str] = mapped_column(String(16), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False, default="IN")
    state_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    district_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    postal_code: Mapped[str] = mapped_column(String(20), nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(24), nullable=False)
    secondary_phone: Mapped[str | None] = mapped_column(String(24), nullable=True)
    profile_status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING_ACTIVATION")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class AltchaConsumedChallengeRecord(Base):
    """Server-side single-use ALTCHA challenge consumption ledger for replay protection."""

    __tablename__ = "altcha_consumed_challenges"

    challenge: Mapped[str] = mapped_column(String(128), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    consumed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class DeveloperExecutionRunRecord(Base):
    """Developer Observatory execution run header linking intake conversations to registered grievances."""

    __tablename__ = "developer_execution_runs"
    __table_args__ = (
        Index("ix_dev_runs_status_created", "status", "created_at"),
        Index("ix_dev_runs_domain_created", "primary_domain", "created_at"),
    )

    execution_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    conversation_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    trace_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    channel: Mapped[str] = mapped_column(String(32), nullable=False, default="web_portal")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="RUNNING")
    primary_domain: Mapped[str | None] = mapped_column(String(64), nullable=True)
    subcategory: Mapped[str | None] = mapped_column(String(128), nullable=True)
    detected_language: Mapped[str | None] = mapped_column(String(64), nullable=True)
    preferred_language: Mapped[str | None] = mapped_column(String(64), nullable=True)
    runtime_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    provider_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    model_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_restricted_domain: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DeveloperExecutionEventRecord(Base):
    """Append-only execution event log for Developer Observatory live streaming and replay."""

    __tablename__ = "developer_execution_events"
    __table_args__ = (
        UniqueConstraint("execution_id", "sequence_no", name="uq_dev_events_exec_seq"),
        Index("ix_dev_events_grievance", "grievance_id"),
        Index("ix_dev_events_stage", "stage"),
    )

    event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    execution_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("developer_execution_runs.execution_id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    grievance_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sequence_no: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    stage: Mapped[str] = mapped_column(String(64), nullable=False)
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    provider_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    model_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    runtime_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    sanitized_input_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    sanitized_output_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)


class DeveloperRevokedSessionRecord(Base):
    """Server-side logout revocation ledger for Developer Observatory session tokens."""

    __tablename__ = "developer_revoked_sessions"

    jti: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    revoked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AgentControlFlagRecord(Base):
    """Out-of-band Governance Control Plane kill-switch flags for AI/LLM pipeline nodes."""

    __tablename__ = "agent_control_flags"

    node_name: Mapped[str] = mapped_column(Text, primary_key=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())
    fallback_mode: Mapped[str] = mapped_column(
        Text, nullable=False, default="DETERMINISTIC", server_default="DETERMINISTIC"
    )
    updated_by: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class DepartmentRegistryRecord(Base):
    """Plug-and-play governed department registry with domain config and indexed SOP doc IDs."""

    __tablename__ = "departments_registry"
    __table_args__ = (
        Index("ix_departments_registry_active", "is_active", "clearance_level"),
    )

    department_id: Mapped[str] = mapped_column(Text, primary_key=True)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    clearance_level: Mapped[str] = mapped_column(
        Text, nullable=False, default="STANDARD", server_default="STANDARD"
    )
    config_json: Mapped[dict[str, Any]] = mapped_column(
        _JSONB_COMPAT, nullable=False, default=dict, server_default="{}"
    )
    sop_doc_ids: Mapped[list[Any]] = mapped_column(
        _JSONB_COMPAT, nullable=False, default=list, server_default="[]"
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
