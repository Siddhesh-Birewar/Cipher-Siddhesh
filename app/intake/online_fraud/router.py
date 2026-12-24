"""Shared canonical Online Fraud Schema Registry & financial reconciliation API router."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.intake.online_fraud.evaluator import evaluate_online_fraud_completion
from app.intake.online_fraud.financial_engine import calculate_financial_summary
from app.intake.online_fraud.models import (
    ONLINE_FRAUD_SCHEMA_VERSION,
    FinancialTransactionRecord,
)
from app.intake.online_fraud.registry import (
    ONLINE_FRAUD_SCHEMA_REGISTRY,
    list_online_fraud_blueprints,
)

router = APIRouter(prefix="/api/v1/intake/online-fraud", tags=["online-fraud-schema-intake"])


class EvaluateOnlineFraudRequest(BaseModel):
    subcategory_code: str | None = None
    fields: dict[str, Any] = Field(default_factory=dict)
    transactions: list[FinancialTransactionRecord] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    asked_fields: list[str] = Field(default_factory=list)
    language: str = "en"


class ReconcileTransactionsRequest(BaseModel):
    transactions: list[FinancialTransactionRecord] = Field(default_factory=list)
    citizen_stated_loss: float | None = None
    currency: str = "INR"


@router.get("/schemas")
async def get_all_online_fraud_schemas() -> dict[str, Any]:
    blueprints = list_online_fraud_blueprints()
    return {
        "schema_version": ONLINE_FRAUD_SCHEMA_VERSION,
        "primary_domain": "ONLINE_FRAUD",
        "count": len(blueprints),
        "schemas": [bp.model_dump() for bp in blueprints],
    }


@router.get("/schemas/{subcategory_code}")
async def get_one_online_fraud_schema(subcategory_code: str) -> dict[str, Any]:
    norm = subcategory_code.strip().upper()
    if norm not in ONLINE_FRAUD_SCHEMA_REGISTRY:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown Online Fraud subcategory '{subcategory_code}'.",
        )
    return ONLINE_FRAUD_SCHEMA_REGISTRY[norm].model_dump()


@router.post("/evaluate")
async def evaluate_online_fraud_schema(payload: EvaluateOnlineFraudRequest) -> dict[str, Any]:
    bp, readiness, ncrp_pkg, unique_txs = evaluate_online_fraud_completion(
        subcategory_code=payload.subcategory_code,
        fields=payload.fields,
        transactions=payload.transactions,
        evidence_refs=payload.evidence_refs,
        asked_fields=payload.asked_fields,
        language=payload.language,
    )
    return {
        "schema_version": bp.schema_version,
        "subcategory_code": bp.subcategory_code,
        "display_name": bp.display_name,
        "readiness": readiness.model_dump(),
        "ncrp_package": ncrp_pkg.model_dump(),
        "transactions": [t.model_dump() for t in unique_txs],
    }


@router.post("/reconcile-transactions")
async def reconcile_transactions(payload: ReconcileTransactionsRequest) -> dict[str, Any]:
    unique_txs, summary = calculate_financial_summary(
        payload.transactions,
        citizen_stated_loss=payload.citizen_stated_loss,
        currency=payload.currency,
    )
    return {
        "transactions": [t.model_dump() for t in unique_txs],
        "financial_summary": summary.model_dump(),
    }
