"""Server-side PII, secret, and restricted-domain redaction for Developer Observatory."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

RESTRICTED_DOMAINS = frozenset({"WOMEN_SAFETY", "CHILD_SAFETY"})

_THINK_TAG_RE = re.compile(r"<think>.*?</think>", flags=re.DOTALL | re.IGNORECASE)
_BEARER_RE = re.compile(r"\bBearer\s+[A-Za-z0-9\-._~+/]+=*", flags=re.IGNORECASE)
_AUTH_HEADER_RE = re.compile(r"\b(Authorization\s*[:=]\s*)(?!\[REDACTED)[^\s,;\"']+(?:\s+[^\s,;\"']+)?", flags=re.IGNORECASE)
_KV_SECRET_RE = re.compile(
    r"\b(secret|client_secret|webhook_secret|bot_token|access_token|refresh_token|id_token|api_key|apikey|token|password|passwd|session_secret)\s*([=:])\s*(?:\"[^\"]*\"|'[^']*'|[^\s,;&)\]]+)",
    flags=re.IGNORECASE,
)
_CRED_URL_RE = re.compile(r"\b([a-z][a-z0-9+.\-]*://)([^/\s:@]+):([^/\s@]+)@", flags=re.IGNORECASE)
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{6,}\b")
_API_KEY_RE = re.compile(r"\b(sk_[A-Za-z0-9_-]{8,}|lsv2_[A-Za-z0-9_-]{8,}|AIza[A-Za-z0-9_-]{16,})\b")
_ARGON_HASH_RE = re.compile(r"\$argon2[a-z]*\$[^\s\"']+")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s\-]?)?[6-9]\d{4}[\s\-]?\d{5}(?!\d)")
_AADHAAR_RE = re.compile(r"(?<!CIPHER-)(?<!\d)\d{4}[\s\-]?\d{4}[\s\-]?\d{4}(?!\d)")
_PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
_CARD_RE = re.compile(r"(?<!CIPHER-)(?<!\d)(?:\d[ \-]?){13,19}(?!\d)")
_UPI_RE = re.compile(r"\b[a-zA-Z0-9.\-_]{2,64}@(?:upi|ybl|ibl|axl|okaxis|okhdfcbank|okicici|oksbi|paytm|apl|fbl|kotak|sbi|icici|hdfc)\b", re.IGNORECASE)
_BASE64_BLOB_RE = re.compile(r"\b[A-Za-z0-9+/]{240,}={0,2}\b")

_SENSITIVE_SECRET_KEYS = frozenset(
    {
        "password",
        "passwd",
        "password_hash",
        "cipher_developer_password_hash",
        "secret",
        "session_secret",
        "api_key",
        "api-subscription-key",
        "subscription_key",
        "authorization",
        "cookie",
        "set-cookie",
        "access_token",
        "refresh_token",
        "id_token",
        "service_token",
        "otp",
        "pin",
        "upi_pin",
        "mpin",
        "cvv",
        "cvc",
        "csrf",
        "csrf_token",
        "private_key",
        "bot_token",
        "webhook_secret",
        "hmac_key",
    }
)

_RESTRICTED_NARRATIVE_KEYS = frozenset(
    {
        "complaint_narrative",
        "complaint_text",
        "original_text",
        "original_complaint_text",
        "normalized_text",
        "normalized_complaint_text",
        "raw_transcript",
        "corrected_transcript",
        "transcript",
        "extracted_text",
        "latest_citizen_message",
        "citizen_message",
        "citizen_response",
        "proposed_next_question_text",
        "raw_model_response",
        "raw_model_text",
        "description",
        "victim_details",
        "suspect_details",
        "involved_entities",
        "incident_location",
        "locality",
        "landmark",
        "address",
        "evidence_excerpts",
        "extracted_evidence_excerpts",
        "recent_conversation",
        "user_prompt",
    }
)

_MAX_STRING_LEN = 4000
_MAX_DEPTH = 10


@dataclass
class RedactionResult:
    value: Any
    redaction_applied: bool = False
    redacted_fields: list[str] = field(default_factory=list)
    truncated: bool = False


def is_restricted_domain(domain: str | None) -> bool:
    if not domain:
        return False
    return domain.strip().upper() in RESTRICTED_DOMAINS


def sanitize_text(
    text: str,
    *,
    restricted_domain: bool = False,
    max_len: int = _MAX_STRING_LEN,
) -> tuple[str, bool, bool]:
    """Strip chain-of-thought, secrets, PII, and binary blobs from free text.

    Returns (sanitized_text, changed, truncated).
    """
    if not text:
        return "", False, False
    if restricted_domain:
        return "[REDACTED_RESTRICTED_DOMAIN]", True, False

    original = text
    out = _THINK_TAG_RE.sub("", text)
    out = _CRED_URL_RE.sub(r"\1[REDACTED_CREDENTIALS]@", out)
    out = _AUTH_HEADER_RE.sub(r"\1[REDACTED_AUTH]", out)
    out = _BEARER_RE.sub("Bearer [REDACTED_TOKEN]", out)
    out = _JWT_RE.sub("[REDACTED_JWT]", out)
    out = _ARGON_HASH_RE.sub("[REDACTED_HASH]", out)
    out = _API_KEY_RE.sub("[REDACTED_API_KEY]", out)
    out = _KV_SECRET_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}[REDACTED_SECRET]", out)
    out = _BASE64_BLOB_RE.sub("[REDACTED_BINARY_BLOB]", out)
    out = _UPI_RE.sub("[REDACTED_UPI]", out)
    out = _EMAIL_RE.sub("[REDACTED_EMAIL]", out)
    out = _CARD_RE.sub("[REDACTED_CARD_OR_ACCOUNT]", out)
    out = _AADHAAR_RE.sub("[REDACTED_AADHAAR]", out)
    out = _PAN_RE.sub("[REDACTED_PAN]", out)
    out = _PHONE_RE.sub("[REDACTED_PHONE]", out)

    truncated = False
    if len(out) > max_len:
        out = out[:max_len] + " ...[TRUNCATED]"
        truncated = True

    return out, (out != original), truncated


def _redact_node(
    node: Any,
    *,
    path: str,
    restricted_domain: bool,
    redacted_fields: set[str],
    depth: int,
    state: dict[str, bool],
) -> Any:
    if depth > _MAX_DEPTH:
        state["truncated"] = True
        return "[TRUNCATED_DEPTH]"

    if node is None or isinstance(node, (bool, int, float)):
        return node

    if isinstance(node, (bytes, bytearray)):
        state["changed"] = True
        redacted_fields.add(path or "binary")
        return f"[REDACTED_BINARY_BYTES:{len(node)}]"

    if isinstance(node, str):
        cleaned, changed, truncated = sanitize_text(node, restricted_domain=False)
        if changed:
            state["changed"] = True
            redacted_fields.add(path or "text")
        if truncated:
            state["truncated"] = True
        return cleaned

    if isinstance(node, list):
        if len(node) > 100:
            state["truncated"] = True
            items = node[:100]
            res = [
                _redact_node(
                    item,
                    path=f"{path}[{idx}]",
                    restricted_domain=restricted_domain,
                    redacted_fields=redacted_fields,
                    depth=depth + 1,
                    state=state,
                )
                for idx, item in enumerate(items)
            ]
            res.append(f"[TRUNCATED_{len(node) - 100}_ITEMS]")
            return res
        return [
            _redact_node(
                item,
                path=f"{path}[{idx}]",
                restricted_domain=restricted_domain,
                redacted_fields=redacted_fields,
                depth=depth + 1,
                state=state,
            )
            for idx, item in enumerate(node)
        ]

    if isinstance(node, dict):
        result: dict[str, Any] = {}
        for k, v in node.items():
            key_str = str(k)
            key_lower = key_str.lower()
            child_path = f"{path}.{key_str}" if path else key_str

            if key_lower in _SENSITIVE_SECRET_KEYS:
                state["changed"] = True
                redacted_fields.add(child_path)
                result[key_str] = "[REDACTED_SECRET]"
                continue

            if restricted_domain and key_lower in _RESTRICTED_NARRATIVE_KEYS and v not in (None, "", [], {}):
                state["changed"] = True
                redacted_fields.add(child_path)
                result[key_str] = "[REDACTED_RESTRICTED_DOMAIN]"
                continue

            # Preserve email/name redaction inside authenticated_citizen_readonly block
            if key_lower in {"citizen_name", "citizen_email", "full_name", "email", "phone", "mobile", "mobile_number"} and v not in (None, ""):
                state["changed"] = True
                redacted_fields.add(child_path)
                result[key_str] = "[REDACTED_PII]"
                continue

            result[key_str] = _redact_node(
                v,
                path=child_path,
                restricted_domain=restricted_domain,
                redacted_fields=redacted_fields,
                depth=depth + 1,
                state=state,
            )
        return result

    # Fallback for unexpected objects (dataclasses, Pydantic, datetimes, etc.)
    if hasattr(node, "model_dump"):
        return _redact_node(
            node.model_dump(mode="json"),
            path=path,
            restricted_domain=restricted_domain,
            redacted_fields=redacted_fields,
            depth=depth + 1,
            state=state,
        )
    if hasattr(node, "isoformat"):
        return node.isoformat()
    cleaned, changed, truncated = sanitize_text(str(node), restricted_domain=False)
    if changed:
        state["changed"] = True
        redacted_fields.add(path or "value")
    if truncated:
        state["truncated"] = True
    return cleaned


def redact_payload(
    payload: Any,
    *,
    domain: str | None = None,
    restricted_domain: bool | None = None,
) -> RedactionResult:
    """Redact secrets, PII, hidden CoT, binary blobs, and restricted-domain narratives."""
    if payload is None:
        return RedactionResult(value=None)

    is_restricted = bool(restricted_domain) or is_restricted_domain(domain)
    redacted_fields: set[str] = set()
    state = {"changed": False, "truncated": False}

    cleaned = _redact_node(
        payload,
        path="",
        restricted_domain=is_restricted,
        redacted_fields=redacted_fields,
        depth=0,
        state=state,
    )
    if is_restricted and not state["changed"] and isinstance(cleaned, str) and cleaned:
        cleaned = "[REDACTED_RESTRICTED_DOMAIN]"
        state["changed"] = True
        redacted_fields.add("content")

    return RedactionResult(
        value=cleaned,
        redaction_applied=state["changed"],
        redacted_fields=sorted(redacted_fields),
        truncated=state["truncated"],
    )


def dumps_sanitized_json(
    payload: Any,
    *,
    domain: str | None = None,
    restricted_domain: bool | None = None,
) -> tuple[str | None, dict[str, Any]]:
    """Redact a payload and serialize to JSON string alongside redaction metadata."""
    if payload is None:
        return None, {"redaction_applied": False, "redacted_fields": [], "truncated": False}

    res = redact_payload(payload, domain=domain, restricted_domain=restricted_domain)
    meta = {
        "redaction_applied": res.redaction_applied,
        "redacted_fields": res.redacted_fields,
        "truncated": res.truncated,
    }
    return json.dumps(res.value, ensure_ascii=False, default=str), meta
