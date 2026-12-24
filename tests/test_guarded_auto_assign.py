"""Focused regression tests for the guarded mechanical AUTO_ASSIGN gate."""

from __future__ import annotations

import pytest

from app.orchestrator.auto_assign import (
    HARD_PROHIBITED_ACTIONS,
    evaluate_guarded_auto_assign,
)


def _base_kwargs(**overrides):
    data = {
        "domain": "ONLINE_FRAUD",
        "subcategory_code": "UPI_FRAUD",
        "subcategory_policy_status": "APPROVED",
        "allowed_actions": ["AUTO_ASSIGN", "REQUEST_HUMAN_REVIEW"],
        "blocked_actions": ["AUTO_CLOSE", "AUTO_RESOLVE", "AI_REJECT", "AI_DETERMINE_LIABILITY"],
        "required_obligations": ["REDACT_PROTECTED_IDENTITY"],
        "opa_technical_decision": "ALLOW",
        "classification_confidence": 0.95,
        "domain_conflict": False,
        "effective_sensitive": False,
        "identity_hiding": False,
        "human_review_required": False,
        "incident_jurisdiction": {"code": "KA_BLR", "state_code": "KA", "status": "RESOLVED"},
        "selected_department": {"department_code": "DEPT_ONLINE_FRAUD", "jurisdiction_scope": "KA_BLR"},
        "candidate_officer": {
            "officer_id": "off-test-01",
            "department_code": "DEPT_ONLINE_FRAUD",
            "allowed_domains": ["ONLINE_FRAUD"],
            "jurisdiction_scope": "KA_BLR",
            "sensitive_clearance": False,
            "capacity_limit": 25,
            "is_active": True,
            "approval_status": "APPROVED",
        },
        "officer_active_assignments": 3,
    }
    data.update(overrides)
    return data


def test_eligible_non_sensitive_subcategory_permits_auto_assign() -> None:
    res = evaluate_guarded_auto_assign(**_base_kwargs())
    assert res["permitted"] is True
    assert res["status"] == "AUTO_ASSIGNED"
    assert res["assigned_officer"]["officer_id"] == "off-test-01"
    assert res["human_review_required"] is False
    assert res["reason_codes"] == []
    assert set(res["prohibited_actions_enforced"]) == HARD_PROHIBITED_ACTIONS


def test_auto_assign_preserves_mandatory_human_review_flag() -> None:
    # Mechanical assignment may proceed ONLY when explicitly allowed,
    # and MUST NEVER clear human_review_required.
    res = evaluate_guarded_auto_assign(**_base_kwargs(human_review_required=True))
    assert res["permitted"] is True
    assert res["assigned_officer"]["officer_id"] == "off-test-01"
    assert res["human_review_required"] is True
    assert res["substantive_review_preserved"] is True


def test_pending_subcategory_and_missing_subcategory_never_infer_from_primary() -> None:
    r_pending = evaluate_guarded_auto_assign(**_base_kwargs(subcategory_policy_status="PENDING_APPROVAL"))
    assert r_pending["permitted"] is False
    assert r_pending["assigned_officer"] is None
    assert "SUBCATEGORY_POLICY_NOT_EXECUTABLE:PENDING_APPROVAL" in r_pending["reason_codes"]

    r_missing = evaluate_guarded_auto_assign(**_base_kwargs(subcategory_code=None, subcategory_policy_status="UNCONFIGURED"))
    assert r_missing["permitted"] is False
    assert "SUBCATEGORY_MISSING" in r_missing["reason_codes"]


@pytest.mark.parametrize("bad_opa", ["DENY", "REQUIRE_APPROVAL", "UNDEFINED", "FAILED"])
def test_non_allow_opa_blocks_auto_assign(bad_opa: str) -> None:
    res = evaluate_guarded_auto_assign(**_base_kwargs(opa_technical_decision=bad_opa))
    assert res["permitted"] is False
    assert f"OPA_NOT_ALLOW:{bad_opa}" in res["reason_codes"]


def test_missing_or_blocked_auto_assign_permission_denies() -> None:
    r_missing = evaluate_guarded_auto_assign(**_base_kwargs(allowed_actions=["REQUEST_HUMAN_REVIEW"]))
    assert r_missing["permitted"] is False
    assert "AUTO_ASSIGN_NOT_PERMITTED" in r_missing["reason_codes"]

    r_blocked = evaluate_guarded_auto_assign(**_base_kwargs(blocked_actions=["AUTO_ASSIGN", "AUTO_CLOSE"]))
    assert r_blocked["permitted"] is False
    assert "AUTO_ASSIGN_BLOCKED" in r_blocked["reason_codes"]


def test_low_confidence_missing_confidence_and_conflict_deny() -> None:
    r_low = evaluate_guarded_auto_assign(**_base_kwargs(classification_confidence=0.74))
    assert r_low["permitted"] is False
    assert "LOW_CLASSIFICATION_CONFIDENCE" in r_low["reason_codes"]

    r_none = evaluate_guarded_auto_assign(**_base_kwargs(classification_confidence=None))
    assert r_none["permitted"] is False
    assert "CLASSIFICATION_CONFIDENCE_MISSING" in r_none["reason_codes"]

    r_conf = evaluate_guarded_auto_assign(**_base_kwargs(domain_conflict=True))
    assert r_conf["permitted"] is False
    assert "CLASSIFICATION_CONFLICT" in r_conf["reason_codes"]


def test_missing_unverified_or_mismatched_jurisdiction_denies() -> None:
    r_unv = evaluate_guarded_auto_assign(**_base_kwargs(incident_jurisdiction={"code": None, "state_code": None, "status": "UNVERIFIED"}))
    assert r_unv["permitted"] is False
    assert "JURISDICTION_UNVERIFIED" in r_unv["reason_codes"]

    r_dept_mm = evaluate_guarded_auto_assign(
        **_base_kwargs(incident_jurisdiction={"code": "MH_PNQ", "state_code": "MH", "status": "RESOLVED"})
    )
    assert r_dept_mm["permitted"] is False
    assert "DEPARTMENT_JURISDICTION_MISMATCH" in r_dept_mm["reason_codes"]
    assert "OFFICER_JURISDICTION_MISMATCH" in r_dept_mm["reason_codes"]


def test_inactive_unapproved_mismatched_and_over_capacity_officer_deny() -> None:
    off_base = _base_kwargs()["candidate_officer"]

    r_inact = evaluate_guarded_auto_assign(**_base_kwargs(candidate_officer={**off_base, "is_active": False}))
    assert "OFFICER_INACTIVE" in r_inact["reason_codes"]

    r_unapp = evaluate_guarded_auto_assign(**_base_kwargs(candidate_officer={**off_base, "approval_status": "PENDING_APPROVAL"}))
    assert "OFFICER_NOT_APPROVED" in r_unapp["reason_codes"]

    r_dept = evaluate_guarded_auto_assign(**_base_kwargs(candidate_officer={**off_base, "department_code": "DEPT_OTHER"}))
    assert "OFFICER_DEPARTMENT_MISMATCH" in r_dept["reason_codes"]

    r_dom = evaluate_guarded_auto_assign(**_base_kwargs(candidate_officer={**off_base, "allowed_domains": ["CYBERCRIME"]}))
    assert "OFFICER_DOMAIN_MISMATCH" in r_dom["reason_codes"]

    r_cap = evaluate_guarded_auto_assign(**_base_kwargs(officer_active_assignments=25))
    assert r_cap["permitted"] is False
    assert "OFFICER_AT_CAPACITY" in r_cap["reason_codes"]

    r_none = evaluate_guarded_auto_assign(**_base_kwargs(candidate_officer=None))
    assert "NO_ELIGIBLE_OFFICER" in r_none["reason_codes"]


@pytest.mark.parametrize("prot_domain", ["WOMEN_SAFETY", "CHILD_SAFETY"])
def test_protected_domains_sensitive_identity_hiding_and_specialist_obligations_excluded(prot_domain: str) -> None:
    r_dom = evaluate_guarded_auto_assign(**_base_kwargs(domain=prot_domain))
    assert r_dom["permitted"] is False
    assert "PROTECTED_DOMAIN_EXCLUDED" in r_dom["reason_codes"]

    r_sens = evaluate_guarded_auto_assign(**_base_kwargs(effective_sensitive=True))
    assert "SENSITIVE_CASE_EXCLUDED" in r_sens["reason_codes"]

    r_idh = evaluate_guarded_auto_assign(**_base_kwargs(identity_hiding=True))
    assert "IDENTITY_HIDING_CASE_EXCLUDED" in r_idh["reason_codes"]

    r_spec = evaluate_guarded_auto_assign(**_base_kwargs(required_obligations=["RESTRICTED_SPECIALIST_ONLY"]))
    assert "SPECIALIST_ONLY_OBLIGATION_ACTIVE" in r_spec["reason_codes"]


def test_deterministic_idempotency() -> None:
    kw = _base_kwargs(human_review_required=True)
    r1 = evaluate_guarded_auto_assign(**kw)
    r2 = evaluate_guarded_auto_assign(**kw)
    assert r1 == r2
