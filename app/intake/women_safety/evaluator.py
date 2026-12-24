"""Deterministic Women Safety completion evaluator & separate NCRP reporting package builder.

Reuses shared condition evaluation from `app.intake.cybercrime.evaluator` with zero duplicate engine.
"""

from __future__ import annotations

from typing import Any

from app.intake.cybercrime.evaluator import _is_populated, is_condition_active
from app.intake.cybercrime.schema_types import SubcategoryBlueprint
from app.intake.women_safety.models import (
    SafeContactPreference,
    WomenSafetyChronologyEntry,
    WomenSafetyNCRPPackage,
    WomenSafetyReadiness,
)
from app.intake.women_safety.registry import (
    WOMEN_SAFETY_NCRP_MAPPINGS,
    get_women_safety_blueprint,
)
from app.intake.women_safety.safety_engine import (
    assess_child_safety_boundary,
    assess_safety_context,
    evaluate_restricted_evidence_boundary,
)


def build_women_safety_ncrp_package(
    *,
    bp: SubcategoryBlueprint,
    fields: dict[str, Any],
    safe_evidence_refs: list[str],
    restricted_evidence_count: int,
    cipher_grievance_id: str | None = None,
) -> WomenSafetyNCRPPackage:
    mapping = WOMEN_SAFETY_NCRP_MAPPINGS.get(bp.subcategory_code, {})
    populated: dict[str, Any] = {}
    missing: list[str] = []
    for fd in bp.fields:
        if not fd.ncrp_relevant:
            continue
        val = fields.get(fd.canonical_key)
        if _is_populated(val):
            populated[fd.ncrp_field_ref or fd.canonical_key] = val
        elif fd.importance == "mandatory":
            missing.append(fd.ncrp_field_ref or fd.canonical_key)

    return WomenSafetyNCRPPackage(
        cipher_grievance_id=cipher_grievance_id,
        cipher_subcategory_code=bp.subcategory_code,
        ncrp_category_mapping=mapping.get("ncrp_category", bp.ncrp_category_mapping),
        ncrp_route=mapping.get("ncrp_route", "WOMEN_CHILDREN_REPORT_AND_TRACK"),
        anonymous_route_eligible=bool(mapping.get("anonymous_eligible", False)),
        populated_ncrp_fields=populated,
        missing_ncrp_fields=missing,
        safe_evidence_refs=list(safe_evidence_refs),
        restricted_evidence_count=restricted_evidence_count,
    )


def evaluate_women_safety_completion(
    *,
    subcategory_code: str | None,
    fields: dict[str, Any] | None = None,
    chronology: list[WomenSafetyChronologyEntry] | None = None,
    digital_identities: list[dict[str, Any]] | None = None,
    evidence_refs: list[str] | None = None,
    evidence_metadata: list[dict[str, Any]] | None = None,
    safe_contact: SafeContactPreference | None = None,
    asked_fields: list[str] | None = None,
    language: str = "en",
) -> tuple[SubcategoryBlueprint, WomenSafetyReadiness, WomenSafetyNCRPPackage]:
    bp = get_women_safety_blueprint(subcategory_code)
    data = dict(fields or {})
    refs = list(evidence_refs or [])
    sc_pref = safe_contact or SafeContactPreference(
        preferred_channel=data.get("safe_contact_channel", "web_portal")
        if data.get("safe_contact_channel") in {"web_portal", "telegram", "email", "phone_callback", "none_in_person_only"}
        else "web_portal",
        current_channel_safe=data.get("current_channel_safe", "UNKNOWN")
        if data.get("current_channel_safe") in {"SAFE", "RESTRICTED", "UNSAFE_DO_NOT_CONTACT", "UNKNOWN"}
        else "UNKNOWN",
    )

    # 1. Safety-first & safeguarding boundaries
    child_flag = assess_child_safety_boundary(data)
    safety_ctx = assess_safety_context(subcategory_code=bp.subcategory_code, fields=data, language=language)
    restricted_ev = evaluate_restricted_evidence_boundary(
        subcategory_code=bp.subcategory_code,
        fields=data,
        evidence_metadata=evidence_metadata,
        child_referral=child_flag,
    )

    # Inject synthetic condition trigger so conditional safety-context fields activate cleanly
    eval_data = dict(data)
    eval_data["safety_context_triggered"] = safety_ctx.activated

    missing_mandatory: list[str] = []
    missing_cond_mandatory: list[str] = []
    missing_recommended: list[str] = []
    activated_cond: list[str] = []
    unknown_declared: list[str] = []

    req_total = 0
    req_filled = 0
    narrative_text = str(data.get("incident_narrative") or "")
    for fd in bp.fields:
        active = True
        if fd.condition is not None:
            active = is_condition_active(
                fd.condition,
                fields=eval_data,
                narrative=narrative_text,
                blueprint=bp,
            )
            if active:
                activated_cond.append(fd.canonical_key)
        if not active:
            continue

        val = data.get(fd.canonical_key)
        is_unknown = str(val or "").strip().lower() in {"unknown", "unsure", "prefer_not_to_say", "not_applicable"}
        populated = _is_populated(val)

        if is_unknown:
            unknown_declared.append(fd.canonical_key)

        if fd.importance == "mandatory":
            req_total += 1
            if populated or is_unknown:
                req_filled += 1
            else:
                missing_mandatory.append(fd.canonical_key)
        elif fd.importance == "conditionally_mandatory":
            req_total += 1
            if populated or is_unknown:
                req_filled += 1
            else:
                missing_cond_mandatory.append(fd.canonical_key)
        elif fd.importance == "recommended" and not populated:
            missing_recommended.append(fd.canonical_key)

    completeness_pct = round((req_filled / req_total) * 100.0, 1) if req_total > 0 else 100.0

    # Registration requires only factual narrative (suspect ID / intimate media / exact date NEVER block)
    narrative_ok = _is_populated(data.get("incident_narrative")) and len(str(data.get("incident_narrative") or "").strip()) >= 15
    internal_ready = narrative_ok

    # Chronology readiness
    if chronology and len(chronology) >= 2:
        chrono_status = "SUFFICIENT"
    elif (chronology and len(chronology) == 1) or (_is_populated(data.get("incident_date_approx")) and _is_populated(data.get("incident_recurrence"))):
        chrono_status = "SUFFICIENT"
    elif _is_populated(data.get("incident_date_approx")) or _is_populated(data.get("incident_recurrence")):
        chrono_status = "PARTIAL"
    else:
        chrono_status = "NONE"

    # Digital identity readiness (suspect optional; N/A for purely offline)
    if digital_identities or _is_populated(data.get("suspect_identifiers")):
        dig_status = "AVAILABLE"
    elif bp.subcategory_code in {"ACID_ATTACKS", "PHYSICAL_ASSAULT", "SEXUAL_ASSAULT", "DOMESTIC_VIOLENCE"}:
        dig_status = "NOT_APPLICABLE"
    elif _is_populated(data.get("platforms_involved")) or _is_populated(data.get("platforms_and_urls")):
        dig_status = "PARTIAL"
    else:
        dig_status = "NONE"

    # Evidence readiness (never requires intimate media!)
    safe_refs = [r for r in refs if r not in set(restricted_ev.quarantined_attachment_refs)]
    if restricted_ev.quarantined_attachment_refs:
        ev_status = "RESTRICTED_METADATA_ONLY"
        restricted_handling = "QUARANTINED_RESTRICTED"
    elif restricted_ev.intimate_media_involved:
        ev_status = "RESTRICTED_METADATA_ONLY" if safe_refs else "NONE"
        restricted_handling = "METADATA_ONLY_SAFE"
    elif safe_refs:
        ev_status = "ATTACHED"
        restricted_handling = "NOT_REQUIRED"
    else:
        ev_status = "NONE"
        restricted_handling = "NOT_REQUIRED"

    safety_status = (
        "EMERGENCY_PATHWAY_ACTIVE"
        if safety_ctx.emergency_pathway_triggered
        else ("ASSESSED" if safety_ctx.activated else "NOT_ACTIVATED")
    )
    confirm_status = "CONFIRMED" if data.get("citizen_confirmed") is True else "PENDING"

    ncrp_pkg = build_women_safety_ncrp_package(
        bp=bp,
        fields=data,
        safe_evidence_refs=safe_refs,
        restricted_evidence_count=len(restricted_ev.quarantined_attachment_refs),
    )
    if narrative_ok and not ncrp_pkg.missing_ncrp_fields:
        ncrp_readiness = "READY_FOR_MANUAL_SUBMISSION"
    elif narrative_ok:
        ncrp_readiness = "PARTIAL"
    else:
        ncrp_readiness = "INCOMPLETE"

    blockers: list[str] = []
    if not narrative_ok:
        blockers.append("A brief factual incident description (at least 15 characters) is needed to register the grievance.")
    if child_flag.referral_required:
        blockers.append("Child Safety safeguarding boundary triggered: route safely to CHILD_SAFETY with human oversight.")

    reasons: list[str] = []
    if safety_ctx.emergency_pathway_triggered:
        reasons.append("Immediate safety-first emergency guidance (112 / 181) surfaced.")
    if restricted_ev.intimate_media_involved:
        reasons.append("Intimate/explicit media uploads are NOT required and are isolated from normal AI/OCR/preview.")
    if not data.get("suspect_identifiers"):
        reasons.append("Suspect identity is optional; unknown suspect does not block registration.")

    readiness = WomenSafetyReadiness(
        subcategory_code=bp.subcategory_code,
        internal_registration_ready=internal_ready,
        subcategory_completeness_pct=completeness_pct,
        chronology_completeness=chrono_status,  # type: ignore[arg-type]
        digital_identity_availability=dig_status,  # type: ignore[arg-type]
        evidence_availability=ev_status,  # type: ignore[arg-type]
        safety_context_status=safety_status,  # type: ignore[arg-type]
        citizen_confirmation_status=confirm_status,  # type: ignore[arg-type]
        restricted_evidence_handling=restricted_handling,  # type: ignore[arg-type]
        ncrp_reporting_readiness=ncrp_readiness,  # type: ignore[arg-type]
        missing_mandatory=missing_mandatory,
        missing_conditional_mandatory=missing_cond_mandatory,
        missing_recommended=missing_recommended,
        activated_conditional_fields=activated_cond,
        unknown_declared_fields=unknown_declared,
        blockers=blockers,
        readiness_reasons=reasons,
        safety_context=safety_ctx,
        safe_contact=sc_pref,
        restricted_evidence=restricted_ev,
        child_safety_referral=child_flag,
        linked_online_fraud_activated=safety_ctx.financial_extortion_linked,
        is_externally_submitted_to_ncrp=False,
    )
    return bp, readiness, ncrp_pkg
