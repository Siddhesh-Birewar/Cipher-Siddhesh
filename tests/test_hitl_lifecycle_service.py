"""Regression tests for authoritative HITL detail, clearance checks, work orders, and decision transitions."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import pytest
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.admin_dashboard.authz import AdminScope
from app.admin_dashboard.hitl_service import (
    fetch_hitl_task_detail,
    process_hitl_decision,
)


def _scope(
    *,
    role: str = "district_admin",
    allowed_domains: tuple[str, ...] = ("ONLINE_FRAUD", "CYBERCRIME", "WOMEN_SAFETY", "CHILD_SAFETY"),
    sensitive_clearance: bool = True,
) -> AdminScope:
    return AdminScope(
        subject="admin-test-1",
        email="admin@example.test",
        display_name="Test Admin",
        role=role,
        allowed_domains=allowed_domains,
        sensitive_clearance=sensitive_clearance,
        can_view_restricted_content=False,
        can_view_cross_domain_aggregates=False,
        can_mutate=True,
        is_read_only=False,
        department_code=None,
        jurisdiction_scope="DISTRICT",
        workspace_slug="district",
        profile_label="Test Admin",
    )


async def _make_test_db() -> tuple[Any, async_sessionmaker[AsyncSession]]:
    """Create an isolated in-memory SQLite DB with public-like attached schema for testing."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.execute(text("ATTACH DATABASE ':memory:' AS public"))
        await conn.execute(
            text(
                """
                CREATE TABLE public.developer_execution_runs (
                    execution_id TEXT PRIMARY KEY,
                    grievance_id TEXT,
                    conversation_id TEXT,
                    trace_id TEXT,
                    channel TEXT DEFAULT 'web_portal',
                    status TEXT,
                    primary_domain TEXT,
                    subcategory TEXT,
                    preferred_language TEXT DEFAULT 'English',
                    provider_name TEXT,
                    model_name TEXT,
                    created_at TEXT,
                    updated_at TEXT
                )
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE TABLE public.developer_execution_events (
                    event_id TEXT,
                    execution_id TEXT,
                    grievance_id TEXT,
                    sequence_no INTEGER,
                    created_at TEXT,
                    stage TEXT,
                    agent_name TEXT,
                    event_type TEXT,
                    status TEXT,
                    sanitized_output_json TEXT
                )
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE TABLE public.policy_decisions (
                    decision_id TEXT PRIMARY KEY,
                    grievance_id TEXT,
                    trace_id TEXT,
                    decision TEXT,
                    policy_version TEXT,
                    category_master_version TEXT,
                    sensitive BOOLEAN DEFAULT 0,
                    identity_hiding BOOLEAN DEFAULT 0,
                    human_review_required BOOLEAN DEFAULT 1,
                    allowed_actions_json TEXT DEFAULT '[]',
                    blocked_actions_json TEXT DEFAULT '[]',
                    required_obligations_json TEXT DEFAULT '[]',
                    reason_codes_json TEXT DEFAULT '[]',
                    decision_rationale TEXT DEFAULT '',
                    created_at TEXT
                )
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE TABLE public.grievances (
                    grievance_id TEXT PRIMARY KEY,
                    status TEXT,
                    domain_id TEXT,
                    subgroup_id TEXT,
                    classification_status TEXT,
                    human_review_required BOOLEAN DEFAULT 1,
                    sensitivity_flag BOOLEAN DEFAULT 0
                )
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE TABLE public.cipher_departments (
                    department_code TEXT PRIMARY KEY,
                    department_name TEXT,
                    supported_domains_json TEXT,
                    jurisdiction_scope TEXT,
                    is_active BOOLEAN DEFAULT 1,
                    approval_status TEXT DEFAULT 'APPROVED'
                )
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE TABLE public.cipher_officers (
                    officer_id TEXT PRIMARY KEY,
                    display_name TEXT,
                    department_code TEXT,
                    allowed_domains_json TEXT,
                    jurisdiction_scope TEXT,
                    sensitive_clearance BOOLEAN DEFAULT 0,
                    capacity_limit INTEGER DEFAULT 25,
                    is_active BOOLEAN DEFAULT 1,
                    approval_status TEXT DEFAULT 'APPROVED'
                )
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE TABLE public.cipher_work_orders (
                    work_order_id TEXT PRIMARY KEY,
                    grievance_id TEXT,
                    department_code TEXT,
                    assigned_officer_id TEXT,
                    title TEXT,
                    description TEXT,
                    priority TEXT,
                    status TEXT,
                    created_by TEXT,
                    policy_decision_id TEXT,
                    trace_id TEXT,
                    created_at TEXT,
                    updated_at TEXT
                )
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE TABLE public.audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT,
                    conversation_id TEXT,
                    grievance_id TEXT,
                    actor_ref TEXT,
                    details_json TEXT,
                    created_at TEXT
                )
                """
            )
        )
        now = datetime.now(timezone.utc).isoformat()
        await conn.execute(
            text(
                "INSERT INTO public.cipher_departments VALUES "
                "('DEPT_ONLINE_FRAUD', 'Online Financial Fraud Cell', '[\"ONLINE_FRAUD\"]', 'DISTRICT', 1, 'APPROVED'),"
                "('DEPT_WOMEN_SAFETY', 'Women Safety Unit', '[\"WOMEN_SAFETY\"]', 'DISTRICT', 1, 'APPROVED')"
            )
        )
        await conn.execute(
            text(
                "INSERT INTO public.cipher_officers VALUES "
                "('off-fraud-1', 'Fraud Officer', 'DEPT_ONLINE_FRAUD', '[\"ONLINE_FRAUD\"]', 'DISTRICT', 0, 25, 1, 'APPROVED'),"
                "('off-women-noclear', 'No Clearance Officer', 'DEPT_WOMEN_SAFETY', '[\"WOMEN_SAFETY\"]', 'DISTRICT', 0, 25, 1, 'APPROVED'),"
                "('off-women-clear', 'Cleared Officer', 'DEPT_WOMEN_SAFETY', '[\"WOMEN_SAFETY\"]', 'DISTRICT', 1, 25, 1, 'APPROVED')"
            )
        )
        # Normal ONLINE_FRAUD case
        await conn.execute(
            text(
                "INSERT INTO public.grievances VALUES "
                "('G-1', 'registered', 'ONLINE_FRAUD', 'ONLINE_SHOPPING_FRAUD', 'PREDICTED', 1, 0)"
            )
        )
        await conn.execute(
            text(
                "INSERT INTO public.developer_execution_runs VALUES "
                "('exec-1', 'G-1', 'conv-1', 'trace-1', 'web_portal', 'AWAITING_HUMAN', "
                "'ONLINE_FRAUD', 'ONLINE_SHOPPING_FRAUD', 'English', 'ollama', 'qwen3:8b', :now, :now)"
            ),
            {"now": now},
        )
        await conn.execute(
            text(
                "INSERT INTO public.developer_execution_events "
                "(event_id, execution_id, grievance_id, sequence_no, created_at, stage, agent_name, event_type, status, sanitized_output_json) VALUES "
                "('ev-1', 'exec-1', 'G-1', 5, :now, 'classification', 'MASTER', 'classification_completed', 'COMPLETED', :clf),"
                "('ev-2', 'exec-1', 'G-1', 17, :now, 'policy_enforcement', 'MASTER', 'tool_invocation_completed', 'COMPLETED', '{}')"
            ),
            {"now": now, "clf": json.dumps({"classification_confidence": 0.95, "human_review_required": False})},
        )
        await conn.execute(
            text(
                "INSERT INTO public.policy_decisions VALUES "
                "('pdec-1', 'G-1', 'trace-1', 'HUMAN_REVIEW_REQUIRED', 'v1.0.0', 'v1.0.0', "
                "0, 0, 1, '[\"REQUEST_HUMAN_REVIEW\"]', '[\"AUTO_CLOSE\"]', '[\"REDACT_PROTECTED_IDENTITY\"]', "
                "'[\"LOW_CLASSIFICATION_CONFIDENCE\"]', 'Authoritative policy reason', :now)"
            ),
            {"now": now},
        )
    sf = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    return engine, sf


@pytest.mark.asyncio
async def test_detail_uses_authoritative_policy_decision_not_event_status() -> None:
    engine, sf = await _make_test_db()
    try:
        async with sf() as s:
            detail = await fetch_hitl_task_detail(s, "exec-1", _scope())
        assert detail["policy_status"] == "HUMAN_REVIEW_REQUIRED"
        assert detail["policy_decision_id"] == "pdec-1"
        assert detail["policy_reason_codes"] == ["LOW_CLASSIFICATION_CONFIDENCE"]
        assert detail["classification_reason_codes"] == ["LOW_CLASSIFICATION_CONFIDENCE"]
        assert detail["policy_allowed_actions"] == ["REQUEST_HUMAN_REVIEW"]
        assert detail["classification_confidence"] == pytest.approx(0.95)
        assert detail["recommended_department"]["department_code"] == "DEPT_ONLINE_FRAUD"
        assert detail["officer_eligibility"]["eligible_count"] == 1
        assert detail["officer_eligibility"]["recommended_officer"]["officer_id"] == "off-fraud-1"
        assert detail["record_conflict"] is False
        assert detail["pii_redacted"] is True
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_detail_flags_missing_policy_decision_without_fabricating_status() -> None:
    engine, sf = await _make_test_db()
    try:
        async with sf() as s:
            await s.execute(text("DELETE FROM public.policy_decisions WHERE grievance_id = 'G-1'"))
            await s.commit()
            detail = await fetch_hitl_task_detail(s, "exec-1", _scope())
        assert detail["policy_status"] == "MISSING_POLICY_DECISION"
        assert detail["policy_decision_id"] is None
        assert detail["record_conflict"] is True
        assert "MISSING_POLICY_DECISION" in detail["record_conflicts"]
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_approval_creates_work_order_updates_statuses_and_is_idempotent() -> None:
    engine, sf = await _make_test_db()
    try:
        async with sf() as s:
            r1 = await process_hitl_decision(
                s,
                execution_id="exec-1",
                decision_key="APPROVE_PROPOSED_ACTION",
                rationale="Approved after review",
                scope=_scope(),
            )
            await s.commit()
        assert r1["new_status"] == "APPROVED_BY_HUMAN"
        assert r1["grievance_status"] == "assigned"
        assert r1["work_order_id"] is not None
        assert r1["department_code"] == "DEPT_ONLINE_FRAUD"
        assert r1["assigned_officer_id"] == "off-fraud-1"
        assert r1["idempotent_replay"] is False

        # Replay identical approval: zero duplicate work orders or audit events
        async with sf() as s:
            r2 = await process_hitl_decision(
                s,
                execution_id="exec-1",
                decision_key="APPROVE_PROPOSED_ACTION",
                rationale="Duplicate click",
                scope=_scope(),
            )
            await s.commit()
            wo_cnt = (await s.execute(text("SELECT COUNT(*) FROM public.cipher_work_orders"))).scalar()
            au_cnt = (await s.execute(text("SELECT COUNT(*) FROM public.audit_events"))).scalar()
            ev_cnt = (await s.execute(text("SELECT COUNT(*) FROM public.developer_execution_events WHERE execution_id = 'exec-1' AND event_type = 'hitl_human_decision_recorded'"))).scalar()
            g_status = (await s.execute(text("SELECT status FROM public.grievances WHERE grievance_id = 'G-1'"))).scalar()
        assert r2["idempotent_replay"] is True
        assert r2["work_order_id"] == r1["work_order_id"]
        assert wo_cnt == 1
        assert au_cnt == 1
        assert ev_cnt == 1
        assert g_status == "assigned"
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_rejection_and_clarification_never_create_work_orders() -> None:
    engine, sf = await _make_test_db()
    try:
        async with sf() as s:
            r_clar = await process_hitl_decision(
                s,
                execution_id="exec-1",
                decision_key="REQUEST_CLARIFICATION",
                rationale="Need invoice screenshot",
                scope=_scope(),
            )
            await s.commit()
        assert r_clar["new_status"] == "CLARIFICATION_REQUIRED"
        assert r_clar["grievance_status"] == "clarification_required"
        assert r_clar["work_order_id"] is None

        async with sf() as s:
            r_rej = await process_hitl_decision(
                s,
                execution_id="exec-1",
                decision_key="REJECT_PROPOSED_ACTION",
                rationale="Insufficient basis",
                scope=_scope(),
            )
            await s.commit()
            wo_cnt = (await s.execute(text("SELECT COUNT(*) FROM public.cipher_work_orders"))).scalar()
        assert r_rej["new_status"] == "REJECTED_BY_HUMAN"
        assert r_rej["grievance_status"] == "rejected"
        assert r_rej["work_order_id"] is None
        assert wo_cnt == 0
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_sensitive_clearance_and_domain_auth_enforced() -> None:
    engine, sf = await _make_test_db()
    try:
        now = datetime.now(timezone.utc).isoformat()
        async with sf() as s:
            await s.execute(
                text(
                    "INSERT INTO public.grievances VALUES "
                    "('G-S', 'registered', 'WOMEN_SAFETY', 'STALKING', 'PREDICTED', 1, 1)"
                )
            )
            await s.execute(
                text(
                    "INSERT INTO public.developer_execution_runs VALUES "
                    "('exec-s', 'G-S', 'conv-s', 'trace-s', 'web_portal', 'AWAITING_HUMAN', "
                    "'WOMEN_SAFETY', 'STALKING', 'English', 'ollama', 'qwen3:8b', :now, :now)"
                ),
                {"now": now},
            )
            await s.execute(
                text(
                    "INSERT INTO public.policy_decisions VALUES "
                    "('pdec-s', 'G-S', 'trace-s', 'HUMAN_REVIEW_REQUIRED', 'v1.0.0', 'v1.0.0', "
                    "1, 1, 1, '[\"REQUEST_HUMAN_REVIEW\"]', '[]', '[]', '[]', 'Sensitive', :now)"
                ),
                {"now": now},
            )
            await s.commit()

            # Domain mismatch -> 403
            with pytest.raises(HTTPException) as exc_dom:
                await process_hitl_decision(
                    s,
                    execution_id="exec-s",
                    decision_key="APPROVE_PROPOSED_ACTION",
                    rationale="nope",
                    scope=_scope(allowed_domains=("ONLINE_FRAUD",), sensitive_clearance=True),
                )
            assert exc_dom.value.status_code == 403

            # Missing sensitive clearance on sensitive domain -> 403 (either domain guard or explicit clearance guard)
            with pytest.raises(HTTPException) as exc_sens:
                await process_hitl_decision(
                    s,
                    execution_id="exec-s",
                    decision_key="APPROVE_PROPOSED_ACTION",
                    rationale="nope",
                    scope=_scope(allowed_domains=("WOMEN_SAFETY",), sensitive_clearance=False),
                )
            assert exc_sens.value.status_code == 403

            # Missing sensitive clearance when policy marks a standard domain sensitive -> SENSITIVE_CLEARANCE_REQUIRED
            await s.execute(
                text("UPDATE public.policy_decisions SET sensitive = 1 WHERE decision_id = 'pdec-1'")
            )
            await s.commit()
            with pytest.raises(HTTPException) as exc_pol_sens:
                await process_hitl_decision(
                    s,
                    execution_id="exec-1",
                    decision_key="APPROVE_PROPOSED_ACTION",
                    rationale="nope",
                    scope=_scope(allowed_domains=("ONLINE_FRAUD",), sensitive_clearance=False),
                )
            assert exc_pol_sens.value.status_code == 403
            assert exc_pol_sens.value.detail["code"] == "SENSITIVE_CLEARANCE_REQUIRED"

            # Cleared admin -> selects only cleared officer
            res = await process_hitl_decision(
                s,
                execution_id="exec-s",
                decision_key="APPROVE_PROPOSED_ACTION",
                rationale="Authorized sensitive review",
                scope=_scope(allowed_domains=("WOMEN_SAFETY",), sensitive_clearance=True),
            )
            await s.commit()
            assert res["assigned_officer_id"] == "off-women-clear"
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_transaction_rolls_back_completely_on_event_insert_failure() -> None:
    """If developer_execution_events insert fails mid-transaction, zero partial state persists."""
    engine, sf = await _make_test_db()
    try:
        async with sf() as s:
            # Inject a SQLite trigger that aborts INSERT into developer_execution_events
            await s.execute(
                text(
                    """
                    CREATE TRIGGER public.fail_hitl_event
                    BEFORE INSERT ON public.developer_execution_events
                    WHEN NEW.event_type = 'hitl_human_decision_recorded'
                    BEGIN
                        SELECT RAISE(ABORT, 'simulated_event_write_failure');
                    END
                    """
                )
            )
            await s.commit()

        async with sf() as s:
            with pytest.raises(Exception, match="simulated_event_write_failure"):
                await process_hitl_decision(
                    s,
                    execution_id="exec-1",
                    decision_key="APPROVE_PROPOSED_ACTION",
                    rationale="Should fully roll back",
                    scope=_scope(),
                )

        # Verify zero partial writes persisted in a fresh session
        async with sf() as s:
            run_status = (
                await s.execute(
                    text("SELECT status FROM public.developer_execution_runs WHERE execution_id = 'exec-1'")
                )
            ).scalar()
            g_status = (
                await s.execute(
                    text("SELECT status FROM public.grievances WHERE grievance_id = 'G-1'")
                )
            ).scalar()
            wo_cnt = (await s.execute(text("SELECT COUNT(*) FROM public.cipher_work_orders"))).scalar()
            au_cnt = (await s.execute(text("SELECT COUNT(*) FROM public.audit_events"))).scalar()
            ev_cnt = (
                await s.execute(
                    text(
                        "SELECT COUNT(*) FROM public.developer_execution_events "
                        "WHERE execution_id = 'exec-1' AND event_type = 'hitl_human_decision_recorded'"
                    )
                )
            ).scalar()
        assert run_status == "AWAITING_HUMAN"
        assert g_status == "registered"
        assert wo_cnt == 0
        assert au_cnt == 0
        assert ev_cnt == 0
    finally:
        await engine.dispose()
