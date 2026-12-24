"""Safe, redacted, simulated notification outbox provider (reuses public.delivery_outbox).

External email/WhatsApp delivery is disabled by default. All simulated dispatches are
explicitly labelled 'SIMULATED_SENT' and never contact real external recipients.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


def redact_notification_payload(
    *,
    event_type: str,
    grievance_id: str,
    message: str,
    identity_hiding: bool,
    sensitive: bool,
) -> dict[str, Any]:
    """Apply identity-hiding and sensitive-data redaction before storing outbox payload."""
    safe_msg = message
    if identity_hiding or sensitive:
        safe_msg = (
            f"Update recorded for reference {grievance_id}. "
            "Protected case details are withheld from external notifications; "
            "please sign in to the authorized CIPHER portal."
        )
    return {
        "event_type": event_type,
        "grievance_id": grievance_id,
        "message": safe_msg,
        "template_version": "v1.0",
        "redacted": bool(identity_hiding or sensitive),
        "delivery_mode": "SIMULATED",
    }


async def enqueue_simulated_notification(
    session: AsyncSession,
    *,
    grievance_id: str,
    conversation_id: str,
    event_type: str,
    recipient_ref: str,
    message: str,
    channel: str = "simulated_portal",
    identity_hiding: bool = False,
    sensitive: bool = False,
    idempotency_key: str,
) -> dict[str, Any]:
    """Idempotently record a simulated notification in public.delivery_outbox."""
    existing = (
        await session.execute(
            text("SELECT outbox_id, status FROM public.delivery_outbox WHERE idempotency_key = :idem"),
            {"idem": idempotency_key},
        )
    ).mappings().first()
    if existing:
        return {
            "outbox_id": str(existing["outbox_id"]),
            "status": str(existing["status"]),
            "idempotent_replay": True,
        }

    now_utc = datetime.now(timezone.utc)
    outbox_id = f"outbox-{uuid.uuid4().hex[:14]}"
    payload = redact_notification_payload(
        event_type=event_type,
        grievance_id=grievance_id,
        message=message,
        identity_hiding=identity_hiding,
        sensitive=sensitive,
    )
    await session.execute(
        text(
            """
            INSERT INTO public.delivery_outbox (
                outbox_id, grievance_id, conversation_id, channel, recipient_ref,
                payload_json, idempotency_key, status, attempts, created_at, delivered_at
            ) VALUES (
                :oid, :gid, :cid, :ch, :rec,
                :pjson, :idem, 'SIMULATED_SENT', 1, :now, :now
            )
            """
        ),
        {
            "oid": outbox_id,
            "gid": grievance_id,
            "cid": conversation_id,
            "ch": channel,
            "rec": recipient_ref,
            "pjson": json.dumps(payload),
            "idem": idempotency_key,
            "now": now_utc,
        },
    )
    return {
        "outbox_id": outbox_id,
        "status": "SIMULATED_SENT",
        "idempotent_replay": False,
        "redacted": payload["redacted"],
    }
