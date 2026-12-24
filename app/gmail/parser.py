"""Recursive MIME parser and untrusted-content sanitizer for Gmail API messages."""

import base64
import html
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parseaddr
from typing import Any

from app.governance.security import sanitize_untrusted_text

_SCRIPT_STYLE_RE = re.compile(r"(?is)<(script|style|iframe|object|embed|svg)[^>]*>.*?</\1>")
_EVENT_HANDLER_RE = re.compile(r"(?i)\s+on[a-z]+\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)")
_JS_URI_RE = re.compile(r"(?i)(href|src)\s*=\s*([\"'])\s*javascript:[^\"']*\2")
_TAG_RE = re.compile(r"<[^>]+>")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")


@dataclass
class ParsedAttachmentMeta:
    attachment_id: str
    filename: str
    mime_type: str
    size_bytes: int
    inline_data_b64: str | None = None


@dataclass
class ParsedGmailMessage:
    gmail_message_id: str
    gmail_thread_id: str
    history_id: str | None
    sender_email: str | None
    sender_name: str | None
    sender_verified: bool
    subject: str
    body_text: str
    body_html_sanitized: str | None
    snippet: str | None
    internal_date: datetime | None
    header_date: str | None
    label_ids: list[str] = field(default_factory=list)
    raw_headers: dict[str, str] = field(default_factory=dict)
    attachments: list[ParsedAttachmentMeta] = field(default_factory=list)


def decode_base64url_bytes(data: str) -> bytes:
    """Decode Gmail API base64url-encoded payload into raw bytes."""
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii"))


def _decode_text_bytes(raw: bytes, charset: str | None = None) -> str:
    candidates = [c for c in (charset, "utf-8", "utf-16", "latin-1", "cp1252") if c]
    for enc in candidates:
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("utf-8", errors="replace")


def sanitize_html_fragment(raw_html: str) -> str:
    """Strip executable scripts, styles, event handlers, and javascript: URIs from HTML."""
    cleaned = _SCRIPT_STYLE_RE.sub("", raw_html)
    cleaned = _EVENT_HANDLER_RE.sub("", cleaned)
    cleaned = _JS_URI_RE.sub(r'\1=\2#\2', cleaned)
    return cleaned.strip()


def html_to_plain_text(raw_html: str) -> str:
    """Convert sanitized HTML to readable plain text without executing any markup."""
    cleaned = sanitize_html_fragment(raw_html)
    cleaned = re.sub(r"(?i)<br\s*/?>", "\n", cleaned)
    cleaned = re.sub(r"(?i)</(p|div|li|tr|h[1-6])>", "\n", cleaned)
    text = _TAG_RE.sub(" ", cleaned)
    text = html.unescape(text)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    joined = "\n".join(line for line in lines if line)
    return _MULTI_NEWLINE_RE.sub("\n\n", joined).strip()


def _extract_charset(part: dict[str, Any]) -> str | None:
    headers = part.get("headers") or []
    for header in headers:
        if str(header.get("name", "")).lower() == "content-type":
            val = str(header.get("value", ""))
            match = re.search(r"charset=[\"']?([A-Za-z0-9._-]+)", val, re.IGNORECASE)
            if match:
                return match.group(1)
    return None


def _walk_mime_parts(
    part: dict[str, Any],
    plain_parts: list[str],
    html_parts: list[str],
    attachments: list[ParsedAttachmentMeta],
) -> None:
    mime_type = str(part.get("mimeType") or "").lower()
    filename = str(part.get("filename") or "").strip()
    body = part.get("body") or {}
    attachment_id = body.get("attachmentId")
    data_b64 = body.get("data")
    size_bytes = int(body.get("size") or 0)

    if filename or attachment_id:
        safe_name = filename or f"attachment-{len(attachments) + 1}"
        attachments.append(
            ParsedAttachmentMeta(
                attachment_id=str(attachment_id or ""),
                filename=safe_name,
                mime_type=mime_type or "application/octet-stream",
                size_bytes=size_bytes,
                inline_data_b64=data_b64 if not attachment_id else None,
            )
        )
    elif mime_type == "text/plain" and data_b64:
        raw = decode_base64url_bytes(data_b64)
        plain_parts.append(_decode_text_bytes(raw, _extract_charset(part)))
    elif mime_type == "text/html" and data_b64:
        raw = decode_base64url_bytes(data_b64)
        html_parts.append(_decode_text_bytes(raw, _extract_charset(part)))

    for child in part.get("parts") or []:
        _walk_mime_parts(child, plain_parts, html_parts, attachments)


def parse_gmail_message(raw_message: dict[str, Any]) -> ParsedGmailMessage:
    """Parse a raw Gmail API message resource into a normalized, untrusted-safe structure."""
    payload = raw_message.get("payload") or {}
    headers_list = payload.get("headers") or []
    headers_map: dict[str, str] = {}
    for h in headers_list:
        name = str(h.get("name") or "").strip()
        if name:
            headers_map[name.lower()] = str(h.get("value") or "").strip()

    from_raw = headers_map.get("from", "")
    sender_name, sender_email = parseaddr(from_raw)
    sender_email_clean = sender_email.strip().lower() or None
    sender_name_clean = sanitize_untrusted_text(sender_name.strip())[:255] if sender_name.strip() else None

    subject_raw = headers_map.get("subject", "")
    subject_clean = sanitize_untrusted_text(subject_raw)[:500]

    plain_parts: list[str] = []
    html_parts: list[str] = []
    attachments: list[ParsedAttachmentMeta] = []
    _walk_mime_parts(payload, plain_parts, html_parts, attachments)

    sanitized_html: str | None = None
    if html_parts:
        sanitized_html = sanitize_html_fragment("\n".join(html_parts))

    if plain_parts:
        raw_body = "\n\n".join(p.strip() for p in plain_parts if p.strip())
    elif sanitized_html:
        raw_body = html_to_plain_text(sanitized_html)
    else:
        raw_body = str(raw_message.get("snippet") or "")

    body_text = sanitize_untrusted_text(raw_body)
    snippet_clean = sanitize_untrusted_text(str(raw_message.get("snippet") or ""))[:500] or None

    internal_date: datetime | None = None
    internal_ms = raw_message.get("internalDate")
    if internal_ms is not None:
        try:
            internal_date = datetime.fromtimestamp(int(internal_ms) / 1000.0, tz=timezone.utc)
        except Exception:
            internal_date = None

    kept_headers = {
        k: headers_map[k]
        for k in ("from", "to", "reply-to", "subject", "date", "message-id", "in-reply-to", "references")
        if k in headers_map
    }

    return ParsedGmailMessage(
        gmail_message_id=str(raw_message["id"]),
        gmail_thread_id=str(raw_message.get("threadId") or raw_message["id"]),
        history_id=str(raw_message["historyId"]) if raw_message.get("historyId") is not None else None,
        sender_email=sender_email_clean,
        sender_name=sender_name_clean,
        sender_verified=False,
        subject=subject_clean,
        body_text=body_text,
        body_html_sanitized=sanitized_html,
        snippet=snippet_clean,
        internal_date=internal_date,
        header_date=headers_map.get("date"),
        label_ids=[str(lbl) for lbl in (raw_message.get("labelIds") or [])],
        raw_headers=kept_headers,
        attachments=attachments,
    )
