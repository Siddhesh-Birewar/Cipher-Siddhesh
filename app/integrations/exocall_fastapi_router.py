"""Authenticated ExoCall outgoing webhook receiver for post-call CIPHER grievance intake.

Verifies `X-Exocall-Signature` (HMAC-SHA256) using constant-time comparison,
redacts secrets (OTP/PIN/CVV/password/card numbers), enforces explicit confirmation,
and delegates registration + idempotency to `app.intake.voice_agent.service.register_voice_grievance`.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
from typing import Any

from fastapi import APIRouter, HTTPException, Request, status

from app.intake.voice_agent.schemas import VoiceRegistrationRequest
from app.intake.voice_agent.service import redact_secrets, register_voice_grievance

router = APIRouter(prefix="/api/v1/integrations/exocall", tags=["exocall-webhook"])

_CONFIRM_RE = re.compile(
    r"\b(yes|confirm|confirmed|register\s+it|file\s+it|go\s+ahead|submit\s+it|haan|हाँ|होय|पुष्टि)\b",
    re.I,
)
_DECLINE_RE = re.compile(
    r"\b(no|do\s+not\s+register|don't\s+register|cancel|decline|stop|नहीं|नाही|रद्द)\b",
    re.I,
)
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")


from pathlib import Path

def _read_env_fallback(key: str) -> str:
    val = os.environ.get(key, "").strip()
    if val:
        return val
    env_path = Path(__file__).resolve().parents[2] / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s and not s.startswith("#") and "=" in s:
                k, v = s.split("=", 1)
                if k.strip() == key:
                    return v.strip().strip('"')
    return ""


def _get_webhook_secret() -> str:
    """Resolve ExoCall HMAC secret from environment or local .env (prefers dedicated webhook secret)."""
    return (
        _read_env_fallback("EXOCALL_WEBHOOK_SECRET")
        or _read_env_fallback("EXOCALL_API_KEY")
    )


def verify_exocall_signature(raw_body: bytes, provided_sig: str | None, secret: str) -> bool:
    """Constant-time HMAC-SHA256 check supporting `sha256=<hex>` or raw `<hex>`."""
    if not secret or not provided_sig:
        return False
    sig = provided_sig.strip()
    if sig.lower().startswith("sha256="):
        sig = sig[7:].strip()
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig.lower(), expected.lower())


def _infer_domain_and_subcategory(text: str) -> tuple[str, str | None]:
    low = (text or "").lower()
    if any(k in low for k in ("child", "minor", "pocso", "csam", "grooming", "13 year", "kid")):
        return "CHILD_SAFETY", "ONLINE_GROOMING"
    if any(k in low for k in ("woman", "women", "stalk", "harass", "domestic", "molest", "eve teas")):
        return "WOMEN_SAFETY", "CYBERSTALKING"
    if any(k in low for k in ("upi", "fraud", "scam", "money", "deduct", "bank", "payment", "refund")):
        return "ONLINE_FRAUD", "INTERNET_BANKING_FRAUD"
    return "CYBERCRIME", "ACCOUNT_HACKING_AND_UNAUTHORIZED_ACCOUNT_ACCESS"


def _infer_language(text: str) -> str:
    if re.search(r"[\u0900-\u097F]", text or ""):
        if re.search(r"(आहे|नाही|माझे|तुम्ही|मला|तक्रार|नमस्कार)", text or ""):
            return "mr-IN"
        return "hi-IN"
    return "en-IN"


def _is_explicitly_confirmed(data: dict[str, Any], analysis: dict[str, Any], transcript: str) -> bool:
    for src in (analysis, data):
        if "citizen_confirmation" in src:
            return bool(src["citizen_confirmation"])
    # Check only caller lines when transcript has speaker labels
    user_lines = [
        line.split(":", 1)[1].strip()
        for line in (transcript or "").splitlines()
        if line.strip().lower().startswith(("user:", "caller:", "citizen:"))
    ]
    tail = " ".join(user_lines[-3:]) if user_lines else (transcript or "")[-250:]
    if _DECLINE_RE.search(tail):
        return False
    return bool(_CONFIRM_RE.search(tail))


@router.get("/health")
async def exocall_health() -> dict[str, Any]:
    """Safe readiness check (never reveals secrets)."""
    return {
        "status": "ok",
        "provider": "exocall",
        "webhook_secret_configured": bool(_get_webhook_secret()),
        "endpoint": "/api/v1/integrations/exocall/webhook",
    }


@router.post("/webhook")
async def exocall_webhook(request: Request) -> dict[str, Any]:
    """Receive ExoCall `call.completed` / `call.analyzed` events and register confirmed grievances."""
    secret = _get_webhook_secret()
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ExoCall webhook secret is not configured.",
        )

    raw_body = await request.body()
    provided_sig = request.headers.get("X-Exocall-Signature") or request.headers.get("x-exocall-signature")
    if not verify_exocall_signature(raw_body, provided_sig, secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-Exocall-Signature.",
        )

    try:
        payload = await request.json()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON payload.",
        ) from exc

    event = str(payload.get("event") or "").strip().lower()
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload

    # Handle ExoCall webhook connectivity test ("ping") without requiring call_id
    if event in ("ping", "test", "webhook.test"):
        return {
            "ok": True,
            "provider": "exocall",
            "event": event,
            "registered": False,
            "status": "pong",
        }

    call_id = str(data.get("call_id") or payload.get("call_id") or "").strip()

    if not call_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing call_id in ExoCall webhook payload.",
        )

    # Acknowledge call.completed immediately without registering prematurely
    if event in ("call.completed", "call_completed"):
        return {
            "ok": True,
            "event": event,
            "call_id": call_id,
            "registered": False,
            "status": "acknowledged_awaiting_analysis",
        }

    analysis = data.get("call_analysis") if isinstance(data.get("call_analysis"), dict) else {}
    metadata = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}

    transcript_raw = str(data.get("transcript") or "")
    summary_raw = str(analysis.get("call_summary") or data.get("summary") or "")
    transcript_clean, r1 = redact_secrets(transcript_raw)
    summary_clean, r2 = redact_secrets(summary_raw)
    any_redacted = r1 or r2
    combined = f"{summary_clean}\n{transcript_clean}".strip()

    confirmed = _is_explicitly_confirmed(data, analysis, transcript_clean)
    domain_raw = str(analysis.get("domain") or metadata.get("domain") or "").strip()
    sub_raw = analysis.get("subcategory") or metadata.get("subcategory")
    if not domain_raw:
        domain_raw, sub_raw = _infer_domain_and_subcategory(combined)

    email_match = _EMAIL_RE.search(combined)
    email = str(
        analysis.get("email")
        or metadata.get("email")
        or data.get("email")
        or (email_match.group(0) if email_match else "")
    ).strip() or None

    citizen_name = str(
        analysis.get("citizen_name")
        or metadata.get("citizen_name")
        or data.get("citizen_name")
        or "ExoCall Citizen"
    ).strip()
    mobile_number = str(
        data.get("from_number")
        or metadata.get("mobile_number")
        or data.get("mobile_number")
        or ""
    ).strip() or None
    location = str(
        analysis.get("location")
        or metadata.get("location")
        or "India"
    ).strip()

    req = VoiceRegistrationRequest(
        source="VOICE",
        call_id=f"exocall-{call_id}",
        session_id=f"exocall-{call_id}",
        submission_id=f"exocall-{call_id}",
        citizen_language=str(analysis.get("language") or _infer_language(combined)),
        original_complaint=transcript_clean or summary_clean,
        english_complaint=summary_clean or transcript_clean,
        domain=domain_raw,
        subcategory=str(sub_raw) if sub_raw else None,
        citizen_name=citizen_name,
        mobile_number=mobile_number,
        email=email,
        location=location,
        structured_fields={
            "provider": "exocall",
            "exocall_number": os.environ.get("EXOCALL_PHONE_NUMBER", "9429390686"),
            "event": event or "call.analyzed",
            "duration_seconds": data.get("duration_seconds"),
            "disconnection_reason": data.get("disconnection_reason"),
        },
        citizen_confirmation=confirmed,
        call_disconnected_before_confirmation=not confirmed,
    )

    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database session factory is unavailable.",
        )

    async with session_factory() as session:
        result = await register_voice_grievance(session, req)

    out = result.model_dump()
    out["secret_redacted"] = bool(any_redacted or result.secret_redacted)
    return {
        "ok": True,
        "provider": "exocall",
        "event": event or "call.analyzed",
        "call_id": call_id,
        **out,
    }
