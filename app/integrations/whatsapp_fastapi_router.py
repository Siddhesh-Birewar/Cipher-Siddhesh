"""Canonical FastAPI WhatsApp Cloud API webhook ingress (`/api/v1/integrations/whatsapp/webhook`).

Reuses CIPHER's verified constant-time HMAC-SHA256 validator (`verify_meta_signature`) and
credentials loader from `app/integrations/whatsapp_webhook_gateway.py` — zero duplicate logic.
Forwards authenticated raw POST payloads internally to private n8n Workflow 05 (`127.0.0.1:5678/webhook/whatsapp`).
Never logs secrets, tokens, challenges, or citizen complaint contents.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
from collections import deque
from typing import Any

import httpx
from fastapi import APIRouter, Request, Response, status

from app.config import get_settings
from app.integrations.whatsapp_webhook_gateway import (
    _load_env_file_if_needed,
    get_meta_app_secret,
    get_whatsapp_verify_token,
    verify_meta_signature,
)
from app.test_intake.sarvam_client import SarvamClient

logger = logging.getLogger("cipher.whatsapp_fastapi")

router = APIRouter(prefix="/api/v1/integrations/whatsapp", tags=["whatsapp-webhook"])

# Bounded in-memory deduplication ring for fast webhook idempotency (durable dedup also runs in n8n/DB)
_SEEN_MESSAGE_IDS: deque[str] = deque(maxlen=2000)
_SEEN_SET: set[str] = set()


def _get_n8n_whatsapp_url() -> str:
    env_url = os.getenv("N8N_WHATSAPP_WEBHOOK_URL", "").strip()
    if env_url:
        return env_url
    env_map = _load_env_file_if_needed()
    return env_map.get("N8N_WHATSAPP_WEBHOOK_URL", "").strip() or "http://127.0.0.1:5678/webhook/whatsapp"


def _record_message_id_if_new(msg_id: str) -> bool:
    """Return True if msg_id is new, False if duplicate."""
    if not msg_id:
        return True
    if msg_id in _SEEN_SET:
        return False
    if len(_SEEN_MESSAGE_IDS) == _SEEN_MESSAGE_IDS.maxlen:
        oldest = _SEEN_MESSAGE_IDS.popleft()
        _SEEN_SET.discard(oldest)
    _SEEN_MESSAGE_IDS.append(msg_id)
    _SEEN_SET.add(msg_id)
    return True


def _extract_inbound_summary(payload: dict[str, Any]) -> tuple[list[str], int]:
    """Extract inbound Meta message IDs and status update count without logging content."""
    message_ids: list[str] = []
    status_count = 0
    for entry in payload.get("entry") or []:
        if not isinstance(entry, dict):
            continue
        for change in entry.get("changes") or []:
            if not isinstance(change, dict):
                continue
            value = change.get("value") or {}
            if not isinstance(value, dict):
                continue
            for msg in value.get("messages") or []:
                if isinstance(msg, dict) and msg.get("id"):
                    message_ids.append(str(msg["id"]))
            status_count += len(value.get("statuses") or [])
    return message_ids, status_count


def _has_voice_messages(payload: dict[str, Any]) -> bool:
    for entry in payload.get("entry") or []:
        if not isinstance(entry, dict):
            continue
        for change in entry.get("changes") or []:
            if not isinstance(change, dict):
                continue
            value = change.get("value") or {}
            if not isinstance(value, dict):
                continue
            for msg in value.get("messages") or []:
                if isinstance(msg, dict) and str(msg.get("type") or "") in {"audio", "voice"}:
                    return True
    return False


def _clean_audio_mime(raw_mime: str | None) -> tuple[str, str]:
    base = (raw_mime or "audio/ogg").split(";", 1)[0].strip().lower()
    ext_map = {
        "audio/ogg": ".ogg",
        "audio/opus": ".ogg",
        "audio/mpeg": ".mp3",
        "audio/mp3": ".mp3",
        "audio/mp4": ".m4a",
        "audio/aac": ".aac",
        "audio/amr": ".amr",
        "audio/wav": ".wav",
        "audio/x-wav": ".wav",
        "audio/webm": ".webm",
    }
    return base, ext_map.get(base, ".ogg")


def _get_whatsapp_access_token() -> str:
    tok = os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
    if tok:
        return tok
    env_map = _load_env_file_if_needed()
    return env_map.get("WHATSAPP_ACCESS_TOKEN", "").strip()


async def _enrich_voice_messages_with_stt(payload: dict[str, Any]) -> bool:
    """Download WhatsApp audio/voice media and transcribe via Sarvam STT (`saaras:v3`).

    Writes transcript into `msg[mtype]['caption']` so Workflow 05 preserves original
    audio archiving in Supabase Storage while forwarding real transcribed text to WF00.
    Returns True if payload was modified; never logs tokens or transcripts.
    """
    settings = get_settings()
    stt_key = settings.get_sarvam_stt_key()
    wa_token = _get_whatsapp_access_token()
    if not stt_key or not wa_token:
        logger.warning(
            "WhatsApp voice STT skipped: missing config (stt=%s, wa_token=%s)",
            bool(stt_key),
            bool(wa_token),
        )
        return False

    env_map = _load_env_file_if_needed()
    graph_ver = (os.getenv("WHATSAPP_GRAPH_API_VERSION") or env_map.get("WHATSAPP_GRAPH_API_VERSION") or "v27.0").strip()
    max_bytes = int(getattr(settings, "whatsapp_max_media_bytes", 16 * 1024 * 1024) or 16 * 1024 * 1024)
    sarvam = SarvamClient(
        stt_api_key=stt_key,
        llm_api_key=None,
        stt_model=settings.sarvam_stt_model,
        stt_mode=settings.sarvam_stt_mode,
    )

    modified = False
    async with httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=5.0)) as client:
        for entry in payload.get("entry") or []:
            if not isinstance(entry, dict):
                continue
            for change in entry.get("changes") or []:
                if not isinstance(change, dict):
                    continue
                value = change.get("value") or {}
                if not isinstance(value, dict):
                    continue
                for msg in value.get("messages") or []:
                    if not isinstance(msg, dict):
                        continue
                    mtype = str(msg.get("type") or "")
                    if mtype not in {"audio", "voice"}:
                        continue
                    media_obj = msg.get(mtype) or {}
                    if not isinstance(media_obj, dict) or not media_obj.get("id"):
                        continue
                    media_id = str(media_obj["id"])
                    if media_obj.get("caption"):
                        continue
                    try:
                        meta_resp = await client.get(
                            f"https://graph.facebook.com/{graph_ver}/{media_id}",
                            headers={"Authorization": f"Bearer {wa_token}"},
                        )
                        if meta_resp.status_code != 200:
                            logger.warning("WhatsApp media lookup failed (status=%d)", meta_resp.status_code)
                            continue
                        media_url = str((meta_resp.json() or {}).get("url") or "").strip()
                        if not media_url:
                            continue
                        bin_resp = await client.get(
                            media_url,
                            headers={"Authorization": f"Bearer {wa_token}"},
                        )
                        if bin_resp.status_code != 200:
                            logger.warning("WhatsApp media download failed (status=%d)", bin_resp.status_code)
                            continue
                        audio_bytes = bin_resp.content
                        if not audio_bytes or len(audio_bytes) > max_bytes:
                            logger.warning("WhatsApp audio size out of bounds (bytes=%d)", len(audio_bytes))
                            continue
                        clean_mime, ext = _clean_audio_mime(media_obj.get("mime_type"))
                        stt_res, _diag = await sarvam.transcribe_audio(
                            audio_bytes=audio_bytes,
                            filename=f"whatsapp_{media_id[-8:]}{ext}",
                            mime_type=clean_mime,
                            language_code="unknown",
                        )
                        transcript = str(stt_res.get("transcript") or "").strip()
                        detected_lang = str(stt_res.get("language_code") or "").strip()
                        if transcript:
                            media_obj["caption"] = transcript
                            if detected_lang:
                                media_obj["detected_language"] = detected_lang
                            modified = True
                            logger.info(
                                "WhatsApp voice note transcribed (bytes=%d, chars=%d, lang=%s)",
                                len(audio_bytes),
                                len(transcript),
                                detected_lang or "unknown",
                            )
                        else:
                            logger.warning("WhatsApp voice STT returned empty transcript (bytes=%d)", len(audio_bytes))
                    except Exception as exc:
                        logger.warning("WhatsApp voice STT error (%s); forwarding safely", type(exc).__name__)
    return modified


@router.get("/webhook")
async def verify_whatsapp_webhook(request: Request) -> Response:
    """Meta WhatsApp Cloud API GET verification handshake."""
    params = request.query_params
    mode = params.get("hub.mode", "")
    token = params.get("hub.verify_token", "")
    challenge = params.get("hub.challenge", "")

    expected = get_whatsapp_verify_token()
    if not expected:
        logger.warning("WhatsApp GET verify rejected: WHATSAPP_VERIFY_TOKEN not configured")
        return Response(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content="verify_token_unconfigured")

    if mode == "subscribe" and challenge and hmac.compare_digest(token, expected):
        logger.info("WhatsApp webhook GET verification succeeded")
        return Response(content=challenge, status_code=status.HTTP_200_OK, media_type="text/plain")

    logger.warning("WhatsApp webhook GET verification rejected (invalid mode/token)")
    return Response(status_code=status.HTTP_403_FORBIDDEN, content="forbidden")


@router.post("/webhook")
async def receive_whatsapp_webhook(request: Request) -> Response:
    """Meta WhatsApp Cloud API POST ingress with constant-time X-Hub-Signature-256 verification."""
    raw_body = await request.body()
    app_secret = get_meta_app_secret()
    if not app_secret:
        logger.error("WhatsApp POST rejected: META_APP_SECRET/WHATSAPP_APP_SECRET not configured")
        return Response(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content="app_secret_unconfigured")

    sig_header = request.headers.get("x-hub-signature-256")
    if not verify_meta_signature(raw_body, sig_header, app_secret):
        body_hash = hashlib.sha256(raw_body).hexdigest()[:12]
        logger.warning("WhatsApp POST rejected: invalid X-Hub-Signature-256 (body_sha=%s)", body_hash)
        return Response(status_code=status.HTTP_403_FORBIDDEN, content="invalid_signature")

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception:
        return Response(status_code=status.HTTP_400_BAD_REQUEST, content="invalid_json")

    if not isinstance(payload, dict) or payload.get("object") not in {"whatsapp_business_account", None}:
        return Response(status_code=status.HTTP_400_BAD_REQUEST, content="unsupported_object")

    message_ids, status_count = _extract_inbound_summary(payload)
    new_ids = [mid for mid in message_ids if _record_message_id_if_new(mid)]
    if message_ids and not new_ids:
        logger.info("WhatsApp webhook duplicate delivery acknowledged (count=%d)", len(message_ids))
        return Response(
            content=json.dumps({"status": "duplicate_ignored", "duplicate_count": len(message_ids)}),
            status_code=status.HTTP_200_OK,
            media_type="application/json",
        )

    # Enrich WhatsApp voice/audio messages via Sarvam STT before forwarding to private n8n Workflow 05.
    forward_body = raw_body
    stt_enriched = False
    if new_ids and _has_voice_messages(payload):
        if await _enrich_voice_messages_with_stt(payload):
            forward_body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            stt_enriched = True

    # Forward validated payload internally to private n8n Workflow 05 (127.0.0.1:5678/webhook/whatsapp)
    upstream_url = _get_n8n_whatsapp_url()
    forward_status = "skipped_status_only"
    if new_ids or status_count > 0 or not message_ids:
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=4.0)) as client:
                resp = await client.post(
                    upstream_url,
                    content=forward_body,
                    headers={"content-type": "application/json; charset=utf-8" if stt_enriched else request.headers.get("content-type", "application/json")},
                )
            forward_status = f"forwarded_http_{resp.status_code}"
        except Exception as exc:
            logger.warning("WhatsApp forward to n8n failed (%s); acknowledging safely", type(exc).__name__)
            forward_status = f"n8n_unavailable_{type(exc).__name__}"

    return Response(
        content=json.dumps(
            {
                "status": "accepted",
                "new_messages": len(new_ids),
                "status_events": status_count,
                "forward_status": forward_status,
            }
        ),
        status_code=status.HTTP_200_OK,
        media_type="application/json",
    )
