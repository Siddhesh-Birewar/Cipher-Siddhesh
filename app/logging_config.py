"""Logging configuration with automatic secret redaction."""

import logging
import re
from typing import Iterable

from app.observability import request_id_ctx

_TELEGRAM_TOKEN_RE = re.compile(r"\b\d{6,12}:[A-Za-z0-9_-]{20,}\b")
_BOT_URL_RE = re.compile(r"(https?://[^/\s]+/bot)([^/\s]+)")
_SARVAM_KEY_RE = re.compile(r"\bsk_[A-Za-z0-9_]{12,}\b")
_GOOGLE_ACCESS_TOKEN_RE = re.compile(r"\bya29\.[A-Za-z0-9._-]{15,}\b")
_GOOGLE_CLIENT_SECRET_RE = re.compile(r"\bGOCSPX-[A-Za-z0-9_-]{12,}\b")
_GOOGLE_REFRESH_TOKEN_RE = re.compile(r"\b1//[A-Za-z0-9_-]{15,}\b")
_SUPABASE_KEY_RE = re.compile(r"\bsb_secret_[A-Za-z0-9_-]{12,}\b")
_AUTH_HEADER_RE = re.compile(
    r"(?i)(authorization|x-n8n-service-token|x-n8n-signature|apikey)\s*[:=]\s*(?:bearer\s+)?([^\s,;\"']+)"
)


class RedactingFilter(logging.Filter):
    """Redacts Telegram bot tokens and configured secrets from log records."""

    def __init__(self, secrets: Iterable[str] | None = None) -> None:
        super().__init__()
        self._secrets = [s for s in (secrets or []) if s and len(s) >= 6]

    def _redact(self, text: str) -> str:
        redacted = _TELEGRAM_TOKEN_RE.sub("[REDACTED_TOKEN]", text)
        redacted = _BOT_URL_RE.sub(r"\1[REDACTED_TOKEN]", redacted)
        redacted = _SARVAM_KEY_RE.sub("[REDACTED_API_KEY]", redacted)
        redacted = _GOOGLE_ACCESS_TOKEN_RE.sub("[REDACTED_OAUTH_ACCESS_TOKEN]", redacted)
        redacted = _GOOGLE_CLIENT_SECRET_RE.sub("[REDACTED_OAUTH_CLIENT_SECRET]", redacted)
        redacted = _GOOGLE_REFRESH_TOKEN_RE.sub("[REDACTED_OAUTH_REFRESH_TOKEN]", redacted)
        redacted = _SUPABASE_KEY_RE.sub("[REDACTED_SUPABASE_SECRET]", redacted)
        redacted = _AUTH_HEADER_RE.sub(r"\1: [REDACTED_CREDENTIAL]", redacted)
        for secret in self._secrets:
            if secret in redacted:
                redacted = redacted.replace(secret, "[REDACTED]")
        return redacted

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_ctx.get()
        if isinstance(record.msg, str):
            record.msg = self._redact(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    self._redact(a) if isinstance(a, str) else a
                    for a in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: (self._redact(v) if isinstance(v, str) else v)
                    for k, v in record.args.items()
                }
        return True


def configure_logging(level: str = "INFO", secrets: Iterable[str] | None = None) -> None:
    """Configure root logging with redaction and quiet third-party HTTP loggers."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s | %(levelname)s | req=%(request_id)s | %(name)s | %(message)s",
        force=True,
    )
    redactor = RedactingFilter(secrets=secrets)
    root = logging.getLogger()
    for handler in root.handlers:
        handler.addFilter(redactor)

    # Prevent httpx/httpcore from logging full Telegram Bot API URLs containing tokens.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
