"""Deterministic Online Fraud schema evaluator reusing CIPHER's shared Cybercrime provenance & condition logic."""

from __future__ import annotations

from typing import Any

from app.intake.cybercrime.evaluator import _is_populated, _is_unknown_declared, is_condition_active
from app.intake.cybercrime.schema_types import (
    FieldConflict,
    FieldProvenanceEntry,
    NCRPReportingPackage,
    SubcategoryBlueprint,
)
from app.intake.online_fraud.common_fields import detect_active_payment_modules
from app.intake.online_fraud.financial_engine import (
    calculate_financial_summary,
    get_financial_urgency_advisory,
)
from app.intake.online_fraud.models import (
    FinancialTransactionRecord,
    OnlineFraudReadiness,
)
from app.intake.online_fraud.registry import get_online_fraud_blueprint


def evaluate_online_fraud_completion(
    *,
    subcategory_code: str | None,
    fields: dict[str, Any],
    provenance_map: dict[str, FieldProvenanceEntry] | None = None,
    transactions: list[FinancialTransactionRecord] | None = None,
    evidence_refs: list[str] | None = None,
    asked_fields: list[str] | None = None,
    conflicts: list[FieldConflict] | None = None,
    language: str = "en",
) -> tuple[SubcategoryBlueprint, OnlineFraudReadiness, NCRPReportingPackage, list[FinancialTransactionRecord]]:
    """Deterministically evaluate active Online Fraud blueprint, exact financials, 7 readiness dims, and NCRP package."""
    bp = get_online_fraud_blueprint(subcategory_code)
    prov = provenance_map or {}
    ev_list = list(evidence_refs or [])
    conflict_list = list(conflicts or [])
    narrative = str(fields.get("complaint_narrative") or "")

    raw_loss = fields.get("citizen_stated_loss")
    stated_loss: float | None = None
    if raw_loss not in (None, "", "UNKNOWN"):
        try:
            stated_loss = float(str(raw_loss).replace(",", "").replace("₹", "").strip())
        except ValueError:
            stated_loss = None

    unique_txs, fin_summary = calculate_financial_summary(
        list(transactions or []),
        citizen_stated_loss=stated_loss,
    )
    if fin_summary.loss_discrepancy_detected:
        conflict_list.append(
            FieldConflict(
                field_key="citizen_stated_loss",
                existing_value=fin_summary.citizen_stated_loss,
                existing_source="CITIZEN_PROVIDED",
                conflicting_value=fin_summary.net_reported_loss,
                conflicting_source="EVIDENCE_EXTRACTED",
                reason=fin_summary.warnings[-1] if fin_summary.warnings else "Loss total mismatch.",
            )
        )

    money_lost_raw = fields.get("money_actually_lost")
    money_actually_lost = str(money_lost_raw).strip().lower() in {"true", "yes", "1"} or (
        money_lost_raw is True
    ) or (fin_summary.gross_completed_outflow > 0)

    active_modules = detect_active_payment_modules(fields, narrative, unique_txs)

    missing_mandatory: list[str] = []
    missing_cond: list[str] = []
    missing_rec: list[str] = []
    activated_cond: list[str] = []
    unknown_declared: list[str] = []
    req_total = 0
    req_satisfied = 0
    opt_total = 0
    opt_satisfied = 0

    for fd in bp.fields:
        key = fd.canonical_key
        if key == "transactions":
            val: Any = unique_txs if unique_txs else fields.get(key)
        elif key == "evidence_refs":
            val = ev_list if ev_list else fields.get(key)
        else:
            val = fields.get(key)

        entry = prov.get(key)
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
            # Never force transaction fields when citizen reports zero actual monetary loss
            if key in {"transactions", "citizen_stated_loss", "payment_method_used"} and money_lost_raw is False:
                continue
            active = is_condition_active(fd.condition, fields=fields, narrative=narrative, blueprint=bp)
            if key in {"transactions", "citizen_stated_loss", "payment_method_used"} and money_actually_lost:
                active = True
            if active:
                activated_cond.append(key)
                req_total += 1
                if populated:
                    req_satisfied += 1
                elif not is_unknown:
                    missing_cond.append(key)
        elif fd.importance in {"recommended", "optional"}:
            opt_total += 1
            if populated:
                opt_satisfied += 1
            elif fd.importance == "recommended" and not is_unknown:
                missing_rec.append(key)

    internal_ready = len(missing_mandatory) == 0 and len(missing_cond) == 0
    sub_pct = round((req_satisfied / req_total) * 100.0, 1) if req_total > 0 else 100.0
    opt_pct = round((opt_satisfied / opt_total) * 100.0, 1) if opt_total > 0 else 100.0

    # Financial transaction completeness dimension
    if not money_actually_lost and len(unique_txs) == 0:
        tx_comp = "NOT_APPLICABLE_NO_LOSS"
    elif len(unique_txs) > 0 and all(t.utr_rrn_arn or t.transaction_id for t in unique_txs):
        tx_comp = "COMPLETE"
    elif len(unique_txs) > 0:
        tx_comp = "PARTIAL"
    else:
        tx_comp = "INCOMPLETE"

    # NCRP reporting package (honest manual submission + 200-char narrative check)
    ncrp_len = len(narrative.strip())
    ncrp_meets_200 = ncrp_len >= 200
    ncrp_populated: dict[str, Any] = {}
    ncrp_missing: list[str] = []
    for fd in bp.fields:
        if not fd.ncrp_relevant:
            continue
        k = fd.canonical_key
        v = unique_txs if k == "transactions" else (ev_list if k == "evidence_refs" else fields.get(k))
        if _is_populated(v):
            ncrp_populated[fd.ncrp_field_ref or k] = (
                [t.model_dump() for t in v] if k == "transactions" else v
            )
        elif fd.importance == "mandatory" or (fd.importance == "conditionally_mandatory" and k in activated_cond):
            ncrp_missing.append(fd.ncrp_field_ref or k)
    if not ncrp_meets_200:
        ncrp_missing.append("additional_information_min_200_chars")

    ncrp_ready = (
        "READY_FOR_MANUAL_SUBMISSION"
        if (len(ncrp_missing) == 0 and ncrp_meets_200)
        else ("PARTIAL" if len(ncrp_populated) >= 2 else "INCOMPLETE")
    )

    blockers: list[str] = []
    for mk in missing_mandatory:
        blockers.append(f"Missing mandatory field: {mk}")
    for ck in missing_cond:
        blockers.append(f"Missing conditionally required field: {ck}")
    if conflict_list:
        blockers.append(f"{len(conflict_list)} conflict(s) require citizen clarification.")

    reasons: list[str] = []
    if internal_ready:
        reasons.append("All active mandatory and conditionally required fields are satisfied or honestly marked unknown.")
    else:
        reasons.append(f"Remaining required fields: {', '.join(missing_mandatory + missing_cond)}.")
    if not money_actually_lost:
        reasons.append("Attempted fraud / zero financial loss — transaction references not forced.")
    if not ncrp_meets_200:
        reasons.append(f"NCRP external portal currently requests >=200-char narrative (current: {ncrp_len} chars).")

    readiness = OnlineFraudReadiness(
        subcategory_code=bp.subcategory_code,
        schema_version=bp.schema_version,
        internal_registration_ready=internal_ready,
        subcategory_completeness_pct=sub_pct,
        financial_transaction_completeness=tx_comp,  # type: ignore[arg-type]
        evidence_availability="ATTACHED" if len(ev_list) >= 1 else "NONE",
        citizen_confirmation_status=(
            "CONFIRMED" if (internal_ready and not conflict_list) else ("PARTIAL" if req_satisfied > 0 else "PENDING")
        ),
        optional_investigation_pct=opt_pct,
        ncrp_reporting_readiness=ncrp_ready,  # type: ignore[arg-type]
        ncrp_narrative_length_chars=ncrp_len,
        ncrp_narrative_meets_200_chars=ncrp_meets_200,
        urgency_advisory=get_financial_urgency_advisory(
            money_actually_lost=money_actually_lost,
            language=language,
        ),
        missing_mandatory=missing_mandatory,
        missing_conditional_mandatory=missing_cond,
        missing_recommended=missing_rec,
        activated_conditional_fields=activated_cond,
        activated_payment_modules=active_modules,
        unknown_declared_fields=unknown_declared,
        conflicts=conflict_list,
        blockers=blockers,
        readiness_reasons=reasons,
        financial_summary=fin_summary,
        is_externally_submitted_to_ncrp=False,
    )

    ncrp_pkg = NCRPReportingPackage(
        cipher_subcategory_code=bp.subcategory_code,
        ncrp_category_mapping=bp.ncrp_category_mapping,
        populated_ncrp_fields=ncrp_populated,
        missing_ncrp_fields=ncrp_missing,
        evidence_checklist=list(bp.recommended_evidence),
        attached_evidence_refs=ev_list,
        total_reported_loss=fin_summary.net_reported_loss,
        disclaimer=(
            "Prepared from citizen-supplied and evidence-extracted records for manual submission "
            "at https://cybercrime.gov.in/. CIPHER has NOT submitted this complaint to NCRP, "
            "verified bank settlement, or frozen funds."
        ),
    )
    return bp, readiness, ncrp_pkg, unique_txs
