"""Pydantic schemas for the isolated /citizen/intake testing portal."""

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class TestExtractedFields(BaseModel):
    citizen_name: str | None = None
    email: str | None = None
    complaint_description: str = ""
    incident_date: str | None = None
    incident_time: str | None = None
    incident_location: str | None = None
    area: str | None = None
    city: str | None = None
    state: str | None = None


class TestClassificationProposal(BaseModel):
    domain_id: str | None = None
    group_id: str | None = None
    subgroup_id: str | None = None
    status: str | None = "NOT_ASSESSED"


class SarvamLLMStructuredOutput(BaseModel):
    citizen_response: str
    conversation_language: str = "en-IN"
    extracted_fields: TestExtractedFields = Field(default_factory=TestExtractedFields)
    classification_proposal: TestClassificationProposal = Field(default_factory=TestClassificationProposal)
    missing_fields: list[str] = Field(default_factory=list)
    next_question: str | None = ""
    completeness_status: Literal["INITIAL", "PARTIAL", "READY_FOR_REVIEW"] = "PARTIAL"
    field_provenance: dict[str, str | None] = Field(default_factory=dict)
    review_required: bool = True


class TestMessageItem(BaseModel):
    id: str
    role: Literal["citizen", "assistant", "system"]
    text: str
    original_language: str | None = None
    source: Literal["typed", "voice_transcript", "llm"] = "typed"
    timestamp: str = Field(default_factory=_utc_iso)


class TestAttachmentItem(BaseModel):
    attachment_id: str
    filename: str
    mime_type: str
    size_bytes: int
    status: Literal["locally_staged", "rejected"] = "locally_staged"
    uploaded_at: str = Field(default_factory=_utc_iso)


class TestDiagnosticsEvent(BaseModel):
    timestamp: str = Field(default_factory=_utc_iso)
    label: str
    kind: Literal["info", "stt", "llm", "session", "error"] = "info"
    details: dict[str, Any] = Field(default_factory=dict)


class TestSessionState(BaseModel):
    session_id: str
    selected_language: str = "English"
    selected_language_code: str = "en-IN"
    detected_input_language: str | None = None
    stage: Literal["start", "describe", "details", "review", "saved"] = "start"
    messages: list[TestMessageItem] = Field(default_factory=list)
    extracted_fields: TestExtractedFields = Field(default_factory=TestExtractedFields)
    field_provenance: dict[str, str | None] = Field(default_factory=dict)
    classification_proposal: TestClassificationProposal = Field(default_factory=TestClassificationProposal)
    missing_fields: list[str] = Field(default_factory=list)
    next_question: str = ""
    completeness_status: str = "INITIAL"
    attachments: list[TestAttachmentItem] = Field(default_factory=list)
    events: list[TestDiagnosticsEvent] = Field(default_factory=list)
    last_stt_diag: dict[str, Any] | None = None
    last_llm_diag: dict[str, Any] | None = None
    test_reference_id: str | None = None
    taxonomy_configured: bool = False
    created_at: str = Field(default_factory=_utc_iso)
    updated_at: str = Field(default_factory=_utc_iso)


class CreateTestSessionRequest(BaseModel):
    selected_language: str = "English"
    selected_language_code: str = "en-IN"


class UpdateLanguageRequest(BaseModel):
    selected_language: str
    selected_language_code: str


class SendTestMessageRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    source: Literal["typed", "voice_transcript"] = "typed"
    original_language: str | None = None
    demo_mode: bool = False


class UpdateTestFieldsRequest(BaseModel):
    extracted_fields: TestExtractedFields
