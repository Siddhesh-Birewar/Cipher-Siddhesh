"""Automated tests for ExoCall outgoing webhook integration."""

from __future__ import annotations

import hashlib
import hmac
import json

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models import Base
from app.integrations.exocall_fastapi_router import router as exocall_router

TEST_SECRET = "test_exocall_webhook_secret_only"


def _sign(body: bytes, secret: str = TEST_SECRET) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


@pytest.fixture
async def exocall_app(monkeypatch):
    monkeypatch.setenv("EXOCALL_WEBHOOK_SECRET", TEST_SECRET)
    monkeypatch.setenv("EXOCALL_PHONE_NUMBER", "9429390686")
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    app = FastAPI()
    app.state.session_factory = async_sessionmaker(engine, expire_on_commit=False)
    app.include_router(exocall_router)
    yield app
    await engine.dispose()


@pytest.mark.asyncio
async def test_health_endpoint_no_secret_leak(exocall_app):
    async with AsyncClient(transport=ASGITransport(app=exocall_app), base_url="http://test") as c:
        r = await c.get("/api/v1/integrations/exocall/health")
        assert r.status_code == 200
        data = r.json()
        assert data["webhook_secret_configured"] is True
        assert TEST_SECRET not in r.text


@pytest.mark.asyncio
async def test_invalid_signature_rejected(exocall_app):
    raw = json.dumps({"event": "call.analyzed", "data": {"call_id": "bad1"}}).encode()
    async with AsyncClient(transport=ASGITransport(app=exocall_app), base_url="http://test") as c:
        r = await c.post(
            "/api/v1/integrations/exocall/webhook",
            content=raw,
            headers={"Content-Type": "application/json", "X-Exocall-Signature": "sha256=deadbeef"},
        )
        assert r.status_code == 401


@pytest.mark.asyncio
async def test_call_completed_acknowledges_without_registering(exocall_app):
    raw = json.dumps({"event": "call.completed", "data": {"call_id": "c-comp-1"}}).encode()
    async with AsyncClient(transport=ASGITransport(app=exocall_app), base_url="http://test") as c:
        r = await c.post(
            "/api/v1/integrations/exocall/webhook",
            content=raw,
            headers={"Content-Type": "application/json", "X-Exocall-Signature": _sign(raw)},
        )
        assert r.status_code == 200
        assert r.json()["registered"] is False
        assert r.json()["status"] == "acknowledged_awaiting_analysis"


@pytest.mark.asyncio
async def test_confirmed_call_analyzed_registers_redacts_and_is_idempotent(exocall_app):
    payload = {
        "event": "call.analyzed",
        "data": {
            "call_id": "c-ok-101",
            "from_number": "+919876543210",
            "duration_seconds": 62,
            "transcript": (
                "Agent: Tell me your complaint.\n"
                "Caller: UPI fraud of 5000 INR, email demo.caller@example.com, OTP 654321 shared.\n"
                "Agent: Should I register this complaint?\n"
                "Caller: Yes, confirm and register it."
            ),
            "call_analysis": {
                "call_summary": "UPI fraud of 5000 INR in Pune; caller shared OTP 654321.",
                "citizen_name": "Demo Caller",
                "location": "Pune, Maharashtra",
            },
        },
    }
    raw = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json", "X-Exocall-Signature": _sign(raw)}
    async with AsyncClient(transport=ASGITransport(app=exocall_app), base_url="http://test") as c:
        r1 = await c.post("/api/v1/integrations/exocall/webhook", content=raw, headers=headers)
        r2 = await c.post("/api/v1/integrations/exocall/webhook", content=raw, headers=headers)
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["registered"] is True
    assert d1["grievance_id"].startswith("CIPHER-")
    assert d1["secret_redacted"] is True
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["already_registered"] is True
    assert d2["grievance_id"] == d1["grievance_id"]


@pytest.mark.asyncio
async def test_declined_call_never_registers(exocall_app):
    payload = {
        "event": "call.analyzed",
        "data": {
            "call_id": "c-no-202",
            "from_number": "+919876543210",
            "transcript": "Caller: No, do not register my complaint right now.",
            "call_analysis": {
                "call_summary": "Caller declined registration.",
                "citizen_name": "Demo Caller",
                "email": "demo@example.com",
                "location": "Mumbai",
            },
        },
    }
    raw = json.dumps(payload).encode("utf-8")
    async with AsyncClient(transport=ASGITransport(app=exocall_app), base_url="http://test") as c:
        r = await c.post(
            "/api/v1/integrations/exocall/webhook",
            content=raw,
            headers={"Content-Type": "application/json", "X-Exocall-Signature": _sign(raw)},
        )
    assert r.status_code == 200
    assert r.json()["registered"] is False
    assert r.json()["grievance_id"] is None
