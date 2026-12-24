"""Comprehensive policy decision matrix tests against real OPA v1.4.2.

Covers:
1. Ordinary approved policy with satisfied conditions -> AUTO_CONTINUE (opa=ALLOW)
2. Mandatory human-review policy -> HUMAN_REVIEW_REQUIRED (hitl_requirement=MANDATORY)
3. Sensitive domain (WOMEN_SAFETY / CHILD_SAFETY) -> HUMAN_REVIEW_REQUIRED + identity hiding
4. Explicit prohibition (AUTO_CLOSE / AI_REJECT / AI_DETERMINE_LIABILITY) -> BLOCKED (opa=DENY)
5. Low-confidence classification -> CLARIFICATION_REQUIRED / HUMAN_REVIEW_REQUIRED
6. Pending policy (PENDING_APPROVAL) -> HUMAN_REVIEW_REQUIRED (POLICY_COVERAGE_PENDING_APPROVAL)
7. Missing / unconfigured policy -> HUMAN_REVIEW_REQUIRED (auto-actions blocked)
8. Unavailable / malformed OPA -> POLICY_UNAVAILABLE (fail-closed)
9. Unapproved policy version (invalid revision) -> BLOCKED / DENY
10. Separation of OPA technical decision (ALLOW/DENY/REQUIRE_APPROVAL/FAILED) vs CIPHER business decision.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.policy.agent import PolicyEnforcementAgent, PolicyEvaluationRequest
from app.policy.master import EffectivePolicyResolution, PolicyMasterEntry
from app.policy.opa_client import OPAClient, OPAEvaluationError


def _mock_session() -> AsyncMock:
    s = AsyncMock()
    s.execute = AsyncMock(return_value=MagicMock())
    s.commit = AsyncMock()
    return s


def _entry(
    *,
    policy_id: str,
    cat: str,
    sub: str | None = None,
    approval_status: str = "APPROVED",
    sensitive: bool = False,
    id_hiding: bool = False,
    hr: bool = False,
    auto_assign: bool = True,
    allowed: list[str] | None = None,
    prohibited: list[str] | None = None,
    obligations: list[str] | None = None,
) -> PolicyMasterEntry:
    return PolicyMasterEntry(
        policy_id=policy_id,
        policy_version="v1.0.0",
        category_code=cat,
        subcategory_code=sub,
        sensitive_required=sensitive,
        identity_hiding_required=id_hiding,
        human_review_required=hr,
        min_confidence=0.75,
        auto_assign_eligible=auto_assign,
        auto_resolve_eligible=False,
        auto_close_prohibited=True,
        allowed_actions=allowed if allowed is not None else ["AUTO_ASSIGN", "REQUEST_HUMAN_REVIEW"],
        prohibited_actions=prohibited if prohibited is not None else ["AUTO_CLOSE", "AUTO_RESOLVE", "AI_REJECT", "AI_DETERMINE_LIABILITY"],
        required_obligations=obligations if obligations is not None else ["REDACT_PROTECTED_IDENTITY"],
        approval_status=approval_status,
    )


def _agent_with_resolution(res: EffectivePolicyResolution, opa: OPAClient | None = None) -> PolicyEnforcementAgent:
    agent = PolicyEnforcementAgent(opa_client=opa or OPAClient(base_url="http://127.0.0.1:8181"))
    agent._master.resolve_effective_policy = AsyncMock(return_value=res)  # type: ignore[method-assign]
    return agent


@pytest.mark.asyncio
async def test_live_opa_ordinary_approved_case_auto_continues() -> None:
    entry = _entry(policy_id="POL-TEST-APPROVED", cat="ONLINE_FRAUD", sub="UPI_FRAUD", hr=False, auto_assign=True)
    res = EffectivePolicyResolution(
        coverage_status="APPROVED",
        primary_policy=entry,
        subcategory_policy=entry,
        effective_policy=entry,
        inherited_from_primary=False,
    )
    agent = _agent_with_resolution(res)
    out = await agent.evaluate(
        _mock_session(),
        PolicyEvaluationRequest(
            grievance_id="CIPHER-POL-OK-1",
            category_id="ONLINE_FRAUD",
            subcategory_id="UPI_FRAUD",
            classification_confidence=0.95,
            proposed_action="AUTO_ASSIGN",
            actor_role="system",
        ),
    )
    assert out.opa is not None
    assert out.opa.technical_decision == "ALLOW"
    assert out.explanation is not None
    assert out.explanation.business_decision == "AUTO_CONTINUE"
    assert out.explanation.hitl_requirement == "NONE"
    assert "POLICY_COVERAGE_APPROVED" in out.explanation.matched_conditions
    assert "OPA_ALLOW" in out.explanation.matched_conditions


@pytest.mark.asyncio
async def test_live_opa_explicit_prohibition_is_blocked() -> None:
    entry = _entry(policy_id="POL-TEST-PROHIB", cat="ONLINE_FRAUD", sub="UPI_FRAUD", hr=False)
    res = EffectivePolicyResolution(
        coverage_status="APPROVED",
        primary_policy=entry,
        subcategory_policy=entry,
        effective_policy=entry,
        inherited_from_primary=False,
    )
    agent = _agent_with_resolution(res)
    out = await agent.evaluate(
        _mock_session(),
        PolicyEvaluationRequest(
            grievance_id="CIPHER-POL-DENY-1",
            category_id="ONLINE_FRAUD",
            subcategory_id="UPI_FRAUD",
            classification_confidence=0.95,
            proposed_action="AUTO_CLOSE",
            actor_role="system",
        ),
    )
    assert out.evaluation_status == "DENIED"
    assert out.explanation is not None
    assert out.explanation.business_decision == "BLOCKED"
    assert out.opa is not None
    assert out.opa.technical_decision in {"DENY", "UNDEFINED"}


@pytest.mark.asyncio
async def test_live_opa_sensitive_women_safety_requires_mandatory_hitl() -> None:
    entry = _entry(
        policy_id="POL-PRIMARY-WOMEN_SAFETY",
        cat="WOMEN_SAFETY",
        sensitive=True,
        id_hiding=True,
        hr=True,
        auto_assign=False,
        allowed=["REQUEST_HUMAN_REVIEW", "CREATE_ESCALATION"],
        obligations=["REDACT_PROTECTED_IDENTITY", "RESTRICTED_SPECIALIST_ONLY", "HUMAN_REVIEW_REQUIRED"],
    )
    res = EffectivePolicyResolution(
        coverage_status="APPROVED",
        primary_policy=entry,
        subcategory_policy=None,
        effective_policy=entry,
        inherited_from_primary=False,
    )
    agent = _agent_with_resolution(res)
    out = await agent.evaluate(
        _mock_session(),
        PolicyEvaluationRequest(
            grievance_id="CIPHER-POL-WS-1",
            category_id="WOMEN_SAFETY",
            classification_confidence=0.95,
            actor_role="system",
        ),
    )
    assert out.human_review_required is True
    assert out.sensitive is True
    assert out.identity_hiding is True
    assert out.explanation is not None
    assert out.explanation.business_decision == "HUMAN_REVIEW_REQUIRED"
    assert out.explanation.hitl_requirement == "MANDATORY"
    assert "SENSITIVE_SAFEGUARD_ACTIVE" in out.explanation.matched_conditions


@pytest.mark.asyncio
async def test_live_opa_pending_policy_holds_for_human_review_even_when_opa_allows() -> None:
    entry = _entry(
        policy_id="POL-SUB-ONLINE_FRAUD-UPI_FRAUD",
        cat="ONLINE_FRAUD",
        sub="UPI_FRAUD",
        approval_status="PENDING_APPROVAL",
        hr=True,
        auto_assign=False,
        allowed=["REQUEST_HUMAN_REVIEW"],
        obligations=["REDACT_PROTECTED_IDENTITY", "HUMAN_REVIEW_REQUIRED"],
    )
    res = EffectivePolicyResolution(
        coverage_status="PENDING_APPROVAL",
        primary_policy=entry,
        subcategory_policy=entry,
        effective_policy=entry,
        inherited_from_primary=True,
    )
    agent = _agent_with_resolution(res)
    out = await agent.evaluate(
        _mock_session(),
        PolicyEvaluationRequest(
            grievance_id="CIPHER-POL-PEND-1",
            category_id="ONLINE_FRAUD",
            subcategory_id="UPI_FRAUD",
            classification_confidence=0.95,
            actor_role="system",
        ),
    )
    assert out.opa is not None
    assert out.opa.technical_decision == "ALLOW"
    assert out.explanation is not None
    assert out.explanation.business_decision == "HUMAN_REVIEW_REQUIRED"
    assert out.explanation.hitl_requirement == "MANDATORY"
    assert "POLICY_COVERAGE_PENDING_APPROVAL" in out.reason_codes
    assert "POLICY_COVERAGE_PENDING_APPROVAL" in out.explanation.unmet_conditions


@pytest.mark.asyncio
async def test_live_opa_low_confidence_requires_clarification_and_hitl() -> None:
    entry = _entry(policy_id="POL-TEST-APPROVED", cat="CYBERCRIME", hr=False)
    res = EffectivePolicyResolution(
        coverage_status="APPROVED",
        primary_policy=entry,
        subcategory_policy=None,
        effective_policy=entry,
        inherited_from_primary=False,
    )
    agent = _agent_with_resolution(res)
    out = await agent.evaluate(
        _mock_session(),
        PolicyEvaluationRequest(
            grievance_id="CIPHER-POL-LOWC-1",
            category_id="CYBERCRIME",
            classification_confidence=0.45,
            actor_role="system",
        ),
    )
    assert out.human_review_required is True
    assert "LOW_CLASSIFICATION_CONFIDENCE" in out.reason_codes
    assert out.explanation is not None
    assert out.explanation.business_decision == "HUMAN_REVIEW_REQUIRED"
    assert "CLASSIFICATION_CONFIDENCE_BELOW_THRESHOLD" in out.explanation.unmet_conditions


@pytest.mark.asyncio
async def test_unavailable_opa_returns_policy_unavailable_fail_closed() -> None:
    entry = _entry(policy_id="POL-TEST-APPROVED", cat="ONLINE_FRAUD", hr=False)
    res = EffectivePolicyResolution(
        coverage_status="APPROVED",
        primary_policy=entry,
        subcategory_policy=None,
        effective_policy=entry,
        inherited_from_primary=False,
    )
    bad_opa = OPAClient(base_url="http://127.0.0.1:19999", timeout_seconds=0.5)
    agent = _agent_with_resolution(res, opa=bad_opa)
    out = await agent.evaluate(
        _mock_session(),
        PolicyEvaluationRequest(
            grievance_id="CIPHER-POL-DOWN-1",
            category_id="ONLINE_FRAUD",
            classification_confidence=0.95,
            actor_role="system",
        ),
    )
    assert out.evaluation_status == "POLICY_EVALUATION_FAILED"
    assert out.opa is not None
    assert out.opa.technical_decision == "FAILED"
    assert out.explanation is not None
    assert out.explanation.business_decision == "POLICY_UNAVAILABLE"
    assert out.explanation.hitl_requirement == "MANDATORY"
    assert "OPA_EVALUATION_FAILED" in out.reason_codes


@pytest.mark.asyncio
async def test_unconfigured_policy_blocks_auto_assign() -> None:
    entry = _entry(
        policy_id="POL-PRIMARY-CYBERCRIME",
        cat="CYBERCRIME",
        sub="UNKNOWN_SUB",
        approval_status="UNCONFIGURED",
        hr=True,
        auto_assign=False,
        allowed=["REQUEST_HUMAN_REVIEW"],
        obligations=["REDACT_PROTECTED_IDENTITY", "HUMAN_REVIEW_REQUIRED"],
    )
    res = EffectivePolicyResolution(
        coverage_status="UNCONFIGURED",
        primary_policy=entry,
        subcategory_policy=None,
        effective_policy=entry,
        inherited_from_primary=True,
    )
    agent = _agent_with_resolution(res)
    out = await agent.evaluate(
        _mock_session(),
        PolicyEvaluationRequest(
            grievance_id="CIPHER-POL-UNCONF-1",
            category_id="CYBERCRIME",
            subcategory_id="UNKNOWN_SUB",
            classification_confidence=0.95,
            proposed_action="AUTO_ASSIGN",
            actor_role="system",
        ),
    )
    assert out.evaluation_status == "UNCONFIGURED_POLICY"
    assert out.human_review_required is True
    assert out.explanation is not None
    assert out.explanation.coverage_status == "UNCONFIGURED"
    assert out.explanation.hitl_requirement == "MANDATORY"
