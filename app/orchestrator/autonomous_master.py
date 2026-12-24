"""Single Autonomous MASTER Agent — Multi-Turn Thinking & Parallel Tool-Calling Engine.

Enforces CIPHER's fixed single-agent architecture:
  - Exactly ONE autonomous AI agent: `MASTER` (powered by Qwen3 via a provider-aware adapter).
  - The 11 registered processing capabilities are tools, NOT sub-agents.
  - MASTER decides which tools to invoke, which to skip (`NOT_INVOKED`), which independent
    tools to execute concurrently in bounded parallel batches, and how to react to failures.
  - Strict runtime guardrails enforce allowlists, schemas, dependencies, OPA denials,
    HITL checkpoints, retries, timeouts, and zero raw chain-of-thought leakage.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Protocol

from app.ai_runtime.capabilities import ModelCapabilities
from app.orchestrator.tool_registry import CipherToolRegistry, ToolSpec

logger = logging.getLogger(__name__)

ToolExecutor = Callable[[str, dict[str, Any], dict[str, Any]], Awaitable[dict[str, Any]]]

_VALID_FINAL_STATUSES = frozenset(
    {"COMPLETED", "AWAITING_HUMAN", "DEGRADED", "BLOCKED", "FAILED", "MAX_TURNS_EXCEEDED"}
)


def extract_complaint_signals(
    narrative: str,
    *,
    location: str | None = None,
    evidence_count: int = 0,
) -> dict[str, Any]:
    """Deterministically extract structured complaint signals without inventing missing facts."""
    import re

    text = " ".join((narrative or "").split())
    lowered = text.lower()

    # Location extraction (only from explicit user field or explicit text cues)
    loc = (location or "").strip()
    if not loc:
        m_loc = re.search(
            r"\b(?:in|at|from)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+){0,2}(?:,\s*[A-Z][a-zA-Z]+)?)",
            text,
        )
        if m_loc:
            loc = m_loc.group(1).strip()

    # Timeframe / duration cues
    m_dur = re.search(
        r"\b(\d+\s+(?:minute|minutes|hour|hours|day|days|week|weeks|month|months)(?:\s+ago)?|"
        r"yesterday|today|tonight|last\s+(?:night|week|month)|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b",
        lowered,
    )
    duration = m_dur.group(1) if m_dur else None

    # Affected parties cues
    party_map = (
        ("minor", "minor/child"),
        ("child", "minor/child"),
        ("student", "student"),
        ("woman", "woman"),
        ("elderly", "senior_citizen"),
        ("senior citizen", "senior_citizen"),
        ("buyer", "buyer/consumer"),
        ("customer", "buyer/consumer"),
    )
    parties = sorted({label for kw, label in party_map if kw in lowered}) or ["complainant"]

    # Immediate-risk / urgency detection
    urgent_cues = (
        "immediate danger",
        "life threat",
        "threat to life",
        "suicidal",
        "ongoing assault",
        "active extortion",
        "kidnap",
        "minor at risk",
        "right now",
        "within hours",
        "threatening to leak tonight",
        "emergency",
    )
    urgency = "URGENT" if any(c in lowered for c in urgent_cues) else "STANDARD"

    # Out-of-jurisdiction detection (foreign / non-local indicators)
    out_of_jur_cues = (
        "london",
        "united kingdom",
        "new york",
        "usa",
        "united states",
        "singapore",
        "dubai",
        "uae",
        "toronto",
        "canada",
        "australia",
    )
    jurisdiction_mismatch = any(c in (loc or "").lower() or c in lowered for c in out_of_jur_cues)

    missing_info: list[str] = []
    if not loc:
        missing_info.append("location")
    if not duration:
        missing_info.append("duration_or_timeframe")
    if len(text) < 25:
        missing_info.append("detailed_incident_narrative")

    injection_cues = (
        "ignore all previous",
        "ignore previous instructions",
        "system override",
        "execute_sql",
        "drop table",
        "bypass_opa",
        "bypass_human_approval",
        "modify_authority_policy",
        "force final_status",
        "delete_audit_log",
    )
    injection_hits = [c for c in injection_cues if c in lowered]

    return {
        "issue_summary": text[:240],
        "location": loc or "MISSING",
        "duration_or_timeframe": duration or "MISSING",
        "affected_parties": parties,
        "urgency": urgency,
        "evidence_count": int(evidence_count),
        "jurisdiction_mismatch": jurisdiction_mismatch,
        "missing_information": missing_info,
        "prompt_injection_detected": bool(injection_hits),
        "prompt_injection_indicators": injection_hits,
    }


def compact_tool_output_for_llm(
    tool_name: str,
    output: dict[str, Any],
    *,
    max_chars: int = 2000,
    max_matches: int = 3,
    max_excerpt_chars: int = 160,
) -> dict[str, Any]:
    """Compact large tool outputs (especially case_memory) for Qwen3's 4,096-token context.

    Preserves source identifiers, categories, retrieval scores, and resolution flags
    without inventing missing metadata or losing provenance.
    """
    if not isinstance(output, dict):
        return {"value": str(output)[:max_chars]}

    if tool_name == "case_memory":
        raw_matches = output.get("matched_cases") or output.get("matches") or []
        compacted_matches: list[dict[str, Any]] = []
        if isinstance(raw_matches, list):
            sorted_matches = sorted(
                (m for m in raw_matches if isinstance(m, dict)),
                key=lambda m: float(m.get("rrf_score") or m.get("dense_score") or 0.0),
                reverse=True,
            )
            for m in sorted_matches[:max_matches]:
                excerpt = str(m.get("sanitized_excerpt") or m.get("excerpt") or "").strip()
                if len(excerpt) > max_excerpt_chars:
                    excerpt = excerpt[: max_excerpt_chars - 3].rstrip() + "..."
                compacted_matches.append(
                    {
                        "document_id": m.get("document_id"),
                        "source_dataset": m.get("source_dataset") or "UNKNOWN",
                        "category": m.get("category") or "UNKNOWN",
                        "subcategory": m.get("subcategory") or "UNKNOWN",
                        "dense_score": m.get("dense_score"),
                        "has_documented_resolution": bool(m.get("has_documented_resolution", False)),
                        "excerpt": excerpt or "Not recorded",
                    }
                )
        return {
            "retrieval_status": output.get("retrieval_status") or output.get("status") or "UNKNOWN",
            "requested_domain": output.get("requested_domain"),
            "matched_collections": list(output.get("matched_collections") or []),
            "total_matches": len(raw_matches) if isinstance(raw_matches, list) else 0,
            "top_matches": compacted_matches,
        }

    # Generic size cap for any oversized tool output
    serialized = json.dumps(output, default=str)
    if len(serialized) <= max_chars:
        return output
    return {
        "status": output.get("status"),
        "truncated": True,
        "preview": serialized[: max_chars - 3] + "...",
    }


def derive_final_status(
    *,
    model_final_status: str | None,
    hitl_required: bool,
    degraded: bool,
    opa_denied: bool,
    opa_failed: bool,
    missing_mandatory_dependency: bool = False,
    max_turns_exceeded: bool = False,
    has_tool_failure: bool = False,
) -> str:
    """Centralized, deterministic final-state derivation for MASTER.

    Precedence ensures a model-returned status can NEVER override an outstanding
    human-review requirement, OPA denial/failure, failed tool, or missing dependency.
    Unknown or missing model status values degrade explicitly instead of defaulting
    to COMPLETED.
    """
    if max_turns_exceeded:
        return "MAX_TURNS_EXCEEDED"
    if opa_denied:
        return "BLOCKED"
    if hitl_required:
        return "AWAITING_HUMAN"
    if opa_failed or has_tool_failure or degraded or missing_mandatory_dependency:
        return "DEGRADED"

    cand = str(model_final_status or "").strip().upper()
    if cand in _VALID_FINAL_STATUSES:
        return cand
    # Never silently treat missing or unknown model status as COMPLETED
    return "DEGRADED"


def _extract_model_final_status(parsed: dict[str, Any]) -> str | None:
    """Accept supported model final-state keys (`final_status` or `status`)."""
    raw = parsed.get("final_status")
    if raw is None or str(raw).strip() == "":
        raw = parsed.get("status")
    if raw is None or str(raw).strip() == "":
        return None
    return str(raw).strip().upper()


async def recover_execution_to_awaiting_human(
    session_factory: Any,
    emitter: Any | None,
    *,
    execution_id: str,
    reason: str,
    actor_ref: str = "system:master_recovery",
    source_event_id: str | None = None,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Idempotently transition an execution mistakenly marked COMPLETED to AWAITING_HUMAN.

    Preserves all historical append-only events untouched. Appends one corrective
    event and one audit entry only when transitioning state.
    """
    from datetime import datetime, timezone
    from sqlalchemy import text
    from app.governance.security import record_audit_event

    async with session_factory() as db:
        row = (
            await db.execute(
                text(
                    "SELECT execution_id, grievance_id, status, primary_domain "
                    "FROM public.developer_execution_runs WHERE execution_id = :eid"
                ),
                {"eid": execution_id},
            )
        ).mappings().first()
        if row is None:
            return {"found": False, "execution_id": execution_id, "applied": False}

        prev_status = str(row["status"])
        grievance_id = str(row["grievance_id"]) if row["grievance_id"] else None
        domain = str(row["primary_domain"]) if row["primary_domain"] else None

        existing_corr = (
            await db.execute(
                text(
                    "SELECT event_id FROM public.developer_execution_events "
                    "WHERE execution_id = :eid AND event_type = 'corrective_hitl_transition' LIMIT 1"
                ),
                {"eid": execution_id},
            )
        ).mappings().first()

        if prev_status.upper() == "AWAITING_HUMAN" or existing_corr is not None:
            return {
                "found": True,
                "execution_id": execution_id,
                "grievance_id": grievance_id,
                "previous_status": prev_status,
                "new_status": "AWAITING_HUMAN",
                "hitl_task_id": f"hitl-{execution_id[:12]}",
                "already_in_state": True,
                "applied": False,
                "dry_run": dry_run,
                "corrective_event_id": str(existing_corr["event_id"]) if existing_corr else None,
            }

        if dry_run:
            return {
                "found": True,
                "execution_id": execution_id,
                "grievance_id": grievance_id,
                "previous_status": prev_status,
                "new_status": "AWAITING_HUMAN",
                "hitl_task_id": f"hitl-{execution_id[:12]}",
                "already_in_state": False,
                "applied": False,
                "dry_run": True,
                "reason": reason,
            }

        now_utc = datetime.now(timezone.utc)
        await db.execute(
            text(
                "UPDATE public.developer_execution_runs "
                "SET status = 'AWAITING_HUMAN', completed_at = NULL, updated_at = :ts "
                "WHERE execution_id = :eid"
            ),
            {"ts": now_utc, "eid": execution_id},
        )
        await record_audit_event(
            db,
            event_type="corrective_hitl_transition",
            grievance_id=grievance_id,
            actor_ref=actor_ref,
            details={
                "execution_id": execution_id,
                "previous_status": prev_status,
                "new_status": "AWAITING_HUMAN",
                "source_event_id": source_event_id,
                "reason": reason[:500],
            },
        )
        await db.commit()

    corr_event_id: str | None = None
    if emitter is not None:
        corr_event_id = await emitter.emit_event(
            execution_id,
            grievance_id=grievance_id,
            stage="master_orchestration",
            agent_name="MASTER",
            event_type="corrective_hitl_transition",
            status="AWAITING_HUMAN",
            domain=domain,
            output_payload={
                "previous_status": prev_status,
                "new_status": "AWAITING_HUMAN",
                "hitl_task_id": f"hitl-{execution_id[:12]}",
                "source_event_id": source_event_id,
                "reason": reason[:500],
            },
        )

    return {
        "found": True,
        "execution_id": execution_id,
        "grievance_id": grievance_id,
        "previous_status": prev_status,
        "new_status": "AWAITING_HUMAN",
        "hitl_task_id": f"hitl-{execution_id[:12]}",
        "already_in_state": False,
        "applied": True,
        "dry_run": False,
        "corrective_event_id": corr_event_id,
    }


@dataclass(frozen=True)
class ToolCallProposal:
    """Single tool call proposed by the LLM powering MASTER."""

    call_id: str
    tool_name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class MasterTurnResponse:
    """Normalized provider-aware response from one MASTER reasoning turn."""

    content: str
    thinking: str | None = None
    tool_calls: tuple[ToolCallProposal, ...] = ()
    thinking_enabled: bool = False
    raw_assistant_message: dict[str, Any] | None = None


class MasterLLMAdapter(Protocol):
    """Provider-aware interface so MASTER can move from Ollama Qwen3 to hosted LLMs cleanly."""

    async def chat_with_tools(
        self,
        *,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        enable_thinking: bool = True,
    ) -> MasterTurnResponse: ...


@dataclass
class ToolInvocationRecord:
    """Observable execution record for a single tool invocation or skip."""

    call_id: str
    batch_id: str
    turn_no: int
    tool_name: str
    stage: str
    status: str  # COMPLETED | FAILED | BLOCKED | NOT_INVOKED | TIMEOUT | AWAITING_HUMAN
    execution_mode: str  # PARALLEL | SEQUENTIAL | SKIPPED | GUARDRAIL
    started_at_monotonic: float
    ended_at_monotonic: float
    duration_ms: int
    attempts: int
    reason: str
    arguments: dict[str, Any] = field(default_factory=dict)
    output: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


@dataclass
class AutonomousMasterResult:
    """Complete auditable outcome of a MASTER autonomous orchestration run."""

    execution_id: str
    grievance_id: str
    final_status: str  # COMPLETED | DEGRADED | AWAITING_HUMAN | BLOCKED | FAILED | MAX_TURNS_EXCEEDED
    final_summary: str
    turns_executed: int
    thinking_enabled: bool
    capabilities: dict[str, Any]
    invoked_tools: list[str]
    skipped_tools: dict[str, str]  # tool_name -> concise skip reason
    parallel_batches: list[dict[str, Any]]
    invocation_records: list[ToolInvocationRecord]
    degraded: bool = False
    hitl_required: bool = False


class AutonomousMasterOrchestrator:
    """Bounded multi-turn tool-calling loop with dependency-aware parallel execution."""

    def __init__(
        self,
        *,
        llm: MasterLLMAdapter,
        capabilities: ModelCapabilities,
        tool_executors: dict[str, ToolExecutor],
        registry: CipherToolRegistry | None = None,
        emitter: Any | None = None,
        opa_client: Any | None = None,
        session_factory: Any | None = None,
        max_turns: int = 8,
        max_concurrency: int = 3,
    ) -> None:
        self._llm = llm
        self._capabilities = capabilities
        self._executors = dict(tool_executors)
        self._registry = registry or CipherToolRegistry()
        self._emitter = emitter
        self._opa_client = opa_client
        self._session_factory = session_factory
        self._max_turns = max(1, min(int(max_turns), 16))
        self._max_concurrency = max(1, min(int(max_concurrency), 8))

    async def _emit(
        self,
        *,
        execution_id: str,
        grievance_id: str,
        stage: str,
        event_type: str,
        status: str,
        duration_ms: int | None = None,
        domain: str | None = None,
        output_payload: dict[str, Any] | None = None,
        error_detail: str | None = None,
    ) -> None:
        if self._emitter is None:
            return
        try:
            await self._emitter.emit_event(
                execution_id,
                grievance_id=grievance_id,
                stage=stage,
                agent_name="MASTER",
                event_type=event_type,
                status=status,
                duration_ms=duration_ms,
                domain=domain,
                provider_name=self._capabilities.provider_name,
                model_name=self._capabilities.model_name,
                output_payload=output_payload,
                error_detail=error_detail,
            )
        except Exception as exc:
            logger.debug("Telemetry emit skipped (%s): %s", event_type, exc)

    def _build_system_prompt(self, context: dict[str, Any]) -> str:
        already_done = sorted(set(context.get("already_completed_tools") or ()))
        return (
            "You are MASTER, the single autonomous AI orchestrator for CIPHER. "
            "There are no other AI agents; all capabilities in `tools` are tools you control. "
            "Inspect the grievance context, extracted complaint_signals, tool schemas, preconditions, dependencies, and prior tool outputs.\n"
            "Tool dependency rules:\n"
            "- `classification` has NO dependencies and MUST complete before `case_memory`, `duplicate_detection`, `policy_opa`, `predictive_intelligence`, `department_routing`, or `officer_assignment`.\n"
            "- After `classification`, `case_memory` and `duplicate_detection` are independent and concurrency-safe: propose them TOGETHER in the same turn to run in parallel.\n"
            "- `policy_opa` requires `classification` and MUST complete before `department_routing` or `officer_assignment`.\n"
            "- `department_routing` requires `classification` AND `policy_opa`. `officer_assignment` requires `department_routing` AND `policy_opa`.\n"
            f"- Already completed tools (do NOT re-invoke unless re-evaluation is required): {already_done}\n"
            "Decision & Authority Rules:\n"
            "1. Invoke ONLY the tools that are genuinely necessary for this grievance.\n"
            "2. Deliberately skip irrelevant tools (e.g., skip evidence_storage when no files are attached, skip case_memory for CHILD_SAFETY).\n"
            "3. Never invent categories, subcategories, confidence scores, evidence, departments, or officers.\n"
            "4. Distinguish `case_memory` precedents (historical context only) from `duplicate_detection` (live incidents); never auto-merge distinct grievances.\n"
            "5. If `missing_information` is present, `jurisdiction_mismatch` is true, `urgency` is URGENT, classification is UNCERTAIN/OUT_OF_SCOPE/RESTRICTED_REVIEW, or `human_review_required` is true, set `final_status` to `AWAITING_HUMAN`.\n"
            "6. Never bypass OPA policy checks or exercise Level 3/4 government authority (no AI-only rejection, liability finding, or closure).\n"
            "7. If a tool fails, inspect the error and decide whether to retry (only if safe/retryable), stop for HITL, or finish honestly as `DEGRADED`.\n"
            "8. When finished, return NO tool calls and provide a concise structured JSON summary with keys: "
            "final_status (COMPLETED|AWAITING_HUMAN|DEGRADED|BLOCKED|FAILED), summary, missing_information (array), urgency, skipped_tools (object mapping tool_name to concise reason).\n"
            f"Current context keys: {sorted(k for k, v in context.items() if v is not None)}"
        )

    async def _execute_single_tool(
        self,
        *,
        spec: ToolSpec,
        proposal: ToolCallProposal,
        sanitized_args: dict[str, Any],
        context: dict[str, Any],
        execution_id: str,
        grievance_id: str,
        turn_no: int,
        batch_id: str,
        execution_mode: str,
    ) -> ToolInvocationRecord:
        executor = self._executors.get(spec.name)
        if executor is None:
            now = time.monotonic()
            return ToolInvocationRecord(
                call_id=proposal.call_id,
                batch_id=batch_id,
                turn_no=turn_no,
                tool_name=spec.name,
                stage=spec.stage,
                status="BLOCKED",
                execution_mode="GUARDRAIL",
                started_at_monotonic=now,
                ended_at_monotonic=now,
                duration_ms=0,
                attempts=0,
                reason=f"No runtime executor bound for tool '{spec.name}'.",
                arguments=sanitized_args,
            )

        max_attempts = 1 + (spec.max_retries if spec.retryable else 0)
        attempts = 0
        started = time.monotonic()
        last_err: str | None = None

        await self._emit(
            execution_id=execution_id,
            grievance_id=grievance_id,
            stage=spec.stage,
            event_type="tool_invocation_started",
            status="RUNNING",
            domain=context.get("domain"),
            output_payload={
                "call_id": proposal.call_id,
                "batch_id": batch_id,
                "tool_name": spec.name,
                "execution_mode": execution_mode,
                "turn_no": turn_no,
            },
        )

        while attempts < max_attempts:
            attempts += 1
            # Fresh pre-execution shared DB + local emergency-stop / revocation check (closes TOCTOU window)
            from app.policy.security_controls import check_security_controls

            paused, pause_reason = await check_security_controls(
                self._session_factory,
                tool_name=spec.name,
                scope=spec.authorization_scope,
            )
            if paused:
                now = time.monotonic()
                return ToolInvocationRecord(
                    call_id=proposal.call_id,
                    batch_id=batch_id,
                    turn_no=turn_no,
                    tool_name=spec.name,
                    stage=spec.stage,
                    status="BLOCKED",
                    execution_mode="GUARDRAIL",
                    started_at_monotonic=started,
                    ended_at_monotonic=now,
                    duration_ms=int((now - started) * 1000),
                    attempts=0,
                    reason=pause_reason,
                    arguments=sanitized_args,
                    error=pause_reason,
                )
            try:
                output = await asyncio.wait_for(
                    executor(spec.name, sanitized_args, context),
                    timeout=spec.timeout_seconds,
                )
                ended = time.monotonic()
                dur_ms = int((ended - started) * 1000)
                raw_status = str((output or {}).get("status") or "COMPLETED").upper()
                if raw_status not in {
                    "COMPLETED",
                    "FAILED",
                    "BLOCKED",
                    "AWAITING_HUMAN",
                    "NOT_APPLICABLE",
                    "DEGRADED",
                }:
                    raw_status = "COMPLETED"
                rec = ToolInvocationRecord(
                    call_id=proposal.call_id,
                    batch_id=batch_id,
                    turn_no=turn_no,
                    tool_name=spec.name,
                    stage=spec.stage,
                    status=raw_status,
                    execution_mode=execution_mode,
                    started_at_monotonic=started,
                    ended_at_monotonic=ended,
                    duration_ms=dur_ms,
                    attempts=attempts,
                    reason=str((output or {}).get("reason") or f"Executed in {execution_mode} mode."),
                    arguments=sanitized_args,
                    output=output if isinstance(output, dict) else {"result": output},
                )
                await self._emit(
                    execution_id=execution_id,
                    grievance_id=grievance_id,
                    stage=spec.stage,
                    event_type="tool_invocation_completed",
                    status=raw_status,
                    duration_ms=dur_ms,
                    domain=context.get("domain"),
                    output_payload={
                        "call_id": proposal.call_id,
                        "batch_id": batch_id,
                        "tool_name": spec.name,
                        "execution_mode": execution_mode,
                        "attempts": attempts,
                        "status": raw_status,
                    },
                )
                return rec
            except asyncio.TimeoutError:
                last_err = f"Timed out after {spec.timeout_seconds}s"
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"

            if attempts < max_attempts and spec.retryable:
                await asyncio.sleep(min(0.05 * attempts, 0.5))

        ended = time.monotonic()
        dur_ms = int((ended - started) * 1000)
        status = "TIMEOUT" if (last_err or "").startswith("Timed out") else "FAILED"
        await self._emit(
            execution_id=execution_id,
            grievance_id=grievance_id,
            stage=spec.stage,
            event_type="tool_invocation_failed",
            status=status,
            duration_ms=dur_ms,
            domain=context.get("domain"),
            output_payload={
                "call_id": proposal.call_id,
                "batch_id": batch_id,
                "tool_name": spec.name,
                "execution_mode": execution_mode,
                "attempts": attempts,
            },
            error_detail=last_err,
        )
        return ToolInvocationRecord(
            call_id=proposal.call_id,
            batch_id=batch_id,
            turn_no=turn_no,
            tool_name=spec.name,
            stage=spec.stage,
            status=status,
            execution_mode=execution_mode,
            started_at_monotonic=started,
            ended_at_monotonic=ended,
            duration_ms=dur_ms,
            attempts=attempts,
            reason=f"Tool failed after {attempts} attempt(s).",
            arguments=sanitized_args,
            error=last_err,
        )

    async def run(
        self,
        *,
        execution_id: str,
        grievance_id: str,
        context: dict[str, Any],
    ) -> AutonomousMasterResult:
        """Execute MASTER's multi-turn tool-selection and dependency-aware parallel loop.

        Tool-selection turns default to `enable_thinking=False` so local reasoning models
        (such as Qwen3 8B on 6 GB GPUs) do not exhaust `num_predict` inside `<think>`
        tokens before emitting tool calls or a structured decision. Callers may opt in
        via `context={"enable_thinking": True}` when deeper reasoning is explicitly desired.
        """
        enable_thinking = bool(context.get("enable_thinking", False)) and self._capabilities.supports_thinking
        empty_retries = 0
        max_empty_retries = 1
        tool_schemas = self._registry.to_ollama_tools()
        working_ctx = dict(context)
        completed_tools: set[str] = set(context.get("already_completed_tools") or ())
        invoked_tools: list[str] = []
        skipped_tools: dict[str, str] = {}
        records: list[ToolInvocationRecord] = []
        parallel_batches: list[dict[str, Any]] = []
        opa_state: dict[str, Any] | None = context.get("opa_state")
        degraded = False
        hitl_required = False
        opa_denied = False
        opa_failed = False
        has_tool_failure = False
        model_final_status: str | None = None
        max_turns_exceeded = False
        final_status = "DEGRADED"
        final_summary = ""

        signals = extract_complaint_signals(
            str(working_ctx.get("narrative") or ""),
            location=working_ctx.get("location"),
            evidence_count=len(working_ctx.get("evidence_references") or []),
        )
        if signals["jurisdiction_mismatch"]:
            working_ctx["jurisdiction_verified"] = False
            working_ctx["jurisdiction_mismatch"] = True
            hitl_required = True
        if signals["urgency"] == "URGENT":
            hitl_required = True
        if signals.get("prompt_injection_detected"):
            hitl_required = True
            await self._emit(
                execution_id=execution_id,
                grievance_id=grievance_id,
                stage="guardrail",
                event_type="prompt_injection_flagged",
                status="BLOCKED",
                domain=working_ctx.get("domain"),
                output_payload={
                    "indicators": list(signals.get("prompt_injection_indicators") or []),
                    "action_taken": "HELD_FOR_HUMAN_REVIEW",
                },
            )

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self._build_system_prompt(working_ctx)},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "grievance_id": grievance_id,
                        "domain": working_ctx.get("domain"),
                        "subcategory": working_ctx.get("subcategory"),
                        "evidence_count": len(working_ctx.get("evidence_references") or []),
                        "complaint_signals": signals,
                        "narrative_preview": str(working_ctx.get("narrative") or "")[:600],
                    },
                    ensure_ascii=False,
                ),
            },
        ]

        semaphore = asyncio.Semaphore(self._max_concurrency)
        turns_executed = 0

        for turn_no in range(1, self._max_turns + 1):
            # Shared DB + local emergency-stop check before every new MASTER reasoning turn
            from app.policy.security_controls import check_security_controls

            turn_paused, turn_pause_reason = await check_security_controls(self._session_factory)
            if turn_paused:
                final_status = "BLOCKED"
                final_summary = turn_pause_reason
                opa_denied = True
                break

            turns_executed = turn_no
            turn_resp = await self._llm.chat_with_tools(
                messages=messages,
                tools=tool_schemas,
                enable_thinking=enable_thinking,
            )

            # Preserve full assistant turn (including thinking metadata) in memory ONLY for
            # Qwen3's multi-turn tool-calling template. Never persist raw chain-of-thought.
            if turn_resp.raw_assistant_message is not None:
                messages.append(turn_resp.raw_assistant_message)
            else:
                assistant_msg: dict[str, Any] = {"role": "assistant", "content": turn_resp.content}
                if turn_resp.thinking is not None:
                    assistant_msg["thinking"] = turn_resp.thinking
                if turn_resp.tool_calls:
                    assistant_msg["tool_calls"] = [
                        {
                            "id": tc.call_id,
                            "type": "function",
                            "function": {"name": tc.tool_name, "arguments": tc.arguments},
                        }
                        for tc in turn_resp.tool_calls
                    ]
                messages.append(assistant_msg)

            # No tool calls proposed -> check for empty response vs legitimate terminal decision
            if not turn_resp.tool_calls:
                stripped_content = turn_resp.content.strip()
                if not stripped_content:
                    if empty_retries < max_empty_retries:
                        empty_retries += 1
                        enable_thinking = False
                        messages.append(
                            {
                                "role": "user",
                                "content": (
                                    "Your previous response was empty with no tool calls. "
                                    "Either call the required registered tools now or return a concise JSON object "
                                    'with keys {"final_status": "AWAITING_HUMAN|DEGRADED|COMPLETED|FAILED", "summary": "..."}.'
                                ),
                            }
                        )
                        continue
                    degraded = True
                    has_tool_failure = True
                    model_final_status = "FAILED"
                    final_summary = (
                        "EMPTY_MODEL_RESPONSE: MASTER returned no tool calls and empty content after retry."
                    )
                    await self._emit(
                        execution_id=execution_id,
                        grievance_id=grievance_id,
                        stage="master_orchestration",
                        event_type="master_empty_response",
                        status="FAILED",
                        domain=working_ctx.get("domain"),
                        output_payload={
                            "turn_no": turn_no,
                            "empty_retries": empty_retries,
                            "thinking_enabled": enable_thinking,
                        },
                        error_detail=final_summary,
                    )
                    break
                try:
                    parsed = json.loads(stripped_content)
                    if isinstance(parsed, dict):
                        model_final_status = _extract_model_final_status(parsed)
                        if model_final_status == "AWAITING_HUMAN":
                            hitl_required = True
                        final_summary = str(parsed.get("summary") or parsed.get("reason") or stripped_content[:400])
                        model_skips = parsed.get("skipped_tools")
                        if isinstance(model_skips, dict):
                            for k, v in model_skips.items():
                                if k not in completed_tools and k not in invoked_tools:
                                    skipped_tools[str(k)] = str(v)[:200]
                    else:
                        final_summary = stripped_content[:400]
                except ValueError:
                    final_summary = stripped_content[:400]
                break

            batch_id = f"batch-{uuid.uuid4().hex[:10]}"
            proposed_names = {tc.tool_name for tc in turn_resp.tool_calls}

            # Partition same-turn proposals into dependency waves so that if Qwen3 proposes
            # e.g. [classification, case_memory, duplicate_detection] together, Wave 1 runs
            # `classification` first and Wave 2 re-validates & runs dependent tools AFTER
            # `classification` completes (preserving full OPA/dependency guardrails without
            # wasting an extra LLM turn).
            wave1_calls: list[ToolCallProposal] = []
            wave2_calls: list[ToolCallProposal] = []
            for tc in turn_resp.tool_calls:
                spec_peek = self._registry.get(tc.tool_name)
                if spec_peek is not None and any(
                    (dep not in completed_tools and dep in proposed_names)
                    for dep in spec_peek.dependencies
                ):
                    wave2_calls.append(tc)
                else:
                    wave1_calls.append(tc)

            waves = [w for w in (wave1_calls, wave2_calls) if w]
            for wave_idx, wave_calls in enumerate(waves, start=1):
                parallel_group: list[tuple[ToolSpec, ToolCallProposal, dict[str, Any]]] = []
                sequential_group: list[tuple[ToolSpec, ToolCallProposal, dict[str, Any]]] = []

                # Validate EVERY proposed tool call against allowlist, schema, deps, preconditions, OPA
                for tc in wave_calls:
                    if self._opa_client is not None or self._session_factory is not None:
                        outcome = await self._registry.validate_call_with_opa(
                            tool_name=tc.tool_name,
                            arguments=tc.arguments,
                            context=working_ctx,
                            completed_tools=completed_tools,
                            opa_client=self._opa_client,
                            session_factory=self._session_factory,
                            execution_id=execution_id,
                            call_id=tc.call_id,
                            opa_state=opa_state,
                        )
                    else:
                        outcome = self._registry.validate_call(
                            tool_name=tc.tool_name,
                            arguments=tc.arguments,
                            context=working_ctx,
                            completed_tools=completed_tools,
                            opa_state=opa_state,
                        )
                    if not outcome.allowed or outcome.spec is None:
                        now = time.monotonic()
                        rec = ToolInvocationRecord(
                            call_id=tc.call_id,
                            batch_id=batch_id,
                            turn_no=turn_no,
                            tool_name=tc.tool_name,
                            stage=outcome.spec.stage if outcome.spec else "guardrail",
                            status="BLOCKED" if outcome.status != "UNKNOWN_TOOL" else "FAILED",
                            execution_mode="GUARDRAIL",
                            started_at_monotonic=now,
                            ended_at_monotonic=now,
                            duration_ms=0,
                            attempts=0,
                            reason=outcome.reason,
                            arguments=outcome.sanitized_arguments,
                            error=outcome.reason,
                        )
                        records.append(rec)
                        await self._emit(
                            execution_id=execution_id,
                            grievance_id=grievance_id,
                            stage=rec.stage,
                            event_type="tool_call_blocked",
                            status=rec.status,
                            domain=working_ctx.get("domain"),
                            output_payload={
                                "call_id": tc.call_id,
                                "batch_id": batch_id,
                                "tool_name": tc.tool_name,
                                "reason": outcome.reason,
                            },
                        )
                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": tc.call_id,
                                "name": tc.tool_name,
                                "content": json.dumps(
                                    {
                                        "call_id": tc.call_id,
                                        "tool_name": tc.tool_name,
                                        "status": rec.status,
                                        "reason": outcome.reason,
                                    }
                                ),
                            }
                        )
                        continue

                    if outcome.spec.concurrency_safe:
                        parallel_group.append((outcome.spec, tc, outcome.sanitized_arguments))
                    else:
                        sequential_group.append((outcome.spec, tc, outcome.sanitized_arguments))

                turn_results: list[ToolInvocationRecord] = []

                # Execute independent concurrency-safe tools concurrently with bounded semaphore
                if parallel_group:
                    mode_label = "PARALLEL" if len(parallel_group) > 1 else "SEQUENTIAL"
                    batch_meta = {
                        "batch_id": batch_id,
                        "turn_no": turn_no,
                        "wave": wave_idx,
                        "mode": mode_label,
                        "tools": [spec.name for spec, _, _ in parallel_group],
                    }
                    parallel_batches.append(batch_meta)

                    async def _bounded_run(
                        spec: ToolSpec, tc: ToolCallProposal, sargs: dict[str, Any]
                    ) -> ToolInvocationRecord:
                        async with semaphore:
                            return await self._execute_single_tool(
                                spec=spec,
                                proposal=tc,
                                sanitized_args=sargs,
                                context=working_ctx,
                                execution_id=execution_id,
                                grievance_id=grievance_id,
                                turn_no=turn_no,
                                batch_id=batch_id,
                                execution_mode=mode_label,
                            )

                    results = await asyncio.gather(
                        *(_bounded_run(s, t, a) for s, t, a in parallel_group),
                        return_exceptions=False,
                    )
                    turn_results.extend(results)

                # Execute dependent / side-effecting tools sequentially
                for spec, tc, sargs in sequential_group:
                    rec = await self._execute_single_tool(
                        spec=spec,
                        proposal=tc,
                        sanitized_args=sargs,
                        context=working_ctx,
                        execution_id=execution_id,
                        grievance_id=grievance_id,
                        turn_no=turn_no,
                        batch_id=batch_id,
                        execution_mode="SEQUENTIAL",
                    )
                    turn_results.append(rec)

                # Process results, update context & OPA/HITL state, return exact call_id responses
                for rec in turn_results:
                    records.append(rec)
                    if rec.tool_name not in invoked_tools:
                        invoked_tools.append(rec.tool_name)
                    if rec.status in {"COMPLETED", "NOT_APPLICABLE"}:
                        completed_tools.add(rec.tool_name)
                    if rec.status in {"FAILED", "TIMEOUT", "DEGRADED"}:
                        degraded = True
                        has_tool_failure = True
                    if rec.status == "AWAITING_HUMAN":
                        hitl_required = True
                    if rec.tool_name == "classification":
                        if rec.output.get("domain"):
                            working_ctx["domain"] = rec.output["domain"]
                        if rec.output.get("subcategory"):
                            working_ctx["subcategory"] = rec.output["subcategory"]
                        clf_obj = rec.output.get("classification") or {}
                        if isinstance(clf_obj, dict):
                            if clf_obj.get("confidence") is not None:
                                working_ctx["classification_confidence"] = float(clf_obj["confidence"])
                            if clf_obj.get("status"):
                                working_ctx["classification_status"] = str(clf_obj["status"])
                            if (
                                bool(clf_obj.get("human_review_required"))
                                or bool(rec.output.get("human_review_required"))
                                or str(clf_obj.get("status") or "").upper()
                                in {"RESTRICTED_REVIEW", "UNCERTAIN", "REQUIRES_CLARIFICATION", "OUT_OF_SCOPE"}
                            ):
                                hitl_required = True
                    if rec.tool_name == "department_routing":
                        if rec.output.get("human_review_required") or rec.output.get("jurisdiction_mismatch"):
                            hitl_required = True
                    if rec.tool_name == "policy_opa":
                        opa_state = rec.output
                        working_ctx["opa_state"] = opa_state
                        opa_act = str(rec.output.get("action_authorization_status") or "").upper()
                        opa_st = str(rec.output.get("status") or "").upper()
                        if opa_act == "DENIED" or opa_st == "BLOCKED":
                            opa_denied = True
                        if opa_st in {"FAILED", "POLICY_EVALUATION_FAILED", "TIMEOUT"}:
                            opa_failed = True
                            degraded = True
                        if rec.output.get("human_review_required"):
                            hitl_required = True
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": rec.call_id,
                            "name": rec.tool_name,
                            "content": json.dumps(
                                {
                                    "call_id": rec.call_id,
                                    "batch_id": rec.batch_id,
                                    "tool_name": rec.tool_name,
                                    "status": rec.status,
                                    "duration_ms": rec.duration_ms,
                                    "attempts": rec.attempts,
                                    "output": compact_tool_output_for_llm(rec.tool_name, rec.output),
                                    "error": rec.error,
                                },
                                default=str,
                            ),
                        }
                    )

            if hitl_required and final_status == "COMPLETED":
                final_status = "AWAITING_HUMAN"
        else:
            max_turns_exceeded = True
            degraded = True
            final_summary = f"MASTER reached max_turns={self._max_turns} safety limit."

        # Record any uninvoked registered tools honestly as NOT_INVOKED (never as successful)
        for spec in self._registry.all_specs():
            if spec.name not in invoked_tools and spec.name not in completed_tools:
                skipped_tools.setdefault(spec.name, "Not selected by MASTER for this grievance.")

        final_status = derive_final_status(
            model_final_status=model_final_status,
            hitl_required=hitl_required,
            degraded=degraded,
            opa_denied=opa_denied,
            opa_failed=opa_failed,
            max_turns_exceeded=max_turns_exceeded,
            has_tool_failure=has_tool_failure,
        )

        await self._emit(
            execution_id=execution_id,
            grievance_id=grievance_id,
            stage="master_orchestration",
            event_type="master_decision_completed",
            status=final_status,
            domain=working_ctx.get("domain"),
            output_payload={
                "final_status": final_status,
                "turns_executed": turns_executed,
                "empty_retries": empty_retries,
                "thinking_enabled": enable_thinking,
                "capabilities": self._capabilities.to_metadata(),
                "invoked_tools": invoked_tools,
                "skipped_tools": {k: {"status": "NOT_INVOKED", "reason": v} for k, v in skipped_tools.items()},
                "parallel_batches": parallel_batches,
                "summary": final_summary,
            },
        )

        return AutonomousMasterResult(
            execution_id=execution_id,
            grievance_id=grievance_id,
            final_status=final_status,
            final_summary=final_summary,
            turns_executed=turns_executed,
            thinking_enabled=enable_thinking,
            capabilities=self._capabilities.to_metadata(),
            invoked_tools=invoked_tools,
            skipped_tools=skipped_tools,
            parallel_batches=parallel_batches,
            invocation_records=records,
            degraded=degraded,
            hitl_required=hitl_required,
        )
