"""Compiled LangGraph StateGraph for CIPHER MASTER orchestration with durable checkpointing & HITL interrupts.

Architecture guarantees:
- MASTER is the single central coordinator backed by LangChain ChatOllama (qwen3:8b, reasoning=False for tool routing).
- Deterministic graph nodes wrap CIPHER's governed capabilities (classification, parallel Case Memory + duplicate
  detection, authoritative OPA evaluation, department routing, officer eligibility, HITL interrupt, finalize).
- OPA remains authoritative: no prompt or model output can override policy denial or mandatory human review.
- HITL uses genuine LangGraph interrupt() + Command(resume=...), persisted by PostgreSQL AsyncPostgresSaver
  (kept distinct from CIPHER's authoritative grievance/audit/work-order records).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable, Literal, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from app.developer_observatory.langsmith_tracing import build_trace_metadata, safe_langsmith_trace
from app.orchestrator.langgraph_checkpoint import build_thread_config

logger = logging.getLogger(__name__)

SENSITIVE_DOMAINS: frozenset[str] = frozenset({"WOMEN_SAFETY", "CHILD_SAFETY"})

ToolFn = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]


class CipherMasterState(TypedDict, total=False):
    execution_id: str
    grievance_id: str
    trace_id: str
    summary_hint: str
    primary_domain: str
    subcategory: str | None
    classification_confidence: float | None
    confidence_source: str | None
    sensitive: bool
    case_memory_result: dict[str, Any]
    duplicate_result: dict[str, Any]
    policy_decision: str
    policy_reason_codes: list[str]
    escalation_target: str | None
    escalation_reason_codes: list[str]
    recommended_department: str | None
    recommended_officer_id: str | None
    officer_sensitive_clearance: bool | None
    human_review_required: bool
    human_decision: dict[str, Any] | None
    auto_approved: bool
    invoked_nodes: list[str]
    errors: list[str]
    retries: int
    status: str


def create_master_chat_model(
    *,
    base_url: str = "http://127.0.0.1:11434",
    model: str = "qwen3:8b",
    temperature: float = 0.1,
    num_ctx: int = 4096,
    reasoning: bool = False,
) -> Any:
    """Create a LangChain ChatOllama client configured safely for local Qwen3 8B inference."""
    from langchain_ollama import ChatOllama

    return ChatOllama(
        base_url=base_url,
        model=model,
        temperature=temperature,
        num_ctx=num_ctx,
        reasoning=reasoning,
    )


async def _run_with_bounded_retry(
    fn: ToolFn,
    payload: dict[str, Any],
    *,
    max_attempts: int = 2,
) -> tuple[dict[str, Any], int, str | None]:
    last_err: str | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            res = await fn(payload)
            return res, attempt - 1, None
        except Exception as exc:
            last_err = f"{type(exc).__name__}: {exc}"
            if attempt < max_attempts:
                await asyncio.sleep(0.05 * attempt)
    return {}, max_attempts, last_err


def build_cipher_master_graph(
    *,
    checkpointer: BaseCheckpointSaver,
    classify_fn: ToolFn | None = None,
    case_memory_fn: ToolFn | None = None,
    duplicate_fn: ToolFn | None = None,
    opa_policy_fn: ToolFn | None = None,
    routing_fn: ToolFn | None = None,
    assignment_fn: ToolFn | None = None,
    langsmith_enabled: bool = False,
) -> Any:
    """Compile the CIPHER MASTER LangGraph StateGraph with explicit nodes, parallel fan-out, and HITL interrupt."""

    async def _default_classify(ctx: dict[str, Any]) -> dict[str, Any]:
        dom = str(ctx.get("primary_domain") or "UNCLASSIFIED").upper()
        return {
            "primary_domain": dom,
            "subcategory": ctx.get("subcategory"),
            "confidence": ctx.get("classification_confidence"),
            "sensitive": dom in SENSITIVE_DOMAINS or bool(ctx.get("sensitive")),
        }

    async def _default_case_memory(_ctx: dict[str, Any]) -> dict[str, Any]:
        return {"status": "SKIPPED_NO_ADAPTER", "matches": 0}

    async def _default_duplicate(_ctx: dict[str, Any]) -> dict[str, Any]:
        return {"status": "SKIPPED_NO_ADAPTER", "is_duplicate": False}

    async def _default_opa(ctx: dict[str, Any]) -> dict[str, Any]:
        # Fail-closed default: require human review when no authoritative OPA adapter is supplied.
        return {
            "decision": "HUMAN_REVIEW_REQUIRED",
            "reason_codes": ["OPA_ADAPTER_REQUIRED_FAIL_CLOSED"],
            "human_review_required": True,
        }

    async def _default_routing(ctx: dict[str, Any]) -> dict[str, Any]:
        return {"department_code": ctx.get("recommended_department")}

    async def _default_assignment(ctx: dict[str, Any]) -> dict[str, Any]:
        return {
            "officer_id": ctx.get("recommended_officer_id"),
            "sensitive_clearance": ctx.get("officer_sensitive_clearance"),
        }

    c_fn = classify_fn or _default_classify
    cm_fn = case_memory_fn or _default_case_memory
    dup_fn = duplicate_fn or _default_duplicate
    opa_fn = opa_policy_fn or _default_opa
    rt_fn = routing_fn or _default_routing
    asg_fn = assignment_fn or _default_assignment

    async def master_intake_node(state: CipherMasterState) -> dict[str, Any]:
        nodes = list(state.get("invoked_nodes") or [])
        nodes.append("master_intake")
        return {
            "invoked_nodes": nodes,
            "auto_approved": False,
            "status": "RUNNING",
            "retries": int(state.get("retries") or 0),
            "errors": list(state.get("errors") or []),
        }

    async def classify_node(state: CipherMasterState) -> dict[str, Any]:
        meta = build_trace_metadata(
            execution_id=state["execution_id"],
            grievance_id=state.get("grievance_id"),
            trace_id=state.get("trace_id"),
            domain=state.get("primary_domain"),
        )
        with safe_langsmith_trace(name="classify_node", metadata=meta, enabled=langsmith_enabled):
            res, retries_used, err = await _run_with_bounded_retry(c_fn, dict(state))
        nodes = list(state.get("invoked_nodes") or []) + ["classification"]
        errors = list(state.get("errors") or [])
        if err:
            errors.append(f"classification: {err}")
        dom = str(res.get("primary_domain") or state.get("primary_domain") or "UNCLASSIFIED").upper()
        conf = res.get("confidence", state.get("classification_confidence"))
        sens = bool(res.get("sensitive")) or (dom in SENSITIVE_DOMAINS) or bool(state.get("sensitive"))
        return {
            "primary_domain": dom,
            "subcategory": res.get("subcategory", state.get("subcategory")),
            "classification_confidence": float(conf) if isinstance(conf, (int, float)) and not isinstance(conf, bool) else None,
            "confidence_source": res.get("confidence_source") or state.get("confidence_source"),
            "sensitive": sens,
            "invoked_nodes": nodes,
            "retries": int(state.get("retries") or 0) + retries_used,
            "errors": errors,
        }

    async def parallel_context_node(state: CipherMasterState) -> dict[str, Any]:
        """Run Case Memory & Duplicate Detection concurrently with isolated error handling."""
        meta = build_trace_metadata(
            execution_id=state["execution_id"],
            grievance_id=state.get("grievance_id"),
            trace_id=state.get("trace_id"),
            domain=state.get("primary_domain"),
        )
        with safe_langsmith_trace(name="parallel_context_node", metadata=meta, enabled=langsmith_enabled):
            (cm_res, cm_ret, cm_err), (dup_res, dup_ret, dup_err) = await asyncio.gather(
                _run_with_bounded_retry(cm_fn, dict(state)),
                _run_with_bounded_retry(dup_fn, dict(state)),
            )
        nodes = list(state.get("invoked_nodes") or []) + ["case_memory", "duplicate_detection"]
        errors = list(state.get("errors") or [])
        if cm_err:
            errors.append(f"case_memory: {cm_err}")
        if dup_err:
            errors.append(f"duplicate_detection: {dup_err}")
        return {
            "case_memory_result": cm_res or {"status": "FAILED"},
            "duplicate_result": dup_res or {"status": "FAILED"},
            "invoked_nodes": nodes,
            "retries": int(state.get("retries") or 0) + cm_ret + dup_ret,
            "errors": errors,
        }

    async def policy_opa_node(state: CipherMasterState) -> dict[str, Any]:
        """Authoritative OPA policy gate — fails closed to HUMAN_REVIEW_REQUIRED on error."""
        meta = build_trace_metadata(
            execution_id=state["execution_id"],
            grievance_id=state.get("grievance_id"),
            trace_id=state.get("trace_id"),
            domain=state.get("primary_domain"),
        )
        with safe_langsmith_trace(name="policy_opa_node", metadata=meta, enabled=langsmith_enabled):
            res, retries_used, err = await _run_with_bounded_retry(opa_fn, dict(state), max_attempts=1)
        nodes = list(state.get("invoked_nodes") or []) + ["policy_opa"]
        errors = list(state.get("errors") or [])
        if err:
            errors.append(f"policy_opa: {err}")
            return {
                "policy_decision": "HUMAN_REVIEW_REQUIRED",
                "policy_reason_codes": ["OPA_ERROR_FAIL_CLOSED"],
                "escalation_target": "CENTRAL_OPERATIONS",
                "escalation_reason_codes": ["OPA_ERROR_FAIL_CLOSED"],
                "human_review_required": True,
                "auto_approved": False,
                "invoked_nodes": nodes,
                "retries": int(state.get("retries") or 0) + retries_used,
                "errors": errors,
            }
        decision = str(res.get("decision") or "HUMAN_REVIEW_REQUIRED").upper()
        reason_codes = [str(r) for r in (res.get("reason_codes") or [])]
        conf = state.get("classification_confidence")
        conf_missing = conf is None or not isinstance(conf, (int, float)) or isinstance(conf, bool)
        low_conf = (not conf_missing) and float(conf) < 0.70
        if conf_missing and "CLASSIFICATION_CONFIDENCE_MISSING" not in reason_codes:
            reason_codes.append("CLASSIFICATION_CONFIDENCE_MISSING")
        elif low_conf and "LOW_CLASSIFICATION_CONFIDENCE" not in reason_codes:
            reason_codes.append("LOW_CLASSIFICATION_CONFIDENCE")

        # Separate Central Operations escalations vs Protected Sensitive Review vs Pending Policy Governance
        exec_errors = [str(e) for e in errors if e]
        central_ops_codes: list[str] = []
        if conf_missing:
            central_ops_codes.append("CLASSIFICATION_CONFIDENCE_MISSING")
        if low_conf or "LOW_CLASSIFICATION_CONFIDENCE" in reason_codes:
            central_ops_codes.append("LOW_CLASSIFICATION_CONFIDENCE")
        if exec_errors:
            central_ops_codes.append("RUNTIME_EXECUTION_ERROR")
        if "UNKNOWN_TOOL" in reason_codes or "TOOL_SELECTION_UNCERTAIN" in reason_codes:
            central_ops_codes.append("TOOL_SELECTION_UNCERTAIN")

        has_pending_policy = any(c.startswith("POLICY_COVERAGE_") and c != "POLICY_COVERAGE_APPROVED" for c in reason_codes)
        is_sensitive = bool(state.get("sensitive"))
        if is_sensitive:
            esc_target: str | None = "SENSITIVE_SPECIALIST"
        elif central_ops_codes:
            esc_target = "CENTRAL_OPERATIONS"
        elif has_pending_policy:
            esc_target = "POLICY_GOVERNANCE"
        elif decision in {"DENY", "BLOCKED", "HUMAN_REVIEW_REQUIRED"} or bool(res.get("human_review_required")):
            esc_target = "CENTRAL_OPERATIONS"
        else:
            esc_target = None

        hrr = (
            esc_target is not None
            or decision in {"DENY", "BLOCKED", "HUMAN_REVIEW_REQUIRED"}
            or bool(res.get("human_review_required"))
        )
        return {
            "policy_decision": decision,
            "policy_reason_codes": reason_codes,
            "escalation_target": esc_target,
            "escalation_reason_codes": central_ops_codes,
            "human_review_required": hrr,
            "auto_approved": esc_target is None and not hrr,
            "invoked_nodes": nodes,
            "retries": int(state.get("retries") or 0) + retries_used,
            "errors": errors,
        }

    async def routing_node(state: CipherMasterState) -> dict[str, Any]:
        res, retries_used, err = await _run_with_bounded_retry(rt_fn, dict(state))
        nodes = list(state.get("invoked_nodes") or []) + ["department_routing"]
        errors = list(state.get("errors") or [])
        if err:
            errors.append(f"department_routing: {err}")
        return {
            "recommended_department": res.get("department_code"),
            "invoked_nodes": nodes,
            "retries": int(state.get("retries") or 0) + retries_used,
            "errors": errors,
        }

    async def assignment_node(state: CipherMasterState) -> dict[str, Any]:
        res, retries_used, err = await _run_with_bounded_retry(asg_fn, dict(state))
        nodes = list(state.get("invoked_nodes") or []) + ["officer_assignment"]
        errors = list(state.get("errors") or [])
        if err:
            errors.append(f"officer_assignment: {err}")
        sens_ok = (not state.get("sensitive")) or (res.get("sensitive_clearance") is True)
        return {
            "recommended_officer_id": res.get("officer_id") if sens_ok else None,
            "officer_sensitive_clearance": res.get("sensitive_clearance"),
            "human_review_required": True if (not sens_ok) else bool(state.get("human_review_required")),
            "invoked_nodes": nodes,
            "retries": int(state.get("retries") or 0) + retries_used,
            "errors": errors,
        }

    def hitl_interrupt_node(state: CipherMasterState) -> dict[str, Any]:
        """Genuine LangGraph HITL interrupt persisted in PostgreSQL checkpointer."""
        human_payload = interrupt(
            {
                "execution_id": state["execution_id"],
                "grievance_id": state.get("grievance_id"),
                "primary_domain": state.get("primary_domain"),
                "policy_decision": state.get("policy_decision"),
                "policy_reason_codes": state.get("policy_reason_codes") or [],
                "recommended_department": state.get("recommended_department"),
                "recommended_officer_id": state.get("recommended_officer_id"),
                "sensitive": bool(state.get("sensitive")),
                "message": "Authorized human decision required before consequential action.",
            }
        )
        nodes = list(state.get("invoked_nodes") or []) + ["hitl_interrupt"]
        dec_dict = human_payload if isinstance(human_payload, dict) else {"decision": str(human_payload)}
        decision = str(dec_dict.get("decision") or "").upper()
        status_map = {
            "APPROVE_PROPOSED_ACTION": "APPROVED_BY_HUMAN",
            "REJECT_PROPOSED_ACTION": "REJECTED_BY_HUMAN",
            "REQUEST_CLARIFICATION": "CLARIFICATION_REQUIRED",
            "ESCALATE": "ESCALATED",
        }
        return {
            "human_decision": dec_dict,
            "status": status_map.get(decision, "AWAITING_HUMAN"),
            "invoked_nodes": nodes,
        }

    async def finalize_node(state: CipherMasterState) -> dict[str, Any]:
        nodes = list(state.get("invoked_nodes") or []) + ["finalize"]
        # Never allow an LLM or missing human approval to produce auto_approved=True on sensitive/DENY cases
        cur_status = str(state.get("status") or "RUNNING")
        if cur_status == "RUNNING":
            cur_status = "AWAITING_HUMAN" if state.get("human_review_required") else "COMPLETED"
        # Allow auto_approved=True ONLY when high-confidence, non-sensitive, zero errors,
        # zero escalation_target, policy ALLOW, and human_review_required is False.
        safe_auto = (
            bool(state.get("auto_approved"))
            and state.get("escalation_target") is None
            and not bool(state.get("sensitive"))
            and not bool(state.get("human_review_required"))
            and str(state.get("policy_decision") or "").upper() == "ALLOW"
            and not bool(state.get("errors"))
        )
        return {
            "auto_approved": safe_auto,
            "status": cur_status,
            "invoked_nodes": nodes,
        }

    def route_after_assignment(state: CipherMasterState) -> Literal["hitl_interrupt", "finalize"]:
        if state.get("human_review_required") or state.get("policy_decision") in {"DENY", "BLOCKED", "HUMAN_REVIEW_REQUIRED"}:
            return "hitl_interrupt"
        return "finalize"

    builder = StateGraph(CipherMasterState)
    builder.add_node("master_intake", master_intake_node)
    builder.add_node("classify", classify_node)
    builder.add_node("parallel_context", parallel_context_node)
    builder.add_node("policy_opa", policy_opa_node)
    builder.add_node("routing", routing_node)
    builder.add_node("assignment", assignment_node)
    builder.add_node("hitl_interrupt", hitl_interrupt_node)
    builder.add_node("finalize", finalize_node)

    builder.add_edge(START, "master_intake")
    builder.add_edge("master_intake", "classify")
    builder.add_edge("classify", "parallel_context")
    builder.add_edge("parallel_context", "policy_opa")
    builder.add_edge("policy_opa", "routing")
    builder.add_edge("routing", "assignment")
    builder.add_conditional_edges("assignment", route_after_assignment, ["hitl_interrupt", "finalize"])
    builder.add_edge("hitl_interrupt", "finalize")
    builder.add_edge("finalize", END)

    return builder.compile(checkpointer=checkpointer)


async def resume_master_graph(
    graph: Any,
    execution_id: str,
    human_decision: dict[str, Any],
) -> dict[str, Any]:
    """Resume a paused LangGraph execution thread using Command(resume=...)."""
    cfg = build_thread_config(execution_id)
    return await graph.ainvoke(Command(resume=human_decision), config=cfg)
