"""Separate read-only Developer Observatory authentication (Argon2id + signed HttpOnly cookie + CSRF)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal
from urllib.parse import urlparse

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.models import DeveloperRevokedSessionRecord

DEV_SESSION_COOKIE = "cipher_dev_session"
DEV_CSRF_COOKIE = "cipher_dev_csrf"
DEV_ROLE: Literal["developer_observer_readonly"] = "developer_observer_readonly"

_PASSWORD_HASHER = PasswordHasher()


@dataclass(frozen=True)
class DeveloperPrincipal:
    username: str
    role: Literal["developer_observer_readonly"]
    jti: str
    expires_at: datetime
    csrf_token: str


class LoginRateLimiter:
    """In-memory sliding-window limiter for failed Developer Observatory logins."""

    def __init__(self, *, max_attempts: int = 5, window_seconds: int = 300) -> None:
        self._max_attempts = max_attempts
        self._window_seconds = window_seconds
        self._failures: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str, now: float) -> deque[float]:
        dq = self._failures[key]
        cutoff = now - self._window_seconds
        while dq and dq[0] < cutoff:
            dq.popleft()
        return dq

    def check_allowed(self, key: str) -> tuple[bool, int]:
        now = time.monotonic()
        dq = self._prune(key, now)
        if len(dq) >= self._max_attempts:
            retry_after = max(1, int(self._window_seconds - (now - dq[0])))
            return False, retry_after
        return True, 0

    def record_failure(self, key: str) -> None:
        now = time.monotonic()
        dq = self._prune(key, now)
        dq.append(now)

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)


_LOGIN_RATE_LIMITER = LoginRateLimiter(max_attempts=5, window_seconds=300)


def reset_login_rate_limiter() -> None:
    """Reset in-memory failed login counters (used in automated tests)."""
    _LOGIN_RATE_LIMITER._failures.clear()


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def _sign_token(payload: dict[str, object], secret: str) -> str:
    body = _b64url_encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    sig = hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
    return f"{body}.{_b64url_encode(sig)}"


def _verify_signed_token(token: str, secret: str) -> dict[str, object] | None:
    if not token or "." not in token:
        return None
    parts = token.split(".")
    if len(parts) != 2:
        return None
    body, sig_b64 = parts
    expected_sig = _b64url_encode(hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest())
    if not hmac.compare_digest(sig_b64, expected_sig):
        return None
    try:
        data = json.loads(_b64url_decode(body).decode("utf-8"))
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    return data


def _is_https_request(request: Request, cfg: Settings) -> bool:
    if cfg.cipher_developer_cookie_secure is not None:
        return cfg.cipher_developer_cookie_secure
    if cfg.app_env == "production":
        return True
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "").split(",")[0].strip().lower()
    return proto == "https"


def _client_key(request: Request, username: str) -> str:
    forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    ip = forwarded or (request.client.host if request.client else "unknown")
    return f"{ip}:{username.strip().lower()}"


def ensure_developer_auth_configured(cfg: Settings) -> tuple[str, str, str]:
    """Fail closed unless username, Argon2id hash, and strong session secret are configured."""
    username = cfg.get_developer_username()
    pw_hash = cfg.get_developer_password_hash()
    session_secret = cfg.get_developer_session_secret()
    if not username or not pw_hash or not session_secret or len(session_secret) < 24:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "DEVELOPER_OBSERVATORY_UNCONFIGURED",
                "message": (
                    "Developer Observatory authentication is not configured. "
                    "Set CIPHER_DEVELOPER_USERNAME, CIPHER_DEVELOPER_PASSWORD_HASH (Argon2id), "
                    "and CIPHER_DEVELOPER_SESSION_SECRET (min 24 chars) in the server environment."
                ),
            },
        )
    if not pw_hash.startswith("$argon2id$"):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "DEVELOPER_OBSERVATORY_UNCONFIGURED",
                "message": "CIPHER_DEVELOPER_PASSWORD_HASH must be a valid Argon2id hash ($argon2id$...).",
            },
        )
    return username, pw_hash, session_secret


def verify_developer_credentials(request: Request, cfg: Settings, username: str, password: str) -> str:
    """Validate credentials using Argon2id and constant-time username matching with rate limiting."""
    expected_user, expected_hash, _ = ensure_developer_auth_configured(cfg)
    limiter_key = _client_key(request, username)
    allowed, retry_after = _LOGIN_RATE_LIMITER.check_allowed(limiter_key)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "code": "RATE_LIMITED",
                "message": "Too many failed login attempts. Please try again later.",
            },
            headers={"Retry-After": str(retry_after)},
        )

    user_ok = hmac.compare_digest(username.strip(), expected_user)
    pw_ok = False
    try:
        pw_ok = _PASSWORD_HASHER.verify(expected_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        pw_ok = False

    if not (user_ok and pw_ok):
        _LOGIN_RATE_LIMITER.record_failure(limiter_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "INVALID_CREDENTIALS",
                "message": "Invalid developer username or password.",
            },
        )

    _LOGIN_RATE_LIMITER.reset(limiter_key)
    return expected_user


def issue_developer_session(request: Request, response: Response, cfg: Settings, username: str) -> DeveloperPrincipal:
    """Issue a short-lived signed HttpOnly session cookie plus double-submit CSRF cookie."""
    _, _, session_secret = ensure_developer_auth_configured(cfg)
    now_ts = int(time.time())
    ttl = int(cfg.cipher_developer_session_ttl_seconds)
    exp_ts = now_ts + ttl
    jti = f"devjti-{secrets.token_hex(16)}"
    csrf = secrets.token_urlsafe(24)

    payload: dict[str, object] = {
        "sub": username,
        "role": DEV_ROLE,
        "jti": jti,
        "iat": now_ts,
        "exp": exp_ts,
        "csrf": csrf,
    }
    signed = _sign_token(payload, session_secret)
    secure = _is_https_request(request, cfg)

    response.set_cookie(
        key=DEV_SESSION_COOKIE,
        value=signed,
        max_age=ttl,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/api/v1/developer",
    )
    response.set_cookie(
        key=DEV_CSRF_COOKIE,
        value=csrf,
        max_age=ttl,
        httponly=False,
        secure=secure,
        samesite="lax",
        path="/",
    )

    return DeveloperPrincipal(
        username=username,
        role=DEV_ROLE,
        jti=jti,
        expires_at=datetime.fromtimestamp(exp_ts, tz=timezone.utc),
        csrf_token=csrf,
    )


def clear_developer_session_cookies(request: Request, response: Response, cfg: Settings) -> None:
    secure = _is_https_request(request, cfg)
    response.delete_cookie(key=DEV_SESSION_COOKIE, path="/api/v1/developer", secure=secure, samesite="lax")
    response.delete_cookie(key=DEV_CSRF_COOKIE, path="/", secure=secure, samesite="lax")


def _validate_same_origin(request: Request, cfg: Settings) -> None:
    origin = request.headers.get("origin")
    if not origin:
        referer = request.headers.get("referer")
        if not referer:
            return
        parsed = urlparse(referer)
        origin = f"{parsed.scheme}://{parsed.netloc}"
    allowed = set(cfg.get_cors_allowed_origins())
    allowed.add(f"{request.url.scheme}://{request.url.netloc}")
    allowed.add("http://127.0.0.1:8443")
    allowed.add("http://localhost:8443")
    if origin.rstrip("/") not in {a.rstrip("/") for a in allowed}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "CSRF_ORIGIN_REJECTED", "message": "Cross-origin state-changing request rejected."},
        )


def verify_csrf_token(request: Request, principal: DeveloperPrincipal, cfg: Settings) -> None:
    """Validate same-origin header and double-submit CSRF token for logout."""
    _validate_same_origin(request, cfg)
    header_token = (request.headers.get("x-csrf-token") or "").strip()
    cookie_token = (request.cookies.get(DEV_CSRF_COOKIE) or "").strip()
    if (
        not header_token
        or not cookie_token
        or not hmac.compare_digest(header_token, cookie_token)
        or not hmac.compare_digest(header_token, principal.csrf_token)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "CSRF_TOKEN_INVALID", "message": "Missing or invalid CSRF token."},
        )


async def revoke_developer_session(session: AsyncSession, principal: DeveloperPrincipal) -> None:
    """Persist revoked session jti so logout takes effect across workers and restarts."""
    existing = await session.get(DeveloperRevokedSessionRecord, principal.jti)
    if existing is None:
        session.add(
            DeveloperRevokedSessionRecord(
                jti=principal.jti,
                expires_at=principal.expires_at,
                revoked_at=datetime.now(timezone.utc),
            )
        )
        await session.commit()


async def require_developer_observer(request: Request) -> DeveloperPrincipal:
    """Authenticate strictly from signed HttpOnly cookie; reject citizen/admin JWTs and revoked sessions."""
    cfg: Settings = request.app.state.settings
    _, _, session_secret = ensure_developer_auth_configured(cfg)

    raw_cookie = request.cookies.get(DEV_SESSION_COOKIE)
    if not raw_cookie:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "AUTH_REQUIRED", "message": "Developer Observatory authentication required."},
        )

    payload = _verify_signed_token(raw_cookie, session_secret)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "SESSION_INVALID", "message": "Invalid developer session."},
        )

    if payload.get("role") != DEV_ROLE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "FORBIDDEN", "message": "Developer read-only role required."},
        )

    exp_raw = payload.get("exp")
    if not isinstance(exp_raw, int) or exp_raw <= int(time.time()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "SESSION_EXPIRED", "message": "Developer session has expired."},
        )

    jti = str(payload.get("jti") or "")
    sub = str(payload.get("sub") or "")
    csrf = str(payload.get("csrf") or "")
    if not jti or not sub or not csrf:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "SESSION_INVALID", "message": "Malformed developer session payload."},
        )

    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is not None:
        async with session_factory() as db:
            revoked = (
                await db.execute(
                    select(DeveloperRevokedSessionRecord.jti).where(DeveloperRevokedSessionRecord.jti == jti)
                )
            ).scalar_one_or_none()
            if revoked is not None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail={"code": "SESSION_REVOKED", "message": "Developer session has been signed out."},
                )

    return DeveloperPrincipal(
        username=sub,
        role=DEV_ROLE,
        jti=jti,
        expires_at=datetime.fromtimestamp(exp_ts := exp_raw, tz=timezone.utc),
        csrf_token=csrf,
    )
