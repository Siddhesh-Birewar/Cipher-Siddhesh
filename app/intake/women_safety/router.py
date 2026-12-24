"""Shared canonical Women Safety Schema Registry & safety-context API router."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.intake.women_safety.evaluator import evaluate_women_safety_completion
from app.intake.women_safety.models import (
    WOMEN_SAFETY_SCHEMA_VERSION,
    SafeContactPreference,
    WomenSafetyChronologyEntry,
)
from app.intake.women_safety.registry import (
    WOMEN_SAFETY_NCRP_MAPPINGS,
    WOMEN_SAFETY_SCHEMA_REGISTRY,
    list_women_safety_blueprints,
)
from app.intake.women_safety.safety_engine import (
    assess_child_safety_boundary,
    build_neutral_notification_preview,
    get_emergency_advisory,
)

router = APIRouter(prefix="/api/v1/intake/women-safety", tags=["women-safety-schema-intake"])


class EvaluateWomenSafetyRequest(BaseModel):
    subcategory_code: str | None = None
    fields: dict[str, Any] = Field(default_factory=dict)
    chronology: list[WomenSafetyChronologyEntry] = Field(default_factory=list)
    digital_identities: list[dict[str, Any]] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    evidence_metadata: list[dict[str, Any]] = Field(default_factory=list)
    safe_contact: SafeContactPreference | None = None
    asked_fields: list[str] = Field(default_factory=list)
    language: str = "en"


class SafeNotificationPreviewRequest(BaseModel):
    safe_contact: SafeContactPreference = Field(default_factory=SafeContactPreference)
    language: str = "en"
    reference_id: str | None = None


@router.get("/schemas")
async def get_all_women_safety_schemas() -> dict[str, Any]:
    blueprints = list_women_safety_blueprints()
    return {
        "schema_version": WOMEN_SAFETY_SCHEMA_VERSION,
        "primary_domain": "WOMEN_SAFETY",
        "count": len(blueprints),
        "schemas": [bp.model_dump() for bp in blueprints],
    }


@router.get("/schemas/{subcategory_code}")
async def get_one_women_safety_schema(subcategory_code: str) -> dict[str, Any]:
    norm = subcategory_code.strip().upper()
    if norm not in WOMEN_SAFETY_SCHEMA_REGISTRY:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown Women Safety subcategory '{subcategory_code}'.",
        )
    data = WOMEN_SAFETY_SCHEMA_REGISTRY[norm].model_dump()
    data["ncrp_mapping_detail"] = WOMEN_SAFETY_NCRP_MAPPINGS.get(norm, {})
    return data


@router.post("/evaluate")
async def evaluate_women_safety_schema(payload: EvaluateWomenSafetyRequest) -> dict[str, Any]:
    bp, readiness, ncrp_pkg = evaluate_women_safety_completion(
        subcategory_code=payload.subcategory_code,
        fields=payload.fields,
        chronology=payload.chronology,
        digital_identities=payload.digital_identities,
        evidence_refs=payload.evidence_refs,
        evidence_metadata=payload.evidence_metadata,
        safe_contact=payload.safe_contact,
        asked_fields=payload.asked_fields,
        language=payload.language,
    )
    return {
        "schema_version": bp.schema_version,
        "subcategory_code": bp.subcategory_code,
        "display_name": bp.display_name,
        "readiness": readiness.model_dump(),
        "ncrp_package": ncrp_pkg.model_dump(),
    }


@router.post("/safe-notification-preview")
async def preview_safe_notification(payload: SafeNotificationPreviewRequest) -> dict[str, Any]:
    return build_neutral_notification_preview(
        payload.safe_contact,
        language=payload.language,
        reference_id=payload.reference_id,
    )


@router.get("/emergency-advisory")
async def get_women_safety_emergency_advisory(
    language: str = "en",
    immediate_danger: bool = True,
    include_financial_1930: bool = False,
) -> dict[str, Any]:
    return {
        "helplines": ["112", "181"] + (["1930"] if include_financial_1930 else []),
        "official_portal_url": "https://www.cybercrime.gov.in/",
        "advisory": get_emergency_advisory(
            language,
            immediate_danger=immediate_danger,
            include_financial_1930=include_financial_1930,
        ),
    }


@router.post("/check-child-safety-boundary")
async def check_child_safety_boundary(fields: dict[str, Any]) -> dict[str, Any]:
    flag = assess_child_safety_boundary(fields)
    return flag.model_dump()
