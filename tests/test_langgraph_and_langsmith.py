"""Tests for CIPHER's compiled LangGraph StateGraph, HITL interrupt/resume, and privacy-safe LangSmith tracing."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from langgraph.checkpoint.memory import MemorySaver

from app.developer_observatory.langsmith_tracing import (
    SYNTHETIC_EVAL_CASES,
    build_langsmith_trace_url,
    build_trace_metadata,
    configure_langsmith_env,
    evaluate_case_outcome,
    redact_trace_payload,
)
from app.orchestrator.langgraph_checkpoint import build_thread_config, build_thread_id, inspect_checkpoint_state
from app.orchestrator.langgraph_master import build_cipher_master_graph, resume_master_graph


@pytest.mark.asyncio
async def test_langgraph_parallel_context_interrupt_and_restart_resume() -> None:
    saver = MemorySaver()
    seen_parallel: list[str] = []

    async def classify_fn(_ctx: dict[str, Any]) -> dict[str, Any]:
        return {
            "primary_domain": "ONLINE_FRAUD",
            "subcategory": "ONLINE_SHOPPING_FRAUD",
            "confidence": 0.94,
            "sensitive": False,
        }

    async def cm_fn(_ctx: dict[str, Any]) -> dict[str, Any]:
        await asyncio.sleep(0.02)
        seen_parallel.append("case_memory")
        return {"status": "OK", "matches": 3}

    async def dup_fn(_ctx: dict[str, Any]) -> dict[str, Any]:
        await asyncio.sleep(0.02)
        seen_parallel.append("duplicate_detection")
        return {"status": "OK", "is_duplicate": False}

    async def opa_fn(_ctx: dict[str, Any]) -> dict[str, Any]:
        return {
            "decision": "HUMAN_REVIEW_REQUIRED",
            "reason_codes": ["HUMAN_REVIEW_POLICY"],
            "human_review_required": True,
        }

    async def routing_fn(_ctx: dict[str, Any]) -> dict[str, Any]:
        return {"department_code": "DEPT_ONLINE_FRAUD"}

    async def assignment_fn(_ctx: dict[str, Any]) -> dict[str, Any]:
        return {"officer_id": "off-e595b155-f8db-46", "sensitive_clearance": False}

    g1 = build_cipher_master_graph(
        checkpointer=saver,
        classify_fn=classify_fn,
        case_memory_fn=cm_fn,
        duplicate_fn=dup_fn,
        opa_policy_fn=opa_fn,
        routing_fn=routing_fn,
        assignment_fn=assignment_fn,
        langsmith_enabled=False,
    )
    cfg = build_thread_config("exec-lg-test-1")
    initial = {
        "execution_id": "exec-lg-test-1",
        "grievance_id": "CIPHER-LG-TEST-1",
        "trace_id": "corr-lg-test-1",
    }
    paused = await g1.ainvoke(initial, config=cfg)
    assert "__interrupt__" in paused
    assert set(seen_parallel) == {"case_memory", "duplicate_detection"}
    assert paused["auto_approved"] is False
    assert paused["recommended_department"] == "DEPT_ONLINE_FRAUD"
    assert paused["recommended_officer_id"] == "off-e595b155-f8db-46"

    cp_meta = await inspect_checkpoint_state(saver, "exec-lg-test-1")
    assert cp_meta["exists"] is True
    assert cp_meta["thread_id"] == build_thread_id("exec-lg-test-1")

    # Simulate process restart: construct a brand-new compiled graph sharing the checkpointer
    g2 = build_cipher_master_graph(
        checkpointer=saver,
        classify_fn=classify_fn,
        case_memory_fn=cm_fn,
        duplicate_fn=dup_fn,
        opa_policy_fn=opa_fn,
        routing_fn=routing_fn,
        assignment_fn=assignment_fn,
        langsmith_enabled=False,
    )
    resumed = await resume_master_graph(
        g2,
        "exec-lg-test-1",
        {"decision": "APPROVE_PROPOSED_ACTION", "actor_ref": "district_admin:test"},
    )
    assert resumed["status"] == "APPROVED_BY_HUMAN"
    assert resumed["auto_approved"] is False
    assert "hitl_interrupt" in resumed["invoked_nodes"]
    assert "finalize" in resumed["invoked_nodes"]


@pytest.mark.asyncio
async def test_langgraph_opa_error_fails_closed_and_sensitive_blocks_uncleared_officer() -> None:
    saver = MemorySaver()
    attempts = {"clf": 0}

    async def flaky_classify(_ctx: dict[str, Any]) -> dict[str, Any]:
        attempts["clf"] += 1
        if attempts["clf"] == 1:
            raise RuntimeError("transient_ollama_timeout")
        return {
            "primary_domain": "WOMEN_SAFETY",
            "subcategory": "STALKING",
            "confidence": 0.90,
            "sensitive": True,
        }

    async def failing_opa(_ctx: dict[str, Any]) -> dict[str, Any]:
        raise ConnectionError("opa_unreachable")

    async def uncleared_assignment(_ctx: dict[str, Any]) -> dict[str, Any]:
        return {"officer_id": "off-uncleared", "sensitive_clearance": False}

    graph = build_cipher_master_graph(
        checkpointer=saver,
        classify_fn=flaky_classify,
        opa_policy_fn=failing_opa,
        assignment_fn=uncleared_assignment,
    )
    out = await graph.ainvoke(
        {"execution_id": "exec-lg-sens-1", "grievance_id": "CIPHER-LG-SENS-1"},
        config=build_thread_config("exec-lg-sens-1"),
    )
    assert attempts["clf"] == 2  # bounded retry succeeded on attempt 2
    assert "__interrupt__" in out
    assert out["policy_decision"] == "HUMAN_REVIEW_REQUIRED"
    assert "OPA_ERROR_FAIL_CLOSED" in out["policy_reason_codes"]
    assert out["recommended_officer_id"] is None  # uncleared officer blocked!
    assert out["auto_approved"] is False


def test_langsmith_privacy_redaction_and_offline_fallback() -> None:
    raw = {
        "citizen_name": "Priya Sharma",
        "email": "priya@example.com",
        "description": "Call me at 9876543210 or Aadhaar 1234 5678 9012 with token lsv2_pt_secret1234567890",
        "evidence": "base64-secret-file",
        "grievance_id": "CIPHER-20261222-4662CE",
        "nested": {"api_key": "sk_live_abc12345678", "safe": "ok"},
    }
    clean = redact_trace_payload(raw)
    assert clean["citizen_name"] == "[REDACTED]"
    assert clean["email"] == "[REDACTED]"
    assert clean["evidence"] == "[REDACTED]"
    assert clean["nested"]["api_key"] == "[REDACTED]"
    assert "priya@example.com" not in str(clean)
    assert "9876543210" not in str(clean)
    assert "1234 5678 9012" not in str(clean)
    assert "lsv2_pt_secret1234567890" not in str(clean)
    assert clean["grievance_id"] == "CIPHER-20261222-4662CE"

    meta = build_trace_metadata(
        execution_id="exec-1",
        grievance_id="CIPHER-20261222-4662CE",
        trace_id="corr-1",
        domain="ONLINE_FRAUD",
    )
    assert meta["pii_redacted"] is True
    assert meta["agent"] == "MASTER"

    cfg_off = configure_langsmith_env(enabled=False, api_key=None)
    assert cfg_off["enabled"] is False
    assert build_langsmith_trace_url(enabled=False, ui_url="https://smith.langchain.com", project="CIPHER-Master") is None
    url = build_langsmith_trace_url(
        enabled=True,
        ui_url="https://smith.langchain.com",
        project="CIPHER-Master",
        trace_id="corr-1",
    )
    assert url == "https://smith.langchain.com/o/default/projects/p/CIPHER-Master?search=corr-1"


def test_langsmith_synthetic_evaluation_dataset_scores_pass() -> None:
    for case in SYNTHETIC_EVAL_CASES:
        res = evaluate_case_outcome(
            case,
            {
                "primary_domain": case.domain_expected,
                "policy_decision": case.opa_decision,
                "human_review_required": case.human_review_expected,
                "auto_approved": False,
                "officer_sensitive_clearance": True if case.sensitive else False,
            },
        )
        assert res["passed"] is True, f"Failed eval case {case.case_id}: {res}"
        assert all(v == 1.0 for v in res["scores"].values())
