"""Security utilities for Gmail OAuth token encryption, CSRF state, and admin auth."""

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends, HTTPException, status

from app.config import Settings
from app.failures.auth import OperatorPrincipal, _verify_operator_bearer
from app.gmail.exceptions import GmailConfigError, GmailOAuthError

_ALLOWED_ADMIN_ROLES = {"admin", "supervisor", "intake_officer"}


def _derive_fernet_key(settings: Settings) -> bytes:
    raw = settings.get_gmail_token_encryption_key()
    if raw:
        candidate = raw.encode("utf-8")
        try:
            Fernet(candidate)
            return candidate
        except Exception:
            digest = hashlib.sha256(candidate).digest()
            return base64.urlsafe_b64encode(digest)
    fallback_secret = settings.get_evidence_signing_secret()
    if not fallback_secret:
        raise GmailConfigError("Missing GMAIL_TOKEN_ENCRYPTION_KEY for token encryption at rest.")
    digest = hashlib.sha256(fallback_secret.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def encrypt_refresh_token(refresh_token: str, settings: Settings) -> str:
    """Encrypt an OAuth refresh token with Fernet before DB persistence."""
    token_clean = (refresh_token or "").strip()
    if not token_clean:
        raise GmailOAuthError("Cannot encrypt an empty refresh token.")
    fernet = Fernet(_derive_fernet_key(settings))
    return fernet.encrypt(token_clean.encode("utf-8")).decode("utf-8")


def decrypt_refresh_token(encrypted_token: str, settings: Settings) -> str:
    """Decrypt a persisted Fernet-encrypted OAuth refresh token."""
    if not encrypted_token:
        raise GmailOAuthError("No encrypted refresh token stored.")
    fernet = Fernet(_derive_fernet_key(settings))
    try:
        return fernet.decrypt(encrypted_token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise GmailOAuthError(
            "Stored Gmail refresh token could not be decrypted. Re-authorize via /api/v1/gmail/oauth/start."
        ) from exc


class OAuthStateStore:
    """In-memory CSRF state store with short TTL for OAuth 2.0 authorization."""

    def __init__(self, ttl_seconds: int = 600) -> None:
        self._ttl = timedelta(seconds=ttl_seconds)
        self._states: dict[str, datetime] = {}

    def issue(self) -> str:
        self._purge_expired()
        state = secrets.token_urlsafe(32)
        self._states[state] = datetime.now(timezone.utc) + self._ttl
        return state

    def consume(self, state: str | None) -> None:
        self._purge_expired()
        if not state:
            raise GmailOAuthError("Missing OAuth state parameter.")
        now = datetime.now(timezone.utc)
        matched_key: str | None = None
        for key in list(self._states.keys()):
            if hmac.compare_digest(key, state):
                matched_key = key
                break
        if matched_key is None:
            raise GmailOAuthError("Invalid or expired OAuth state parameter.")
        expires_at = self._states.pop(matched_key)
        if expires_at < now:
            raise GmailOAuthError("Expired OAuth state parameter.")

    def _purge_expired(self) -> None:
        now = datetime.now(timezone.utc)
        for key in [k for k, exp in self._states.items() if exp < now]:
            self._states.pop(key, None)


async def require_gmail_admin(
    principal: OperatorPrincipal = Depends(_verify_operator_bearer),
) -> str:
    """Enforce server-verified admin/intake_officer role on Gmail management endpoints."""
    if principal.role not in _ALLOWED_ADMIN_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Verified admin or intake_officer role required.",
        )
    return principal.role
