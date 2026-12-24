"""Canonical Online Fraud multi-transaction, financial calculation, chronology, and readiness models.

Reuses CIPHER's shared Cybercrime schema primitives (`FieldDefinition`, `ConditionRule`,
`FieldProvenanceEntry`, `FieldConflict`, `NCRPReportingPackage`) with zero duplicate engines.
"""

from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.intake.cybercrime.schema_types import FieldConflict

ONLINE_FRAUD_SCHEMA_VERSION = "CIPHER-ONLINE-FRAUD-V1.0.0"

TransactionDirection = Literal[
    "debit",
    "credit",
    "payment_request",
    "refund",
    "reversal",
    "attempted_transfer",
]

PaymentRail = Literal[
    "UPI",
    "IMPS",
    "NEFT",
    "RTGS",
    "AEPS",
    "DEBIT_CARD",
    "CREDIT_CARD",
    "INTERNET_BANKING",
    "MOBILE_BANKING",
    "E_WALLET",
    "MERCHANT_PAYMENT",
    "PAYMENT_GATEWAY",
    "CRYPTO",
    "OTHER",
]

TxStatus = Literal[
    "successful",
    "pending",
    "failed",
    "reversed",
    "refunded",
    "unknown",
]

AuthorizationBasis = Literal[
    "unauthorized_debit",
    "induced_voluntary_payment",
    "uncompleted_request",
    "failed_attempt",
    "unknown",
]

ChronologyEventStage = Literal[
    "first_contact",
    "initial_ad_or_offer",
    "first_interaction",
    "deception_representation",
    "citizen_action",
    "info_category_shared",
    "financial_tx",
    "fraud_discovery",
    "bank_contact",
    "helpline_1930_or_ncrp",
    "subsequent_development",
]


class FinancialTransactionRecord(BaseModel):
    """Canonical per-transaction record preserving raw identifiers verbatim (never fabricated)."""

    tx_record_id: str = Field(default_factory=lambda: f"tx-{uuid.uuid4().hex[:10]}")
    direction: TransactionDirection = "debit"
    payment_rail: PaymentRail = "UPI"
    authorization_basis: AuthorizationBasis = "unknown"
    transaction_date: str | None = None
    transaction_time: str | None = None
    is_approximate_time: bool = False
    amount: float = Field(default=0.0, ge=0.0)
    currency: str = "INR"
    status: TxStatus = "unknown"
    transaction_id: str | None = None
    utr_rrn_arn: str | None = None
    originating_bank_or_provider: str | None = None
    originating_instrument_masked: str | None = None
    beneficiary_bank_or_provider: str | None = None
    beneficiary_identifier: str | None = None
    beneficiary_display_name: str | None = None
    merchant_or_gateway: str | None = None
    bank_complaint_ref: str | None = None
    evidence_refs: list[str] = Field(default_factory=list)
    source: Literal["CITIZEN_PROVIDED", "EVIDENCE_EXTRACTED", "AI_DERIVED", "EXTERNALLY_VERIFIED"] = "CITIZEN_PROVIDED"
    confirmation_status: Literal["UNCONFIRMED", "CONFIRMED", "CONFLICT"] = "UNCONFIRMED"
    externally_verified: bool = False
    ncrp_reference_format_status: Literal["VALID", "INCOMPLETE_LENGTH", "MISSING", "NOT_APPLICABLE"] = "MISSING"


class FinancialCalculationSummary(BaseModel):
    """Exact separated financial metrics — never merges failed attempts into net loss."""

    currency: str = "INR"
    total_raw_records: int = 0
    unique_transactions_count: int = 0
    deduplicated_duplicates_count: int = 0
    gross_unauthorized_debits: float = 0.0
    induced_payments: float = 0.0
    gross_completed_outflow: float = 0.0
    attempted_not_completed: float = 0.0
    failed_amounts: float = 0.0
    pending_amounts: float = 0.0
    refunds_total: float = 0.0
    reversals_total: float = 0.0
    documented_recoveries: float = 0.0
    unverified_claimed_recoveries: float = 0.0
    net_reported_loss: float = 0.0
    citizen_stated_loss: float | None = None
    loss_discrepancy_detected: bool = False
    loss_discrepancy_delta: float = 0.0
    warnings: list[str] = Field(default_factory=list)
    deduplication_notes: list[str] = Field(default_factory=list)


class ScamEventChronologyEntry(BaseModel):
    """Timeline entry separating event time, discovery time, and evidence-received time."""

    event_stage: ChronologyEventStage
    event_time: str | None = None
    discovered_time: str | None = None
    evidence_received_time: str | None = None
    is_approximate: bool = False
    summary: str
    source_evidence_ref: str | None = None


class OnlineFraudReadiness(BaseModel):
    """Seven independent readiness assessments for Online Fraud grievances."""

    subcategory_code: str
    schema_version: str = ONLINE_FRAUD_SCHEMA_VERSION
    internal_registration_ready: bool = False
    subcategory_completeness_pct: float = 0.0
    financial_transaction_completeness: Literal[
        "NOT_APPLICABLE_NO_LOSS",
        "INCOMPLETE",
        "PARTIAL",
        "COMPLETE",
    ] = "INCOMPLETE"
    evidence_availability: Literal["NONE", "PARTIAL", "ATTACHED"] = "NONE"
    citizen_confirmation_status: Literal["PENDING", "PARTIAL", "CONFIRMED"] = "PENDING"
    optional_investigation_pct: float = 0.0
    ncrp_reporting_readiness: Literal["INCOMPLETE", "PARTIAL", "READY_FOR_MANUAL_SUBMISSION"] = "INCOMPLETE"
    ncrp_narrative_length_chars: int = 0
    ncrp_narrative_meets_200_chars: bool = False
    urgency_advisory: str | None = None
    missing_mandatory: list[str] = Field(default_factory=list)
    missing_conditional_mandatory: list[str] = Field(default_factory=list)
    missing_recommended: list[str] = Field(default_factory=list)
    activated_conditional_fields: list[str] = Field(default_factory=list)
    activated_payment_modules: list[str] = Field(default_factory=list)
    unknown_declared_fields: list[str] = Field(default_factory=list)
    conflicts: list[FieldConflict] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)
    readiness_reasons: list[str] = Field(default_factory=list)
    financial_summary: FinancialCalculationSummary = Field(default_factory=FinancialCalculationSummary)
    is_externally_submitted_to_ncrp: bool = False
