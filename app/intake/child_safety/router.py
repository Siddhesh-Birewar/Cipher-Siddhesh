"""Canonical Child Safety Schema Registry & safeguarding API router."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.intake.child_safety.evaluator import evaluate_child_safety_completion
from app.intake.child_safety.models import (
    CHILD_SAFETY_SCHEMA_VERSION,
    ChildSafetyChronologyEntry,
    SafeGuardianContactPreference,
)
from app.intake.child_safety.registry import (
    CHILD_SAFETY_OFFICIAL_ROUTE_MAPPINGS,
    CHILD_SAFETY_SCHEMA_REGISTRY,
    list_child_safety_blueprints,
)
from app.intake.child_safety.safety_engine import (
    build_neutral_child_notification_preview,
    classify_child_safety_evidence_barrier,
    get_child_emergency_advisory,
)

router = APIRouter(prefix="/api/v1/intake/child-safety", tags=["child-safety-schema-intake"])


class EvaluateChildSafetyRequest(BaseModel):
    subcategory_code: str | None = None
    fields: dict[str, Any] = Field(default_factory=dict)
    chronology: list[ChildSafetyChronologyEntry] = Field(default_factory=list)
    evidence_metadata: list[dict[str, Any]] = Field(default_factory=list)
    safe_contact: SafeGuardianContactPreference | None = None
    citizen_confirmed: bool = False
    language: str = "en"


class EvidenceBarrierRequest(BaseModel):
    subcategory_code: str = ""
    evidence_metadata: list[dict[str, Any]] = Field(default_factory=list)


class SafeChildNotificationPreviewRequest(BaseModel):
    safe_contact: SafeGuardianContactPreference = Field(default_factory=SafeGuardianContactPreference)
    language: str = "en"
    reference_id: str | None = None


@router.get("/schemas")
async def get_all_child_safety_schemas() -> dict[str, Any]:
    blueprints = list_child_safety_blueprints()
    return {
        "schema_version": CHILD_SAFETY_SCHEMA_VERSION,
        "primary_domain": "CHILD_SAFETY",
        "count": len(blueprints),
        "case_memory_status": "NO_CORPUS_AVAILABLE",
        "schemas": [bp.model_dump() for bp in blueprints],
    }


@router.get("/schemas/{subcategory_code}")
async def get_one_child_safety_schema(subcategory_code: str) -> dict[str, Any]:
    norm = subcategory_code.strip().upper()
    if norm not in CHILD_SAFETY_SCHEMA_REGISTRY:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown Child Safety subcategory '{subcategory_code}'.",
        )
    data = CHILD_SAFETY_SCHEMA_REGISTRY[norm].model_dump()
    data["official_route_mapping"] = CHILD_SAFETY_OFFICIAL_ROUTE_MAPPINGS.get(norm, {})
    return data


@router.post("/evaluate")
async def evaluate_child_safety_schema(payload: EvaluateChildSafetyRequest) -> dict[str, Any]:
    bp, readiness, official_pkg = evaluate_child_safety_completion(
        subcategory_code=payload.subcategory_code,
        fields=payload.fields,
        chronology=payload.chronology,
        evidence_metadata=payload.evidence_metadata,
        safe_contact=payload.safe_contact,
        citizen_confirmed=payload.citizen_confirmed,
        language=payload.language,
    )
    return {
        "schema_version": bp.schema_version,
        "subcategory_code": bp.subcategory_code,
        "display_name": bp.display_name,
        "readiness": readiness.model_dump(),
        "official_route_package": official_pkg.model_dump(),
    }


@router.post("/check-evidence-barrier")
async def check_child_evidence_barrier(payload: EvidenceBarrierRequest) -> dict[str, Any]:
    barrier = classify_child_safety_evidence_barrier(
        payload.evidence_metadata,
        subcategory_code=payload.subcategory_code,
    )
    return barrier.model_dump()


@router.post("/safe-notification-preview")
async def preview_child_safe_notification(payload: SafeChildNotificationPreviewRequest) -> dict[str, Any]:
    return build_neutral_child_notification_preview(
        payload.safe_contact,
        language=payload.language,
        reference_id=payload.reference_id,
    )


@router.get("/emergency-advisory")
async def get_child_safety_emergency_advisory(
    language: str = "en",
    immediate_danger: bool = True,
    direct_child: bool = False,
) -> dict[str, Any]:
    return {
        "helplines": ["112", "1098"],
        "official_portal_url": "https://www.cybercrime.gov.in/",
        "pocso_ebox_url": "https://pocso.ncpcr.gov.in/",
        "advisory": get_child_emergency_advisory(
            language,
            immediate_danger=immediate_danger,
            direct_child=direct_child,
        ),
    }
