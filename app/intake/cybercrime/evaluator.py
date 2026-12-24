"""Deterministic evaluator for Cybercrime subcategory schemas, provenance, conflicts, transactions, and NCRP packages."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from app.intake.cybercrime.common_fields import NEVER_COLLECT_SECRET_KEYS
from app.intake.cybercrime.registry import get_cybercrime_blueprint
from app.intake.cybercrime.schema_types import (
    CompletionReadiness,
    ConditionRule,
    FieldConflict,
    FieldCorrectionRecord,
    FieldDefinition,
    FieldProvenanceEntry,
    FieldSource,
    FieldState,
    NCRPReportingPackage,
    SubcategoryBlueprint,
    TransactionRecord,
)

_UNKNOWN_VALUES = frozenset(
    {
        "unknown",
        "not known",
        "unavailable",
        "not available",
        "i don't know",
        "dont know",
        "n/a",
        "na",
        "none",
        "अज्ञात",
        "माहित नाही",
        "पता नहीं",
    }
)


def _is_populated(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, bool):
        return True
    if isinstance(value, (int, float)):
        return True
    if isinstance(value, list):
        return len(value) > 0
    if isinstance(value, str):
        s = value.strip()
        return bool(s) and s.lower() not in _UNKNOWN_VALUES
    return True


def _is_unknown_declared(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    return value.strip().lower() in _UNKNOWN_VALUES


def is_condition_active(
    rule: ConditionRule | None,
    *,
    fields: dict[str, Any],
    narrative: str,
    blueprint: SubcategoryBlueprint,
) -> bool:
    if rule is None:
        return False
    if rule.always_active:
        return True
    if rule.trigger_any_field_present:
        if any(_is_populated(fields.get(k)) for k in rule.trigger_any_field_present):
            return True
    if rule.trigger_field_equals:
        for fk, expected_vals in rule.trigger_field_equals.items():
            actual = str(fields.get(fk, "")).strip().lower()
            if actual in {v.strip().lower() for v in expected_vals}:
                return True
    if rule.trigger_keywords_in_narrative:
        low_narr = (narrative or "").lower()
        if any(kw.lower() in low_narr for kw in rule.trigger_keywords_in_narrative):
            return True
    if blueprint.is_financial and rule.expression and "financial" in rule.expression.lower():
        return True
    return False


def compute_financial_summary(transactions: list[TransactionRecord]) -> tuple[float, int, list[str]]:
    """Aggregate total reported loss and count from individual TransactionRecord entries.

    Never claims external bank settlement or beneficiary verification.
    """
    seen_refs: set[str] = set()
    warnings: list[str] = []
    total = 0.0
    for idx, tx in enumerate(transactions, 1):
        if tx.amount is not None:
            if tx.amount < 0:
                warnings.append(f"Transaction #{idx} has negative amount; ignored in total.")
            else:
                total += float(tx.amount)
        if tx.transaction_id_or_utr:
            norm_ref = tx.transaction_id_or_utr.strip().upper()
            if norm_ref in seen_refs:
                warnings.append(f"Duplicate transaction reference detected: {norm_ref}")
            else:
                seen_refs.add(norm_ref)
    return round(total, 2), len(transactions), warnings


def merge_field_with_provenance(
    provenance_map: dict[str, FieldProvenanceEntry],
    *,
    field_key: str,
    new_value: Any,
    source: FieldSource,
    confidence: float | None = None,
    evidence_ref: str | None = None,
    evidence_location: str | None = None,
    citizen_confirmed: bool = False,
    allow_overwrite_conflict: bool = False,
) -> FieldConflict | None:
    """Update field provenance entry without silently overwriting conflicting values."""
    if field_key in NEVER_COLLECT_SECRET_KEYS:
        return None

    now = datetime.now(timezone.utc).isoformat()
    existing = provenance_map.get(field_key)

    if _is_unknown_declared(new_value):
        if existing and _is_populated(existing.value):
            return None
        provenance_map[field_key] = FieldProvenanceEntry(
            field_key=field_key,
            value="UNKNOWN",
            normalized_value="UNKNOWN",
            source=source,
            state="UNKNOWN_DECLARED",
            confidence=confidence,
            evidence_ref=evidence_ref,
            evidence_location=evidence_location,
            updated_at=now,
            correction_history=existing.correction_history if existing else [],
        )
        return None

    if not _is_populated(new_value):
        return None

    norm_val = re.sub(r"\s+", " ", str(new_value).strip()) if isinstance(new_value, str) else new_value
    new_state: FieldState = (
        "CITIZEN_CONFIRMED"
        if (citizen_confirmed or source == "CITIZEN_PROVIDED")
        else ("EXTRACTED_UNCONFIRMED" if source in {"EVIDENCE_EXTRACTED", "AI_DERIVED"} else "CITIZEN_CONFIRMED")
    )

    if existing and _is_populated(existing.value):
        prev_norm = str(existing.normalized_value or existing.value).strip().lower()
        curr_norm = str(norm_val).strip().lower()
        if prev_norm != curr_norm:
            if not allow_overwrite_conflict and source == "EVIDENCE_EXTRACTED" and existing.source == "CITIZEN_PROVIDED":
                existing.state = "CONFLICT"
                existing.updated_at = now
                return FieldConflict(
                    field_key=field_key,
                    existing_value=existing.value,
                    existing_source=existing.source,
                    conflicting_value=new_value,
                    conflicting_source=source,
                    evidence_ref=evidence_ref,
                    reason=f"Extracted evidence value '{new_value}' differs from citizen-provided value '{existing.value}'.",
                )
            history = list(existing.correction_history)
            history.append(
                FieldCorrectionRecord(
                    previous_value=existing.value,
                    new_value=new_value,
                    previous_source=existing.source,
                    new_source=source,
                    reason="citizen_correction" if source == "CITIZEN_PROVIDED" else "evidence_update",
                    changed_at=now,
                )
            )
            provenance_map[field_key] = FieldProvenanceEntry(
                field_key=field_key,
                value=new_value,
                normalized_value=norm_val,
                source=source,
                state=new_state,
                confidence=confidence,
                evidence_ref=evidence_ref or existing.evidence_ref,
                evidence_location=evidence_location or existing.evidence_location,
                updated_at=now,
                correction_history=history,
            )
        return None

    provenance_map[field_key] = FieldProvenanceEntry(
        field_key=field_key,
        value=new_value,
        normalized_value=norm_val,
        source=source,
        state=new_state,
        confidence=confidence,
        evidence_ref=evidence_ref,
        evidence_location=evidence_location,
        updated_at=now,
    )
    return None


def evaluate_cybercrime_completion(
    *,
    subcategory_code: str | None,
    fields: dict[str, Any],
    provenance_map: dict[str, FieldProvenanceEntry] | None = None,
    transactions: list[TransactionRecord] | None = None,
    evidence_refs: list[str] | None = None,
    asked_fields: list[str] | None = None,
    conflicts: list[FieldConflict] | None = None,
) -> tuple[SubcategoryBlueprint, CompletionReadiness, NCRPReportingPackage]:
    """Deterministically evaluate active blueprint dependencies, 6 readiness metrics, and NCRP package."""
    bp = get_cybercrime_blueprint(subcategory_code)
    prov = provenance_map or {}
    tx_list = list(transactions or [])
    ev_list = list(evidence_refs or [])
    conflict_list = list(conflicts or [])
    narrative = str(fields.get("complaint_narrative") or "")

    total_loss, tx_count, tx_warnings = compute_financial_summary(tx_list)
    if tx_warnings:
        for w in tx_warnings:
            conflict_list.append(
                FieldConflict(
                    field_key="transactions",
                    existing_value=f"{tx_count} record(s)",
                    existing_source="EVIDENCE_EXTRACTED",
                    conflicting_value=w,
                    conflicting_source="EVIDENCE_EXTRACTED",
                    reason=w,
                )
            )

    missing_mandatory: list[str] = []
    missing_cond: list[str] = []
    missing_rec: list[str] = []
    activated_cond: list[str] = []
    unknown_declared: list[str] = []
    pending_confirm: list[str] = []

    req_total = 0
    req_satisfied = 0
    opt_total = 0
    opt_satisfied = 0

    for fd in bp.fields:
        key = fd.canonical_key
        if key == "transactions":
            val: Any = tx_list if tx_list else fields.get(key)
        elif key == "evidence_refs":
            val = ev_list if ev_list else fields.get(key)
        else:
            val = fields.get(key)

        entry = prov.get(key)
        if entry and entry.state == "CONFLICT" and not any(c.field_key == key for c in conflict_list):
            conflict_list.append(
                FieldConflict(
                    field_key=key,
                    existing_value=entry.value,
                    existing_source=entry.source,
                    conflicting_value=val,
                    conflicting_source="UNKNOWN",
                    evidence_ref=entry.evidence_ref,
                    reason="Unresolved conflict recorded in provenance ledger.",
                )
            )
        if entry and entry.state == "EXTRACTED_UNCONFIRMED" and fd.requires_citizen_confirmation:
            pending_confirm.append(key)

        is_unknown = _is_unknown_declared(val) or (entry is not None and entry.state == "UNKNOWN_DECLARED")
        populated = _is_populated(val)

        if is_unknown:
            unknown_declared.append(key)

        if fd.importance == "mandatory":
            req_total += 1
            if populated:
                req_satisfied += 1
            elif not is_unknown:
                missing_mandatory.append(key)
        elif fd.importance == "conditionally_mandatory":
            active = is_condition_active(fd.condition, fields=fields, narrative=narrative, blueprint=bp)
            if active:
                activated_cond.append(key)
                req_total += 1
                if populated:
                    req_satisfied += 1
                elif not is_unknown:
                    missing_cond.append(key)
        elif fd.importance == "recommended":
            opt_total += 1
            if populated:
                opt_satisfied += 1
            elif not is_unknown:
                missing_rec.append(key)
        elif fd.importance == "optional":
            opt_total += 1
            if populated:
                opt_satisfied += 1

    blockers: list[str] = []
    reasons: list[str] = []
    for mk in missing_mandatory:
        blockers.append(f"Missing mandatory field: {mk}")
    for ck in missing_cond:
        blockers.append(f"Missing conditionally required field: {ck}")
    if conflict_list:
        blockers.append(f"{len(conflict_list)} unresolved conflict(s) require citizen clarification.")

    internal_ready = len(missing_mandatory) == 0 and len(missing_cond) == 0
    sub_pct = round((req_satisfied / req_total) * 100.0, 1) if req_total > 0 else 100.0
    opt_pct = round((opt_satisfied / opt_total) * 100.0, 1) if opt_total > 0 else 100.0

    ev_status = "ATTACHED" if len(ev_list) >= 1 else "NONE"
    confirm_status = (
        "CONFIRMED"
        if internal_ready and not pending_confirm and not conflict_list
        else ("PARTIAL" if (req_satisfied > 0) else "PENDING")
    )

    # NCRP reporting package (honest manual submission)
    ncrp_populated: dict[str, Any] = {}
    ncrp_missing: list[str] = []
    for fd in bp.fields:
        if not fd.ncrp_relevant:
            continue
        k = fd.canonical_key
        v = tx_list if k == "transactions" else (ev_list if k == "evidence_refs" else fields.get(k))
        if _is_populated(v):
            ncrp_populated[fd.ncrp_field_ref or k] = (
                [t.model_dump() for t in v] if k == "transactions" else v
            )
        elif fd.importance in {"mandatory", "conditionally_mandatory"} and (
            fd.importance == "mandatory" or k in activated_cond
        ):
            ncrp_missing.append(fd.ncrp_field_ref or k)

    ncrp_ready = (
        "READY_FOR_MANUAL_SUBMISSION"
        if (len(ncrp_missing) == 0 and _is_populated(fields.get("complaint_narrative")))
        else ("PARTIAL" if len(ncrp_populated) >= 2 else "INCOMPLETE")
    )

    if internal_ready:
        reasons.append("All active mandatory and conditionally required fields are populated or honestly marked unknown.")
    else:
        reasons.append(f"Remaining required fields: {', '.join(missing_mandatory + missing_cond)}.")
    if bp.sensitive_by_default:
        reasons.append("Sensitive Cybercrime subcategory: human review & identity protection required.")
    if asked_fields:
        reasons.append(f"Previously asked fields tracked ({len(asked_fields)}) to prevent repeated questions.")

    readiness = CompletionReadiness(
        subcategory_code=bp.subcategory_code,
        schema_version=bp.schema_version,
        internal_registration_ready=internal_ready,
        subcategory_completeness_pct=sub_pct,
        evidence_availability=ev_status,  # type: ignore[arg-type]
        citizen_confirmation_status=confirm_status,  # type: ignore[arg-type]
        optional_investigation_pct=opt_pct,
        ncrp_reporting_readiness=ncrp_ready,  # type: ignore[arg-type]
        missing_mandatory=missing_mandatory,
        missing_conditional_mandatory=missing_cond,
        missing_recommended=missing_rec,
        activated_conditional_fields=activated_cond,
        unknown_declared_fields=unknown_declared,
        pending_confirmation_fields=pending_confirm,
        conflicts=conflict_list,
        blockers=blockers,
        readiness_reasons=reasons,
        total_reported_loss=total_loss,
        transaction_count=tx_count,
        is_externally_submitted_to_ncrp=False,
    )

    ncrp_pkg = NCRPReportingPackage(
        cipher_subcategory_code=bp.subcategory_code,
        ncrp_category_mapping=bp.ncrp_category_mapping,
        populated_ncrp_fields=ncrp_populated,
        missing_ncrp_fields=ncrp_missing,
        evidence_checklist=list(bp.recommended_evidence),
        attached_evidence_refs=ev_list,
        transactions=tx_list,
        total_reported_loss=total_loss,
    )
    return bp, readiness, ncrp_pkg


def select_batch_fields(
    blueprint: SubcategoryBlueprint,
    readiness: CompletionReadiness,
    *,
    asked_fields: set[str],
    max_batch_size: int = 5,
) -> list[FieldDefinition]:
    """Select a logical consolidated batch of unasked missing fields (never one at a time)."""
    fmap = blueprint.field_map()
    candidates: list[FieldDefinition] = []

    ordered_keys = (
        list(readiness.missing_mandatory)
        + list(readiness.missing_conditional_mandatory)
        + list(readiness.missing_recommended)
    )
    for k in ordered_keys:
        if k in asked_fields:
            continue
        fd = fmap.get(k)
        if fd is None:
            continue
        if fd.importance == "optional":
            continue
        if fd.canonical_key in {"complaint_narrative", "evidence_refs"}:
            continue
        candidates.append(fd)
        if len(candidates) >= max_batch_size:
            break
    return candidates
