"""Dedicated service-to-service authentication for n8n -> CIPHER FastAPI requests."""

import hashlib
import hmac
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import Header, HTTPException, Request, status
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.db.models import N8nReplayNonceRecord


class N8nBodyCacheMiddleware:
    """Pure ASGI middleware caching bounded raw request body for /api/v1/n8n/* so HMAC works with multipart uploads."""

    def __init__(self, app: ASGIApp, max_body_bytes: int = 22 * 1024 * 1024) -> None:
        self.app = app
        self._max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and str(scope.get("path", "")).startswith("/api/v1/n8n"):
            # Fast-reject declared oversized Content-Length before buffering
            for k, v in scope.get("headers") or []:
                if k.lower() == b"content-length":
                    try:
                        if int(v.decode("ascii")) > self._max_body_bytes:
                            await self._send_413(send)
                            return
                    except ValueError:
                        pass

            chunks: list[bytes] = []
            total_bytes = 0
            more_body = True
            while more_body:
                message: Message = await receive()
                if message["type"] == "http.request":
                    chunk = message.get("body", b"")
                    total_bytes += len(chunk)
                    if total_bytes > self._max_body_bytes:
                        await self._send_413(send)
                        return
                    chunks.append(chunk)
                    more_body = bool(message.get("more_body", False))
                elif message["type"] == "http.disconnect":
                    break
            raw_body = b"".join(chunks)
            scope["_n8n_raw_body"] = raw_body
            sent = False

            async def _replay_receive() -> Message:
                nonlocal sent
                if not sent:
                    sent = True
                    return {"type": "http.request", "body": raw_body, "more_body": False}
                return {"type": "http.disconnect"}

            await self.app(scope, _replay_receive, send)
            return

        await self.app(scope, receive, send)

    @staticmethod
    async def _send_413(send: Send) -> None:
        body = b'{"detail":"Request body exceeds maximum allowed size."}'
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body, "more_body": False})


@dataclass(frozen=True, slots=True)
class N8nServiceContext:
    """Verified n8n service caller context (contains no secret values)."""

    authenticated: bool
    hmac_verified: bool


async def _record_durable_nonce(
    request: Request,
    *,
    nonce_hash: str,
    max_skew: int,
) -> None:
    """Persistently record a signed request nonce in PostgreSQL/SQLite; fail closed on DB errors or replays."""
    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Replay protection store unavailable; rejecting signed request.",
        )

    now_dt = datetime.now(timezone.utc)
    expires_at = now_dt + timedelta(seconds=max_skew)

    try:
        async with session_factory() as session:
            # Bounded cleanup of expired nonces so table does not grow without limit
            await session.execute(
                delete(N8nReplayNonceRecord).where(N8nReplayNonceRecord.expires_at < now_dt)
            )
            session.add(N8nReplayNonceRecord(nonce_hash=nonce_hash, expires_at=expires_at))
            await session.commit()
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Replayed n8n signed request rejected.",
        ) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Replay protection check failed; rejecting signed request.",
        ) from exc


async def require_n8n_service_auth(
    request: Request,
    x_n8n_service_token: str | None = Header(default=None, alias="X-N8N-Service-Token"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    x_n8n_timestamp: str | None = Header(default=None, alias="X-N8N-Timestamp"),
    x_n8n_signature: str | None = Header(default=None, alias="X-N8N-Signature"),
) -> N8nServiceContext:
    """Authenticate n8n service calls using constant-time token comparison and durable HMAC replay protection."""
    settings = request.app.state.settings

    if not getattr(settings, "n8n_enabled", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="n8n integration is disabled.",
        )

    expected_token = settings.get_n8n_service_token()
    if not expected_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="n8n service authentication is not configured.",
        )

    provided_token = (x_n8n_service_token or "").strip()
    if not provided_token and authorization and authorization.lower().startswith("bearer "):
        provided_token = authorization[7:].strip()

    if not provided_token or not hmac.compare_digest(provided_token, expected_token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing n8n service credentials.",
        )

    signing_secret = settings.get_n8n_webhook_signing_secret()
    hmac_verified = False
    if signing_secret:
        if not x_n8n_timestamp or not x_n8n_signature:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing n8n request signature or timestamp.",
            )
        try:
            req_ts = int(x_n8n_timestamp.strip())
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid n8n request timestamp.",
            ) from exc

        now_ts = int(time.time())
        max_skew = int(getattr(settings, "n8n_hmac_max_skew_seconds", 300))
        if abs(now_ts - req_ts) > max_skew:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Expired n8n request timestamp (replay check failed).",
            )

        raw_body = request.scope.get("_n8n_raw_body")
        body_bytes = raw_body if isinstance(raw_body, bytes) else await request.body()
        canonical_prefix = f"{req_ts}.{request.method.upper()}.{request.url.path}.".encode("utf-8")
        expected_hex = hmac.new(
            signing_secret.encode("utf-8"),
            canonical_prefix + body_bytes,
            hashlib.sha256,
        ).hexdigest()

        provided_sig = x_n8n_signature.strip()
        if provided_sig.lower().startswith("sha256="):
            provided_sig = provided_sig[7:].strip()

        if not hmac.compare_digest(provided_sig.lower(), expected_hex.lower()):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid n8n request HMAC signature.",
            )

        nonce_hash = hashlib.sha256(
            f"{req_ts}:{request.method.upper()}:{request.url.path}:{provided_sig.lower()}".encode("utf-8")
        ).hexdigest()
        await _record_durable_nonce(request, nonce_hash=nonce_hash, max_skew=max_skew)
        hmac_verified = True

    return N8nServiceContext(authenticated=True, hmac_verified=hmac_verified)
