"""Webhook-only reverse proxy for CIPHER n8n staging (127.0.0.1:5680 -> 127.0.0.1:5678).

Strictly forwards only /webhook/* (and optionally /webhook-test/* when N8N_PROXY_ALLOW_TEST=true)
to local n8n. Blocks all editor, REST, API, asset, management, traversal, and malformed paths,
and enforces bounded request-body size limits.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import posixpath
from urllib.parse import unquote

from fastapi import FastAPI, Request, Response
import httpx
import uvicorn

UPSTREAM_BASE = os.getenv("N8N_PROXY_UPSTREAM", "http://127.0.0.1:5678").rstrip("/")
ALLOW_WEBHOOK_TEST = os.getenv("N8N_PROXY_ALLOW_TEST", "false").strip().lower() in {"1", "true", "yes"}
MAX_PROXY_BODY_BYTES = int(os.getenv("N8N_PROXY_MAX_BODY_BYTES", str(22 * 1024 * 1024)))


def _get_whatsapp_secrets() -> tuple[str, str]:
    """Load WhatsApp App Secret and Webhook Verify Token from env or CIPHER Settings."""
    app_secret = os.getenv("WHATSAPP_APP_SECRET", "").strip()
    verify_token = os.getenv("WHATSAPP_WEBHOOK_VERIFY_TOKEN", "").strip()
    if not app_secret or not verify_token:
        try:
            from app.config import Settings

            cfg = Settings()
            if not app_secret and cfg.whatsapp_app_secret is not None:
                app_secret = cfg.whatsapp_app_secret.get_secret_value().strip()
            if not verify_token and cfg.whatsapp_webhook_verify_token is not None:
                verify_token = cfg.whatsapp_webhook_verify_token.get_secret_value().strip()
        except Exception:
            pass
    return app_secret, verify_token


def verify_whatsapp_signature(raw_body: bytes, signature_header: str | None, app_secret: str) -> bool:
    """Verify Meta X-Hub-Signature-256 using constant-time HMAC-SHA256 comparison."""
    if not app_secret or not signature_header:
        return False
    sig = signature_header.strip()
    if not sig.startswith("sha256="):
        return False
    provided_hex = sig[7:].strip().lower()
    if len(provided_hex) != 64:
        return False
    expected_hex = hmac.new(app_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected_hex, provided_hex)

app = FastAPI(title="CIPHER n8n Webhook-Only Reverse Proxy", docs_url=None, redoc_url=None, openapi_url=None)


def _has_malformed_or_traversal_tokens(raw_path: str) -> bool:
    lowered = raw_path.lower()
    if "\\" in raw_path or "\x00" in raw_path or "//" in raw_path:
        return True
    if "%2e" in lowered or "%2f" in lowered or "%5c" in lowered or "%00" in lowered:
        return True
    decoded = unquote(raw_path)
    if "\\" in decoded or "\x00" in decoded or "//" in decoded:
        return True
    segments = [seg for seg in decoded.split("/") if seg]
    if any(seg in {".", ".."} for seg in segments):
        return True
    return False


def is_allowed_webhook_path(path: str, *, allow_test: bool | None = None) -> bool:
    if not path or _has_malformed_or_traversal_tokens(path):
        return False
    normalized = posixpath.normpath("/" + path.lstrip("/"))
    if normalized != "/" + path.lstrip("/") and not path.endswith("/"):
        return False
    use_test = ALLOW_WEBHOOK_TEST if allow_test is None else allow_test
    if normalized == "/webhook" or normalized.startswith("/webhook/"):
        return True
    if use_test and (normalized == "/webhook-test" or normalized.startswith("/webhook-test/")):
        return True
    return False


@app.get("/_proxy/health")
async def proxy_health(request: Request) -> Response:
    # Only allow direct local health checks; block if forwarded from external tunnel.
    client_host = request.client.host if request.client else ""
    if client_host not in {"127.0.0.1", "::1", "testclient"} or "cf-connecting-ip" in request.headers:
        return Response(
            content='{"detail":"Blocked by CIPHER webhook-only proxy"}',
            status_code=403,
            media_type="application/json",
        )
    return Response(
        content='{"status":"ok","proxy":"cipher-n8n-webhook-only","upstream":"127.0.0.1:5678"}',
        status_code=200,
        media_type="application/json",
    )


@app.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"])
async def proxy_webhook(full_path: str, request: Request) -> Response:
    raw_bytes = request.scope.get("raw_path")
    raw_path_str = raw_bytes.decode("latin-1", errors="ignore") if isinstance(raw_bytes, (bytes, bytearray)) else ("/" + full_path.lstrip("/"))
    if not is_allowed_webhook_path(raw_path_str):
        return Response(
            content='{"detail":"Blocked by CIPHER webhook-only proxy"}',
            status_code=403,
            media_type="application/json",
        )

    content_len = request.headers.get("content-length")
    if content_len is not None:
        try:
            if int(content_len) > MAX_PROXY_BODY_BYTES:
                return Response(
                    content='{"detail":"Request body exceeds maximum allowed size."}',
                    status_code=413,
                    media_type="application/json",
                )
        except ValueError:
            return Response(
                content='{"detail":"Invalid Content-Length header."}',
                status_code=400,
                media_type="application/json",
            )

    chunks: list[bytes] = []
    total_bytes = 0
    async for chunk in request.stream():
        total_bytes += len(chunk)
        if total_bytes > MAX_PROXY_BODY_BYTES:
            return Response(
                content='{"detail":"Request body exceeds maximum allowed size."}',
                status_code=413,
                media_type="application/json",
            )
        chunks.append(chunk)
    body = b"".join(chunks)

    req_path = "/" + full_path.lstrip("/")
    app_secret, verify_token = _get_whatsapp_secrets()

    if req_path == "/webhook/whatsapp":
        if request.method == "GET":
            mode = request.query_params.get("hub.mode", "")
            token = request.query_params.get("hub.verify_token", "")
            challenge = request.query_params.get("hub.challenge", "")
            if (
                mode == "subscribe"
                and verify_token
                and challenge
                and hmac.compare_digest(token, verify_token)
            ):
                return Response(content=challenge, status_code=200, media_type="text/plain")
            return Response(
                content='{"detail":"Invalid WhatsApp webhook verification challenge"}',
                status_code=403,
                media_type="application/json",
            )

        if request.method == "POST":
            ctype = (request.headers.get("content-type") or "").lower()
            if "application/json" not in ctype:
                return Response(
                    content='{"detail":"Unsupported Content-Type; expected application/json"}',
                    status_code=415,
                    media_type="application/json",
                )
            sig_header = request.headers.get("x-hub-signature-256")
            if not verify_whatsapp_signature(body, sig_header, app_secret):
                return Response(
                    content='{"detail":"Invalid or missing X-Hub-Signature-256"}',
                    status_code=401,
                    media_type="application/json",
                )
        else:
            return Response(
                content='{"detail":"Method not allowed for WhatsApp webhook"}',
                status_code=405,
                media_type="application/json",
            )

    query = request.url.query
    target_url = f"{UPSTREAM_BASE}{req_path}" + (f"?{query}" if query else "")

    fwd_headers = {
        k: v
        for k, v in request.headers.items()
        if k.lower() not in {"host", "content-length", "connection", "transfer-encoding"}
    }
    client_host = request.client.host if request.client else "127.0.0.1"
    fwd_headers["X-Forwarded-For"] = client_host
    fwd_headers["X-Forwarded-Proto"] = request.headers.get("x-forwarded-proto", "https")
    if "host" in request.headers:
        fwd_headers["X-Forwarded-Host"] = request.headers["host"]

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            upstream = await client.request(
                method=request.method,
                url=target_url,
                headers=fwd_headers,
                content=body,
            )
    except httpx.HTTPError:
        return Response(
            content='{"detail":"Upstream webhook unavailable"}',
            status_code=502,
            media_type="application/json",
        )

    resp_headers = {
        k: v
        for k, v in upstream.headers.items()
        if k.lower() not in {"content-length", "connection", "transfer-encoding", "content-encoding"}
    }
    return Response(content=upstream.content, status_code=upstream.status_code, headers=resp_headers)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=5680, log_level="info")
