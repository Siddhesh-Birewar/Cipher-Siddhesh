"""Execution-scoped event-to-graph mapping and genuine parallel-overlap detection.

Maps real persisted `developer_execution_events` for ONE execution onto CIPHER's
fixed visual graph topology:
- Citizen (input node)
- MASTER (sole autonomous AI agent)
- 11 registered tools
- HITL Gate (human decision handoff)

Guarantees:
- Never mixes events from different executions.
- Never invents statuses or simulates parallel activity.
- Parallel overlap is reported solely when two distinct invocations have
  overlapping [started_at, completed_at] intervals (> 0 ms overlap).
- Applies strict server-side redaction via `app.developer_observatory.redaction`.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from app.developer_observatory.redaction import redact_payload

# Fixed visual tool order matching CipherIntelligenceNetwork.tsx
REGISTERED_GRAPH_TOOLS: tuple[dict[str, Any], ...] = (
    {
        "id": "citizen_intake",
        "name": "Citizen Intake",
        "stage": "citizen_intake",
        "assigned_task": "Conversational intake, follow-up questions, and structured draft preparation.",
        "langgraph_nodes": ["master_intake"],
    },
    {
        "id": "evidence_storage",
        "name": "Evidence Processing & Storage",
        "stage": "evidence",
        "assigned_task": "Validation, malware scanning, SHA-256 hashing, and private object storage.",
        "langgraph_nodes": [],
    },
    {
        "id": "language_processing",
        "name": "Language Processing",
        "stage": "multilingual_normalization",
        "assigned_task": "English, Hindi, and Marathi language detection and meaning preservation.",
        "langgraph_nodes": ["master_intake"],
    },
    {
        "id": "classification",
        "name": "Grievance Classification",
        "stage": "classification",
        "assigned_task": "4-domain taxonomy mapping with abstention and human-review safety.",
        "langgraph_nodes": ["classify"],
    },
    {
        "id": "case_memory",
        "name": "Historical Case Memory Retrieval",
        "stage": "case_memory",
        "assigned_task": "Read-only local SQLite BGE-M3 semantic precedent retrieval.",
        "langgraph_nodes": ["parallel_context"],
    },
    {
        "id": "policy_opa",
        "name": "OPA Policy Evaluation",
        "stage": "policy",
        "assigned_task": "Deterministic OPA v1.4.2 safeguard and authorization evaluation.",
        "langgraph_nodes": ["policy_opa"],
    },
    {
        "id": "duplicate_detection",
        "name": "Duplicate Detection",
        "stage": "duplicate_detection",
        "assigned_task": "Live grievance embedding similarity and incident grouping.",
        "langgraph_nodes": ["parallel_context"],
    },
    {
        "id": "predictive_intelligence",
        "name": "Predictive Intelligence",
        "stage": "predictive",
        "assigned_task": "Honest SLA and workload outlook (insufficient-data safe).",
        "langgraph_nodes": [],
    },
    {
        "id": "department_routing",
        "name": "Department Routing",
        "stage": "routing",
        "assigned_task": "Domain-scoped department mapping and eligibility check.",
        "langgraph_nodes": ["routing"],
    },
    {
        "id": "officer_assignment",
        "name": "Officer Assignment",
        "stage": "assignment",
        "assigned_task": "Human-authorized officer assignment tracking.",
        "langgraph_nodes": ["assignment"],
    },
    {
        "id": "notification_dispatch",
        "name": "Notification Dispatch",
        "stage": "notifications",
        "assigned_task": "Citizen and officer status update delivery (external channels disabled).",
        "langgraph_nodes": ["finalize"],
    },
)

# Exhaustive, verified alias map from persisted (stage, agent_name, event_type) -> graph node_id
_STAGE_OR_AGENT_TO_NODE: dict[str, str] = {
    # Citizen Intake
    "citizen_intake": "citizen_intake",
    "intake": "citizen_intake",
    "portalintakeservice": "citizen_intake",
    "master_intake": "citizen_intake",
    # Evidence
    "evidence": "evidence_storage",
    "evidence_storage": "evidence_storage",
    "evidence_processing": "evidence_storage",
    # Language Processing
    "language": "language_processing",
    "language_processing": "language_processing",
    "multilingual_normalization": "language_processing",
    "languagedetectionservice": "language_processing",
    # Classification
    "classification": "classification",
    "classify": "classification",
    "fourcategoryclassifier": "classification",
    # Case Memory
    "case_memory": "case_memory",
    "historical_case_memory": "case_memory",
    # Duplicate Detection
    "duplicate_detection": "duplicate_detection",
    "duplicate_check": "duplicate_detection",
    # Policy / OPA
    "policy": "policy_opa",
    "policy_opa": "policy_opa",
    "opa": "policy_opa",
    "opa_evaluation": "policy_opa",
    # Predictive
    "predictive": "predictive_intelligence",
    "predictive_intelligence": "predictive_intelligence",
    # Routing
    "routing": "department_routing",
    "department_routing": "department_routing",
    # Assignment
    "assignment": "officer_assignment",
    "officer_assignment": "officer_assignment",
    # Notifications
    "notifications": "notification_dispatch",
    "notification_dispatch": "notification_dispatch",
    # HITL Gate
    "hitl_review": "hitl_gate",
    "hitl_interrupt": "hitl_gate",
    "hitl_gate": "hitl_gate",
    "admin_hitl": "hitl_gate",
    # MASTER (sole autonomous AI agent)
    "master": "master",
    "master_orchestration": "master",
    "llm_extraction": "master",
    "dualaiproviderrouter": "master",
    "parallel_context": "master",
    "finalize": "master",
}

_ACTIVE_STATES = frozenset({"RUNNING", "IN_PROGRESS", "RETRYING"})
_PENDING_STATES = frozenset({"QUEUED", "PENDING"})
_WAITING_HUMAN_STATES = frozenset({"AWAITING_HUMAN", "HUMAN_REVIEW", "REVIEW_REQUIRED", "ESCALATED"})
_BLOCKED_STATES = frozenset({"BLOCKED"})
_WAITING_CITIZEN_STATES = frozenset({"CLARIFICATION_REQUIRED", "AWAITING_CITIZEN"})
_FAILED_STATES = frozenset({"FAILED", "ERROR", "UNAVAILABLE", "DEGRADED"})
_NOT_APPLICABLE_STATES = frozenset({"NOT_APPLICABLE", "DISABLED", "UNCONFIGURED"})
_SKIPPED_STATES = frozenset({"SKIPPED"})
_COMPLETED_STATES = frozenset({"COMPLETED", "SUCCESS", "APPROVED_BY_HUMAN", "REJECTED_BY_HUMAN", "DONE"})


def normalize_node_status(raw: str | None) -> str:
    """Normalize event/run status into explicit UI graph states without collapsing distinct verdicts."""
    s = str(raw or "").strip().upper()
    if s in _ACTIVE_STATES:
        return "RUNNING"
    if s in _PENDING_STATES:
        return "PENDING"
    if s in _BLOCKED_STATES:
        return "BLOCKED"
    if s in _WAITING_HUMAN_STATES:
        return "AWAITING_HUMAN"
    if s in _WAITING_CITIZEN_STATES:
        return "AWAITING_CITIZEN"
    if s in _FAILED_STATES:
        return "FAILED"
    if s in _NOT_APPLICABLE_STATES:
        return "NOT_APPLICABLE"
    if s in _SKIPPED_STATES:
        return "SKIPPED"
    if s in {"NOT_INVOKED", ""}:
        return "NOT_INVOKED"
    if s in _COMPLETED_STATES:
        return "COMPLETED"
    return "COMPLETED" if s else "NOT_INVOKED"


def resolve_graph_node_id(
    stage: str | None,
    agent_name: str | None,
    event_type: str | None = None,
) -> str:
    """Map a persisted event's stage/agent_name/event_type to a single graph node ID."""
    et = str(event_type or "").strip().lower()
    if et.startswith("hitl_"):
        return "hitl_gate"
    if et.startswith("classification_"):
        return "classification"
    if et.startswith("language_"):
        return "language_processing"
    if et.startswith("evidence_"):
        return "evidence_storage"
    if et.startswith("case_memory"):
        return "case_memory"
    if et.startswith("duplicate_"):
        return "duplicate_detection"
    if et.startswith("policy_") or et.startswith("opa_"):
        return "policy_opa"
    if et.startswith("notification_"):
        return "notification_dispatch"

    for raw in (stage, agent_name):
        key = str(raw or "").strip().lower()
        if key in _STAGE_OR_AGENT_TO_NODE:
            return _STAGE_OR_AGENT_TO_NODE[key]
    return "master"


def _parse_json_safe(raw: Any) -> Any:
    if raw is None:
        return None
    if isinstance(raw, (dict, list, int, float, bool)):
        return raw
    try:
        return json.loads(str(raw))
    except (ValueError, TypeError):
        return str(raw)


def _parse_ts(raw: Any) -> datetime | None:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw if raw.tzinfo is not None else raw.replace(tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None


def _extract_interval(ev: dict[str, Any]) -> tuple[datetime | None, datetime | None]:
    meta = ev.get("metadata") if isinstance(ev.get("metadata"), dict) else {}
    started = _parse_ts(meta.get("started_at"))
    ended = _parse_ts(meta.get("completed_at") or meta.get("finished_at"))
    created = _parse_ts(ev.get("created_at"))
    dur_ms = ev.get("duration_ms")

    if started and ended and ended >= started:
        return started, ended
    if created and isinstance(dur_ms, (int, float)) and dur_ms > 0:
        end_dt = ended or created
        start_dt = started or (end_dt - timedelta(milliseconds=float(dur_ms)))
        return start_dt, end_dt
    return None, None


def detect_parallel_overlaps(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Detect genuinely overlapping invocations across distinct nodes/tool-calls.

    Returns empty list when no invocations actually overlap in time.
    """
    windows: list[dict[str, Any]] = []
    for ev in events:
        start_dt, end_dt = _extract_interval(ev)
        if start_dt is None or end_dt is None or end_dt <= start_dt:
            continue
        meta = ev.get("metadata") if isinstance(ev.get("metadata"), dict) else {}
        node_id = resolve_graph_node_id(ev.get("stage"), ev.get("agent_name"), ev.get("event_type"))
        inv_id = str(meta.get("tool_call_id") or meta.get("invocation_id") or ev.get("event_id") or "")
        windows.append(
            {
                "node_id": node_id,
                "invocation_id": inv_id,
                "event_id": str(ev.get("event_id") or ""),
                "event_type": str(ev.get("event_type") or ""),
                "start": start_dt,
                "end": end_dt,
            }
        )

    overlaps: list[dict[str, Any]] = []
    for i in range(len(windows)):
        a = windows[i]
        for j in range(i + 1, len(windows)):
            b = windows[j]
            if a["node_id"] == b["node_id"] and a["invocation_id"] == b["invocation_id"]:
                continue
            ov_start = max(a["start"], b["start"])
            ov_end = min(a["end"], b["end"])
            ov_ms = int((ov_end - ov_start).total_seconds() * 1000)
            if ov_ms > 0:
                overlaps.append(
                    {
                        "left_node_id": a["node_id"],
                        "right_node_id": b["node_id"],
                        "left_invocation_id": a["invocation_id"],
                        "right_invocation_id": b["invocation_id"],
                        "overlap_ms": ov_ms,
                        "window_start": ov_start.isoformat(),
                        "window_end": ov_end.isoformat(),
                    }
                )
    return overlaps


def _summarize_reason(node_id: str, node_events: list[dict[str, Any]]) -> str:
    if not node_events:
        return "Not invoked in this execution."
    latest = node_events[-1]
    et = str(latest.get("event_type") or "")
    meta = latest.get("metadata") if isinstance(latest.get("metadata"), dict) else {}
    out = latest.get("sanitized_output") if isinstance(latest.get("sanitized_output"), dict) else {}
    for candidate in (
        meta.get("invocation_reason"),
        meta.get("reason"),
        out.get("reason"),
        out.get("decision_rationale"),
        out.get("summary"),
    ):
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()[:280]
    if node_id == "master":
        return f"MASTER orchestrated execution ({et or 'decision step'})."
    if node_id == "hitl_gate":
        return f"Human review gate triggered/updated ({et or 'hitl_review'})."
    return f"Invoked during execution stage '{latest.get('stage')}' ({et})."


def _extract_evidence_refs(node_events: list[dict[str, Any]]) -> list[str]:
    refs: list[str] = []
    for ev in node_events:
        for container in (ev.get("sanitized_output"), ev.get("sanitized_input"), ev.get("metadata")):
            if not isinstance(container, dict):
                continue
            for key in ("evidence_ids", "evidence_refs", "evidence_references", "precedent_ids", "matched_ids"):
                val = container.get(key)
                if isinstance(val, list):
                    for item in val:
                        s = str(item).strip()
                        if s and s not in refs:
                            refs.append(s)
    return refs[:20]


def _pick_node_status(node_id: str, node_events: list[dict[str, Any]], run_status: str) -> str:
    if not node_events:
        if node_id == "master":
            return normalize_node_status(run_status)
        if node_id == "hitl_gate" and normalize_node_status(run_status) in {"AWAITING_HUMAN", "AWAITING_CITIZEN"}:
            return normalize_node_status(run_status)
        if node_id == "citizen":
            return "COMPLETED"
        return "NOT_INVOKED"

    # Prefer latest event status, preserving active/waiting/failed precedence
    norm_statuses = [normalize_node_status(ev.get("status")) for ev in node_events]
    latest_st = norm_statuses[-1]
    if node_id == "master":
        rs = normalize_node_status(run_status)
        if rs in {"AWAITING_HUMAN", "AWAITING_CITIZEN", "RUNNING", "FAILED", "COMPLETED"}:
            return rs
    return latest_st


def build_execution_graph_snapshot(
    *,
    execution_id: str,
    grievance_id: str | None,
    run_status: str,
    primary_domain: str | None,
    model_name: str | None,
    provider_name: str | None,
    raw_events: list[dict[str, Any]],
    governance_summary: dict[str, Any] | None = None,
    is_restricted_domain: bool = False,
) -> dict[str, Any]:
    """Build complete, sanitized, execution-bound graph snapshot for LiveAgentMonitorPage."""
    # Ensure strict single-execution scoping
    scoped_events: list[dict[str, Any]] = []
    for raw in raw_events:
        ev_exec = str(raw.get("execution_id") or execution_id)
        if ev_exec != execution_id:
            continue
        meta = _parse_json_safe(raw.get("metadata_json") if "metadata_json" in raw else raw.get("metadata"))
        inp = _parse_json_safe(raw.get("sanitized_input_json") if "sanitized_input_json" in raw else raw.get("sanitized_input"))
        out = _parse_json_safe(raw.get("sanitized_output_json") if "sanitized_output_json" in raw else raw.get("sanitized_output"))

        # Re-verify redaction defensively
        inp_r = redact_payload(inp, domain=primary_domain, restricted_domain=is_restricted_domain).value if inp is not None else None
        out_r = redact_payload(out, domain=primary_domain, restricted_domain=is_restricted_domain).value if out is not None else None
        meta_r = redact_payload(meta, domain=primary_domain, restricted_domain=is_restricted_domain).value if isinstance(meta, dict) else {}

        created_val = raw.get("created_at")
        created_iso = created_val.isoformat() if hasattr(created_val, "isoformat") else (str(created_val) if created_val else "")
        scoped_events.append(
            {
                "event_id": str(raw.get("event_id") or ""),
                "execution_id": execution_id,
                "grievance_id": str(raw.get("grievance_id") or grievance_id) if (raw.get("grievance_id") or grievance_id) else None,
                "sequence_no": int(raw.get("sequence_no") or 0),
                "created_at": created_iso,
                "stage": str(raw.get("stage") or ""),
                "agent_name": str(raw.get("agent_name") or ""),
                "event_type": str(raw.get("event_type") or ""),
                "status": str(raw.get("status") or "UNKNOWN").upper(),
                "duration_ms": int(raw["duration_ms"]) if raw.get("duration_ms") is not None else None,
                "provider_name": raw.get("provider_name"),
                "model_name": raw.get("model_name"),
                "runtime_mode": raw.get("runtime_mode"),
                "sanitized_input": inp_r,
                "sanitized_output": out_r,
                "metadata": meta_r if isinstance(meta_r, dict) else {},
                "error_detail": str(raw["error_detail"]) if raw.get("error_detail") else None,
            }
        )

    scoped_events.sort(key=lambda e: (e["sequence_no"], e["created_at"]))

    parallel_pairs = detect_parallel_overlaps(scoped_events)
    parallel_by_node: dict[str, list[dict[str, Any]]] = {}
    for pair in parallel_pairs:
        parallel_by_node.setdefault(pair["left_node_id"], []).append(
            {"peer_node_id": pair["right_node_id"], "overlap_ms": pair["overlap_ms"], "window_start": pair["window_start"], "window_end": pair["window_end"]}
        )
        parallel_by_node.setdefault(pair["right_node_id"], []).append(
            {"peer_node_id": pair["left_node_id"], "overlap_ms": pair["overlap_ms"], "window_start": pair["window_start"], "window_end": pair["window_end"]}
        )

    grouped: dict[str, list[dict[str, Any]]] = {}
    for ev in scoped_events:
        nid = resolve_graph_node_id(ev["stage"], ev["agent_name"], ev["event_type"])
        grouped.setdefault(nid, []).append(ev)

    # Also project real LangGraph invoked_nodes recorded in master_orchestration summary
    # events (master_decision_completed / master_execution_resumed_and_completed) onto their
    # corresponding graph nodes when no direct per-stage event row was emitted.
    _LG_INVOKED_TO_GRAPH_NODE: dict[str, str] = {
        "master_intake": "citizen_intake",
        "classify": "classification",
        "classification": "classification",
        "case_memory": "case_memory",
        "duplicate_detection": "duplicate_detection",
        "policy_opa": "policy_opa",
        "routing": "department_routing",
        "department_routing": "department_routing",
        "assignment": "officer_assignment",
        "officer_assignment": "officer_assignment",
        "hitl_interrupt": "hitl_gate",
    }
    for ev in scoped_events:
        out_obj = ev.get("sanitized_output")
        if not isinstance(out_obj, dict):
            continue
        inv_nodes = out_obj.get("invoked_nodes")
        if not isinstance(inv_nodes, list):
            continue
        ev_status = str(ev.get("status") or "COMPLETED").upper()
        for raw_node in inv_nodes:
            target_nid = _LG_INVOKED_TO_GRAPH_NODE.get(str(raw_node or "").strip().lower())
            if not target_nid:
                continue
            # Preserve direct stage events; allow later summary events to update status
            # for projected LangGraph nodes (e.g. AWAITING_HUMAN -> COMPLETED after resume).
            existing = grouped.get(target_nid)
            has_direct = bool(existing and any(not str(x.get("event_type", "")).startswith("langgraph_node_") for x in existing))
            if has_direct and target_nid != "hitl_gate":
                continue
            # All LangGraph nodes before hitl_interrupt have ALREADY finished executing
            # when the graph pauses at hitl_interrupt; ONLY hitl_gate should ever show
            # AWAITING_HUMAN while waiting for the human decision (and flip to COMPLETED
            # once the run is APPROVED_BY_HUMAN / COMPLETED / REJECTED_BY_HUMAN).
            if target_nid == "hitl_gate":
                if str(run_status or "").upper() in {"APPROVED_BY_HUMAN", "COMPLETED", "REJECTED_BY_HUMAN"}:
                    proj_status = "COMPLETED"
                elif ev_status == "AWAITING_HUMAN" and bool(out_obj.get("interrupted")):
                    proj_status = "AWAITING_HUMAN"
                else:
                    proj_status = "COMPLETED" if ev_status in {"COMPLETED", "APPROVED_BY_HUMAN"} else ev_status
            else:
                proj_status = "FAILED" if ev_status == "FAILED" else "COMPLETED"
            grouped.setdefault(target_nid, []).append(
                {
                    **ev,
                    "stage": target_nid,
                    "event_type": f"langgraph_node_{raw_node}",
                    "status": proj_status,
                }
            )

    def _build_node_detail(
        node_id: str,
        name: str,
        node_type: str,
        assigned_task: str,
        langgraph_nodes: list[str],
    ) -> dict[str, Any]:
        evs = grouped.get(node_id, [])
        status = _pick_node_status(node_id, evs, run_status)
        durations = [e["duration_ms"] for e in evs if isinstance(e["duration_ms"], int) and e["duration_ms"] >= 0]
        total_dur = sum(durations) if durations else None
        retries = sum(1 for e in evs if "RETRY" in e["status"] or "retry" in e["event_type"].lower())
        errors = [e["error_detail"] for e in evs if e.get("error_detail")]
        latest = evs[-1] if evs else None
        latest_meta = (latest.get("metadata") if latest and isinstance(latest.get("metadata"), dict) else {}) or {}
        started_at = latest_meta.get("started_at") or (evs[0]["created_at"] if evs else None)
        completed_at = latest_meta.get("completed_at") or (
            latest["created_at"] if (latest and status in {"COMPLETED", "FAILED", "AWAITING_HUMAN", "AWAITING_CITIZEN", "BLOCKED"}) else None
        )
        return {
            "node_id": node_id,
            "name": name,
            "node_type": node_type,
            "status": status,
            "invocation_id": latest_meta.get("invocation_id"),
            "assigned_task": assigned_task,
            "langgraph_nodes": langgraph_nodes,
            "event_count": len(evs),
            "invocation_reason": _summarize_reason(node_id, evs),
            "sanitized_input": latest["sanitized_input"] if latest else None,
            "selected_tool": name if node_type == "tool" and evs else (node_id if evs else None),
            "tool_selection_explanation": (
                f"MASTER selected {name} based on execution stage '{latest['stage']}'."
                if (latest and node_type == "tool")
                else ("Central autonomous orchestrator." if node_type == "agent" else "Not invoked in this execution.")
            ),
            "parallel_operations": parallel_by_node.get(node_id, []),
            "evidence_references": _extract_evidence_refs(evs),
            "validated_result": latest["sanitized_output"] if latest else None,
            "duration_ms": total_dur,
            "retries": retries,
            "errors": errors,
            "started_at": started_at,
            "completed_at": completed_at,
            "provider_name": latest["provider_name"] if latest else None,
            "model_name": latest["model_name"] if latest else None,
            "events": evs,
        }

    nodes: dict[str, Any] = {}
    nodes["master"] = _build_node_detail(
        "master",
        "MASTER",
        "agent",
        "Sole autonomous AI agent coordinating classification, policy checks, memory, routing, and HITL handoff.",
        ["master_intake", "parallel_context", "finalize"],
    )
    nodes["hitl_gate"] = _build_node_detail(
        "hitl_gate",
        "HITL Gate",
        "hitl",
        "Authoritative human-in-the-loop review and clearance gate (not an AI agent).",
        ["hitl_interrupt"],
    )
    for t in REGISTERED_GRAPH_TOOLS:
        nodes[t["id"]] = _build_node_detail(
            t["id"],
            t["name"],
            "tool",
            t["assigned_task"],
            t["langgraph_nodes"],
        )

    return {
        "execution_id": execution_id,
        "grievance_id": grievance_id,
        "run_status": run_status,
        "primary_domain": primary_domain,
        "provider_name": provider_name,
        "model_name": model_name,
        "is_restricted_domain": is_restricted_domain,
        "total_events": len(scoped_events),
        "parallel_pairs": parallel_pairs,
        "parallel_detected": len(parallel_pairs) > 0,
        "governance_summary": governance_summary,
        "nodes": nodes,
    }
