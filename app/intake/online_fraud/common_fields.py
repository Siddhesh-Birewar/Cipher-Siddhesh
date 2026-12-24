"""Common Online Fraud foundation fields and conditional payment-method modules.

Zero hardcoded question sentences; authenticated profile reused; authentication secrets forbidden.
"""

from __future__ import annotations

from app.intake.cybercrime.common_fields import NEVER_COLLECT_SECRET_KEYS
from app.intake.cybercrime.schema_types import ConditionRule, FieldDefinition

# Expanded set of secrets never requested in Online Fraud intake
ONLINE_FRAUD_FORBIDDEN_SECRETS: frozenset[str] = NEVER_COLLECT_SECRET_KEYS | frozenset(
    {
        "netbanking_password",
        "wallet_password",
        "remote_access_code",
        "anydesk_code",
        "card_full_number",
    }
)


def _of_fd(
    scope: str,
    key: str,
    group: str,
    desc: str,
    *,
    data_type: str = "string",
    fmt: str = "free_text",
    importance: str = "recommended",
    condition: ConditionRule | None = None,
    allowed_values: list[str] | None = None,
    evidence_extract: bool = False,
    confirm: bool = False,
    sensitivity: str = "INTERNAL",
    internal_req: bool = False,
    ncrp: bool = True,
    ncrp_ref: str | None = None,
    batch_group: str = "fraud_details",
) -> FieldDefinition:
    return FieldDefinition(
        field_id=f"of.{scope}.{key}",
        canonical_key=key,
        field_group=group,  # type: ignore[arg-type]
        semantic_description=desc,
        data_type=data_type,  # type: ignore[arg-type]
        expected_format=fmt,
        importance=importance,  # type: ignore[arg-type]
        condition=condition,
        allowed_values=allowed_values or [],
        requires_citizen_confirmation=confirm,
        supports_evidence_extraction=evidence_extract,
        sensitivity=sensitivity,  # type: ignore[arg-type]
        internal_cipher_required=internal_req,
        ncrp_relevant=ncrp,
        ncrp_field_ref=ncrp_ref or key,
        batch_group=batch_group,
    )


def common_online_fraud_fields() -> list[FieldDefinition]:
    """Shared foundation reused across all 15 Online Fraud subcategories."""
    return [
        _of_fd(
            "common", "complaint_narrative", "incident_identification",
            "Factual narrative of how the fraud or deception occurred (NCRP currently requires >= 200 chars for external submission).",
            data_type="text", fmt="narrative_min_15_chars", importance="mandatory",
            confirm=True, sensitivity="PII", internal_req=True, ncrp_ref="additional_information", batch_group="core_fraud",
        ),
        _of_fd(
            "common", "incident_date", "date_time_chronology",
            "Date or approximate timeframe when the fraud started or occurred.",
            data_type="date", fmt="YYYY-MM-DD or approximate", importance="mandatory",
            evidence_extract=True, confirm=True, internal_req=True, ncrp_ref="incident_date", batch_group="chronology",
        ),
        _of_fd(
            "common", "incident_time", "date_time_chronology",
            "Approximate time of day (timezone-aware where available).",
            data_type="time", fmt="HH:MM or approximate", importance="recommended",
            evidence_extract=True, ncrp_ref="incident_time", batch_group="chronology",
        ),
        _of_fd(
            "common", "incident_location", "location_and_jurisdiction",
            "City, district, and state for reporting jurisdiction.",
            importance="recommended", evidence_extract=True, sensitivity="PII",
            ncrp_ref="district_and_state", batch_group="jurisdiction",
        ),
        _of_fd(
            "common", "initial_contact_channel", "channel_platform_app",
            "How the suspected fraudster first reached out (phone call, SMS, WhatsApp, email, social ad, website, QR).",
            importance="recommended", ncrp_ref="incident_source", batch_group="contact_and_deception",
        ),
        _of_fd(
            "common", "money_actually_lost", "financial_and_impact",
            "Whether money actually left the complainant's account or whether it was an attempted fraud with zero loss.",
            data_type="boolean", fmt="true|false", importance="mandatory",
            confirm=True, sensitivity="FINANCIAL", internal_req=True, ncrp_ref="financial_loss_flag", batch_group="financial_core",
        ),
        _of_fd(
            "common", "citizen_stated_loss", "financial_and_impact",
            "Total financial loss claimed by the citizen (reconciled against individual transaction records without silent overwrite).",
            data_type="number", fmt="non-negative decimal INR", importance="conditionally_mandatory",
            condition=ConditionRule(
                expression="Active when money_actually_lost is true.",
                trigger_field_equals={"money_actually_lost": ["true", "yes", "1"]},
            ),
            confirm=True, sensitivity="FINANCIAL", ncrp_ref="fraud_amount", batch_group="financial_core",
        ),
        _of_fd(
            "common", "transactions", "financial_and_impact",
            "Structured list of individual FinancialTransactionRecord items (one per debit, payment, attempt, refund, or reversal).",
            data_type="transaction_list", fmt="array of FinancialTransactionRecord",
            importance="conditionally_mandatory",
            condition=ConditionRule(
                expression="Active when money_actually_lost is true or payment/transfer occurred.",
                trigger_field_equals={"money_actually_lost": ["true", "yes", "1"]},
                trigger_keywords_in_narrative=["utr", "rrn", "debited", "transferred", "paid", "upi", "₹", "rs", "inr"],
            ),
            evidence_extract=True, confirm=True, sensitivity="FINANCIAL",
            ncrp_ref="transaction_details", batch_group="financial_core",
        ),
        _of_fd(
            "common", "payment_method_used", "channel_platform_app",
            "Payment rail(s) involved (UPI, IMPS, NEFT, RTGS, AEPS, DEBIT_CARD, CREDIT_CARD, INTERNET_BANKING, E_WALLET, PAYMENT_GATEWAY, CRYPTO).",
            data_type="list", fmt="array of payment rails", importance="conditionally_mandatory",
            condition=ConditionRule(
                expression="Active when money_actually_lost is true.",
                trigger_field_equals={"money_actually_lost": ["true", "yes", "1"]},
            ),
            evidence_extract=True, sensitivity="FINANCIAL", batch_group="financial_core",
        ),
        _of_fd(
            "common", "bank_or_provider_reported", "recovery_and_reporting",
            "Whether the citizen notified their bank, wallet provider, or card issuer.",
            data_type="boolean", fmt="true|false", importance="recommended", batch_group="reporting_and_recovery",
        ),
        _of_fd(
            "common", "bank_complaint_reference", "recovery_and_reporting",
            "Bank/wallet/intermediary dispute ticket or complaint reference number.",
            condition=ConditionRule(
                expression="Active only when bank_or_provider_reported is true.",
                trigger_field_equals={"bank_or_provider_reported": ["true", "yes", "1"]},
            ),
            importance="conditionally_mandatory", evidence_extract=True, batch_group="reporting_and_recovery",
        ),
        _of_fd(
            "common", "helpline_1930_reported", "recovery_and_reporting",
            "Whether 1930 or NCRP was already contacted and any acknowledgement number obtained.",
            condition=ConditionRule(
                expression="Active if citizen mentions contacting 1930 or NCRP.",
                trigger_keywords_in_narrative=["1930", "ncrp", "cybercrime.gov"],
            ),
            importance="optional", evidence_extract=True, batch_group="reporting_and_recovery",
        ),
        _of_fd(
            "common", "suspect_identifiers", "suspect_identifiers",
            "Optional suspect phone, UPI ID, URL, email, handle, or organization claimed (never mandatory).",
            data_type="text", importance="optional", evidence_extract=True, sensitivity="PII",
            ncrp_ref="suspect_details", batch_group="suspect_optional",
        ),
        _of_fd(
            "common", "evidence_refs", "digital_evidence",
            "References to uploaded statements, receipts, SMS/email screenshots, call logs, or invoices.",
            data_type="list", fmt="array of evidence_id strings", importance="recommended",
            ncrp_ref="supporting_evidence", batch_group="evidence",
        ),
    ]


PAYMENT_METHOD_MODULES: dict[str, list[str]] = {
    "UPI": ["upi_app", "upi_vpa_or_handle", "upi_interaction_type", "utr_rrn_arn"],
    "IMPS_NEFT_RTGS": ["originating_bank", "beneficiary_bank", "utr_rrn_arn", "settlement_status"],
    "AEPS": ["aeps_service_point_or_agent_id", "bank_name", "transaction_reference", "receipt_available"],
    "CARD": ["card_type", "card_last4_masked", "issuing_bank", "merchant_or_gateway", "was_authorized"],
    "E_WALLET": ["wallet_provider", "wallet_id_masked", "funding_source", "wallet_tx_ref"],
    "INTERNET_MOBILE_BANKING": ["affected_bank", "banking_channel", "account_last4_masked", "suspicious_login_alert"],
    "PAYMENT_GATEWAY": ["merchant_name", "gateway_name", "order_or_payment_ref", "order_status"],
}


def detect_active_payment_modules(fields: dict, narrative: str, transactions: list) -> list[str]:
    """Activate only payment-method modules relevant to the actual incident."""
    low = (narrative or "").lower()
    rails = {str(t.payment_rail).upper() for t in transactions if hasattr(t, "payment_rail")}
    method_field = str(fields.get("payment_method_used") or "").upper()
    active: list[str] = []

    if "UPI" in rails or "UPI" in method_field or any(k in low for k in ("upi", "gpay", "google pay", "phonepe", "paytm", "bhim", "qr", "collect request")):
        active.append("UPI")
    if rails & {"IMPS", "NEFT", "RTGS"} or any(k in low for k in ("imps", "neft", "rtgs")):
        active.append("IMPS_NEFT_RTGS")
    if "AEPS" in rails or "aeps" in low or "aadhaar enabled" in low:
        active.append("AEPS")
    if rails & {"DEBIT_CARD", "CREDIT_CARD"} or any(k in low for k in ("debit card", "credit card", "card fraud", "atm card", "cvv")):
        active.append("CARD")
    if "E_WALLET" in rails or any(k in low for k in ("wallet", "e-wallet", "ewallet", "amazon pay", "mobikwik")):
        active.append("E_WALLET")
    if rails & {"INTERNET_BANKING", "MOBILE_BANKING"} or any(k in low for k in ("netbanking", "internet banking", "mobile banking")):
        active.append("INTERNET_MOBILE_BANKING")
    if rails & {"MERCHANT_PAYMENT", "PAYMENT_GATEWAY"} or any(k in low for k in ("razorpay", "checkout", "gateway", "merchant order")):
        active.append("PAYMENT_GATEWAY")
    return active
