"""Governed registry of the 11 real CIPHER tools invoked by MASTER.

Enforces allowlists, argument validation, preconditions, dependency ordering,
concurrency safety, OPA enforcement gates, HITL gates, retries, and idempotency.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from app.policy.authority_policy import (
    AuthorityLevel,
    POLICY_VERSION,
    PolicyOutcome,
    evaluate_action_authority,
    is_emergency_paused,
)

SideEffectClass = Literal["READ_ONLY", "STATE_CHANGE_IDEMPOTENT", "EXTERNAL_SIDE_EFFECT"]


@dataclass(frozen=True)
class ToolSpec:
    """Contract for a single CIPHER tool callable by MASTER."""

    name: str
    stage: str
    description: str
    parameters_schema: dict[str, Any]
    required_preconditions: tuple[str, ...] = ()
    dependencies: tuple[str, ...] = ()
    side_effect_class: SideEffectClass = "READ_ONLY"
    authority_level: AuthorityLevel = AuthorityLevel.LEVEL_1_AUTONOMOUS
    risk_category: str = "LOW"
    data_sensitivity: str = "INTERNAL"
    reversible: bool = True
    dual_approval_required: bool = False
    concurrency_safe: bool = True
    requires_opa_gate: bool = False
    requires_hitl_gate: bool = False
    timeout_seconds: float = 30.0
    retryable: bool = True
    max_retries: int = 1
    idempotency_required: bool = False
    authorization_scope: str = "system:master"
    blocked_if_opa_denied: bool = False

    def to_ollama_tool(self) -> dict[str, Any]:
        """Convert to Ollama `/api/chat` tool schema format."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters_schema,
            },
        }


@dataclass(frozen=True)
class ValidationOutcome:
    """Result of validating a model-proposed tool call against runtime guardrails."""

    allowed: bool
    status: str  # ALLOWED | BLOCKED | INVALID_SCHEMA | MISSING_DEPENDENCY | UNKNOWN_TOOL
    reason: str
    spec: ToolSpec | None = None
    sanitized_arguments: dict[str, Any] = field(default_factory=dict)


def build_default_cipher_tool_registry() -> dict[str, ToolSpec]:
    """Build the canonical allowlist of the 11 real CIPHER processing tools."""
    specs = (
        ToolSpec(
            name="citizen_intake",
            stage="citizen_intake",
            description="Validate or inspect structured citizen intake fields and draft state.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "grievance_id": {"type": "string"},
                },
                "required": ["grievance_id"],
            },
            required_preconditions=("grievance_id",),
            concurrency_safe=False,
            retryable=False,
            max_retries=0,
        ),
        ToolSpec(
            name="evidence_storage",
            stage="evidence",
            description="Inspect, validate, and hash attached evidence files in private storage. Skip if no evidence files are attached.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "grievance_id": {"type": "string"},
                },
                "required": ["grievance_id"],
            },
            required_preconditions=("grievance_id", "evidence_references"),
            concurrency_safe=True,
            timeout_seconds=20.0,
        ),
        ToolSpec(
            name="language_processing",
            stage="language",
            description="Detect and normalize complaint language (English, Hindi, Marathi) preserving meaning.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "grievance_id": {"type": "string"},
                    "text": {"type": "string"},
                },
                "required": ["grievance_id"],
            },
            required_preconditions=("grievance_id", "narrative"),
            concurrency_safe=True,
            timeout_seconds=15.0,
        ),
        ToolSpec(
            name="classification",
            stage="classification",
            description="Classify grievance into the 4 CIPHER domains (CYBERCRIME, ONLINE_FRAUD, WOMEN_SAFETY, CHILD_SAFETY) with abstention safety.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "grievance_id": {"type": "string"},
                    "domain_hint": {"type": "string"},
                },
                "required": ["grievance_id"],
            },
            required_preconditions=("grievance_id", "narrative"),
            concurrency_safe=False,
            timeout_seconds=20.0,
        ),
        ToolSpec(
            name="case_memory",
            stage="case_memory",
            description="Retrieve read-only historical precedent complaints from local SQLite BGE-M3 index. Skip for CHILD_SAFETY (no corpus available).",
            parameters_schema={
                "type": "object",
                "properties": {
                    "grievance_id": {"type": "string"},
                    "domain": {"type": "string"},
                    "top_k": {"type": "integer", "minimum": 1, "maximum": 10},
                },
                "required": ["grievance_id", "domain"],
            },
            required_preconditions=("grievance_id", "domain"),
            dependencies=("classification",),
            concurrency_safe=True,
            timeout_seconds=60.0,
        ),
        ToolSpec(
            name="duplicate_detection",
            stage="duplicate_detection",
            description="Analyze similarity against existing live grievances and group duplicate incidents. Safe to run in parallel with case_memory after classification.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "grievance_id": {"type": "string"},
                    "domain": {"type": "string"},
                },
                "required": ["grievance_id"],
            },
            required_preconditions=("grievance_id", "narrative"),
            dependencies=("classification",),
            side_effect_class="STATE_CHANGE_IDEMPOTENT",
            concurrency_safe=True,
            timeout_seconds=45.0,
            idempotency_required=True,
        ),
        ToolSpec(
            name="policy_opa",
            stage="policy_enforcement",
            description="Evaluate deterministic OPA v1.4.2 policy safeguards, obligations, and allowed/blocked actions. Mandatory non-bypassable gate before routing or assignment.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "grievance_id": {"type": "string"},
                    "domain": {"type": "string"},
                    "requested_action": {"type": "string"},
                },
                "required": ["grievance_id", "domain"],
            },
            required_preconditions=("grievance_id", "domain"),
            dependencies=("classification",),
            concurrency_safe=False,
            timeout_seconds=10.0,
            retryable=True,
            max_retries=1,
        ),
        ToolSpec(
            name="predictive_intelligence",
            stage="predictive_intelligence",
            description="Evaluate SLA risk and honest resolution outlook (returns SLA_UNCONFIGURED when no SLA config exists).",
            parameters_schema={
                "type": "object",
                "properties": {
                    "grievance_id": {"type": "string"},
                },
                "required": ["grievance_id"],
            },
            required_preconditions=("grievance_id",),
            dependencies=("classification",),
            concurrency_safe=True,
            timeout_seconds=15.0,
        ),
        ToolSpec(
            name="department_routing",
            stage="department_routing",
            description="Check governed department eligibility in cipher_departments. Requires OPA evaluation first and cannot bypass OPA denials.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "grievance_id": {"type": "string"},
                    "domain": {"type": "string"},
                },
                "required": ["grievance_id", "domain"],
            },
            required_preconditions=("grievance_id", "domain"),
            dependencies=("classification", "policy_opa"),
            requires_opa_gate=True,
            blocked_if_opa_denied=True,
            concurrency_safe=False,
            timeout_seconds=10.0,
            retryable=False,
        ),
        ToolSpec(
            name="officer_assignment",
            stage="assignment_check",
            description="Check officer assignment readiness or request human administrator assignment. Cannot auto-assign without approval.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "grievance_id": {"type": "string"},
                    "domain": {"type": "string"},
                },
                "required": ["grievance_id", "domain"],
            },
            required_preconditions=("grievance_id", "domain"),
            dependencies=("department_routing", "policy_opa"),
            side_effect_class="STATE_CHANGE_IDEMPOTENT",
            requires_opa_gate=True,
            requires_hitl_gate=True,
            blocked_if_opa_denied=True,
            concurrency_safe=False,
            timeout_seconds=10.0,
            retryable=False,
            idempotency_required=True,
        ),
        ToolSpec(
            name="notification_dispatch",
            stage="notifications",
            description="Queue safe status notification (no real external messages in local/test mode). Skip when no status change warrants notification.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "grievance_id": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["grievance_id"],
            },
            required_preconditions=("grievance_id",),
            dependencies=("policy_opa",),
            side_effect_class="EXTERNAL_SIDE_EFFECT",
            requires_opa_gate=True,
            blocked_if_opa_denied=True,
            concurrency_safe=False,
            timeout_seconds=10.0,
            retryable=False,
            idempotency_required=True,
        ),
    )
    return {s.name: s for s in specs}


class CipherToolRegistry:
    """Validated tool allowlist and guardrail checker for MASTER."""

    def __init__(self, tools: dict[str, ToolSpec] | None = None) -> None:
        self._tools = dict(tools) if tools is not None else build_default_cipher_tool_registry()

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def all_specs(self) -> list[ToolSpec]:
        return list(self._tools.values())

    def to_ollama_tools(self) -> list[dict[str, Any]]:
        return [spec.to_ollama_tool() for spec in self._tools.values()]

    def validate_call(
        self,
        *,
        tool_name: str,
        arguments: dict[str, Any] | None,
        context: dict[str, Any],
        completed_tools: set[str],
        opa_state: dict[str, Any] | None = None,
    ) -> ValidationOutcome:
        """Strictly validate a model-proposed tool call against runtime & authority guardrails."""
        paused, pause_reason = is_emergency_paused(tool_name)
        if paused:
            return ValidationOutcome(
                allowed=False,
                status="BLOCKED",
                reason=pause_reason,
            )

        spec = self._tools.get(tool_name)
        if spec is None:
            return ValidationOutcome(
                allowed=False,
                status="UNKNOWN_TOOL",
                reason=f"Tool '{tool_name}' is not in the registered CIPHER allowlist (policy={POLICY_VERSION}).",
            )

        scope_paused, scope_reason = is_emergency_paused(spec.authorization_scope)
        if scope_paused:
            return ValidationOutcome(
                allowed=False,
                status="BLOCKED",
                reason=scope_reason,
                spec=spec,
            )

        # Enforce MASTER Decision and Authority Policy baseline
        auth_dec = evaluate_action_authority(
            action=tool_name,
            authority_level=spec.authority_level,
            has_human_approval=bool(context.get("human_approval_verified")),
            approval_actor_role=context.get("approval_actor_role"),
            dual_approval_required=spec.dual_approval_required,
            second_approval_present=bool(context.get("second_approval_verified")),
            opa_denied=(
                str((opa_state or {}).get("action_authorization_status") or "").upper() == "DENIED"
            ),
            jurisdiction_verified=bool(context.get("jurisdiction_verified", True)),
        )
        if auth_dec.outcome in {
            PolicyOutcome.DENY_OPERATION,
            PolicyOutcome.REQUIRE_HUMAN_APPROVAL,
            PolicyOutcome.REQUIRE_ESCALATION,
        }:
            return ValidationOutcome(
                allowed=False,
                status="BLOCKED",
                reason=auth_dec.reason,
                spec=spec,
            )

        args = dict(arguments) if isinstance(arguments, dict) else {}
        allowed_keys = set((spec.parameters_schema.get("properties") or {}).keys())
        sanitized = {k: v for k, v in args.items() if k in allowed_keys}

        required_args = spec.parameters_schema.get("required") or []
        missing_args = [k for k in required_args if sanitized.get(k) in (None, "")]
        if missing_args:
            return ValidationOutcome(
                allowed=False,
                status="INVALID_SCHEMA",
                reason=f"Missing required argument(s): {', '.join(missing_args)}",
                spec=spec,
                sanitized_arguments=sanitized,
            )

        missing_deps = [d for d in spec.dependencies if d not in completed_tools]
        if missing_deps:
            return ValidationOutcome(
                allowed=False,
                status="MISSING_DEPENDENCY",
                reason=f"Required dependency tool(s) have not completed: {', '.join(missing_deps)}",
                spec=spec,
                sanitized_arguments=sanitized,
            )

        for pre in spec.required_preconditions:
            val = context.get(pre)
            if val is None or (isinstance(val, (str, list, dict)) and len(val) == 0):
                return ValidationOutcome(
                    allowed=False,
                    status="BLOCKED",
                    reason=f"Precondition '{pre}' is not satisfied in grievance context.",
                    spec=spec,
                    sanitized_arguments=sanitized,
                )

        if spec.requires_opa_gate and spec.blocked_if_opa_denied:
            opa_status = str((opa_state or {}).get("status") or "").upper()
            action_auth = str((opa_state or {}).get("action_authorization_status") or "").upper()
            if opa_status in {"FAILED", "DENIED", "BLOCKED", "POLICY_EVALUATION_FAILED"} or action_auth == "DENIED":
                return ValidationOutcome(
                    allowed=False,
                    status="BLOCKED",
                    reason=f"Blocked by OPA guardrail (opa_status={opa_status or 'MISSING'}, action_auth={action_auth or 'NOT_EVALUATED'}).",
                    spec=spec,
                    sanitized_arguments=sanitized,
                )

        return ValidationOutcome(
            allowed=True,
            status="ALLOWED",
            reason="Passed allowlist, schema, dependency, precondition, and OPA guardrails.",
            spec=spec,
            sanitized_arguments=sanitized,
        )

    async def validate_call_with_opa(
        self,
        *,
        tool_name: str,
        arguments: dict[str, Any] | None,
        context: dict[str, Any],
        completed_tools: set[str],
        opa_client: Any | None,
        session_factory: Any | None = None,
        execution_id: str | None = None,
        call_id: str | None = None,
        opa_state: dict[str, Any] | None = None,
    ) -> ValidationOutcome:
        """Validate a model-proposed tool call with shared DB controls AND mandatory live OPA authority check.

        Never trusts authorization attributes supplied by Qwen3 arguments. Fails closed if
        either the shared security-state database or OPA is unavailable, times out, or returns
        anything other than explicit `PERMIT_OPERATION`.
        """
        from app.policy.opa_client import OPAEvaluationError
        from app.policy.security_controls import check_security_controls

        # 1. Shared DB + process-local emergency stop & credential revocation (fail-closed)
        spec_lookup = self._tools.get(tool_name)
        auth_scope = spec_lookup.authorization_scope if spec_lookup else None
        blocked, block_reason = await check_security_controls(
            session_factory,
            tool_name=tool_name,
            scope=auth_scope,
        )
        if blocked:
            return ValidationOutcome(
                allowed=False,
                status="BLOCKED",
                reason=block_reason,
                spec=spec_lookup,
            )

        # 2. Local allowlist, schema, dependency, precondition, OPA runtime state & Python policy
        local_outcome = self.validate_call(
            tool_name=tool_name,
            arguments=arguments,
            context=context,
            completed_tools=completed_tools,
            opa_state=opa_state,
        )
        if not local_outcome.allowed or local_outcome.spec is None:
            return local_outcome

        # 3. Mandatory live OPA `cipher.authority.decision` check using server-derived fields ONLY
        if opa_client is None:
            return ValidationOutcome(
                allowed=False,
                status="BLOCKED",
                reason="OPA_AUTHORITY_UNAVAILABLE: No OPA client configured (fail-closed).",
                spec=local_outcome.spec,
                sanitized_arguments=local_outcome.sanitized_arguments,
            )

        spec = local_outcome.spec
        authority_input: dict[str, Any] = {
            "action": tool_name,
            "tool_name": tool_name,
            "execution_id": execution_id,
            "call_id": call_id,
            "actor_role": str(context.get("actor_role") or "system:master"),
            "authority_level": spec.authority_level.value,
            "risk_category": spec.risk_category,
            "data_sensitivity": spec.data_sensitivity,
            "resource_scope": str(context.get("domain") or "UNCLASSIFIED"),
            "department_code": context.get("department_code"),
            "emergency_paused": False,
            "credential_revoked": False,
            "opa_denied": (
                str((opa_state or {}).get("action_authorization_status") or "").upper() == "DENIED"
            ),
            "has_human_approval": bool(context.get("human_approval_verified")),
            "approval_actor_role": context.get("approval_actor_role"),
            "dual_approval_required": spec.dual_approval_required,
            "second_approval_present": bool(context.get("second_approval_verified")),
            "jurisdiction_verified": bool(context.get("jurisdiction_verified", True)),
        }

        try:
            opa_result = await opa_client.evaluate_authority_decision(authority_input)
        except OPAEvaluationError as exc:
            return ValidationOutcome(
                allowed=False,
                status="BLOCKED",
                reason=f"OPA_AUTHORITY_UNAVAILABLE: {exc}",
                spec=spec,
                sanitized_arguments=local_outcome.sanitized_arguments,
            )
        except Exception as exc:
            return ValidationOutcome(
                allowed=False,
                status="BLOCKED",
                reason=f"OPA_AUTHORITY_ERROR: {type(exc).__name__}",
                spec=spec,
                sanitized_arguments=local_outcome.sanitized_arguments,
            )

        outcome_str = str(opa_result.get("outcome") or "").upper()
        reason_str = str(opa_result.get("reason") or "OPA_AUTHORITY_DECISION")
        pv = str(opa_result.get("policy_version") or POLICY_VERSION)
        if outcome_str != "PERMIT_OPERATION":
            return ValidationOutcome(
                allowed=False,
                status="BLOCKED",
                reason=f"OPA_{outcome_str or 'UNKNOWN'}: {reason_str} (policy={pv})",
                spec=spec,
                sanitized_arguments=local_outcome.sanitized_arguments,
            )

        return ValidationOutcome(
            allowed=True,
            status="ALLOWED",
            reason=f"Permitted by local policy and live OPA ({pv}: {reason_str}).",
            spec=spec,
            sanitized_arguments=local_outcome.sanitized_arguments,
        )
