"""Synthetic tests for atomic OPA candidate-rule activation, rollback, failure routing, and app_admin resolution."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest
from langgraph.checkpoint.memory import MemorySaver

from app.app_admin.service import (
    CITIZEN_SAFE_FAILURE_MESSAGE,
    build_escalation_idempotency_key,
    classify_exception_category,
    safe_citizen_error_message,
)
from app.orchestrator.langgraph_checkpoint import build_thread_config
from app.orchestrator.langgraph_master import build_cipher_master_graph
from app.policy.activation import (
    _extract_rule_query_path,
    activate_candidate_rule,
    rollback_active_rule,
)
from app.policy.opa_client import OPAEvaluationError


class _FakeResult:
    def __init__(self, row: dict[str, Any] | None = None, rows: list[dict[str, Any]] | None = None) -> None:
        self._row = row
        self._rows = rows or ([] if row is None else [row])

    def mappings(self) -> _FakeResult:
        return self

    def first(self) -> dict[str, Any] | None:
        return self._row

    def all(self) -> list[dict[str, Any]]:
        return list(self._rows)


class _FakeSession:
    def __init__(self, rule_row: dict[str, Any], conflict_row: dict[str, Any] | None = None) -> None:
        self.rule_row = dict(rule_row)
        self.conflict_row = conflict_row
        self.audit_events: list[dict[str, Any]] = []
        self.committed = 0

    async def execute(self, stmt: Any, params: dict[str, Any] | None = None) -> _FakeResult:
        sql = str(stmt)
        p = params or {}
        if "WHERE approval_status = 'ACTIVE'" in sql:
            return _FakeResult(row=self.conflict_row)
        if "FROM public.policy_candidate_rules r" in sql:
            return _FakeResult(row=dict(self.rule_row))
        if "UPDATE public.policy_candidate_rules" in sql:
            if "approval_status = 'ACTIVE'" in sql:
                self.rule_row["approval_status"] = "ACTIVE"
                self.rule_row["active_version"] = p.get("ver")
                self.rule_row["bundle_path"] = p.get("bpath")
                self.rule_row["opa_policy_id"] = p.get("pid")
                self.rule_row["runtime_verification_status"] = "VERIFIED"
                self.rule_row["runtime_verification_note"] = p.get("vnote")
            elif "approval_status = 'ACTIVATION_FAILED'" in sql:
                self.rule_row["approval_status"] = "ACTIVATION_FAILED"
                self.rule_row["runtime_verification_status"] = "FAILED"
                self.rule_row["runtime_verification_note"] = p.get("note")
            elif "approval_status = 'ROLLED_BACK'" in sql:
                self.rule_row["approval_status"] = "ROLLED_BACK"
                self.rule_row["runtime_verification_status"] = "ROLLED_BACK"
                self.rule_row["runtime_verification_note"] = p.get("rnote")
            if "hist" in p:
                import json

                self.rule_row["rollback_history_json"] = json.loads(p["hist"])
            return _FakeResult()
        if "INSERT INTO public.audit_events" in sql:
            self.audit_events.append({"sql": sql, "params": p})
            return _FakeResult()
        return _FakeResult()

    async def commit(self) -> None:
        self.committed += 1


class _FakeOPA:
    def __init__(self, *, fail_verify: bool = False) -> None:
        self.policies: dict[str, str] = {}
        self.fail_verify = fail_verify

    async def put_policy(self, policy_id: str, rego_source: str) -> dict[str, Any]:
        self.policies[policy_id] = rego_source
        return {"ok": True}

    async def delete_policy(self, policy_id: str) -> dict[str, Any]:
        existed = self.policies.pop(policy_id, None) is not None
        return {"deleted": existed, "policy_id": policy_id}

    async def query_data(self, path: str, opa_input: dict[str, Any]) -> dict[str, Any]:
        if self.fail_verify:
            raise OPAEvaluationError("synthetic runtime verify failure")
        pid_active = any("ONLINE_FRAUD" in src for src in self.policies.values())
        if pid_active and opa_input.get("department_code") == "ONLINE_FRAUD" and opa_input.get("rule_activated"):
            return {"result": True}
        return {"result": False}


def _sample_rego(rule_id: str = "prul-test123") -> str:
    safe_rid = rule_id.lower().replace("-", "_")
    return (
        "package cipher.policy_candidates\n\n"
        f"requires_review_for_{safe_rid} if {{\n"
        '    input.department_code == "ONLINE_FRAUD"\n'
        "    input.rule_activated == true\n"
        "}\n"
    )


def test_classify_exception_categories() -> None:
    assert classify_exception_category(RuntimeError("Ollama connection refused"), "classify") == "OLLAMA_FAILURE"
    assert classify_exception_category(OPAEvaluationError("OPA timed out"), "policy_opa") == "OPA_FAILURE"
    assert classify_exception_category(RuntimeError("asyncpg connection lost"), "db") == "DATABASE_FAILURE"
    assert classify_exception_category(RuntimeError("unknown_tool requested"), "master") == "TOOL_SELECTION_FAILURE"
    assert classify_exception_category(RuntimeError("case_memory timeout"), "parallel_context") == "TOOL_FAILURE"
    assert classify_exception_category(RuntimeError("outbox worker crashed"), "background_worker") == "BACKGROUND_WORKER_FAILURE"
    assert classify_exception_category(RuntimeError("LangGraph checkpoint error"), "langgraph") == "LANGGRAPH_FAILURE"
    assert classify_exception_category(RuntimeError("mystery third-party error"), "webhook") == "INTEGRATION_FAILURE"


def test_safe_citizen_message_never_leaks_exception() -> None:
    msg = safe_citizen_error_message("DATABASE_FAILURE")
    assert msg == CITIZEN_SAFE_FAILURE_MESSAGE
    assert "traceback" not in msg.lower()
    assert "postgres" not in msg.lower()


def test_escalation_idempotency_key_deterministic() -> None:
    k1 = build_escalation_idempotency_key(execution_id="exec-1", stage="policy_opa", reason_code="OPA_ERROR_FAIL_CLOSED")
    k2 = build_escalation_idempotency_key(execution_id="exec-1", stage="policy_opa", reason_code="OPA_ERROR_FAIL_CLOSED")
    k3 = build_escalation_idempotency_key(execution_id="exec-2", stage="policy_opa", reason_code="OPA_ERROR_FAIL_CLOSED")
    assert k1 == k2
    assert k1 != k3


def test_opa_activation_lifecycle_and_rollback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CIPHER_OPA_BUNDLE_DIR", str(tmp_path / "bundles"))
    rule = {
        "rule_id": "prul-test123",
        "document_id": "pdoc-1",
        "department_code": "ONLINE_FRAUD",
        "page_number": 2,
        "rego_snippet": _sample_rego("prul-test123"),
        "policy_version": "v1.0.0",
        "approval_status": "APPROVED",
        "approved_by": "app-admin-local@cipher.local",
        "approved_at": "2026-12-23T00:00:00+00:00",
        "active_version": None,
        "opa_policy_id": None,
        "bundle_path": None,
        "rollback_history_json": [],
    }
    sess = _FakeSession(rule)
    opa = _FakeOPA()

    async def _run() -> None:
        # 1. Activate APPROVED -> ACTIVE
        act = await activate_candidate_rule(
            sess,  # type: ignore[arg-type]
            rule_id="prul-test123",
            actor_email="app-admin-local@cipher.local",
            opa_client=opa,  # type: ignore[arg-type]
            requested_version="v1.0.0-synth-1",
        )
        assert act["approval_status"] == "ACTIVE"
        assert act["runtime_verification_status"] == "VERIFIED"
        assert Path(act["bundle_path"]).is_file()
        assert act["opa_policy_id"] in opa.policies
        assert sess.rule_row["approval_status"] == "ACTIVE"

        # 2. Rollback ACTIVE -> ROLLED_BACK and verify removed from OPA
        rb = await rollback_active_rule(
            sess,  # type: ignore[arg-type]
            rule_id="prul-test123",
            actor_email="app-admin-local@cipher.local",
            opa_client=opa,  # type: ignore[arg-type]
            note="synthetic rollback check",
        )
        assert rb["approval_status"] == "ROLLED_BACK"
        assert rb["removed_from_opa"] is True
        assert rb["post_rollback_verified"] is True
        assert act["opa_policy_id"] not in opa.policies
        assert len(sess.audit_events) == 2

    asyncio.run(_run())


def test_opa_activation_rejects_pending_invalid_conflict_and_rolls_back_on_verify_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CIPHER_OPA_BUNDLE_DIR", str(tmp_path / "bundles"))
    base = {
        "rule_id": "prul-bad1",
        "document_id": "pdoc-1",
        "department_code": "ONLINE_FRAUD",
        "page_number": 1,
        "rego_snippet": _sample_rego("prul-bad1"),
        "policy_version": "v1.0.0",
        "approved_by": "app-admin-local@cipher.local",
        "approved_at": "2026-12-23T00:00:00+00:00",
        "active_version": None,
        "opa_policy_id": None,
        "bundle_path": None,
        "rollback_history_json": [],
    }
    opa = _FakeOPA()

    async def _run() -> None:
        # PENDING_APPROVAL cannot be activated
        s_pending = _FakeSession({**base, "approval_status": "PENDING_APPROVAL"})
        with pytest.raises(ValueError, match="must be APPROVED"):
            await activate_candidate_rule(s_pending, rule_id="prul-bad1", actor_email="a@b", opa_client=opa)  # type: ignore[arg-type]

        # Conflict rejected
        s_conflict = _FakeSession(
            {**base, "approval_status": "APPROVED"},
            conflict_row={"rule_id": "prul-other", "active_version": "v1.0.0-dup"},
        )
        with pytest.raises(ValueError, match="Activation conflict"):
            await activate_candidate_rule(
                s_conflict,  # type: ignore[arg-type]
                rule_id="prul-bad1",
                actor_email="a@b",
                opa_client=opa,  # type: ignore[arg-type]
                requested_version="v1.0.0-dup",
            )

        # Invalid Rego fails strict check
        s_invalid = _FakeSession({**base, "approval_status": "APPROVED", "rego_snippet": "package bad\nallow if { == }"})
        with pytest.raises(ValueError, match="strict validation failed"):
            await activate_candidate_rule(s_invalid, rule_id="prul-bad1", actor_email="a@b", opa_client=opa)  # type: ignore[arg-type]
        assert s_invalid.rule_row["approval_status"] == "ACTIVATION_FAILED"

        # Runtime verify failure rolls back OPA policy cleanly
        opa_fail = _FakeOPA(fail_verify=True)
        s_verify_fail = _FakeSession({**base, "approval_status": "APPROVED"})
        with pytest.raises(RuntimeError, match="previous working bundle preserved"):
            await activate_candidate_rule(s_verify_fail, rule_id="prul-bad1", actor_email="a@b", opa_client=opa_fail)  # type: ignore[arg-type]
        assert s_verify_fail.rule_row["approval_status"] == "ACTIVATION_FAILED"
        assert opa_fail.policies == {}

    asyncio.run(_run())


def test_langgraph_routing_normal_vs_central_ops_vs_sensitive_vs_policy_gov() -> None:
    async def _run() -> None:
        async def _ok_cm(_s: dict[str, Any]) -> dict[str, Any]:
            return {"status": "COMPLETED", "matches": 1}

        async def _ok_dup(_s: dict[str, Any]) -> dict[str, Any]:
            return {"status": "COMPLETED", "is_duplicate": False}

        async def _ok_rt(_s: dict[str, Any]) -> dict[str, Any]:
            return {"department_code": "ONLINE_FRAUD_DEPT"}

        async def _ok_asg(_s: dict[str, Any]) -> dict[str, Any]:
            return {"officer_id": "off-1", "sensitive_clearance": True}

        # 1. Normal high-confidence ALLOW -> COMPLETED automatically
        g_allow = build_cipher_master_graph(
            checkpointer=MemorySaver(),
            case_memory_fn=_ok_cm,
            duplicate_fn=_ok_dup,
            opa_policy_fn=lambda _s: asyncio.sleep(0, result={"decision": "ALLOW", "reason_codes": [], "human_review_required": False}),
            routing_fn=_ok_rt,
            assignment_fn=_ok_asg,
        )
        res_allow = await g_allow.ainvoke(
            {
                "execution_id": "exec-t-allow",
                "grievance_id": "g-1",
                "primary_domain": "ONLINE_FRAUD",
                "classification_confidence": 0.95,
                "sensitive": False,
            },
            config=build_thread_config("exec-t-allow"),
        )
        assert res_allow["escalation_target"] is None
        assert res_allow["auto_approved"] is True
        assert res_allow["status"] == "COMPLETED"

        # 2. Missing confidence -> CENTRAL_OPERATIONS
        res_miss = await g_allow.ainvoke(
            {
                "execution_id": "exec-t-miss",
                "grievance_id": "g-2",
                "primary_domain": "ONLINE_FRAUD",
                "classification_confidence": None,
                "sensitive": False,
            },
            config=build_thread_config("exec-t-miss"),
        )
        assert res_miss["escalation_target"] == "CENTRAL_OPERATIONS"
        assert "CLASSIFICATION_CONFIDENCE_MISSING" in res_miss["escalation_reason_codes"]
        assert res_miss["auto_approved"] is False

        # 3. Low confidence -> CENTRAL_OPERATIONS
        res_low = await g_allow.ainvoke(
            {
                "execution_id": "exec-t-low",
                "grievance_id": "g-3",
                "primary_domain": "ONLINE_FRAUD",
                "classification_confidence": 0.42,
                "sensitive": False,
            },
            config=build_thread_config("exec-t-low"),
        )
        assert res_low["escalation_target"] == "CENTRAL_OPERATIONS"
        assert "LOW_CLASSIFICATION_CONFIDENCE" in res_low["escalation_reason_codes"]
        assert res_low["auto_approved"] is False

        # 4. OPA error -> CENTRAL_OPERATIONS (fail-closed)
        async def _boom_opa(_s: dict[str, Any]) -> dict[str, Any]:
            raise OPAEvaluationError("OPA down")

        g_opa_err = build_cipher_master_graph(
            checkpointer=MemorySaver(),
            case_memory_fn=_ok_cm,
            duplicate_fn=_ok_dup,
            opa_policy_fn=_boom_opa,
            routing_fn=_ok_rt,
            assignment_fn=_ok_asg,
        )
        res_opa = await g_opa_err.ainvoke(
            {
                "execution_id": "exec-t-opa",
                "grievance_id": "g-4",
                "primary_domain": "ONLINE_FRAUD",
                "classification_confidence": 0.95,
                "sensitive": False,
            },
            config=build_thread_config("exec-t-opa"),
        )
        assert res_opa["escalation_target"] == "CENTRAL_OPERATIONS"
        assert "OPA_ERROR_FAIL_CLOSED" in res_opa["escalation_reason_codes"]
        assert res_opa["auto_approved"] is False

        # 5. Sensitive domain -> SENSITIVE_SPECIALIST (distinct)
        res_sens = await g_allow.ainvoke(
            {
                "execution_id": "exec-t-sens",
                "grievance_id": "g-5",
                "primary_domain": "WOMEN_SAFETY",
                "classification_confidence": 0.96,
                "sensitive": True,
            },
            config=build_thread_config("exec-t-sens"),
        )
        assert res_sens["escalation_target"] == "SENSITIVE_SPECIALIST"
        assert res_sens["auto_approved"] is False

        # 6. Pending policy -> POLICY_GOVERNANCE (distinct)
        async def _pending_opa(_s: dict[str, Any]) -> dict[str, Any]:
            return {
                "decision": "HUMAN_REVIEW_REQUIRED",
                "reason_codes": ["POLICY_COVERAGE_PENDING_APPROVAL"],
                "human_review_required": True,
            }

        g_pend = build_cipher_master_graph(
            checkpointer=MemorySaver(),
            case_memory_fn=_ok_cm,
            duplicate_fn=_ok_dup,
            opa_policy_fn=_pending_opa,
            routing_fn=_ok_rt,
            assignment_fn=_ok_asg,
        )
        res_pend = await g_pend.ainvoke(
            {
                "execution_id": "exec-t-pend",
                "grievance_id": "g-6",
                "primary_domain": "ONLINE_FRAUD",
                "classification_confidence": 0.95,
                "sensitive": False,
            },
            config=build_thread_config("exec-t-pend"),
        )
        assert res_pend["escalation_target"] == "POLICY_GOVERNANCE"
        assert res_pend["auto_approved"] is False

    asyncio.run(_run())


def test_extract_rule_query_path() -> None:
    assert (
        _extract_rule_query_path(_sample_rego("prul-abc123"), "prul-abc123")
        == "cipher/policy_candidates/requires_review_for_prul_abc123"
    )
