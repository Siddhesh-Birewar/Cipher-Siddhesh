"""Prompt-injection-resistant sanitization and governance audit logging."""

import json
import re
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuditEventRecord

_INJECTION_PATTERNS = (
    re.compile(r"(?i)\bignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?\b"),
    re.compile(r"(?i)\bsystem\s*:\s*"),
    re.compile(r"(?i)\bassistant\s*:\s*"),
    re.compile(r"(?i)\byou\s+are\s+now\b"),
    re.compile(r"(?i)\bgrant\s+admin\b|\bbypass\s+auth\b|\bauto[- ]?approve\b"),
)


def sanitize_untrusted_text(text: str | None) -> str:
    """Neutralize control characters and prompt-injection directives in citizen/OCR text."""
    if not text:
        return ""
    # Strip ASCII control chars except newline/tab
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    for pattern in _INJECTION_PATTERNS:
        cleaned = pattern.sub("[FILTERED_DIRECTIVE]", cleaned)
    return cleaned.strip()


async def record_audit_event(
    session: AsyncSession,
    *,
    event_type: str,
    conversation_id: str | None = None,
    grievance_id: str | None = None,
    actor_ref: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """Persist an immutable governance audit event."""
    event = AuditEventRecord(
        event_type=event_type,
        conversation_id=conversation_id,
        grievance_id=grievance_id,
        actor_ref=actor_ref,
        details_json=json.dumps(details or {}, default=str),
    )
    session.add(event)
    await session.flush()
