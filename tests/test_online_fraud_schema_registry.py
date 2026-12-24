"""Comprehensive tests for CIPHER's 15-subcategory Online Fraud Schema Registry,
financial calculation correctness (13 scenarios), NCRP 200-char readiness separation,
and 135-combination (15 subcategories x 3 channels x 3 languages) matrix.
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.intake.online_fraud.evaluator import evaluate_online_fraud_completion
from app.intake.online_fraud.financial_engine import calculate_financial_summary
from app.intake.online_fraud.models import (
    ONLINE_FRAUD_SCHEMA_VERSION,
    FinancialTransactionRecord,
)
from app.intake.online_fraud.registry import (
    EXACT_ONLINE_FRAUD_CODES,
    ONLINE_FRAUD_SCHEMA_REGISTRY,
    get_online_fraud_blueprint,
)
from app.intake.online_fraud.router import router as online_fraud_router

EXPECTED_15_DB_CODES = (
    "BUSINESS_EMAIL_COMPROMISE",
    "CREDIT_CARD_FRAUD",
    "CRYPTOCURRENCY_INVESTMENT_SCAMS",
    "DEBIT_CARD_FRAUD",
    "E_WALLET_FRAUD",
    "FAKE_JOB_AND_EMPLOYMENT_SCAMS",
    "FRAUD_CALLS_AND_VISHING",
    "INTERNET_BANKING_FRAUD",
    "INVESTMENT_AND_TRADING_SCAMS",
    "MATRIMONIAL_AND_RELATIONSHIP_BASED_FINANCIAL_SCAMS",
    "ONLINE_SHOPPING_FRAUD",
    "OTHER_SUPPORTED_FINANCIAL_DECEPTION",
    "PHISHING_BASED_FINANCIAL_FRAUD",
    "SIM_SWAP_RELATED_FINANCIAL_FRAUD",
    "UPI_FRAUD",
)

CHANNELS = ("web_portal", "telegram", "gmail")
LANGUAGES = ("English", "Hindi", "Marathi")


def test_registry_matches_exact_15_db_subcategories_with_independent_fields():
    assert EXACT_ONLINE_FRAUD_CODES == EXPECTED_15_DB_CODES
    assert len(ONLINE_FRAUD_SCHEMA_REGISTRY) == 15

    seen_specific = set()
    for code, bp in ONLINE_FRAUD_SCHEMA_REGISTRY.items():
        assert bp.subcategory_code == code
        assert bp.primary_domain == "ONLINE_FRAUD"
        assert bp.schema_version == ONLINE_FRAUD_SCHEMA_VERSION
        assert len(bp.recommended_evidence) >= 2
        for f in bp.fields:
            assert "?" not in f.semantic_description
            assert f.field_id.startswith("of.")
        spec_keys = frozenset(f.canonical_key for f in bp.fields if not f.field_id.startswith("of.common."))
        assert len(spec_keys) >= 4
        seen_specific.add(spec_keys)
    assert len(seen_specific) == 15


def test_financial_correctness_13_scenarios():
    # 1. Duplicate tx across two screenshots -> deduplicated preserving both evidence refs
    _, s_dup = calculate_financial_summary([
        FinancialTransactionRecord(direction="debit", payment_rail="UPI", amount=2450, status="successful", utr_rrn_arn="435012345678", evidence_refs=["shot1.png"]),
        FinancialTransactionRecord(direction="debit", payment_rail="UPI", amount=2450, status="successful", utr_rrn_arn="435012345678", evidence_refs=["shot2.png"]),
    ])
    assert s_dup.unique_transactions_count == 1
    assert s_dup.deduplicated_duplicates_count == 1
    assert s_dup.net_reported_loss == 2450.0

    # 2. Two genuinely distinct payments with identical amount & date/time -> NOT merged
    _, s_dist = calculate_financial_summary([
        FinancialTransactionRecord(direction="debit", payment_rail="UPI", amount=1000, status="successful", transaction_date="2026-12-19", transaction_time="10:00", utr_rrn_arn="111111111111"),
        FinancialTransactionRecord(direction="debit", payment_rail="UPI", amount=1000, status="successful", transaction_date="2026-12-19", transaction_time="10:00", utr_rrn_arn="222222222222"),
    ])
    assert s_dist.unique_transactions_count == 2
    assert s_dist.net_reported_loss == 2000.0

    # 3. Successful + failed -> failed excluded from net loss
    _, s_fail = calculate_financial_summary([
        FinancialTransactionRecord(direction="debit", payment_rail="UPI", amount=1800, status="successful", authorization_basis="unauthorized_debit", utr_rrn_arn="333333333333"),
        FinancialTransactionRecord(direction="attempted_transfer", payment_rail="UPI", amount=5000, status="failed", authorization_basis="failed_attempt", utr_rrn_arn="444444444444"),
    ])
    assert s_fail.gross_unauthorized_debits == 1800.0
    assert s_fail.failed_amounts == 5000.0
    assert s_fail.net_reported_loss == 1800.0

    # 4. Successful payment later reversed (documented) -> subtracted
    _, s_rev = calculate_financial_summary([
        FinancialTransactionRecord(direction="debit", payment_rail="IMPS", amount=4000, status="successful", utr_rrn_arn="555555555555"),
        FinancialTransactionRecord(direction="reversal", payment_rail="IMPS", amount=4000, status="reversed", utr_rrn_arn="666666666666", confirmation_status="CONFIRMED"),
    ])
    assert s_rev.reversals_total == 4000.0
    assert s_rev.net_reported_loss == 0.0

    # 5. Multiple partial refunds -> exact net loss
    _, s_ref = calculate_financial_summary([
        FinancialTransactionRecord(direction="debit", payment_rail="CREDIT_CARD", amount=10000, status="successful", utr_rrn_arn="777777777777"),
        FinancialTransactionRecord(direction="refund", payment_rail="CREDIT_CARD", amount=1500, status="refunded", evidence_refs=["stmt.pdf"]),
        FinancialTransactionRecord(direction="refund", payment_rail="CREDIT_CARD", amount=2000, status="refunded", confirmation_status="CONFIRMED"),
    ])
    assert s_ref.refunds_total == 3500.0
    assert s_ref.net_reported_loss == 6500.0

    # 6. Citizen-stated loss mismatch -> discrepancy flagged, both preserved
    _, s_mis = calculate_financial_summary(
        [FinancialTransactionRecord(direction="debit", payment_rail="UPI", amount=2000, status="successful", utr_rrn_arn="888888888888")],
        citizen_stated_loss=3500.0,
    )
    assert s_mis.loss_discrepancy_detected is True
    assert s_mis.citizen_stated_loss == 3500.0
    assert s_mis.net_reported_loss == 2000.0
    assert s_mis.loss_discrepancy_delta == 1500.0

    # 7. Incomplete UTR preserved verbatim & flagged separately
    txs_inc, s_inc = calculate_financial_summary([
        FinancialTransactionRecord(direction="debit", payment_rail="UPI", amount=500, status="successful", utr_rrn_arn="12345"),
    ])
    assert txs_inc[0].utr_rrn_arn == "12345"
    assert txs_inc[0].ncrp_reference_format_status == "INCOMPLETE_LENGTH"
    assert any("incomplete reference format" in w for w in s_inc.warnings)

    # 8. Timestamp discrepancy across duplicate screenshot refs noted
    _, s_ts = calculate_financial_summary([
        FinancialTransactionRecord(direction="debit", payment_rail="UPI", amount=750, status="successful", utr_rrn_arn="999999999999", transaction_time="10:05"),
        FinancialTransactionRecord(direction="debit", payment_rail="UPI", amount=750, status="successful", utr_rrn_arn="999999999999", transaction_time="10:09"),
    ])
    assert any("Timestamp discrepancy" in n for n in s_ts.deduplication_notes)

    # 9. Collect request vs outgoing debit
    _, s_col = calculate_financial_summary([
        FinancialTransactionRecord(direction="payment_request", payment_rail="UPI", amount=9999, authorization_basis="uncompleted_request"),
    ])
    assert s_col.attempted_not_completed == 9999.0
    assert s_col.net_reported_loss == 0.0

    # 10. Zero-loss attempted fraud -> NOT_APPLICABLE_NO_LOSS, tx fields not forced
    _, r_zero, _, _ = evaluate_online_fraud_completion(
        subcategory_code="FRAUD_CALLS_AND_VISHING",
        fields={
            "complaint_narrative": "Caller pretended to be bank KYC officer and asked for details, but I hung up without paying.",
            "incident_date": "2026-12-19",
            "money_actually_lost": False,
            "caller_claimed_organization": "Demo Bank",
            "stated_reason_for_call": "KYC expiry",
        },
    )
    assert r_zero.financial_transaction_completeness == "NOT_APPLICABLE_NO_LOSS"
    assert "transactions" not in r_zero.missing_conditional_mandatory
    assert r_zero.internal_registration_ready is True
    assert r_zero.urgency_advisory is None

    # 11. Multi-instalment job/investment scam
    _, s_inst = calculate_financial_summary([
        FinancialTransactionRecord(direction="debit", payment_rail="UPI", amount=1000, status="successful", authorization_basis="induced_voluntary_payment", utr_rrn_arn="100000000001"),
        FinancialTransactionRecord(direction="debit", payment_rail="IMPS", amount=5000, status="successful", authorization_basis="induced_voluntary_payment", utr_rrn_arn="100000000002"),
        FinancialTransactionRecord(direction="debit", payment_rail="NEFT", amount=15000, status="successful", authorization_basis="induced_voluntary_payment", utr_rrn_arn="100000000003"),
    ])
    assert s_inst.induced_payments == 21000.0
    assert s_inst.net_reported_loss == 21000.0

    # 12. Unverified recovery claim is NOT subtracted from net reported loss
    _, s_unver = calculate_financial_summary([
        FinancialTransactionRecord(direction="debit", payment_rail="UPI", amount=3000, status="successful", utr_rrn_arn="200000000001"),
        FinancialTransactionRecord(direction="refund", payment_rail="UPI", amount=1000, status="refunded", confirmation_status="UNCONFIRMED"),
    ])
    assert s_unver.unverified_claimed_recoveries == 1000.0
    assert s_unver.net_reported_loss == 3000.0

    # 13. Urgency advisory fires immediately when money_actually_lost=True
    _, r_urg, ncrp_urg, _ = evaluate_online_fraud_completion(
        subcategory_code="UPI_FRAUD",
        fields={"complaint_narrative": "Short loss report.", "incident_date": "2026-12-19", "money_actually_lost": True},
        language="Marathi",
    )
    assert r_urg.urgency_advisory is not None and "1930" in r_urg.urgency_advisory
    assert r_urg.ncrp_narrative_meets_200_chars is False
    assert ncrp_urg.submission_status == "NOT_SUBMITTED_MANUAL_CITIZEN_ACTION_REQUIRED"


@pytest.mark.parametrize("code", EXPECTED_15_DB_CODES)
@pytest.mark.parametrize("channel", CHANNELS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_135_combination_online_fraud_matrix(code: str, channel: str, language: str):
    """Verify identical schema, dependency, and NCRP separation across all 15x3x3 = 135 combos."""
    bp, readiness, ncrp, _ = evaluate_online_fraud_completion(
        subcategory_code=code,
        fields={
            "complaint_narrative": f"[{channel}:{language}] Synthetic online fraud scenario for schema validation.",
            "incident_date": "2026-12-19",
            "money_actually_lost": False,
        },
        language=language,
    )
    assert bp.subcategory_code == code
    assert readiness.schema_version == ONLINE_FRAUD_SCHEMA_VERSION
    assert ncrp.submission_status == "NOT_SUBMITTED_MANUAL_CITIZEN_ACTION_REQUIRED"


@pytest.mark.asyncio
async def test_online_fraud_router_endpoints():
    app = FastAPI()
    app.include_router(online_fraud_router)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8012") as client:
        r_all = await client.get("/api/v1/intake/online-fraud/schemas")
        assert r_all.status_code == 200
        assert r_all.json()["count"] == 15

        r_one = await client.get("/api/v1/intake/online-fraud/schemas/BUSINESS_EMAIL_COMPROMISE")
        assert r_one.status_code == 200
        assert r_one.json()["subcategory_code"] == "BUSINESS_EMAIL_COMPROMISE"

        r_404 = await client.get("/api/v1/intake/online-fraud/schemas/UNKNOWN_CODE")
        assert r_404.status_code == 404

        r_rec = await client.post(
            "/api/v1/intake/online-fraud/reconcile-transactions",
            json={
                "citizen_stated_loss": 3000,
                "transactions": [
                    {"direction": "debit", "payment_rail": "UPI", "amount": 2000, "status": "successful", "utr_rrn_arn": "435011112222"},
                    {"direction": "debit", "payment_rail": "UPI", "amount": 2000, "status": "successful", "utr_rrn_arn": "435011112222"},
                ],
            },
        )
        assert r_rec.status_code == 200
        fs = r_rec.json()["financial_summary"]
        assert fs["deduplicated_duplicates_count"] == 1
        assert fs["net_reported_loss"] == 2000.0
        assert fs["loss_discrepancy_detected"] is True
