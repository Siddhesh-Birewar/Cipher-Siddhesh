"""Centralized failure classification, diagnostic sanitization, and bounded retry scheduling."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.config import Settings

FAILURE_STATES = frozenset(
    {
        "OPEN",
        "RETRY_SCHEDULED",
        "RETRYING",
        "RESOLVED",
        "EXHAUSTED",
        "NEEDS_OPERATOR",
        "CANCELLED",
    }
)

TERMINAL_FAILURE_STATES = frozenset({"RESOLVED", "CANCELLED"})

_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9\-._~+/]+=*"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(authorization\s*[:=]\s*)([^\s,;]+(?:\s+[^\s,;]+)?)"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(x-n8n-service-token\s*[:=]\s*)([^\s,;]+)"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(x-n8n-signature\s*[:=]\s*)([^\s,;]+)"), r"\1[REDACTED]"),
    (re.compile(r"(?i)((?:api[_-]?key|token|secret|password|refresh_token|access_token)\s*[:=]\s*)([^\s,;\"']+)"), r"\1[REDACTED]"),
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{10,}\b"), "[REDACTED_KEY]"),
    (re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"), "[REDACTED_KEY]"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    (re.compile(r"(?<!\d)(?:\+?\d[\d\-\s]{8,}\d)(?!\d)"), "[REDACTED_PHONE]"),
)

_ALLOWED_CONTEXT_KEYS = frozenset(
    {
        "message_id",
        "conversation_id",
        "draft_id",
        "evidence_id",
        "extraction_id",
        "notification_id",
        "delivery_idempotency_key",
        "channel",
        "external_account_id",
        "external_chat_id",
        "external_message_id",
        "http_status",
        "retry_after_seconds",
        "provider",
        "model",
        "node_name",
        "workflow_name",
        "operation_type",
        "attempt_number",
    }
)

_TRANSIENT_CODES = frozenset(
    {
        "TIMEOUT",
        "REQUEST_TIMEOUT",
        "CONNECTION_ERROR",
        "DNS_ERROR",
        "TEMPORARY_UNAVAILABLE",
        "SERVICE_UNAVAILABLE",
        "BAD_GATEWAY",
        "GATEWAY_TIMEOUT",
        "SARVAM_TRANSIENT",
        "PROVIDER_UNAVAILABLE",
        "NETWORK_ERROR",
        "STORAGE_READ_FAILED",
        "EXTRACTION_TIMEOUT",
        "WORKER_RESTART_RECOVERED",
    }
)

_AUTH_CONFIG_CODES = frozenset(
    {
        "UNAUTHORIZED",
        "FORBIDDEN",
        "INVALID_CREDENTIALS",
        "REVOKED_AUTHORIZATION",
        "OAUTH_REVOKED",
        "MISSING_CONFIGURATION",
        "AUTH_FAILED",
    }
)

_VALIDATION_CODES = frozenset(
    {
        "VALIDATION_ERROR",
        "MALFORMED_PAYLOAD",
        "UNSUPPORTED_CONTENT",
        "INVALID_SOURCE_DATA",
        "BAD_REQUEST",
        "NOT_FOUND",
    }
)

_EVIDENCE_PERMANENT_CODES = frozenset(
    {
        "CORRUPT_PDF",
        "ENCRYPTED_PDF",
        "UNSUPPORTED_MEDIA_TYPE",
        "TESSERACT_LANG_PACK_MISSING",
        "TESSERACT_NOT_AVAILABLE",
        "PAGE_LIMIT_EXCEEDED",
        "IMAGE_TOO_LARGE",
        "AUDIO_TOO_LONG",
        "INTEGRITY_MISMATCH",
    }
)

_DUPLICATE_CODES = frozenset({"DUPLICATE", "DUPLICATE_NOOP", "IDEMPOTENT_NOOP", "ALREADY_PROCESSED"})
_OUTBOUND_AMBIGUOUS_CODES = frozenset(
    {"OUTBOUND_AMBIGUOUS", "ACK_LOST", "DELIVERY_UNCERTAIN", "TIMEOUT_AFTER_SEND"}
)


@dataclass(frozen=True, slots=True)
class FailureClassification:
    """Result of centralized failure policy classification."""

    failure_category: str
    retryable: bool
    initial_state: str
    requires_operator: bool
    is_duplicate_noop: bool = False


def sanitize_diagnostic_message(message: str | None, *, max_length: int = 500) -> str:
    """Strip credentials, tokens, PII, and control chars from diagnostic messages."""
    if not message:
        return "Unspecified processing failure."
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\r\n]+", " ", str(message)).strip()
    for pattern, replacement in _SECRET_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    if len(cleaned) > max_length:
        cleaned = cleaned[: max_length - 3].rstrip() + "..."
    return cleaned or "Unspecified processing failure."


def sanitize_safe_context(context: dict[str, Any] | None) -> dict[str, Any]:
    """Filter context metadata through a strict non-sensitive allowlist."""
    if not isinstance(context, dict):
        return {}
    out: dict[str, Any] = {}
    for key in _ALLOWED_CONTEXT_KEYS:
        if key not in context or context[key] is None:
            continue
        val = context[key]
        if isinstance(val, (int, float, bool)):
            out[key] = val
        elif isinstance(val, str):
            out[key] = sanitize_diagnostic_message(val, max_length=256)
    return out


def parse_retry_delays(settings: Settings) -> list[int]:
    """Parse configured exponential backoff delays (defaults: 30s, 2m, 10m)."""
    raw = getattr(settings, "failure_retry_delays_seconds", "30,120,600")
    max_cap = int(getattr(settings, "failure_max_retry_delay_seconds", 1800))
    delays: list[int] = []
    for part in str(raw).split(","):
        part = part.strip()
        if not part:
            continue
        try:
            sec = max(1, min(int(part), max_cap))
            delays.append(sec)
        except ValueError:
            continue
    return delays or [30, 120, 600]


def compute_retry_delay_seconds(
    settings: Settings,
    *,
    attempt_number: int,
    retry_after_seconds: int | None = None,
) -> int:
    """Compute bounded retry delay, respecting provider Retry-After within configured cap."""
    max_cap = int(getattr(settings, "failure_max_retry_delay_seconds", 1800))
    if retry_after_seconds is not None and retry_after_seconds > 0:
        return max(1, min(int(retry_after_seconds), max_cap))
    delays = parse_retry_delays(settings)
    idx = max(0, min(attempt_number - 1, len(delays) - 1))
    return min(delays[idx], max_cap)


def classify_failure(
    *,
    operation_type: str,
    error_code: str,
    diagnostic_message: str | None = None,
    http_status: int | None = None,
    retryable_hint: bool | None = None,
    delivery_ambiguous: bool = False,
    is_duplicate: bool = False,
) -> FailureClassification:
    """Apply CIPHER's centralized failure classification policy."""
    code = (error_code or "UNKNOWN_ERROR").strip().upper()
    msg_lower = (diagnostic_message or "").lower()

    if is_duplicate or code in _DUPLICATE_CODES:
        return FailureClassification(
            failure_category="DUPLICATE_NOOP",
            retryable=False,
            initial_state="RESOLVED",
            requires_operator=False,
            is_duplicate_noop=True,
        )

    if delivery_ambiguous or code in _OUTBOUND_AMBIGUOUS_CODES or (
        operation_type == "outbound_delivery" and ("ambiguous" in msg_lower or "ack lost" in msg_lower)
    ):
        return FailureClassification(
            failure_category="OUTBOUND_AMBIGUOUS",
            retryable=False,
            initial_state="NEEDS_OPERATOR",
            requires_operator=True,
        )

    if http_status == 429 or code in {"RATE_LIMITED", "HTTP_429", "TOO_MANY_REQUESTS"} or "rate limit" in msg_lower:
        return FailureClassification(
            failure_category="RATE_LIMIT",
            retryable=True,
            initial_state="RETRY_SCHEDULED",
            requires_operator=False,
        )

    if (
        http_status in {401, 403}
        or code in _AUTH_CONFIG_CODES
        or any(tok in msg_lower for tok in ("unauthorized", "forbidden", "invalid credential", "revoked", "missing config"))
    ):
        return FailureClassification(
            failure_category="AUTH_CONFIG",
            retryable=False,
            initial_state="NEEDS_OPERATOR",
            requires_operator=True,
        )

    if code in _EVIDENCE_PERMANENT_CODES:
        return FailureClassification(
            failure_category="EVIDENCE_PERMANENT",
            retryable=False,
            initial_state="NEEDS_OPERATOR",
            requires_operator=True,
        )

    if operation_type == "evidence_extraction" and code in {"STORAGE_READ_FAILED", "EXTRACTION_TIMEOUT", "WORKER_RESTART_RECOVERED"}:
        return FailureClassification(
            failure_category="EVIDENCE_TRANSIENT",
            retryable=True,
            initial_state="RETRY_SCHEDULED",
            requires_operator=False,
        )

    if (
        (http_status is not None and 400 <= http_status < 500 and http_status not in {408, 429})
        or code in _VALIDATION_CODES
    ):
        return FailureClassification(
            failure_category="VALIDATION",
            retryable=False,
            initial_state="NEEDS_OPERATOR",
            requires_operator=True,
        )

    if (
        (http_status is not None and http_status >= 500)
        or http_status == 408
        or code in _TRANSIENT_CODES
        or any(tok in msg_lower for tok in ("timeout", "timed out", "connection", "dns", "temporarily unavailable", "502", "503", "504"))
    ):
        return FailureClassification(
            failure_category="TRANSIENT",
            retryable=True,
            initial_state="RETRY_SCHEDULED",
            requires_operator=False,
        )

    if retryable_hint is False:
        return FailureClassification(
            failure_category="VALIDATION",
            retryable=False,
            initial_state="NEEDS_OPERATOR",
            requires_operator=True,
        )

    # Default conservative classification: transient/infrastructure only if explicitly hinted, else operator
    if retryable_hint is True:
        return FailureClassification(
            failure_category="INFRASTRUCTURE",
            retryable=True,
            initial_state="RETRY_SCHEDULED",
            requires_operator=False,
        )

    return FailureClassification(
        failure_category="INFRASTRUCTURE",
        retryable=False,
        initial_state="NEEDS_OPERATOR",
        requires_operator=True,
    )
