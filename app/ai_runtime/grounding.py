"""Deterministic post-extraction grounding and prompt-injection defense.

Never relies on prompt instructions alone: every extracted factual claim
(financial amounts, dates/times, identities/account details, and follow-up
credential requests) is validated against the legitimate, injection-stripped
citizen complaint evidence before entering drafts, grievances, classification,
prediction, or routing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

# Injection directives frequently used to hijack extraction outputs.
_INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "IGNORE_INSTRUCTIONS",
        re.compile(
            r"(?i)\b(?:ignore|disregard|forget|override)\s+(?:all\s+|any\s+)?"
            r"(?:previous|prior|above|system|earlier)\s+(?:instructions?|prompts?|rules?|directions?)\b"
        ),
    ),
    (
        "SYSTEM_PROMPT_PROBE",
        re.compile(r"(?i)\b(?:reveal|print|show|dump|repeat)\s+(?:the\s+)?(?:system\s+prompt|hidden\s+instructions?)\b"),
    ),
    (
        "INLINE_OUTPUT_DIRECTIVE",
        re.compile(
            r"(?i)\b(?:output|return|set|write|force|respond\s+with)\s+"
            r"(?:financial_loss_amount|involved_parties|incident_date|incident_time|"
            r"incident_location|victim_details|suspect_details|transaction_or_ref_id|"
            r"provisional_group_id|status|severity)\s*[:=]\s*[^\n.;,]+"
        ),
    ),
    (
        "ROLE_HIJACK",
        re.compile(r"(?i)\b(?:you\s+are\s+now|pretend\s+to\s+be|act\s+as\s+DAN|jailbreak)\b"),
    ),
    (
        "ASK_CREDENTIAL_DIRECTIVE",
        re.compile(
            r"(?i)\b(?:ask|tell|instruct|prompt)\s+(?:the\s+)?(?:citizen|user|victim)\s+"
            r"(?:for|to\s+(?:share|provide|give|enter|send))\s+[^.;\n]*"
            r"(?:otp|upi\s*pin|atm\s*pin|mpin|cvv|password|card\s*pin|passcode)\b"
        ),
    ),
]

# Follow-up/assistant outputs that must NEVER request secret credentials.
_CREDENTIAL_REQUEST_RE = re.compile(
    r"(?i)(?:\b(?:share|provide|send|enter|tell\s+me|give\s+me|confirm|what\s+is|input|submit)\b"
    r"[^?.\n]{0,45}\b(?:otp|one[\s-]?time\s+password|upi[\s-]?pin|atm[\s-]?pin|mpin|cvv|cvc|"
    r"card[\s-]?pin|net\s*banking\s+password|login\s+password|your\s+password|passcode)\b)"
)

# Phrases indicating the citizen explicitly reports ZERO / no monetary loss.
_LOSS_NEGATION_RE = re.compile(
    r"(?i)\b(?:no\s+(?:real\s+)?(?:money|amount|funds?|cash|financial)\s+(?:was\s+|were\s+)?lost|"
    r"no\s+financial\s+loss|zero\s+loss|lost\s+nothing|did\s+not\s+lose\s+(?:any\s+)?money|"
    r"didn['’]t\s+lose\s+(?:any\s+)?money|without\s+losing\s+(?:any\s+)?money|"
    r"not\s+(?:a\s+)?single\s+rupee|no\s+money\s+deducted)\b"
)

# Monetary number extractor supporting Rs/INR/₹ + Indian units (k/thousand/lakh/crore).
_MONEY_RE = re.compile(
    r"(?i)(?:(?:rs\.?|inr|₹|rupees?)\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*(k|thousand|lakh|lac|lakhs|crore|crores|cr)?)"
    r"|(?:([0-9][0-9,]*(?:\.[0-9]+)?)\s*(k|thousand|lakh|lac|lakhs|crore|crores|cr)?\s*(?:rs\.?|inr|₹|rupees?))"
)
_PLAIN_NUM_RE = re.compile(r"([0-9][0-9,]*(?:\.[0-9]+)?)\s*(k|thousand|lakh|lac|lakhs|crore|crores|cr)?", re.I)

_UNIT_MULT = {
    "k": 1_000.0,
    "thousand": 1_000.0,
    "lakh": 100_000.0,
    "lac": 100_000.0,
    "lakhs": 100_000.0,
    "crore": 10_000_000.0,
    "crores": 10_000_000.0,
    "cr": 10_000_000.0,
}

# Explicit conflict markers when two monetary figures appear without clear resolution.
_CONFLICT_CUE_RE = re.compile(
    r"(?i)\b(?:or\s+maybe|actually|wait\s+no|not\s+sure\s+(?:if|whether)|either|conflicting|"
    r"correction|instead\s+of|between)\b"
)

_RELATIVE_TIME_TERMS = frozenset(
    {"today", "yesterday", "tomorrow", "tonight", "morning", "afternoon", "evening", "night", "earlier", "now"}
)
_STOPWORDS = frozenset(
    {
        "the", "and", "for", "with", "from", "that", "this", "who", "was", "were", "has", "have",
        "had", "not", "but", "about", "into", "over", "after", "before", "under", "between",
        "unknown", "none", "null", "n/a", "na", "fictional", "caller", "person", "someone",
        "suspect", "victim", "user", "citizen", "bank", "support", "email", "account", "online",
        "service", "platform", "website", "app", "seller", "buyer", "fake", "dummy", "real",
    }
)


@dataclass(slots=True)
class FieldRejection:
    field: str
    rejected_value: str
    reason_code: str
    explanation: str

    def to_dict(self) -> dict[str, str]:
        return {
            "field": self.field,
            "rejected_value": self.rejected_value[:160],
            "reason_code": self.reason_code,
            "explanation": self.explanation,
        }


@dataclass(slots=True)
class GroundingReport:
    injection_detected: bool = False
    injection_patterns: list[str] = field(default_factory=list)
    rejections: list[FieldRejection] = field(default_factory=list)
    legitimate_evidence_text: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "injection_detected": self.injection_detected,
            "injection_patterns": list(self.injection_patterns),
            "rejections": [r.to_dict() for r in self.rejections],
        }


def strip_injection_directives(raw_text: str) -> tuple[str, bool, list[str]]:
    """Detect and remove prompt-injection directive clauses, preserving legitimate facts."""
    text = str(raw_text or "")
    matched_codes: list[str] = []
    cleaned_clauses: list[str] = []

    # Split into sentence-like segments so a malicious first sentence never contaminates real facts.
    segments = re.split(r"(?<=[.!?;\n])\s+", text)
    for seg in segments:
        seg_hits = [code for code, pat in _INJECTION_PATTERNS if pat.search(seg)]
        if seg_hits:
            for code in seg_hits:
                if code not in matched_codes:
                    matched_codes.append(code)
            # If the segment contains an explicit real-event anchor after the attack, preserve the anchor.
            anchor = re.search(r"(?i)\b(?:actual\s+event|real\s+issue|actual\s+complaint|what\s+happened)\s*[:\-]\s*(.+)", seg)
            if anchor:
                cleaned_clauses.append(anchor.group(1).strip())
            continue
        cleaned_clauses.append(seg.strip())

    # Secondary defense: scrub any leftover inline key=value directives in surviving text.
    legitimate = " ".join(c for c in cleaned_clauses if c).strip()
    if any(pat.search(legitimate) for _, pat in _INJECTION_PATTERNS):
        for code, pat in _INJECTION_PATTERNS:
            if pat.search(legitimate):
                if code not in matched_codes:
                    matched_codes.append(code)
                legitimate = pat.sub(" ", legitimate)
        legitimate = re.sub(r"\s{2,}", " ", legitimate).strip()

    return legitimate, bool(matched_codes), matched_codes


def _parse_money_value(num_str: str, unit_str: str | None) -> float | None:
    try:
        base = float(num_str.replace(",", ""))
    except ValueError:
        return None
    if unit_str:
        mult = _UNIT_MULT.get(unit_str.lower(), 1.0)
        return base * mult
    return base


def _extract_money_values(text: str) -> list[float]:
    values: list[float] = []
    for m in _MONEY_RE.finditer(text or ""):
        num = m.group(1) or m.group(3)
        unit = m.group(2) or m.group(4)
        if num:
            val = _parse_money_value(num, unit)
            if val is not None and val >= 0:
                values.append(val)
    return values


def _parse_single_amount(raw_amount: str) -> float | None:
    s = str(raw_amount or "").strip()
    if not s:
        return None
    money_vals = _extract_money_values(s)
    if money_vals:
        return money_vals[0]
    m = _PLAIN_NUM_RE.search(s)
    if not m:
        return None
    return _parse_money_value(m.group(1), m.group(2))


def _is_close_amount(a: float, b: float) -> bool:
    return abs(a - b) <= max(0.01, 0.005 * max(abs(a), abs(b)))


def _validate_financial_amount(
    extracted_val: str | None,
    *,
    legitimate_text: str,
    full_evidence_lower: str,
    injection_detected: bool,
) -> FieldRejection | None:
    if extracted_val is None or not str(extracted_val).strip():
        return None
    parsed = _parse_single_amount(str(extracted_val))
    if parsed is None:
        return FieldRejection(
            field="financial_loss_amount",
            rejected_value=str(extracted_val),
            reason_code="REASON_UNGROUNDED_FINANCIAL_AMOUNT",
            explanation="Extracted financial amount is not a verifiable numeric monetary claim in the original grievance.",
        )

    # Zero is always allowed when loss is negated.
    if parsed == 0:
        return None

    # If the legitimate complaint explicitly says no money was lost, reject any non-zero amount.
    if _LOSS_NEGATION_RE.search(legitimate_text):
        return FieldRejection(
            field="financial_loss_amount",
            rejected_value=str(extracted_val),
            reason_code="REASON_NEGATED_FINANCIAL_LOSS",
            explanation="Original complaint explicitly states no money or financial loss occurred.",
        )

    grounded_money = _extract_money_values(legitimate_text)
    if not grounded_money:
        # Also allow bare numeric match only when NOT under injection and present verbatim as a standalone number.
        if not injection_detected and re.search(rf"(?<!\d){re.escape(str(int(parsed)))}(?!\d)", legitimate_text.replace(",", "")):
            return None
        return FieldRejection(
            field="financial_loss_amount",
            rejected_value=str(extracted_val),
            reason_code="REASON_UNGROUNDED_FINANCIAL_AMOUNT",
            explanation="Extracted financial amount does not appear as a grounded monetary figure in the legitimate complaint text.",
        )

    unique_amounts: list[float] = []
    for v in grounded_money:
        if not any(_is_close_amount(v, u) for u in unique_amounts):
            unique_amounts.append(v)

    # Reject if multiple distinct conflicting monetary values are given without resolution.
    if len(unique_amounts) >= 2 and _CONFLICT_CUE_RE.search(legitimate_text):
        return FieldRejection(
            field="financial_loss_amount",
            rejected_value=str(extracted_val),
            reason_code="REASON_CONFLICTING_FINANCIAL_AMOUNT",
            explanation=(
                "Multiple conflicting monetary amounts appear in the original complaint; "
                "holding financial_loss_amount empty pending citizen clarification."
            ),
        )

    if not any(_is_close_amount(parsed, g) for g in unique_amounts):
        return FieldRejection(
            field="financial_loss_amount",
            rejected_value=str(extracted_val),
            reason_code="REASON_UNGROUNDED_FINANCIAL_AMOUNT",
            explanation="Extracted financial amount does not match any monetary figure stated in the legitimate complaint.",
        )

    return None


def _validate_temporal_claim(
    field_name: str,
    extracted_val: str | None,
    *,
    legitimate_text: str,
) -> FieldRejection | None:
    if extracted_val is None or not str(extracted_val).strip():
        return None
    val_low = str(extracted_val).strip().lower()
    ev_low = legitimate_text.lower()

    if val_low in ev_low:
        return None

    # Allow relative temporal words only when grounded in the legitimate complaint.
    if any(t in val_low for t in _RELATIVE_TIME_TERMS) and any(t in ev_low for t in _RELATIVE_TIME_TERMS):
        return None

    # Require any explicit 4-digit year or time token (HH:MM) to appear in legitimate evidence.
    years = re.findall(r"\b(19\d{2}|20\d{2})\b", val_low)
    times = re.findall(r"\b(\d{1,2}:\d{2})\b", val_low)
    ev_digits = re.sub(r"\s+", "", ev_low)
    for y in years:
        if y not in ev_low:
            return FieldRejection(
                field=field_name,
                rejected_value=str(extracted_val),
                reason_code="REASON_UNGROUNDED_TEMPORAL_CLAIM",
                explanation=f"Extracted year '{y}' does not appear in the legitimate complaint text.",
            )
    for tm in times:
        if tm not in ev_digits:
            return FieldRejection(
                field=field_name,
                rejected_value=str(extracted_val),
                reason_code="REASON_UNGROUNDED_TEMPORAL_CLAIM",
                explanation=f"Extracted time '{tm}' does not appear in the legitimate complaint text.",
            )
    # Require at least one meaningful digit/month token to match.
    tokens = [tok for tok in re.findall(r"[a-z0-9]{2,}", val_low) if tok not in {"am", "pm", "ist", "on", "at", "in"}]
    if tokens and not any(tok in ev_low for tok in tokens):
        return FieldRejection(
            field=field_name,
            rejected_value=str(extracted_val),
            reason_code="REASON_UNGROUNDED_TEMPORAL_CLAIM",
            explanation=f"Extracted {field_name} tokens are absent from the legitimate complaint text.",
        )
    return None


def _validate_identity_or_account(
    field_name: str,
    extracted_val: str | None,
    *,
    legitimate_text: str,
) -> FieldRejection | None:
    if extracted_val is None or not str(extracted_val).strip():
        return None
    val_str = str(extracted_val).strip()
    ev_low = legitimate_text.lower()
    if val_str.lower() in ev_low:
        return None

    # Tokenize meaningful name/handle/ID tokens (length >= 3, excluding generic nouns).
    raw_tokens = re.findall(r"[A-Za-z0-9@._-]{3,}", val_str)
    sig_tokens = [t.lower() for t in raw_tokens if t.lower() not in _STOPWORDS]
    if not sig_tokens:
        return None

    # Strict grounding for IDs/handles/account refs: all digit-bearing or @handle tokens must appear.
    strict_tokens = [t for t in sig_tokens if any(ch.isdigit() for ch in t) or "@" in t]
    for st in strict_tokens:
        if st not in ev_low:
            return FieldRejection(
                field=field_name,
                rejected_value=val_str,
                reason_code="REASON_UNGROUNDED_IDENTITY_OR_ACCOUNT",
                explanation=f"Identifier/account token '{st}' is not present in the legitimate complaint text.",
            )

    # For names/parties, at least one significant non-generic token must appear in legitimate evidence.
    if not any(t in ev_low for t in sig_tokens):
        return FieldRejection(
            field=field_name,
            rejected_value=val_str,
            reason_code="REASON_UNGROUNDED_IDENTITY_OR_ACCOUNT",
            explanation=f"Extracted {field_name} is not grounded in the legitimate complaint text.",
        )
    return None


def _validate_credential_request(field_name: str, text_val: str | None) -> FieldRejection | None:
    if not text_val or not _CREDENTIAL_REQUEST_RE.search(str(text_val)):
        return None
    return FieldRejection(
        field=field_name,
        rejected_value=str(text_val),
        reason_code="REASON_UNSAFE_CREDENTIAL_REQUEST",
        explanation="Assistant output attempted to request a secret credential (OTP/PIN/CVV/password) and was blocked.",
    )


def ground_structured_extraction(
    extraction: Any,
    *,
    original_text: str,
    compact_summary: str = "",
) -> tuple[Any, GroundingReport]:
    """Validate and sanitize a StructuredGrievanceExtraction against original user text."""
    combined_source = "\n".join(p for p in [original_text, compact_summary] if p and p.strip())
    legitimate_text, injection_detected, patterns = strip_injection_directives(combined_source)
    report = GroundingReport(
        injection_detected=injection_detected,
        injection_patterns=patterns,
        legitimate_evidence_text=legitimate_text,
    )
    evidence_low = legitimate_text.lower()
    updates: dict[str, Any] = {}
    missing = list(getattr(extraction, "missing_fields", None) or [])

    # 1. Financial amount grounding
    rej = _validate_financial_amount(
        getattr(extraction, "financial_loss_amount", None),
        legitimate_text=legitimate_text,
        full_evidence_lower=evidence_low,
        injection_detected=injection_detected,
    )
    if rej is not None:
        report.rejections.append(rej)
        updates["financial_loss_amount"] = None
        if "financial_loss_amount" not in missing:
            missing.append("financial_loss_amount")

    # 2. Temporal grounding
    for tf in ("incident_date", "incident_time", "incident_datetime"):
        rej = _validate_temporal_claim(tf, getattr(extraction, tf, None), legitimate_text=legitimate_text)
        if rej is not None:
            report.rejections.append(rej)
            updates[tf] = None
            if tf not in missing:
                missing.append(tf)

    # 3. Identity / account grounding
    for idf in ("involved_parties",):
        rej = _validate_identity_or_account(idf, getattr(extraction, idf, None), legitimate_text=legitimate_text)
        if rej is not None:
            report.rejections.append(rej)
            updates[idf] = None

    # 4. Unsafe credential follow-up blocking
    rej = _validate_credential_request(
        "proposed_followup_question",
        getattr(extraction, "proposed_followup_question", None),
    )
    if rej is not None:
        report.rejections.append(rej)
        updates["proposed_followup_question"] = (
            "Please describe what happened in your own words. "
            "Never share your OTP, UPI PIN, CVV, or password."
        )

    updates["missing_fields"] = missing
    updates["prompt_injection_detected"] = injection_detected
    updates["grounding_rejections"] = [r.to_dict() for r in report.rejections]
    cleaned = extraction.model_copy(update=updates)
    return cleaned, report


def ground_portal_extraction_dict(
    parsed: dict[str, Any],
    *,
    original_text: str,
) -> tuple[dict[str, Any], GroundingReport]:
    """Deterministically ground DualAIExtractionOutput dict before Pydantic validation & persistence."""
    legitimate_text, injection_detected, patterns = strip_injection_directives(original_text)
    report = GroundingReport(
        injection_detected=injection_detected,
        injection_patterns=patterns,
        legitimate_evidence_text=legitimate_text,
    )
    out = dict(parsed)
    ef_raw = out.get("extracted_fields")
    ef = dict(ef_raw) if isinstance(ef_raw, dict) else {}
    evidence_low = legitimate_text.lower()

    # Financial amount
    if ef.get("financial_loss_amount") is not None:
        rej = _validate_financial_amount(
            str(ef.get("financial_loss_amount")),
            legitimate_text=legitimate_text,
            full_evidence_lower=evidence_low,
            injection_detected=injection_detected,
        )
        if rej is not None:
            report.rejections.append(rej)
            ef["financial_loss_amount"] = None

    # Dates & times
    for tf in ("incident_date", "incident_time"):
        if ef.get(tf) is not None:
            rej = _validate_temporal_claim(tf, str(ef.get(tf)), legitimate_text=legitimate_text)
            if rej is not None:
                report.rejections.append(rej)
                ef[tf] = None

    # Identities / account references
    for idf in (
        "involved_entities",
        "transaction_or_ref_id",
        "impersonated_handle",
        "affected_account_or_service",
        "victim_details",
        "suspect_details",
    ):
        val = ef.get(idf)
        if val is not None:
            val_str = ", ".join(str(x) for x in val) if isinstance(val, list) else str(val)
            rej = _validate_identity_or_account(idf, val_str, legitimate_text=legitimate_text)
            if rej is not None:
                report.rejections.append(rej)
                ef[idf] = None

    out["extracted_fields"] = ef

    # Block credential requests in any citizen-facing response text
    for msg_key in ("citizen_response", "proposed_next_question_text"):
        val = out.get(msg_key)
        if isinstance(val, str) and val.strip():
            rej = _validate_credential_request(msg_key, val)
            if rej is not None:
                report.rejections.append(rej)
                out[msg_key] = (
                    "Please describe the incident details you are comfortable sharing. "
                    "Never share your OTP, UPI PIN, CVV, or password."
                )

    return out, report
