"""Automated security and routing tests for app/integrations/whatsapp_webhook_gateway.py."""

from __future__ import annotations

import hashlib
import hmac
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
import httpx

from app.integrations import whatsapp_webhook_gateway as gw


def _sign(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def test_gateway_get_verification_valid_and_invalid(monkeypatch) -> None:
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", "verify_tok_unit_123456")
    client = TestClient(gw.app)

    ok = client.get(
        "/webhook/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "verify_tok_unit_123456", "hub.challenge": "123456789"},
    )
    assert ok.status_code == 200
    assert ok.text == "123456789"
    assert ok.headers["content-type"].startswith("text/plain")

    bad_tok = client.get(
        "/webhook/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "wrong_tok", "hub.challenge": "123456789"},
    )
    assert bad_tok.status_code == 403

    bad_mode = client.get(
        "/webhook/whatsapp",
        params={"hub.mode": "unsubscribe", "hub.verify_token": "verify_tok_unit_123456", "hub.challenge": "123456789"},
    )
    assert bad_mode.status_code == 403

    missing_challenge = client.get(
        "/webhook/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "verify_tok_unit_123456"},
    )
    assert missing_challenge.status_code == 403


def test_gateway_strict_path_and_method_restrictions(monkeypatch) -> None:
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", "verify_tok_unit_123456")
    client = TestClient(gw.app)

    for path in ["/", "/rest", "/api", "/webhook-test", "/webhook-test/whatsapp", "/webhook/other", "/webhook/whatsapp/"]:
        r = client.get(path)
        assert r.status_code == 404, f"Expected 404 for {path}, got {r.status_code}"

    for method in ["put", "patch", "delete", "options", "head"]:
        r = getattr(client, method)("/webhook/whatsapp")
        assert r.status_code == 405, f"Expected 405 for {method.upper()}, got {r.status_code}"


def test_gateway_post_hmac_validation_and_forwarding(monkeypatch) -> None:
    secret = "0123456789abcdef0123456789abcdef"
    monkeypatch.setenv("META_APP_SECRET", secret)
    monkeypatch.delenv("WHATSAPP_APP_SECRET", raising=False)
    client = TestClient(gw.app)

    raw_payload = b'{"object": "whatsapp_business_account",  "entry": []}'
    sig = _sign(raw_payload, secret)

    fake_resp = httpx.Response(status_code=200, content=b'{"status":"accepted"}', headers={"content-type": "application/json"})
    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=fake_resp)) as mock_post:
        ok = client.post(
            "/webhook/whatsapp",
            content=raw_payload,
            headers={
                "Content-Type": "application/json",
                "X-Hub-Signature-256": sig,
                "Authorization": "Bearer untrusted-ext",
                "Cookie": "session=untrusted",
            },
        )
        assert ok.status_code == 200
        assert ok.json() == {"status": "accepted"}
        assert mock_post.await_count == 1
        call_kwargs = mock_post.await_args.kwargs
        assert mock_post.await_args.args[0] == gw.UPSTREAM_WEBHOOK_URL
        assert call_kwargs["content"] == raw_payload
        fwd_headers_lower = {k.lower(): v for k, v in call_kwargs["headers"].items()}
        assert "authorization" not in fwd_headers_lower
        assert "cookie" not in fwd_headers_lower
        assert "x-hub-signature-256" not in fwd_headers_lower
        assert fwd_headers_lower["content-type"] == "application/json"

    with patch("httpx.AsyncClient.post", new=AsyncMock()) as mock_post_bad:
        bad_sig = client.post(
            "/webhook/whatsapp",
            content=raw_payload,
            headers={"Content-Type": "application/json", "X-Hub-Signature-256": "sha256=" + ("0" * 64)},
        )
        assert bad_sig.status_code == 401
        assert mock_post_bad.await_count == 0

        missing_sig = client.post(
            "/webhook/whatsapp",
            content=raw_payload,
            headers={"Content-Type": "application/json"},
        )
        assert missing_sig.status_code == 401
        assert mock_post_bad.await_count == 0


def test_gateway_fails_closed_when_secret_missing_and_rejects_oversized(monkeypatch) -> None:
    monkeypatch.delenv("META_APP_SECRET", raising=False)
    monkeypatch.delenv("WHATSAPP_APP_SECRET", raising=False)
    monkeypatch.setattr(gw, "get_meta_app_secret", lambda: "")
    client = TestClient(gw.app)

    r_no_sec = client.post(
        "/webhook/whatsapp",
        content=b"{}",
        headers={"Content-Type": "application/json", "X-Hub-Signature-256": "sha256=" + ("a" * 64)},
    )
    assert r_no_sec.status_code == 401

    monkeypatch.setattr(gw, "get_meta_app_secret", lambda: "sec")
    monkeypatch.setattr(gw, "MAX_BODY_BYTES", 16)
    r_big = client.post(
        "/webhook/whatsapp",
        content=b"x" * 32,
        headers={"Content-Type": "application/json", "X-Hub-Signature-256": _sign(b"x" * 32, "sec")},
    )
    assert r_big.status_code == 413


def test_gateway_upstream_timeout_and_connect_error(monkeypatch) -> None:
    secret = "sec_timeout_test"
    monkeypatch.setattr(gw, "get_meta_app_secret", lambda: secret)
    client = TestClient(gw.app)
    payload = b'{"entry":[]}'
    headers = {"Content-Type": "application/json", "X-Hub-Signature-256": _sign(payload, secret)}

    with patch("httpx.AsyncClient.post", new=AsyncMock(side_effect=httpx.ReadTimeout("slow"))):
        r_to = client.post("/webhook/whatsapp", content=payload, headers=headers)
        assert r_to.status_code == 504

    with patch("httpx.AsyncClient.post", new=AsyncMock(side_effect=httpx.ConnectError("down"))):
        r_conn = client.post("/webhook/whatsapp", content=payload, headers=headers)
        assert r_conn.status_code == 502
