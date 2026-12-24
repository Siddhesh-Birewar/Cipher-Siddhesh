"""Comprehensive tests for isolated local development authentication (`/api/v1/local-auth/*`)."""

from __future__ import annotations

import time
import uuid

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import Settings
from app.local_auth.router import router as local_auth_router
from app.local_auth.service import (
    create_user,
    decode_local_access_token,
    issue_local_access_token,
    verify_local_access_token,
)


def _make_settings(**overrides) -> Settings:
    base = {
        "app_env": "test",
        "auth_provider": "local",
        "local_auth_jwt_secret": "test-only-local-jwt-secret-not-for-prod",
        "local_auth_access_ttl_seconds": 600,
        "local_auth_refresh_ttl_seconds": 3600,
    }
    base.update(overrides)
    return Settings(**base)


async def _make_app_and_sf(tmp_path, settings: Settings):
    db_path = tmp_path / f"local_auth_{uuid.uuid4().hex[:8]}.sqlite3"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}", future=True)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    async with sf() as db:
        await db.execute(
            text(
                """
                CREATE TABLE local_auth_users (
                    user_id VARCHAR(64) PRIMARY KEY,
                    email VARCHAR(254) NOT NULL UNIQUE,
                    full_name VARCHAR(160) NOT NULL,
                    role VARCHAR(32) NOT NULL DEFAULT 'citizen',
                    password_hash TEXT NOT NULL,
                    allowed_domains_json TEXT NOT NULL DEFAULT '[]',
                    department_code VARCHAR(64),
                    jurisdiction_scope VARCHAR(128),
                    sensitive_clearance BOOLEAN NOT NULL DEFAULT 0,
                    is_active BOOLEAN NOT NULL DEFAULT 1,
                    email_verified BOOLEAN NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
        )
        await db.execute(
            text(
                """
                CREATE TABLE local_auth_refresh_tokens (
                    token_id VARCHAR(64) PRIMARY KEY,
                    user_id VARCHAR(64) NOT NULL,
                    token_hash VARCHAR(128) NOT NULL UNIQUE,
                    family_id VARCHAR(64) NOT NULL,
                    expires_at TEXT NOT NULL,
                    revoked_at TEXT,
                    replaced_by_token_id VARCHAR(64),
                    created_at TEXT NOT NULL
                )
                """
            )
        )
        await db.execute(
            text(
                """
                CREATE TABLE local_auth_revoked_jti (
                    jti VARCHAR(64) PRIMARY KEY,
                    user_id VARCHAR(64) NOT NULL,
                    expires_at TEXT NOT NULL,
                    revoked_at TEXT NOT NULL
                )
                """
            )
        )
        await db.commit()

    app = FastAPI()
    app.state.settings = settings
    app.state.session_factory = sf
    app.include_router(local_auth_router)
    return app, sf, engine


@pytest.mark.asyncio
async def test_local_auth_blocked_in_production_and_staging(tmp_path):
    for env in ("production", "staging"):
        s = _make_settings(app_env=env, auth_provider="local")
        assert s.is_local_auth_allowed() is False
        app, _sf, engine = await _make_app_and_sf(tmp_path, s)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            r_cfg = await c.get("/api/v1/local-auth/config")
            assert r_cfg.status_code == 200
            assert r_cfg.json()["local_auth_enabled"] is False
            r_reg = await c.post(
                "/api/v1/local-auth/citizen/register",
                json={"full_name": "Blocked User", "email": "b@example.local", "password": "StrongPassword!1"},
            )
            assert r_reg.status_code == 403
        await engine.dispose()


@pytest.mark.asyncio
async def test_full_local_auth_lifecycle_and_security(tmp_path):
    s = _make_settings()
    app, sf, engine = await _make_app_and_sf(tmp_path, s)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        # 1. Public registration forces role='citizen' even if extra role field is passed
        r1 = await c.post(
            "/api/v1/local-auth/citizen/register",
            json={
                "full_name": "Aarav Test",
                "email": "aarav@example.local",
                "password": "CitizenPassword!9",
                "role": "district_admin",
            },
        )
        assert r1.status_code == 201
        data1 = r1.json()
        assert data1["user"]["role"] == "citizen"
        access1 = data1["access_token"]
        refresh1 = data1["refresh_token"]

        # 2. Password & refresh token are NEVER stored in plaintext
        async with sf() as db:
            pw_hash = (await db.execute(text("SELECT password_hash FROM local_auth_users WHERE email='aarav@example.local'"))).scalar()
            rt_hash = (await db.execute(text("SELECT token_hash FROM local_auth_refresh_tokens"))).scalar()
        assert "CitizenPassword!9" not in pw_hash and pw_hash.startswith("$argon2")
        assert refresh1 != rt_hash

        # 3. Duplicate registration -> 409
        r_dup = await c.post(
            "/api/v1/local-auth/citizen/register",
            json={"full_name": "Dup", "email": "aarav@example.local", "password": "CitizenPassword!9"},
        )
        assert r_dup.status_code == 409

        # 4. Invalid password -> 401
        r_bad = await c.post(
            "/api/v1/local-auth/login",
            json={"email": "aarav@example.local", "password": "WrongPassword!"},
        )
        assert r_bad.status_code == 401

        # 5. Valid login & /me
        r_me = await c.get("/api/v1/local-auth/me", headers={"Authorization": f"Bearer {access1}"})
        assert r_me.status_code == 200
        assert r_me.json()["user"]["role"] == "citizen"

        # 6. Refresh-token rotation
        r_ref = await c.post("/api/v1/local-auth/refresh", json={"refresh_token": refresh1})
        assert r_ref.status_code == 200
        refresh2 = r_ref.json()["refresh_token"]
        assert refresh2 != refresh1

        # 7. Refresh-token reuse revokes entire family (even refresh2!)
        r_reuse = await c.post("/api/v1/local-auth/refresh", json={"refresh_token": refresh1})
        assert r_reuse.status_code == 401
        r_ref2_after_reuse = await c.post("/api/v1/local-auth/refresh", json={"refresh_token": refresh2})
        assert r_ref2_after_reuse.status_code == 401

        # 8. Logout revokes access token JTI
        r_out = await c.post(
            "/api/v1/local-auth/logout",
            headers={"Authorization": f"Bearer {access1}"},
            json={"refresh_token": refresh2},
        )
        assert r_out.status_code == 200
        r_me_revoked = await c.get("/api/v1/local-auth/me", headers={"Authorization": f"Bearer {access1}"})
        assert r_me_revoked.status_code == 401

        # 9. Expired token rejected
        expired_tok, _, _ = issue_local_access_token(
            user={"user_id": data1["user"]["id"], "email": "aarav@example.local", "full_name": "Aarav Test", "role": "citizen"},
            settings=s,
            ttl_seconds=-10,
        )
        with pytest.raises(Exception) as exc_info:
            decode_local_access_token(expired_tok, s)
        assert getattr(exc_info.value, "status_code", None) == 401

        # 10. Wrong signing key / tampered signature rejected
        other_s = _make_settings(local_auth_jwt_secret="different-signing-key-value")
        with pytest.raises(Exception) as exc_info2:
            decode_local_access_token(access1, other_s)
        assert getattr(exc_info2.value, "status_code", None) == 401

        # 11. Provisioned admin & developer accounts authenticate with their exact roles
        async with sf() as db:
            await create_user(db, email="admin@cipher.local", full_name="Local Admin", password="AdminPassword!1", role="district_admin")
            await create_user(db, email="dev@cipher.local", full_name="Local Dev", password="DevPassword!1", role="developer")
            await db.commit()
        r_adm = await c.post("/api/v1/local-auth/login", json={"email": "admin@cipher.local", "password": "AdminPassword!1"})
        assert r_adm.status_code == 200 and r_adm.json()["user"]["role"] == "district_admin"
        r_dev = await c.post("/api/v1/local-auth/login", json={"email": "dev@cipher.local", "password": "DevPassword!1"})
        assert r_dev.status_code == 200 and r_dev.json()["user"]["role"] == "developer"

    await engine.dispose()
