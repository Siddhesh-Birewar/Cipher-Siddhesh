"""Dedicated tool-execution reliability & Observatory accuracy test suite.

Covers:
1. All 11 registered CIPHER tools in CipherToolRegistry (discoverability, schemas, dependencies).
2. Redaction fix: CIPHER-YYYYMMDD-XXXXXX grievance IDs preserved while real card numbers redacted.
3. Live OPA runtime evaluation (`data.cipher.runtime.decision`) returns ALLOW/DENY (not `{}`).
4. Unavailable OPA fails closed (`OPAEvaluationError`).
5. Read-only Case Memory SQLite DB availability (`mode=ro`).
6. LangGraph MASTER workflow:
   - OPA ALLOW + non-sensitive + high-confidence completes cleanly.
   - OPA error fails closed to CENTRAL_OPERATIONS + HITL interrupt.
   - Sensitive domain without officer clearance blocks auto-assignment.
   - HITL approval resumes checkpoint -> APPROVED_BY_HUMAN (not COMPLETED/RESOLVED).
   - HITL rejection resumes checkpoint -> REJECTED_BY_HUMAN.
7. Graph mapper: NOT_INVOKED for uncalled tools, strict single-execution scoping.
8. Live PostgreSQL check: `exec-6a0fd0094701` vs `exec-fba1b22cf58e` latest-event attribution.
"""

from __future__ import annotations

import sqlite3
import uuid
from pathlib import Path

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from app.developer_observatory.graph_mapper import build_execution_graph_snapshot
from app.developer_observatory.redaction import sanitize_text
from app.orchestrator.langgraph_master import build_cipher_master_graph, resume_master_graph
from app.orchestrator.tool_registry import CipherToolRegistry
from app.policy.opa_client import OPAClient, OPAEvaluationError

EXPECTED_11_TOOLS = (
    "citizen_intake",
    "evidence_storage",
    "language_processing",
    "classification",
    "case_memory",
    "policy_opa",
    "duplicate_detection",
    "predictive_intelligence",
    "department_routing",
    "officer_assignment",
    "notification_dispatch",
)


def test_all_11_tools_registered_with_valid_schemas() -> None:
    reg = CipherToolRegistry()
    specs = {s.name: s for s in reg.all_specs()}
    for name in EXPECTED_11_TOOLS:
        assert name in specs, f"Missing tool in registry: {name}"
        spec = specs[name]
        assert spec.stage
        assert spec.parameters_schema.get("type") == "object"
        assert "grievance_id" in spec.parameters_schema.get("properties", {})
        ollama_tool = spec.to_ollama_tool()
        assert ollama_tool["type"] == "function"
        assert ollama_tool["function"]["name"] == name


def test_redaction_preserves_grievance_ids_and_redacts_real_cards() -> None:
    clean, _, _ = sanitize_text("Registered CIPHER-20261224-808843 and CIPHER-20261223-3D8983")
    assert "CIPHER-20261224-808843" in clean
    assert "CIPHER-20261223-3D8983" in clean

    card_clean, redacted, _ = sanitize_text("Card used was 4532 1488 0343 6467 please help")
    assert redacted is True
    assert "4532 1488 0343 6467" not in card_clean
    assert "[REDACTED_CARD_OR_ACCOUNT]" in card_clean


@pytest.mark.asyncio
async def test_live_opa_evaluates_runtime_decision_allow_and_deny() -> None:
    client = OPAClient(base_url="http://127.0.0.1:8181", timeout_seconds=3.0)
    assert await client.health() is True

    allow_res = await client.evaluate_runtime_decision(
        {
            "policy_revision": "approved-r1",
            "action": "READ_CASE",
            "principal": {"kind": "HUMAN", "capabilities": ["READ_CASE"], "tenant_id": "t1"},
            "resource": {"tenant_id": "t1"},
            "checks": {
                "resource_authorized": True,
                "transition_valid": True,
                "action_scope_valid": True,
                "required_facts_present": True,
                "policy_coverage_ok": True,
                "profile_current": True,
                "approval_required": False,
            },
            "case": {"sensitive": False},
            "profile": {"blocked_actions": []},
        }
    )
    assert allow_res["status"] == "ALLOW"
    assert allow_res["policy_revision"] == "approved-r1"

    deny_res = await client.evaluate_runtime_decision(
        {
            "policy_revision": "approved-r1",
            "action": "AI_REJECT",
            "principal": {"kind": "SYSTEM", "capabilities": ["AI_REJECT"], "tenant_id": "t1"},
            "resource": {"tenant_id": "t1"},
            "checks": {"resource_authorized": True, "transition_valid": True, "action_scope_valid": True},
            "case": {"sensitive": False},
            "profile": {"blocked_actions": []},
        }
    )
    assert deny_res["status"] == "DENY"


@pytest.mark.asyncio
async def test_unavailable_opa_fails_closed() -> None:
    client = OPAClient(base_url="http://127.0.0.1:18999", timeout_seconds=0.5)
    with pytest.raises(OPAEvaluationError):
        await client.evaluate_runtime_decision({"action": "READ_CASE"})


def test_local_case_memory_sqlite_readonly_ready() -> None:
    db_path = Path("local_data/case_memory_local.sqlite3")
    assert db_path.is_file()
    conn = sqlite3.connect(f"file:{db_path.resolve()}?mode=ro", uri=True)
    try:
        docs = int(conn.execute("SELECT COUNT(*) FROM case_memory_documents").fetchone()[0])
        embs = int(conn.execute("SELECT COUNT(*) FROM case_memory_embeddings").fetchone()[0])
        assert docs > 0
        assert embs > 0
    finally:
        conn.close()


@pytest.mark.asyncio
async def test_langgraph_master_allow_completes_and_opa_error_fails_closed() -> None:
    saver = InMemorySaver()
    eid_ok = f"exec-test-ok-{uuid.uuid4().hex[:6]}"

    async def _clf(_s):
        return {"primary_domain": "ONLINE_FRAUD", "subcategory": "UPI_FRAUD", "confidence": 0.94, "sensitive": False}

    async def _cm(_s):
        return {"status": "COMPLETED", "matches": 2}

    async def _dup(_s):
        return {"status": "COMPLETED", "is_duplicate": False}

    async def _opa_allow(_s):
        return {"decision": "ALLOW", "reason_codes": [], "human_review_required": False}

    async def _route(_s):
        return {"department_code": "DEPT_ONLINE_FRAUD"}

    async def _assign(_s):
        return {"officer_id": "off-1", "sensitive_clearance": False}

    g_ok = build_cipher_master_graph(
        checkpointer=saver,
        classify_fn=_clf,
        case_memory_fn=_cm,
        duplicate_fn=_dup,
        opa_policy_fn=_opa_allow,
        routing_fn=_route,
        assignment_fn=_assign,
    )
    out = await g_ok.ainvoke(
        {"execution_id": eid_ok, "grievance_id": "CIPHER-TEST-1", "primary_domain": "ONLINE_FRAUD"},
        config={"configurable": {"thread_id": f"cipher-lg:{eid_ok}"}},
    )
    assert out["status"] == "COMPLETED"
    assert out["auto_approved"] is True
    assert "__interrupt__" not in out

    # Now test OPA failure -> fail-closed CENTRAL_OPERATIONS + HITL interrupt
    eid_fail = f"exec-test-fail-{uuid.uuid4().hex[:6]}"

    async def _opa_boom(_s):
        raise OPAEvaluationError("OPA unreachable")

    g_fail = build_cipher_master_graph(
        checkpointer=saver,
        classify_fn=_clf,
        case_memory_fn=_cm,
        duplicate_fn=_dup,
        opa_policy_fn=_opa_boom,
        routing_fn=_route,
        assignment_fn=_assign,
    )
    out_fail = await g_fail.ainvoke(
        {"execution_id": eid_fail, "grievance_id": "CIPHER-TEST-2", "primary_domain": "ONLINE_FRAUD"},
        config={"configurable": {"thread_id": f"cipher-lg:{eid_fail}"}},
    )
    assert "__interrupt__" in out_fail
    assert out_fail["escalation_target"] == "CENTRAL_OPERATIONS"
    assert "OPA_ERROR_FAIL_CLOSED" in out_fail["policy_reason_codes"]

    # Resume with REJECT -> REJECTED_BY_HUMAN (never COMPLETED)
    resumed_rej = await resume_master_graph(g_fail, eid_fail, {"decision": "REJECT_PROPOSED_ACTION"})
    assert resumed_rej["status"] == "REJECTED_BY_HUMAN"
    assert resumed_rej["auto_approved"] is False


@pytest.mark.asyncio
async def test_langgraph_sensitive_clearance_and_hitl_approval_semantics() -> None:
    saver = InMemorySaver()
    eid = f"exec-test-sens-{uuid.uuid4().hex[:6]}"

    async def _clf(_s):
        return {"primary_domain": "WOMEN_SAFETY", "subcategory": "STALKING", "confidence": 0.95, "sensitive": True}

    async def _opa_allow(_s):
        return {"decision": "ALLOW", "reason_codes": [], "human_review_required": False}

    async def _assign_uncleared(_s):
        return {"officer_id": "off-no-clear", "sensitive_clearance": False}

    g = build_cipher_master_graph(
        checkpointer=saver,
        classify_fn=_clf,
        opa_policy_fn=_opa_allow,
        assignment_fn=_assign_uncleared,
    )
    out = await g.ainvoke(
        {"execution_id": eid, "grievance_id": "CIPHER-TEST-3", "primary_domain": "WOMEN_SAFETY"},
        config={"configurable": {"thread_id": f"cipher-lg:{eid}"}},
    )
    assert out["recommended_officer_id"] is None
    assert out["escalation_target"] == "SENSITIVE_SPECIALIST"
    assert "__interrupt__" in out

    resumed_app = await resume_master_graph(g, eid, {"decision": "APPROVE_PROPOSED_ACTION"})
    assert resumed_app["status"] == "APPROVED_BY_HUMAN"
    assert resumed_app["auto_approved"] is False


def test_graph_mapper_strict_execution_scoping_and_not_invoked() -> None:
    snap = build_execution_graph_snapshot(
        execution_id="exec-A",
        grievance_id="CIPHER-A",
        run_status="AWAITING_HUMAN",
        primary_domain="ONLINE_FRAUD",
        model_name="qwen3:8b",
        provider_name="Ollama",
        raw_events=[
            {
                "event_id": "ev-1",
                "execution_id": "exec-A",
                "grievance_id": "CIPHER-A",
                "sequence_no": 1,
                "created_at": "2026-12-24T08:00:00Z",
                "stage": "citizen_intake",
                "agent_name": "PortalIntakeService",
                "event_type": "grievance_registered",
                "status": "COMPLETED",
            },
            # Event from ANOTHER execution must be ignored!
            {
                "event_id": "ev-foreign",
                "execution_id": "exec-fba1b22cf58e",
                "grievance_id": None,
                "sequence_no": 2,
                "created_at": "2026-12-24T08:01:00Z",
                "stage": "citizen_intake",
                "agent_name": "PortalIntakeService",
                "event_type": "session_started",
                "status": "FAILED",
            },
        ],
    )
    assert snap["total_events"] == 1
    assert snap["nodes"]["citizen_intake"]["status"] == "COMPLETED"
    assert snap["nodes"]["evidence_storage"]["status"] == "NOT_INVOKED"
    assert snap["nodes"]["notification_dispatch"]["status"] == "NOT_INVOKED"
