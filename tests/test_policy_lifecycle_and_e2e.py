"""Full policy lifecycle, governed review-setting, and E2E AUTO_CONTINUE vs HITL tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.policy.agent import PolicyEnforcementAgent, PolicyEvaluationRequest
from app.policy.master import (
    CategoryPolicyMasterService,
    EXECUTABLE_POLICY_STATES,
    NON_EXECUTABLE_POLICY_STATES,
    POLICY_STATES,
    EffectivePolicyResolution,
    PolicyMasterEntry,
)
from app.policy.opa_client import OPAClient


def _mock_session() -> AsyncMock:
    s = AsyncMock()
    s.execute = AsyncMock(return_value=MagicMock())
    s.commit = AsyncMock()
    return s


def _make_entry(
    *,
    policy_id: str,
    cat: str,
    sub: str | None = None,
    status: str = "APPROVED",
    sensitive: bool = False,
    id_hiding: bool = False,
    hr: bool = False,
    auto_assign: bool = True,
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
        allowed_actions=["AUTO_ASSIGN", "REQUEST_HUMAN_REVIEW"] if status in EXECUTABLE_POLICY_STATES else ["REQUEST_HUMAN_REVIEW"],
        prohibited_actions=["AUTO_CLOSE", "AUTO_RESOLVE", "AI_REJECT", "AI_DETERMINE_LIABILITY"],
        required_obligations=obligations if obligations is not None else ["REDACT_PROTECTED_IDENTITY"],
        approval_status=status,
    )


def test_policy_lifecycle_state_sets_are_explicit_and_disjoint() -> None:
    expected = {"PENDING_APPROVAL", "APPROVED", "ACTIVE", "INACTIVE", "EXPIRED", "REJECTED", "ROLLED_BACK"}
    assert expected.issubset(POLICY_STATES)
    assert EXECUTABLE_POLICY_STATES == {"APPROVED", "ACTIVE"}
    assert EXECUTABLE_POLICY_STATES.isdisjoint(NON_EXECUTABLE_POLICY_STATES)


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_state", ["PENDING_APPROVAL", "EXPIRED", "INACTIVE", "REJECTED", "ROLLED_BACK"])
async def test_non_executable_policy_states_force_mandatory_hitl_and_block_auto_assign(bad_state: str) -> None:
    entry = _make_entry(
        policy_id=f"POL-TEST-{bad_state}",
        cat="ONLINE_FRAUD",
        sub="UPI_FRAUD",
        status=bad_state,
        hr=True,
        auto_assign=False,
        obligations=["REDACT_PROTECTED_IDENTITY", "HUMAN_REVIEW_REQUIRED"],
    )
    res = EffectivePolicyResolution(
        coverage_status=bad_state,
        primary_policy=entry,
        subcategory_policy=entry,
        effective_policy=entry,
        inherited_from_primary=True,
    )
    agent = PolicyEnforcementAgent(opa_client=OPAClient(base_url="http://127.0.0.1:8181"))
    agent._master.resolve_effective_policy = AsyncMock(return_value=res)  # type: ignore[method-assign]

    out = await agent.evaluate(
        _mock_session(),
        PolicyEvaluationRequest(
            grievance_id=f"CIPHER-LC-{bad_state[:6]}",
            category_id="ONLINE_FRAUD",
            subcategory_id="UPI_FRAUD",
            classification_confidence=0.95,
            proposed_action="AUTO_ASSIGN",
            actor_role="system",
        ),
    )
    assert out.evaluation_status == "DENIED"
    assert out.human_review_required is True
    assert out.explanation is not None
    assert out.explanation.coverage_status == bad_state
    assert out.explanation.hitl_requirement == "MANDATORY"
    assert f"POLICY_COVERAGE_{bad_state}" in out.explanation.unmet_conditions


@pytest.mark.asyncio
async def test_active_ordinary_online_fraud_reaches_auto_continue_live_opa() -> None:
    entry = _make_entry(
        policy_id="POL-TEST-ACTIVE-ONLINE-FRAUD",
        cat="ONLINE_FRAUD",
        sub="UPI_FRAUD",
        status="ACTIVE",
        hr=False,
        auto_assign=True,
    )
    res = EffectivePolicyResolution(
        coverage_status="ACTIVE",
        primary_policy=entry,
        subcategory_policy=entry,
        effective_policy=entry,
        inherited_from_primary=False,
    )
    agent = PolicyEnforcementAgent(opa_client=OPAClient(base_url="http://127.0.0.1:8181"))
    agent._master.resolve_effective_policy = AsyncMock(return_value=res)  # type: ignore[method-assign]

    out = await agent.evaluate(
        _mock_session(),
        PolicyEvaluationRequest(
            grievance_id="CIPHER-E2E-AUTO-01",
            category_id="ONLINE_FRAUD",
            subcategory_id="UPI_FRAUD",
            classification_confidence=0.95,
            proposed_action="AUTO_ASSIGN",
            actor_role="system",
        ),
    )
    assert out.opa is not None and out.opa.technical_decision == "ALLOW"
    assert out.explanation is not None
    assert out.explanation.business_decision == "AUTO_CONTINUE"
    assert out.explanation.hitl_requirement == "NONE"
    assert out.human_review_required is False


@pytest.mark.asyncio
async def test_classification_conflict_forces_mandatory_hitl_even_on_active_policy() -> None:
    entry = _make_entry(
        policy_id="POL-TEST-ACTIVE-CYBER",
        cat="CYBERCRIME",
        status="ACTIVE",
        hr=False,
        auto_assign=True,
    )
    res = EffectivePolicyResolution(
        coverage_status="ACTIVE",
        primary_policy=entry,
        subcategory_policy=None,
        effective_policy=entry,
        inherited_from_primary=False,
    )
    agent = PolicyEnforcementAgent(opa_client=OPAClient(base_url="http://127.0.0.1:8181"))
    agent._master.resolve_effective_policy = AsyncMock(return_value=res)  # type: ignore[method-assign]

    out = await agent.evaluate(
        _mock_session(),
        PolicyEvaluationRequest(
            grievance_id="CIPHER-CONFLICT-01",
            category_id="CYBERCRIME",
            classification_confidence=0.95,
            classification_conflict=True,
            actor_role="system",
        ),
    )
    assert out.human_review_required is True
    assert "CLASSIFICATION_CONFLICT" in out.reason_codes
    assert out.explanation is not None
    assert out.explanation.business_decision == "HUMAN_REVIEW_REQUIRED"
    assert "CLASSIFICATION_CONFLICT" in out.explanation.unmet_conditions


@pytest.mark.asyncio
async def test_sensitive_child_safety_always_requires_mandatory_hitl_live_opa() -> None:
    entry = _make_entry(
        policy_id="POL-PRIMARY-CHILD_SAFETY",
        cat="CHILD_SAFETY",
        status="APPROVED",
        sensitive=True,
        id_hiding=True,
        hr=True,
        auto_assign=False,
        obligations=["REDACT_PROTECTED_IDENTITY", "CHILD_PROTECTION_SPECIALIST_ONLY", "HUMAN_REVIEW_REQUIRED"],
    )
    res = EffectivePolicyResolution(
        coverage_status="APPROVED",
        primary_policy=entry,
        subcategory_policy=None,
        effective_policy=entry,
        inherited_from_primary=False,
    )
    agent = PolicyEnforcementAgent(opa_client=OPAClient(base_url="http://127.0.0.1:8181"))
    agent._master.resolve_effective_policy = AsyncMock(return_value=res)  # type: ignore[method-assign]

    out = await agent.evaluate(
        _mock_session(),
        PolicyEvaluationRequest(
            grievance_id="CIPHER-E2E-CS-01",
            category_id="CHILD_SAFETY",
            classification_confidence=0.98,
            actor_role="system",
        ),
    )
    assert out.sensitive is True
    assert out.identity_hiding is True
    assert out.human_review_required is True
    assert out.explanation is not None
    assert out.explanation.business_decision == "HUMAN_REVIEW_REQUIRED"
    assert out.explanation.hitl_requirement == "MANDATORY"


@pytest.mark.asyncio
async def test_governed_review_setting_requires_confirmation_and_blocks_sensitive_domains() -> None:
    svc = CategoryPolicyMasterService()
    mock_session = AsyncMock()

    with pytest.raises(ValueError, match="Explicit confirmation"):
        await svc.update_policy_review_setting(
            mock_session,
            policy_id="POL-PRIMARY-ONLINE_FRAUD",
            human_review_required=False,
            reason="Authorized governance review after audit",
            updated_by="admin:test",
            confirmed=False,
        )

    with pytest.raises(ValueError, match="10 characters"):
        await svc.update_policy_review_setting(
            mock_session,
            policy_id="POL-PRIMARY-ONLINE_FRAUD",
            human_review_required=False,
            reason="too short",
            updated_by="admin:test",
            confirmed=True,
        )

    # Mock DB row for WOMEN_SAFETY primary policy
    row_result = MagicMock()
    row_result.mappings.return_value.first.return_value = {
        "policy_id": "POL-PRIMARY-WOMEN_SAFETY",
        "policy_version": "v1.0.0",
        "category_code": "WOMEN_SAFETY",
        "subcategory_code": None,
        "sensitive_required": True,
        "identity_hiding_required": True,
        "human_review_required": True,
        "approval_status": "APPROVED",
    }
    mock_session.execute = AsyncMock(return_value=row_result)

    with pytest.raises(PermissionError, match="Cannot disable mandatory human review"):
        await svc.update_policy_review_setting(
            mock_session,
            policy_id="POL-PRIMARY-WOMEN_SAFETY",
            human_review_required=False,
            reason="Attempted unsafe override on sensitive domain",
            updated_by="admin:test",
            confirmed=True,
        )
