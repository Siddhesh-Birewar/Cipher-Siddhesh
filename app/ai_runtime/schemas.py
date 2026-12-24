"""Pydantic-validated schemas for Qwen3 8B structured outputs and runtime health."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class StructuredGrievanceExtraction(BaseModel):
    """Schema-validated extraction produced by Qwen3 8B without inventing missing values."""

    intent: str = Field(default="grievance_report")
    incident_title: str | None = None
    incident_summary: str | None = None
    nature_of_incident: str | None = None
    incident_date: str | None = None
    incident_time: str | None = None
    incident_datetime: str | None = None
    incident_location: str | None = None
    city_district_state: str | None = None
    involved_parties: str | None = None
    platform_or_service: str | None = None
    financial_loss_amount: str | None = None
    impact_and_harm: str | None = None
    is_ongoing: bool | None = None
    urgent_safety_concern: bool | None = None

    provisional_group_id: Literal[
        "ONLINE_FINANCIAL_FRAUD",
        "IDENTITY_THEFT_IMPERSONATION",
        "CYBERSECURITY_ACCOUNT_ATTACKS",
        "ONLINE_HARASSMENT_SOCIAL_MEDIA",
        "OTHER_CYBERCRIME",
    ] | None = None
    sensitivity_detected: bool = False
    proposed_followup_question: str | None = None
    missing_fields: list[str] = Field(default_factory=list)

    @field_validator(
        "incident_title",
        "incident_summary",
        "nature_of_incident",
        "incident_date",
        "incident_time",
        "incident_datetime",
        "incident_location",
        "city_district_state",
        "involved_parties",
        "platform_or_service",
        "financial_loss_amount",
        "impact_and_harm",
        "proposed_followup_question",
        mode="before",
    )
    @classmethod
    def _coerce_scalar_or_list_to_str(cls, value: object) -> str | None:
        if value is None:
            return None
        if isinstance(value, list):
            joined = ", ".join(str(x).strip() for x in value if x is not None and str(x).strip())
            return joined or None
        if isinstance(value, (int, float)):
            return str(value)
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return str(value)


class RuntimeResourceSnapshot(BaseModel):
    """RAM, VRAM, and model availability telemetry."""

    ollama_available: bool
    qwen3_8b_installed: bool
    qwen3_8b_tag: str = "qwen3:8b"
    whisper_small_ready: bool
    whisper_model_path: str
    ram_total_mb: float | None = None
    ram_used_mb: float | None = None
    vram_total_mb: float | None = None
    vram_used_mb: float | None = None
    vram_free_mb: float | None = None
