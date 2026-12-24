"""Authoritative Subcategory Grievance Schema Registry for all 15 CIPHER Online Fraud subcategories.

Exact subcategory codes match live `public.cipher_category_master` (version v1.0.0).
Each blueprint is independently designed for its specific fraud mechanism — zero fixed question scripts.
"""

from __future__ import annotations

from app.intake.cybercrime.schema_types import (
    ConditionRule,
    FieldDefinition,
    SubcategoryBlueprint,
)
from app.intake.online_fraud.common_fields import common_online_fraud_fields
from app.intake.online_fraud.models import ONLINE_FRAUD_SCHEMA_VERSION


def _fd(
    sub: str,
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
    batch_group: str = "fraud_specific",
) -> FieldDefinition:
    return FieldDefinition(
        field_id=f"of.{sub}.{key}",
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


def _bp(
    code: str,
    display_name: str,
    description: str,
    ncrp_mapping: str,
    specific_fields: list[FieldDefinition],
    evidence: list[str],
    *,
    notes: str = "",
) -> SubcategoryBlueprint:
    common = common_online_fraud_fields()
    existing_keys = {f.canonical_key for f in specific_fields}
    merged = [f for f in common if f.canonical_key not in existing_keys] + specific_fields
    return SubcategoryBlueprint(
        subcategory_code=code,
        subcategory_id=code,
        primary_domain="ONLINE_FRAUD",  # type: ignore[arg-type]
        display_name=display_name,
        description=description,
        schema_version=ONLINE_FRAUD_SCHEMA_VERSION,
        is_financial=True,
        supports_conditional_financial=True,
        ncrp_category_mapping=ncrp_mapping,
        recommended_evidence=evidence,
        fields=merged,
        notes=notes,
    )


def _build_registry() -> dict[str, SubcategoryBlueprint]:
    bps = [
        # 1. BUSINESS_EMAIL_COMPROMISE
        _bp(
            "BUSINESS_EMAIL_COMPROMISE",
            "Business Email Compromise (BEC)",
            "Business email compromise",
            "Online Financial Fraud — Business Email Compromise / Email Takeover",
            [
                _fd("bec", "affected_organization_name", "complainant_and_affected",
                    "Business or organization whose payment workflow or email was targeted.",
                    importance="mandatory", internal_req=True, batch_group="bec_scope"),
                _fd("bec", "business_email_domain", "channel_platform_app",
                    "Legitimate business email domain and any lookalike/spoofed domain observed.",
                    importance="mandatory", internal_req=True, evidence_extract=True, batch_group="bec_scope"),
                _fd("bec", "compromised_or_spoofed_address", "suspect_identifiers",
                    "Specific compromised or impersonated sender email address.",
                    evidence_extract=True, sensitivity="PII", batch_group="bec_scope"),
                _fd("bec", "invoice_or_payment_instruction_ref", "subcategory_specific",
                    "Invoice number, PO reference, or altered wire-instruction summary.",
                    evidence_extract=True, sensitivity="FINANCIAL", batch_group="bec_payment"),
                _fd("bec", "original_vs_altered_beneficiary", "subcategory_specific",
                    "Comparison of expected legitimate beneficiary bank/account vs substituted bank/account (masked).",
                    data_type="text", importance="recommended", sensitivity="FINANCIAL", batch_group="bec_payment"),
                _fd("bec", "full_email_headers_available", "digital_evidence",
                    "Whether raw .eml files or full email headers are preserved for spoofing analysis.",
                    data_type="boolean", fmt="true|false", batch_group="evidence"),
                _fd("bec", "operational_business_impact", "financial_and_impact",
                    "Business disruption, vendor relationship impact, or follow-on risk.",
                    data_type="text", importance="optional", batch_group="jurisdiction"),
            ],
            ["Full email headers (.eml)", "Original & altered invoices", "Wire/NEFT/RTGS payment advices"],
        ),

        # 2. CREDIT_CARD_FRAUD
        _bp(
            "CREDIT_CARD_FRAUD",
            "Credit-Card Fraud",
            "Credit-card fraud",
            "Online Financial Fraud — Debit/Credit Card Fraud",
            [
                _fd("ccard", "issuing_bank_name", "affected_account_or_asset",
                    "Credit-card issuing bank or financial institution.",
                    importance="mandatory", internal_req=True, evidence_extract=True, sensitivity="FINANCIAL", batch_group="card_details"),
                _fd("ccard", "card_last4_masked", "affected_account_or_asset",
                    "ONLY the last 4 digits of the affected card (never full card number or CVV).",
                    importance="recommended", fmt="4 digits masked", sensitivity="FINANCIAL", batch_group="card_details"),
                _fd("ccard", "merchant_or_gateway_name", "channel_platform_app",
                    "Merchant descriptor, payment gateway, or international site shown in alerts.",
                    evidence_extract=True, batch_group="card_details"),
                _fd("ccard", "transaction_was_authorized", "subcategory_specific",
                    "Whether the cardholder initiated/approved the charge or it occurred without authorization.",
                    data_type="boolean", fmt="true|false", importance="mandatory", internal_req=True, batch_group="card_details"),
                _fd("ccard", "card_blocked_status", "recovery_and_reporting",
                    "Whether the card has been temporarily frozen or permanently hotlisted.",
                    data_type="boolean", fmt="true|false", importance="recommended", batch_group="reporting_and_recovery"),
                _fd("ccard", "chargeback_dispute_filed", "recovery_and_reporting",
                    "Whether an issuer chargeback dispute has been raised.",
                    data_type="boolean", fmt="true|false", importance="optional", batch_group="reporting_and_recovery"),
            ],
            ["Card debit SMS/email alerts", "Masked monthly card statement", "Card hotlisting/dispute ticket"],
        ),

        # 3. CRYPTOCURRENCY_INVESTMENT_SCAMS
        _bp(
            "CRYPTOCURRENCY_INVESTMENT_SCAMS",
            "Cryptocurrency Investment Scams",
            "Cryptocurrency investment scams",
            "Online Financial Fraud — Cryptocurrency Investment Scam",
            [
                _fd("crypto_inv", "advertised_platform_or_app", "channel_platform_app",
                    "Trading platform, mobile app, Telegram/WhatsApp group, or website promoting the crypto scheme.",
                    importance="mandatory", internal_req=True, evidence_extract=True, batch_group="scheme_details"),
                _fd("crypto_inv", "promised_returns_or_representation", "subcategory_specific",
                    "Specific profit guarantees, bonus promises, or fake dashboard claims made (distinguishes scam from market loss).",
                    data_type="text", importance="mandatory", internal_req=True, batch_group="scheme_details"),
                _fd("crypto_inv", "crypto_asset_and_network", "subcategory_specific",
                    "Coin/token and network involved (e.g., USDT/TRC-20, BTC, ETH).",
                    evidence_extract=True, sensitivity="FINANCIAL", batch_group="crypto_tx"),
                _fd("crypto_inv", "tx_hashes_and_wallet_addresses", "financial_and_impact",
                    "Public blockchain transaction hashes (TxIDs) and public recipient wallet addresses (never seed phrases/keys).",
                    data_type="list", evidence_extract=True, sensitivity="FINANCIAL", batch_group="crypto_tx"),
                _fd("crypto_inv", "withdrawal_blocked_or_fee_demanded", "subcategory_specific",
                    "Whether withdrawals were blocked or extra 'tax/unlock' fees were demanded.",
                    data_type="text", importance="recommended", batch_group="scheme_details"),
                _fd("crypto_inv", "fiat_onramp_payment_records", "financial_and_impact",
                    "Whether fiat UPI/bank transfers were used to buy crypto or fund mule accounts.",
                    data_type="boolean", fmt="true|false", importance="recommended", batch_group="crypto_tx"),
            ],
            ["Public TxID / explorer screenshots", "Promotional group chat screenshots", "Fiat deposit/UPI receipts"],
            notes="Do not classify genuine market-risk cryptocurrency losses as fraud.",
        ),

        # 4. DEBIT_CARD_FRAUD
        _bp(
            "DEBIT_CARD_FRAUD",
            "Debit-Card Fraud",
            "Debit-card fraud",
            "Online Financial Fraud — Debit/Credit Card Fraud",
            [
                _fd("dcard", "issuing_bank_name", "affected_account_or_asset",
                    "Debit-card issuing bank.",
                    importance="mandatory", internal_req=True, evidence_extract=True, sensitivity="FINANCIAL", batch_group="card_details"),
                _fd("dcard", "card_last4_masked", "affected_account_or_asset",
                    "ONLY last 4 digits of debit card (never full number, PIN, or CVV).",
                    importance="recommended", fmt="4 digits masked", sensitivity="FINANCIAL", batch_group="card_details"),
                _fd("dcard", "usage_channel", "channel_platform_app",
                    "Whether misuse occurred online/e-commerce, POS terminal, ATM withdrawal, or contactless tap.",
                    data_type="enum", allowed_values=["online_ecommerce", "pos_terminal", "atm", "contactless", "international", "unknown"],
                    importance="mandatory", internal_req=True, batch_group="card_details"),
                _fd("dcard", "card_physically_in_possession", "subcategory_specific",
                    "Whether the complainant still physically has the debit card (helps identify skimming vs loss).",
                    data_type="boolean", fmt="true|false", importance="recommended", batch_group="card_details"),
                _fd("dcard", "merchant_or_atm_location", "channel_platform_app",
                    "Merchant descriptor or ATM location reported in SMS/statement.",
                    evidence_extract=True, batch_group="card_details"),
                _fd("dcard", "card_blocked_status", "recovery_and_reporting",
                    "Whether the debit card has been blocked via bank helpline/app.",
                    data_type="boolean", fmt="true|false", batch_group="reporting_and_recovery"),
            ],
            ["Bank debit SMS/email alerts", "Masked bank statement", "ATM/merchant descriptor receipt"],
        ),

        # 5. E_WALLET_FRAUD
        _bp(
            "E_WALLET_FRAUD",
            "E-Wallet Fraud",
            "E-wallet fraud",
            "Online Financial Fraud — E-Wallet Related Fraud",
            [
                _fd("ewallet", "wallet_provider", "channel_platform_app",
                    "E-wallet platform involved (e.g., Paytm Wallet, Amazon Pay, MobiKwik, PhonePe Wallet).",
                    importance="mandatory", internal_req=True, evidence_extract=True, sensitivity="FINANCIAL", batch_group="wallet_details"),
                _fd("ewallet", "wallet_identifier_masked", "affected_account_or_asset",
                    "Masked wallet phone/handle identifier (no password/OTP).",
                    sensitivity="PII", batch_group="wallet_details"),
                _fd("ewallet", "funding_source_instrument", "financial_and_impact",
                    "How wallet funds originated (linked bank, card, stored balance, cashback).",
                    batch_group="wallet_details"),
                _fd("ewallet", "recipient_or_merchant_info", "beneficiary_details" if False else "suspect_identifiers",
                    "Beneficiary wallet/UPI/merchant name visible in wallet history.",
                    evidence_extract=True, sensitivity="FINANCIAL", batch_group="wallet_details"),
                _fd("ewallet", "wallet_transaction_ref", "financial_and_impact",
                    "Wallet transaction ID shown in the statement or receipt.",
                    evidence_extract=True, sensitivity="FINANCIAL", batch_group="financial_core"),
                _fd("ewallet", "wallet_kyc_or_account_takeover", "compromised_data_or_access",
                    "Whether wallet login/PIN/KYC appeared altered by an unauthorized party.",
                    data_type="boolean", fmt="true|false", batch_group="wallet_details"),
            ],
            ["Wallet transaction history export", "SMS/email debit alerts", "Wallet support dispute ticket"],
        ),

        # 6. FAKE_JOB_AND_EMPLOYMENT_SCAMS
        _bp(
            "FAKE_JOB_AND_EMPLOYMENT_SCAMS",
            "Fake Job & Employment Scams",
            "Fake job and employment scams",
            "Online Financial Fraud — Fraud Job / Task Scam",
            [
                _fd("job_scam", "job_offer_source_platform", "channel_platform_app",
                    "Where the job/task offer appeared (WhatsApp, Telegram, LinkedIn, job portal, SMS, email).",
                    importance="mandatory", internal_req=True, batch_group="job_offer"),
                _fd("job_scam", "claimed_company_or_recruiter", "suspect_identifiers",
                    "Company name, agency, or recruiter persona claimed in the offer.",
                    importance="mandatory", internal_req=True, batch_group="job_offer"),
                _fd("job_scam", "promised_work_or_earnings", "subcategory_specific",
                    "Type of job/task promised (e.g., review rating, prepaid task, remote role) and promised pay/commission.",
                    data_type="text", importance="recommended", batch_group="job_offer"),
                _fd("job_scam", "fee_or_deposit_pretext", "subcategory_specific",
                    "Pretext used to demand money (registration fee, training, security deposit, prepaid task unlock, tax).",
                    importance="recommended", batch_group="job_payments"),
                _fd("job_scam", "instalment_or_task_payments_count", "financial_and_impact",
                    "Approximate number of payments/instalments sent during the task/job scam.",
                    data_type="integer", fmt="integer >= 0", sensitivity="FINANCIAL", batch_group="job_payments"),
                _fd("job_scam", "unpaid_earnings_claimed", "financial_and_impact",
                    "Any fictional 'commission/wallet balance' shown on a scam dashboard (separate from actual cash paid).",
                    data_type="number", sensitivity="FINANCIAL", batch_group="job_payments"),
            ],
            ["Offer letters / job ad screenshots", "WhatsApp/Telegram recruiter chats", "Receipts for every fee/task instalment"],
        ),

        # 7. FRAUD_CALLS_AND_VISHING
        _bp(
            "FRAUD_CALLS_AND_VISHING",
            "Fraud Calls & Vishing",
            "Fraud calls and vishing",
            "Online Financial Fraud — Vishing / Call Fraud",
            [
                _fd("vishing", "caller_number_if_known", "suspect_identifiers",
                    "Phone number(s) used by the caller (optional if withheld).",
                    evidence_extract=True, sensitivity="PII", batch_group="call_details"),
                _fd("vishing", "caller_claimed_organization", "subcategory_specific",
                    "Organization/authority the caller pretended to represent (bank, KYC desk, telecom, police, courier, custom).",
                    importance="mandatory", internal_req=True, batch_group="call_details"),
                _fd("vishing", "stated_reason_for_call", "subcategory_specific",
                    "Urgent pretext claimed (KYC expiry, account block, refund, parcel/legal threat, card upgrade).",
                    data_type="text", importance="mandatory", internal_req=True, batch_group="call_details"),
                _fd("vishing", "requested_action_by_caller", "subcategory_specific",
                    "What the caller instructed (scan QR, approve collect, install remote-access app, read SMS — do NOT include actual OTPs/PINs).",
                    data_type="text", importance="recommended", batch_group="call_details"),
                _fd("vishing", "remote_access_app_installed", "compromised_data_or_access",
                    "Whether a screen-sharing/remote app (e.g., AnyDesk, TeamViewer) was installed during the call.",
                    data_type="boolean", fmt="true|false",
                    condition=ConditionRule(expression="Active when caller asked to install an app or share screen.",
                                            trigger_keywords_in_narrative=["anydesk", "teamviewer", "quicksupport", "screen", "app install", "remote"]),
                    importance="conditionally_mandatory", batch_group="call_details"),
                _fd("vishing", "call_recording_or_log_available", "digital_evidence",
                    "Whether call log screenshot or lawful audio recording exists.",
                    data_type="boolean", fmt="true|false", batch_group="evidence"),
            ],
            ["Call history screenshot showing number & timestamp", "Any bank/payment alerts during/after call", "Safe call recording if available"],
        ),

        # 8. INTERNET_BANKING_FRAUD
        _bp(
            "INTERNET_BANKING_FRAUD",
            "Internet Banking Fraud",
            "Internet banking fraud",
            "Online Financial Fraud — Internet Banking Related Fraud",
            [
                _fd("netbank", "affected_bank_name", "affected_account_or_asset",
                    "Bank name whose internet/mobile banking was affected.",
                    importance="mandatory", internal_req=True, evidence_extract=True, sensitivity="FINANCIAL", batch_group="banking_details"),
                _fd("netbank", "banking_channel", "channel_platform_app",
                    "Whether web internet banking portal or official mobile banking app was involved.",
                    data_type="enum", allowed_values=["internet_banking_web", "mobile_banking_app", "both", "unknown"],
                    importance="mandatory", internal_req=True, batch_group="banking_details"),
                _fd("netbank", "account_last4_masked", "affected_account_or_asset",
                    "ONLY last 4 digits of affected account (never full credentials/passwords).",
                    sensitivity="FINANCIAL", batch_group="banking_details"),
                _fd("netbank", "unauthorized_beneficiary_added", "compromised_data_or_access",
                    "Whether an unknown payee/beneficiary was added prior to transfers.",
                    data_type="boolean", fmt="true|false", batch_group="banking_details"),
                _fd("netbank", "suspicious_login_notification", "digital_evidence",
                    "Alert details showing unfamiliar login time, device, or IP.",
                    evidence_extract=True, batch_group="banking_details"),
                _fd("netbank", "access_locked_or_password_reset", "recovery_and_reporting",
                    "Whether bank disabled netbanking access or credentials were safely rotated.",
                    data_type="boolean", fmt="true|false", batch_group="reporting_and_recovery"),
            ],
            ["Masked account statement showing debits", "Suspicious netbanking login/beneficiary SMS alerts", "Bank complaint acknowledgement"],
        ),

        # 9. INVESTMENT_AND_TRADING_SCAMS
        _bp(
            "INVESTMENT_AND_TRADING_SCAMS",
            "Investment & Trading Scams",
            "Investment and trading scams",
            "Online Financial Fraud — Fraud Investment / Trading Scheme",
            [
                _fd("invest", "investment_platform_or_group", "channel_platform_app",
                    "Brokerage lookalike app, trading website, WhatsApp/Telegram 'VIP tips' group, or firm name.",
                    importance="mandatory", internal_req=True, evidence_extract=True, batch_group="investment_scheme"),
                _fd("invest", "investment_instrument_type", "subcategory_specific",
                    "Claimed product (IPO allotment, institutional stocks, forex, options, guaranteed returns fund).",
                    importance="mandatory", internal_req=True, batch_group="investment_scheme"),
                _fd("invest", "claimed_returns_and_deception", "subcategory_specific",
                    "Unrealistic profit guarantees, fake trading ledger, or impersonated SEBI-registered entity claims.",
                    data_type="text", importance="recommended", batch_group="investment_scheme"),
                _fd("invest", "withdrawal_blocked_pretext", "subcategory_specific",
                    "Reason given for blocking withdrawal (capital gains tax, brokerage fee, account freeze, VIP upgrade).",
                    importance="recommended", batch_group="investment_scheme"),
                _fd("invest", "total_deposits_count", "financial_and_impact",
                    "Approximate number of deposit transfers sent across the scheme.",
                    data_type="integer", fmt="integer >= 0", sensitivity="FINANCIAL", batch_group="financial_core"),
                _fd("invest", "sebi_or_entity_verification_checked", "citizen_actions_taken",
                    "Whether the complainant checked if the entity is genuinely SEBI-registered.",
                    data_type="boolean", fmt="true|false", importance="optional", batch_group="reporting_and_recovery"),
            ],
            ["Fake trading app dashboard screenshots", "WhatsApp/Telegram group promotions", "Every deposit receipt/bank statement entry"],
            notes="Do not classify ordinary legitimate investment losses as fraud.",
        ),

        # 10. MATRIMONIAL_AND_RELATIONSHIP_BASED_FINANCIAL_SCAMS
        _bp(
            "MATRIMONIAL_AND_RELATIONSHIP_BASED_FINANCIAL_SCAMS",
            "Matrimonial & Relationship Financial Scams",
            "Matrimonial and relationship-based financial scams",
            "Online Financial Fraud — Romance / Matrimonial Scam",
            [
                _fd("romance", "meeting_platform", "channel_platform_app",
                    "Matrimonial site, dating app, or social platform where contact began.",
                    importance="mandatory", internal_req=True, batch_group="relationship_context"),
                _fd("romance", "claimed_persona_and_profile", "suspect_identifiers",
                    "Profile name, claimed profession/location, or handle used by the person (optional if unavailable).",
                    importance="recommended", sensitivity="PII", batch_group="relationship_context"),
                _fd("romance", "money_request_pretext", "subcategory_specific",
                    "Pretext used to obtain funds (customs/gift parcel, medical emergency, business/crypto investment, travel ticket).",
                    data_type="text", importance="mandatory", internal_req=True, batch_group="relationship_context"),
                _fd("romance", "relationship_duration_approx", "date_time_chronology",
                    "Approximate duration from first contact to first payment demand.",
                    importance="recommended", batch_group="chronology"),
                _fd("romance", "coercion_or_extortion_involved", "subcategory_specific",
                    "Whether threats/emotional blackmail or intimate material threats occurred alongside financial demands.",
                    data_type="boolean", fmt="true|false", sensitivity="RESTRICTED_SENSITIVE", batch_group="relationship_context"),
                _fd("romance", "payments_sent_to_multiple_accounts", "financial_and_impact",
                    "Whether money was transferred to multiple third-party/mule accounts.",
                    data_type="boolean", fmt="true|false", sensitivity="FINANCIAL", batch_group="financial_core"),
            ],
            ["Matrimonial/dating profile screenshots", "Chat screenshots showing money pretexts", "Transfer receipts / UPI UTR records"],
        ),

        # 11. ONLINE_SHOPPING_FRAUD
        _bp(
            "ONLINE_SHOPPING_FRAUD",
            "Online Shopping Fraud",
            "Online shopping fraud",
            "Online Financial Fraud — Online Shopping / E-Commerce Fraud",
            [
                _fd("shopping", "marketplace_or_website_url", "channel_platform_app",
                    "Website URL, app, marketplace, or social-media seller page.",
                    data_type="url", importance="mandatory", internal_req=True, evidence_extract=True, batch_group="order_details"),
                _fd("shopping", "seller_name_or_contact", "suspect_identifiers",
                    "Seller/store display name, phone, or handle (optional).",
                    evidence_extract=True, batch_group="order_details"),
                _fd("shopping", "product_or_service_ordered", "subcategory_specific",
                    "Item or service purchased and advertised price.",
                    importance="mandatory", internal_req=True, batch_group="order_details"),
                _fd("shopping", "order_id_or_invoice_ref", "financial_and_impact",
                    "Order confirmation number or invoice reference, if issued.",
                    evidence_extract=True, batch_group="order_details"),
                _fd("shopping", "delivery_or_dispute_status", "subcategory_specific",
                    "Whether order was never delivered, counterfeit/empty box received, or website disappeared.",
                    data_type="enum", allowed_values=["not_delivered", "wrong_or_empty_item", "counterfeit", "site_disappeared", "refund_denied", "unknown"],
                    importance="mandatory", internal_req=True, batch_group="order_details"),
                _fd("shopping", "refund_communication_status", "recovery_and_reporting",
                    "Summary of any seller refund promise, fake refund link/QR, or refusal.",
                    data_type="text", batch_group="reporting_and_recovery"),
            ],
            ["Order confirmation / invoice screenshot", "Seller ad/website URL screenshot", "Payment receipt & delivery/unboxing notes"],
        ),

        # 12. OTHER_SUPPORTED_FINANCIAL_DECEPTION
        _bp(
            "OTHER_SUPPORTED_FINANCIAL_DECEPTION",
            "Other Supported Financial Deception",
            "Other supported financial deception",
            "Online Financial Fraud — Other Financial Fraud",
            [
                _fd("other_of", "deception_mechanism_summary", "subcategory_specific",
                    "Clear description of the financial deception method used.",
                    data_type="text", importance="mandatory", internal_req=True, batch_group="other_fraud"),
                _fd("other_of", "platform_or_service_involved", "channel_platform_app",
                    "App, website, bank, or messaging platform involved.",
                    importance="mandatory", internal_req=True, batch_group="other_fraud"),
                _fd("other_of", "payment_direction_context", "financial_and_impact",
                    "Whether funds were sent via debit, QR scan, collect request, card, or third-party transfer.",
                    data_type="enum", allowed_values=["outgoing_transfer", "qr_scan", "collect_request", "unauthorized_debit", "attempted_only", "unknown"],
                    importance="recommended", batch_group="financial_core"),
                _fd("other_of", "refund_or_recovery_status", "recovery_and_reporting",
                    "Any partial/full reversal, refund, or bank dispute status.",
                    data_type="text", batch_group="reporting_and_recovery"),
            ],
            ["Relevant payment receipts or SMS alerts", "Screenshots of deceptive communications"],
        ),

        # 13. PHISHING_BASED_FINANCIAL_FRAUD
        _bp(
            "PHISHING_BASED_FINANCIAL_FRAUD",
            "Phishing-Based Financial Fraud",
            "Phishing-based financial fraud",
            "Online Financial Fraud — Phishing / Smishing Financial Fraud",
            [
                _fd("phish_fin", "lure_delivery_source", "channel_platform_app",
                    "How the financial phishing message arrived (SMS/smishing, email, WhatsApp, search ad, QR).",
                    data_type="enum", allowed_values=["sms", "email", "whatsapp", "social_media", "search_ad", "qr_code", "other"],
                    importance="mandatory", internal_req=True, batch_group="phishing_fin"),
                _fd("phish_fin", "impersonated_bank_or_brand", "subcategory_specific",
                    "Bank, utility biller, courier, rewards program, or portal impersonated.",
                    importance="mandatory", internal_req=True, batch_group="phishing_fin"),
                _fd("phish_fin", "suspicious_url_or_sender", "suspect_identifiers",
                    "Suspicious URL, shortened link, sender email, or SMS header (optional; do not revisit link).",
                    evidence_extract=True, batch_group="phishing_fin"),
                _fd("phish_fin", "link_opened_or_form_submitted", "compromised_data_or_access",
                    "Whether citizen clicked the link, entered details, or downloaded a malicious APK/file (never record actual secrets).",
                    data_type="enum", allowed_values=["received_only", "clicked_only", "submitted_form", "downloaded_apk", "unknown"],
                    importance="mandatory", internal_req=True, batch_group="phishing_fin"),
                _fd("phish_fin", "subsequent_account_misuse", "compromised_data_or_access",
                    "Whether unauthorized bank/wallet logins or debits occurred after clicking.",
                    data_type="boolean", fmt="true|false", batch_group="financial_core"),
            ],
            ["Screenshot of phishing SMS/email & URL", "Payment/debit alerts following the link", "Bank dispute ticket"],
        ),

        # 14. SIM_SWAP_RELATED_FINANCIAL_FRAUD
        _bp(
            "SIM_SWAP_RELATED_FINANCIAL_FRAUD",
            "SIM-Swap-Related Financial Fraud",
            "SIM-swap-related financial fraud",
            "Online Financial Fraud — SIM Swap Fraud",
            [
                _fd("sim_swap", "mobile_network_operator", "channel_platform_app",
                    "Telecom carrier of the affected mobile number (e.g., Airtel, Jio, Vi, BSNL).",
                    importance="mandatory", internal_req=True, batch_group="sim_details"),
                _fd("sim_swap", "affected_mobile_last4_masked", "affected_account_or_asset",
                    "Masked last 4 digits of affected mobile number (protect full number unless authorized).",
                    sensitivity="PII", batch_group="sim_details"),
                _fd("sim_swap", "signal_loss_noticed_at", "date_time_chronology",
                    "Date and approximate time when mobile network suddenly went dead / 'No Service'.",
                    importance="mandatory", internal_req=True, batch_group="chronology"),
                _fd("sim_swap", "sim_replacement_alert_received", "compromised_data_or_access",
                    "Whether an SMS/email about SIM upgrade, eSIM activation, or swap request was received beforehand.",
                    data_type="boolean", fmt="true|false", batch_group="sim_details"),
                _fd("sim_swap", "carrier_contacted_and_ticket", "recovery_and_reporting",
                    "Whether telecom operator was contacted to freeze the swapped SIM and ticket reference if given.",
                    data_type="text", batch_group="reporting_and_recovery"),
                _fd("sim_swap", "bank_or_email_accounts_impacted", "compromised_data_or_access",
                    "Which bank/wallet/email accounts suffered unauthorized OTP-based access during outage.",
                    data_type="list", sensitivity="FINANCIAL", batch_group="financial_core"),
            ],
            ["Carrier SIM replacement SMS/email alerts", "Screenshot of carrier complaint ticket", "Masked bank statement for outage window"],
        ),

        # 15. UPI_FRAUD
        _bp(
            "UPI_FRAUD",
            "UPI Fraud",
            "UPI fraud",
            "Online Financial Fraud — UPI Related Frauds",
            [
                _fd("upi", "upi_app_name", "channel_platform_app",
                    "UPI application used (Google Pay, PhonePe, Paytm, BHIM, bank UPI app).",
                    importance="mandatory", internal_req=True, evidence_extract=True, sensitivity="FINANCIAL", batch_group="upi_details"),
                _fd("upi", "upi_interaction_type", "subcategory_specific",
                    "Exact mechanism: direct transfer, collect request mistaken for receipt, QR scan for 'refund', or screen-share.",
                    data_type="enum", allowed_values=["collect_request", "qr_scan", "direct_transfer", "fake_refund", "screen_share", "unknown"],
                    importance="mandatory", internal_req=True, batch_group="upi_details"),
                _fd("upi", "beneficiary_upi_vpa", "suspect_identifiers",
                    "Recipient UPI ID/VPA or display name shown on receipt (optional if unknown).",
                    evidence_extract=True, sensitivity="FINANCIAL", batch_group="upi_details"),
                _fd("upi", "utr_rrn_references", "financial_and_impact",
                    "Raw 12-digit UTR/RRN reference number(s) exactly as shown on receipt (never altered or fabricated).",
                    data_type="list", fmt="array of raw UTR/RRN strings", evidence_extract=True, sensitivity="FINANCIAL", batch_group="financial_core"),
                _fd("upi", "payer_bank_name", "affected_account_or_asset",
                    "Bank linked to the debited UPI account.",
                    evidence_extract=True, sensitivity="FINANCIAL", batch_group="upi_details"),
                _fd("upi", "upi_complaint_or_npci_ref", "recovery_and_reporting",
                    "In-app dispute, bank ticket, or NPCI complaint reference if filed.",
                    evidence_extract=True, batch_group="reporting_and_recovery"),
            ],
            ["UPI app payment receipt showing UTR/RRN & recipient VPA", "Bank debit SMS alert", "In-app dispute screenshot (hide PIN/OTP)"],
        ),
    ]
    return {bp.subcategory_code: bp for bp in bps}


ONLINE_FRAUD_SCHEMA_REGISTRY: dict[str, SubcategoryBlueprint] = _build_registry()

EXACT_ONLINE_FRAUD_CODES: tuple[str, ...] = tuple(sorted(ONLINE_FRAUD_SCHEMA_REGISTRY.keys()))


def get_online_fraud_blueprint(subcategory_code: str | None) -> SubcategoryBlueprint:
    if subcategory_code:
        norm = subcategory_code.strip().upper()
        if norm in ONLINE_FRAUD_SCHEMA_REGISTRY:
            return ONLINE_FRAUD_SCHEMA_REGISTRY[norm]
    return ONLINE_FRAUD_SCHEMA_REGISTRY["OTHER_SUPPORTED_FINANCIAL_DECEPTION"]


def list_online_fraud_blueprints() -> list[SubcategoryBlueprint]:
    return [ONLINE_FRAUD_SCHEMA_REGISTRY[k] for k in EXACT_ONLINE_FRAUD_CODES]
