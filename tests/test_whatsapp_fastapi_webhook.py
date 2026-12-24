"""Regression tests for canonical FastAPI WhatsApp webhook ingress (`/api/v1/integrations/whatsapp/webhook`)."""

from __future__ import annotations

import hashlib
import hmac
import json
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.integrations.whatsapp_fastapi_router import (
    _SEEN_MESSAGE_IDS,
    _SEEN_SET,
    router as wa_router,
)


def _make_client() -> TestClient:
    app = FastAPI()
    app.include_router(wa_router)
    return TestClient(app)


def _sign(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def test_get_verification_valid_and_invalid(monkeypatch):
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", "test_verify_tok_123")
    client = _make_client()

    ok = client.get(
        "/api/v1/integrations/whatsapp/webhook",
        params={"hub.mode": "subscribe", "hub.verify_token": "test_verify_tok_123", "hub.challenge": "987654"},
    )
    assert ok.status_code == 200
    assert ok.text == "987654"

    bad = client.get(
        "/api/v1/integrations/whatsapp/webhook",
        params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "987654"},
    )
    assert bad.status_code == 403

    missing_challenge = client.get(
        "/api/v1/integrations/whatsapp/webhook",
        params={"hub.mode": "subscribe", "hub.verify_token": "test_verify_tok_123"},
    )
    assert missing_challenge.status_code == 403

    wrong_mode = client.get(
        "/api/v1/integrations/whatsapp/webhook",
        params={"hub.mode": "unsubscribe", "hub.verify_token": "test_verify_tok_123", "hub.challenge": "987654"},
    )
    assert wrong_mode.status_code == 403

    # Verify WHATSAPP_WEBHOOK_VERIFY_TOKEN takes precedence over WHATSAPP_VERIFY_TOKEN
    monkeypatch.setenv("WHATSAPP_WEBHOOK_VERIFY_TOKEN", "preferred_webhook_tok_456")
    pref_ok = client.get(
        "/api/v1/integrations/whatsapp/webhook",
        params={"hub.mode": "subscribe", "hub.verify_token": "preferred_webhook_tok_456", "hub.challenge": "777888"},
    )
    assert pref_ok.status_code == 200
    assert pref_ok.text == "777888"
    assert pref_ok.headers["content-type"].startswith("text/plain")


def test_post_signature_and_idempotency(monkeypatch):
    _SEEN_MESSAGE_IDS.clear()
    _SEEN_SET.clear()
    monkeypatch.setenv("META_APP_SECRET", "test_app_secret_xyz")
    client = _make_client()

    payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "12345",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messages": [{"id": "wamid.TEST_DUP_001", "from": "910000000000", "type": "text", "text": {"body": "hello"}}],
                        },
                    }
                ],
            }
        ],
    }
    raw = json.dumps(payload).encode("utf-8")

    # Missing signature -> 403
    r_missing = client.post("/api/v1/integrations/whatsapp/webhook", content=raw)
    assert r_missing.status_code == 403

    # Bad signature -> 403
    r_bad = client.post(
        "/api/v1/integrations/whatsapp/webhook",
        content=raw,
        headers={"X-Hub-Signature-256": "sha256=" + "0" * 64},
    )
    assert r_bad.status_code == 403

    # Valid signature -> 200 + forwarded once
    fake_resp = AsyncMock()
    fake_resp.status_code = 200
    with patch("app.integrations.whatsapp_fastapi_router.httpx.AsyncClient.post", return_value=fake_resp) as mock_post:
        r_ok = client.post(
            "/api/v1/integrations/whatsapp/webhook",
            content=raw,
            headers={"X-Hub-Signature-256": _sign(raw, "test_app_secret_xyz"), "Content-Type": "application/json"},
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["status"] == "accepted"
        assert r_ok.json()["new_messages"] == 1
        assert mock_post.call_count == 1

        # Duplicate Meta retry -> 200 duplicate_ignored, NOT forwarded again
        r_dup = client.post(
            "/api/v1/integrations/whatsapp/webhook",
            content=raw,
            headers={"X-Hub-Signature-256": _sign(raw, "test_app_secret_xyz"), "Content-Type": "application/json"},
        )
        assert r_dup.status_code == 200
        assert r_dup.json()["status"] == "duplicate_ignored"
        assert mock_post.call_count == 1
