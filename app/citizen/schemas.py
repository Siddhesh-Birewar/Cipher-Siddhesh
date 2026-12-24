"""Schemas for citizen authentication, profile prefill, and AI processing mode selection."""

from typing import Literal

from pydantic import BaseModel, Field


class CitizenProfileOut(BaseModel):
    citizen_id: str
    auth_provider: str
    full_name: str | None = None
    email: str
    email_verified: bool
    account_identity_ref: str | None = None
    preferred_language: str = "English"
    profile_complete: bool
    profile_issue: str | None = None


class CitizenSessionAuthRequest(BaseModel):
    full_name: str | None = Field(default=None, max_length=255)
    email: str = Field(..., min_length=3, max_length=320)
    email_verified: bool = True
    preferred_language: str = Field(default="English", max_length=32)


class SupabaseTokenExchangeRequest(BaseModel):
    access_token: str = Field(..., min_length=10)
    preferred_language: str = Field(default="English", max_length=32)


class CitizenAuthResponse(BaseModel):
    session_token: str
    expires_in_seconds: int
    profile: CitizenProfileOut


class CitizenProfileUpdateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=255)
    preferred_language: str | None = Field(default=None, max_length=32)


class ProcessingModeAvailability(BaseModel):
    mode: Literal["online", "offline"]
    available: bool
    provider: str
    stt_service: str
    llm_service: str
    requires_consent: bool
    disclosure: str
    unavailable_reason: str | None = None


class ProcessingModesStatusResponse(BaseModel):
    online: ProcessingModeAvailability
    offline: ProcessingModeAvailability
    taxonomy_configured: bool
    missing_taxonomy_files: list[str] = Field(default_factory=list)
