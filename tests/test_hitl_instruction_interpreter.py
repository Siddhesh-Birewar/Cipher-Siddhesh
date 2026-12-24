"""Unit tests for deterministic agentic HITL rationale instruction parsing."""

from __future__ import annotations

from app.admin_dashboard.hitl_service import parse_hitl_reclassification_instruction


def test_parse_hitl_reclassification_subcategory() -> None:
    res = parse_hitl_reclassification_instruction("Put it in UPI_FRAUD")
    assert res == {
        "target_domain": "ONLINE_FRAUD",
        "target_subcategory": "UPI_FRAUD",
        "matched_token": "UPI_FRAUD",
    }

    res2 = parse_hitl_reclassification_instruction("Please reclassify as PHISHING_BASED_FINANCIAL_FRAUD immediately")
    assert res2 == {
        "target_domain": "ONLINE_FRAUD",
        "target_subcategory": "PHISHING_BASED_FINANCIAL_FRAUD",
        "matched_token": "PHISHING_BASED_FINANCIAL_FRAUD",
    }


def test_parse_hitl_reclassification_primary_domain() -> None:
    res = parse_hitl_reclassification_instruction("move to WOMEN_SAFETY")
    assert res == {
        "target_domain": "WOMEN_SAFETY",
        "target_subcategory": None,
        "matched_token": "WOMEN_SAFETY",
    }


def test_parse_hitl_reclassification_rejects_unknown_or_passive_text() -> None:
    assert parse_hitl_reclassification_instruction("Put it in FAKE_NONEXISTENT_CATEGORY") is None
    assert parse_hitl_reclassification_instruction("Looks good to me, approved.") is None
    assert parse_hitl_reclassification_instruction("") is None
