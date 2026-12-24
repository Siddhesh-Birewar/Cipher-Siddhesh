"""Shared Multimodal Information Fusion and Discrepancy Detection Engine.

Combines citizen chat text, approved voice transcripts, and extracted document/image
evidence into one canonical grievance draft while preserving field-level provenance
and surfacing factual conflicts rather than silently overwriting citizen values.
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field

from app.governance.security import sanitize_untrusted_text

_AMOUNT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d{1,2})?)", re.IGNORECASE),
    re.compile(r"(?:amount|debited|deducted|transferred|loss)\s*(?:of|:)?\s*(?:₹|rs\.?|inr)?\s*([\d,]+(?:\.\d{1,2})?)", re.IGNORECASE),
)
_UTR_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?:UTR|UTR\s*No\.?|Reference\s*(?:No\.?|ID)|Ref\s*(?:No\.?|ID)|Txn\s*ID|Transaction\s*ID|Order\s*ID)\s*[:#\-]?\s*([A-Za-z0-9\-]{6,32})", re.IGNORECASE),
)
_DATE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(\d{4}-\d{2}-\d{2})\b"),
    re.compile(r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b"),
    re.compile(r"\b(\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4})\b", re.IGNORECASE),
)

_PAYMENT_PLATFORMS: tuple[tuple[str, str], ...] = (
    ("google pay", "Google Pay"),
    ("gpay", "Google Pay"),
    ("phonepe", "PhonePe"),
    ("paytm", "Paytm"),
    ("bhim", "BHIM UPI"),
    ("amazon pay", "Amazon Pay"),
    ("hdfc", "HDFC Bank"),
    ("icici", "ICICI Bank"),
    ("sbi", "SBI"),
    ("axis bank", "Axis Bank"),
    ("kotak", "Kotak Mahindra Bank"),
)
_DIGITAL_PLATFORMS: tuple[tuple[str, str], ...] = (
    ("instagram", "Instagram"),
    ("facebook", "Facebook"),
    ("whatsapp", "WhatsApp"),
    ("telegram", "Telegram"),
    ("youtube", "YouTube"),
    ("gmail", "Gmail"),
    ("linkedin", "LinkedIn"),
    ("twitter", "X (Twitter)"),
)


class DiscrepancyItem(BaseModel):
    field_key: str
    existing_value: str
    evidence_value: str
    source_ref: str
    source_language: str
    message: str


class FusionResult(BaseModel):
    fields: dict[str, Any] = Field(default_factory=dict)
    provenance: dict[str, str] = Field(default_factory=dict)
    provenance_details: dict[str, dict[str, str]] = Field(default_factory=dict)
    added_fields: list[str] = Field(default_factory=list)
    discrepancies: list[DiscrepancyItem] = Field(default_factory=list)


def _normalize_amount(raw: str) -> str:
    cleaned = raw.replace(",", "").strip()
    if cleaned.endswith(".00"):
        cleaned = cleaned[:-3]
    return cleaned


def _norm_compare(field_key: str, value: str) -> str:
    val = str(value or "").strip().lower()
    if field_key == "financial_loss_amount":
        val = re.sub(r"[^\d.]", "", val)
        if val.endswith(".00"):
            val = val[:-3]
        return val
    return re.sub(r"\s+", " ", val)


def extract_evidence_candidates(
    text: str,
    *,
    filename: str = "",
    source_language: str = "en",
) -> dict[str, str]:
    """Extract candidate canonical fields safely from untrusted document/OCR/transcript text."""
    safe = sanitize_untrusted_text(text or "")
    if not safe:
        return {}

    candidates: dict[str, str] = {}
    for pat in _AMOUNT_PATTERNS:
        m = pat.search(safe)
        if m:
            amt = _normalize_amount(m.group(1))
            if amt and any(ch.isdigit() for ch in amt):
                candidates["financial_loss_amount"] = amt
                break

    for pat in _UTR_PATTERNS:
        m = pat.search(safe)
        if m:
            ref_id = m.group(1).strip()
            if len(ref_id) >= 6:
                candidates["transaction_or_ref_id"] = ref_id
                break

    low = safe.lower()
    for needle, label in _PAYMENT_PLATFORMS:
        if needle in low:
            candidates["payment_platform"] = label
            break

    for needle, label in _DIGITAL_PLATFORMS:
        if needle in low:
            candidates["platform_name"] = label
            break

    for pat in _DATE_PATTERNS:
        m = pat.search(safe)
        if m:
            candidates["incident_date"] = m.group(1).strip()
            break

    return candidates


def fuse_multimodal_fields(
    existing_fields: dict[str, Any],
    candidates: dict[str, str],
    *,
    existing_provenance: dict[str, str] | None = None,
    existing_provenance_details: dict[str, dict[str, str]] | None = None,
    existing_discrepancies: list[dict[str, Any]] | None = None,
    source_tag: str = "document_extraction",
    source_ref: str = "",
    source_language: str = "en",
) -> FusionResult:
    """Merge extracted multimodal candidates into draft fields without silent overwrites."""
    fields = dict(existing_fields or {})
    provenance = dict(existing_provenance or {})
    prov_details = dict(existing_provenance_details or {})
    added: list[str] = []

    discrepancies: list[DiscrepancyItem] = []
    seen_disc: set[tuple[str, str]] = set()
    for item in existing_discrepancies or []:
        try:
            d = DiscrepancyItem.model_validate(item)
            discrepancies.append(d)
            seen_disc.add((d.field_key, _norm_compare(d.field_key, d.evidence_value)))
        except Exception:
            continue

    for key, cand_val in (candidates or {}).items():
        val = str(cand_val or "").strip()
        if not val:
            continue
        existing = str(fields.get(key) or "").strip()
        if not existing or existing.upper() in {"UNKNOWN", "DECLINED", "NULL"}:
            fields[key] = val
            provenance[key] = f"{source_tag}:{source_ref}" if source_ref else source_tag
            prov_details[key] = {
                "source": source_tag,
                "ref": source_ref,
                "language": source_language,
            }
            added.append(key)
        elif key in {"financial_loss_amount", "transaction_or_ref_id", "incident_date"}:
            if _norm_compare(key, existing) != _norm_compare(key, val):
                sig = (key, _norm_compare(key, val))
                if sig not in seen_disc:
                    seen_disc.add(sig)
                    discrepancies.append(
                        DiscrepancyItem(
                            field_key=key,
                            existing_value=existing,
                            evidence_value=val,
                            source_ref=source_ref,
                            source_language=source_language,
                            message=(
                                f"Captured {key}='{existing}' conflicts with value '{val}' found in "
                                f"evidence '{source_ref or source_tag}'. Please confirm which value is accurate."
                            ),
                        )
                    )

    return FusionResult(
        fields=fields,
        provenance=provenance,
        provenance_details=prov_details,
        added_fields=added,
        discrepancies=discrepancies,
    )
