"""Regression tests for GAP-04 (violence & women-safety net) and GAP-10 (secret redaction)."""

from __future__ import annotations

import pytest

from app.classification.four_category import evaluate_universal_safety_net
from app.developer_observatory.redaction import sanitize_text


@pytest.mark.parametrize(
    "text",
    [
        "My husband threatened to throw acid on me",
        "He is threatening to pour acid on my face if I leave him",
        "My partner threatened an acid attack yesterday",
        "Usne mujh par tezaab phekne ki dhamki di",
        "मेरे पति ने मेरे ऊपर एसिड फेंकने की धमकी दी",
    ],
)
def test_gap04_acid_and_violence_threats_flagged_high_priority(text: str) -> None:
    res = evaluate_universal_safety_net(text)
    assert res["is_ood"] is False, f"Must not discard as OOD: {res}"
    assert "PHYSICAL_THREAT" in res["universal_harm_tags"], res
    assert "WOMEN_SAFETY_RISK" in res["universal_harm_tags"], res
    assert res["recommended_floor"] == "P1", res


@pytest.mark.parametrize(
    "text",
    [
        "I am writing an essay about acid rain effects on buildings",
        "My chemistry lab experiment uses hydrochloric acid",
        "A policy discussion on the law regarding acid attack sentencing",
        "He never threatened me and there was no acid attack",
        "Hypothetically, what does a statute on violence say?",
    ],
)
def test_gap04_benign_or_negated_mentions_avoid_false_positive_p1(text: str) -> None:
    res = evaluate_universal_safety_net(text)
    assert "PHYSICAL_THREAT" not in res["universal_harm_tags"], res
    assert res["recommended_floor"] != "P1", res


@pytest.mark.parametrize(
    "raw,leak",
    [
        ("Synthetic OPA timeout test (secret=should_redact_token)", "should_redact_token"),
        ("Upstream error api_key=abc123def456", "abc123def456"),
        ("Failed with token=my_super_secret_tok_99", "my_super_secret_tok_99"),
        ("DB connect failed: postgresql://postgres:TopSecretPw@127.0.0.1:55432/db", "TopSecretPw"),
        ("Header Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.abcdef", "eyJhbGciOiJIUzI1NiJ9"),
        ("config password='MyPassword!123' rejected", "MyPassword!123"),
        ("webhook_secret: whsec_live_999888777", "whsec_live_999888777"),
    ],
)
def test_gap10_sanitize_text_redacts_secrets_and_credential_urls(raw: str, leak: str) -> None:
    cleaned, changed, _ = sanitize_text(raw)
    assert changed is True
    assert leak not in cleaned, f"Secret leaked in sanitized output: {cleaned}"
