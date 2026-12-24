"""Restricted local WhatsApp Cloud API webhook gateway (127.0.0.1:5679 -> 127.0.0.1:5678/webhook/whatsapp).

Exposes ONLY:
  - GET  /webhook/whatsapp  (Meta webhook verification handshake)
  - POST /webhook/whatsapp  (X-Hub-Signature-256 HMAC-SHA256 verified forwarding to n8n)

All other paths return HTTP 404; unsupported methods on /webhook/whatsapp return HTTP 405.
Never logs citizen payloads, media bytes, verification tokens, challenges, or app secrets.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import posixpath
from urllib.parse import unquote

from fastapi import FastAPI, Request, Response
import httpx
import uvicorn

logger = logging.getLogger("cipher.whatsapp_gateway")

GATEWAY_HOST = "127.0.0.1"
GATEWAY_PORT = int(os.getenv("WHATSAPP_GATEWAY_PORT", "5679"))
UPSTREAM_WEBHOOK_URL = os.getenv("WHATSAPP_GATEWAY_UPSTREAM_URL", "http://127.0.0.1:5678/webhook/whatsapp")
MAX_BODY_BYTES = int(os.getenv("WHATSAPP_GATEWAY_MAX_BODY_BYTES", str(5 * 1024 * 1024)))
CONNECT_TIMEOUT_SECONDS = float(os.getenv("WHATSAPP_GATEWAY_CONNECT_TIMEOUT", "5.0"))
READ_TIMEOUT_SECONDS = float(os.getenv("WHATSAPP_GATEWAY_READ_TIMEOUT", "15.0"))
MAX_CONNECT_RETRIES = int(os.getenv("WHATSAPP_GATEWAY_CONNECT_RETRIES", "1"))

_HOP_BY_HOP_AND_UNTRUSTED_HEADERS = frozenset(
    {
        "host",
        "connection",
        "keep-alive",
        "proxy-authenticate",
        "proxy-authorization",
        "te",
        "trailers",
        "transfer-encoding",
        "upgrade",
        "content-length",
        "authorization",
        "cookie",
        "x-hub-signature",
        "x-hub-signature-256",
    }
)


def _load_env_file_if_needed() -> dict[str, str]:
    """Read local .env fallback values without mutating process environment."""
    from pathlib import Path

    env_path = Path(__file__).resolve().parents[2] / ".env"
    values: dict[str, str] = {}
    if not env_path.is_file():
        return values
    try:
        for line in env_path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, val = stripped.split("=", 1)
            values[key.strip()] = val.strip().strip('"')
    except Exception:
        pass
    return values


def get_whatsapp_verify_token() -> str:
    """Return configured verification token (prefers WHATSAPP_WEBHOOK_VERIFY_TOKEN, falls back to WHATSAPP_VERIFY_TOKEN)."""
    tok = (
        os.getenv("WHATSAPP_WEBHOOK_VERIFY_TOKEN", "").strip()
        or os.getenv("WHATSAPP_VERIFY_TOKEN", "").strip()
    )
    if tok:
        return tok
    env_map = _load_env_file_if_needed()
    return (
        env_map.get("WHATSAPP_WEBHOOK_VERIFY_TOKEN", "").strip()
        or env_map.get("WHATSAPP_VERIFY_TOKEN", "").strip()
    )


def get_meta_app_secret() -> str:
    """Return configured META_APP_SECRET (or WHATSAPP_APP_SECRET if META_APP_SECRET is unset)."""
    secret = os.getenv("META_APP_SECRET", "").strip() or os.getenv("WHATSAPP_APP_SECRET", "").strip()
    if secret:
        return secret
    env_map = _load_env_file_if_needed()
    return env_map.get("META_APP_SECRET", "").strip() or env_map.get("WHATSAPP_APP_SECRET", "").strip()


def verify_meta_signature(raw_body: bytes, signature_header: str | None, app_secret: str) -> bool:
    """Verify Meta X-Hub-Signature-256 against exact raw bytes using constant-time HMAC-SHA256."""
    if not app_secret or not signature_header:
        return False
    sig = signature_header.strip()
    if not sig.startswith("sha256="):
        return False
    provided_hex = sig[7:].strip().lower()
    if len(provided_hex) != 64:
        return False
    try:
        bytes.fromhex(provided_hex)
    except ValueError:
        return False
    expected_hex = hmac.new(app_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected_hex, provided_hex)


def is_exact_whatsapp_webhook_path(raw_path: str) -> bool:
    """Allow strictly /webhook/whatsapp without traversal, encoding tricks, or extra segments."""
    if not raw_path or "\\" in raw_path or "\x00" in raw_path or "//" in raw_path:
        return False
    lowered = raw_path.lower()
    if "%2e" in lowered or "%2f" in lowered or "%5c" in lowered or "%00" in lowered:
        return False
    decoded = unquote(raw_path)
    if decoded != "/webhook/whatsapp":
        return False
    if posixpath.normpath(decoded) != "/webhook/whatsapp":
        return False
    return True


def _build_forward_headers(headers: Request.headers.__class__) -> dict[str, str]:
    """Preserve safe content headers while stripping hop-by-hop and untrusted auth/signature headers."""
    forwarded: dict[str, str] = {}
    for k, v in headers.items():
        lk = k.lower()
        if lk in _HOP_BY_HOP_AND_UNTRUSTED_HEADERS:
            continue
        if lk in {"content-type", "content-encoding", "user-agent", "accept"}:
            forwarded[k] = v
    return forwarded


async def _forward_to_n8n(raw_body: bytes, headers: dict[str, str]) -> Response:
    """Forward authenticated raw POST body to local n8n with bounded timeouts and connect-only retries."""
    timeout = httpx.Timeout(
        connect=CONNECT_TIMEOUT_SECONDS,
        read=READ_TIMEOUT_SECONDS,
        write=10.0,
        pool=5.0,
    )
    last_exc: Exception | None = None
    attempts = max(1, MAX_CONNECT_RETRIES + 1)
    async with httpx.AsyncClient(timeout=timeout) as client:
        for _ in range(attempts):
            try:
                upstream_resp = await client.post(UPSTREAM_WEBHOOK_URL, content=raw_body, headers=headers)
                resp_headers = {}
                ctype = upstream_resp.headers.get("content-type")
                if ctype:
                    resp_headers["content-type"] = ctype
                return Response(
                    content=upstream_resp.content,
                    status_code=upstream_resp.status_code,
                    headers=resp_headers,
                )
            except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
                last_exc = exc
                continue
            except httpx.TimeoutException:
                return Response(
                    content='{"detail":"Upstream webhook timeout"}',
                    status_code=504,
                    media_type="application/json",
                )
            except httpx.HTTPError:
                return Response(
                    content='{"detail":"Upstream webhook error"}',
                    status_code=502,
                    media_type="application/json",
                )
    logger.warning("Upstream n8n webhook unreachable: %s", type(last_exc).__name__ if last_exc else "ConnectError")
    return Response(
        content='{"detail":"Upstream webhook unavailable"}',
        status_code=502,
        media_type="application/json",
    )


app = FastAPI(title="CIPHER WhatsApp Webhook Gateway", docs_url=None, redoc_url=None, openapi_url=None)


@app.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"])
async def whatsapp_gateway(full_path: str, request: Request) -> Response:
    raw_bytes = request.scope.get("raw_path")
    raw_path_str = (
        raw_bytes.decode("latin-1", errors="ignore")
        if isinstance(raw_bytes, (bytes, bytearray))
        else ("/" + full_path.lstrip("/"))
    )
    if not is_exact_whatsapp_webhook_path(raw_path_str):
        return Response(content='{"detail":"Not found"}', status_code=404, media_type="application/json")

    if request.method == "GET":
        mode = request.query_params.get("hub.mode", "")
        token = request.query_params.get("hub.verify_token", "")
        challenge = request.query_params.get("hub.challenge", "")
        expected_token = get_whatsapp_verify_token()
        if (
            mode == "subscribe"
            and expected_token
            and challenge
            and hmac.compare_digest(token, expected_token)
        ):
            return Response(content=challenge, status_code=200, media_type="text/plain")
        return Response(content='{"detail":"Forbidden"}', status_code=403, media_type="application/json")

    if request.method != "POST":
        return Response(
            content='{"detail":"Method not allowed"}',
            status_code=405,
            media_type="application/json",
            headers={"Allow": "GET, POST"},
        )

    app_secret = get_meta_app_secret()
    if not app_secret:
        return Response(
            content='{"detail":"Webhook signature verification unavailable"}',
            status_code=401,
            media_type="application/json",
        )

    content_len = request.headers.get("content-length")
    if content_len is not None:
        try:
            if int(content_len) > MAX_BODY_BYTES:
                return Response(
                    content='{"detail":"Payload too large"}',
                    status_code=413,
                    media_type="application/json",
                )
        except ValueError:
            return Response(
                content='{"detail":"Invalid Content-Length"}',
                status_code=400,
                media_type="application/json",
            )

    chunks: list[bytes] = []
    total_bytes = 0
    async for chunk in request.stream():
        total_bytes += len(chunk)
        if total_bytes > MAX_BODY_BYTES:
            return Response(
                content='{"detail":"Payload too large"}',
                status_code=413,
                media_type="application/json",
            )
        chunks.append(chunk)
    raw_body = b"".join(chunks)

    sig_header = request.headers.get("x-hub-signature-256")
    if not verify_meta_signature(raw_body, sig_header, app_secret):
        return Response(
            content='{"detail":"Invalid or missing X-Hub-Signature-256"}',
            status_code=401,
            media_type="application/json",
        )

    fwd_headers = _build_forward_headers(request.headers)
    return await _forward_to_n8n(raw_body, fwd_headers)


def main() -> None:
    uvicorn.run(
        "app.integrations.whatsapp_webhook_gateway:app",
        host=GATEWAY_HOST,
        port=GATEWAY_PORT,
        log_level="warning",
        access_log=False,
    )


if __name__ == "__main__":
    main()
