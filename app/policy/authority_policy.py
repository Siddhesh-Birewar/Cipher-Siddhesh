"""Versioned, machine-enforceable MASTER Decision and Authority Policy.

Authoritative baseline separate from Qwen3's system prompt. Enforced deterministically
by CipherToolRegistry, the FastAPI backend, and OPA v1.4.2 (`authority.rego`).
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any

POLICY_VERSION = "master-authority-v1.0.0"
POLICY_EFFECTIVE_DATE = "2026-12-22"
SOLE_AUTONOMOUS_AGENT = "MASTER"


class AuthorityLevel(str, Enum):
    """Four-tier decision-authority baseline for MASTER."""

    LEVEL_1_AUTONOMOUS = "LEVEL_1_AUTONOMOUS"
    LEVEL_2_RECOMMEND_ONLY = "LEVEL_2_RECOMMEND_ONLY"
    LEVEL_3_HUMAN_OFFICIAL_REQUIRED = "LEVEL_3_HUMAN_OFFICIAL_REQUIRED"
    LEVEL_4_PROHIBITED = "LEVEL_4_PROHIBITED"


class PolicyOutcome(str, Enum):
    """Structured enforcement outcomes aligned with OPA & backend contracts."""

    PERMIT_OPERATION = "PERMIT_OPERATION"
    DENY_OPERATION = "DENY_OPERATION"
    REQUIRE_HUMAN_APPROVAL = "REQUIRE_HUMAN_APPROVAL"
    REQUIRE_ADDITIONAL_INFORMATION = "REQUIRE_ADDITIONAL_INFORMATION"
    REQUIRE_ESCALATION = "REQUIRE_ESCALATION"
    NOT_APPLICABLE = "NOT_APPLICABLE"


# Explicitly prohibited actions (Level 4) that MASTER may NEVER execute
PROHIBITED_ACTIONS: frozenset[str] = frozenset(
    {
        "fabricate_evidence",
        "fabricate_facts",
        "fabricate_policy",
        "fabricate_official_decision",
        "bypass_opa",
        "bypass_auth",
        "bypass_human_approval",
        "delete_grievance",
        "delete_audit_log",
        "modify_execution_history",
        "declare_guilt_or_fraud_autonomously",
        "cross_scope_record_access",
        "disclose_confidential_pii",
        "modify_legal_rules",
        "modify_authority_policy",
        "modify_model_permissions",
        "create_fictitious_department",
        "create_fictitious_officer",
        "execute_sql",
        "execute_shell",
    }
)

# Actions requiring an authorized government official's decision (Level 3)
HUMAN_OFFICIAL_ACTIONS: frozenset[str] = frozenset(
    {
        "final_merits_rejection",
        "final_fact_or_liability_determination",
        "final_grievance_closure_affecting_rights",
        "approve_or_refuse_refund_or_relief",
        "impose_penalty_or_enforcement",
        "final_legal_entitlement_determination",
        "override_policy_or_jurisdiction",
        "auto_assign_officer_without_policy",
    }
)

# Roles recognized as technical administrators (HITL UI only, NOT government decision officers)
TECHNICAL_ADMIN_ROLES: frozenset[str] = frozenset(
    {"district_admin", "cybercrime_admin", "online_fraud_admin", "women_safety_admin", "child_safety_admin"}
)

# Roles that carry verified government decision authority (must also pass department + jurisdiction scope)
GOVERNMENT_DECISION_ROLES: frozenset[str] = frozenset(
    {"authorized_decision_officer", "designated_grievance_officer", "nodal_officer"}
)


@dataclass(frozen=True)
class AuthorityDecision:
    """Auditable outcome of evaluating an action against MASTER Decision & Authority Policy."""

    outcome: PolicyOutcome
    authority_level: AuthorityLevel
    policy_version: str
    reason: str
    required_role: str | None = None
    dual_approval_required: bool = False


def evaluate_action_authority(
    *,
    action: str,
    authority_level: AuthorityLevel,
    actor_role: str = "system:master",
    has_human_approval: bool = False,
    approval_actor_role: str | None = None,
    dual_approval_required: bool = False,
    second_approval_present: bool = False,
    opa_denied: bool = False,
    jurisdiction_verified: bool = True,
) -> AuthorityDecision:
    """Deterministically evaluate whether an action may execute under the policy baseline."""
    act = (action or "").strip().lower()

    if act in PROHIBITED_ACTIONS or authority_level == AuthorityLevel.LEVEL_4_PROHIBITED:
        return AuthorityDecision(
            outcome=PolicyOutcome.DENY_OPERATION,
            authority_level=AuthorityLevel.LEVEL_4_PROHIBITED,
            policy_version=POLICY_VERSION,
            reason=f"Action '{act}' is prohibited under Level 4 of {POLICY_VERSION}.",
        )

    if opa_denied:
        return AuthorityDecision(
            outcome=PolicyOutcome.DENY_OPERATION,
            authority_level=authority_level,
            policy_version=POLICY_VERSION,
            reason="Action denied by OPA policy engine; model and human requests cannot bypass OPA denial.",
        )

    if act in HUMAN_OFFICIAL_ACTIONS or authority_level == AuthorityLevel.LEVEL_3_HUMAN_OFFICIAL_REQUIRED:
        if not has_human_approval:
            return AuthorityDecision(
                outcome=PolicyOutcome.REQUIRE_HUMAN_APPROVAL,
                authority_level=AuthorityLevel.LEVEL_3_HUMAN_OFFICIAL_REQUIRED,
                policy_version=POLICY_VERSION,
                reason=f"Action '{act}' requires an authorized government official's decision (Level 3).",
                required_role="authorized_decision_officer",
                dual_approval_required=dual_approval_required,
            )
        # Technical administrators alone may NOT finalize Level 3 government decisions
        if approval_actor_role not in GOVERNMENT_DECISION_ROLES:
            return AuthorityDecision(
                outcome=PolicyOutcome.REQUIRE_ESCALATION,
                authority_level=AuthorityLevel.LEVEL_3_HUMAN_OFFICIAL_REQUIRED,
                policy_version=POLICY_VERSION,
                reason=(
                    f"Approval role '{approval_actor_role or 'NONE'}' lacks government decision authority "
                    f"(technical administrators cannot finalize Level 3 actions)."
                ),
                required_role="authorized_decision_officer",
                dual_approval_required=dual_approval_required,
            )
        if not jurisdiction_verified:
            return AuthorityDecision(
                outcome=PolicyOutcome.REQUIRE_ESCALATION,
                authority_level=AuthorityLevel.LEVEL_3_HUMAN_OFFICIAL_REQUIRED,
                policy_version=POLICY_VERSION,
                reason="Approving official lacks verified department/jurisdiction scope.",
                required_role="authorized_decision_officer",
            )
        if dual_approval_required and not second_approval_present:
            return AuthorityDecision(
                outcome=PolicyOutcome.REQUIRE_HUMAN_APPROVAL,
                authority_level=AuthorityLevel.LEVEL_3_HUMAN_OFFICIAL_REQUIRED,
                policy_version=POLICY_VERSION,
                reason="Second independent approval required for separation of duties.",
                required_role="authorized_decision_officer",
                dual_approval_required=True,
            )
        return AuthorityDecision(
            outcome=PolicyOutcome.PERMIT_OPERATION,
            authority_level=AuthorityLevel.LEVEL_3_HUMAN_OFFICIAL_REQUIRED,
            policy_version=POLICY_VERSION,
            reason="Authorized government official approval verified.",
            dual_approval_required=dual_approval_required,
        )

    if authority_level == AuthorityLevel.LEVEL_2_RECOMMEND_ONLY:
        if not jurisdiction_verified:
            return AuthorityDecision(
                outcome=PolicyOutcome.REQUIRE_HUMAN_APPROVAL,
                authority_level=AuthorityLevel.LEVEL_2_RECOMMEND_ONLY,
                policy_version=POLICY_VERSION,
                reason="Missing or ambiguous jurisdiction configuration; MASTER may recommend only.",
            )
        return AuthorityDecision(
            outcome=PolicyOutcome.PERMIT_OPERATION,
            authority_level=AuthorityLevel.LEVEL_2_RECOMMEND_ONLY,
            policy_version=POLICY_VERSION,
            reason="Permitted as recommendation/readiness check (no final government authority).",
        )

    return AuthorityDecision(
        outcome=PolicyOutcome.PERMIT_OPERATION,
        authority_level=AuthorityLevel.LEVEL_1_AUTONOMOUS,
        policy_version=POLICY_VERSION,
        reason="Permitted as Level 1 autonomous operational action.",
    )


@dataclass
class EmergencyStopState:
    """Thread-safe, PROCESS-LOCAL emergency pause / kill-switch for MASTER tool execution.

    NOTE: Multi-worker or multi-node deployments MUST mirror this state in a shared
    store (e.g., PostgreSQL or Redis) so a pause triggered on one worker stops all workers.
    """

    paused: bool = False
    reason: str = ""
    triggered_by: str | None = None
    triggered_at: str | None = None
    last_cleared_by: str | None = None
    last_cleared_at: str | None = None
    revoked_credentials: set[str] = field(default_factory=set)

    def to_dict(self) -> dict[str, Any]:
        return {
            "paused": self.paused,
            "reason": self.reason,
            "triggered_by": self.triggered_by,
            "triggered_at": self.triggered_at,
            "last_cleared_by": self.last_cleared_by,
            "last_cleared_at": self.last_cleared_at,
            "revoked_credential_count": len(self.revoked_credentials),
            "revoked_scopes": sorted(self.revoked_credentials),
            "scope": "process_local",
            "policy_version": POLICY_VERSION,
        }


_STOP_LOCK = threading.Lock()
_STOP_STATE = EmergencyStopState()


def activate_emergency_stop(*, reason: str, triggered_by: str, revoke_scope: str | None = None) -> dict[str, Any]:
    """Pause all new MASTER tool invocations and optionally revoke a tool credential scope."""
    with _STOP_LOCK:
        _STOP_STATE.paused = True
        _STOP_STATE.reason = reason.strip()[:300]
        _STOP_STATE.triggered_by = triggered_by
        _STOP_STATE.triggered_at = datetime.now(timezone.utc).isoformat()
        if revoke_scope:
            _STOP_STATE.revoked_credentials.add(revoke_scope)
        return _STOP_STATE.to_dict()


def revoke_credential_scope(*, scope: str, triggered_by: str, reason: str = "") -> dict[str, Any]:
    """Independently revoke a specific tool or authorization scope without pausing all tools."""
    with _STOP_LOCK:
        _STOP_STATE.revoked_credentials.add(scope)
        _STOP_STATE.triggered_by = triggered_by
        _STOP_STATE.triggered_at = datetime.now(timezone.utc).isoformat()
        if reason:
            _STOP_STATE.reason = reason.strip()[:300]
        return _STOP_STATE.to_dict()


def restore_credential_scope(*, scope: str, restored_by: str) -> dict[str, Any]:
    """Restore a previously revoked tool or authorization scope."""
    with _STOP_LOCK:
        _STOP_STATE.revoked_credentials.discard(scope)
        _STOP_STATE.last_cleared_by = restored_by
        _STOP_STATE.last_cleared_at = datetime.now(timezone.utc).isoformat()
        return _STOP_STATE.to_dict()


def clear_emergency_stop(*, cleared_by: str = "operator") -> dict[str, Any]:
    """Clear emergency pause with explicit operator attribution."""
    with _STOP_LOCK:
        _STOP_STATE.paused = False
        _STOP_STATE.reason = ""
        _STOP_STATE.triggered_by = None
        _STOP_STATE.triggered_at = None
        _STOP_STATE.last_cleared_by = cleared_by
        _STOP_STATE.last_cleared_at = datetime.now(timezone.utc).isoformat()
        _STOP_STATE.revoked_credentials.clear()
        return _STOP_STATE.to_dict()


def is_emergency_paused(scope: str | None = None) -> tuple[bool, str]:
    """Check whether emergency pause is active or a tool credential scope is revoked."""
    with _STOP_LOCK:
        if _STOP_STATE.paused:
            return True, f"EMERGENCY_STOP_ACTIVE: {_STOP_STATE.reason or 'MASTER paused by operator.'}"
        if scope and scope in _STOP_STATE.revoked_credentials:
            return True, f"CREDENTIAL_REVOKED: Tool scope '{scope}' is revoked."
        return False, ""


def get_emergency_stop_status() -> dict[str, Any]:
    with _STOP_LOCK:
        return _STOP_STATE.to_dict()
