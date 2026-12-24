"""Regression tests for Policy Intelligence (advisory RAG), candidate OPA rules,
Overall Application Administrator (`app_admin`) RBAC, and idempotent system escalations.
"""

from __future__ import annotations

from app.app_admin.service import (
    CITIZEN_SAFE_FAILURE_MESSAGE,
    build_escalation_idempotency_key,
    safe_citizen_error_message,
)
from app.policy.intelligence import (
    build_candidate_rego_snippet,
    classify_policy_provision,
    split_pages_into_chunks,
    validate_rego_strict,
)


def test_policy_provision_classification_separates_guidance_and_critical_rules() -> None:
    guidance = (
        "When collecting citizen statements for online fraud cases, intake officers should "
        "ask for the payment app name, date of transaction, and approximate amount involved."
    )
    critical = (
        "Sensitive cases involving child safety MUST NOT be auto-closed or rejected by AI; "
        "mandatory written approval from a specialist officer is required within 24 hours."
    )
    assert classify_policy_provision(guidance) == "PROCEDURAL_GUIDANCE"
    assert classify_policy_provision(critical) == "CRITICAL_PROVISION"


def test_split_pages_preserves_page_numbers_and_kinds() -> None:
    pages = [
        (1, "Citizens should attach a readable screenshot of the transaction receipt when available."),
        (2, "Officers shall not disclose protected victim identity details to unauthorized parties."),
    ]
    chunks = split_pages_into_chunks(pages)
    assert len(chunks) == 2
    assert chunks[0]["page_number"] == 1
    assert chunks[0]["chunk_kind"] == "PROCEDURAL_GUIDANCE"
    assert chunks[1]["page_number"] == 2
    assert chunks[1]["chunk_kind"] == "CRITICAL_PROVISION"


def test_candidate_rego_snippet_passes_opa_check_strict() -> None:
    rego = build_candidate_rego_snippet(
        rule_id="prul-test001",
        department_code="ONLINE_FRAUD",
        provision="Mandatory approval required before closing high-value fraud complaints.",
    )
    assert "PENDING_APPROVAL" in rego
    ok, msg = validate_rego_strict(rego)
    assert ok is True, f"OPA strict failed: {msg}"


def test_invalid_rego_rejected_by_strict_validation() -> None:
    ok, _msg = validate_rego_strict("package broken\nthis is not valid rego {{")
    assert ok is False


def test_escalation_idempotency_key_is_deterministic_and_scoped() -> None:
    k1 = build_escalation_idempotency_key(
        execution_id="exec-1",
        stage="policy_opa",
        reason_code="OPA_ERROR_FAIL_CLOSED",
        attempted_tool="policy_opa",
    )
    k2 = build_escalation_idempotency_key(
        execution_id="exec-1",
        stage="POLICY_OPA",
        reason_code="opa_error_fail_closed",
        attempted_tool="policy_opa",
    )
    k3 = build_escalation_idempotency_key(
        execution_id="exec-2",
        stage="policy_opa",
        reason_code="OPA_ERROR_FAIL_CLOSED",
        attempted_tool="policy_opa",
    )
    assert k1 == k2
    assert k1 != k3


def test_citizen_safe_failure_message_never_exposes_internal_details() -> None:
    msg = safe_citizen_error_message("DATABASE_ERROR")
    assert msg == CITIZEN_SAFE_FAILURE_MESSAGE
    for forbidden in ("Traceback", "asyncpg", "postgresql", "password", "OPA", "qwen"):
        assert forbidden.lower() not in msg.lower()
