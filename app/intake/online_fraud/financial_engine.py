"""CIPHER Online Fraud Financial Engine: deduplication, exact loss accounting, and NCRP validation."""

from __future__ import annotations

import re

from app.intake.online_fraud.models import (
    FinancialCalculationSummary,
    FinancialTransactionRecord,
)

_URGENCY_GUIDANCE: dict[str, str] = {
    "en": (
        "Urgent financial-fraud safety step: Contact your bank or payment provider immediately "
        "through its official helpline/app, and report financial cyber fraud on National Helpline "
        "1930 or at https://cybercrime.gov.in/. Note: CIPHER records your grievance for review "
        "and cannot guarantee fund recovery or directly freeze bank accounts."
    ),
    "hi": (
        "तत्काल वित्तीय-धोखाधड़ी सुरक्षा सूचना: कृपया तुरंत अपने बैंक या पेमेंट ऐप के आधिकारिक नंबर पर संपर्क करें "
        "और राष्ट्रीय हेल्पलाइन 1930 या https://cybercrime.gov.in/ पर रिपोर्ट दर्ज करें। "
        "नोट: CIPHER समीक्षा के लिए शिकायत दर्ज करता है; यह धन वापसी या खाता फ्रीज़ करने की गारंटी नहीं देता।"
    ),
    "mr": (
        "तातडीची आर्थिक फसवणूक सुरक्षा सूचना: कृपया लगेच तुमच्या बँकेशी किंवा पेमेंट अ‍ॅपच्या अधिकृत हेल्पलाइनवर संपर्क साधा "
        "आणि राष्ट्रीय हेल्पलाइन 1930 किंवा https://cybercrime.gov.in/ वर तक्रार नोंदवा. "
        "टीप: CIPHER तपासणीसाठी तक्रार नोंदवते; रक्कम परत मिळण्याची किंवा खाते गोठवण्याची हमी देऊ शकत नाही."
    ),
}


def get_financial_urgency_advisory(
    *,
    money_actually_lost: bool | None,
    language: str = "en",
) -> str | None:
    if not money_actually_lost:
        return None
    low = (language or "en").strip().lower()
    if low.startswith("hi") or "hindi" in low:
        return _URGENCY_GUIDANCE["hi"]
    if low.startswith("mr") or "marathi" in low:
        return _URGENCY_GUIDANCE["mr"]
    return _URGENCY_GUIDANCE["en"]


def validate_ncrp_reference_format(tx: FinancialTransactionRecord) -> str:
    """Validate UTR/RRN/ARN format separately WITHOUT modifying the raw stored identifier."""
    if tx.payment_rail == "CRYPTO":
        return "NOT_APPLICABLE"
    ref = (tx.utr_rrn_arn or tx.transaction_id or "").strip()
    if not ref:
        return "MISSING"
    digits_only = re.sub(r"\s+", "", ref)
    if tx.payment_rail == "UPI" and (len(digits_only) < 12 or not digits_only.isalnum()):
        return "INCOMPLETE_LENGTH"
    if len(digits_only) < 6:
        return "INCOMPLETE_LENGTH"
    return "VALID"


def deduplicate_transactions(
    transactions: list[FinancialTransactionRecord],
) -> tuple[list[FinancialTransactionRecord], int, list[str]]:
    """Deduplicate identical transaction observations appearing across multiple screenshots/statements.

    NEVER merges two records solely because their amounts and timestamps are similar —
    requires matching non-empty raw transaction reference (UTR/RRN/TxID) + direction + amount.
    """
    unique: list[FinancialTransactionRecord] = []
    by_ref_key: dict[tuple[str, str, float, str], FinancialTransactionRecord] = {}
    duplicates_removed = 0
    notes: list[str] = []

    for tx in transactions:
        raw_ref = (tx.utr_rrn_arn or tx.transaction_id or "").strip().upper()
        tx_copy = tx.model_copy(deep=True)
        tx_copy.ncrp_reference_format_status = validate_ncrp_reference_format(tx_copy)  # type: ignore[assignment]

        if not raw_ref:
            unique.append(tx_copy)
            continue

        dedup_key = (raw_ref, tx_copy.direction, round(float(tx_copy.amount), 2), tx_copy.currency.upper())
        if dedup_key in by_ref_key:
            existing = by_ref_key[dedup_key]
            duplicates_removed += 1
            merged_refs = sorted(set(existing.evidence_refs + tx_copy.evidence_refs))
            existing.evidence_refs = merged_refs
            notes.append(
                f"Deduplicated repeated observation of {tx_copy.direction} {tx_copy.currency} "
                f"{tx_copy.amount} ref={raw_ref} across evidence {merged_refs}."
            )
            if existing.transaction_time and tx_copy.transaction_time and existing.transaction_time != tx_copy.transaction_time:
                notes.append(
                    f"Timestamp discrepancy noted on ref={raw_ref}: "
                    f"'{existing.transaction_time}' vs '{tx_copy.transaction_time}'."
                )
        else:
            by_ref_key[dedup_key] = tx_copy
            unique.append(tx_copy)

    return unique, duplicates_removed, notes


def calculate_financial_summary(
    transactions: list[FinancialTransactionRecord],
    *,
    citizen_stated_loss: float | None = None,
    currency: str = "INR",
) -> tuple[list[FinancialTransactionRecord], FinancialCalculationSummary]:
    """Compute exact separated financial totals; never silently overwrite citizen_stated_loss."""
    unique, dup_count, dedup_notes = deduplicate_transactions(transactions)
    warnings: list[str] = []

    gross_unauth = 0.0
    induced = 0.0
    gross_outflow = 0.0
    attempted = 0.0
    failed = 0.0
    pending = 0.0
    refunds = 0.0
    reversals = 0.0
    documented_rec = 0.0
    unverified_rec = 0.0

    for tx in unique:
        amt = float(tx.amount or 0.0)
        if tx.ncrp_reference_format_status == "INCOMPLETE_LENGTH":
            warnings.append(
                f"Transaction {tx.tx_record_id} has incomplete reference format "
                f"('{tx.utr_rrn_arn or tx.transaction_id}'); preserved verbatim for review."
            )

        if tx.direction == "payment_request" or tx.authorization_basis == "uncompleted_request":
            attempted += amt
            continue
        if tx.direction == "attempted_transfer" or tx.status == "failed":
            if tx.status == "failed":
                failed += amt
            else:
                attempted += amt
            continue
        if tx.status == "pending":
            pending += amt
            continue

        if tx.direction == "refund" or tx.status == "refunded":
            refunds += amt
            if tx.confirmation_status == "CONFIRMED" or tx.evidence_refs:
                documented_rec += amt
            else:
                unverified_rec += amt
            continue

        if tx.direction == "reversal" or tx.status == "reversed":
            reversals += amt
            if tx.confirmation_status == "CONFIRMED" or tx.evidence_refs:
                documented_rec += amt
            else:
                unverified_rec += amt
            continue

        if tx.direction == "debit" and tx.status in {"successful", "unknown"}:
            gross_outflow += amt
            if tx.authorization_basis == "unauthorized_debit":
                gross_unauth += amt
            elif tx.authorization_basis == "induced_voluntary_payment":
                induced += amt

    # Only subtract documented/confirmed recoveries from net reported loss
    net_loss = max(0.0, round(gross_outflow - documented_rec, 2))
    discrepancy = False
    delta = 0.0
    if citizen_stated_loss is not None:
        delta = round(float(citizen_stated_loss) - net_loss, 2)
        if abs(delta) >= 1.0 and len(unique) > 0:
            discrepancy = True
            warnings.append(
                f"Citizen-stated loss ({currency} {citizen_stated_loss:.2f}) differs from "
                f"net calculated loss ({currency} {net_loss:.2f}) by {currency} {delta:+.2f}. "
                "Both values preserved; citizen clarification required."
            )

    summary = FinancialCalculationSummary(
        currency=currency,
        total_raw_records=len(transactions),
        unique_transactions_count=len(unique),
        deduplicated_duplicates_count=dup_count,
        gross_unauthorized_debits=round(gross_unauth, 2),
        induced_payments=round(induced, 2),
        gross_completed_outflow=round(gross_outflow, 2),
        attempted_not_completed=round(attempted, 2),
        failed_amounts=round(failed, 2),
        pending_amounts=round(pending, 2),
        refunds_total=round(refunds, 2),
        reversals_total=round(reversals, 2),
        documented_recoveries=round(documented_rec, 2),
        unverified_claimed_recoveries=round(unverified_rec, 2),
        net_reported_loss=net_loss,
        citizen_stated_loss=float(citizen_stated_loss) if citizen_stated_loss is not None else None,
        loss_discrepancy_detected=discrepancy,
        loss_discrepancy_delta=delta,
        warnings=warnings,
        deduplication_notes=dedup_notes,
    )
    return unique, summary
