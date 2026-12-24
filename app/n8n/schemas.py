"""Pydantic request and response schemas for the CIPHER Phase 2.4 n8n integration layer."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

N8nChannel = Literal["telegram", "gmail", "whatsapp", "voice"]
N8nInputType = Literal["text", "voice", "document", "image", "audio", "video"]


class N8nIngestRequest(BaseModel):
    event_id: str = Field(..., min_length=1, max_length=128)
    channel: N8nChannel
    external_account_id: str = Field(..., min_length=1, max_length=128)
    external_message_id: str = Field(..., min_length=1, max_length=128)
    external_user_id: str | None = Field(default=None, max_length=128)
    external_chat_id: str = Field(..., min_length=1, max_length=128)
    citizen_language: str = Field(default="English", max_length=32)
    citizen_message: str = Field(default="", max_length=16000)
    input_type: N8nInputType = "text"
    has_attachments: bool = False
    submitted_at: datetime | None = None
    n8n_workflow_id: str | None = Field(default=None, max_length=128)
    n8n_execution_id: str | None = Field(default=None, max_length=128)
    source_metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _validate_message_or_attachment(self) -> "N8nIngestRequest":
        if not self.citizen_message.strip() and not self.has_attachments and self.input_type == "text":
            raise ValueError("citizen_message is required for text messages without attachments.")
        return self


class N8nIngestResponse(BaseModel):
    success: bool
    message_id: str
    conversation_id: str
    draft_id: str
    duplicate: bool
    processing_status: str


class N8nContextMessage(BaseModel):
    message_id: str
    role: str
    input_type: str
    content: str
    processing_status: str
    created_at: datetime


class N8nContextEvidence(BaseModel):
    evidence_id: str
    file_name: str
    mime_type: str
    file_size: int
    sha256_hash: str
    processing_status: str
    uploaded_at: datetime
    extraction_status: str | None = None
    extraction_engine: str | None = None
    extracted_text_preview: str | None = None
    extracted_text_untrusted: bool = True


class N8nQuestionLedgerItem(BaseModel):
    field_key: str
    question_status: str
    asked_count: int
    answer_received: bool
    answer_status: str


class N8nContextResponse(BaseModel):
    conversation_id: str
    draft_id: str
    draft_version: int
    channel: str
    external_account_id: str
    citizen_language: str
    draft_processing_status: str
    current_question_key: str | None = None
    messages: list[N8nContextMessage] = Field(default_factory=list)
    asked_fields: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    required_fields: list[str] = Field(default_factory=list)
    question_ledger: list[N8nQuestionLedgerItem] = Field(default_factory=list)
    structured_fields: dict[str, Any] = Field(default_factory=dict)
    evidence: list[N8nContextEvidence] = Field(default_factory=list)


class N8nEvidenceUploadResponse(BaseModel):
    evidence_id: str
    conversation_id: str
    draft_id: str
    file_name: str
    mime_type: str
    file_size: int
    sha256_hash: str
    processing_status: str


class N8nFollowUpProposal(BaseModel):
    field_key: str | None = Field(default=None, max_length=64)
    question_text: str | None = Field(default=None, max_length=1000)


class N8nAIResultRequest(BaseModel):
    event_id: str = Field(..., min_length=1, max_length=128)
    message_id: str = Field(..., min_length=1, max_length=64)
    conversation_id: str = Field(..., min_length=1, max_length=64)
    draft_id: str = Field(..., min_length=1, max_length=64)
    n8n_workflow_id: str | None = Field(default=None, max_length=128)
    n8n_execution_id: str = Field(..., min_length=1, max_length=128)
    ai_provider: str = Field(..., min_length=1, max_length=64)
    ai_model: str = Field(..., min_length=1, max_length=64)
    prompt_version: str | None = Field(default="v1", max_length=32)
    structured_grievance: dict[str, str | None] = Field(default_factory=dict)
    citizen_response: str = Field(..., min_length=1, max_length=4000)
    follow_up: N8nFollowUpProposal | None = None
    missing_fields: list[str] = Field(default_factory=list)
    uncertainty_notes: list[str] = Field(default_factory=list)
    review_required: bool = True
    usage: dict[str, Any] = Field(default_factory=dict)


class N8nAIResultResponse(BaseModel):
    success: bool
    duplicate_callback: bool = False
    message_id: str
    conversation_id: str
    draft_id: str
    draft_version: int
    processing_status: str
    assistant_message_id: str | None = None
    permitted_citizen_response: str
    next_question_key: str | None = None
    suppressed_question_field: str | None = None
    authoritative_missing_fields: list[str] = Field(default_factory=list)
    validation_discrepancies: list[str] = Field(default_factory=list)
    provisional_classification: dict[str, Any] = Field(default_factory=dict)
    official_grievance_registered: bool = False


class N8nAIFailureRequest(BaseModel):
    event_id: str = Field(..., min_length=1, max_length=128)
    message_id: str = Field(..., min_length=1, max_length=64)
    conversation_id: str = Field(..., min_length=1, max_length=64)
    draft_id: str = Field(..., min_length=1, max_length=64)
    n8n_workflow_id: str | None = Field(default=None, max_length=128)
    n8n_execution_id: str = Field(..., min_length=1, max_length=128)
    provider: str | None = Field(default=None, max_length=64)
    model: str | None = Field(default=None, max_length=64)
    error_code: str = Field(..., min_length=1, max_length=64)
    error_message: str = Field(..., min_length=1, max_length=2000)
    retryable: bool = True
    attempt_number: int = Field(default=1, ge=1, le=20)


class N8nAIFailureResponse(BaseModel):
    success: bool
    duplicate_callback: bool = False
    message_id: str
    processing_status: str
    processing_attempts: int
    retry_allowed: bool
    max_attempts: int


class N8nConfirmRegistrationRequest(BaseModel):
    channel: N8nChannel
    external_account_id: str = Field(..., min_length=1, max_length=128)
    conversation_id: str = Field(..., min_length=1, max_length=64)
    draft_id: str = Field(..., min_length=1, max_length=64)
    expected_draft_version: int = Field(..., ge=1)
    explicit_confirmation: bool
    confirmation_source_message_id: str = Field(..., min_length=1, max_length=64)


class N8nConfirmRegistrationResponse(BaseModel):
    grievance_id: str
    conversation_id: str
    draft_id: str
    status: str
    already_registered: bool


class N8nPendingExtractionItem(BaseModel):
    extraction_id: str
    evidence_id: str
    conversation_id: str
    draft_id: str | None = None
    original_filename: str
    mime_type: str
    file_size: int
    source_sha256: str
    extraction_type: str
    processing_status: str
    attempt_count: int
    max_attempts: int


class N8nPendingExtractionListResponse(BaseModel):
    count: int
    jobs: list[N8nPendingExtractionItem] = Field(default_factory=list)


class N8nExtractionEnqueueRequest(BaseModel):
    run_inline: bool = False


class N8nExtractionFailureRequest(BaseModel):
    error_code: str = Field(..., min_length=1, max_length=64)
    error_message: str = Field(..., min_length=1, max_length=500)


class N8nExtractionStatusResponse(BaseModel):
    extraction_id: str
    evidence_id: str
    conversation_id: str
    draft_id: str | None = None
    source_sha256: str
    pipeline_version: str
    extraction_type: str
    processing_status: str
    engine_name: str | None = None
    engine_version: str | None = None
    detected_language: str | None = None
    language_probability: float | None = None
    ocr_confidence: float | None = None
    extracted_text: str = ""
    extracted_text_untrusted: bool = True
    page_metadata: list[dict[str, Any]] = Field(default_factory=list)
    audio_segments: list[dict[str, Any]] = Field(default_factory=list)
    attempt_count: int
    max_attempts: int
    retry_allowed: bool
    safe_error_code: str | None = None
    safe_error_message: str | None = None
    created_at: str
    started_at: str | None = None
    completed_at: str | None = None
