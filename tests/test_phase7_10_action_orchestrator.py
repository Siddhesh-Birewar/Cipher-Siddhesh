"""Unit & live Supabase integration tests for CIPHER Phases 7-10 Action Orchestrator."""

from __future__ import annotations

import pytest
from sqlalchemy import text

from app.action_orchestrator.lifecycle import check_universal_prohibitions, is_transition_valid
from app.action_orchestrator.notifications import redact_notification_payload
from app.action_orchestrator.schemas import ActionRequest
from app.action_orchestrator.service import ActionOrchestratorService
from app.admin_dashboard.authz import resolve_admin_scope_from_user
from app.classification.classifier import CrimeClassifier
from app.config import get_settings
from app.db.database import create_engine_and_sessionmaker
from app.orchestrator.master_graph import MasterOrchestrator


def _scope(role: str, domains: list[str] | None = None, clearance: bool = False):
    app_meta: dict = {"cipher_role": role, "cipher_sensitive_clearance": clearance}
    if domains is not None:
        app_meta["cipher_domains"] = domains
    return resolve_admin_scope_from_user(
        {
            "id": f"u-{role}",
            "email": f"{role}@cipher.test",
            "email_confirmed_at": "2026-01-01T00:00:00Z",
            "app_metadata": app_meta,
            "user_metadata": {"full_name": f"Test {role}"},
        }
    )


def test_universal_prohibitions_and_lifecycle_graph():
    # AI_REJECT & AI_DETERMINE_LIABILITY always blocked
    assert check_universal_prohibitions(
        action_type="AI_REJECT",
        requested_actor_kind="HUMAN",
        sensitive=False,
        domain_id="CYBERCRIME",
    )[0] is True
    assert check_universal_prohibitions(
        action_type="AI_DETERMINE_LIABILITY",
        requested_actor_kind="AI_SYSTEM",
        sensitive=False,
        domain_id="ONLINE_FRAUD",
    )[0] is True

    # Sensitive / restricted AUTO_CLOSE always blocked
    for dom in ("WOMEN_SAFETY", "CHILD_SAFETY"):
        blocked, code = check_universal_prohibitions(
            action_type="AUTO_CLOSE",
            requested_actor_kind="AI_SYSTEM",
            sensitive=False,
            domain_id=dom,
        )
        assert blocked and code == "SENSITIVE_AUTO_CLOSE_PROHIBITED"

    # Open dispute blocks AUTO_CLOSE
    blocked, code = check_universal_prohibitions(
        action_type="AUTO_CLOSE",
        requested_actor_kind="AI_SYSTEM",
        sensitive=False,
        domain_id="CYBERCRIME",
        has_open_dispute=True,
    )
    assert blocked and code == "OPEN_DISPUTE_BLOCKS_AUTO_CLOSE"

    # AI cannot impersonate human closure
    blocked, code = check_universal_prohibitions(
        action_type="APPROVE_RESOLUTION",
        requested_actor_kind="AI_SYSTEM",
        sensitive=False,
        domain_id="CYBERCRIME",
    )
    assert blocked and code == "AI_HUMAN_CLOSURE_IMPERSONATION_PROHIBITED"

    # Valid / invalid transitions
    assert is_transition_valid("registered", "in_review")
    assert is_transition_valid("resolved", "disputed")
    assert is_transition_valid("disputed", "reopened")
    assert not is_transition_valid("closed", "resolved")


def test_action_authorization_matrix_and_redaction():
    svc = ActionOrchestratorService()
    cyber = _scope("supervisor", domains=["CYBERCRIME"])
    auditor = _scope("auditor", domains=["CYBERCRIME"])

    # Unknown arbitrary action denied
    unk = svc.authorize_action(
        req=ActionRequest(
            grievance_id="g-1",
            action_type="DROP_TABLE",
            idempotency_key="idem-unk-1",
        ),
        scope=cyber,
        domain_id="CYBERCRIME",
        sensitive=False,
        has_open_dispute=False,
    )
    assert unk.authorization_status == "DENIED"

    # Read-only auditor denied mutation
    aud_res = svc.authorize_action(
        req=ActionRequest(
            grievance_id="g-1",
            action_type="UPDATE_GRIEVANCE_STATUS",
            idempotency_key="idem-aud-1",
        ),
        scope=auditor,
        domain_id="CYBERCRIME",
        sensitive=False,
        has_open_dispute=False,
    )
    assert aud_res.authorization_status == "DENIED"
    assert "READ_ONLY_ROLE" in aud_res.reason_codes

    # Cross-domain denied
    xdom = svc.authorize_action(
        req=ActionRequest(
            grievance_id="g-2",
            action_type="RECORD_INVESTIGATION_NOTE",
            idempotency_key="idem-xdom-1",
        ),
        scope=cyber,
        domain_id="ONLINE_FRAUD",
        sensitive=False,
        has_open_dispute=False,
    )
    assert xdom.authorization_status == "DENIED"

    # AI_SYSTEM consequential action requires human approval
    ai_req = svc.authorize_action(
        req=ActionRequest(
            grievance_id="g-1",
            action_type="CREATE_ESCALATION",
            requested_actor_kind="AI_SYSTEM",
            human_approved=False,
            idempotency_key="idem-ai-1",
        ),
        scope=cyber,
        domain_id="CYBERCRIME",
        sensitive=False,
        has_open_dispute=False,
    )
    assert ai_req.authorization_status == "REQUIRES_HUMAN_APPROVAL"

    # Notification redaction for sensitive cases hides narrative
    red = redact_notification_payload(
        event_type="STATUS_UPDATE",
        grievance_id="g-ws-9",
        message="Confidential victim address and complaint text",
        identity_hiding=True,
        sensitive=True,
    )
    assert red["redacted"] is True
    assert "Confidential victim address" not in red["message"]
    assert red["delivery_mode"] == "SIMULATED"


@pytest.mark.asyncio
async def test_live_supabase_ops_summary_case_memory_and_orchestrator():
    cfg = get_settings()
    engine, sf = create_engine_and_sessionmaker(cfg.database_url)
    svc = ActionOrchestratorService()
    admin_scope = _scope("admin", clearance=True)
    try:
        async with sf() as session:
            ops = await svc.get_ops_summary(session, admin_scope)
            assert ops["configured_departments"] == 0
            assert ops["configured_officers"] == 0
            assert ops["department_configuration_status"] == "UNCONFIGURED"
            assert ops["officer_configuration_status"] == "UNCONFIGURED"
            assert ops["external_delivery_mode"] == "SIMULATED_LOCAL_OUTBOX"

            # Verify Case Memory isolation matches configured backend
            if cfg.case_memory_backend == "local":
                import sqlite3
                from pathlib import Path

                cm_docs_remote = (await session.execute(text("SELECT COUNT(*) FROM public.case_memory_documents"))).scalar()
                assert cm_docs_remote == 0
                local_db = Path(cfg.case_memory_local_db_path).resolve()
                assert local_db.is_file()
                conn = sqlite3.connect(f"file:{local_db}?mode=ro", uri=True)
                try:
                    cm_docs = conn.execute("SELECT COUNT(*) FROM case_memory_documents").fetchone()[0]
                    cm_embs = conn.execute("SELECT COUNT(*) FROM case_memory_embeddings").fetchone()[0]
                finally:
                    conn.close()
                assert cm_docs == 69793
                assert cm_embs == 69793
            else:
                cm_docs = (await session.execute(text("SELECT COUNT(*) FROM public.case_memory_documents"))).scalar()
                cm_embs = (await session.execute(text("SELECT COUNT(*) FROM public.case_memory_embeddings"))).scalar()
                assert cm_docs == 69793
                assert cm_embs == 69793

            # MasterOrchestrator end-to-end read-only pipeline on real grievance
            gid = (
                await session.execute(
                    text("SELECT grievance_id FROM public.grievances WHERE domain_id='CYBERCRIME' LIMIT 1")
                )
            ).scalar()
            assert gid is not None

            orch = MasterOrchestrator(classifier=CrimeClassifier())
            pipe = await orch.run_end_to_end_pipeline(
                session,
                scope=admin_scope,
                grievance_id=str(gid),
                persist_predictions=False,
            )
            assert pipe["orchestration_status"] == "COMPLETED"
            assert pipe["trace_id"].startswith("trace-")
            assert pipe["stages"]["predictive_intelligence"]["status"] == "COMPLETED"
    finally:
        await engine.dispose()
