"""Authoritative CIPHER Policy Enforcement Agent (Python + OPA v1)."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Literal

DEFAULT_POLICY_CONFIDENCE_THRESHOLD = float(os.getenv("CIPHER_POLICY_CONFIDENCE_THRESHOLD", "0.85"))

from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.action_orchestrator.lifecycle import is_transition_valid
from app.case_memory.retrieval import activate_runtime_role
from app.policy.master import (
    ACTIVE_CATEGORY_MASTER_VERSION,
    ACTIVE_POLICY_VERSION,
    CategoryPolicyMasterService,
    load_source_provenance,
)
from app.policy.opa_client import OPAClient, OPAEvaluationError

OPA_BUNDLE_VERSION = "cipher-rego-v1.0.0"

CoverageStatus = Literal[
    "APPROVED",
    "ACTIVE",
    "PENDING_APPROVAL",
    "INACTIVE",
    "EXPIRED",
    "REJECTED",
    "ROLLED_BACK",
    "UNCONFIGURED",
    "DISABLED",
    "REFERENCE_ONLY",
    "UNSUPPORTED_CATEGORY",
]

AssessmentStatus = Literal[
    "ASSESSED",
    "HUMAN_REVIEW_REQUIRED",
    "CLARIFICATION_REQUIRED",
    "POLICY_CONFIGURATION_INCOMPLETE",
    "POLICY_EVALUATION_FAILED",
]

ActionAuthStatus = Literal[
    "PERMITTED",
    "DENIED",
    "REQUIRES_HUMAN_APPROVAL",
    "NOT_EVALUATED",
    "UNCONFIGURED_POLICY",
    "AUTHORIZATION_FAILED",
]

EvaluationStatus = Literal[
    "APPROVED",
    "HUMAN_REVIEW_REQUIRED",
    "DENIED",
    "UNSUPPORTED_CATEGORY",
    "UNCONFIGURED_POLICY",
    "POLICY_EVALUATION_FAILED",
]

ProposedAction = Literal[
    "EVALUATE_ONLY",
    "READ_CASE_MEMORY",
    "AUTO_ASSIGN",
    "AUTO_RESOLVE",
    "AUTO_CLOSE",
    "CREATE_ESCALATION",
    "REQUEST_HUMAN_REVIEW",
    "AI_REJECT",
    "AI_DETERMINE_LIABILITY",
    "HUMAN_CLOSE",
]

_OPA_ACTION_MAP: dict[str, str] = {
    "EVALUATE_ONLY": "READ_CASE",
    "READ_CASE_MEMORY": "SEARCH_HISTORY",
    "AUTO_ASSIGN": "ASSIGN_DEPARTMENT",
    "AUTO_RESOLVE": "RECORD_RESOLUTION",
    "AUTO_CLOSE": "AUTO_CLOSE",
    "CREATE_ESCALATION": "ESCALATE",
    "REQUEST_HUMAN_REVIEW": "ESCALATE",
    "HUMAN_CLOSE": "HUMAN_CLOSE",
    "AI_REJECT": "AI_REJECT",
    "AI_DETERMINE_LIABILITY": "AI_DETERMINE_LIABILITY",
}

AUTHORIZED_PRIVILEGED_ROLES = frozenset(
    {"women_safety_officer", "restricted_specialist", "admin", "investigator", "grievance_officer", "system"}
)
VALID_ROLES = AUTHORIZED_PRIVILEGED_ROLES | frozenset({"citizen"})


class PolicyEvaluationRequest(BaseModel):
    grievance_id: str = Field(min_length=1, max_length=64)
    category_id: str | None = None
    subcategory_id: str | None = None
    classification_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    confidence_present: bool = Field(default=True)
    classification_source: str = "intake"
    classification_conflict: bool = False
    sensitive: bool = False
    identity_hiding: bool = False
    proposed_action: ProposedAction | None = None
    actor_id: str = "system"
    actor_role: str = "system"
    citizen_confirmed: bool = True
    dispute_open: bool = False
    resolution_conditions_met: bool = False
    has_human_approval: bool = False
    current_status: str | None = None
    target_status: str | None = None
    routing_available: bool | None = None
    notifications_ready: bool | None = None
    trace_id: str | None = None


class PolicyCoverageInfo(BaseModel):
    status: CoverageStatus
    category_id: str | None = None
    subcategory_id: str | None = None
    policy_id: str | None = None
    policy_version: str = ACTIVE_POLICY_VERSION
    inherited_from_primary: bool = False
    source_refs: list[str] = Field(default_factory=list)
    evidence_coverage: str | None = None


class PolicyAssessmentInfo(BaseModel):
    status: AssessmentStatus
    sensitive: bool
    identity_hiding: bool
    human_review_required: bool
    required_obligations: list[str]
    reason_codes: list[str]
    rationale: str


class ActionAuthorizationInfo(BaseModel):
    requested_action: str | None = None
    status: ActionAuthStatus
    allowed_actions: list[str]
    blocked_actions: list[str]


class OPAInfo(BaseModel):
    status: str
    technical_decision: str = "UNDEFINED"
    bundle_version: str = OPA_BUNDLE_VERSION


class PolicyDecisionExplanation(BaseModel):
    policy_id: str | None = None
    policy_version: str = ACTIVE_POLICY_VERSION
    approval_status: str = "UNKNOWN"
    coverage_status: str = "UNCONFIGURED"
    matched_conditions: list[str] = Field(default_factory=list)
    unmet_conditions: list[str] = Field(default_factory=list)
    opa_technical_decision: str = "UNDEFINED"
    business_decision: str = "HUMAN_REVIEW_REQUIRED"  # AUTO_CONTINUE | HUMAN_REVIEW_REQUIRED | BLOCKED | POLICY_UNAVAILABLE
    hitl_requirement: str = "MANDATORY"  # MANDATORY | CONDITIONAL | NONE
    reason_codes: list[str] = Field(default_factory=list)
    permitted_actions: list[str] = Field(default_factory=list)
    blocked_actions: list[str] = Field(default_factory=list)
    advisory_evidence: list[dict[str, Any]] = Field(default_factory=list)


class PolicyDecisionResponse(BaseModel):
    decision_id: str
    grievance_id: str
    evaluation_status: EvaluationStatus
    decision: str
    category_id: str | None
    subcategory_id: str | None
    policy_version: str
    opa_bundle_version: str
    category_master_version: str
    sensitive: bool
    identity_hiding: bool
    human_review_required: bool
    allowed_actions: list[str]
    blocked_actions: list[str]
    required_obligations: list[str]
    reason_codes: list[str]
    decision_rationale: str
    evaluation_timestamp: str
    trace_id: str
    coverage: PolicyCoverageInfo | None = None
    assessment: PolicyAssessmentInfo | None = None
    action_authorization: ActionAuthorizationInfo | None = None
    opa: OPAInfo | None = None
    explanation: PolicyDecisionExplanation | None = None


class PolicyEnforcementAgent:
    """Deterministic CIPHER Policy Enforcement Agent backed by Category/Policy Master & OPA."""

    def __init__(
        self,
        *,
        master_service: CategoryPolicyMasterService | None = None,
        opa_client: OPAClient | None = None,
    ) -> None:
        self._master = master_service or CategoryPolicyMasterService()
        self._opa = opa_client or OPAClient()

    async def evaluate(
        self,
        session: AsyncSession,
        req: PolicyEvaluationRequest,
    ) -> PolicyDecisionResponse:
        decision_id = f"pdec-{uuid.uuid4().hex[:12]}"
        trace_id = req.trace_id or f"tr-{uuid.uuid4().hex[:12]}"
        now_iso = datetime.now(timezone.utc).isoformat()
        role = (req.actor_role or "").strip().lower()
        cat = (req.category_id or "").strip().upper() or None

        await activate_runtime_role(session, role)

        requested_action: str | None = (
            None if req.proposed_action in (None, "EVALUATE_ONLY") else str(req.proposed_action)
        )
        is_read_only_eval = requested_action is None

        # 0. Actor role validation
        if role not in VALID_ROLES:
            return await self._persist_and_return(
                session,
                PolicyDecisionResponse(
                    decision_id=decision_id,
                    grievance_id=req.grievance_id,
                    evaluation_status="DENIED",
                    decision="DENIED",
                    category_id=cat,
                    subcategory_id=req.subcategory_id,
                    policy_version=ACTIVE_POLICY_VERSION,
                    opa_bundle_version=OPA_BUNDLE_VERSION,
                    category_master_version=ACTIVE_CATEGORY_MASTER_VERSION,
                    sensitive=req.sensitive,
                    identity_hiding=req.identity_hiding,
                    human_review_required=True,
                    allowed_actions=[],
                    blocked_actions=["AUTO_ASSIGN", "AUTO_RESOLVE", "AUTO_CLOSE", "CREATE_ESCALATION"],
                    required_obligations=["HUMAN_REVIEW_REQUIRED"],
                    reason_codes=["UNAUTHORIZED_ACTOR_ROLE"],
                    decision_rationale=f"Actor role '{req.actor_role}' is not recognized.",
                    evaluation_timestamp=now_iso,
                    trace_id=trace_id,
                    coverage=PolicyCoverageInfo(
                        status="UNCONFIGURED",
                        category_id=cat,
                        subcategory_id=req.subcategory_id,
                    ),
                    assessment=PolicyAssessmentInfo(
                        status="HUMAN_REVIEW_REQUIRED",
                        sensitive=req.sensitive,
                        identity_hiding=req.identity_hiding,
                        human_review_required=True,
                        required_obligations=["HUMAN_REVIEW_REQUIRED"],
                        reason_codes=["UNAUTHORIZED_ACTOR_ROLE"],
                        rationale=f"Actor role '{req.actor_role}' is not recognized.",
                    ),
                    action_authorization=ActionAuthorizationInfo(
                        requested_action=requested_action,
                        status="DENIED" if requested_action else "AUTHORIZATION_FAILED",
                        allowed_actions=[],
                        blocked_actions=["AUTO_ASSIGN", "AUTO_RESOLVE", "AUTO_CLOSE", "CREATE_ESCALATION"],
                    ),
                    opa=OPAInfo(status="SKIPPED"),
                ),
                actor_id=req.actor_id,
                actor_role=req.actor_role,
            )

        # 1. Universal hard prohibitions (no AI rejection, no AI legal liability)
        if requested_action in ("AI_REJECT", "AI_DETERMINE_LIABILITY"):
            return await self._persist_and_return(
                session,
                PolicyDecisionResponse(
                    decision_id=decision_id,
                    grievance_id=req.grievance_id,
                    evaluation_status="DENIED",
                    decision="DENIED",
                    category_id=cat,
                    subcategory_id=req.subcategory_id,
                    policy_version=ACTIVE_POLICY_VERSION,
                    opa_bundle_version=OPA_BUNDLE_VERSION,
                    category_master_version=ACTIVE_CATEGORY_MASTER_VERSION,
                    sensitive=req.sensitive,
                    identity_hiding=req.identity_hiding,
                    human_review_required=True,
                    allowed_actions=["REQUEST_HUMAN_REVIEW"],
                    blocked_actions=["AI_REJECT", "AI_DETERMINE_LIABILITY", "AUTO_CLOSE"],
                    required_obligations=["HUMAN_REVIEW_REQUIRED", "PRESERVE_GRIEVANCE"],
                    reason_codes=["UNIVERSAL_PROHIBITION_AI_REJECTION_OR_LIABILITY"],
                    decision_rationale="AI agents are permanently prohibited from rejecting grievances or determining legal liability.",
                    evaluation_timestamp=now_iso,
                    trace_id=trace_id,
                    coverage=PolicyCoverageInfo(
                        status="APPROVED",
                        category_id=cat,
                        subcategory_id=req.subcategory_id,
                    ),
                    assessment=PolicyAssessmentInfo(
                        status="HUMAN_REVIEW_REQUIRED",
                        sensitive=req.sensitive,
                        identity_hiding=req.identity_hiding,
                        human_review_required=True,
                        required_obligations=["HUMAN_REVIEW_REQUIRED", "PRESERVE_GRIEVANCE"],
                        reason_codes=["UNIVERSAL_PROHIBITION_AI_REJECTION_OR_LIABILITY"],
                        rationale="AI agents are permanently prohibited from rejecting grievances or determining legal liability.",
                    ),
                    action_authorization=ActionAuthorizationInfo(
                        requested_action=requested_action,
                        status="DENIED",
                        allowed_actions=["REQUEST_HUMAN_REVIEW"],
                        blocked_actions=["AI_REJECT", "AI_DETERMINE_LIABILITY", "AUTO_CLOSE"],
                    ),
                    opa=OPAInfo(status="SKIPPED"),
                ),
                actor_id=req.actor_id,
                actor_role=role,
            )

        # 2. Validate category & subcategory against authoritative master
        if not cat:
            return await self._persist_and_return(
                session,
                PolicyDecisionResponse(
                    decision_id=decision_id,
                    grievance_id=req.grievance_id,
                    evaluation_status="UNSUPPORTED_CATEGORY",
                    decision="HUMAN_REVIEW_REQUIRED",
                    category_id=None,
                    subcategory_id=req.subcategory_id,
                    policy_version=ACTIVE_POLICY_VERSION,
                    opa_bundle_version=OPA_BUNDLE_VERSION,
                    category_master_version=ACTIVE_CATEGORY_MASTER_VERSION,
                    sensitive=True,
                    identity_hiding=req.identity_hiding,
                    human_review_required=True,
                    allowed_actions=["REQUEST_HUMAN_REVIEW"],
                    blocked_actions=["AUTO_ASSIGN", "AUTO_RESOLVE", "AUTO_CLOSE"],
                    required_obligations=["HUMAN_REVIEW_REQUIRED", "PRESERVE_GRIEVANCE"],
                    reason_codes=["MISSING_VALIDATED_CATEGORY"],
                    decision_rationale="Category is missing or unvalidated; grievance preserved for human review.",
                    evaluation_timestamp=now_iso,
                    trace_id=trace_id,
                    coverage=PolicyCoverageInfo(
                        status="UNSUPPORTED_CATEGORY",
                        category_id=None,
                        subcategory_id=req.subcategory_id,
                    ),
                    assessment=PolicyAssessmentInfo(
                        status="CLARIFICATION_REQUIRED",
                        sensitive=True,
                        identity_hiding=req.identity_hiding,
                        human_review_required=True,
                        required_obligations=["HUMAN_REVIEW_REQUIRED", "PRESERVE_GRIEVANCE"],
                        reason_codes=["MISSING_VALIDATED_CATEGORY"],
                        rationale="Category is missing or unvalidated; grievance preserved for human review.",
                    ),
                    action_authorization=ActionAuthorizationInfo(
                        requested_action=requested_action,
                        status="NOT_EVALUATED" if is_read_only_eval else "DENIED",
                        allowed_actions=["REQUEST_HUMAN_REVIEW"],
                        blocked_actions=["AUTO_ASSIGN", "AUTO_RESOLVE", "AUTO_CLOSE"],
                    ),
                    opa=OPAInfo(status="SKIPPED"),
                ),
                actor_id=req.actor_id,
                actor_role=role,
            )

        cat_valid, sub_code = await self._master.validate_category(
            session, category_code=cat, subcategory_code=req.subcategory_id
        )
        if not cat_valid:
            return await self._persist_and_return(
                session,
                PolicyDecisionResponse(
                    decision_id=decision_id,
                    grievance_id=req.grievance_id,
                    evaluation_status="UNSUPPORTED_CATEGORY",
                    decision="HUMAN_REVIEW_REQUIRED",
                    category_id=cat,
                    subcategory_id=req.subcategory_id,
                    policy_version=ACTIVE_POLICY_VERSION,
                    opa_bundle_version=OPA_BUNDLE_VERSION,
                    category_master_version=ACTIVE_CATEGORY_MASTER_VERSION,
                    sensitive=req.sensitive,
                    identity_hiding=req.identity_hiding,
                    human_review_required=True,
                    allowed_actions=["REQUEST_HUMAN_REVIEW"],
                    blocked_actions=["AUTO_ASSIGN", "AUTO_RESOLVE", "AUTO_CLOSE"],
                    required_obligations=["HUMAN_REVIEW_REQUIRED", "PRESERVE_GRIEVANCE"],
                    reason_codes=["UNSUPPORTED_OR_INACTIVE_CATEGORY"],
                    decision_rationale=f"Category '{cat}' / subcategory '{req.subcategory_id}' is not active in CIPHER Category Master.",
                    evaluation_timestamp=now_iso,
                    trace_id=trace_id,
                    coverage=PolicyCoverageInfo(
                        status="UNSUPPORTED_CATEGORY",
                        category_id=cat,
                        subcategory_id=req.subcategory_id,
                    ),
                    assessment=PolicyAssessmentInfo(
                        status="HUMAN_REVIEW_REQUIRED",
                        sensitive=req.sensitive,
                        identity_hiding=req.identity_hiding,
                        human_review_required=True,
                        required_obligations=["HUMAN_REVIEW_REQUIRED", "PRESERVE_GRIEVANCE"],
                        reason_codes=["UNSUPPORTED_OR_INACTIVE_CATEGORY"],
                        rationale=f"Category '{cat}' / subcategory '{req.subcategory_id}' is not active in CIPHER Category Master.",
                    ),
                    action_authorization=ActionAuthorizationInfo(
                        requested_action=requested_action,
                        status="NOT_EVALUATED" if is_read_only_eval else "DENIED",
                        allowed_actions=["REQUEST_HUMAN_REVIEW"],
                        blocked_actions=["AUTO_ASSIGN", "AUTO_RESOLVE", "AUTO_CLOSE"],
                    ),
                    opa=OPAInfo(status="SKIPPED"),
                ),
                actor_id=req.actor_id,
                actor_role=role,
            )

        # 3. Resolve effective policy with coverage status and primary-to-subcategory inheritance
        if hasattr(self._master, "resolve_effective_policy"):
            resolution = await self._master.resolve_effective_policy(
                session, category_code=cat, subcategory_code=sub_code
            )
            coverage_status: CoverageStatus = resolution.coverage_status  # type: ignore[assignment]
            policy = resolution.effective_policy
            inherited_from_primary = resolution.inherited_from_primary
        else:
            policy = await self._master.lookup_policy(session, category_code=cat, subcategory_code=sub_code)
            coverage_status = "APPROVED" if policy is not None else "UNCONFIGURED"
            inherited_from_primary = False

        if policy is None:
            return await self._persist_and_return(
                session,
                PolicyDecisionResponse(
                    decision_id=decision_id,
                    grievance_id=req.grievance_id,
                    evaluation_status="UNCONFIGURED_POLICY",
                    decision="HUMAN_REVIEW_REQUIRED",
                    category_id=cat,
                    subcategory_id=sub_code,
                    policy_version=ACTIVE_POLICY_VERSION,
                    opa_bundle_version=OPA_BUNDLE_VERSION,
                    category_master_version=ACTIVE_CATEGORY_MASTER_VERSION,
                    sensitive=req.sensitive,
                    identity_hiding=req.identity_hiding,
                    human_review_required=True,
                    allowed_actions=["REQUEST_HUMAN_REVIEW"],
                    blocked_actions=["AUTO_ASSIGN", "AUTO_RESOLVE", "AUTO_CLOSE"],
                    required_obligations=["HUMAN_REVIEW_REQUIRED"],
                    reason_codes=["UNCONFIGURED_APPROVED_POLICY"],
                    decision_rationale=f"No operational policy found for {cat}/{sub_code}; automatic actions disabled.",
                    evaluation_timestamp=now_iso,
                    trace_id=trace_id,
                    coverage=PolicyCoverageInfo(
                        status=coverage_status,
                        category_id=cat,
                        subcategory_id=sub_code,
                        inherited_from_primary=inherited_from_primary,
                    ),
                    assessment=PolicyAssessmentInfo(
                        status="POLICY_CONFIGURATION_INCOMPLETE",
                        sensitive=req.sensitive,
                        identity_hiding=req.identity_hiding,
                        human_review_required=True,
                        required_obligations=["HUMAN_REVIEW_REQUIRED"],
                        reason_codes=["UNCONFIGURED_APPROVED_POLICY"],
                        rationale=f"No operational policy found for {cat}/{sub_code}; automatic actions disabled.",
                    ),
                    action_authorization=ActionAuthorizationInfo(
                        requested_action=requested_action,
                        status="NOT_EVALUATED" if is_read_only_eval else "UNCONFIGURED_POLICY",
                        allowed_actions=["REQUEST_HUMAN_REVIEW"],
                        blocked_actions=["AUTO_ASSIGN", "AUTO_RESOLVE", "AUTO_CLOSE"],
                    ),
                    opa=OPAInfo(status="SKIPPED"),
                ),
                actor_id=req.actor_id,
                actor_role=role,
            )

        prov = load_source_provenance(cat, sub_code)
        source_refs: list[str] = list(prov.get("source_ids") or [])
        evidence_coverage: str | None = prov.get("evidence_coverage")

        effective_sensitive = bool(req.sensitive) or policy.sensitive_required
        effective_id_hiding = bool(req.identity_hiding) or policy.identity_hiding_required
        effective_min_confidence = max(policy.min_confidence, DEFAULT_POLICY_CONFIDENCE_THRESHOLD)
        conf_present = bool(getattr(req, "confidence_present", True))
        confidence_ok = (
            conf_present
            and isinstance(req.classification_confidence, (int, float))
            and not isinstance(req.classification_confidence, bool)
            and req.classification_confidence >= effective_min_confidence
        )
        obligations = list(dict.fromkeys(policy.required_obligations))
        if effective_id_hiding and "REDACT_PROTECTED_IDENTITY" not in obligations:
            obligations.append("REDACT_PROTECTED_IDENTITY")
        if effective_id_hiding and "RESTRICT_IDENTITY_DISCLOSURE" not in obligations:
            obligations.append("RESTRICT_IDENTITY_DISCLOSURE")

        blocked = list(dict.fromkeys(policy.prohibited_actions))
        if effective_sensitive and "AUTO_CLOSE" not in blocked:
            blocked.append("AUTO_CLOSE")
        allowed = [a for a in policy.allowed_actions if a not in blocked]

        reasons: list[str] = []
        if effective_sensitive:
            reasons.append("SENSITIVE_PROTECTION_ACTIVE")
        if effective_id_hiding:
            reasons.append("IDENTITY_HIDING_REQUIRED")
        if not conf_present:
            reasons.append("CLASSIFICATION_CONFIDENCE_MISSING")
        elif not confidence_ok:
            reasons.append("LOW_CLASSIFICATION_CONFIDENCE")

        if coverage_status != "APPROVED":
            reasons.append(f"POLICY_COVERAGE_{coverage_status}")

        # 4. Critical rule: sensitive grievance can NEVER be auto-closed regardless of confidence
        if requested_action == "AUTO_CLOSE" and (effective_sensitive or policy.auto_close_prohibited):
            reasons.append("SENSITIVE_OR_POLICY_AUTO_CLOSE_PROHIBITED")
            return await self._persist_and_return(
                session,
                PolicyDecisionResponse(
                    decision_id=decision_id,
                    grievance_id=req.grievance_id,
                    evaluation_status="DENIED",
                    decision="DENIED",
                    category_id=cat,
                    subcategory_id=sub_code,
                    policy_version=policy.policy_version,
                    opa_bundle_version=OPA_BUNDLE_VERSION,
                    category_master_version=ACTIVE_CATEGORY_MASTER_VERSION,
                    sensitive=effective_sensitive,
                    identity_hiding=effective_id_hiding,
                    human_review_required=True,
                    allowed_actions=allowed,
                    blocked_actions=blocked,
                    required_obligations=obligations,
                    reason_codes=list(dict.fromkeys(reasons)),
                    decision_rationale="AUTO_CLOSE is prohibited by CIPHER policy and sensitive-case protections.",
                    evaluation_timestamp=now_iso,
                    trace_id=trace_id,
                    coverage=PolicyCoverageInfo(
                        status=coverage_status,
                        category_id=cat,
                        subcategory_id=sub_code,
                        policy_id=policy.policy_id,
                        policy_version=policy.policy_version,
                        inherited_from_primary=inherited_from_primary,
                    ),
                    assessment=PolicyAssessmentInfo(
                        status="HUMAN_REVIEW_REQUIRED",
                        sensitive=effective_sensitive,
                        identity_hiding=effective_id_hiding,
                        human_review_required=True,
                        required_obligations=obligations,
                        reason_codes=list(dict.fromkeys(reasons)),
                        rationale="AUTO_CLOSE is prohibited by CIPHER policy and sensitive-case protections.",
                    ),
                    action_authorization=ActionAuthorizationInfo(
                        requested_action=requested_action,
                        status="DENIED",
                        allowed_actions=allowed,
                        blocked_actions=blocked,
                    ),
                    opa=OPAInfo(status="SKIPPED"),
                ),
                actor_id=req.actor_id,
                actor_role=role,
            )

        # 5. Query OPA deterministic decision point (fail-closed if unavailable/timeout/malformed)
        opa_action = _OPA_ACTION_MAP.get(requested_action or "EVALUATE_ONLY", "READ_CASE")
        actor_caps = (
            ["READ_CASE", "SEARCH_HISTORY", "CREATE_DRAFT", "UPDATE_DRAFT", "SUBMIT_GRIEVANCE"]
            if role == "citizen"
            else ["READ_CASE", "SEARCH_HISTORY", "ASSIGN_DEPARTMENT", "ESCALATE", "HUMAN_CLOSE", "AUTO_CLOSE"]
        )
        is_read_operation = is_read_only_eval or requested_action == "READ_CASE_MEMORY"

        if req.current_status and req.target_status:
            transition_valid = is_transition_valid(req.current_status, req.target_status)
        elif requested_action in ("AUTO_ASSIGN", "AUTO_RESOLVE", "AUTO_CLOSE", "HUMAN_CLOSE"):
            transition_valid = bool(req.citizen_confirmed) and (
                requested_action in allowed or requested_action == "HUMAN_CLOSE"
            )
        else:
            transition_valid = bool(cat_valid)

        policy_coverage_ok = (coverage_status in {"APPROVED", "ACTIVE"}) and (
            str(policy.approval_status or "").strip().upper() in {"APPROVED", "ACTIVE"}
        )
        profile_current = (
            bool(req.citizen_confirmed)
            and (confidence_ok or is_read_operation)
            and bool(cat_valid)
        )
        privacy_ok = (
            (not effective_id_hiding or ("REDACT_PROTECTED_IDENTITY" in obligations))
            and (
                not effective_sensitive
                or is_read_operation
                or policy.human_review_required
                or req.has_human_approval
            )
        )
        routing_ok = (
            bool(req.routing_available)
            if req.routing_available is not None
            else (
                (policy.auto_assign_eligible or (requested_action in allowed))
                and not effective_sensitive
                if requested_action == "AUTO_ASSIGN"
                else bool(cat_valid)
            )
        )
        notifications_ok = (
            bool(req.notifications_ready)
            if req.notifications_ready is not None
            else (bool(req.citizen_confirmed) or is_read_operation)
        ) and (not effective_id_hiding or ("REDACT_PROTECTED_IDENTITY" in obligations))

        if not transition_valid:
            reasons.append("INVALID_STATE_TRANSITION")
        if not privacy_ok:
            reasons.append("PRIVACY_CHECK_FAILED")
        if not routing_ok:
            reasons.append("ROUTING_UNAVAILABLE_OR_INELIGIBLE")
        if not notifications_ok:
            reasons.append("NOTIFICATION_CHECK_FAILED")

        derived_checks_ok = (
            transition_valid
            and policy_coverage_ok
            and profile_current
            and privacy_ok
            and routing_ok
            and notifications_ok
        )

        opa_input = {
            "policy_revision": "approved-r1",
            "action": opa_action,
            "principal": {
                "id": req.actor_id,
                "kind": "HUMAN" if role in {"admin", "grievance_officer", "women_safety_officer", "restricted_specialist", "investigator"} else "AI",
                "tenant_id": "cipher-prod",
                "capabilities": actor_caps,
            },
            "resource": {"tenant_id": "cipher-prod", "grievance_id": req.grievance_id},
            "case": {
                "sensitive": effective_sensitive,
                "identity_hiding": effective_id_hiding,
                "auto_resolution_eligible": policy.auto_resolve_eligible,
                "classification_confident": confidence_ok,
                "resolution_conditions_met": req.resolution_conditions_met,
                "dispute_open": req.dispute_open,
                "citizen_confirmed": req.citizen_confirmed,
                "approved_category": bool(cat_valid),
            },
            "profile": {
                "fresh": profile_current,
                "missing_facts": [] if confidence_ok else ["classification_confidence"],
                "blocked_actions": blocked,
            },
            "checks": {
                "resource_authorized": (role != "citizen") or is_read_operation,
                "transition_valid": transition_valid,
                "action_scope_valid": is_read_operation or (requested_action in allowed),
                "required_facts_present": confidence_ok or is_read_operation,
                "policy_coverage_ok": True,
                "profile_current": profile_current,
                "privacy_ok": privacy_ok,
                "routing_ok": routing_ok,
                "notifications_ok": notifications_ok,
                "approval_required": False if is_read_operation else policy.human_review_required,
                "has_valid_approval": req.has_human_approval,
                "approval_valid": req.has_human_approval,
            },
        }

        try:
            opa_res = await self._opa.evaluate_runtime_decision(opa_input)
        except OPAEvaluationError as exc:
            reasons.append("OPA_EVALUATION_FAILED")
            return await self._persist_and_return(
                session,
                PolicyDecisionResponse(
                    decision_id=decision_id,
                    grievance_id=req.grievance_id,
                    evaluation_status="POLICY_EVALUATION_FAILED",
                    decision="HUMAN_REVIEW_REQUIRED",
                    category_id=cat,
                    subcategory_id=sub_code,
                    policy_version=policy.policy_version,
                    opa_bundle_version=OPA_BUNDLE_VERSION,
                    category_master_version=ACTIVE_CATEGORY_MASTER_VERSION,
                    sensitive=effective_sensitive,
                    identity_hiding=effective_id_hiding,
                    human_review_required=True,
                    allowed_actions=["REQUEST_HUMAN_REVIEW"],
                    blocked_actions=list(dict.fromkeys(blocked + ["AUTO_ASSIGN", "AUTO_RESOLVE", "AUTO_CLOSE"])),
                    required_obligations=list(dict.fromkeys(obligations + ["HUMAN_REVIEW_REQUIRED"])),
                    reason_codes=list(dict.fromkeys(reasons)),
                    decision_rationale=f"OPA evaluation failed ({exc}); fail-closed to human review.",
                    evaluation_timestamp=now_iso,
                    trace_id=trace_id,
                    coverage=PolicyCoverageInfo(
                        status=coverage_status,
                        category_id=cat,
                        subcategory_id=sub_code,
                        policy_id=policy.policy_id,
                        policy_version=policy.policy_version,
                        inherited_from_primary=inherited_from_primary,
                    ),
                    assessment=PolicyAssessmentInfo(
                        status="POLICY_EVALUATION_FAILED",
                        sensitive=effective_sensitive,
                        identity_hiding=effective_id_hiding,
                        human_review_required=True,
                        required_obligations=list(dict.fromkeys(obligations + ["HUMAN_REVIEW_REQUIRED"])),
                        reason_codes=list(dict.fromkeys(reasons)),
                        rationale=f"OPA evaluation failed ({exc}); fail-closed to human review.",
                    ),
                    action_authorization=ActionAuthorizationInfo(
                        requested_action=requested_action,
                        status="NOT_EVALUATED" if is_read_only_eval else "AUTHORIZATION_FAILED",
                        allowed_actions=["REQUEST_HUMAN_REVIEW"],
                        blocked_actions=list(dict.fromkeys(blocked + ["AUTO_ASSIGN", "AUTO_RESOLVE", "AUTO_CLOSE"])),
                    ),
                    opa=OPAInfo(status="FAILED", technical_decision="FAILED"),
                    explanation=PolicyDecisionExplanation(
                        policy_id=policy.policy_id,
                        policy_version=policy.policy_version,
                        approval_status=policy.approval_status,
                        coverage_status=coverage_status,
                        matched_conditions=[],
                        unmet_conditions=["OPA_RUNTIME_AVAILABLE"],
                        opa_technical_decision="FAILED",
                        business_decision="POLICY_UNAVAILABLE",
                        hitl_requirement="MANDATORY",
                        reason_codes=list(dict.fromkeys(reasons)),
                        permitted_actions=["REQUEST_HUMAN_REVIEW"],
                        blocked_actions=list(dict.fromkeys(blocked + ["AUTO_ASSIGN", "AUTO_RESOLVE", "AUTO_CLOSE"])),
                    ),
                ),
                actor_id=req.actor_id,
                actor_role=role,
            )

        opa_outcome = str(opa_res.get("status") or opa_res.get("outcome") or "DENY").upper()
        opa_reasons = [str(r) for r in (opa_res.get("reasons") or [])]
        reasons.extend(opa_reasons)

        genuine_human_review = (
            effective_sensitive
            or effective_id_hiding
            or bool(policy.human_review_required)
            or bool(req.classification_conflict)
            or ("HUMAN_REVIEW_REQUIRED" in obligations)
            or (coverage_status not in {"APPROVED", "ACTIVE"})
            or (not derived_checks_ok)
        )
        if req.classification_conflict and "CLASSIFICATION_CONFLICT" not in reasons:
            reasons.append("CLASSIFICATION_CONFLICT")

        if is_read_only_eval:
            action_auth_status: ActionAuthStatus = "NOT_EVALUATED"
            if not confidence_ok:
                assess_status: AssessmentStatus = "CLARIFICATION_REQUIRED"
                human_review = True
                eval_status: EvaluationStatus = "HUMAN_REVIEW_REQUIRED"
            elif genuine_human_review:
                assess_status = "HUMAN_REVIEW_REQUIRED"
                human_review = True
                eval_status = "HUMAN_REVIEW_REQUIRED"
            else:
                assess_status = "ASSESSED"
                human_review = False
                eval_status = "APPROVED"
            decision_label = assess_status
        else:
            assert requested_action is not None
            if coverage_status not in {"APPROVED", "ACTIVE"} and requested_action in ("AUTO_ASSIGN", "AUTO_RESOLVE", "AUTO_CLOSE"):
                action_auth_status = "UNCONFIGURED_POLICY" if coverage_status in ("UNCONFIGURED", "DISABLED") else "DENIED"
                reasons.append(f"COVERAGE_{coverage_status}_BLOCKS_{requested_action}")
            elif requested_action not in ("READ_CASE_MEMORY", "REQUEST_HUMAN_REVIEW") and requested_action not in allowed:
                action_auth_status = "DENIED"
                reasons.append(f"ACTION_NOT_PERMITTED:{requested_action}")
            elif opa_outcome == "ALLOW":
                action_auth_status = "PERMITTED"
            elif opa_outcome == "REQUIRE_APPROVAL":
                action_auth_status = "REQUIRES_HUMAN_APPROVAL"
            else:
                action_auth_status = "DENIED"

            if not confidence_ok:
                assess_status = "CLARIFICATION_REQUIRED"
                human_review = True
            elif genuine_human_review or action_auth_status in ("REQUIRES_HUMAN_APPROVAL", "DENIED"):
                assess_status = "HUMAN_REVIEW_REQUIRED"
                human_review = True
            else:
                assess_status = "ASSESSED"
                human_review = False

            if action_auth_status == "DENIED":
                eval_status = "DENIED"
                decision_label = "DENIED"
            elif action_auth_status == "UNCONFIGURED_POLICY":
                eval_status = "UNCONFIGURED_POLICY"
                decision_label = "HUMAN_REVIEW_REQUIRED"
            elif human_review or action_auth_status == "REQUIRES_HUMAN_APPROVAL":
                eval_status = "HUMAN_REVIEW_REQUIRED"
                decision_label = "HUMAN_REVIEW_REQUIRED"
            else:
                eval_status = "APPROVED"
                decision_label = "APPROVED"

        rationale = (
            f"Policy {policy.policy_id} (coverage={coverage_status}, assessment={assess_status}, "
            f"action={requested_action or 'NONE'}:{action_auth_status}, opa={opa_outcome}) for {cat}/{sub_code or 'PRIMARY'}."
        )
        dedup_reasons = list(dict.fromkeys(reasons))

        matched_conditions: list[str] = []
        unmet_conditions: list[str] = []
        if coverage_status in {"APPROVED", "ACTIVE"}:
            matched_conditions.append("POLICY_COVERAGE_APPROVED")
        else:
            unmet_conditions.append(f"POLICY_COVERAGE_{coverage_status}")
        if req.classification_conflict:
            unmet_conditions.append("CLASSIFICATION_CONFLICT")
        if confidence_ok:
            matched_conditions.append("CLASSIFICATION_CONFIDENCE_SATISFIED")
        else:
            unmet_conditions.append("CLASSIFICATION_CONFIDENCE_BELOW_THRESHOLD")
        if opa_outcome == "ALLOW":
            matched_conditions.append("OPA_ALLOW")
        else:
            unmet_conditions.append(f"OPA_{opa_outcome}")
        if effective_sensitive:
            matched_conditions.append("SENSITIVE_SAFEGUARD_ACTIVE")
        if effective_id_hiding:
            matched_conditions.append("IDENTITY_HIDING_REQUIRED")
        if "HUMAN_REVIEW_REQUIRED" in obligations:
            unmet_conditions.append("MANDATORY_HUMAN_REVIEW_OBLIGATION")

        if eval_status == "DENIED":
            business_decision = "BLOCKED"
        elif eval_status == "UNCONFIGURED_POLICY":
            business_decision = "POLICY_UNAVAILABLE" if opa_outcome in {"UNDEFINED", "FAILED"} else "HUMAN_REVIEW_REQUIRED"
        elif human_review or eval_status == "HUMAN_REVIEW_REQUIRED":
            business_decision = "HUMAN_REVIEW_REQUIRED"
        else:
            business_decision = "AUTO_CONTINUE"

        if effective_sensitive or effective_id_hiding or bool(policy.human_review_required) or ("HUMAN_REVIEW_REQUIRED" in obligations) or (coverage_status not in {"APPROVED", "ACTIVE"}):
            hitl_requirement = "MANDATORY"
        elif human_review:
            hitl_requirement = "CONDITIONAL"
        else:
            hitl_requirement = "NONE"

        return await self._persist_and_return(
            session,
            PolicyDecisionResponse(
                decision_id=decision_id,
                grievance_id=req.grievance_id,
                evaluation_status=eval_status,
                decision=decision_label,
                category_id=cat,
                subcategory_id=sub_code,
                policy_version=policy.policy_version,
                opa_bundle_version=OPA_BUNDLE_VERSION,
                category_master_version=ACTIVE_CATEGORY_MASTER_VERSION,
                sensitive=effective_sensitive,
                identity_hiding=effective_id_hiding,
                human_review_required=human_review,
                allowed_actions=allowed,
                blocked_actions=blocked,
                required_obligations=obligations,
                reason_codes=dedup_reasons,
                decision_rationale=rationale,
                evaluation_timestamp=now_iso,
                trace_id=trace_id,
                coverage=PolicyCoverageInfo(
                    status=coverage_status,
                    category_id=cat,
                    subcategory_id=sub_code,
                    policy_id=policy.policy_id,
                    policy_version=policy.policy_version,
                    inherited_from_primary=inherited_from_primary,
                    source_refs=source_refs,
                    evidence_coverage=evidence_coverage,
                ),
                assessment=PolicyAssessmentInfo(
                    status=assess_status,
                    sensitive=effective_sensitive,
                    identity_hiding=effective_id_hiding,
                    human_review_required=human_review,
                    required_obligations=obligations,
                    reason_codes=dedup_reasons,
                    rationale=rationale,
                ),
                action_authorization=ActionAuthorizationInfo(
                    requested_action=requested_action,
                    status=action_auth_status,
                    allowed_actions=allowed,
                    blocked_actions=blocked,
                ),
                opa=OPAInfo(status="SUCCESS", technical_decision=opa_outcome),
                explanation=PolicyDecisionExplanation(
                    policy_id=policy.policy_id,
                    policy_version=policy.policy_version,
                    approval_status=policy.approval_status,
                    coverage_status=coverage_status,
                    matched_conditions=matched_conditions,
                    unmet_conditions=unmet_conditions,
                    opa_technical_decision=opa_outcome,
                    business_decision=business_decision,
                    hitl_requirement=hitl_requirement,
                    reason_codes=dedup_reasons,
                    permitted_actions=allowed,
                    blocked_actions=blocked,
                ),
            ),
            actor_id=req.actor_id,
            actor_role=role,
        )

    async def _persist_and_return(
        self,
        session: AsyncSession,
        resp: PolicyDecisionResponse,
        *,
        actor_id: str,
        actor_role: str,
    ) -> PolicyDecisionResponse:
        """Persist immutable policy_decisions and audit_events records."""
        if resp.explanation is None:
            opa_tech = resp.opa.technical_decision if resp.opa else "UNDEFINED"
            if resp.evaluation_status == "DENIED":
                biz_dec = "BLOCKED"
            elif resp.evaluation_status in {"POLICY_EVALUATION_FAILED"}:
                biz_dec = "POLICY_UNAVAILABLE"
            elif resp.human_review_required or resp.evaluation_status in {"HUMAN_REVIEW_REQUIRED", "UNCONFIGURED_POLICY"}:
                biz_dec = "HUMAN_REVIEW_REQUIRED"
            else:
                biz_dec = "AUTO_CONTINUE"
            hitl_req = "MANDATORY" if (resp.sensitive or resp.identity_hiding or resp.evaluation_status == "DENIED" or resp.human_review_required) else "NONE"
            resp.explanation = PolicyDecisionExplanation(
                policy_id=resp.coverage.policy_id if resp.coverage else None,
                policy_version=resp.policy_version,
                approval_status=resp.coverage.status if resp.coverage else "UNKNOWN",
                coverage_status=resp.coverage.status if resp.coverage else "UNCONFIGURED",
                matched_conditions=[],
                unmet_conditions=list(resp.reason_codes),
                opa_technical_decision=opa_tech,
                business_decision=biz_dec,
                hitl_requirement=hitl_req,
                reason_codes=list(resp.reason_codes),
                permitted_actions=list(resp.allowed_actions),
                blocked_actions=list(resp.blocked_actions),
            )
        await session.execute(
            text(
                """
                INSERT INTO public.policy_decisions (
                    decision_id, grievance_id, trace_id, decision, policy_version,
                    category_master_version, sensitive, identity_hiding,
                    human_review_required, allowed_actions_json, blocked_actions_json,
                    required_obligations_json, reason_codes_json, decision_rationale,
                    actor_id, actor_role
                ) VALUES (
                    :did, :gid, :tid, :dec, :pver,
                    :cver, :sens, :idh,
                    :hr, CAST(:allowed AS jsonb), CAST(:blocked AS jsonb),
                    CAST(:oblig AS jsonb), CAST(:reasons AS jsonb), :rat,
                    :aid, :arole
                )
                """
            ),
            {
                "did": resp.decision_id,
                "gid": resp.grievance_id,
                "tid": resp.trace_id,
                "dec": resp.evaluation_status,
                "pver": resp.policy_version,
                "cver": resp.category_master_version,
                "sens": resp.sensitive,
                "idh": resp.identity_hiding,
                "hr": resp.human_review_required,
                "allowed": json.dumps(resp.allowed_actions),
                "blocked": json.dumps(resp.blocked_actions),
                "oblig": json.dumps(resp.required_obligations),
                "reasons": json.dumps(resp.reason_codes),
                "rat": resp.decision_rationale,
                "aid": actor_id,
                "arole": actor_role,
            },
        )
        await session.execute(
            text(
                """
                INSERT INTO public.audit_events (
                    event_type, grievance_id, actor_ref, details_json, created_at
                ) VALUES (
                    'POLICY_EVALUATION', :gid, :actor, :payload, NOW()
                )
                """
            ),
            {
                "actor": f"{actor_role}:{actor_id}"[:128],
                "gid": resp.grievance_id[:64],
                "payload": json.dumps(
                    {
                        "audit_actor": "AI_SYSTEM" if actor_role == "system" else f"{actor_role}:{actor_id}",
                        "model": f"opa-v1/{resp.opa_bundle_version}",
                        "decision_id": resp.decision_id,
                        "trace_id": resp.trace_id,
                        "timestamp": resp.evaluation_timestamp,
                        "evaluation_status": resp.evaluation_status,
                        "category_id": resp.category_id,
                        "policy_version": resp.policy_version,
                        "opa_bundle_version": resp.opa_bundle_version,
                        "reason_codes": resp.reason_codes,
                        "reasoning": resp.decision_rationale,
                        "opa_technical_decision": resp.opa.technical_decision if resp.opa else None,
                        "explanation": resp.explanation.model_dump(mode="json") if resp.explanation else None,
                        "source_refs": resp.coverage.source_refs if resp.coverage else [],
                    }
                ),
            },
        )
        await session.commit()
        return resp
