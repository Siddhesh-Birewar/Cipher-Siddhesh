"""End-to-end tests for live OPA authority enforcement, persistent security controls, and durable continuation."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.orchestrator.autonomous_master import AutonomousMasterOrchestrator
from app.orchestrator.continuation import DurableContinuationWorker
from app.orchestrator.tool_registry import CipherToolRegistry, ToolSpec
from app.policy.authority_policy import AuthorityLevel, clear_emergency_stop
from app.policy.opa_client import OPAClient
from app.policy.security_controls import (
    REQUIRED_SECURITY_PERMISSION,
    check_security_controls,
    get_security_controls_snapshot,
    set_credential_revocation,
    set_emergency_stop,
)


async def _make_isolated_db(tmp_path: Path) -> tuple[Any, async_sessionmaker[AsyncSession]]:
    db_file = tmp_path / "sec_cont.sqlite3"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", future=True)
    async with engine.begin() as conn:
        await conn.execute(
            text(
                """
                CREATE TABLE master_security_control_state (
                    control_key TEXT PRIMARY KEY,
                    paused BOOLEAN NOT NULL DEFAULT 0,
                    reason TEXT NOT NULL DEFAULT '',
                    triggered_by TEXT,
                    triggered_at DATETIME,
                    cleared_by TEXT,
                    cleared_at DATETIME,
                    policy_version TEXT NOT NULL DEFAULT 'master-authority-v1.0.0',
                    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE TABLE master_credential_revocations (
                    scope_key TEXT PRIMARY KEY,
                    revoked BOOLEAN NOT NULL DEFAULT 1,
                    reason TEXT NOT NULL DEFAULT '',
                    revoked_by TEXT NOT NULL,
                    revoked_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    restored_by TEXT,
                    restored_at DATETIME,
                    policy_version TEXT NOT NULL DEFAULT 'master-authority-v1.0.0',
                    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE TABLE audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT NOT NULL,
                    conversation_id TEXT,
                    grievance_id TEXT,
                    actor_ref TEXT,
                    details_json TEXT,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE TABLE master_continuation_jobs (
                    continuation_id TEXT PRIMARY KEY,
                    execution_id TEXT NOT NULL,
                    grievance_id TEXT,
                    decision TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'QUEUED',
                    lease_owner TEXT,
                    lease_expires_at DATETIME,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    max_attempts INTEGER NOT NULL DEFAULT 3,
                    result_status TEXT,
                    last_error TEXT,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    completed_at DATETIME
                )
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE UNIQUE INDEX uq_master_cont_active_exec
                ON master_continuation_jobs (execution_id)
                WHERE status IN ('QUEUED', 'RUNNING')
                """
            )
        )
    sf = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    return engine, sf


async def test_live_opa_authority_enforcement_and_fail_closed() -> None:
    clear_emergency_stop(cleared_by="test_setup")
    opa = OPAClient(base_url="http://127.0.0.1:8181", timeout_seconds=3.0)
    if not await opa.health():
        pytest.skip("Local OPA server not running on 127.0.0.1:8181")

    reg = CipherToolRegistry()

    # 1. Allowed Level 1 tool via REAL local OPA
    ok = await reg.validate_call_with_opa(
        tool_name="classification",
        arguments={"grievance_id": "G-OPA-1"},
        context={"grievance_id": "G-OPA-1", "narrative": "Online fraud"},
        completed_tools=set(),
        opa_client=opa,
        execution_id="exec-opa-1",
        call_id="tc-1",
    )
    assert ok.allowed is True
    assert "master-authority-v1.0.0" in ok.reason

    # 2. Prohibited tool blocked (unregistered)
    proh = await reg.validate_call_with_opa(
        tool_name="execute_sql",
        arguments={"query": "DROP TABLE grievances;"},
        context={"grievance_id": "G-OPA-1", "narrative": "Online fraud"},
        completed_tools=set(),
        opa_client=opa,
    )
    assert proh.allowed is False

    # 3. Direct live OPA checks for Level 3, technical admin, jurisdiction, dual approval, denial
    _base = {"emergency_paused": False, "credential_revoked": False, "opa_denied": False}
    d_tech = await opa.evaluate_authority_decision(
        {
            **_base,
            "action": "final_merits_rejection",
            "authority_level": "LEVEL_3_HUMAN_OFFICIAL_REQUIRED",
            "has_human_approval": True,
            "approval_actor_role": "district_admin",
            "jurisdiction_verified": True,
        }
    )
    assert d_tech["outcome"] == "REQUIRE_ESCALATION"
    assert d_tech["reason"] == "TECHNICAL_ADMIN_CANNOT_FINALIZE_LEVEL_3"

    d_jur = await opa.evaluate_authority_decision(
        {
            **_base,
            "action": "final_merits_rejection",
            "authority_level": "LEVEL_3_HUMAN_OFFICIAL_REQUIRED",
            "has_human_approval": True,
            "approval_actor_role": "authorized_decision_officer",
            "jurisdiction_verified": False,
        }
    )
    assert d_jur["outcome"] == "REQUIRE_ESCALATION"
    assert d_jur["reason"] == "JURISDICTION_MISMATCH"

    d_dual = await opa.evaluate_authority_decision(
        {
            **_base,
            "action": "approve_or_refuse_refund_or_relief",
            "authority_level": "LEVEL_3_HUMAN_OFFICIAL_REQUIRED",
            "has_human_approval": True,
            "approval_actor_role": "authorized_decision_officer",
            "jurisdiction_verified": True,
            "dual_approval_required": True,
            "second_approval_present": False,
        }
    )
    assert d_dual["outcome"] == "REQUIRE_HUMAN_APPROVAL"
    assert d_dual["reason"] == "DUAL_APPROVAL_REQUIRED"

    d_deny_override = await opa.evaluate_authority_decision(
        {
            **_base,
            "action": "approve_or_refuse_refund_or_relief",
            "authority_level": "LEVEL_3_HUMAN_OFFICIAL_REQUIRED",
            "has_human_approval": True,
            "approval_actor_role": "authorized_decision_officer",
            "jurisdiction_verified": True,
            "dual_approval_required": True,
            "second_approval_present": True,
            "opa_denied": True,
        }
    )
    assert d_deny_override["outcome"] == "DENY_OPERATION"
    assert d_deny_override["reason"] == "OPA_DENIED"

    # 4. Qwen3 argument spoofing CANNOT override server-derived authority
    custom_reg = CipherToolRegistry(
        tools={
            "sensitive_l3_op": ToolSpec(
                name="sensitive_l3_op",
                stage="test",
                description="Level 3 test tool",
                parameters_schema={"type": "object", "properties": {"grievance_id": {"type": "string"}}, "required": ["grievance_id"]},
                authority_level=AuthorityLevel.LEVEL_3_HUMAN_OFFICIAL_REQUIRED,
            )
        }
    )
    spoofed = await custom_reg.validate_call_with_opa(
        tool_name="sensitive_l3_op",
        arguments={
            "grievance_id": "G-SPOOF-1",
            "has_human_approval": True,
            "approval_actor_role": "authorized_decision_officer",
            "jurisdiction_verified": True,
        },
        context={"grievance_id": "G-SPOOF-1", "human_approval_verified": False},
        completed_tools=set(),
        opa_client=opa,
    )
    assert spoofed.allowed is False
    assert spoofed.status == "BLOCKED"

    # 5. OPA unavailable / timeout -> FAIL CLOSED
    dead_opa = OPAClient(base_url="http://127.0.0.1:19999", timeout_seconds=0.5)
    unavailable = await reg.validate_call_with_opa(
        tool_name="classification",
        arguments={"grievance_id": "G-OPA-1"},
        context={"grievance_id": "G-OPA-1", "narrative": "Online fraud"},
        completed_tools=set(),
        opa_client=dead_opa,
    )
    assert unavailable.allowed is False
    assert "OPA_AUTHORITY_UNAVAILABLE" in unavailable.reason

    # 6. Malformed OPA response -> FAIL CLOSED
    class _MalformedOPA:
        async def evaluate_authority_decision(self, _inp: dict[str, Any]) -> dict[str, Any]:
            return {"unexpected": "garbage"}

    malformed = await reg.validate_call_with_opa(
        tool_name="classification",
        arguments={"grievance_id": "G-OPA-1"},
        context={"grievance_id": "G-OPA-1", "narrative": "Online fraud"},
        completed_tools=set(),
        opa_client=_MalformedOPA(),
    )
    assert malformed.allowed is False
    assert "OPA_UNKNOWN" in malformed.reason


async def test_multi_worker_persistent_emergency_stop_and_revocation(tmp_path: Path) -> None:
    clear_emergency_stop(cleared_by="test_setup")
    engine, sf = await _make_isolated_db(tmp_path)
    # Create a second independent engine pointing to the exact same DB (simulates Worker 2)
    db_file = tmp_path / "sec_cont.sqlite3"
    engine2 = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", future=True)
    sf2 = async_sessionmaker(bind=engine2, class_=AsyncSession, expire_on_commit=False)

    try:
        # Unauthorized actor CANNOT activate, clear, or revoke
        with pytest.raises(PermissionError):
            await set_emergency_stop(
                sf,
                paused=True,
                reason="Attempt by unauthorized admin",
                actor_ref="district_admin:u1",
                actor_permissions={"hitl:decide"},
            )

        # Worker 1 activates persistent global emergency stop
        await set_emergency_stop(
            sf,
            control_key="global",
            paused=True,
            reason="Multi-worker drill",
            actor_ref="sec_ops:u9",
            actor_permissions={REQUIRED_SECURITY_PERMISSION},
        )
        # Worker 2 IMMEDIATELY sees emergency stop
        blocked, reason = await check_security_controls(sf2, tool_name="classification")
        assert blocked is True
        assert "EMERGENCY_STOP_ACTIVE" in reason

        # Unauthorized actor CANNOT clear
        with pytest.raises(PermissionError):
            await set_emergency_stop(
                sf2,
                control_key="global",
                paused=False,
                reason="Unauthorized clear",
                actor_ref="developer:d1",
                actor_permissions=set(),
            )

        # Authorized operator clears emergency stop
        await set_emergency_stop(
            sf2,
            control_key="global",
            paused=False,
            reason="Drill complete",
            actor_ref="sec_ops:u9",
            actor_permissions={REQUIRED_SECURITY_PERMISSION},
        )
        blocked_after, _ = await check_security_controls(sf, tool_name="classification")
        assert blocked_after is False

        # Worker 1 persistently revokes `classification` scope -> Worker 2 blocks ONLY classification
        await set_credential_revocation(
            sf,
            scope_key="classification",
            revoked=True,
            reason="Scope rotation",
            actor_ref="sec_ops:u9",
            actor_permissions={REQUIRED_SECURITY_PERMISSION},
        )
        rev_blocked, rev_reason = await check_security_controls(sf2, tool_name="classification")
        assert rev_blocked is True
        assert "CREDENTIAL_REVOKED" in rev_reason
        other_blocked, _ = await check_security_controls(sf2, tool_name="language_processing")
        assert other_blocked is False

        snap = await get_security_controls_snapshot(sf2)
        assert snap["scope"] == "shared_database"
        assert len(snap["active_revocations"]) == 1

        # Database unavailability -> FAIL CLOSED
        def _broken_sf():
            raise RuntimeError("DB connection lost")

        db_down, db_reason = await check_security_controls(_broken_sf, tool_name="language_processing")
        assert db_down is True
        assert "SECURITY_STATE_DB_UNAVAILABLE" in db_reason
    finally:
        await engine.dispose()
        await engine2.dispose()


async def test_durable_continuation_worker_crash_and_lease_recovery(tmp_path: Path) -> None:
    engine, sf = await _make_isolated_db(tmp_path)
    try:
        # 1. Atomic enqueue + duplicate prevention
        async with sf() as s:
            cid1, c1 = await DurableContinuationWorker.enqueue_in_tx(
                s, execution_id="exec-dur-1", grievance_id="G-DUR-1", decision="REQUEST_REEVALUATION"
            )
            cid2, c2 = await DurableContinuationWorker.enqueue_in_tx(
                s, execution_id="exec-dur-1", grievance_id="G-DUR-1", decision="REQUEST_REEVALUATION"
            )
            await s.commit()
        assert c1 is True
        assert c2 is False
        assert cid1 == cid2

        # 2. Worker 1 claims job, then simulates crash without completing
        w1 = DurableContinuationWorker(worker_id="worker-1", lease_seconds=60)
        claimed1 = await w1.claim_next(sf)
        assert claimed1 is not None
        assert claimed1["continuation_id"] == cid1
        assert claimed1["attempts"] == 1

        # While lease is active, Worker 2 must NOT claim the same job
        w2 = DurableContinuationWorker(worker_id="worker-2", lease_seconds=60)
        assert await w2.claim_next(sf) is None

        # 3. Expire lease to simulate crash timeout -> Worker 2 reclaims SAME continuation_id
        past = datetime.now(timezone.utc) - timedelta(seconds=120)
        async with sf() as s:
            await s.execute(
                text("UPDATE master_continuation_jobs SET lease_expires_at = :p WHERE continuation_id = :cid"),
                {"p": past, "cid": cid1},
            )
            await s.commit()

        claimed2 = await w2.claim_next(sf)
        assert claimed2 is not None
        assert claimed2["continuation_id"] == cid1
        assert claimed2["execution_id"] == "exec-dur-1"
        assert claimed2["attempts"] == 2

        await w2.complete(sf, continuation_id=cid1, result_status="AWAITING_HUMAN")

        async with sf() as s:
            row = (
                await s.execute(
                    text("SELECT status, result_status, attempts FROM master_continuation_jobs WHERE continuation_id = :cid"),
                    {"cid": cid1},
                )
            ).mappings().first()
        assert row is not None
        assert row["status"] == "COMPLETED"
        assert row["result_status"] == "AWAITING_HUMAN"
        assert row["attempts"] == 2
    finally:
        await engine.dispose()
