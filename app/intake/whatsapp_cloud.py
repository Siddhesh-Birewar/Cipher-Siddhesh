"""WhatsApp Cloud API helpers for CIPHER n8n Workflow 05 (reusing shared Sarvam agent)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from app.intake.mandatory_identity import build_whatsapp_phone_candidate
from app.intake.telegram_sarvam_agent import (
    LANGUAGE_CATALOG,
    detect_and_redact_sensitive_input,
    normalize_payment_platform_answer,
    resolve_language_selection,
)

ALLOWED_META_MEDIA_HOSTS = (
    "lookaside.fbsbx.com",
    "graph.facebook.com",
)
ALLOWED_META_MEDIA_SUFFIXES = (
    ".fbsbx.com",
    ".fbcdn.net",
    ".whatsapp.net",
)

STATUS_RANK = {
    "accepted": 1,
    "sent": 2,
    "delivered": 3,
    "read": 4,
    "failed": 99,
}

WINDOW_24H_SECONDS = 24 * 60 * 60


def is_allowed_meta_media_url(url: str) -> bool:
    """Validate that a Meta media download URL uses HTTPS and an official Meta domain."""
    parsed = urlparse((url or "").strip())
    if parsed.scheme != "https" or not parsed.netloc:
        return False
    host = (parsed.hostname or "").lower()
    if host in ALLOWED_META_MEDIA_HOSTS:
        return True
    return any(host.endswith(suf) for suf in ALLOWED_META_MEDIA_SUFFIXES)


def build_whatsapp_language_list(page: int = 1) -> dict[str, Any]:
    """Build a Meta Cloud API interactive list payload for 11 languages (<=10 rows/page)."""
    items = list(LANGUAGE_CATALOG.items())
    if page == 2:
        rows = [
            {
                "id": f"lang:{code}",
                "title": str(meta["native"])[:24],
                "description": str(meta["name"])[:72],
            }
            for code, meta in items[9:]
        ]
        rows.append(
            {
                "id": "lang_page:1",
                "title": "Previous Languages",
                "description": "Back to languages 1-9",
            }
        )
    else:
        rows = [
            {
                "id": f"lang:{code}",
                "title": str(meta["native"])[:24],
                "description": str(meta["name"])[:72],
            }
            for code, meta in items[:9]
        ]
        rows.append(
            {
                "id": "lang_page:2",
                "title": "More Languages",
                "description": "Punjabi, Kannada (Page 2)",
            }
        )
    return {
        "type": "list",
        "body": {
            "text": "Welcome to CIPHER Citizen Intake. Please select your preferred language (or type its name):"
        },
        "action": {
            "button": "Select Language",
            "sections": [
                {
                    "title": f"Languages (Page {2 if page == 2 else 1}/2)",
                    "rows": rows,
                }
            ],
        },
    }


def check_service_window(last_inbound_epoch: int | float | None, now_epoch: int | float) -> tuple[bool, str | None]:
    """Enforce Meta's 24-hour customer-service messaging window."""
    if last_inbound_epoch is None:
        return False, "NO_INBOUND_WINDOW"
    if (float(now_epoch) - float(last_inbound_epoch)) <= WINDOW_24H_SECONDS:
        return True, None
    return False, "WINDOW_EXPIRED_TEMPLATE_REQUIRED"


def should_advance_delivery_status(current_status: str | None, incoming_status: str) -> bool:
    """Prevent out-of-order status notifications from regressing a more advanced valid state."""
    inc = (incoming_status or "").strip().lower()
    if inc not in STATUS_RANK:
        return False
    cur = (current_status or "").strip().lower()
    if not cur or cur not in STATUS_RANK:
        return True
    if cur == "read" and inc in {"sent", "delivered", "accepted"}:
        return False
    if cur == "delivered" and inc in {"sent", "accepted"}:
        return False
    return STATUS_RANK[inc] >= STATUS_RANK[cur]


@dataclass(frozen=True)
class NormalizedWhatsAppEvent:
    kind: str  # "message" | "status" | "unsupported"
    phone_number_id: str
    external_account_id: str
    wamid: str
    wa_id: str | None
    conversation_namespace: str | None
    timestamp: str | None
    message_type: str | None
    text: str
    media_id: str | None
    mime_type: str | None
    filename: str | None
    status: str | None
    initial_evidence_state: str | None
    sensitive_credential_detected: bool
    phone_candidate: dict[str, Any] | None = None


def normalize_whatsapp_webhook(payload: dict[str, Any]) -> list[NormalizedWhatsAppEvent]:
    """Normalize multi-entry/multi-change Meta WhatsApp webhook payloads."""
    events: list[NormalizedWhatsAppEvent] = []
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            field = change.get("field")
            value = change.get("value") or {}
            metadata = value.get("metadata") or {}
            phone_number_id = str(metadata.get("phone_number_id") or "")
            ext_acct = f"whatsapp:{phone_number_id}" if phone_number_id else "whatsapp:unknown"

            if field != "messages":
                events.append(
                    NormalizedWhatsAppEvent(
                        kind="unsupported",
                        phone_number_id=phone_number_id,
                        external_account_id=ext_acct,
                        wamid=f"acct:{entry.get('id', 'unknown')}:{field}",
                        wa_id=None,
                        conversation_namespace=None,
                        timestamp=None,
                        message_type=str(field or "unknown"),
                        text="",
                        media_id=None,
                        mime_type=None,
                        filename=None,
                        status="NEEDS_REVIEW",
                        initial_evidence_state=None,
                        sensitive_credential_detected=False,
                    )
                )
                continue

            for msg in value.get("messages") or []:
                mtype = str(msg.get("type") or "unknown")
                wa_id = str(msg.get("from") or "")
                wamid = str(msg.get("id") or "")
                ts = str(msg.get("timestamp") or "")
                conv_ns = f"whatsapp:{phone_number_id}:{wa_id}" if (phone_number_id and wa_id) else None

                text_val = ""
                media_id = None
                mime_type = None
                filename = None
                ev_state = None

                if mtype == "text":
                    text_val = str((msg.get("text") or {}).get("body") or "")
                elif mtype == "interactive":
                    inter = msg.get("interactive") or {}
                    lr = inter.get("list_reply") or {}
                    br = inter.get("button_reply") or {}
                    text_val = str(lr.get("id") or br.get("id") or lr.get("title") or br.get("title") or "")
                elif mtype == "button":
                    text_val = str((msg.get("button") or {}).get("text") or "")
                elif mtype in {"image", "document", "audio", "voice", "video", "sticker"}:
                    media_obj = msg.get(mtype) or {}
                    media_id = str(media_obj.get("id") or "") or None
                    mime_type = str(media_obj.get("mime_type") or "") or None
                    filename = str(media_obj.get("filename") or "") or None
                    text_val = str(media_obj.get("caption") or "")
                    if mtype in {"image", "document", "audio", "voice"}:
                        ev_state = "STORED_PENDING_REVIEW"
                elif mtype == "location":
                    loc = msg.get("location") or {}
                    text_val = f"Location: {loc.get('latitude')}, {loc.get('longitude')}"

                events.append(
                    NormalizedWhatsAppEvent(
                        kind="message" if mtype in {"text", "interactive", "button", "image", "document", "audio", "voice", "video", "location", "contacts", "sticker"} else "unsupported",
                        phone_number_id=phone_number_id,
                        external_account_id=ext_acct,
                        wamid=wamid,
                        wa_id=wa_id,
                        conversation_namespace=conv_ns,
                        timestamp=ts,
                        message_type=mtype,
                        text=text_val,
                        media_id=media_id,
                        mime_type=mime_type,
                        filename=filename,
                        status=None,
                        initial_evidence_state=ev_state,
                        sensitive_credential_detected=detect_and_redact_sensitive_input(text_val).detected,
                        phone_candidate=build_whatsapp_phone_candidate(wa_id),
                    )
                )

            for st in value.get("statuses") or []:
                events.append(
                    NormalizedWhatsAppEvent(
                        kind="status",
                        phone_number_id=phone_number_id,
                        external_account_id=ext_acct,
                        wamid=str(st.get("id") or ""),
                        wa_id=str(st.get("recipient_id") or "") or None,
                        conversation_namespace=None,
                        timestamp=str(st.get("timestamp") or ""),
                        message_type="status",
                        text="",
                        media_id=None,
                        mime_type=None,
                        filename=None,
                        status=str(st.get("status") or ""),
                        initial_evidence_state=None,
                        sensitive_credential_detected=False,
                    )
                )
    return events


__all__ = [
    "LANGUAGE_CATALOG",
    "NormalizedWhatsAppEvent",
    "build_whatsapp_language_list",
    "check_service_window",
    "is_allowed_meta_media_url",
    "resolve_language_selection",
    "normalize_payment_platform_answer",
    "normalize_whatsapp_webhook",
    "should_advance_delivery_status",
]
