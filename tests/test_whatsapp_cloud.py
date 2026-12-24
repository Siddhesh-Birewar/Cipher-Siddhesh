"""Unit and proxy tests for CIPHER WhatsApp Cloud API integration."""

from __future__ import annotations

import hashlib
import hmac
import json
import time

from fastapi.testclient import TestClient

from app.intake.whatsapp_cloud import (
    LANGUAGE_CATALOG,
    build_whatsapp_language_list,
    check_service_window,
    is_allowed_meta_media_url,
    normalize_whatsapp_webhook,
    should_advance_delivery_status,
)
from scripts import n8n_webhook_proxy


def test_whatsapp_proxy_get_verification_and_hmac(monkeypatch) -> None:
    monkeypatch.setenv("WHATSAPP_APP_SECRET", "test_app_secret_123")
    monkeypatch.setenv("WHATSAPP_WEBHOOK_VERIFY_TOKEN", "verify_tok_xyz")

    client = TestClient(n8n_webhook_proxy.app)

    # Valid GET challenge
    ok_get = client.get(
        "/webhook/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "verify_tok_xyz", "hub.challenge": "998877"},
    )
    assert ok_get.status_code == 200
    assert ok_get.text == "998877"

    # Invalid GET verify token
    bad_get = client.get(
        "/webhook/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "998877"},
    )
    assert bad_get.status_code == 403

    # Missing signature -> 401
    raw = json.dumps({"object": "whatsapp_business_account", "entry": []}).encode("utf-8")
    no_sig = client.post("/webhook/whatsapp", content=raw, headers={"Content-Type": "application/json"})
    assert no_sig.status_code == 401

    # Invalid signature -> 401
    bad_sig = client.post(
        "/webhook/whatsapp",
        content=raw,
        headers={"Content-Type": "application/json", "X-Hub-Signature-256": "sha256=" + ("0" * 64)},
    )
    assert bad_sig.status_code == 401

    # Non-JSON -> 415
    bad_ct = client.post("/webhook/whatsapp", content=b"hello", headers={"Content-Type": "text/plain"})
    assert bad_ct.status_code == 415

    # Valid HMAC-SHA256 helper check
    valid_sig = "sha256=" + hmac.new(b"test_app_secret_123", raw, hashlib.sha256).hexdigest()
    assert n8n_webhook_proxy.verify_whatsapp_signature(raw, valid_sig, "test_app_secret_123") is True
    assert n8n_webhook_proxy.verify_whatsapp_signature(raw + b" ", valid_sig, "test_app_secret_123") is False


def test_whatsapp_language_list_pagination() -> None:
    assert len(LANGUAGE_CATALOG) == 11
    p1 = build_whatsapp_language_list(page=1)
    p2 = build_whatsapp_language_list(page=2)
    rows1 = p1["action"]["sections"][0]["rows"]
    rows2 = p2["action"]["sections"][0]["rows"]
    assert len(rows1) == 10
    assert rows1[-1]["id"] == "lang_page:2"
    assert len(rows2) == 3
    assert rows2[-1]["id"] == "lang_page:1"


def test_whatsapp_webhook_normalization_and_security_guards() -> None:
    payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "1068086146303178",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "metadata": {"phone_number_id": "1493579687178185"},
                            "messages": [
                                {
                                    "from": "919999900000",
                                    "id": "wamid.HBgM1",
                                    "timestamp": "1796970000",
                                    "type": "text",
                                    "text": {"body": "Fraudster asked for my UPI PIN"},
                                },
                                {
                                    "from": "919999900000",
                                    "id": "wamid.HBgM2",
                                    "timestamp": "1796970005",
                                    "type": "document",
                                    "document": {"id": "media123", "mime_type": "application/pdf", "filename": "stmt.pdf"},
                                },
                            ],
                            "statuses": [
                                {"id": "wamid.OUT1", "status": "delivered", "timestamp": "1796970010", "recipient_id": "919999900000"}
                            ],
                        },
                    },
                    {"field": "account_alerts", "value": {}},
                ],
            }
        ],
    }
    events = normalize_whatsapp_webhook(payload)
    assert len(events) == 4
    assert events[0].kind == "message"
    assert events[0].external_account_id == "whatsapp:1493579687178185"
    assert events[0].conversation_namespace == "whatsapp:1493579687178185:919999900000"
    assert events[0].sensitive_credential_detected is True
    assert events[1].initial_evidence_state == "STORED_PENDING_REVIEW"
    assert events[2].kind == "status"
    assert events[2].status == "delivered"
    assert events[3].kind == "unsupported"
    assert events[3].status == "NEEDS_REVIEW"


def test_whatsapp_media_url_window_and_status_monotonicity() -> None:
    assert is_allowed_meta_media_url("https://lookaside.fbsbx.com/whatsapp_business/attachments/?mid=1") is True
    assert is_allowed_meta_media_url("https://scontent.whatsapp.net/v/t62/file") is True
    assert is_allowed_meta_media_url("http://lookaside.fbsbx.com/insecure") is False
    assert is_allowed_meta_media_url("https://evil.example.com/payload.exe") is False

    now = time.time()
    assert check_service_window(now - 3600, now) == (True, None)
    assert check_service_window(now - 90000, now) == (False, "WINDOW_EXPIRED_TEMPLATE_REQUIRED")

    assert should_advance_delivery_status("sent", "delivered") is True
    assert should_advance_delivery_status("read", "delivered") is False
    assert should_advance_delivery_status("delivered", "sent") is False
