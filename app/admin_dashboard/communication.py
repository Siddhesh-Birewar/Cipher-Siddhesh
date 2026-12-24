"""Audited multi-channel citizen communication service (Email/Resend, WhatsApp, Telegram).

Design guarantees:
- Reuses existing `public.delivery_outbox` and immutable `public.audit_events` tables.
- Discovers recipient contact channels strictly from persisted DB fields (never assumes
  a phone number has a Telegram account).
- Never claims WhatsApp or Telegram messages are "delivered" when opening external links;
  records exact status `EXTERNAL_APP_OPENED`.
- Uses Resend API strictly from backend environment variables (`RESEND_API_KEY`,
  `RESEND_FROM_EMAIL`). Never exposes credentials to the frontend.
- Respects RBAC, PII masking (`identity_hiding` + `sensitive_clearance`), and blocks
  live sends to synthetic `.invalid` / `example.com` addresses.
"""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from typing import Any, Literal
from urllib.parse import quote

import httpx
from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin_dashboard.authz import RESTRICTED_DOMAINS, AdminScope

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
TG_USERNAME_RE = re.compile(r"^@?([A-Za-z][A-Za-z0-9_]{4,31})$")
SYNTHETIC_DOMAINS = (".invalid", ".example", ".test", ".localhost")
SYNTHETIC_EXACT_DOMAINS = {"example.com", "example.org", "example.net"}


def _safe_json(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if not raw or not isinstance(raw, str):
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except (TypeError, ValueError):
        return {}


def _is_valid_email(value: str | None) -> bool:
    if not value:
        return False
    return bool(EMAIL_RE.match(value.strip()))


def _is_synthetic_email(value: str | None) -> bool:
    if not value or "@" not in value:
        return False
    domain = value.strip().lower().rsplit("@", 1)[1]
    return domain in SYNTHETIC_EXACT_DOMAINS or any(domain.endswith(suf) for suf in SYNTHETIC_DOMAINS)


def _mask_email(value: str | None) -> str | None:
    if not value or "@" not in value:
        return None
    local, domain = value.strip().split("@", 1)
    if len(local) <= 2:
        return f"{local[0]}***@{domain}"
    return f"{local[:2]}***@{domain}"


def _normalize_phone_digits(raw: str | None) -> str | None:
    if not raw:
        return None
    digits = re.sub(r"\D", "", str(raw))
    if len(digits) == 10 and digits[0] in "6789":
        digits = "91" + digits
    if 10 <= len(digits) <= 15:
        return digits
    return None


def _mask_phone(digits: str | None) -> str | None:
    if not digits:
        return None
    if len(digits) <= 4:
        return "****"
    return f"+{'*' * max(4, len(digits) - 4)}{digits[-4:]}"


def _mask_tg(handle: str | None) -> str | None:
    if not handle:
        return None
    clean = handle.lstrip("@")
    if len(clean) <= 3:
        return "@***"
    return f"@{clean[:2]}***{clean[-1]}" if not clean.isdigit() else f"TG-***{clean[-4:]}"


class CommunicationChannelInfo(BaseModel):
    channel: Literal["email", "whatsapp", "telegram"]
    label: str
    available: bool
    verified: bool = False
    is_synthetic: bool = False
    display_value: str | None = None
    recipient_ref: str | None = None
    external_url: str | None = None
    requires_copy: bool = False
    provider_configured: bool = True
    reason_unavailable: str | None = None


class CommunicationTemplateOut(BaseModel):
    template_id: str
    label: str
    subject: str
    body: str
    is_redacted_for_safety: bool = False


class CommunicationHistoryItem(BaseModel):
    outbox_id: str
    channel: str
    recipient_ref: str
    delivery_status: str
    subject: str | None = None
    body_preview: str | None = None
    template_id: str | None = None
    provider_message_id: str | None = None
    last_error: str | None = None
    admin_actor: str | None = None
    created_at: datetime
    delivered_at: datetime | None = None


class CommunicationContextResponse(BaseModel):
    grievance_id: str
    domain_id: str | None = None
    status_label: str
    complainant_name: str | None = None
    is_sensitive: bool
    identity_hiding: bool
    is_pii_masked: bool
    resend_configured: bool
    can_send: bool
    channels: list[CommunicationChannelInfo]
    templates: list[CommunicationTemplateOut]
    history: list[CommunicationHistoryItem]
    safety_notice: str | None = None


class CommunicationSendRequest(BaseModel):
    channel: Literal["email", "whatsapp", "telegram"]
    template_id: str | None = Field(default=None, max_length=64)
    subject: str | None = Field(default=None, max_length=200)
    message: str = Field(min_length=3, max_length=4000)
    idempotency_key: str | None = Field(default=None, max_length=128)


class CommunicationSendResponse(BaseModel):
    outbox_id: str
    channel: str
    delivery_status: str
    recipient_ref: str
    provider_message_id: str | None = None
    external_url: str | None = None
    message: str
    recorded_at: datetime
    audit_event_recorded: bool = True


EmailSenderFn = Callable[
    [str, str, str, str],  # (to_email, from_email, subject, text_body)
    Awaitable[dict[str, Any]],
]


def _build_templates(
    *,
    grievance_id: str,
    complainant_name: str | None,
    status_label: str,
    safe_neutral: bool,
) -> list[CommunicationTemplateOut]:
    greeting = "Dear Complainant," if safe_neutral or not complainant_name else f"Dear {complainant_name},"
    if safe_neutral:
        notice = (
            f"Protected case details are withheld from external messages. "
            f"Please sign in to the authorized CIPHER portal using reference {grievance_id}."
        )
        return [
            CommunicationTemplateOut(
                template_id="acknowledgement",
                label="Acknowledgement",
                subject=f"Update for CIPHER Reference {grievance_id}",
                body=f"{greeting}\n\nYour submission ({grievance_id}) has been acknowledged and is under authorized review. {notice}\n\nRegards,\nCIPHER Support Team",
                is_redacted_for_safety=True,
            ),
            CommunicationTemplateOut(
                template_id="info_request",
                label="Additional Info Request",
                subject=f"Action requested on CIPHER Reference {grievance_id}",
                body=f"{greeting}\n\nAuthorized reviewers need additional details for reference {grievance_id}. {notice}\n\nRegards,\nCIPHER Support Team",
                is_redacted_for_safety=True,
            ),
            CommunicationTemplateOut(
                template_id="document_request",
                label="Document Request",
                subject=f"Supporting document requested for {grievance_id}",
                body=f"{greeting}\n\nPlease upload the requested supporting record securely inside the authorized CIPHER portal for reference {grievance_id}. Do not send sensitive material over unencrypted chat or email.\n\nRegards,\nCIPHER Support Team",
                is_redacted_for_safety=True,
            ),
            CommunicationTemplateOut(
                template_id="status_update",
                label="Status Update",
                subject=f"Status update for CIPHER Reference {grievance_id}",
                body=f"{greeting}\n\nThere is a new status update recorded for reference {grievance_id}. {notice}\n\nRegards,\nCIPHER Support Team",
                is_redacted_for_safety=True,
            ),
            CommunicationTemplateOut(
                template_id="resolution_notice",
                label="Resolution Notification",
                subject=f"Resolution update for CIPHER Reference {grievance_id}",
                body=f"{greeting}\n\nA resolution update has been recorded for reference {grievance_id}. {notice}\n\nRegards,\nCIPHER Support Team",
                is_redacted_for_safety=True,
            ),
        ]

    return [
        CommunicationTemplateOut(
            template_id="acknowledgement",
            label="Acknowledgement",
            subject=f"Acknowledgement: Grievance {grievance_id}",
            body=(
                f"{greeting}\n\nYour grievance ({grievance_id}) has been received and logged for review "
                f"in the CIPHER system (Current Status: {status_label}). We will keep you informed of progress.\n\n"
                f"Regards,\nCIPHER Grievance Desk"
            ),
        ),
        CommunicationTemplateOut(
            template_id="info_request",
            label="Additional Info Request",
            subject=f"Additional Information Needed: {grievance_id}",
            body=(
                f"{greeting}\n\nTo continue reviewing your grievance ({grievance_id}), we kindly request "
                f"the following additional details:\n- [Specify details needed]\n\n"
                f"Please share your response through the authorized CIPHER portal or reply with your reference ID.\n\n"
                f"Regards,\nCIPHER Grievance Desk"
            ),
        ),
        CommunicationTemplateOut(
            template_id="document_request",
            label="Document Request",
            subject=f"Supporting Documents Requested: {grievance_id}",
            body=(
                f"{greeting}\n\nPlease upload the following supporting document(s) for grievance {grievance_id} "
                f"through your authorized CIPHER portal:\n- [Specify document / screenshot / receipt]\n\n"
                f"Regards,\nCIPHER Grievance Desk"
            ),
        ),
        CommunicationTemplateOut(
            template_id="status_update",
            label="Status Update",
            subject=f"Status Update: Grievance {grievance_id}",
            body=(
                f"{greeting}\n\nYour grievance ({grievance_id}) is currently marked as '{status_label}'. "
                f"Our team is actively reviewing the recorded details and will update you on the next step.\n\n"
                f"Regards,\nCIPHER Grievance Desk"
            ),
        ),
        CommunicationTemplateOut(
            template_id="resolution_notice",
            label="Resolution Notification",
            subject=f"Resolution Update: Grievance {grievance_id}",
            body=(
                f"{greeting}\n\nYour grievance ({grievance_id}) has been updated to '{status_label}'. "
                f"Please sign in to the CIPHER portal to view the full outcome summary and share your feedback.\n\n"
                f"Regards,\nCIPHER Grievance Desk"
            ),
        ),
    ]


async def _load_grievance_contact_row(
    session: AsyncSession,
    scope: AdminScope,
    grievance_id: str,
) -> tuple[dict[str, Any], bool, bool, bool]:
    """Load grievance + conversation contact fields with strict backend RBAC check."""
    row = (
        await session.execute(
            text(
                """
                SELECT g.grievance_id, g.conversation_id, g.status, g.domain_id,
                       g.citizen_name, g.citizen_email, g.email_verification_status,
                       g.sensitivity_flag, g.originating_channel, g.originating_chat_id,
                       g.provenance_json,
                       c.channel AS conv_channel, c.external_user_id, c.external_chat_id,
                       c.citizen_name AS conv_name, c.citizen_email AS conv_email,
                       c.collected_fields_json
                FROM public.grievances g
                LEFT JOIN public.conversations c ON c.conversation_id = g.conversation_id
                WHERE g.grievance_id = :gid
                """
            ),
            {"gid": grievance_id},
        )
    ).mappings().first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

    dom = str(row["domain_id"]).strip().upper() if row["domain_id"] else None
    is_sensitive = bool(row["sensitivity_flag"]) or (dom in RESTRICTED_DOMAINS)

    # Check latest policy decision for sensitive/identity_hiding flags
    pd = (
        await session.execute(
            text(
                "SELECT sensitive, identity_hiding FROM public.policy_decisions "
                "WHERE grievance_id = :gid ORDER BY created_at DESC LIMIT 1"
            ),
            {"gid": grievance_id},
        )
    ).mappings().first()
    if pd and pd.get("sensitive"):
        is_sensitive = True
    identity_hiding = bool(pd.get("identity_hiding")) if pd else (dom in RESTRICTED_DOMAINS)

    # Access check (404 masking prevents revealing existence of restricted records)
    prov = _safe_json(row.get("provenance_json"))
    assigned_officer = str(prov.get("assigned_officer") or "").strip() or None
    assigned_role = str(prov.get("assigned_role") or "").strip() or None
    direct_handoff = bool(
        assigned_officer
        and (
            assigned_officer.lower() == scope.email.lower()
            or assigned_officer.lower() == f"role:{scope.role.lower()}"
            or (assigned_role and assigned_role.lower() == scope.role.lower())
        )
        and (not is_sensitive or scope.sensitive_clearance)
        and (dom not in RESTRICTED_DOMAINS or scope.sensitive_clearance)
    )
    if not scope.can_access_grievance_row(dom, is_sensitive) and not direct_handoff:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

    hide_pii = identity_hiding and not scope.sensitive_clearance
    return dict(row), is_sensitive, identity_hiding, hide_pii


def _unwrap_scoped_chat_id(raw: str | None) -> str:
    """Strip n8n scoped prefix `channel:external_account_id:raw_chat_id` when present."""
    val = str(raw or "").strip()
    if ":" in val:
        parts = val.split(":", 2)
        if len(parts) == 3 and parts[0].lower() in {"telegram", "whatsapp", "gmail", "web_portal"}:
            return parts[2].strip()
    return val


def _first_non_empty(*values: Any) -> str | None:
    for v in values:
        if v is None:
            continue
        s = str(v).strip()
        if s:
            return s
    return None


def _extract_contacts(
    row: dict[str, Any],
    *,
    hide_pii: bool,
    resend_configured: bool,
) -> list[CommunicationChannelInfo]:
    cf = _safe_json(row.get("collected_fields_json"))
    prov = _safe_json(row.get("provenance_json"))
    orig_ch = str(row.get("originating_channel") or "").strip().lower()
    conv_ch = str(row.get("conv_channel") or "").strip().lower()

    # 1. Email discovery (direct columns + n8n/intake structured aliases)
    raw_email = _first_non_empty(
        row.get("citizen_email"),
        row.get("conv_email"),
        cf.get("citizen_email"),
        cf.get("email"),
        cf.get("complainant_email"),
        cf.get("sender_email"),
        prov.get("citizen_email"),
        prov.get("email"),
    )
    if raw_email and not _is_valid_email(raw_email):
        email_info = CommunicationChannelInfo(
            channel="email",
            label="Email",
            available=False,
            provider_configured=resend_configured,
            reason_unavailable="Recorded email address is invalid.",
        )
    elif raw_email:
        is_syn = _is_synthetic_email(raw_email)
        email_verified = str(row.get("email_verification_status") or "").lower() in {"verified", "confirmed"}
        email_info = CommunicationChannelInfo(
            channel="email",
            label="Email",
            available=not hide_pii and not is_syn,
            verified=email_verified,
            is_synthetic=is_syn,
            display_value=_mask_email(raw_email) if hide_pii else raw_email,
            recipient_ref=_mask_email(raw_email) if hide_pii else raw_email,
            provider_configured=resend_configured,
            reason_unavailable=(
                "Masked under identity-protection policy."
                if hide_pii
                else (
                    "Synthetic test address (.invalid / example) — live sending blocked."
                    if is_syn
                    else ("Resend email provider not configured on backend." if not resend_configured else None)
                )
            ),
        )
    else:
        email_info = CommunicationChannelInfo(
            channel="email",
            label="Email",
            available=False,
            provider_configured=resend_configured,
            reason_unavailable="No email address recorded on this grievance.",
        )

    # 2. WhatsApp discovery (strictly from phone field OR WhatsApp chat ID — never invented)
    wa_phone: str | None = None
    wa_verified = False
    raw_phone = _first_non_empty(
        cf.get("citizen_phone"),
        cf.get("phone"),
        cf.get("mobile"),
        cf.get("mobile_number"),
        cf.get("phone_number"),
        cf.get("contact_number"),
        cf.get("contact_phone"),
        cf.get("whatsapp_number"),
        cf.get("wa_id"),
        prov.get("citizen_phone"),
        prov.get("phone"),
        prov.get("whatsapp_number"),
    )
    if raw_phone:
        wa_phone = _normalize_phone_digits(raw_phone)
    if not wa_phone and (orig_ch == "whatsapp" or conv_ch == "whatsapp"):
        wa_phone = _normalize_phone_digits(
            _unwrap_scoped_chat_id(row.get("originating_chat_id"))
            or _unwrap_scoped_chat_id(row.get("external_user_id"))
            or _unwrap_scoped_chat_id(row.get("external_chat_id"))
        )
        wa_verified = bool(wa_phone)

    if wa_phone:
        is_syn_phone = wa_phone.endswith("000000") or wa_phone.startswith("91000")
        wa_info = CommunicationChannelInfo(
            channel="whatsapp",
            label="WhatsApp",
            available=not hide_pii and not is_syn_phone,
            verified=wa_verified,
            is_synthetic=is_syn_phone,
            display_value=_mask_phone(wa_phone) if hide_pii else f"+{wa_phone}",
            recipient_ref=_mask_phone(wa_phone) if hide_pii else f"+{wa_phone}",
            external_url=None if (hide_pii or is_syn_phone) else f"https://wa.me/{wa_phone}",
            reason_unavailable=(
                "Masked under identity-protection policy."
                if hide_pii
                else ("Synthetic placeholder number — external WhatsApp disabled." if is_syn_phone else None)
            ),
        )
    else:
        wa_info = CommunicationChannelInfo(
            channel="whatsapp",
            label="WhatsApp",
            available=False,
            reason_unavailable="No valid WhatsApp phone number recorded.",
        )

    # 3. Telegram discovery (NEVER assume a phone number has Telegram!)
    tg_username: str | None = None
    tg_chat_id: str | None = None
    raw_tg_user = _first_non_empty(
        cf.get("telegram_username"),
        cf.get("tg_username"),
        prov.get("telegram_username"),
        prov.get("tg_username"),
    )
    if raw_tg_user:
        m = TG_USERNAME_RE.match(raw_tg_user)
        if m:
            tg_username = m.group(1)

    if orig_ch == "telegram" or conv_ch == "telegram":
        cand_ext = _unwrap_scoped_chat_id(row.get("external_user_id"))
        cand_chat = _unwrap_scoped_chat_id(row.get("originating_chat_id")) or _unwrap_scoped_chat_id(
            row.get("external_chat_id")
        )
        if not tg_username and cand_ext:
            m = TG_USERNAME_RE.match(cand_ext)
            if m:
                tg_username = m.group(1)
        if cand_chat and cand_chat.lstrip("-").isdigit():
            tg_chat_id = cand_chat
        elif cand_ext and cand_ext.lstrip("-").isdigit():
            tg_chat_id = cand_ext

    if tg_username or tg_chat_id:
        display_tg = f"@{tg_username}" if tg_username else f"Chat ID {tg_chat_id}"
        tg_url = None if (hide_pii or not tg_username) else f"https://t.me/{tg_username}"
        tg_info = CommunicationChannelInfo(
            channel="telegram",
            label="Telegram",
            available=not hide_pii,
            verified=True,
            display_value=_mask_tg(tg_username or tg_chat_id) if hide_pii else display_tg,
            recipient_ref=_mask_tg(tg_username or tg_chat_id) if hide_pii else display_tg,
            external_url=tg_url,
            requires_copy=not bool(tg_url),
            reason_unavailable="Masked under identity-protection policy." if hide_pii else None,
        )
    else:
        tg_info = CommunicationChannelInfo(
            channel="telegram",
            label="Telegram",
            available=False,
            reason_unavailable="No verified Telegram username or Telegram chat ID recorded (phone numbers are not assumed to have Telegram).",
        )

    return [email_info, wa_info, tg_info]


async def get_communication_context(
    session: AsyncSession,
    settings: Any,
    scope: AdminScope,
    grievance_id: str,
) -> CommunicationContextResponse:
    row, is_sensitive, identity_hiding, hide_pii = await _load_grievance_contact_row(
        session, scope, grievance_id
    )
    resend_key = settings.get_resend_api_key() if settings and hasattr(settings, "get_resend_api_key") else None
    resend_from = getattr(settings, "resend_from_email", None)
    resend_configured = bool(resend_key and resend_from)

    channels = _extract_contacts(row, hide_pii=hide_pii, resend_configured=resend_configured)
    cf_for_name = _safe_json(row.get("collected_fields_json"))
    prov_for_name = _safe_json(row.get("provenance_json"))
    name = (
        None
        if hide_pii
        else _first_non_empty(
            row.get("citizen_name"),
            row.get("conv_name"),
            cf_for_name.get("citizen_name"),
            cf_for_name.get("complainant_name"),
            cf_for_name.get("full_name"),
            cf_for_name.get("name"),
            prov_for_name.get("citizen_name"),
            prov_for_name.get("complainant_name"),
        )
    )
    status_label = str(row.get("status") or "registered").replace("_", " ").title()
    templates = _build_templates(
        grievance_id=grievance_id,
        complainant_name=name,
        status_label=status_label,
        safe_neutral=is_sensitive or identity_hiding,
    )

    hist_rows = (
        await session.execute(
            text(
                """
                SELECT outbox_id, channel, recipient_ref, payload_json, status,
                       provider_message_id, last_error, created_at, delivered_at
                FROM public.delivery_outbox
                WHERE grievance_id = :gid
                ORDER BY created_at DESC
                LIMIT 30
                """
            ),
            {"gid": grievance_id},
        )
    ).mappings().all()

    history: list[CommunicationHistoryItem] = []
    for hr in hist_rows:
        pj = _safe_json(hr.get("payload_json"))
        rec_ref = str(hr["recipient_ref"] or "")
        if hide_pii and "@" in rec_ref:
            rec_ref = _mask_email(rec_ref) or "***"
        elif hide_pii and rec_ref.startswith("+"):
            rec_ref = _mask_phone(re.sub(r"\D", "", rec_ref)) or "***"
        body_prev = str(pj.get("message") or "")[:200] if not hide_pii else "[Redacted — Identity Protection]"
        history.append(
            CommunicationHistoryItem(
                outbox_id=str(hr["outbox_id"]),
                channel=str(hr["channel"]),
                recipient_ref=rec_ref,
                delivery_status=str(hr["status"]),
                subject=str(pj.get("subject")) if pj.get("subject") else None,
                body_preview=body_prev or None,
                template_id=str(pj.get("template_id")) if pj.get("template_id") else None,
                provider_message_id=str(hr["provider_message_id"]) if hr.get("provider_message_id") else None,
                last_error=str(hr["last_error"]) if hr.get("last_error") else None,
                admin_actor=str(pj.get("admin_actor")) if pj.get("admin_actor") else None,
                created_at=hr["created_at"],
                delivered_at=hr.get("delivered_at"),
            )
        )

    safety_notice = (
        "Sensitive / identity-protected grievance: default templates omit case details and advise the citizen to check the authorized CIPHER portal."
        if is_sensitive or identity_hiding
        else None
    )

    return CommunicationContextResponse(
        grievance_id=grievance_id,
        domain_id=str(row["domain_id"]).upper() if row.get("domain_id") else None,
        status_label=status_label,
        complainant_name=name,
        is_sensitive=is_sensitive,
        identity_hiding=identity_hiding,
        is_pii_masked=hide_pii,
        resend_configured=resend_configured,
        can_send=scope.can_mutate and not scope.is_read_only,
        channels=channels,
        templates=templates,
        history=history,
        safety_notice=safety_notice,
    )


async def _send_via_resend(
    to_email: str,
    from_email: str,
    subject: str,
    text_body: str,
    *,
    api_key: str,
    reply_to: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "from": from_email,
        "to": [to_email],
        "subject": subject,
        "text": text_body,
    }
    if reply_to:
        payload["reply_to"] = reply_to
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
        )
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"Resend API returned HTTP {resp.status_code}")
    return resp.json()


async def send_or_log_communication(
    session: AsyncSession,
    settings: Any,
    scope: AdminScope,
    grievance_id: str,
    payload: CommunicationSendRequest,
    *,
    email_sender: EmailSenderFn | None = None,
) -> CommunicationSendResponse:
    row, is_sensitive, identity_hiding, hide_pii = await _load_grievance_contact_row(
        session, scope, grievance_id
    )
    resend_key = settings.get_resend_api_key() if settings and hasattr(settings, "get_resend_api_key") else None
    resend_from = getattr(settings, "resend_from_email", None)
    resend_reply_to = getattr(settings, "resend_reply_to", None)
    resend_configured = bool(resend_key and resend_from)

    channels = {
        c.channel: c
        for c in _extract_contacts(row, hide_pii=hide_pii, resend_configured=resend_configured)
    }
    ch_info = channels[payload.channel]
    if hide_pii:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot send external messages on identity-protected grievances without sensitive clearance.",
        )

    now_utc = datetime.now(timezone.utc)
    outbox_id = f"comm-{uuid.uuid4().hex[:14]}"
    idem = payload.idempotency_key or f"admin-comm:{grievance_id}:{payload.channel}:{uuid.uuid4().hex[:12]}"
    conversation_id = str(row.get("conversation_id") or grievance_id)

    delivery_status = "EXTERNAL_APP_OPENED"
    provider_msg_id: str | None = None
    last_error: str | None = None
    external_url: str | None = ch_info.external_url
    resp_message = ""
    delivered_at: datetime | None = None
    http_error: HTTPException | None = None

    if payload.channel == "email":
        if not ch_info.recipient_ref or not _is_valid_email(ch_info.recipient_ref):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No valid complainant email address is available for this grievance.",
            )
        if ch_info.is_synthetic and email_sender is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Cannot send live email to a synthetic test address (.invalid / example).",
            )
        subject = (payload.subject or f"Update on CIPHER Grievance {grievance_id}").strip()
        if email_sender is not None:
            try:
                res = await email_sender(
                    ch_info.recipient_ref,
                    resend_from or "noreply@cipher.local",
                    subject,
                    payload.message,
                )
                provider_msg_id = str(res.get("id") or "") or None
                delivery_status = "SENT"
                delivered_at = now_utc
                resp_message = "Email dispatched successfully."
            except Exception as exc:
                delivery_status = "FAILED"
                last_error = f"{type(exc).__name__}: {exc}"
                http_error = HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Email provider failed to send the message.",
                )
        elif not resend_configured:
            delivery_status = "NOT_CONFIGURED"
            last_error = "RESEND_API_KEY / RESEND_FROM_EMAIL not configured on backend."
            http_error = HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Email delivery is not configured on the backend (set RESEND_API_KEY and RESEND_FROM_EMAIL).",
            )
        else:
            try:
                res = await _send_via_resend(
                    ch_info.recipient_ref,
                    resend_from,
                    subject,
                    payload.message,
                    api_key=resend_key,
                    reply_to=resend_reply_to,
                )
                provider_msg_id = str(res.get("id") or "") or None
                delivery_status = "SENT"
                delivered_at = now_utc
                resp_message = "Email sent via Resend."
            except Exception as exc:
                delivery_status = "FAILED"
                last_error = f"{type(exc).__name__}: {exc}"
                http_error = HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Resend email delivery failed. Attempt recorded in audit history.",
                )
    elif payload.channel == "whatsapp":
        if not ch_info.available or not ch_info.external_url:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=ch_info.reason_unavailable or "WhatsApp is not available for this grievance.",
            )
        external_url = f"{ch_info.external_url}?text={quote(payload.message)}"
        delivery_status = "EXTERNAL_APP_OPENED"
        resp_message = "WhatsApp conversation link prepared and logged. Delivery is not confirmed automatically."
    else:  # telegram
        if not ch_info.available:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=ch_info.reason_unavailable or "Telegram is not available for this grievance.",
            )
        delivery_status = "EXTERNAL_APP_OPENED"
        resp_message = (
            "Telegram link prepared and logged. Delivery is not confirmed automatically."
            if external_url
            else "Verified Telegram Chat ID logged; copy the message to send via your authorized Telegram desk."
        )

    audit_rec_ref = (
        _mask_email(ch_info.recipient_ref)
        if (is_sensitive or identity_hiding) and ch_info.recipient_ref and "@" in ch_info.recipient_ref
        else (ch_info.recipient_ref or "unavailable")
    )
    outbox_payload = {
        "template_id": payload.template_id,
        "subject": (payload.subject or "").strip() or None,
        "message": (
            "[Redacted — sensitive grievance]"
            if (is_sensitive or identity_hiding)
            else payload.message[:2000]
        ),
        "admin_actor": scope.actor_ref,
        "admin_email": scope.email,
        "redacted": bool(is_sensitive or identity_hiding),
        "delivery_note": (
            "External app opened — delivery not verified"
            if delivery_status == "EXTERNAL_APP_OPENED"
            else None
        ),
    }

    await session.execute(
        text(
            """
            INSERT INTO public.delivery_outbox (
                outbox_id, grievance_id, conversation_id, channel, recipient_ref,
                payload_json, idempotency_key, status, provider_message_id,
                attempts, last_error, created_at, delivered_at
            ) VALUES (
                :oid, :gid, :cid, :ch, :rec,
                :pjson, :idem, :st, :pmid,
                1, :err, :now, :deliv
            )
            """
        ),
        {
            "oid": outbox_id,
            "gid": grievance_id,
            "cid": conversation_id,
            "ch": payload.channel,
            "rec": audit_rec_ref,
            "pjson": json.dumps(outbox_payload),
            "idem": idem,
            "st": delivery_status,
            "pmid": provider_msg_id,
            "err": last_error,
            "now": now_utc,
            "deliv": delivered_at,
        },
    )
    await session.execute(
        text(
            """
            INSERT INTO public.audit_events (
                event_type, conversation_id, grievance_id, actor_ref, details_json, created_at
            ) VALUES (
                :et, :cid, :gid, :ar, :dj, :now
            )
            """
        ),
        {
            "et": f"admin_communication_{payload.channel}",
            "cid": conversation_id,
            "gid": grievance_id,
            "ar": scope.actor_ref,
            "dj": json.dumps(
                {
                    "outbox_id": outbox_id,
                    "channel": payload.channel,
                    "recipient_ref": audit_rec_ref,
                    "template_id": payload.template_id,
                    "delivery_status": delivery_status,
                    "provider_message_id": provider_msg_id,
                    "error": last_error,
                }
            ),
            "now": now_utc,
        },
    )
    await session.commit()

    if http_error is not None:
        raise http_error

    return CommunicationSendResponse(
        outbox_id=outbox_id,
        channel=payload.channel,
        delivery_status=delivery_status,
        recipient_ref=audit_rec_ref,
        provider_message_id=provider_msg_id,
        external_url=external_url,
        message=resp_message,
        recorded_at=now_utc,
        audit_event_recorded=True,
    )
