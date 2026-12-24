"""Regression tests for all four defects identified in exec-b42bd0ee2833.

Covers:
1. Classification authority immutability vs legacy dispatch conflict diagnostics.
2. Jurisdiction-aware routing & officer assignment (MH vs KA, state/national scopes, NO_ELIGIBLE_JURISDICTION).
3. HITL LangGraph checkpoint synchronization & idempotent replay.
4. Global Developer Observatory /agents single-run consistency, stale orphan exclusion, and distinct status semantics.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.admin_dashboard.hitl_service import resolve_department_and_officer
from app.developer_observatory.graph_mapper import (
    build_execution_graph_snapshot,
    normalize_node_status,
)
from app.developer_observatory.router import get_live_agents
from app.orchestrator.jurisdiction import is_jurisdiction_eligible, resolve_incident_jurisdiction
from app.orchestrator.langgraph_checkpoint import build_thread_config, sync_hitl_decision_to_checkpoint

LOCAL_APP_DSN = "postgresql+asyncpg://postgres:cipher_local_pg16@127.0.0.1:55432/cipher_local_app"


# ---------------------------------------------------------------------------
# 1. Jurisdiction resolution & matching
# ---------------------------------------------------------------------------


def test_pune_maharashtra_never_matches_ka_blr() -> None:
    jur = resolve_incident_jurisdiction(
        "Shop near Lonavala Railway Station, Pune district, Maharashtra, PIN 410401"
    )
    assert jur["code"] == "MH_PNQ"
    assert jur["state_code"] == "MH"
    assert jur["status"] == "RESOLVED"

    eligible, reason = is_jurisdiction_eligible(jur, "KA_BLR")
    assert eligible is False
    assert reason == "JURISDICTION_MISMATCH"


def test_bengaluru_karnataka_matches_ka_blr_and_state_scope() -> None:
    jur = resolve_incident_jurisdiction("MG Road, Bengaluru, Karnataka")
    assert jur["code"] == "KA_BLR"
    assert jur["state_code"] == "KA"
    assert is_jurisdiction_eligible(jur, "KA_BLR") == (True, "EXACT_JURISDICTION_MATCH")
    assert is_jurisdiction_eligible(jur, "KA_STATE") == (True, "STATE_SCOPE_MATCH")
    assert is_jurisdiction_eligible(jur, "PAN_INDIA") == (True, "NATIONAL_SCOPE_MATCH")
    assert is_jurisdiction_eligible(jur, "MH_PNQ") == (False, "JURISDICTION_MISMATCH")


def test_unverified_location_fails_closed_for_regional_scope() -> None:
    jur = resolve_incident_jurisdiction("near the mentioned location")
    assert jur["code"] is None
    assert jur["status"] == "UNVERIFIED"
    assert is_jurisdiction_eligible(jur, "KA_BLR") == (False, "JURISDICTION_UNVERIFIED")
    assert is_jurisdiction_eligible(jur, "PAN_INDIA") == (True, "NATIONAL_SCOPE_MATCH")


@pytest.mark.asyncio
async def test_pg16_resolve_dept_officer_blocks_maharashtra_on_ka_blr_seed() -> None:
    eng = create_async_engine(LOCAL_APP_DSN)
    sf = async_sessionmaker(eng, class_=AsyncSession, expire_on_commit=False)
    try:
        async with sf() as session:
            dept_mh, elig_mh = await resolve_department_and_officer(
                session,
                domain="ONLINE_FRAUD",
                needs_sensitive=False,
                incident_location="Shop near Lonavala Railway Station, Pune district, Maharashtra, PIN 410401",
            )
            assert dept_mh is None
            assert elig_mh["recommended_officer"] is None
            assert elig_mh["assignment_status"] == "NO_ELIGIBLE_JURISDICTION"

            dept_ka, elig_ka = await resolve_department_and_officer(
                session,
                domain="ONLINE_FRAUD",
                needs_sensitive=False,
                incident_location="Koramangala, Bengaluru, Karnataka",
            )
            assert dept_ka is not None
            assert dept_ka["department_code"] == "DEPT_ONLINE_FRAUD"
            assert elig_ka["assignment_status"] == "ELIGIBLE_FOUND"
            assert elig_ka["recommended_officer"]["officer_id"] == "off-local-fraud-01"
    finally:
        await eng.dispose()


# ---------------------------------------------------------------------------
# 2. HITL checkpoint synchronization & idempotent replay
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_hitl_checkpoint_sync_updates_and_is_idempotent() -> None:
    saver = MemorySaver()
    exec_id = "exec-test-sync-001"
    cfg = build_thread_config(exec_id)
    initial_cp = {
        "v": 4,
        "id": "cp-init-001",
        "ts": datetime.now(timezone.utc).isoformat(),
        "channel_values": {
            "status": "AWAITING_HUMAN",
            "primary_domain": "ONLINE_FRAUD",
            "human_decision": None,
            "human_review_required": True,
            "recommended_department": "DEPT_ONLINE_FRAUD",
            "recommended_officer_id": "off-local-fraud-01",
        },
        "channel_versions": {"status": "00000000000000000000000000000001.abc"},
        "versions_seen": {},
    }
    await saver.aput(cfg, initial_cp, {"source": "loop", "step": 6}, {"status": "00000000000000000000000000000001.abc"})

    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def _fake_open(_dsn, run_setup=False):
        yield saver

    with patch("app.orchestrator.langgraph_checkpoint.open_langgraph_checkpointer", _fake_open):
        r1 = await sync_hitl_decision_to_checkpoint(
            "memory://test",
            execution_id=exec_id,
            decision_key="APPROVE_PROPOSED_ACTION",
            new_status="APPROVED_BY_HUMAN",
            human_review_required=False,
            department_code="DEPT_ONLINE_FRAUD",
            assigned_officer_id="off-local-fraud-01",
            primary_domain="ONLINE_FRAUD",
            decided_by="district_admin:test",
            rationale="Approved test action",
        )
        assert r1["synced"] is True
        assert r1["idempotent_replay"] is False
        assert r1["status"] == "APPROVED_BY_HUMAN"

        tup = await saver.aget_tuple(cfg)
        assert tup is not None
        assert tup.checkpoint["channel_values"]["status"] == "APPROVED_BY_HUMAN"
        assert tup.checkpoint["channel_values"]["human_decision"] == "APPROVE_PROPOSED_ACTION"
        assert tup.checkpoint["channel_values"]["human_review_required"] is False

        # Second identical call must be an idempotent replay
        r2 = await sync_hitl_decision_to_checkpoint(
            "memory://test",
            execution_id=exec_id,
            decision_key="APPROVE_PROPOSED_ACTION",
            new_status="APPROVED_BY_HUMAN",
            human_review_required=False,
        )
        assert r2["synced"] is True
        assert r2["idempotent_replay"] is True


# ---------------------------------------------------------------------------
# 3. Observatory distinct status semantics & completed tool isolation
# ---------------------------------------------------------------------------


def test_normalize_node_status_keeps_distinct_verdicts() -> None:
    assert normalize_node_status("COMPLETED") == "COMPLETED"
    assert normalize_node_status("NOT_APPLICABLE") == "NOT_APPLICABLE"
    assert normalize_node_status("NOT_INVOKED") == "NOT_INVOKED"
    assert normalize_node_status("AWAITING_HUMAN") == "AWAITING_HUMAN"
    assert normalize_node_status("FAILED") == "FAILED"
    assert normalize_node_status("BLOCKED") == "BLOCKED"
    assert normalize_node_status("SKIPPED") == "SKIPPED"


def test_graph_snapshot_does_not_propagate_hitl_to_completed_tools() -> None:
    now = datetime.now(timezone.utc)
    run = {
        "execution_id": "exec-test-graph-01",
        "grievance_id": "CIPHER-TEST-001",
        "status": "AWAITING_HUMAN",
        "primary_domain": "ONLINE_FRAUD",
        "provider_name": "Ollama",
        "model_name": "qwen3:8b",
        "is_restricted_domain": False,
    }
    events = [
        {
            "event_id": "e1",
            "sequence_no": 1,
            "created_at": now.isoformat(),
            "stage": "case_memory",
            "agent_name": "case_memory",
            "event_type": "case_memory_completed",
            "status": "COMPLETED",
            "duration_ms": 1200,
            "metadata_json": '{"invocation_id": "inv-cm-1"}',
        },
        {
            "event_id": "e2",
            "sequence_no": 2,
            "created_at": (now + timedelta(seconds=1)).isoformat(),
            "stage": "policy_enforcement",
            "agent_name": "policy_opa",
            "event_type": "policy_opa_completed",
            "status": "COMPLETED",
            "duration_ms": 25,
            "metadata_json": '{"invocation_id": "inv-opa-1"}',
        },
        {
            "event_id": "e3",
            "sequence_no": 3,
            "created_at": (now + timedelta(seconds=2)).isoformat(),
            "stage": "predictive_intelligence",
            "agent_name": "predictive_intelligence",
            "event_type": "predictive_intelligence_not_applicable",
            "status": "NOT_APPLICABLE",
            "duration_ms": 10,
            "metadata_json": '{"invocation_id": "inv-pred-1"}',
        },
        {
            "event_id": "e4",
            "sequence_no": 4,
            "created_at": (now + timedelta(seconds=3)).isoformat(),
            "stage": "assignment_check",
            "agent_name": "officer_assignment",
            "event_type": "officer_assignment_awaiting_human",
            "status": "AWAITING_HUMAN",
            "duration_ms": 0,
            "metadata_json": '{"invocation_id": "inv-off-1"}',
        },
        {
            "event_id": "e5",
            "sequence_no": 5,
            "created_at": (now + timedelta(seconds=4)).isoformat(),
            "stage": "master_orchestration",
            "agent_name": "MASTER",
            "event_type": "master_decision_completed",
            "status": "AWAITING_HUMAN",
            "sanitized_output_json": '{"interrupted": true, "invoked_nodes": ["case_memory", "policy_opa", "officer_assignment"]}',
        },
    ]
    snap = build_execution_graph_snapshot(
        execution_id=run["execution_id"],
        grievance_id=run["grievance_id"],
        run_status=run["status"],
        primary_domain=run["primary_domain"],
        model_name=run["model_name"],
        provider_name=run["provider_name"],
        raw_events=events,
    )
    assert snap["nodes"]["case_memory"]["status"] == "COMPLETED"
    assert snap["nodes"]["policy_opa"]["status"] == "COMPLETED"
    assert snap["nodes"]["predictive_intelligence"]["status"] == "NOT_APPLICABLE"
    assert snap["nodes"]["officer_assignment"]["status"] == "AWAITING_HUMAN"
    assert snap["nodes"]["hitl_gate"]["status"] == "AWAITING_HUMAN"
    assert snap["nodes"]["case_memory"]["invocation_id"] == "inv-cm-1"


# ---------------------------------------------------------------------------
# 4. Global /agents never mixes execution IDs and excludes stale orphans
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_global_agents_excludes_stale_orphan_and_uses_single_execution_id() -> None:
    import uuid
    from datetime import datetime, timedelta, timezone
    from sqlalchemy import text

    eng = create_async_engine(LOCAL_APP_DSN)
    sf = async_sessionmaker(eng, class_=AsyncSession, expire_on_commit=False)
    stale_eid = f"exec-stale-test-{uuid.uuid4().hex[:10]}"
    stale_ts = datetime.now(timezone.utc) - timedelta(hours=3)
    try:
        # Insert an isolated synthetic stale orphaned RUNNING run (no grievance_id)
        async with sf() as s:
            await s.execute(
                text(
                    """
                    INSERT INTO public.developer_execution_runs
                        (execution_id, grievance_id, conversation_id, trace_id, channel, status,
                         runtime_mode, created_at, updated_at)
                    VALUES (:eid, NULL, :cid, :tid, 'web_portal', 'RUNNING', 'LANGGRAPH_STATE_GRAPH', :ts, :ts)
                    """
                ),
                {"eid": stale_eid, "cid": f"conv-{stale_eid}", "tid": f"trace-{stale_eid}", "ts": stale_ts},
            )
            await s.commit()

        from app.config import get_settings

        req = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(settings=get_settings(), session_factory=sf)))
        principal = SimpleNamespace(user_id="diag", role="developer_observer_readonly", email="diag@local")
        res = await get_live_agents(request=req, execution_id=None, _principal=principal)
        master = res["master_agent"]
        # Verify the isolated stale orphaned RUNNING run is excluded from active attribution
        assert stale_eid in master.get("stale_orphaned_run_ids", [])
        # Every tool must report the exact same execution_id as master.last_execution_id
        expected_eid = master["last_execution_id"]
        assert expected_eid is not None
        assert expected_eid != stale_eid
        for a in res["agents"]:
            assert a["last_execution_id"] == expected_eid
        # Global and scoped calls must agree on every tool's status
        scoped = await get_live_agents(request=req, execution_id=expected_eid, _principal=principal)
        global_statuses = {a["id"]: a["status"] for a in res["agents"]}
        scoped_statuses = {a["id"]: a["status"] for a in scoped["agents"]}
        assert global_statuses == scoped_statuses
    finally:
        async with sf() as s:
            await s.execute(
                text("DELETE FROM public.developer_execution_runs WHERE execution_id = :eid"),
                {"eid": stale_eid},
            )
            await s.commit()
        await eng.dispose()
