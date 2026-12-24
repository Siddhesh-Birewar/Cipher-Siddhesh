"""Query, artifact extraction, real system health, and DB-backed SSE streaming for Developer Observatory."""

from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from fastapi import HTTPException, Request, status
from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.db.models import DeveloperExecutionEventRecord, DeveloperExecutionRunRecord
from app.developer_observatory.redaction import redact_payload
from app.developer_observatory.schemas import (
    ArtifactTabPayload,
    ComponentHealthStatus,
    DecisionExplanationItem,
    DeveloperHealthResponse,
    ExecutionArtifactsResponse,
    ExecutionEventOut,
    ExecutionListResponse,
    ExecutionRunDetail,
    ExecutionRunSummary,
    ExecutionStatsSummary,
    ExecutionTraceInfo,
    PipelineStageSummary,
    iso_or_none,
)

CANONICAL_PIPELINE_STAGES: tuple[tuple[str, str], ...] = (
    ("citizen_intake", "Citizen Intake"),
    ("multilingual_normalization", "Multilingual & Modality Normalization"),
    ("llm_extraction", "LLM Extraction & Inference"),
    ("classification", "Four-Category Classification"),
    ("case_memory", "Case Memory (RAG)"),
    ("policy_enforcement", "Policy & OPA Enforcement"),
    ("duplicate_detection", "Duplicate Detection & Grouping"),
    ("predictive_intelligence", "Predictive Intelligence & SLA"),
    ("department_routing", "Department Routing"),
    ("assignment_check", "Officer Assignment"),
)

ARTIFACT_LABELS: dict[str, str] = {
    "LLM_INPUT": "LLM Input",
    "RAW_MODEL_RESPONSE_REDACTED": "Raw Model Response (Redacted)",
    "PARSED_JSON": "Parsed JSON",
    "VALIDATED_GRIEVANCE": "Validated Grievance",
    "POLICY_RESULT": "Policy Result",
    "CASE_MEMORY_RESULT": "Case Memory Result",
    "DUPLICATE_RESULT": "Duplicate Result",
    "PREDICTIVE_RESULT": "Predictive Result",
    "ROUTING_DECISION": "Routing Decision",
    "ASSIGNMENT_RESULT": "Assignment Result",
}

ARTIFACT_ORDER: tuple[str, ...] = tuple(ARTIFACT_LABELS.keys())

_STAGE_TO_DEFAULT_ARTIFACT: dict[str, str] = {
    "policy_enforcement": "POLICY_RESULT",
    "case_memory": "CASE_MEMORY_RESULT",
    "duplicate_detection": "DUPLICATE_RESULT",
    "predictive_intelligence": "PREDICTIVE_RESULT",
    "department_routing": "ROUTING_DECISION",
    "assignment_check": "ASSIGNMENT_RESULT",
}

_STATUS_PRIORITY = {
    "FAILED": 100,
    "BLOCKED": 95,
    "DEGRADED": 90,
    "AWAITING_HUMAN": 80,
    "COMPLETED": 70,
    "NOT_APPLICABLE": 60,
    "SKIPPED": 50,
    "RUNNING": 40,
    "WAITING": 10,
}


def _safe_json_load(raw: str | None) -> Any:
    if not raw:
        return None
    try:
        return json.loads(raw)
    except Exception:
        return raw


def _event_to_out(evt: DeveloperExecutionEventRecord, *, restricted_domain: bool) -> ExecutionEventOut:
    raw_in = _safe_json_load(evt.sanitized_input_json)
    raw_out = _safe_json_load(evt.sanitized_output_json)
    meta = _safe_json_load(evt.metadata_json)
    if not isinstance(meta, dict):
        meta = {}

    # Defensive re-redaction on read
    in_clean = redact_payload(raw_in, restricted_domain=restricted_domain).value if raw_in is not None else None
    out_clean = redact_payload(raw_out, restricted_domain=restricted_domain).value if raw_out is not None else None

    return ExecutionEventOut(
        event_id=evt.event_id,
        execution_id=evt.execution_id,
        grievance_id=evt.grievance_id,
        sequence_no=evt.sequence_no,
        created_at=evt.created_at.isoformat() if evt.created_at else "",
        stage=evt.stage,
        agent_name=evt.agent_name,
        event_type=evt.event_type,
        status=evt.status,
        duration_ms=evt.duration_ms,
        provider_name=evt.provider_name,
        model_name=evt.model_name,
        runtime_mode=evt.runtime_mode,
        sanitized_input=in_clean,
        sanitized_output=out_clean,
        metadata=meta,
        error_detail=evt.error_detail,
    )


def _run_to_summary(run: DeveloperExecutionRunRecord, event_count: int = 0) -> ExecutionRunSummary:
    return ExecutionRunSummary(
        execution_id=run.execution_id,
        grievance_id=run.grievance_id,
        conversation_id=run.conversation_id,
        trace_id=run.trace_id,
        channel=run.channel,
        status=run.status,
        primary_domain=run.primary_domain,
        subcategory=run.subcategory,
        detected_language=run.detected_language,
        preferred_language=run.preferred_language,
        runtime_mode=run.runtime_mode,
        provider_name=run.provider_name,
        model_name=run.model_name,
        is_restricted_domain=bool(run.is_restricted_domain),
        event_count=event_count,
        created_at=run.created_at.isoformat() if run.created_at else "",
        updated_at=run.updated_at.isoformat() if run.updated_at else "",
        completed_at=iso_or_none(run.completed_at),
    )


def _build_stage_explanation(stage: str, latest: ExecutionEventOut | None) -> str | None:
    if latest is None:
        return None
    out = latest.sanitized_output if isinstance(latest.sanitized_output, dict) else {}
    if latest.error_detail:
        return latest.error_detail
    if stage == "citizen_intake":
        if latest.event_type == "grievance_registered":
            return f"Registered grievance {latest.grievance_id or ''} and queued post-registration agents."
        if latest.event_type == "validated_draft_updated":
            comp = out.get("completeness_status") or out.get("session_state") or "UPDATED"
            return f"Draft updated ({comp}). Next question field: {out.get('next_question_field') or 'none'}."
        return f"Event {latest.event_type} recorded via {latest.agent_name}."
    if stage == "multilingual_normalization":
        src = out.get("source_language") or out.get("transcription_language") or "unknown"
        pref = out.get("preferred_language") or "unknown"
        return f"Detected input language: {src}. Preferred response language: {pref}."
    if stage == "llm_extraction":
        prov = latest.provider_name or "unknown"
        model = latest.model_name or "unknown"
        if latest.status == "FAILED":
            return f"LLM call via {prov} ({model}) failed. No silent fallback applied."
        return f"Inference completed via {prov} ({model}) in {latest.duration_ms or 0} ms."
    if stage == "classification":
        cat = out.get("primary_category") or "unclassified"
        sub = out.get("subcategory")
        conf = out.get("classification_confidence")
        reason = out.get("classification_reason")
        parts = [f"Category: {cat}" + (f" / {sub}" if sub else "")]
        if conf is not None:
            parts.append(f"confidence {float(conf):.2f}")
        if reason:
            parts.append(str(reason)[:200])
        return " · ".join(parts)
    if stage == "case_memory":
        return str(out.get("status_reason") or out.get("retrieval_status") or f"Matches: {len(out.get('matches') or [])}")
    if stage == "policy_enforcement":
        cov = (out.get("coverage") or {}).get("status") if isinstance(out.get("coverage"), dict) else out.get("coverage_status")
        asm = (out.get("assessment") or {}).get("status") if isinstance(out.get("assessment"), dict) else out.get("assessment_status")
        act = (out.get("action_authorization") or {}).get("status") if isinstance(out.get("action_authorization"), dict) else out.get("action_status")
        return f"Coverage: {cov or 'unknown'} · Assessment: {asm or 'unknown'} · Action: {act or 'unknown'}"
    if stage == "duplicate_detection":
        dec = out.get("decision_status") or out.get("decision") or out.get("match_status")
        rel = out.get("relationship_type")
        root = out.get("root_incident_id")
        parts = [str(x) for x in (dec, rel, f"incident {root}" if root else None) if x]
        return " · ".join(parts) if parts else "Evaluated against existing live grievances."
    if stage == "predictive_intelligence":
        sla_risk = out.get("sla_risk") if isinstance(out.get("sla_risk"), dict) else {}
        cap = sla_risk.get("capability_status") or sla_risk.get("risk_state") or out.get("sla_status") or out.get("prediction_status")
        return str(cap or out.get("reason") or "Evaluated SLA risk.")
    if stage in {"department_routing", "assignment_check"}:
        return str(out.get("reason") or out.get("status") or latest.status)
    return None


def _build_stages(events: list[ExecutionEventOut]) -> list[PipelineStageSummary]:
    by_stage: dict[str, list[ExecutionEventOut]] = {}
    for evt in events:
        by_stage.setdefault(evt.stage, []).append(evt)

    summaries: list[PipelineStageSummary] = []
    for stage_key, label in CANONICAL_PIPELINE_STAGES:
        evts = by_stage.get(stage_key) or []
        if not evts:
            summaries.append(
                PipelineStageSummary(stage=stage_key, label=label, status="WAITING")
            )
            continue

        # Prefer final/highest-priority status, with latest event for details
        latest = evts[-1]
        best_status = latest.status
        if latest.status == "RUNNING":
            for e in reversed(evts):
                if _STATUS_PRIORITY.get(e.status, 0) > _STATUS_PRIORITY.get(best_status, 0):
                    best_status = e.status
                    break
        total_dur = sum(e.duration_ms for e in evts if e.duration_ms is not None) or latest.duration_ms
        summaries.append(
            PipelineStageSummary(
                stage=stage_key,
                label=label,
                status=best_status,
                agent_name=latest.agent_name,
                event_count=len(evts),
                duration_ms=total_dur,
                provider_name=latest.provider_name,
                model_name=latest.model_name,
                runtime_mode=latest.runtime_mode,
                started_at=evts[0].created_at,
                completed_at=latest.created_at if latest.status not in {"WAITING", "RUNNING"} else None,
                error_detail=next((e.error_detail for e in reversed(evts) if e.error_detail), None),
                explanation=_build_stage_explanation(stage_key, latest),
            )
        )
    return summaries


def _extract_artifacts(events: list[ExecutionEventOut]) -> list[ArtifactTabPayload]:
    found: dict[str, ArtifactTabPayload] = {}
    for evt in events:
        art_key = evt.metadata.get("artifact_key")
        if not art_key and evt.stage in _STAGE_TO_DEFAULT_ARTIFACT and evt.sanitized_output is not None:
            art_key = _STAGE_TO_DEFAULT_ARTIFACT[evt.stage]

        def _put(key: str, data: Any, redaction_meta: dict[str, Any] | None) -> None:
            if data is None or key not in ARTIFACT_LABELS:
                return
            rm = redaction_meta or {}
            found[key] = ArtifactTabPayload(
                key=key,
                label=ARTIFACT_LABELS[key],
                stage=evt.stage,
                event_type=evt.event_type,
                sequence_no=evt.sequence_no,
                created_at=evt.created_at,
                provider_name=evt.provider_name,
                model_name=evt.model_name,
                runtime_mode=evt.runtime_mode,
                redaction_applied=bool(rm.get("redaction_applied", False)),
                redacted_fields=list(rm.get("redacted_fields") or []),
                truncated=bool(rm.get("truncated", False)),
                data=data,
            )

        if evt.stage == "llm_extraction":
            if evt.sanitized_input is not None:
                _put("LLM_INPUT", evt.sanitized_input, evt.metadata.get("input_redaction"))
            if isinstance(evt.sanitized_output, dict):
                if evt.sanitized_output.get("raw_model_text") is not None:
                    _put(
                        "RAW_MODEL_RESPONSE_REDACTED",
                        {
                            "provider_name": evt.provider_name,
                            "model_name": evt.model_name,
                            "runtime_mode": evt.runtime_mode,
                            "fallback_used": evt.sanitized_output.get("fallback_used", False),
                            "parse_error": evt.sanitized_output.get("parse_error"),
                            "raw_model_text": evt.sanitized_output.get("raw_model_text"),
                        },
                        evt.metadata.get("output_redaction"),
                    )
                if evt.sanitized_output.get("parsed_json") is not None:
                    _put("PARSED_JSON", evt.sanitized_output.get("parsed_json"), evt.metadata.get("output_redaction"))
        elif art_key == "VALIDATED_GRIEVANCE" and evt.sanitized_output is not None:
            _put("VALIDATED_GRIEVANCE", evt.sanitized_output, evt.metadata.get("output_redaction"))
        elif art_key and evt.sanitized_output is not None:
            _put(str(art_key), evt.sanitized_output, evt.metadata.get("output_redaction"))

    return [found[k] for k in ARTIFACT_ORDER if k in found]


def _build_explanations(stages: list[PipelineStageSummary], events: list[ExecutionEventOut]) -> list[DecisionExplanationItem]:
    items: list[DecisionExplanationItem] = []
    for st in stages:
        if st.event_count == 0:
            continue
        stage_evts = [e for e in events if e.stage == st.stage]
        details: list[str] = []
        if st.provider_name:
            details.append(f"Provider: {st.provider_name}" + (f" ({st.model_name})" if st.model_name else ""))
        if st.runtime_mode:
            details.append(f"Mode: {st.runtime_mode}")
        if st.duration_ms is not None:
            details.append(f"Duration: {st.duration_ms} ms")
        for ev in stage_evts[-2:]:
            out = ev.sanitized_output if isinstance(ev.sanitized_output, dict) else {}
            if ev.stage == "policy_enforcement":
                for ob in (out.get("required_obligations") or out.get("obligations") or [])[:4]:
                    details.append(f"Obligation: {ob}")
                for pr in (out.get("blocked_actions") or out.get("prohibitions") or [])[:3]:
                    details.append(f"Blocked action: {pr}")
            elif ev.stage == "classification":
                flags = out.get("safety_flags") or []
                if flags:
                    details.append(f"Safety flags: {', '.join(str(f) for f in flags)}")
                if out.get("missing_clarification"):
                    details.append(f"Clarification needed: {out.get('missing_clarification')}")
            elif ev.stage == "department_routing" and out.get("configured_departments_count") is not None:
                details.append(f"Approved departments matching domain: {out.get('configured_departments_count')}")
            elif ev.stage == "assignment_check" and out.get("configured_officers_count") is not None:
                details.append(f"Active approved officers matching domain: {out.get('configured_officers_count')}")
        items.append(
            DecisionExplanationItem(
                stage=st.stage,
                title=st.label,
                status=st.status,
                summary=st.explanation or f"Stage completed with status {st.status}.",
                details=details,
            )
        )
    return items


class DeveloperObservatoryService:
    """Read-only query and SSE service over persisted Developer Observatory data."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def list_executions(
        self,
        session: AsyncSession,
        *,
        grievance_id: str | None = None,
        execution_id: str | None = None,
        channel: str | None = None,
        domain: str | None = None,
        language: str | None = None,
        provider: str | None = None,
        model: str | None = None,
        status_filter: str | None = None,
        from_date: str | None = None,
        to_date: str | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> ExecutionListResponse:
        conds = []
        if grievance_id:
            conds.append(DeveloperExecutionRunRecord.grievance_id.ilike(f"%{grievance_id.strip()}%"))
        if execution_id:
            conds.append(
                or_(
                    DeveloperExecutionRunRecord.execution_id.ilike(f"%{execution_id.strip()}%"),
                    DeveloperExecutionRunRecord.conversation_id.ilike(f"%{execution_id.strip()}%"),
                    DeveloperExecutionRunRecord.grievance_id.ilike(f"%{execution_id.strip()}%"),
                )
            )
        if channel:
            conds.append(DeveloperExecutionRunRecord.channel == channel.strip())
        if domain:
            conds.append(DeveloperExecutionRunRecord.primary_domain == domain.strip().upper())
        if language:
            lang = language.strip()
            conds.append(
                or_(
                    DeveloperExecutionRunRecord.detected_language.ilike(f"%{lang}%"),
                    DeveloperExecutionRunRecord.preferred_language.ilike(f"%{lang}%"),
                )
            )
        if provider:
            conds.append(DeveloperExecutionRunRecord.provider_name.ilike(f"%{provider.strip()}%"))
        if model:
            conds.append(DeveloperExecutionRunRecord.model_name.ilike(f"%{model.strip()}%"))
        if status_filter:
            conds.append(DeveloperExecutionRunRecord.status == status_filter.strip().upper())
        if from_date:
            try:
                conds.append(DeveloperExecutionRunRecord.created_at >= datetime.fromisoformat(from_date))
            except ValueError:
                pass
        if to_date:
            try:
                conds.append(DeveloperExecutionRunRecord.created_at <= datetime.fromisoformat(to_date))
            except ValueError:
                pass

        where_clause = and_(*conds) if conds else None
        count_stmt = select(func.count()).select_from(DeveloperExecutionRunRecord)
        if where_clause is not None:
            count_stmt = count_stmt.where(where_clause)
        total = int((await session.execute(count_stmt)).scalar_one())

        rows_stmt = (
            select(DeveloperExecutionRunRecord)
            .order_by(DeveloperExecutionRunRecord.updated_at.desc())
            .limit(min(max(limit, 1), 100))
            .offset(max(offset, 0))
        )
        if where_clause is not None:
            rows_stmt = rows_stmt.where(where_clause)
        runs = list((await session.execute(rows_stmt)).scalars().all())

        exec_ids = [r.execution_id for r in runs]
        counts: dict[str, int] = {}
        if exec_ids:
            ev_counts = await session.execute(
                select(
                    DeveloperExecutionEventRecord.execution_id,
                    func.count(DeveloperExecutionEventRecord.event_id),
                )
                .where(DeveloperExecutionEventRecord.execution_id.in_(exec_ids))
                .group_by(DeveloperExecutionEventRecord.execution_id)
            )
            counts = {row[0]: int(row[1]) for row in ev_counts.all()}

        # Global aggregate counts
        stat_rows = (
            await session.execute(
                select(DeveloperExecutionRunRecord.status, func.count()).group_by(DeveloperExecutionRunRecord.status)
            )
        ).all()
        stat_map = {str(r[0]).upper(): int(r[1]) for r in stat_rows}
        approved_cnt = stat_map.get("APPROVED_BY_HUMAN", 0)
        rejected_cnt = stat_map.get("REJECTED_BY_HUMAN", 0)
        citizen_wait_cnt = stat_map.get("CLARIFICATION_REQUIRED", 0) + stat_map.get("AWAITING_CITIZEN", 0)
        stats = ExecutionStatsSummary(
            total=sum(stat_map.values()),
            running=stat_map.get("RUNNING", 0),
            completed=stat_map.get("COMPLETED", 0) + approved_cnt + rejected_cnt,
            approved_by_human=approved_cnt,
            rejected_by_human=rejected_cnt,
            awaiting_citizen=citizen_wait_cnt,
            failed_or_degraded=stat_map.get("FAILED", 0) + stat_map.get("DEGRADED", 0) + stat_map.get("BLOCKED", 0),
            awaiting_human_or_review=stat_map.get("AWAITING_HUMAN", 0) + stat_map.get("AWAITING_REVIEW", 0),
        )

        return ExecutionListResponse(
            items=[_run_to_summary(r, counts.get(r.execution_id, 0)) for r in runs],
            total=total,
            limit=min(max(limit, 1), 100),
            offset=max(offset, 0),
            stats=stats,
        )

    async def _resolve_run(self, session: AsyncSession, lookup_id: str) -> DeveloperExecutionRunRecord:
        cleaned = lookup_id.strip()
        run = await session.get(DeveloperExecutionRunRecord, cleaned)
        if run is None:
            run = (
                await session.execute(
                    select(DeveloperExecutionRunRecord)
                    .where(
                        or_(
                            DeveloperExecutionRunRecord.grievance_id == cleaned,
                            DeveloperExecutionRunRecord.conversation_id == cleaned,
                        )
                    )
                    .order_by(DeveloperExecutionRunRecord.updated_at.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
        if run is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "EXECUTION_NOT_FOUND", "message": f"No execution found for '{cleaned}'."},
            )
        return run

    async def get_execution_detail(self, session: AsyncSession, lookup_id: str) -> ExecutionRunDetail:
        run = await self._resolve_run(session, lookup_id)
        ev_rows = list(
            (
                await session.execute(
                    select(DeveloperExecutionEventRecord)
                    .where(DeveloperExecutionEventRecord.execution_id == run.execution_id)
                    .order_by(DeveloperExecutionEventRecord.sequence_no.asc())
                )
            ).scalars().all()
        )
        events = [_event_to_out(e, restricted_domain=bool(run.is_restricted_domain)) for e in ev_rows]
        stages = _build_stages(events)
        artifacts = _extract_artifacts(events)
        explanations = _build_explanations(stages, events)
        meta = _safe_json_load(run.metadata_json)
        if not isinstance(meta, dict):
            meta = {}

        from app.developer_observatory.langsmith_tracing import build_langsmith_trace_url

        langsmith_enabled = bool(self._settings.langsmith_tracing and self._settings.langsmith_project)
        trace = ExecutionTraceInfo(
            execution_id=run.execution_id,
            grievance_id=run.grievance_id,
            conversation_id=run.conversation_id,
            trace_id=run.trace_id,
            langsmith_enabled=langsmith_enabled,
            langsmith_project=self._settings.langsmith_project if langsmith_enabled else None,
            langsmith_url=build_langsmith_trace_url(
                enabled=langsmith_enabled,
                ui_url=self._settings.langsmith_ui_url,
                project=self._settings.langsmith_project,
                trace_id=run.trace_id or run.execution_id,
            ),
        )

        # Build authoritative structured governance & HITL summary (policy, confidence, routing, work order)
        from app.developer_observatory.schemas import GovernanceHitlSummary

        gov = GovernanceHitlSummary()
        for ev in events:
            out = ev.sanitized_output if isinstance(ev.sanitized_output, dict) else {}
            if ev.stage == "classification" and gov.classification_confidence is None:
                clf = out.get("classification") if isinstance(out.get("classification"), dict) else out
                if isinstance(clf, dict):
                    for key in ("classification_confidence", "confidence", "confidence_score"):
                        val = clf.get(key)
                        if isinstance(val, (int, float)) and not isinstance(val, bool):
                            gov.classification_confidence = float(val)
                            break
            if ev.event_type == "hitl_human_decision_recorded":
                gov.last_hitl_decision = str(out.get("decision") or "") or gov.last_hitl_decision
                gov.decided_by = str(out.get("decided_by") or "") or gov.decided_by
                gov.recommended_department = str(out.get("department_code") or "") or gov.recommended_department
                gov.assigned_officer_id = str(out.get("assigned_officer_id") or "") or gov.assigned_officer_id
                gov.work_order_id = str(out.get("work_order_id") or "") or gov.work_order_id

        if run.grievance_id:
            try:
                g_row = (
                    await session.execute(
                        text("SELECT status FROM public.grievances WHERE grievance_id = :gid LIMIT 1"),
                        {"gid": run.grievance_id},
                    )
                ).mappings().first()
                if g_row:
                    gov.grievance_status = str(g_row["status"])
            except Exception:
                pass
            try:
                p_row = (
                    await session.execute(
                        text(
                            "SELECT decision_id, decision, policy_version, reason_codes_json "
                            "FROM public.policy_decisions WHERE grievance_id = :gid "
                            "ORDER BY created_at DESC LIMIT 1"
                        ),
                        {"gid": run.grievance_id},
                    )
                ).mappings().first()
                if p_row:
                    gov.policy_decision_id = str(p_row["decision_id"])
                    gov.policy_status = str(p_row["decision"])
                    gov.policy_version = str(p_row["policy_version"])
                    rc_raw = p_row["reason_codes_json"]
                    if isinstance(rc_raw, list):
                        gov.policy_reason_codes = [str(x) for x in rc_raw]
                    else:
                        parsed_rc = _safe_json_load(rc_raw)
                        if isinstance(parsed_rc, list):
                            gov.policy_reason_codes = [str(x) for x in parsed_rc]
            except Exception:
                pass
            try:
                w_row = (
                    await session.execute(
                        text(
                            "SELECT work_order_id, department_code, assigned_officer_id, status "
                            "FROM public.cipher_work_orders WHERE grievance_id = :gid "
                            "ORDER BY created_at DESC LIMIT 1"
                        ),
                        {"gid": run.grievance_id},
                    )
                ).mappings().first()
                if w_row:
                    gov.work_order_id = str(w_row["work_order_id"])
                    gov.work_order_status = str(w_row["status"])
                    if w_row["department_code"]:
                        gov.recommended_department = str(w_row["department_code"])
                    if w_row["assigned_officer_id"]:
                        gov.assigned_officer_id = str(w_row["assigned_officer_id"])
            except Exception:
                pass

        return ExecutionRunDetail(
            run=_run_to_summary(run, len(events)),
            metadata=meta,
            governance_summary=gov,
            stages=stages,
            explanations=explanations,
            trace=trace,
            events=events,
            available_artifacts=[a.key for a in artifacts],
        )

    async def list_events(
        self,
        session: AsyncSession,
        execution_id: str,
        *,
        after_sequence: int = 0,
    ) -> list[ExecutionEventOut]:
        run = await self._resolve_run(session, execution_id)
        ev_rows = list(
            (
                await session.execute(
                    select(DeveloperExecutionEventRecord)
                    .where(
                        DeveloperExecutionEventRecord.execution_id == run.execution_id,
                        DeveloperExecutionEventRecord.sequence_no > max(after_sequence, 0),
                    )
                    .order_by(DeveloperExecutionEventRecord.sequence_no.asc())
                )
            ).scalars().all()
        )
        return [_event_to_out(e, restricted_domain=bool(run.is_restricted_domain)) for e in ev_rows]

    async def get_artifacts(self, session: AsyncSession, execution_id: str) -> ExecutionArtifactsResponse:
        run = await self._resolve_run(session, execution_id)
        ev_rows = list(
            (
                await session.execute(
                    select(DeveloperExecutionEventRecord)
                    .where(DeveloperExecutionEventRecord.execution_id == run.execution_id)
                    .order_by(DeveloperExecutionEventRecord.sequence_no.asc())
                )
            ).scalars().all()
        )
        events = [_event_to_out(e, restricted_domain=bool(run.is_restricted_domain)) for e in ev_rows]
        return ExecutionArtifactsResponse(
            execution_id=run.execution_id,
            grievance_id=run.grievance_id,
            is_restricted_domain=bool(run.is_restricted_domain),
            artifacts=_extract_artifacts(events),
        )

    async def get_system_health(self, request: Request, session: AsyncSession) -> DeveloperHealthResponse:
        components: list[ComponentHealthStatus] = []

        # 1. Database & real table counts
        try:
            await session.execute(text("SELECT 1"))
            dialect = request.app.state.db_engine.dialect.name
            from urllib.parse import urlparse as _urlparse

            db_url_str = str(getattr(self._settings, "database_url", "") or "")
            db_host = (_urlparse(db_url_str.replace("+asyncpg", "").replace("+aiosqlite", "")).hostname or "").lower()
            is_local_pg = dialect == "postgresql" and db_host in {"127.0.0.1", "localhost"}
            db_provider = (
                "Local PostgreSQL"
                if is_local_pg
                else ("Supabase PostgreSQL" if dialect == "postgresql" else dialect)
            )
            metrics: dict[str, Any] = {
                "dialect": dialect,
                "provider": db_provider,
                "host": db_host or "local",
                "auth_provider": getattr(self._settings, "auth_provider", "supabase"),
            }
            if dialect == "postgresql":
                for tbl in (
                    "cipher_category_master",
                    "cipher_policy_master",
                    "cipher_departments",
                    "cipher_officers",
                    "predictive_sla_configs",
                    "grievances",
                    "developer_execution_runs",
                    "developer_execution_events",
                ):
                    try:
                        cnt = (await session.execute(text(f"SELECT COUNT(*) FROM public.{tbl}"))).scalar_one()
                        metrics[tbl] = int(cnt)
                    except Exception:
                        metrics[tbl] = None
                if getattr(self._settings, "case_memory_backend", "pgvector") == "local":
                    try:
                        import sqlite3 as _sq

                        cm_path = Path(self._settings.case_memory_local_db_path)
                        if cm_path.exists():
                            _conn = _sq.connect(f"file:{cm_path.as_posix()}?mode=ro", uri=True)
                            try:
                                metrics["case_memory_documents"] = int(
                                    _conn.execute("SELECT COUNT(*) FROM case_memory_documents").fetchone()[0]
                                )
                                metrics["case_memory_embeddings"] = int(
                                    _conn.execute("SELECT COUNT(*) FROM case_memory_embeddings").fetchone()[0]
                                )
                                metrics["case_memory_source"] = "local_sqlite_ro"
                            finally:
                                _conn.close()
                    except Exception:
                        metrics["case_memory_documents"] = None
                        metrics["case_memory_embeddings"] = None
                else:
                    for cm_tbl in ("case_memory_documents", "case_memory_embeddings"):
                        try:
                            cnt = (await session.execute(text(f"SELECT COUNT(*) FROM public.{cm_tbl}"))).scalar_one()
                            metrics[cm_tbl] = int(cnt)
                        except Exception:
                            metrics[cm_tbl] = None
                    metrics["case_memory_source"] = "pgvector"
                try:
                    pol_counts = (
                        await session.execute(
                            text(
                                "SELECT approval_status, COUNT(*) FROM public.cipher_policy_master GROUP BY approval_status"
                            )
                        )
                    ).all()
                    metrics["policy_approval_breakdown"] = {str(r[0]): int(r[1]) for r in pol_counts}
                except Exception:
                    pass
            components.append(
                ComponentHealthStatus(
                    component="database",
                    status="OK",
                    detail=f"Connected ({db_provider})",
                    metrics=metrics,
                )
            )
        except Exception as exc:
            components.append(
                ComponentHealthStatus(
                    component="database",
                    status="UNAVAILABLE",
                    detail=f"Connectivity check failed: {type(exc).__name__}",
                )
            )

        # 2. Ollama local runtime
        try:
            async with httpx.AsyncClient(timeout=2.5) as client:
                resp = await client.get(f"{self._settings.ollama_base_url.rstrip('/')}/api/tags")
                if resp.status_code == 200:
                    models = [str(m.get("name") or "") for m in resp.json().get("models", [])]
                    has_qwen = any(self._settings.ollama_chat_model in m for m in models)
                    has_bge = any("bge-m3" in m for m in models)
                    components.append(
                        ComponentHealthStatus(
                            component="ollama",
                            status="OK" if (has_qwen and has_bge) else "DEGRADED",
                            detail="Reachable" if has_qwen else f"Reachable, missing {self._settings.ollama_chat_model}",
                            metrics={
                                "chat_model": self._settings.ollama_chat_model,
                                "chat_model_present": has_qwen,
                                "bge_m3_present": has_bge,
                                "installed_models_count": len(models),
                            },
                        )
                    )
                else:
                    components.append(
                        ComponentHealthStatus(
                            component="ollama",
                            status="DEGRADED",
                            detail=f"HTTP {resp.status_code}",
                        )
                    )
        except Exception:
            components.append(
                ComponentHealthStatus(
                    component="ollama",
                    status="UNAVAILABLE",
                    detail="Local Ollama unreachable on configured URL",
                )
            )

        # 3. Sarvam cloud config presence (no secret exposure)
        sarvam_ok = bool(self._settings.get_sarvam_llm_key() and self._settings.sarvam_llm_enabled)
        components.append(
            ComponentHealthStatus(
                component="sarvam_online",
                status="OK" if sarvam_ok else "UNCONFIGURED",
                detail=f"Configured ({self._settings.sarvam_llm_model})" if sarvam_ok else "API key not configured or disabled",
                metrics={"stt_configured": bool(self._settings.get_sarvam_stt_key())},
            )
        )

        # 4. OPA binary & live server availability
        opa_path = shutil.which("opa")
        if not opa_path:
            repo_opa = Path(__file__).resolve().parents[2] / "app" / "policy" / ".bin" / "opa.exe"
            if repo_opa.exists():
                opa_path = str(repo_opa)
        opa_server_up = False
        try:
            async with httpx.AsyncClient(timeout=2.0) as _hc:
                _hr = await _hc.get("http://127.0.0.1:8181/health")
                opa_server_up = _hr.status_code == 200
        except Exception:
            opa_server_up = False
        if opa_path:
            try:
                proc = subprocess.run([opa_path, "version"], capture_output=True, text=True, timeout=3)
                first_line = (proc.stdout or "").splitlines()[0] if proc.stdout else "installed"
                status = "OK" if (proc.returncode == 0 and opa_server_up) else ("DEGRADED" if proc.returncode == 0 else "UNAVAILABLE")
                server_note = "server reachable (127.0.0.1:8181)" if opa_server_up else "server unreachable (127.0.0.1:8181)"
                components.append(
                    ComponentHealthStatus(
                        component="opa",
                        status=status,
                        detail=f"{first_line} ({server_note})",
                        metrics={"server_healthy": opa_server_up, "binary_present": True},
                    )
                )
            except Exception:
                components.append(
                    ComponentHealthStatus(
                        component="opa",
                        status="DEGRADED" if opa_server_up else "UNAVAILABLE",
                        detail="OPA binary found but version check failed",
                        metrics={"server_healthy": opa_server_up, "binary_present": True},
                    )
                )
        else:
            components.append(
                ComponentHealthStatus(
                    component="opa",
                    status="OK" if opa_server_up else "UNAVAILABLE",
                    detail="OPA server reachable (127.0.0.1:8181)" if opa_server_up else "OPA binary not found in PATH or app/policy/.bin",
                    metrics={"server_healthy": opa_server_up, "binary_present": False},
                )
            )

        # 5. Operational configuration honesty check (departments, officers, SLA)
        db_comp = next((c for c in components if c.component == "database"), None)
        db_metrics = db_comp.metrics if db_comp else {}
        dept_cnt = db_metrics.get("cipher_departments")
        off_cnt = db_metrics.get("cipher_officers")
        sla_cnt = db_metrics.get("predictive_sla_configs")
        if dept_cnt == 0 or off_cnt == 0 or sla_cnt == 0:
            components.append(
                ComponentHealthStatus(
                    component="operational_masters",
                    status="UNCONFIGURED",
                    detail="Department, Officer, or SLA master tables contain unconfigured rows; agents report honestly without fabrication.",
                    metrics={
                        "cipher_departments": dept_cnt,
                        "cipher_officers": off_cnt,
                        "predictive_sla_configs": sla_cnt,
                    },
                )
            )
        else:
            components.append(
                ComponentHealthStatus(
                    component="operational_masters",
                    status="OK",
                    detail="Operational masters populated",
                    metrics={
                        "cipher_departments": dept_cnt,
                        "cipher_officers": off_cnt,
                        "predictive_sla_configs": sla_cnt,
                    },
                )
            )

        # 6. LangSmith optional tracing status
        ls_on = bool(self._settings.langsmith_tracing and self._settings.langsmith_project)
        components.append(
            ComponentHealthStatus(
                component="langsmith_tracing",
                status="OK" if ls_on else "UNCONFIGURED",
                detail=f"Enabled ({self._settings.langsmith_project})" if ls_on else "Not configured",
            )
        )

        overall = "OK" if all(c.status in {"OK", "UNCONFIGURED"} for c in components) else "DEGRADED"
        return DeveloperHealthResponse(
            checked_at=datetime.now(timezone.utc).isoformat(),
            overall_status=overall,  # type: ignore[arg-type]
            components=components,
        )

    async def stream_execution_events(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        *,
        execution_id: str,
        after_sequence: int = 0,
        poll_interval_seconds: float = 0.8,
        heartbeat_seconds: float = 15.0,
        max_duration_seconds: float = 300.0,
    ) -> AsyncIterator[str]:
        """DB-backed SSE generator supporting Last-Event-ID replay, multi-worker visibility, and heartbeats."""
        last_seq = max(int(after_sequence), 0)
        last_status: str | None = None
        elapsed = 0.0
        since_heartbeat = 0.0

        while elapsed < max_duration_seconds:
            try:
                async with session_factory() as db:
                    run = await db.get(DeveloperExecutionRunRecord, execution_id)
                    if run is None:
                        yield f"event: error\ndata: {json.dumps({'code': 'EXECUTION_NOT_FOUND'})}\n\n"
                        return

                    if run.status != last_status:
                        last_status = run.status
                        yield (
                            f"event: run_status\n"
                            f"data: {json.dumps({'execution_id': execution_id, 'status': run.status, 'grievance_id': run.grievance_id})}\n\n"
                        )

                    new_rows = list(
                        (
                            await db.execute(
                                select(DeveloperExecutionEventRecord)
                                .where(
                                    DeveloperExecutionEventRecord.execution_id == execution_id,
                                    DeveloperExecutionEventRecord.sequence_no > last_seq,
                                )
                                .order_by(DeveloperExecutionEventRecord.sequence_no.asc())
                                .limit(100)
                            )
                        ).scalars().all()
                    )
                    for row in new_rows:
                        evt_out = _event_to_out(row, restricted_domain=bool(run.is_restricted_domain))
                        last_seq = row.sequence_no
                        yield (
                            f"id: {row.sequence_no}\n"
                            f"event: execution_event\n"
                            f"data: {evt_out.model_dump_json()}\n\n"
                        )
                        since_heartbeat = 0.0
            except asyncio.CancelledError:
                return
            except Exception as exc:
                yield f"event: stream_warning\ndata: {json.dumps({'detail': type(exc).__name__})}\n\n"

            await asyncio.sleep(poll_interval_seconds)
            elapsed += poll_interval_seconds
            since_heartbeat += poll_interval_seconds
            if since_heartbeat >= heartbeat_seconds:
                yield ": heartbeat\n\n"
                since_heartbeat = 0.0
