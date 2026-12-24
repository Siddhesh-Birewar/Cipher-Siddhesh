"""Deterministic Child Safety completion evaluator (schema-driven, zero hardcoded questions).

Maintains 9 separate explicit readiness states. NEVER blocks urgent safeguarding escalation
on missing optional/conditional fields, and NEVER asks for restricted child identity fields.
"""

from __future__ import annotations

from typing import Any

from app.intake.child_safety.common_fields import CS_HIGHLY_RESTRICTED_IDENTITY_KEYS
from app.intake.child_safety.models import (
    ChildSafetyChronologyEntry,
    ChildSafetyOfficialRoutePackage,
    ChildSafetyReadiness,
    SafeGuardianContactPreference,
)
from app.intake.child_safety.registry import (
    CHILD_SAFETY_OFFICIAL_ROUTE_MAPPINGS,
    get_child_safety_blueprint,
)
from app.intake.child_safety.safety_engine import (
    assess_pocso_escalation_boundary,
    classify_child_safety_evidence_barrier,
)
from app.intake.cybercrime.schema_types import SubcategoryBlueprint


def _is_condition_active(trigger_map: dict[str, list[str]], fields: dict[str, Any]) -> bool:
    if not trigger_map:
        return False
    for k, expected in trigger_map.items():
        val = fields.get(k)
        if val is None:
            return False
        sval = str(val).strip().lower()
        if sval not in {str(e).strip().lower() for e in expected}:
            return False
    return True


def _has_value(val: Any) -> bool:
    if val is None:
        return False
    if isinstance(val, str):
        return bool(val.strip())
    if isinstance(val, (list, dict)):
        return len(val) > 0
    return True


def evaluate_child_safety_completion(
    *,
    subcategory_code: str | None,
    fields: dict[str, Any],
    chronology: list[ChildSafetyChronologyEntry] | None = None,
    evidence_metadata: list[dict[str, Any]] | None = None,
    safe_contact: SafeGuardianContactPreference | None = None,
    citizen_confirmed: bool = False,
    language: str = "en",
) -> tuple[SubcategoryBlueprint, ChildSafetyReadiness, ChildSafetyOfficialRoutePackage]:
    bp = get_child_safety_blueprint(subcategory_code)
    chron = chronology or []
    ev_meta = evidence_metadata or []

    # Assess immediate danger, POCSO escalation boundary, and CSAM evidence barrier FIRST
    safety_ctx = assess_pocso_escalation_boundary(bp.subcategory_code, fields, language=language)
    evidence_barrier = classify_child_safety_evidence_barrier(
        ev_meta,
        subcategory_code=bp.subcategory_code,
    )

    missing_mandatory: list[str] = []
    missing_conditional: list[str] = []
    missing_optional: list[str] = []
    grouped_candidates: dict[str, list[str]] = {}

    for fd in bp.fields:
        key = fd.canonical_key
        if key in CS_HIGHLY_RESTRICTED_IDENTITY_KEYS:
            continue
        if _has_value(fields.get(key)):
            continue
        if fd.importance == "mandatory":
            missing_mandatory.append(key)
            grouped_candidates.setdefault(fd.batch_group or "core", []).append(key)
        elif fd.importance == "conditionally_mandatory":
            if fd.condition and _is_condition_active(fd.condition.trigger_field_equals, fields):
                missing_conditional.append(key)
                grouped_candidates.setdefault(fd.batch_group or "conditional", []).append(key)
        elif fd.importance == "recommended":
            missing_optional.append(key)
            grouped_candidates.setdefault(fd.batch_group or "recommended", []).append(key)
        else:
            missing_optional.append(key)

    # Consolidated follow-up batch: prioritize immediate_safety -> core_incident -> subcategory batch
    direct_child = bool(
        fields.get("reporter_is_affected_child") is True
        or str(fields.get("complainant_role") or "") == "direct_child"
    )
    priority_groups = ["immediate_safety", "core_incident", "reporter_context"]
    recommended_batch: list[str] = []
    max_batch = 3 if direct_child else 5  # Do not overwhelm a direct child reporter
    for grp in priority_groups + [g for g in grouped_candidates if g not in priority_groups]:
        for k in grouped_candidates.get(grp, []):
            if k not in recommended_batch:
                recommended_batch.append(k)
            if len(recommended_batch) >= max_batch:
                break
        if len(recommended_batch) >= max_batch:
            break

    # 9 separate readiness dimensions
    sub_status = (
        "COMPLETE_FOR_SUBCATEGORY"
        if not missing_mandatory and not missing_conditional
        else ("PARTIAL" if any(_has_value(fields.get(f.canonical_key)) for f in bp.fields) else "INITIAL")
    )
    chron_status = "SUFFICIENT" if len(chron) >= 2 else ("PARTIAL" if len(chron) == 1 or _has_value(fields.get("incident_date_approx")) else "EMPTY")
    ev_status = (
        "QUARANTINED_RESTRICTED"
        if evidence_barrier.prohibited_content_suspected or evidence_barrier.quarantine_status == "UNKNOWN_HELD_FROM_AUTOMATION"
        else ("SAFE_METADATA_RECORDED" if evidence_barrier.safe_metadata_only_refs else "NONE_PROVIDED")
    )
    safety_status = (
        "EMERGENCY_FLAGGED"
        if safety_ctx.emergency_pathway_triggered
        else ("SAFEGUARDING_REVIEW" if safety_ctx.pocso_escalation_review_required else "ASSESSED")
    )
    human_status = (
        "URGENT_ESCALATION_PENDING"
        if safety_ctx.emergency_pathway_triggered or safety_ctx.pocso_escalation_review_required
        else "REQUIRED_PENDING"
    )

    cipher_ready = (not missing_mandatory) and (not missing_conditional)
    # Build separate sanitized official reporting route package (never auto-submitted)
    route_meta = CHILD_SAFETY_OFFICIAL_ROUTE_MAPPINGS.get(
        bp.subcategory_code,
        CHILD_SAFETY_OFFICIAL_ROUTE_MAPPINGS["OTHER_SUPPORTED_CHILD_SAFETY_AND_PROTECTION_CONCERNS"],
    )
    sanitized_summary = {
        k: v
        for k, v in fields.items()
        if k not in CS_HIGHLY_RESTRICTED_IDENTITY_KEYS and k in {
            "incident_description_safe",
            "incident_date_approx",
            "state_and_district",
            "channel_or_location",
            "platform_or_game",
            "platform_or_service",
            "platforms_involved",
            "communication_channel",
            "suspect_identifier",
            "safe_evidence_references",
            "prior_reporting_reference",
        }
    }
    official_pkg = ChildSafetyOfficialRoutePackage(
        primary_route=route_meta["primary_route"],
        secondary_routes=route_meta["secondary_routes"],
        ncrp_anonymous_eligible=bool(route_meta["ncrp_anonymous_eligible"]),
        sanitized_fields_summary=sanitized_summary,
    )

    readiness = ChildSafetyReadiness(
        cipher_registration_ready=cipher_ready,
        subcategory_completeness_status=sub_status,  # type: ignore[arg-type]
        chronology_completeness=chron_status,  # type: ignore[arg-type]
        safety_context_status=safety_status,  # type: ignore[arg-type]
        evidence_metadata_status=ev_status,  # type: ignore[arg-type]
        restricted_evidence_status=evidence_barrier.quarantine_status,
        citizen_or_reporter_confirmation="CONFIRMED" if citizen_confirmed else "PENDING",
        human_safeguarding_review_status=human_status,  # type: ignore[arg-type]
        official_reporting_package_ready=cipher_ready,
        case_memory_status="NO_CORPUS_AVAILABLE",
        missing_mandatory_fields=missing_mandatory,
        missing_conditional_fields=missing_conditional,
        missing_optional_fields=missing_optional,
        recommended_batch=recommended_batch,
        safety_context=safety_ctx,
        evidence_barrier=evidence_barrier,
    )
    return bp, readiness, official_pkg
