"""Automated Phase 2.12 tests: environment separation, security headers, CORS, readiness, and operator auth."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings
from app.main import create_app


def test_environment_separation_guardrails(tmp_path: Path) -> None:
    # 1. Staging must reject production Gmail mailbox
    s_bad_gmail = Settings(
        app_env="staging",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 's.db'}",
        gmail_enabled=True,
        gmail_intake_address="thecoresapiens@gmail.com",
    )
    with pytest.raises(RuntimeError, match="production Gmail mailbox"):
        s_bad_gmail.validate_environment_separation()

    # 2. Staging must reject production Telegram bot
    s_bad_tg = Settings(
        app_env="staging",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 's.db'}",
        gmail_enabled=False,
        telegram_bot_username="@CIPHER_Intake_Bot",
    )
    with pytest.raises(RuntimeError, match="production Telegram bot"):
        s_bad_tg.validate_environment_separation()

    # 3. Staging must reject unresolved/production Supabase host
    s_bad_db = Settings(
        app_env="staging",
        database_url="postgresql+asyncpg://u:p@db.dzrbdwvvkeddxljbltzm.supabase.co:5432/postgres",
        gmail_enabled=False,
        telegram_bot_username="@CIPHER_Staging_Intake_Bot",
    )
    with pytest.raises(RuntimeError, match="dzrbdwvvkeddxljbltzm"):
        s_bad_db.validate_environment_separation()

    # 4. Production must reject SQLite
    s_prod_sqlite = Settings(
        app_env="production",
        test_intake_mode=False,
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'prod.db'}",
    )
    with pytest.raises(RuntimeError, match="cannot use SQLite"):
        s_prod_sqlite.validate_environment_separation()

    # 5. Production must reject wildcard CORS
    s_prod_cors = Settings(
        app_env="production",
        test_intake_mode=False,
        database_url="postgresql+asyncpg://u:p@db.example.supabase.co:5432/postgres",
        storage_backend="supabase",
        supabase_url="https://example.supabase.co",
        supabase_secret_key=SecretStr("sb_secret_dummy_value_for_test"),
        gmail_enabled=False,
        telegram_bot_username="@CIPHER_Intake_Bot",
        cors_allowed_origins="*",
    )
    with pytest.raises(RuntimeError, match="non-wildcard CORS_ALLOWED_ORIGINS"):
        s_prod_cors.validate_environment_separation()

    # 6. Non-secret startup summary omits all secrets
    s_ok = Settings(
        app_env="staging",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'ok.db'}",
        gmail_enabled=False,
        telegram_bot_username="@CIPHER_Staging_Intake_Bot",
        supabase_url=None,
        telegram_bot_token=SecretStr("123456:SECRET_BOT_TOKEN_VALUE"),
        n8n_service_token=SecretStr("super-secret-n8n-token"),
    )
    s_ok.validate_environment_separation()
    summary = str(s_ok.non_secret_startup_summary())
    assert "SECRET_BOT_TOKEN_VALUE" not in summary
    assert "super-secret-n8n-token" not in summary


def test_security_headers_readiness_cors_and_operational_metrics(tmp_path: Path) -> None:
    settings = Settings(
        app_env="staging",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'p212.db'}",
        storage_backend="local",
        evidence_storage_dir=str(tmp_path / "ev"),
        gmail_enabled=False,
        telegram_bot_token=None,
        telegram_bot_username="@CIPHER_Staging_Intake_Bot",
        supabase_url=None,
        cors_allowed_origins="https://portal.cipher.example",
    )
    app = create_app(settings=settings)
    with TestClient(app) as client:
        # Liveness + security headers + request correlation ID
        r_health = client.get("/health", headers={"X-Request-ID": "req-p212-test"})
        assert r_health.status_code == 200
        assert r_health.headers["x-request-id"] == "req-p212-test"
        assert r_health.headers["x-content-type-options"] == "nosniff"
        assert r_health.headers["x-frame-options"] == "DENY"
        assert r_health.headers["referrer-policy"] == "no-referrer"
        assert r_health.headers["cache-control"] == "no-store"

        # Readiness endpoint
        r_ready = client.get("/health/ready")
        assert r_ready.status_code == 200
        body = r_ready.json()
        assert body["status"] == "ready"
        assert body["app_env"] == "staging"
        assert body["database"] == "connected"

        # CORS allows configured origin and blocks untrusted origin
        r_cors_ok = client.options(
            "/health",
            headers={"Origin": "https://portal.cipher.example", "Access-Control-Request-Method": "GET"},
        )
        assert r_cors_ok.headers.get("access-control-allow-origin") == "https://portal.cipher.example"

        r_cors_bad = client.options(
            "/health",
            headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
        )
        assert "access-control-allow-origin" not in r_cors_bad.headers

        # Operational metrics requires verified operator JWT (spoofed header -> 401)
        assert client.get("/metrics/operational", headers={"X-CIPHER-Role": "admin"}).status_code == 401
        with patch(
            "app.failures.auth.fetch_supabase_user",
            new=AsyncMock(
                return_value={
                    "id": "op-metrics-1",
                    "email": "ops@cipher.gov.in",
                    "email_confirmed_at": "2026-01-01T00:00:00Z",
                    "app_metadata": {"cipher_role": "intake_officer"},
                }
            ),
        ):
            r_metrics = client.get("/metrics/operational", headers={"Authorization": "Bearer ops-jwt"})
            assert r_metrics.status_code == 200
            m = r_metrics.json()
            assert m["http_requests_total"] >= 2
