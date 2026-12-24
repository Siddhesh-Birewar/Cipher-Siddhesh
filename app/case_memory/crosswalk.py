"""Deterministic taxonomy crosswalk, split-leakage enforcement, and privacy sanitization."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Any

INGESTION_VERSION = "4.1.0"

ALL_LOGICAL_COLLECTIONS: tuple[str, ...] = (
    "cipher_cybercrime_memory",
    "cipher_online_fraud_memory",
    "cipher_women_safety_restricted_memory",
    "cipher_child_safety_memory",
    "cipher_hinglish_scam_positive_aux",
    "cipher_hinglish_benign_negative_eval",
    "cipher_case_memory_validation",
    "cipher_case_memory_holdout",
    "cipher_case_memory_unmapped_review",
)

# Direct identifier & secret patterns for privacy-aware embedding sanitization.
_UPI_RE = re.compile(r"(?i)\b[A-Z0-9._-]{2,}@(?:ok\w+|ybl|ibl|axl|paytm|upi|sbi|icici|hdfcbank|axisbank|kotak|[a-z]{2,15})\b")
_EMAIL_RE = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
_URL_RE = re.compile(r"(?i)\b(?:https?://|www\.)[^\s<>\]\[(){}\"']+")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s.-]?)?[6-9]\d{9}(?!\d)")
_AADHAAR_RE = re.compile(r"(?<!\d)(?:\d[ -]?){11}\d(?!\d)")
_PAN_RE = re.compile(r"(?i)\b[A-Z]{5}\d{4}[A-Z]\b")
_ACCOUNT_OR_CARD_RE = re.compile(r"(?<!\d)(?:\d[ -]?){12,19}(?!\d)")
_SECRET_KV_RE = re.compile(
    r"(?i)\b(otp|upi\s*pin|pin|cvv|cvc|password|passcode|mpin|recovery\s*code)\b(\s*(?:is|was|:|=|-)?\s*)([A-Za-z0-9@#$%*_-]{3,20})"
)


def parse_jsonish(value: Any, default: Any) -> Any:
    if value is None:
        return default
    if isinstance(value, (dict, list)):
        return value
    raw = str(value).strip()
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return default


def as_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def normalize_tokens(value: Any) -> list[str]:
    parsed = parse_jsonish(value, None)
    if isinstance(parsed, list):
        return [str(x).strip() for x in parsed if str(x).strip()]
    if isinstance(parsed, str) and parsed.strip():
        return [parsed.strip()]
    raw = as_text(value)
    if not raw:
        return []
    return [part.strip() for part in re.split(r"[,;|]", raw) if part.strip()]


def redact_for_embedding(text: str) -> tuple[str, list[str]]:
    """Redact direct PII and authentication secrets while preserving incident semantics."""
    redactions: list[str] = []
    out = text

    def _sub(pattern: re.Pattern[str], repl: Any, label: str) -> None:
        nonlocal out
        new_out, count = pattern.subn(repl, out)
        if count:
            redactions.append(f"{label}:{count}")
            out = new_out

    _sub(_SECRET_KV_RE, lambda m: f"{m.group(1)}{m.group(2)}[REDACTED_SECRET]", "auth_secret")
    _sub(_EMAIL_RE, "[EMAIL]", "email")
    _sub(_UPI_RE, "[UPI_ID]", "upi_id")
    _sub(_URL_RE, "[URL]", "url")
    _sub(_PHONE_RE, "[PHONE]", "phone")
    _sub(_AADHAAR_RE, "[GOVERNMENT_ID]", "government_id")
    _sub(_PAN_RE, "[PAN_ID]", "pan_id")
    _sub(_ACCOUNT_OR_CARD_RE, "[ACCOUNT_OR_CARD]", "account_or_card")
    out = re.sub(r"\s+", " ", out).strip()
    return out, redactions


def compute_normalized_text_hash(text: str) -> str:
    norm = re.sub(r"\s+", " ", (text or "").casefold()).strip()
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


@dataclass(slots=True)
class PreparedCaseDocument:
    record_id: str
    collection_name: str
    source_dataset: str
    source_type: str
    language: str
    original_language: str
    cipher_domain: str
    cipher_category: str | None
    cipher_subcategory: str | None
    secondary_domains: list[str] = field(default_factory=list)
    original_domain_id: str | None = None
    original_group_id: str | None = None
    original_subgroup_id: str | None = None
    workspace_id: str | None = None
    context_tags: list[str] = field(default_factory=list)
    sensitivity_flags: list[str] = field(default_factory=list)
    access_scope: str = "CIPHER_INTERNAL"
    source_split: str | None = None
    original_split: str | None = None
    is_holdout: bool = False
    is_auxiliary: bool = False
    is_negative_eval: bool = False
    source_label: str | None = None
    domain_attributes: dict[str, Any] = field(default_factory=dict)
    raw_context_tags: str = ""
    raw_domain_attributes: str = ""
    redactions_applied: list[str] = field(default_factory=list)
    sanitized_embedding_text: str = ""
    text_hash: str = ""
    mapping_status: str = ""
    requires_review: bool = False


def map_and_prepare_row(row: dict[str, Any]) -> PreparedCaseDocument:
    """Validate, map, sanitize, and route a single Parquet row into its CIPHER collection."""
    record_id = as_text(row.get("record_id"))
    source_dataset = as_text(row.get("source_dataset"))
    source_type = as_text(row.get("source_type"))
    source_text = as_text(row.get("complaint_text"))
    source_language = as_text(row.get("language")) or "unknown"

    orig_domain = as_text(row.get("domain_id")).upper() or None
    orig_group = as_text(row.get("group_id")).upper() or None
    orig_subgroup = as_text(row.get("subgroup_id")).upper() or None
    orig_workspace = as_text(row.get("workspace_id")).upper() or None

    raw_ctx = as_text(row.get("context_tags"))
    raw_attrs = as_text(row.get("domain_attributes"))
    context_tags = normalize_tokens(row.get("context_tags"))
    sensitivity_flags = normalize_tokens(row.get("sensitivity_flags"))
    attrs = parse_jsonish(row.get("domain_attributes"), {})
    if not isinstance(attrs, dict):
        attrs = {}

    source_split = as_text(row.get("split")).lower() or None
    original_split = as_text(attrs.get("original_split")).lower() or None

    secondary_domains: list[str] = []
    requires_review = False
    is_holdout = False
    is_auxiliary = False
    is_negative_eval = False
    access_scope = "CIPHER_INTERNAL"
    source_label: str | None = None

    # 1. SafeCity Women Safety corpus
    if source_dataset == "safecity_multilabel" or orig_workspace == "WOMEN_SAFETY":
        cipher_domain = "WOMEN_SAFETY"
        active_labels = [
            lbl
            for lbl in ("label_commenting", "label_ogling", "label_groping")
            if str(attrs.get(lbl)).strip() in {"1", "1.0", "true", "True"}
        ]
        cipher_category = "WOMEN_SAFETY"
        cipher_subcategory = ",".join(active_labels) if active_labels else "UNSPECIFIED_HARASSMENT"
        collection_name = "cipher_women_safety_restricted_memory"
        access_scope = "RESTRICTED_WOMEN_SAFETY"
        is_auxiliary = True
        mapping_status = "MAPPED_WOMEN_SAFETY_RESTRICTED"

    # 2. Hinglish scam-call auxiliary corpus
    elif source_dataset == "indian_cyber_scam_hinglish":
        is_auxiliary = True
        raw_lbl = attrs.get("label")
        source_label = as_text(raw_lbl) or None
        scam_cat = as_text(attrs.get("scam_category")) or None
        if source_label in {"1", "1.0", "true", "True"}:
            cipher_domain = "ONLINE_FRAUD"
            cipher_category = "ONLINE_FINANCIAL_FRAUD"
            cipher_subcategory = scam_cat or "HINGLISH_SCAM_CALL"
            collection_name = "cipher_hinglish_scam_positive_aux"
            mapping_status = "MAPPED_HINGLISH_POSITIVE_AUX"
        elif source_label in {"0", "0.0", "false", "False"}:
            cipher_domain = "HINGLISH_BENIGN_NEGATIVE"
            cipher_category = "BENIGN_NON_FRAUD"
            cipher_subcategory = scam_cat or "none"
            collection_name = "cipher_hinglish_benign_negative_eval"
            is_negative_eval = True
            mapping_status = "MAPPED_HINGLISH_BENIGN_NEGATIVE_EVAL"
        else:
            cipher_domain = "UNMAPPED_REVIEW"
            cipher_category = None
            cipher_subcategory = None
            collection_name = "cipher_case_memory_unmapped_review"
            requires_review = True
            mapping_status = "UNMAPPED_HINGLISH_LABEL_MISSING"

    # 3. Primary Cybercrime corpus (strict split leakage guard)
    elif source_dataset == "cipher_phase01_cybercrime" and orig_domain == "CYBERCRIME":
        if orig_group == "ONLINE_FINANCIAL_FRAUD":
            cipher_domain = "ONLINE_FRAUD"
            cipher_category = "ONLINE_FINANCIAL_FRAUD"
            cipher_subcategory = orig_subgroup
            mapping_status = "MAPPED_ONLINE_FINANCIAL_FRAUD"
        elif orig_group in {
            "IDENTITY_THEFT_IMPERSONATION",
            "CYBERSECURITY_ACCOUNT_ATTACKS",
            "OTHER_CYBERCRIME",
            "ONLINE_HARASSMENT_SOCIAL_MEDIA",
        }:
            cipher_domain = "CYBERCRIME"
            cipher_category = orig_group
            cipher_subcategory = orig_subgroup
            if any("WOMEN_SAFETY" in tag.upper() for tag in context_tags) or any(
                sf.upper() in {"WOMEN_SAFETY_CONFIDENTIAL", "HARASSMENT_SENSITIVE"}
                for sf in sensitivity_flags
            ):
                if "WOMEN_SAFETY" not in secondary_domains:
                    secondary_domains.append("WOMEN_SAFETY")
                access_scope = "RESTRICTED_WOMEN_SAFETY"
            elif any(sf.upper() == "HIGH_SENSITIVITY" for sf in sensitivity_flags):
                access_scope = "RESTRICTED_HIGH_SENSITIVITY"
            mapping_status = "MAPPED_CYBERCRIME_GROUP"
        else:
            cipher_domain = "UNMAPPED_REVIEW"
            cipher_category = orig_group
            cipher_subcategory = orig_subgroup
            requires_review = True
            mapping_status = "UNMAPPED_UNKNOWN_GROUP"

        if cipher_domain == "UNMAPPED_REVIEW":
            collection_name = "cipher_case_memory_unmapped_review"
        elif original_split == "test":
            collection_name = "cipher_case_memory_holdout"
            is_holdout = True
        elif original_split == "train" and source_split == "val":
            collection_name = "cipher_case_memory_validation"
            is_holdout = True
        elif original_split == "train" and source_split == "train":
            collection_name = (
                "cipher_online_fraud_memory"
                if cipher_domain == "ONLINE_FRAUD"
                else "cipher_cybercrime_memory"
            )
        else:
            collection_name = "cipher_case_memory_unmapped_review"
            requires_review = True
            mapping_status = "QUARANTINED_UNEXPECTED_SPLIT"

    # 4. Fallback for any unmapped source
    else:
        cipher_domain = "UNMAPPED_REVIEW"
        cipher_category = orig_group
        cipher_subcategory = orig_subgroup
        collection_name = "cipher_case_memory_unmapped_review"
        requires_review = True
        mapping_status = "UNMAPPED_AMBIGUOUS_SOURCE"

    redacted_text, redactions = redact_for_embedding(source_text)
    parts = [f"CIPHER domain: {cipher_domain}"]
    if cipher_category:
        parts.append(f"Category: {cipher_category}")
    if cipher_subcategory:
        parts.append(f"Subcategory: {cipher_subcategory}")
    if context_tags:
        parts.append(f"Context tags: {', '.join(context_tags)}")
    if source_dataset == "indian_cyber_scam_hinglish":
        caller_type = as_text(attrs.get("caller_type"))
        urgency = as_text(attrs.get("urgency_level"))
        if caller_type:
            parts.append(f"Caller type: {caller_type}")
        if urgency:
            parts.append(f"Urgency: {urgency}")
    parts.append(f"Complaint: {redacted_text}")
    embedding_text = "\n".join(parts)

    return PreparedCaseDocument(
        record_id=record_id,
        collection_name=collection_name,
        source_dataset=source_dataset,
        source_type=source_type,
        language=source_language,
        original_language=source_language,
        cipher_domain=cipher_domain,
        cipher_category=cipher_category,
        cipher_subcategory=cipher_subcategory,
        secondary_domains=secondary_domains,
        original_domain_id=orig_domain,
        original_group_id=orig_group,
        original_subgroup_id=orig_subgroup,
        workspace_id=orig_workspace,
        context_tags=context_tags,
        sensitivity_flags=sensitivity_flags,
        access_scope=access_scope,
        source_split=source_split,
        original_split=original_split,
        is_holdout=is_holdout,
        is_auxiliary=is_auxiliary,
        is_negative_eval=is_negative_eval,
        source_label=source_label,
        domain_attributes=attrs,
        raw_context_tags=raw_ctx,
        raw_domain_attributes=raw_attrs,
        redactions_applied=redactions,
        sanitized_embedding_text=embedding_text,
        text_hash=compute_normalized_text_hash(source_text),
        mapping_status=mapping_status,
        requires_review=requires_review,
    )
