"""Automated tests for CIPHER Developer Observatory auth, redaction, persistence, SSE, and honesty."""

from __future__ import annotations

import json
import secrets
import time
from datetime import datetime, timezone

import pytest
from argon2 import PasswordHasher
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.config import Settings
from app.db.database import create_engine_and_sessionmaker, init_db
from app.db.models import (
    DeveloperExecutionEventRecord,
    DeveloperExecutionRunRecord,
)
from app.developer_observatory.auth import (
    DEV_CSRF_COOKIE,
    DEV_SESSION_COOKIE,
    _sign_token,
    reset_login_rate_limiter,
)
from app.developer_observatory.emitter import ExecutionEventEmitter
from app.developer_observatory.redaction import redact_payload
from app.developer_observatory.router import router as dev_router
from app.developer_observatory.service import DeveloperObservatoryService
from app.observability import OperationalMetrics, RequestContextAndSecurityMiddleware


def _build_ephemeral_dev_creds() -> tuple[str, str, str, str]:
    username = "dev_observer_test"
    plaintext = f"Test-{secrets.token_urlsafe(12)}"
    pw_hash = PasswordHasher().hash(plaintext)
    session_secret = secrets.token_urlsafe(32)
    return username, plaintext, pw_hash, session_secret


async def _make_test_app(
    tmp_path,
    *,
    configured: bool = True,
    username: str | None = None,
    pw_hash: str | None = None,
    session_secret: str | None = None,
    ttl_seconds: int = 3600,
) -> tuple[FastAPI, async_sessionmaker, ExecutionEventEmitter]:
    db_path = tmp_path / "obs_test.db"
    cfg = Settings(
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{db_path}",
        cipher_developer_username=username if configured else None,
        cipher_developer_password_hash=pw_hash if configured else None,
        cipher_developer_session_secret=session_secret if configured else None,
        cipher_developer_session_ttl_seconds=ttl_seconds,
        gmail_enabled=False,
        telegram_bot_token=None,
    )
    engine, session_factory = create_engine_and_sessionmaker(cfg.database_url)
    await init_db(engine)

    app = FastAPI()
    app.state.settings = cfg
    app.state.db_engine = engine
    app.state.session_factory = session_factory
    app.state.metrics = OperationalMetrics()
    app.add_middleware(RequestContextAndSecurityMiddleware, metrics=app.state.metrics)
    app.include_router(dev_router)

    emitter = ExecutionEventEmitter(session_factory=session_factory)
    return app, session_factory, emitter


@pytest.mark.asyncio
async def test_unconfigured_auth_fails_closed(tmp_path):
    reset_login_rate_limiter()
    app, _, _ = await _make_test_app(tmp_path, configured=False)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8443") as client:
        resp = await client.post("/api/v1/developer/auth/login", json={"username": "admin", "password": "secret"})
        assert resp.status_code == 503
        assert resp.json()["detail"]["code"] == "DEVELOPER_OBSERVATORY_UNCONFIGURED"

        me = await client.get("/api/v1/developer/auth/me")
        assert me.status_code == 503


@pytest.mark.asyncio
async def test_non_argon2id_hash_fails_closed(tmp_path):
    reset_login_rate_limiter()
    app, _, _ = await _make_test_app(
        tmp_path,
        configured=True,
        username="dev",
        pw_hash="plaintext-not-argon2id",
        session_secret=secrets.token_urlsafe(32),
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8443") as client:
        resp = await client.post("/api/v1/developer/auth/login", json={"username": "dev", "password": "x"})
        assert resp.status_code == 503
        assert resp.json()["detail"]["code"] == "DEVELOPER_OBSERVATORY_UNCONFIGURED"


@pytest.mark.asyncio
async def test_login_session_csrf_logout_and_revocation(tmp_path):
    reset_login_rate_limiter()
    username, plaintext, pw_hash, session_secret = _build_ephemeral_dev_creds()
    app, _, _ = await _make_test_app(
        tmp_path,
        configured=True,
        username=username,
        pw_hash=pw_hash,
        session_secret=session_secret,
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8443") as client:
        # Unauthenticated access rejected
        unauth = await client.get("/api/v1/developer/executions")
        assert unauth.status_code == 401

        # Wrong password rejected
        bad = await client.post("/api/v1/developer/auth/login", json={"username": username, "password": "wrong"})
        assert bad.status_code == 401

        # Valid login issues HttpOnly session cookie + CSRF cookie
        ok = await client.post("/api/v1/developer/auth/login", json={"username": username, "password": plaintext})
        assert ok.status_code == 200
        body = ok.json()
        assert body["authenticated"] is True
        assert body["role"] == "developer_observer_readonly"
        csrf_token = body["csrf_token"]
        set_cookies = ok.headers.get_list("set-cookie")
        session_cookie_hdr = next(c for c in set_cookies if c.startswith(f"{DEV_SESSION_COOKIE}="))
        assert "httponly" in session_cookie_hdr.lower()
        assert "samesite=lax" in session_cookie_hdr.lower()

        # /auth/me survives with cookie
        me = await client.get("/api/v1/developer/auth/me")
        assert me.status_code == 200
        assert me.json()["username"] == username

        # Logout without CSRF token rejected
        no_csrf = await client.post("/api/v1/developer/auth/logout")
        assert no_csrf.status_code == 403

        # Capture session cookie value before logout to verify server-side revocation
        saved_session = client.cookies.get(DEV_SESSION_COOKIE)
        saved_csrf = client.cookies.get(DEV_CSRF_COOKIE)

        # Logout with valid CSRF token succeeds
        out = await client.post(
            "/api/v1/developer/auth/logout",
            headers={"X-CSRF-Token": csrf_token, "Origin": "http://127.0.0.1:8443"},
        )
        assert out.status_code == 200
        assert out.json()["logged_out"] is True

        # Replaying revoked session cookie is rejected
        client.cookies.set(DEV_SESSION_COOKIE, saved_session or "", path="/api/v1/developer")
        client.cookies.set(DEV_CSRF_COOKIE, saved_csrf or "", path="/")
        after = await client.get("/api/v1/developer/auth/me")
        assert after.status_code == 401
        assert after.json()["detail"]["code"] == "SESSION_REVOKED"


@pytest.mark.asyncio
async def test_expired_session_and_rate_limiting(tmp_path):
    reset_login_rate_limiter()
    username, _, pw_hash, session_secret = _build_ephemeral_dev_creds()
    app, _, _ = await _make_test_app(
        tmp_path,
        configured=True,
        username=username,
        pw_hash=pw_hash,
        session_secret=session_secret,
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8443") as client:
        # Expired signed cookie
        expired_tok = _sign_token(
            {
                "sub": username,
                "role": "developer_observer_readonly",
                "jti": "devjti-expired",
                "iat": int(time.time()) - 7200,
                "exp": int(time.time()) - 10,
                "csrf": "abc",
            },
            session_secret,
        )
        client.cookies.set(DEV_SESSION_COOKIE, expired_tok, path="/api/v1/developer")
        r_exp = await client.get("/api/v1/developer/auth/me")
        assert r_exp.status_code == 401
        assert r_exp.json()["detail"]["code"] == "SESSION_EXPIRED"

        # Rate limiting after 5 failed attempts
        client.cookies.clear()
        for _ in range(5):
            r = await client.post("/api/v1/developer/auth/login", json={"username": username, "password": "bad"})
            assert r.status_code == 401
        r_limited = await client.post("/api/v1/developer/auth/login", json={"username": username, "password": "bad"})
        assert r_limited.status_code == 429
        assert "retry-after" in {k.lower() for k in r_limited.headers.keys()}


@pytest.mark.asyncio
async def test_router_exposes_no_mutation_endpoints_beyond_auth():
    mutating = []
    for route in dev_router.routes:
        methods = getattr(route, "methods", set()) or set()
        path = getattr(route, "path", "")
        for m in methods:
            if m in {"POST", "PUT", "PATCH", "DELETE"} and path not in {
                "/api/v1/developer/auth/login",
                "/api/v1/developer/auth/logout",
            }:
                mutating.append((m, path))
    assert mutating == []


def test_redaction_masks_pii_secrets_and_restricted_domains():
    sample = {
        "authenticated_citizen_readonly": {
            "full_name": "Arjun Malhotra",
            "email": "arjun@example.com",
        },
        "api_key": "sk_live_secret_value_123456",
        "complaint_narrative": "Someone threatened me online. Call 9876543210 or email bad@evil.com",
        "raw_model_text": "<think>hidden chain of thought</think>{\"primary_category\": \"WOMEN_SAFETY\"}",
        "upi_ref": "fraudster@okaxis",
        "primary_category": "WOMEN_SAFETY",
    }
    res = redact_payload(sample, domain="WOMEN_SAFETY")
    assert res.redaction_applied is True
    assert res.value["api_key"] == "[REDACTED_SECRET]"
    assert res.value["authenticated_citizen_readonly"]["full_name"] == "[REDACTED_PII]"
    assert res.value["authenticated_citizen_readonly"]["email"] == "[REDACTED_PII]"
    assert res.value["complaint_narrative"] == "[REDACTED_RESTRICTED_DOMAIN]"
    assert res.value["raw_model_text"] == "[REDACTED_RESTRICTED_DOMAIN]"
    assert res.value["upi_ref"] == "[REDACTED_UPI]"
    assert res.value["primary_category"] == "WOMEN_SAFETY"

    # Non-restricted domain keeps narrative structure while masking PII/CoT
    normal = redact_payload(sample, domain="ONLINE_FRAUD")
    assert "9876543210" not in normal.value["complaint_narrative"]
    assert "[REDACTED_PHONE]" in normal.value["complaint_narrative"]
    assert "bad@evil.com" not in normal.value["complaint_narrative"]
    assert "<think>" not in normal.value["raw_model_text"]


@pytest.mark.asyncio
async def test_event_persistence_ordering_filtering_artifacts_and_honesty(tmp_path):
    reset_login_rate_limiter()
    username, plaintext, pw_hash, session_secret = _build_ephemeral_dev_creds()
    app, session_factory, emitter = await _make_test_app(
        tmp_path,
        configured=True,
        username=username,
        pw_hash=pw_hash,
        session_secret=session_secret,
    )

    exec_id = await emitter.start_run(
        conversation_id="conv-test01",
        channel="web_portal",
        runtime_mode="offline",
        preferred_language="Marathi",
        detected_language="Hindi",
    )
    seq1 = await emitter.emit_event(
        exec_id,
        stage="multilingual_normalization",
        agent_name="LanguageDetectionService",
        event_type="language_detection_completed",
        status="COMPLETED",
        output_payload={
            "source_language": "Hindi",
            "preferred_language": "Marathi",
            "transcription_language": "Hindi",
            "document_languages": ["English"],
        },
    )
    seq2 = await emitter.emit_event(
        exec_id,
        stage="llm_extraction",
        agent_name="DualAIProviderRouter",
        event_type="llm_inference_failed",
        status="FAILED",
        duration_ms=420,
        provider_name="Ollama",
        model_name="qwen3:8b",
        runtime_mode="offline",
        input_payload={"preferred_response_language": "Marathi"},
        output_payload={
            "raw_model_text": "{not valid json",
            "parsed_json": None,
            "fallback_used": False,
            "parse_error": "JSONDecodeError: Expecting property name",
        },
        error_detail="JSONDecodeError: Expecting property name",
    )
    seq3 = await emitter.emit_event(
        exec_id,
        stage="predictive_intelligence",
        agent_name="PredictiveIntelligenceAgent",
        event_type="predictive_assessment_completed",
        status="NOT_APPLICABLE",
        artifact_key="PREDICTIVE_RESULT",
        output_payload={"sla_risk": {"status": "SLA_UNCONFIGURED"}},
    )
    await emitter.update_run(
        exec_id,
        grievance_id="CIPHER-20261220-TST001",
        primary_domain="ONLINE_FRAUD",
        provider_name="Ollama",
        model_name="qwen3:8b",
        status="DEGRADED",
    )
    assert (seq1, seq2, seq3) == (1, 2, 3)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8443") as client:
        login = await client.post("/api/v1/developer/auth/login", json={"username": username, "password": plaintext})
        assert login.status_code == 200

        # Filter by grievance_id / domain / status
        lst = await client.get(
            "/api/v1/developer/executions",
            params={"domain": "ONLINE_FRAUD", "status": "DEGRADED"},
        )
        assert lst.status_code == 200
        assert lst.json()["total"] == 1
        assert lst.json()["items"][0]["grievance_id"] == "CIPHER-20261220-TST001"
        assert lst.json()["items"][0]["detected_language"] == "Hindi"
        assert lst.json()["items"][0]["preferred_language"] == "Marathi"

        # Lookup by grievance_id resolves detail
        det = await client.get("/api/v1/developer/executions/CIPHER-20261220-TST001")
        assert det.status_code == 200
        data = det.json()
        assert [e["sequence_no"] for e in data["events"]] == [1, 2, 3]
        assert data["stages"][2]["status"] == "FAILED"
        assert data["stages"][7]["status"] == "NOT_APPLICABLE"

        # Replay after_sequence=1 returns strictly seq 2 and 3
        ev_replay = await client.get(
            f"/api/v1/developer/executions/{exec_id}/events",
            params={"after_sequence": 1},
        )
        assert ev_replay.status_code == 200
        assert [e["sequence_no"] for e in ev_replay.json()] == [2, 3]

        # Artifacts only return tabs that exist; malformed LLM output preserved with fallback_used=False
        arts = await client.get(f"/api/v1/developer/executions/{exec_id}/artifacts")
        assert arts.status_code == 200
        keys = [a["key"] for a in arts.json()["artifacts"]]
        assert "LLM_INPUT" in keys
        assert "RAW_MODEL_RESPONSE_REDACTED" in keys
        assert "PREDICTIVE_RESULT" in keys
        assert "POLICY_RESULT" not in keys
        raw_tab = next(a for a in arts.json()["artifacts"] if a["key"] == "RAW_MODEL_RESPONSE_REDACTED")
        assert raw_tab["data"]["fallback_used"] is False
        assert "JSONDecodeError" in raw_tab["data"]["parse_error"]


def test_credential_disclosure_allows_negated_otp_pin_mentions():
    from app.intake.portal_service import _is_actual_credential_disclosure

    assert _is_actual_credential_disclosure("मी कोणताही PIN किंवा OTP शेअर केलेला नाही", "payment_platform") is False
    assert _is_actual_credential_disclosure("I did not share my OTP or PIN with anyone", "payment_platform") is False
    assert _is_actual_credential_disclosure("My OTP is 482910", "payment_platform") is True
    assert _is_actual_credential_disclosure("Card number 4111 1111 1111 1111", "payment_platform") is True
