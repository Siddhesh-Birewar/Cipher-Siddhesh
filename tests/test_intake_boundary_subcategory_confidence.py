"""Regression tests for intake boundary isolation, unresolved location filtering,
UPI/vishing subcategory refinement, and confidence/reason-code consistency.
"""

from __future__ import annotations

import pytest

from app.intake.portal_service import (
    is_unresolved_location_reference,
    refine_online_fraud_subcategory,
)
from app.policy.agent import PolicyEvaluationRequest


def test_unresolved_location_reference_rejected_but_real_location_allowed() -> None:
    assert is_unresolved_location_reference("near the mentioned location") is True
    assert is_unresolved_location_reference("the mentioned location") is True
    assert is_unresolved_location_reference("same location") is True
    assert is_unresolved_location_reference("above location") is True
    assert is_unresolved_location_reference("as mentioned") is True
    assert is_unresolved_location_reference("Not specified") is True
    assert is_unresolved_location_reference("") is True
    assert is_unresolved_location_reference(None) is True

    assert is_unresolved_location_reference("Bengaluru, Karnataka") is False
    assert is_unresolved_location_reference("Indiranagar 100 Feet Road, Bengaluru") is False
    assert is_unresolved_location_reference("Mumbai, Maharashtra") is False


def test_online_fraud_subcategory_distinguishes_upi_vishing_and_shopping() -> None:
    upi_vishing_narrative = (
        "I received a phone call from someone claiming to be a bank customer support representative. "
        "The caller told me that my UPI account required verification and instructed me to approve a UPI request. "
        "Shortly afterward, Rs 4,850 was debited from my bank account through a UPI transaction to an unknown beneficiary."
    )
    refined, note = refine_online_fraud_subcategory(upi_vishing_narrative, "ONLINE_SHOPPING_FRAUD")
    assert refined == "UPI_FRAUD"
    assert note is not None

    pure_vishing_narrative = (
        "An unknown caller claiming to be a bank officer threatened to block my account "
        "and impersonated customer support over a phone call."
    )
    refined_v, note_v = refine_online_fraud_subcategory(pure_vishing_narrative, "ONLINE_SHOPPING_FRAUD")
    assert refined_v == "FRAUD_CALLS_AND_VISHING"
    assert note_v is not None

    real_shopping_narrative = (
        "I ordered a laptop from a fake e-commerce shopping website and paid Rs 3,500 "
        "via UPI, but the seller never shipped the package."
    )
    refined_s, note_s = refine_online_fraud_subcategory(real_shopping_narrative, "ONLINE_SHOPPING_FRAUD")
    assert refined_s == "ONLINE_SHOPPING_FRAUD"
    assert note_s is None


def test_policy_evaluation_request_supports_confidence_present_flag() -> None:
    req_present = PolicyEvaluationRequest(
        grievance_id="CIPHER-TEST-1",
        category_id="ONLINE_FRAUD",
        subcategory_id="UPI_FRAUD",
        classification_confidence=0.95,
        confidence_present=True,
    )
    assert req_present.confidence_present is True
    assert req_present.classification_confidence == pytest.approx(0.95)

    req_missing = PolicyEvaluationRequest(
        grievance_id="CIPHER-TEST-2",
        category_id="ONLINE_FRAUD",
        subcategory_id="UPI_FRAUD",
        classification_confidence=0.0,
        confidence_present=False,
    )
    assert req_missing.confidence_present is False


def test_pending_policy_still_requires_human_review_even_with_high_confidence() -> None:
    """Ensure confidence fix NEVER weakens human-review requirement for PENDING_APPROVAL policies."""
    from pathlib import Path

    src = Path("app/policy/agent.py").read_text(encoding="utf-8")
    assert 'if not conf_present:\n            reasons.append("CLASSIFICATION_CONFIDENCE_MISSING")' in src
    assert 'elif not confidence_ok:\n            reasons.append("LOW_CLASSIFICATION_CONFIDENCE")' in src
    assert 'if coverage_status != "APPROVED":\n            reasons.append(f"POLICY_COVERAGE_{coverage_status}")' in src


@pytest.mark.asyncio
async def test_langgraph_preserves_high_intake_confidence_when_dispatch_omits_it() -> None:
    """Reproduce exec-73f07ec77ca1: initial_state has 0.95; dispatch omits/zeroes confidence."""
    from langgraph.checkpoint.memory import InMemorySaver
    from app.orchestrator.langgraph_checkpoint import build_thread_config
    from app.orchestrator.langgraph_master import build_cipher_master_graph

    seen_conf: list[float | None] = []

    async def _classify(st: dict) -> dict:
        # Simulate _lg_classify keeping state's authoritative intake confidence when raw is None/0.0
        raw_c = None
        resolved_c = st.get("classification_confidence") if raw_c in (None, 0.0) else raw_c
        return {
            "primary_domain": "ONLINE_FRAUD",
            "subcategory": "UPI_FRAUD",
            "confidence": resolved_c,
            "sensitive": False,
        }

    async def _noop(_st: dict) -> dict:
        return {"status": "COMPLETED"}

    async def _opa(st: dict) -> dict:
        seen_conf.append(st.get("classification_confidence"))
        return {
            "decision": "HUMAN_REVIEW_REQUIRED",
            "reason_codes": ["POLICY_COVERAGE_PENDING_APPROVAL"],
            "human_review_required": True,
        }

    graph = build_cipher_master_graph(
        checkpointer=InMemorySaver(),
        classify_fn=_classify,
        case_memory_fn=_noop,
        duplicate_fn=_noop,
        opa_policy_fn=_opa,
        routing_fn=_noop,
        assignment_fn=_noop,
        langsmith_enabled=False,
    )
    out = await graph.ainvoke(
        {
            "execution_id": "exec-test-conf-high",
            "grievance_id": "CIPHER-TEST-CONF-HIGH",
            "trace_id": "corr-test-conf-high",
            "primary_domain": "ONLINE_FRAUD",
            "subcategory": "UPI_FRAUD",
            "classification_confidence": 0.95,
            "sensitive": False,
        },
        config=build_thread_config("exec-test-conf-high"),
    )
    assert seen_conf == [pytest.approx(0.95)]
    state_vals = out if isinstance(out, dict) else {}
    assert "LOW_CLASSIFICATION_CONFIDENCE" not in (state_vals.get("policy_reason_codes") or [])
    assert "CLASSIFICATION_CONFIDENCE_MISSING" not in (state_vals.get("policy_reason_codes") or [])
    assert "POLICY_COVERAGE_PENDING_APPROVAL" in (state_vals.get("policy_reason_codes") or [])


@pytest.mark.asyncio
async def test_langgraph_emits_distinct_missing_vs_low_confidence_reasons() -> None:
    from langgraph.checkpoint.memory import InMemorySaver
    from app.orchestrator.langgraph_checkpoint import build_thread_config
    from app.orchestrator.langgraph_master import build_cipher_master_graph

    async def _noop(_st: dict) -> dict:
        return {"status": "COMPLETED"}

    async def _opa(_st: dict) -> dict:
        return {"decision": "HUMAN_REVIEW_REQUIRED", "reason_codes": [], "human_review_required": True}

    # Case 1: genuinely missing confidence (None)
    async def _cls_none(_st: dict) -> dict:
        return {"primary_domain": "ONLINE_FRAUD", "subcategory": "UPI_FRAUD", "confidence": None, "sensitive": False}

    g1 = build_cipher_master_graph(
        checkpointer=InMemorySaver(),
        classify_fn=_cls_none,
        case_memory_fn=_noop,
        duplicate_fn=_noop,
        opa_policy_fn=_opa,
        routing_fn=_noop,
        assignment_fn=_noop,
    )
    out1 = await g1.ainvoke(
        {"execution_id": "exec-test-none", "grievance_id": "CIPHER-TEST-NONE", "trace_id": "t1", "primary_domain": "ONLINE_FRAUD"},
        config=build_thread_config("exec-test-none"),
    )
    codes1 = out1.get("policy_reason_codes") or []
    assert "CLASSIFICATION_CONFIDENCE_MISSING" in codes1
    assert "LOW_CLASSIFICATION_CONFIDENCE" not in codes1

    # Case 2: genuinely low confidence (0.42)
    async def _cls_low(_st: dict) -> dict:
        return {"primary_domain": "ONLINE_FRAUD", "subcategory": "UPI_FRAUD", "confidence": 0.42, "sensitive": False}

    g2 = build_cipher_master_graph(
        checkpointer=InMemorySaver(),
        classify_fn=_cls_low,
        case_memory_fn=_noop,
        duplicate_fn=_noop,
        opa_policy_fn=_opa,
        routing_fn=_noop,
        assignment_fn=_noop,
    )
    out2 = await g2.ainvoke(
        {"execution_id": "exec-test-low", "grievance_id": "CIPHER-TEST-LOW", "trace_id": "t2", "primary_domain": "ONLINE_FRAUD"},
        config=build_thread_config("exec-test-low"),
    )
    codes2 = out2.get("policy_reason_codes") or []
    assert "LOW_CLASSIFICATION_CONFIDENCE" in codes2
    assert "CLASSIFICATION_CONFIDENCE_MISSING" not in codes2


def test_sim_swap_refinement_preserves_genuine_sim_swap_and_fixes_upi_vishing() -> None:
    fake_sim_swap_narrative = (
        "I received a phone call from someone claiming to be a customer support executive from my bank. "
        "They told me my UPI account would be blocked unless I completed verification and asked me to approve "
        "a UPI request. Rs 4,850 was debited from my bank account."
    )
    refined, note = refine_online_fraud_subcategory(fake_sim_swap_narrative, "SIM_SWAP_RELATED_FINANCIAL_FRAUD")
    assert refined == "UPI_FRAUD"
    assert note is not None and "SIM_SWAP" in note

    genuine_sim_swap_narrative = (
        "My mobile lost signal suddenly and my telecom carrier confirmed a duplicate SIM swap was issued "
        "without my consent. Shortly afterward, money was debited from my bank account."
    )
    kept, kept_note = refine_online_fraud_subcategory(genuine_sim_swap_narrative, "SIM_SWAP_RELATED_FINANCIAL_FRAUD")
    assert kept == "SIM_SWAP_RELATED_FINANCIAL_FRAUD"
    assert kept_note is None


@pytest.mark.asyncio
async def test_langgraph_routing_contract_separates_auto_policy_ops_and_sensitive() -> None:
    from langgraph.checkpoint.memory import InMemorySaver
    from app.orchestrator.langgraph_checkpoint import build_thread_config
    from app.orchestrator.langgraph_master import build_cipher_master_graph

    async def _noop(_st: dict) -> dict:
        return {"status": "COMPLETED"}

    async def _cls_high(_st: dict) -> dict:
        return {"primary_domain": "ONLINE_FRAUD", "subcategory": "UPI_FRAUD", "confidence": 0.95, "confidence_source": "intake_qwen3", "sensitive": False}

    async def _cls_sens(_st: dict) -> dict:
        return {"primary_domain": "WOMEN_SAFETY", "subcategory": "STALKING", "confidence": 0.95, "confidence_source": "intake_qwen3", "sensitive": True}

    async def _opa_allow(_st: dict) -> dict:
        return {"decision": "ALLOW", "reason_codes": ["POLICY_COVERAGE_APPROVED"], "human_review_required": False}

    async def _opa_pending(_st: dict) -> dict:
        return {"decision": "HUMAN_REVIEW_REQUIRED", "reason_codes": ["POLICY_COVERAGE_PENDING_APPROVAL"], "human_review_required": True}

    async def _opa_fail(_st: dict) -> dict:
        raise RuntimeError("OPA connection refused")

    # 1. High-conf, non-sensitive, approved policy -> auto-continue (no interrupt)
    g_auto = build_cipher_master_graph(
        checkpointer=InMemorySaver(), classify_fn=_cls_high, case_memory_fn=_noop,
        duplicate_fn=_noop, opa_policy_fn=_opa_allow, routing_fn=_noop, assignment_fn=_noop,
    )
    out_auto = await g_auto.ainvoke(
        {"execution_id": "exec-auto-1", "grievance_id": "G-AUTO", "trace_id": "t-auto", "primary_domain": "ONLINE_FRAUD", "classification_confidence": 0.95},
        config=build_thread_config("exec-auto-1"),
    )
    assert out_auto.get("escalation_target") is None
    assert out_auto.get("auto_approved") is True
    assert out_auto.get("human_review_required") is False

    # 2. High-conf, pending policy -> POLICY_GOVERNANCE (NOT CENTRAL_OPERATIONS or LOW_CLASSIFICATION_CONFIDENCE)
    g_pend = build_cipher_master_graph(
        checkpointer=InMemorySaver(), classify_fn=_cls_high, case_memory_fn=_noop,
        duplicate_fn=_noop, opa_policy_fn=_opa_pending, routing_fn=_noop, assignment_fn=_noop,
    )
    out_pend = await g_pend.ainvoke(
        {"execution_id": "exec-pend-1", "grievance_id": "G-PEND", "trace_id": "t-pend", "primary_domain": "ONLINE_FRAUD", "classification_confidence": 0.95},
        config=build_thread_config("exec-pend-1"),
    )
    assert out_pend.get("escalation_target") == "POLICY_GOVERNANCE"
    assert out_pend.get("human_review_required") is True
    assert "LOW_CLASSIFICATION_CONFIDENCE" not in (out_pend.get("policy_reason_codes") or [])

    # 3. OPA error -> CENTRAL_OPERATIONS (fail-closed)
    g_err = build_cipher_master_graph(
        checkpointer=InMemorySaver(), classify_fn=_cls_high, case_memory_fn=_noop,
        duplicate_fn=_noop, opa_policy_fn=_opa_fail, routing_fn=_noop, assignment_fn=_noop,
    )
    out_err = await g_err.ainvoke(
        {"execution_id": "exec-err-1", "grievance_id": "G-ERR", "trace_id": "t-err", "primary_domain": "ONLINE_FRAUD", "classification_confidence": 0.95},
        config=build_thread_config("exec-err-1"),
    )
    assert out_err.get("escalation_target") == "CENTRAL_OPERATIONS"
    assert "OPA_ERROR_FAIL_CLOSED" in (out_err.get("policy_reason_codes") or [])

    # 4. Sensitive domain -> SENSITIVE_SPECIALIST
    g_sens = build_cipher_master_graph(
        checkpointer=InMemorySaver(), classify_fn=_cls_sens, case_memory_fn=_noop,
        duplicate_fn=_noop, opa_policy_fn=_opa_allow, routing_fn=_noop, assignment_fn=_noop,
    )
    out_sens = await g_sens.ainvoke(
        {"execution_id": "exec-sens-1", "grievance_id": "G-SENS", "trace_id": "t-sens", "primary_domain": "WOMEN_SAFETY", "classification_confidence": 0.95, "sensitive": True},
        config=build_thread_config("exec-sens-1"),
    )
    assert out_sens.get("escalation_target") == "SENSITIVE_SPECIALIST"
    assert out_sens.get("human_review_required") is True
