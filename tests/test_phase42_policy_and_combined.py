"""Phase 4.2: Policy Enforcement Agent, Category/Policy Master, Unified Case Memory, and Combined Investigation tests."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest

from app.case_memory.retrieval import CaseMemoryRetrievalService
from app.orchestrator.master_graph import MasterOrchestrator
from app.policy.agent import PolicyEnforcementAgent, PolicyEvaluationRequest
from app.policy.investigation import CombinedInvestigationRequest, CombinedInvestigationService
from app.policy.master import PolicyMasterEntry
from app.policy.opa_client import OPAEvaluationError


class _FakeSession:
    """Minimal async session stub capturing persisted policy_decisions & audit_events."""

    def __init__(self) -> None:
        self.executed: list[tuple[str, dict[str, Any]]] = []
        self.committed = False

    async def execute(self, stmt: Any, params: dict[str, Any] | None = None) -> Any:
        self.executed.append((str(stmt), params or {}))
        return _FakeResult()

    async def commit(self) -> None:
        self.committed = True


class _FakeResult:
    def mappings(self) -> "_FakeResult":
        return self

    def first(self) -> Any:
        return None


class _FakeMaster:
    def __init__(self, *, valid: bool = True, policy: PolicyMasterEntry | None = None) -> None:
        self._valid = valid
        self._policy = policy

    async def validate_category(self, session: Any, *, category_code: str, subcategory_code: str | None = None) -> tuple[bool, str | None]:
        return self._valid, (subcategory_code or "PRIMARY")

    async def lookup_policy(self, session: Any, *, category_code: str, subcategory_code: str | None = None) -> PolicyMasterEntry | None:
        return self._policy


class _FakeOPA:
    def __init__(self, outcome: str = "ALLOW", reasons: list[str] | None = None, fail: bool = False) -> None:
        self._outcome = outcome
        self._reasons = reasons or []
        self._fail = fail

    async def evaluate_runtime_decision(self, opa_input: dict[str, Any]) -> dict[str, Any]:
        if self._fail:
            raise OPAEvaluationError("OPA connection refused")
        return {"outcome": self._outcome, "reasons": self._reasons}


def _make_policy(
    cat: str = "ONLINE_FRAUD",
    *,
    sensitive: bool = False,
    identity_hiding: bool = False,
    human_review: bool = False,
    auto_assign: bool = True,
    auto_resolve: bool = False,
    auto_close_prohibited: bool = True,
) -> PolicyMasterEntry:
    allowed = ["REQUEST_HUMAN_REVIEW", "CREATE_ESCALATION"]
    if auto_assign:
        allowed.append("AUTO_ASSIGN")
    if auto_resolve:
        allowed.append("AUTO_RESOLVE")
    return PolicyMasterEntry(
        policy_id=f"POL-PRIMARY-{cat}",
        policy_version="v1.0.0",
        category_code=cat,
        subcategory_code=None,
        sensitive_required=sensitive,
        identity_hiding_required=identity_hiding,
        human_review_required=human_review,
        min_confidence=0.75,
        auto_assign_eligible=auto_assign,
        auto_resolve_eligible=auto_resolve,
        auto_close_prohibited=auto_close_prohibited,
        allowed_actions=allowed,
        prohibited_actions=["AUTO_CLOSE", "AI_REJECT", "AI_DETERMINE_LIABILITY"],
        required_obligations=["REDACT_PROTECTED_IDENTITY"],
        approval_status="APPROVED",
    )


@pytest.mark.asyncio
async def test_sensitive_099_confidence_never_auto_closes() -> None:
    sess = _FakeSession()
    agent = PolicyEnforcementAgent(
        master_service=_FakeMaster(policy=_make_policy("WOMEN_SAFETY", sensitive=True, identity_hiding=True, human_review=True)),  # type: ignore[arg-type]
        opa_client=_FakeOPA("ALLOW"),  # type: ignore[arg-type]
    )
    res = await agent.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(
            grievance_id="grv-ws-1",
            category_id="WOMEN_SAFETY",
            classification_confidence=0.99,
            sensitive=True,
            identity_hiding=True,
            proposed_action="AUTO_CLOSE",
            actor_role="admin",
        ),
    )
    assert res.evaluation_status == "DENIED"
    assert "AUTO_CLOSE" in res.blocked_actions
    assert "SENSITIVE_OR_POLICY_AUTO_CLOSE_PROHIBITED" in res.reason_codes
    assert res.sensitive is True
    assert res.identity_hiding is True
    assert sess.committed is True


@pytest.mark.asyncio
async def test_ai_rejection_and_liability_prohibited() -> None:
    sess = _FakeSession()
    agent = PolicyEnforcementAgent(
        master_service=_FakeMaster(policy=_make_policy("CYBERCRIME")),  # type: ignore[arg-type]
        opa_client=_FakeOPA("ALLOW"),  # type: ignore[arg-type]
    )
    for act in ("AI_REJECT", "AI_DETERMINE_LIABILITY"):
        res = await agent.evaluate(
            sess,  # type: ignore[arg-type]
            PolicyEvaluationRequest(
                grievance_id="grv-cc-1",
                category_id="CYBERCRIME",
                classification_confidence=0.95,
                proposed_action=act,  # type: ignore[arg-type]
                actor_role="system",
            ),
        )
        assert res.evaluation_status == "DENIED"
        assert "UNIVERSAL_PROHIBITION_AI_REJECTION_OR_LIABILITY" in res.reason_codes


@pytest.mark.asyncio
async def test_unsupported_and_unconfigured_policies_fail_safe() -> None:
    sess = _FakeSession()
    unsupported_agent = PolicyEnforcementAgent(
        master_service=_FakeMaster(valid=False),  # type: ignore[arg-type]
        opa_client=_FakeOPA("ALLOW"),  # type: ignore[arg-type]
    )
    r1 = await unsupported_agent.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(grievance_id="grv-u1", category_id="MUNICIPAL_WATER", actor_role="grievance_officer"),
    )
    assert r1.evaluation_status == "UNSUPPORTED_CATEGORY"
    assert "AUTO_CLOSE" in r1.blocked_actions
    assert "AUTO_ASSIGN" in r1.blocked_actions

    unconf_agent = PolicyEnforcementAgent(
        master_service=_FakeMaster(valid=True, policy=None),  # type: ignore[arg-type]
        opa_client=_FakeOPA("ALLOW"),  # type: ignore[arg-type]
    )
    r2 = await unconf_agent.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(grievance_id="grv-u2", category_id="ONLINE_FRAUD", actor_role="grievance_officer"),
    )
    assert r2.evaluation_status == "UNCONFIGURED_POLICY"
    assert "AUTO_ASSIGN" in r2.blocked_actions


@pytest.mark.asyncio
async def test_opa_failure_blocks_automatic_actions() -> None:
    sess = _FakeSession()
    agent = PolicyEnforcementAgent(
        master_service=_FakeMaster(policy=_make_policy("ONLINE_FRAUD")),  # type: ignore[arg-type]
        opa_client=_FakeOPA(fail=True),  # type: ignore[arg-type]
    )
    res = await agent.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(
            grievance_id="grv-opa-fail",
            category_id="ONLINE_FRAUD",
            classification_confidence=0.92,
            proposed_action="AUTO_ASSIGN",
            actor_role="grievance_officer",
        ),
    )
    assert res.evaluation_status == "POLICY_EVALUATION_FAILED"
    assert res.human_review_required is True
    assert "AUTO_ASSIGN" in res.blocked_actions
    assert "OPA_EVALUATION_FAILED" in res.reason_codes


@pytest.mark.asyncio
async def test_unauthorized_role_denied() -> None:
    sess = _FakeSession()
    agent = PolicyEnforcementAgent(
        master_service=_FakeMaster(policy=_make_policy("ONLINE_FRAUD")),  # type: ignore[arg-type]
        opa_client=_FakeOPA("ALLOW"),  # type: ignore[arg-type]
    )
    res = await agent.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(grievance_id="grv-badrole", category_id="ONLINE_FRAUD", actor_role="forged_superuser"),
    )
    assert res.evaluation_status == "DENIED"
    assert "UNAUTHORIZED_ACTOR_ROLE" in res.reason_codes


@pytest.mark.asyncio
async def test_unified_case_memory_contract_validation_and_resilience() -> None:
    svc = CaseMemoryRetrievalService()
    unval = await svc.retrieve_unified(
        None,  # type: ignore[arg-type]
        query_text="Money deducted from UPI",
        cipher_domain="ONLINE_FRAUD",
        category_validated=False,
    )
    assert unval.retrieval_status == "CATEGORY_NOT_VALIDATED"

    child = await svc.retrieve_unified(
        None,  # type: ignore[arg-type]
        query_text="Child safety issue",
        cipher_domain="CHILD_SAFETY",
        category_validated=True,
        actor_role="admin",
    )
    assert child.retrieval_status == "NO_CORPUS_AVAILABLE"
    assert child.has_documented_resolution is False
    assert child.synthesis_status == "DISABLED"

    ws_denied = await svc.retrieve_unified(
        None,  # type: ignore[arg-type]
        query_text="Stalking near bus stop",
        cipher_domain="WOMEN_SAFETY",
        category_validated=True,
        actor_role="citizen",
    )
    assert ws_denied.retrieval_status == "ACCESS_DENIED"


@pytest.mark.asyncio
async def test_combined_investigation_orchestrator_partial_and_blocked() -> None:
    sess = _FakeSession()
    pol_ok = PolicyEnforcementAgent(
        master_service=_FakeMaster(policy=_make_policy("ONLINE_FRAUD", human_review=False)),  # type: ignore[arg-type]
        opa_client=_FakeOPA("ALLOW"),  # type: ignore[arg-type]
    )
    pol_fail = PolicyEnforcementAgent(
        master_service=_FakeMaster(policy=_make_policy("ONLINE_FRAUD")),  # type: ignore[arg-type]
        opa_client=_FakeOPA(fail=True),  # type: ignore[arg-type]
    )

    class _FailingCM(CaseMemoryRetrievalService):
        async def retrieve_similar_cases(self, *args: Any, **kwargs: Any) -> Any:
            raise ConnectionError("Ollama unavailable")

    inv_cm_fail = CombinedInvestigationService(case_memory=_FailingCM(), policy_agent=pol_ok)
    res1 = await inv_cm_fail.investigate(
        session=sess,  # type: ignore[arg-type]
        req=CombinedInvestigationRequest(
            grievance_id="grv-comb-1",
            complaint_text="UPI fraud Rs 5000",
            category_id="ONLINE_FRAUD",
            category_validated=True,
            classification_confidence=0.9,
            actor_role="grievance_officer",
        ),
    )
    assert res1.overall_status == "PARTIAL"
    assert res1.case_memory["retrieval_status"] == "RETRIEVAL_FAILED"
    assert res1.policy.evaluation_status == "APPROVED"
    assert res1.read_only is True

    orch = MasterOrchestrator(classifier=None)
    inv_pol_fail = CombinedInvestigationService(case_memory=CaseMemoryRetrievalService(), policy_agent=pol_fail)
    res2 = await orch.investigate_read_only(
        session=sess,
        investigation_service=inv_pol_fail,
        req=CombinedInvestigationRequest(
            grievance_id="grv-comb-2",
            complaint_text="Child safety issue",
            category_id="CHILD_SAFETY",
            category_validated=True,
            actor_role="admin",
        ),
    )
    assert res2["overall_status"] == "BLOCKED"
    assert res2["case_memory"]["retrieval_status"] == "NO_CORPUS_AVAILABLE"
    assert res2["policy"]["evaluation_status"] == "POLICY_EVALUATION_FAILED"


@pytest.mark.asyncio
async def test_readonly_evaluation_not_denied_and_action_not_evaluated() -> None:
    sess = _FakeSession()
    agent = PolicyEnforcementAgent(
        master_service=_FakeMaster(policy=_make_policy("ONLINE_FRAUD", human_review=True)),  # type: ignore[arg-type]
        opa_client=_FakeOPA("ALLOW"),  # type: ignore[arg-type]
    )
    res = await agent.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(
            grievance_id="grv-ro-1",
            category_id="ONLINE_FRAUD",
            classification_confidence=0.90,
            proposed_action=None,
            actor_role="citizen",
        ),
    )
    assert res.evaluation_status == "APPROVED"
    assert res.coverage is not None and res.coverage.status == "APPROVED"
    assert res.assessment is not None and res.assessment.status == "ASSESSED"
    assert res.action_authorization is not None
    assert res.action_authorization.requested_action is None
    assert res.action_authorization.status == "NOT_EVALUATED"


@pytest.mark.asyncio
async def test_positive_read_case_memory_and_auto_assign_permitted() -> None:
    sess = _FakeSession()
    agent = PolicyEnforcementAgent(
        master_service=_FakeMaster(policy=_make_policy("ONLINE_FRAUD", human_review=False)),  # type: ignore[arg-type]
        opa_client=_FakeOPA("ALLOW"),  # type: ignore[arg-type]
    )
    r_read = await agent.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(
            grievance_id="grv-pos-1",
            category_id="ONLINE_FRAUD",
            classification_confidence=0.92,
            proposed_action="READ_CASE_MEMORY",
            actor_role="citizen",
        ),
    )
    assert r_read.action_authorization is not None
    assert r_read.action_authorization.status == "PERMITTED"

    r_assign = await agent.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(
            grievance_id="grv-pos-2",
            category_id="ONLINE_FRAUD",
            classification_confidence=0.92,
            proposed_action="AUTO_ASSIGN",
            actor_role="grievance_officer",
            has_human_approval=True,
        ),
    )
    assert r_assign.action_authorization is not None
    assert r_assign.action_authorization.status == "PERMITTED"
    assert r_assign.evaluation_status == "APPROVED"


@pytest.mark.asyncio
async def test_pending_subcategory_inherits_restrictions_not_auto_permissions() -> None:
    from app.policy.master import EffectivePolicyResolution

    class _PendingSubMaster(_FakeMaster):
        async def resolve_effective_policy(
            self, session: Any, *, category_code: str, subcategory_code: str | None = None
        ) -> EffectivePolicyResolution:
            primary = _make_policy("ONLINE_FRAUD", human_review=True)
            eff = _make_policy("ONLINE_FRAUD", human_review=True)
            eff.subcategory_code = "CREDIT_CARD_FRAUD"
            eff.allowed_actions = ["REQUEST_HUMAN_REVIEW"]
            eff.prohibited_actions = ["AUTO_ASSIGN", "AUTO_RESOLVE", "AUTO_CLOSE", "AI_REJECT", "AI_DETERMINE_LIABILITY"]
            eff.auto_assign_eligible = False
            eff.approval_status = "PENDING_APPROVAL"
            return EffectivePolicyResolution(
                coverage_status="PENDING_APPROVAL",
                primary_policy=primary,
                subcategory_policy=eff,
                effective_policy=eff,
                inherited_from_primary=True,
            )

    sess = _FakeSession()
    agent = PolicyEnforcementAgent(
        master_service=_PendingSubMaster(),  # type: ignore[arg-type]
        opa_client=_FakeOPA("ALLOW"),  # type: ignore[arg-type]
    )
    ro = await agent.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(
            grievance_id="grv-pend-ro",
            category_id="ONLINE_FRAUD",
            subcategory_id="CREDIT_CARD_FRAUD",
            classification_confidence=0.95,
            proposed_action=None,
            actor_role="citizen",
        ),
    )
    assert ro.coverage is not None and ro.coverage.status == "PENDING_APPROVAL"
    assert ro.coverage.inherited_from_primary is True
    assert ro.action_authorization is not None and ro.action_authorization.status == "NOT_EVALUATED"
    assert ro.evaluation_status == "HUMAN_REVIEW_REQUIRED"

    blocked = await agent.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(
            grievance_id="grv-pend-assign",
            category_id="ONLINE_FRAUD",
            subcategory_id="CREDIT_CARD_FRAUD",
            classification_confidence=0.95,
            proposed_action="AUTO_ASSIGN",
            actor_role="grievance_officer",
            has_human_approval=True,
        ),
    )
    assert blocked.coverage is not None and blocked.coverage.status == "PENDING_APPROVAL"
    assert blocked.action_authorization is not None and blocked.action_authorization.status == "DENIED"


@pytest.mark.asyncio
async def test_identity_hiding_enforces_obligations_without_sensitive_flag() -> None:
    sess = _FakeSession()
    agent = PolicyEnforcementAgent(
        master_service=_FakeMaster(policy=_make_policy("CYBERCRIME", sensitive=False, human_review=True)),  # type: ignore[arg-type]
        opa_client=_FakeOPA("ALLOW"),  # type: ignore[arg-type]
    )
    res = await agent.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(
            grievance_id="grv-idh-1",
            category_id="CYBERCRIME",
            sensitive=False,
            identity_hiding=True,
            classification_confidence=0.90,
            actor_role="grievance_officer",
        ),
    )
    assert res.identity_hiding is True
    assert "REDACT_PROTECTED_IDENTITY" in res.required_obligations
    assert "RESTRICT_IDENTITY_DISCLOSURE" in res.required_obligations
    assert "IDENTITY_HIDING_REQUIRED" in res.reason_codes


def test_router_schemas_do_not_trust_body_actor_role() -> None:
    from app.policy.router import CombinedInvestigateApiRequest, PolicyEvaluateApiRequest

    assert "actor_role" not in PolicyEvaluateApiRequest.model_fields
    assert "actor_id" not in PolicyEvaluateApiRequest.model_fields
    assert "actor_role" not in CombinedInvestigateApiRequest.model_fields
    assert "actor_id" not in CombinedInvestigateApiRequest.model_fields


@pytest.mark.asyncio
async def test_citizen_case_memory_disclosure_denied_and_pii_redacted() -> None:
    from app.case_memory.retrieval import mask_source_record_ids, sanitize_case_excerpt

    svc = CaseMemoryRetrievalService()
    for dom in ("ONLINE_FRAUD", "CYBERCRIME", "WOMEN_SAFETY"):
        res = await svc.retrieve_unified(
            None,  # type: ignore[arg-type]
            query_text="Help me report fraud",
            cipher_domain=dom,
            category_validated=True,
            actor_role="citizen",
        )
        assert res.retrieval_status == "ACCESS_DENIED"
        assert res.matched_cases == []
        assert res.disclosure_tier == "DENIED"

    scrubbed = sanitize_case_excerpt(
        "Email victim@example.com, UPI scammer@okicici, url https://evil.test/pay, phone 9876543210"
    )
    assert "victim@example.com" not in scrubbed
    assert "scammer@okicici" not in scrubbed
    assert "https://evil.test/pay" not in scrubbed
    assert "9876543210" not in scrubbed

    masked = mask_source_record_ids(["orig-rec-12345"], actor_role="grievance_officer")
    assert masked != ["orig-rec-12345"]
    assert masked[0].startswith("ref-")


@pytest.mark.asyncio
async def test_assessment_semantics_assessed_human_review_clarification() -> None:
    sess = _FakeSession()
    agent_ok = PolicyEnforcementAgent(
        master_service=_FakeMaster(policy=_make_policy("ONLINE_FRAUD", sensitive=False, human_review=False)),  # type: ignore[arg-type]
        opa_client=_FakeOPA("ALLOW"),  # type: ignore[arg-type]
    )
    r_assessed = await agent_ok.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(
            grievance_id="grv-sem-1",
            category_id="ONLINE_FRAUD",
            classification_confidence=0.90,
            actor_role="grievance_officer",
        ),
    )
    assert r_assessed.assessment is not None and r_assessed.assessment.status == "ASSESSED"
    assert r_assessed.human_review_required is False

    r_clarify = await agent_ok.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(
            grievance_id="grv-sem-2",
            category_id="ONLINE_FRAUD",
            classification_confidence=0.40,
            actor_role="grievance_officer",
        ),
    )
    assert r_clarify.assessment is not None and r_clarify.assessment.status == "CLARIFICATION_REQUIRED"
    assert "LOW_CLASSIFICATION_CONFIDENCE" in r_clarify.reason_codes

    ws_pol = _make_policy("WOMEN_SAFETY", sensitive=True, human_review=True)
    ws_pol.required_obligations = ["REDACT_PROTECTED_IDENTITY", "RESTRICTED_SPECIALIST_ONLY", "HUMAN_REVIEW_REQUIRED"]
    agent_ws = PolicyEnforcementAgent(
        master_service=_FakeMaster(policy=ws_pol),  # type: ignore[arg-type]
        opa_client=_FakeOPA("ALLOW"),  # type: ignore[arg-type]
    )
    r_hr = await agent_ws.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(
            grievance_id="grv-sem-3",
            category_id="WOMEN_SAFETY",
            classification_confidence=0.95,
            actor_role="restricted_specialist",
        ),
    )
    assert r_hr.assessment is not None and r_hr.assessment.status == "HUMAN_REVIEW_REQUIRED"
    assert r_hr.human_review_required is True


def test_india_policy_reference_library_and_59_subcategory_matrix() -> None:
    import csv
    import hashlib
    import json
    from pathlib import Path
    from app.policy.master import load_source_provenance

    base = Path(__file__).resolve().parents[1] / "docs" / "reference_policies" / "india"
    reg = json.loads((base / "source_register.json").read_text(encoding="utf-8"))
    assert len(reg) >= 16

    downloaded = [r for r in reg if r["download_status"] == "DOWNLOADED"]
    assert len(downloaded) >= 7
    for entry in downloaded:
        p = Path(__file__).resolve().parents[1] / entry["local_path"]
        assert p.exists()
        assert hashlib.sha256(p.read_bytes()).hexdigest() == entry["sha256"]
        txt_p = Path(__file__).resolve().parents[1] / entry["extracted_text_path"]
        assert txt_p.exists() and txt_p.stat().st_size > 100

    valid_source_ids = {r["source_id"] for r in reg}
    with (base / "subcategory_source_matrix.csv").open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 59
    for row in rows:
        assert row["department_code"] == "UNCONFIGURED"
        assert row["sla_calendar_mode"] == "UNCONFIGURED"
        assert row["policy_approval_status"] == "PENDING_APPROVAL"
        assert row["evidence_coverage"] in {"SUPPORTED", "PARTIALLY_SUPPORTED", "NO_AUTHORITATIVE_SOURCE_FOUND", "NOT_APPLICABLE"}
        sids = [s.strip() for s in row["source_ids"].split(";") if s.strip()]
        assert sids and all(sid in valid_source_ids for sid in sids)

    prov = load_source_provenance("ONLINE_FRAUD", "CREDIT_CARD_FRAUD")
    assert "IND-RBI-IOS-2026" in prov["source_ids"]
    assert prov["evidence_coverage"] == "SUPPORTED"


@pytest.mark.asyncio
async def test_confidence_threshold_085_blocks_080_and_permits_090() -> None:
    sess = _FakeSession()
    agent = PolicyEnforcementAgent(
        master_service=_FakeMaster(policy=_make_policy("ONLINE_FRAUD", sensitive=False, human_review=False)),  # type: ignore[arg-type]
        opa_client=_FakeOPA("ALLOW"),  # type: ignore[arg-type]
    )
    low = await agent.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(
            grievance_id="grv-conf-080",
            category_id="ONLINE_FRAUD",
            classification_confidence=0.80,
            actor_role="grievance_officer",
        ),
    )
    assert low.assessment is not None and low.assessment.status == "CLARIFICATION_REQUIRED"
    assert "LOW_CLASSIFICATION_CONFIDENCE" in low.reason_codes

    high = await agent.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(
            grievance_id="grv-conf-090",
            category_id="ONLINE_FRAUD",
            classification_confidence=0.90,
            actor_role="grievance_officer",
        ),
    )
    assert high.assessment is not None and high.assessment.status == "ASSESSED"


@pytest.mark.asyncio
async def test_ai_system_audit_actor_preserves_human_actor() -> None:
    import json

    class _CaptureSession(_FakeSession):
        def __init__(self) -> None:
            super().__init__()
            self.audit_payloads: list[dict[str, Any]] = []

        async def execute(self, stmt: Any, params: dict[str, Any] | None = None) -> Any:
            if params and "payload" in params:
                self.audit_payloads.append(json.loads(params["payload"]))
            return None

    sess = _CaptureSession()
    agent = PolicyEnforcementAgent(
        master_service=_FakeMaster(policy=_make_policy("ONLINE_FRAUD", sensitive=False, human_review=False)),  # type: ignore[arg-type]
        opa_client=_FakeOPA("ALLOW"),  # type: ignore[arg-type]
    )
    await agent.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(
            grievance_id="grv-audit-sys",
            category_id="ONLINE_FRAUD",
            classification_confidence=0.92,
            actor_id="policy-agent",
            actor_role="system",
        ),
    )
    await agent.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(
            grievance_id="grv-audit-hum",
            category_id="ONLINE_FRAUD",
            classification_confidence=0.92,
            actor_id="officer-42",
            actor_role="grievance_officer",
        ),
    )
    assert sess.audit_payloads[0]["audit_actor"] == "AI_SYSTEM"
    assert sess.audit_payloads[1]["audit_actor"] == "grievance_officer:officer-42"


@pytest.mark.asyncio
async def test_hackfusion_csv_category_ids_not_in_cipher_master() -> None:
    sess = _FakeSession()
    agent = PolicyEnforcementAgent(
        master_service=_FakeMaster(valid=False),  # type: ignore[arg-type]
        opa_client=_FakeOPA("ALLOW"),  # type: ignore[arg-type]
    )
    res = await agent.evaluate(
        sess,  # type: ignore[arg-type]
        PolicyEvaluationRequest(
            grievance_id="grv-hf-reject",
            category_id="C001",
            classification_confidence=0.95,
            actor_role="grievance_officer",
        ),
    )
    assert res.evaluation_status == "UNSUPPORTED_CATEGORY"
    assert res.coverage is not None and res.coverage.status == "UNSUPPORTED_CATEGORY"
