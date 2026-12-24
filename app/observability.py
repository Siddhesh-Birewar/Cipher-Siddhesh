"""Production observability: request correlation IDs, security headers, and non-PII operational metrics."""

from __future__ import annotations

import contextvars
import secrets
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("cipher_request_id", default="-")

_SECURITY_HEADERS: tuple[tuple[bytes, bytes], ...] = (
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"no-referrer"),
    (b"cache-control", b"no-store"),
    (b"permissions-policy", b"geolocation=(), microphone=(), camera=()"),
)


@dataclass(slots=True)
class OperationalMetrics:
    """In-process non-PII operational counters for CIPHER health and alert monitoring."""

    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    http_requests_total: int = 0
    http_status_buckets: Counter[str] = field(default_factory=Counter)
    rate_limited_requests_total: int = 0
    telegram_intake_events_total: int = 0
    gmail_intake_events_total: int = 0
    portal_intake_events_total: int = 0
    registration_confirmations_total: int = 0
    registration_failures_total: int = 0
    db_health_failures_total: int = 0
    storage_health_failures_total: int = 0

    def record_http_status(self, status_code: int) -> None:
        self.http_requests_total += 1
        bucket = f"{status_code // 100}xx"
        self.http_status_buckets[bucket] += 1
        if status_code == 429:
            self.rate_limited_requests_total += 1

    def snapshot(self) -> dict[str, Any]:
        return {
            "started_at": self.started_at,
            "http_requests_total": self.http_requests_total,
            "http_status_buckets": dict(self.http_status_buckets),
            "rate_limited_requests_total": self.rate_limited_requests_total,
            "telegram_intake_events_total": self.telegram_intake_events_total,
            "gmail_intake_events_total": self.gmail_intake_events_total,
            "portal_intake_events_total": self.portal_intake_events_total,
            "registration_confirmations_total": self.registration_confirmations_total,
            "registration_failures_total": self.registration_failures_total,
            "db_health_failures_total": self.db_health_failures_total,
            "storage_health_failures_total": self.storage_health_failures_total,
        }


class RequestContextAndSecurityMiddleware:
    """Pure ASGI middleware for X-Request-ID correlation, security headers, and metrics."""

    def __init__(self, app: ASGIApp, metrics: OperationalMetrics) -> None:
        self.app = app
        self._metrics = metrics

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        req_id = ""
        for k, v in scope.get("headers") or []:
            if k.lower() == b"x-request-id":
                candidate = v.decode("latin-1").strip()
                if candidate and len(candidate) <= 64 and candidate.isascii():
                    req_id = candidate
                break
        if not req_id:
            req_id = secrets.token_hex(8)

        token = request_id_ctx.set(req_id)

        async def _send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                self._metrics.record_http_status(int(message.get("status", 200)))
                headers = list(message.get("headers") or [])
                existing_keys = {k.lower() for k, _ in headers}
                if b"x-request-id" not in existing_keys:
                    headers.append((b"x-request-id", req_id.encode("ascii")))
                for hk, hv in _SECURITY_HEADERS:
                    if hk not in existing_keys:
                        headers.append((hk, hv))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, _send_wrapper)
        finally:
            request_id_ctx.reset(token)
