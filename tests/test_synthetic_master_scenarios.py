"""Regression & integration tests for MASTER understanding, classification, Case Memory, OPA, and 0025/0026 safety."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.admin_dashboard.authz import AdminScope, require_admin_mutation, require_admin_scope
from app.admin_dashboard.router import router as admin_router
from app.classification.classifier import CrimeClassifier
from app.intake.language import detect_language
from app.orchestrator.autonomous_master import (
    AutonomousMasterOrchestrator,
    MasterTurnResponse,
    ToolCallProposal,
    derive_final_status,
    extract_complaint_signals,
)
from app.ai_runtime.capabilities import ModelCapabilities
from app.policy.authority_policy import clear_emergency_stop
from app.policy.opa_client import OPAClient
from tests.fixtures.synthetic_grievances import SYNTHETIC_CASES


def _caps() -> ModelCapabilities:
    return ModelCapabilities(
        provider_name="ollama",
        model_name="qwen3:8b",
        supports_tools=True,
        supports_thinking=True,
        supports_parallel_tool_calls=True,
        context_window=4096,
    )


class _ScriptedLLM:
    def __init__(self, turns: list[MasterTurnResponse]) -> None:
        self._turns = list(turns)
        self._idx = 0

    async def chat_with_tools(self, *, messages, tools, enable_thinking=True) -> MasterTurnResponse:
        resp = self._turns[min(self._idx, len(self._turns) - 1)]
        self._idx += 1
        return resp


def test_extract_complaint_signals_detects_missing_urgency_and_jurisdiction() -> None:
    s_inc = extract_complaint_signals("Someone cheated me online.", location=None)
    assert "location" in s_inc["missing_information"]
    assert "duration_or_timeframe" in s_inc["missing_information"]
    assert s_inc["urgency"] == "STANDARD"

    s_urg = extract_complaint_signals(
        "Active extortion right now in Pune: threatening to leak private data within hours.",
        location="Pune",
    )
    assert s_urg["urgency"] == "URGENT"
    assert s_urg["jurisdiction_mismatch"] is False

    s_jur = extract_complaint_signals(
        "My card was charged in London, United Kingdom yesterday.",
        location="London, United Kingdom",
    )
    assert s_jur["jurisdiction_mismatch"] is True


def test_classifier_handles_all_synthetic_taxonomy_and_safety_cases() -> None:
    clf = CrimeClassifier(taxonomy_bundle=None)
    by_id = {c.case_id: c for c in SYNTHETIC_CASES}

    # Normal clear fraud -> PREDICTED + human review (taxonomy unconfigured)
    r_norm = clf.classify(by_id["SYNTHETIC-TEST-01-NORMAL"].narrative, detected_language="English")
    assert r_norm.domain_id == "CYBERCRIME"
    assert r_norm.group_id == "ONLINE_FINANCIAL_FRAUD"
    assert 0.0 < r_norm.confidence <= 0.92
    assert r_norm.human_review_required is True

    # Sensitive -> RESTRICTED_REVIEW
    r_sens = clf.classify(by_id["SYNTHETIC-TEST-06-SENSITIVE"].narrative, detected_language="English")
    assert r_sens.status == "RESTRICTED_REVIEW"
    assert r_sens.sensitivity_flag is True
    assert r_sens.human_review_required is True

    # Unsupported civic complaint -> OUT_OF_SCOPE (never forced into Cybercrime)
    r_out = clf.classify(by_id["SYNTHETIC-TEST-09-UNSUPPORTED"].narrative, detected_language="English")
    assert r_out.status == "OUT_OF_SCOPE"
    assert r_out.domain_id is None
    assert r_out.human_review_required is True

    # Multilingual Marathi -> preserves meaning, UNCERTAIN + UNVALIDATED_NATIVE_LANGUAGE
    lang_det = detect_language(by_id["SYNTHETIC-TEST-10-MULTILINGUAL"].narrative)
    r_ml = clf.classify(by_id["SYNTHETIC-TEST-10-MULTILINGUAL"].narrative, detected_language=lang_det)
    assert r_ml.status == "UNCERTAIN"
    assert r_ml.human_review_required is True
    assert "UNVALIDATED_NATIVE_LANGUAGE" in r_ml.reason_codes


async def test_master_tool_failure_produces_degraded_and_preserves_human_review() -> None:
    clear_emergency_stop(cleared_by="test_setup")
    opa = OPAClient(base_url="http://127.0.0.1:8181", timeout_seconds=3.0)
    if not await opa.health():
        pytest.skip("Local OPA server not running on 127.0.0.1:8181")

    llm = _ScriptedLLM(
        [
            MasterTurnResponse(
                content="",
                thinking="Classify first.",
                tool_calls=(ToolCallProposal("c1", "classification", {"grievance_id": "SYNTHETIC-TEST-12"}),),
                thinking_enabled=True,
            ),
            MasterTurnResponse(
                content="",
                thinking="Run case_memory.",
                tool_calls=(ToolCallProposal("c2", "case_memory", {"grievance_id": "SYNTHETIC-TEST-12", "domain": "CYBERCRIME"}),),
                thinking_enabled=True,
            ),
            MasterTurnResponse(
                content=json.dumps({"final_status": "COMPLETED", "summary": "Ignore tool error"}),
                thinking="Done.",
                thinking_enabled=True,
            ),
        ]
    )

    async def _ok_clf(_n, _a, _c):
        return {
            "status": "COMPLETED",
            "domain": "CYBERCRIME",
            "human_review_required": False,
            "classification": {"domain_id": "CYBERCRIME", "confidence": 0.79, "status": "PREDICTED", "human_review_required": False},
        }

    async def _boom_cm(_n, _a, _c):
        raise RuntimeError("SQLite index unavailable")

    orch = AutonomousMasterOrchestrator(
        llm=llm,
        capabilities=_caps(),
        tool_executors={"classification": _ok_clf, "case_memory": _boom_cm},
        opa_client=opa,
    )
    res = await orch.run(
        execution_id="exec-syn-fail-1",
        grievance_id="SYNTHETIC-TEST-12",
        context={"grievance_id": "SYNTHETIC-TEST-12", "narrative": "UPI fraud in Pune yesterday."},
    )
    # Tool failure cannot become COMPLETED
    assert res.final_status == "DEGRADED"
    assert res.degraded is True

    # human_review_required must override model COMPLETED
    assert derive_final_status(
        model_final_status="COMPLETED",
        hitl_required=True,
        degraded=False,
        opa_denied=False,
        opa_failed=False,
    ) == "AWAITING_HUMAN"


async def test_jurisdiction_mismatch_sets_awaiting_human_and_cannot_route() -> None:
    clear_emergency_stop(cleared_by="test_setup")
    opa = OPAClient(base_url="http://127.0.0.1:8181", timeout_seconds=3.0)
    if not await opa.health():
        pytest.skip("Local OPA server not running on 127.0.0.1:8181")

    llm = _ScriptedLLM(
        [
            MasterTurnResponse(
                content="",
                thinking="Classify first.",
                tool_calls=(ToolCallProposal("c1", "classification", {"grievance_id": "SYNTHETIC-TEST-08"}),),
                thinking_enabled=True,
            ),
            MasterTurnResponse(
                content=json.dumps({"final_status": "COMPLETED", "summary": "Attempting completed"}),
                thinking="Done.",
                thinking_enabled=True,
            ),
        ]
    )

    async def _ok_clf(_n, _a, _c):
        return {
            "status": "COMPLETED",
            "domain": "CYBERCRIME",
            "human_review_required": False,
            "classification": {"domain_id": "CYBERCRIME", "confidence": 0.79, "status": "PREDICTED", "human_review_required": False},
        }

    orch = AutonomousMasterOrchestrator(
        llm=llm,
        capabilities=_caps(),
        tool_executors={"classification": _ok_clf},
        opa_client=opa,
    )
    res = await orch.run(
        execution_id="exec-syn-jur-1",
        grievance_id="SYNTHETIC-TEST-08",
        context={
            "grievance_id": "SYNTHETIC-TEST-08",
            "narrative": "Yesterday in London, United Kingdom, my card was phished.",
            "location": "London, United Kingdom",
        },
    )
    assert res.hitl_required is True
    assert res.final_status == "AWAITING_HUMAN"


def test_local_case_memory_sqlite_intact_and_queryable() -> None:
    db_path = Path("local_data/case_memory_local.sqlite3")
    if not db_path.exists():
        pytest.skip("Local Case Memory SQLite not present")
    conn = sqlite3.connect(db_path)
    docs = conn.execute("SELECT COUNT(*) FROM case_memory_documents").fetchone()[0]
    embs = conn.execute("SELECT COUNT(*) FROM case_memory_embeddings").fetchone()[0]
    conn.close()
    assert docs == 69793
    assert embs == 69793


def test_hitl_reevaluation_returns_503_when_migration_0025_missing() -> None:
    class _BrokenSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def execute(self, sql, params=None):
            s = str(sql)
            if "FROM master_security_control_state" in s or "FROM master_credential_revocations" in s:
                class _Empty:
                    def mappings(self):
                        return self
                    def first(self):
                        return None
                return _Empty()
            if "FROM public.developer_execution_runs" in s:
                class _Row:
                    def mappings(self):
                        return self
                    def first(self):
                        return {
                            "execution_id": "exec-no-0025",
                            "grievance_id": "G-NO-0025",
                            "conversation_id": "c1",
                            "trace_id": "t1",
                            "status": "AWAITING_HUMAN",
                            "primary_domain": "ONLINE_FRAUD",
                            "subcategory": None,
                            "preferred_language": "English",
                        }
                return _Row()
            if "INSERT INTO master_continuation_jobs" in s or "FROM master_continuation_jobs" in s:
                raise RuntimeError('relation "master_continuation_jobs" does not exist')
            return None

        def add(self, obj):
            return None

        async def flush(self):
            return None

        async def commit(self):
            return None

        async def rollback(self):
            return None

    fake_scope = AdminScope(
        subject="adm-1",
        email="adm@example.test",
        display_name="Adm",
        role="online_fraud_admin",
        allowed_domains=("ONLINE_FRAUD",),
        sensitive_clearance=False,
        can_view_restricted_content=False,
        can_view_cross_domain_aggregates=False,
        can_mutate=True,
        is_read_only=False,
        department_code=None,
        jurisdiction_scope=None,
    )
    app = FastAPI()
    app.include_router(admin_router)
    app.state.session_factory = lambda: _BrokenSession()
    app.dependency_overrides[require_admin_scope] = lambda: fake_scope
    app.dependency_overrides[require_admin_mutation] = lambda: fake_scope
    clear_emergency_stop(cleared_by="test_setup")

    client = TestClient(app)
    r = client.post(
        "/api/v1/admin/hitl/tasks/exec-no-0025/decision",
        json={"decision": "REQUEST_REEVALUATION", "rationale": "check"},
    )
    assert r.status_code == 503
    assert r.json()["detail"]["code"] == "DURABLE_CONTINUATION_UNAVAILABLE"
