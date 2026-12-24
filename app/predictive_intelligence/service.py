"""Central PredictiveIntelligenceService orchestrating Phase 6 capabilities.

Guarantees:
- Read-only with respect to grievances (never closes, assigns, or mutates grievance rows).
- Persists immutable time-specific snapshots to public.predictive_assessments.
- Persists idempotent alerts to public.predictive_alert_events (ready for future Action Orchestrator).
- Never sends emails, WhatsApp messages, or external webhooks.
- Records AI_SYSTEM as actor for all automated assessments/alerts.
"""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin_dashboard.authz import DISTRICT_ADMIN_ROLES, RESTRICTED_DOMAINS, AdminScope
from app.governance.security import record_audit_event
from app.predictive_intelligence.engines import (
    analyze_department_bottlenecks,
    analyze_recurrence_patterns,
    assess_grievance_priority,
    estimate_resolution_time_baseline,
)
from app.predictive_intelligence.schemas import (
    RULE_ENGINE_VERSION,
    AlertAcknowledgeRequest,
    GrievancePredictionResponse,
    PredictiveAlertOut,
    PredictiveSummaryResponse,
    SlaConfigCreateRequest,
    SlaConfigSpec,
)
from app.predictive_intelligence.sla_engine import evaluate_sla_risk

AI_SYSTEM_ACTOR = "AI_SYSTEM"
BENCHMARKS_JSON_PATH = (
    Path(__file__).resolve().parents[2]
    / "data-and-lifecycle"
    / "configs"
    / "calibration"
    / "domain_sla_benchmarks.json"
)


def _safe_json_loads(raw: Any) -> Any:
    if raw is None or raw == "":
        return None
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return None


def _idempotency_key(*parts: str) -> str:
    joined = "|".join(parts)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:64]


_SLA_CACHE_TTL_S = 60.0
_SLA_CONFIGS_CACHE: dict[int, tuple[float, list[SlaConfigSpec]]] = {}
_DURATIONS_CACHE: dict[tuple[int, str | None], tuple[float, list[float]]] = {}


def invalidate_predictive_caches() -> None:
    """Clear predictive reference caches immediately when SLA configs or statuses change."""
    _SLA_CONFIGS_CACHE.clear()
    _DURATIONS_CACHE.clear()


class PredictiveIntelligenceService:
    """Coordinates SLA risk, resolution baseline, recurrence, priority, and bottleneck analysis."""

    async def _load_sla_configs(self, session: AsyncSession) -> list[SlaConfigSpec]:
        key = id(getattr(session, "bind", None))
        now_m = time.monotonic()
        cached = _SLA_CONFIGS_CACHE.get(key)
        if cached and cached[0] > now_m:
            return cached[1]
        rows = (
            await session.execute(
                text(
                    "SELECT sla_config_id, config_version, category_code, subcategory_code, "
                    "department_code, stage_name, target_hours, calendar_mode, "
                    "at_risk_threshold_pct, imminent_threshold_pct, pause_allowed, "
                    "max_extension_hours, approval_status, effective_from, effective_to, "
                    "source_reference "
                    "FROM public.predictive_sla_configs "
                    "WHERE approval_status = 'APPROVED'"
                )
            )
        ).mappings().all()
        res = [
            SlaConfigSpec(
                sla_config_id=str(r["sla_config_id"]),
                config_version=str(r["config_version"]),
                category_code=str(r["category_code"]),
                subcategory_code=str(r["subcategory_code"]) if r["subcategory_code"] else None,
                department_code=str(r["department_code"]),
                stage_name=str(r["stage_name"]),
                target_hours=int(r["target_hours"]),
                calendar_mode=str(r["calendar_mode"]),
                at_risk_threshold_pct=float(r["at_risk_threshold_pct"]),
                imminent_threshold_pct=float(r["imminent_threshold_pct"]),
                pause_allowed=bool(r["pause_allowed"]),
                max_extension_hours=int(r["max_extension_hours"]),
                approval_status=str(r["approval_status"]),
                effective_from=r["effective_from"],
                effective_to=r["effective_to"],
                source_reference=str(r["source_reference"]) if r["source_reference"] else None,
            )
            for r in rows
        ]
        _SLA_CONFIGS_CACHE[key] = (now_m + _SLA_CACHE_TTL_S, res)
        return res

    async def _load_completed_durations(
        self,
        session: AsyncSession,
        domain_id: str | None,
    ) -> list[float]:
        key = (id(getattr(session, "bind", None)), domain_id)
        now_m = time.monotonic()
        cached = _DURATIONS_CACHE.get(key)
        if cached and cached[0] > now_m:
            return cached[1]
        # Only verified completed grievances with explicit resolution timestamp in grievance_status_events
        params: dict[str, Any] = {}
        where_dom = ""
        if domain_id:
            where_dom = "AND g.domain_id = :dom"
            params["dom"] = domain_id
        rows = (
            await session.execute(
                text(
                    f"""
                    SELECT EXTRACT(EPOCH FROM (se.resolved_at - g.created_at)) / 3600.0 AS hours
                    FROM public.grievances g
                    JOIN (
                        SELECT grievance_id, MAX(created_at) AS resolved_at
                        FROM public.grievance_status_events
                        WHERE LOWER(to_state) IN ('resolved', 'closed')
                        GROUP BY grievance_id
                    ) se ON se.grievance_id = g.grievance_id
                    WHERE LOWER(g.status) IN ('resolved', 'closed')
                      AND se.resolved_at > g.created_at
                      {where_dom}
                    """
                ),
                params,
            )
        ).scalars().all()
        res = [float(h) for h in rows if h is not None and float(h) > 0]
        _DURATIONS_CACHE[key] = (now_m + _SLA_CACHE_TTL_S, res)
        return res

    async def evaluate_grievance_from_bundle(
        self,
        session: AsyncSession,
        *,
        grievance_id: str,
        domain_id: str | None,
        subcategory_code: str | None,
        status_val: str,
        created_at: datetime,
        sensitivity_flag: bool,
        provenance: dict[str, Any],
        cluster_members: list[dict[str, Any]],
        now_utc: datetime | None = None,
    ) -> GrievancePredictionResponse:
        """Zero-extra-SQL prediction using preloaded case bundle + cached SLA configs/durations."""
        now = now_utc or datetime.now(timezone.utc)
        dom = (domain_id or "").strip().upper() or None
        sub = (subcategory_code or "").strip().upper() or None
        dup_ignored = sum(
            1 for m in cluster_members if str(m.get("relationship_type") or "").upper() == "DUPLICATE_SUBMISSION"
        )
        distinct_gids = max(1, len(cluster_members) - dup_ignored) if cluster_members else 1

        sla_configs = await self._load_sla_configs(session)
        sla_res = evaluate_sla_risk(
            category_code=dom,
            subcategory_code=sub,
            status=status_val,
            started_at=created_at,
            now=now,
            configs=sla_configs,
            assigned_officer=str(provenance.get("assigned_officer") or "").strip() or None,
        )
        durations = await self._load_completed_durations(session, dom)
        res_time = estimate_resolution_time_baseline(
            completed_durations_hours=durations,
            cohort_domain=dom,
            cohort_subcategory=sub,
            now=now,
        )
        prio = assess_grievance_priority(
            severity=str(provenance.get("severity") or "").strip() or None,
            urgency=str(provenance.get("urgency") or "").strip() or None,
            emergency_flag=bool(provenance.get("emergency_flag") is True),
            sensitive_safeguarding=sensitivity_flag or (dom in RESTRICTED_DOMAINS),
            distinct_affected_grievances=distinct_gids,
            duplicate_submissions_ignored=dup_ignored,
            affected_population_verified=(
                int(provenance["affected_population"])
                if str(provenance.get("affected_population", "")).isdigit()
                else None
            ),
            now=now,
        )
        return GrievancePredictionResponse(
            grievance_id=grievance_id,
            domain_id=dom,
            subcategory_code=sub,
            sla_risk=sla_res,
            resolution_time=res_time,
            priority_assessment=prio,
            alerts_generated=[],
            persisted=False,
            evaluated_at=now,
        )

    async def _persist_assessment(
        self,
        session: AsyncSession,
        *,
        grievance_id: str | None,
        root_incident_id: str | None,
        domain_id: str | None,
        prediction_type: str,
        capability_status: str,
        risk_state: str | None = None,
        priority_level: str | None = None,
        rule_or_model_version: str = RULE_ENGINE_VERSION,
        sla_config_id: str | None = None,
        sla_config_version: str | None = None,
        elapsed_hours: float | None = None,
        remaining_hours: float | None = None,
        deadline_at: datetime | None = None,
        confidence: float | None = None,
        uncertainty_note: str | None = None,
        feature_snapshot: dict[str, Any] | None = None,
        reason_codes: list[str] | None = None,
        source_refs: list[str] | None = None,
        trace_id: str | None = None,
        evaluated_at: datetime,
    ) -> str:
        pred_id = f"pred-{uuid.uuid4().hex[:16]}"
        await session.execute(
            text(
                """
                INSERT INTO public.predictive_assessments (
                    prediction_id, grievance_id, root_incident_id, domain_id,
                    prediction_type, capability_status, risk_state, priority_level,
                    rule_or_model_version, sla_config_id, sla_config_version,
                    elapsed_hours, remaining_hours, deadline_at, confidence,
                    uncertainty_note, feature_snapshot_json, reason_codes_json,
                    source_refs_json, trace_id, audit_actor, evaluated_at
                ) VALUES (
                    :pid, :gid, :rid, :dom,
                    :ptype, :cstatus, :rstate, :plvl,
                    :ver, :scid, :scver,
                    :elap, :rem, :dl, :conf,
                    :unc, :fjson, :rcjson,
                    :srjson, :tid, :actor, :eval_at
                )
                """
            ),
            {
                "pid": pred_id,
                "gid": grievance_id,
                "rid": root_incident_id,
                "dom": domain_id,
                "ptype": prediction_type,
                "cstatus": capability_status,
                "rstate": risk_state,
                "plvl": priority_level,
                "ver": rule_or_model_version,
                "scid": sla_config_id,
                "scver": sla_config_version,
                "elap": elapsed_hours,
                "rem": remaining_hours,
                "dl": deadline_at,
                "conf": confidence,
                "unc": uncertainty_note,
                "fjson": json.dumps(feature_snapshot or {}, default=str),
                "rcjson": json.dumps(reason_codes or []),
                "srjson": json.dumps(source_refs or []),
                "tid": trace_id,
                "actor": AI_SYSTEM_ACTOR,
                "eval_at": evaluated_at,
            },
        )
        return pred_id

    async def _persist_idempotent_alert(
        self,
        session: AsyncSession,
        *,
        alert_type: str,
        grievance_id: str | None,
        root_incident_id: str | None,
        domain_id: str | None,
        severity: str,
        prediction_id: str | None,
        recipient_scope: str,
        evidence: dict[str, Any],
        reason_codes: list[str],
        policy_version: str,
        trace_id: str | None,
        now_utc: datetime,
    ) -> PredictiveAlertOut | None:
        window_bucket = now_utc.strftime("%Y-%m-%d")
        idem = _idempotency_key(
            alert_type,
            grievance_id or "",
            root_incident_id or "",
            policy_version,
            window_bucket,
        )
        existing = (
            await session.execute(
                text(
                    "SELECT alert_id, status, created_at FROM public.predictive_alert_events "
                    "WHERE idempotency_key = :idem"
                ),
                {"idem": idem},
            )
        ).mappings().first()
        if existing:
            return None

        alert_id = f"palert-{uuid.uuid4().hex[:14]}"
        await session.execute(
            text(
                """
                INSERT INTO public.predictive_alert_events (
                    alert_id, idempotency_key, alert_type, grievance_id, root_incident_id,
                    domain_id, severity, status, prediction_id, recipient_scope,
                    evidence_json, reason_codes_json, trace_id, audit_actor,
                    created_at, updated_at
                ) VALUES (
                    :aid, :idem, :atype, :gid, :rid,
                    :dom, :sev, 'GENERATED', :pid, :rscope,
                    :ejson, :rcjson, :tid, :actor,
                    :now, :now
                )
                """
            ),
            {
                "aid": alert_id,
                "idem": idem,
                "atype": alert_type,
                "gid": grievance_id,
                "rid": root_incident_id,
                "dom": domain_id,
                "sev": severity,
                "pid": prediction_id,
                "rscope": recipient_scope,
                "ejson": json.dumps(evidence, default=str),
                "rcjson": json.dumps(reason_codes),
                "tid": trace_id,
                "actor": AI_SYSTEM_ACTOR,
                "now": now_utc,
            },
        )
        return PredictiveAlertOut(
            alert_id=alert_id,
            idempotency_key=idem,
            alert_type=alert_type,
            grievance_id=grievance_id,
            root_incident_id=root_incident_id,
            domain_id=domain_id,
            severity=severity,
            status="GENERATED",
            recipient_scope=recipient_scope,
            reason_codes=reason_codes,
            evidence=evidence,
            audit_actor=AI_SYSTEM_ACTOR,
            created_at=now_utc,
        )

    async def evaluate_grievance(
        self,
        session: AsyncSession,
        scope: AdminScope,
        grievance_id: str,
        *,
        persist: bool = True,
        trace_id: str | None = None,
    ) -> GrievancePredictionResponse:
        now_utc = datetime.now(timezone.utc)
        row = (
            await session.execute(
                text(
                    "SELECT grievance_id, status, domain_id, subgroup_id, sensitivity_flag, "
                    "provenance_json, created_at "
                    "FROM public.grievances WHERE grievance_id = :gid"
                ),
                {"gid": grievance_id},
            )
        ).mappings().first()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

        dom = str(row["domain_id"]).strip().upper() if row["domain_id"] else None
        is_sens = bool(row["sensitivity_flag"])
        if not scope.can_access_grievance_row(dom, is_sens):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

        sub = str(row["subgroup_id"]).strip().upper() if row["subgroup_id"] else None
        prov = _safe_json_loads(row.get("provenance_json")) or {}
        if not isinstance(prov, dict):
            prov = {}

        # Load active root membership for duplicate-vs-affected check
        rim = (
            await session.execute(
                text(
                    "SELECT root_incident_id, relationship_type "
                    "FROM public.root_incident_members "
                    "WHERE grievance_id = :gid AND active = true "
                    "ORDER BY created_at DESC LIMIT 1"
                ),
                {"gid": grievance_id},
            )
        ).mappings().first()
        root_id = str(rim["root_incident_id"]) if rim else None
        dup_ignored = 0
        distinct_gids = 1
        if root_id:
            rel_rows = (
                await session.execute(
                    text(
                        "SELECT relationship_type FROM public.root_incident_members "
                        "WHERE root_incident_id = :rid AND active = true"
                    ),
                    {"rid": root_id},
                )
            ).scalars().all()
            dup_ignored = sum(1 for r in rel_rows if str(r).upper() == "DUPLICATE_SUBMISSION")
            distinct_gids = max(1, len(rel_rows) - dup_ignored)

        sla_configs = await self._load_sla_configs(session)
        sla_res = evaluate_sla_risk(
            category_code=dom,
            subcategory_code=sub,
            status=str(row["status"]),
            started_at=row["created_at"],
            now=now_utc,
            configs=sla_configs,
            assigned_officer=str(prov.get("assigned_officer") or "").strip() or None,
        )

        durations = await self._load_completed_durations(session, dom)
        res_time = estimate_resolution_time_baseline(
            completed_durations_hours=durations,
            cohort_domain=dom,
            cohort_subcategory=sub,
            now=now_utc,
        )

        prio = assess_grievance_priority(
            severity=str(prov.get("severity") or "").strip() or None,
            urgency=str(prov.get("urgency") or "").strip() or None,
            emergency_flag=bool(prov.get("emergency_flag") is True),
            sensitive_safeguarding=is_sens or (dom in RESTRICTED_DOMAINS),
            distinct_affected_grievances=distinct_gids,
            duplicate_submissions_ignored=dup_ignored,
            affected_population_verified=(
                int(prov["affected_population"]) if str(prov.get("affected_population", "")).isdigit() else None
            ),
            now=now_utc,
        )

        alerts_out: list[PredictiveAlertOut] = []
        if persist:
            sla_pred_id = await self._persist_assessment(
                session,
                grievance_id=grievance_id,
                root_incident_id=root_id,
                domain_id=dom,
                prediction_type="SLA_RISK",
                capability_status=sla_res.capability_status,
                risk_state=sla_res.risk_state,
                rule_or_model_version=sla_res.rule_version,
                sla_config_id=sla_res.sla_config_id,
                sla_config_version=sla_res.sla_config_version,
                elapsed_hours=sla_res.elapsed_hours,
                remaining_hours=sla_res.remaining_hours,
                deadline_at=sla_res.deadline_at,
                feature_snapshot=sla_res.contributing_features,
                reason_codes=sla_res.reason_codes,
                source_refs=[grievance_id],
                trace_id=trace_id,
                evaluated_at=now_utc,
            )
            await self._persist_assessment(
                session,
                grievance_id=grievance_id,
                root_incident_id=root_id,
                domain_id=dom,
                prediction_type="PRIORITY_ASSESSMENT",
                capability_status=prio.capability_status,
                priority_level=prio.recommended_priority,
                rule_or_model_version=prio.rule_version,
                confidence=prio.confidence,
                uncertainty_note=prio.uncertainty_note,
                feature_snapshot={
                    "severity": prio.severity_input,
                    "urgency": prio.urgency_input,
                    "emergency_flag": prio.emergency_flag,
                    "distinct_affected_grievances": prio.distinct_affected_grievances,
                    "duplicate_submissions_ignored": prio.duplicate_submissions_ignored,
                },
                reason_codes=prio.reason_codes,
                source_refs=[grievance_id] + ([root_id] if root_id else []),
                trace_id=trace_id,
                evaluated_at=now_utc,
            )
            if sla_res.risk_state in {"AT_RISK", "BREACH_IMMINENT", "BREACHED"}:
                sev_map = {
                    "AT_RISK": "WARNING",
                    "BREACH_IMMINENT": "HIGH",
                    "BREACHED": "CRITICAL",
                }
                rec_scope = (
                    "RESTRICTED_SPECIALIST"
                    if dom in RESTRICTED_DOMAINS or is_sens
                    else "DOMAIN_SUPERVISOR"
                )
                al = await self._persist_idempotent_alert(
                    session,
                    alert_type=f"SLA_{sla_res.risk_state}",
                    grievance_id=grievance_id,
                    root_incident_id=root_id,
                    domain_id=dom,
                    severity=sev_map[sla_res.risk_state],
                    prediction_id=sla_pred_id,
                    recipient_scope=rec_scope,
                    evidence={
                        **sla_res.contributing_features,
                        "explanation": sla_res.explanation,
                        "deadline_at": sla_res.deadline_at.isoformat() if sla_res.deadline_at else None,
                        "elapsed_hours": sla_res.elapsed_hours,
                        "remaining_hours": sla_res.remaining_hours,
                        "assigned_department": prov.get("assigned_department"),
                        "assigned_officer": prov.get("assigned_officer_label") or prov.get("assigned_officer"),
                    },
                    reason_codes=sla_res.reason_codes,
                    policy_version=sla_res.sla_config_version or "none",
                    trace_id=trace_id,
                    now_utc=now_utc,
                )
                if al:
                    alerts_out.append(al)
                    # Mirror alert into public.sla_alerts for SLA dashboard consumers
                    sla_aid = f"sla-{al.alert_id[-14:]}"
                    rem_secs = (
                        int(round(sla_res.remaining_hours * 3600))
                        if sla_res.remaining_hours is not None
                        else None
                    )
                    rec_act = (
                        "Immediate escalation & supervisory intervention required."
                        if sla_res.risk_state == "BREACHED"
                        else "Prioritize officer review before statutory SLA deadline."
                    )
                    await session.execute(
                        text(
                            """
                            INSERT INTO public.sla_alerts (
                                alert_id, grievance_id, sla_deadline, remaining_seconds,
                                estimated_risk, contributing_factors_json, recommended_action,
                                ruleset_version, created_at
                            ) VALUES (
                                :aid, :gid, :dl, :rem, :risk, CAST(:cf AS jsonb), :act, 'sla-rules-v1.0', :now
                            )
                            ON CONFLICT (alert_id) DO NOTHING
                            """
                        ),
                        {
                            "aid": sla_aid,
                            "gid": grievance_id,
                            "dl": sla_res.deadline_at,
                            "rem": rem_secs,
                            "risk": sla_res.risk_state,
                            "cf": json.dumps(sla_res.reason_codes),
                            "act": rec_act,
                            "now": now_utc,
                        },
                    )
            await session.commit()

        return GrievancePredictionResponse(
            grievance_id=grievance_id,
            domain_id=dom,
            subcategory_code=sub,
            sla_risk=sla_res,
            resolution_time=res_time,
            priority_assessment=prio,
            alerts_generated=alerts_out,
            persisted=persist,
            trace_id=trace_id,
            evaluated_at=now_utc,
        )

    async def get_summary(
        self,
        session: AsyncSession,
        scope: AdminScope,
        *,
        domain: str | None = None,
    ) -> PredictiveSummaryResponse:
        now_utc = datetime.now(timezone.utc)
        norm_dom = (domain or "").strip().upper() or None
        if norm_dom and not scope.can_access_domain(norm_dom):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Unauthorized domain '{norm_dom}'.")

        g_rows = (
            await session.execute(
                text(
                    "SELECT grievance_id, status, domain_id, subgroup_id, sensitivity_flag, "
                    "provenance_json, created_at FROM public.grievances"
                )
            )
        ).mappings().all()

        sla_configs = await self._load_sla_configs(session)
        risk_counts: dict[str, int] = {}
        total_auth = 0
        completed_cnt = 0
        breached_cnt = 0
        at_risk_cnt = 0
        imminent_cnt = 0
        unconf_cnt = 0

        for r in g_rows:
            dom = str(r["domain_id"]).strip().upper() if r["domain_id"] else None
            if norm_dom and dom != norm_dom:
                continue
            if not scope.can_access_grievance_row(dom, bool(r["sensitivity_flag"])):
                continue
            total_auth += 1
            st = str(r["status"]).lower()
            if st in {"resolved", "closed"}:
                completed_cnt += 1
            sub = str(r["subgroup_id"]).strip().upper() if r["subgroup_id"] else None
            sla_r = evaluate_sla_risk(
                category_code=dom,
                subcategory_code=sub,
                status=st,
                started_at=r["created_at"],
                now=now_utc,
                configs=sla_configs,
            )
            risk_counts[sla_r.risk_state] = risk_counts.get(sla_r.risk_state, 0) + 1
            if sla_r.risk_state == "BREACHED":
                breached_cnt += 1
            elif sla_r.risk_state == "AT_RISK":
                at_risk_cnt += 1
            elif sla_r.risk_state == "BREACH_IMMINENT":
                imminent_cnt += 1
            elif sla_r.risk_state == "SLA_UNCONFIGURED":
                unconf_cnt += 1

        ri_rows = (
            await session.execute(text("SELECT root_incident_id, relationship_type, primary_domain FROM public.root_incidents"))
        ).mappings().all()
        rim_rows = (
            await session.execute(text("SELECT root_incident_id, grievance_id, relationship_type, active FROM public.root_incident_members"))
        ).mappings().all()
        recurrence = analyze_recurrence_patterns(
            root_incidents=[dict(x) for x in ri_rows],
            members=[dict(x) for x in rim_rows],
            can_view_restricted=scope.sensitive_clearance,
            allowed_domains=scope.allowed_domains,
            now=now_utc,
        )

        cat_stats = (
            await session.execute(
                text(
                    "SELECT "
                    "COUNT(*) FILTER (WHERE department_code != 'UNCONFIGURED' AND department_code IS NOT NULL) AS cfg, "
                    "COUNT(*) FILTER (WHERE department_code = 'UNCONFIGURED' OR department_code IS NULL) AS uncfg "
                    "FROM public.cipher_category_master"
                )
            )
        ).mappings().first()
        bottlenecks = analyze_department_bottlenecks(
            dept_configured_subcategories=int(cat_stats["cfg"]) if cat_stats else 0,
            dept_unconfigured_subcategories=int(cat_stats["uncfg"]) if cat_stats else 0,
            active_grievances_by_dept={},
            unassigned_by_dept={},
            now=now_utc,
        )

        active_alerts = (
            await session.execute(
                text("SELECT COUNT(*) FROM public.predictive_alert_events WHERE status = 'GENERATED'")
            )
        ).scalar() or 0
        persisted_cnt = (
            await session.execute(text("SELECT COUNT(*) FROM public.predictive_assessments"))
        ).scalar() or 0

        res_status = "AVAILABLE" if completed_cnt >= 30 else "INSUFFICIENT_DATA"

        return PredictiveSummaryResponse(
            total_authorized_grievances=total_auth,
            sla_risk_counts=risk_counts,
            actual_breached_count=breached_cnt,
            predicted_at_risk_count=at_risk_cnt,
            predicted_imminent_count=imminent_cnt,
            sla_unconfigured_count=unconf_cnt,
            completed_grievances_count=completed_cnt,
            resolution_model_status=res_status,  # type: ignore[arg-type]
            recurrence=recurrence,
            bottlenecks=bottlenecks,
            active_alerts_count=int(active_alerts),
            persisted_assessments_count=int(persisted_cnt),
            last_evaluated_at=now_utc,
        )

    async def list_alerts(
        self,
        session: AsyncSession,
        scope: AdminScope,
        *,
        status_filter: str | None = None,
        limit: int = 50,
    ) -> list[PredictiveAlertOut]:
        params: dict[str, Any] = {"lim": max(1, min(200, limit))}
        where_st = ""
        if status_filter:
            where_st = "WHERE status = :st"
            params["st"] = status_filter.strip().upper()

        rows = (
            await session.execute(
                text(
                    f"SELECT alert_id, idempotency_key, alert_type, grievance_id, root_incident_id, "
                    f"domain_id, severity, status, recipient_scope, evidence_json, reason_codes_json, "
                    f"audit_actor, created_at FROM public.predictive_alert_events {where_st} "
                    f"ORDER BY created_at DESC LIMIT :lim"
                ),
                params,
            )
        ).mappings().all()

        out: list[PredictiveAlertOut] = []
        for r in rows:
            dom = str(r["domain_id"]).strip().upper() if r["domain_id"] else None
            if dom and not scope.can_access_domain(dom):
                continue
            out.append(
                PredictiveAlertOut(
                    alert_id=str(r["alert_id"]),
                    idempotency_key=str(r["idempotency_key"]),
                    alert_type=str(r["alert_type"]),
                    grievance_id=str(r["grievance_id"]) if r["grievance_id"] else None,
                    root_incident_id=str(r["root_incident_id"]) if r["root_incident_id"] else None,
                    domain_id=dom,
                    severity=str(r["severity"]),
                    status=str(r["status"]),  # type: ignore[arg-type]
                    recipient_scope=str(r["recipient_scope"]),
                    reason_codes=[str(x) for x in (_safe_json_loads(r.get("reason_codes_json")) or [])],
                    evidence=_safe_json_loads(r.get("evidence_json")) or {},
                    audit_actor=str(r["audit_actor"]),
                    created_at=r["created_at"],
                )
            )
        return out

    async def acknowledge_alert(
        self,
        session: AsyncSession,
        scope: AdminScope,
        alert_id: str,
        payload: AlertAcknowledgeRequest,
    ) -> dict[str, Any]:
        now_utc = datetime.now(timezone.utc)
        row = (
            await session.execute(
                text("SELECT alert_id, domain_id, grievance_id FROM public.predictive_alert_events WHERE alert_id = :aid"),
                {"aid": alert_id},
            )
        ).mappings().first()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
        dom = str(row["domain_id"]).strip().upper() if row["domain_id"] else None
        if dom and not scope.can_access_domain(dom):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")

        await session.execute(
            text(
                "UPDATE public.predictive_alert_events "
                "SET status = :st, acknowledged_by = :by, acknowledged_at = :now, updated_at = :now "
                "WHERE alert_id = :aid"
            ),
            {"st": payload.status, "by": scope.actor_ref, "now": now_utc, "aid": alert_id},
        )
        await session.commit()
        return {
            "alert_id": alert_id,
            "status": payload.status,
            "acknowledged_by": scope.actor_ref,
            "acknowledged_at": now_utc.isoformat(),
        }

    async def evaluate_batch(
        self,
        session: AsyncSession,
        scope: AdminScope,
        *,
        limit: int = 50,
        persist: bool = True,
        domain: str | None = None,
    ) -> dict[str, Any]:
        """Run bounded idempotent SLA evaluation across authorized grievances."""
        now_utc = datetime.now(timezone.utc)
        norm_dom = (domain or "").strip().upper() or None
        if norm_dom and not scope.can_access_domain(norm_dom):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Unauthorized domain '{norm_dom}'.",
            )

        rows = (
            await session.execute(
                text(
                    "SELECT grievance_id, domain_id, sensitivity_flag "
                    "FROM public.grievances "
                    "WHERE LOWER(status) NOT IN ('resolved', 'closed') "
                    "ORDER BY created_at DESC LIMIT :lim"
                ),
                {"lim": max(1, min(100, limit))},
            )
        ).mappings().all()

        evaluated = 0
        unconfigured = 0
        risk_flagged = 0
        alerts_created = 0
        errors = 0

        for r in rows:
            dom = str(r["domain_id"]).strip().upper() if r["domain_id"] else None
            if norm_dom and dom != norm_dom:
                continue
            if not scope.can_access_grievance_row(dom, bool(r["sensitivity_flag"])):
                continue
            try:
                res = await self.evaluate_grievance(
                    session,
                    scope,
                    str(r["grievance_id"]),
                    persist=persist,
                    trace_id=f"batch-{now_utc.strftime('%Y%m%d%H%M')}",
                )
                evaluated += 1
                if res.sla_risk.risk_state == "SLA_UNCONFIGURED":
                    unconfigured += 1
                elif res.sla_risk.risk_state in {"AT_RISK", "BREACH_IMMINENT", "BREACHED"}:
                    risk_flagged += 1
                alerts_created += len(res.alerts_generated)
            except Exception:
                errors += 1

        return {
            "evaluated": evaluated,
            "sla_unconfigured": unconfigured,
            "risk_or_breach_flagged": risk_flagged,
            "alerts_created": alerts_created,
            "errors": errors,
            "persisted": persist,
            "evaluated_at": now_utc.isoformat(),
        }

    async def list_sla_configs(
        self,
        session: AsyncSession,
        scope: AdminScope,
    ) -> list[dict[str, Any]]:
        rows = (
            await session.execute(
                text(
                    "SELECT sla_config_id, config_version, category_code, subcategory_code, "
                    "department_code, stage_name, target_hours, calendar_mode, "
                    "at_risk_threshold_pct, imminent_threshold_pct, pause_allowed, "
                    "max_extension_hours, approval_status, approved_by, "
                    "effective_from, effective_to, source_reference, updated_at "
                    "FROM public.predictive_sla_configs ORDER BY category_code, stage_name"
                )
            )
        ).mappings().all()
        out: list[dict[str, Any]] = []
        for r in rows:
            cat = str(r["category_code"]).strip().upper()
            if scope.role not in DISTRICT_ADMIN_ROLES and not scope.can_access_domain(cat):
                continue
            out.append(
                {
                    "sla_config_id": str(r["sla_config_id"]),
                    "config_version": str(r["config_version"]),
                    "category_code": cat,
                    "subcategory_code": str(r["subcategory_code"]) if r.get("subcategory_code") else None,
                    "department_code": str(r["department_code"]),
                    "stage_name": str(r["stage_name"]),
                    "target_hours": int(r["target_hours"]),
                    "calendar_mode": str(r["calendar_mode"]),
                    "at_risk_threshold_pct": float(r["at_risk_threshold_pct"]),
                    "imminent_threshold_pct": float(r["imminent_threshold_pct"]),
                    "approval_status": str(r["approval_status"]),
                    "approved_by": str(r["approved_by"]) if r.get("approved_by") else None,
                    "source_reference": str(r["source_reference"]) if r.get("source_reference") else None,
                    "effective_from": r["effective_from"].isoformat() if r.get("effective_from") else None,
                    "updated_at": r["updated_at"].isoformat() if r.get("updated_at") else None,
                }
            )
        return out

    async def create_sla_config(
        self,
        session: AsyncSession,
        scope: AdminScope,
        req: SlaConfigCreateRequest,
    ) -> dict[str, Any]:
        if scope.role not in DISTRICT_ADMIN_ROLES:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only District Administrators may configure approved SLA rules.",
            )
        if req.at_risk_threshold_pct >= req.imminent_threshold_pct:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="at_risk_threshold_pct must be lower than imminent_threshold_pct.",
            )
        now_utc = datetime.now(timezone.utc)
        cat = req.category_code.strip().upper()
        sub = req.subcategory_code.strip().upper() if req.subcategory_code else None
        cfg_id = f"sla-{cat.lower()}-{sub.lower() if sub else 'default'}-{req.stage_name.lower()}"[:64]
        await session.execute(
            text(
                """
                INSERT INTO public.predictive_sla_configs (
                    sla_config_id, config_version, category_code, subcategory_code,
                    department_code, stage_name, target_hours, calendar_mode,
                    at_risk_threshold_pct, imminent_threshold_pct, pause_allowed,
                    max_extension_hours, approval_status, approved_by,
                    effective_from, source_reference, created_at, updated_at
                ) VALUES (
                    :cid, '1.0', :cat, :sub, :dc, :stg, :hrs, :mode,
                    :ar, :im, :pa, :ext, 'APPROVED', :by, :eff, :ref, :now, :now
                )
                ON CONFLICT (sla_config_id) DO UPDATE SET
                    department_code = EXCLUDED.department_code,
                    target_hours = EXCLUDED.target_hours,
                    calendar_mode = EXCLUDED.calendar_mode,
                    at_risk_threshold_pct = EXCLUDED.at_risk_threshold_pct,
                    imminent_threshold_pct = EXCLUDED.imminent_threshold_pct,
                    approval_status = 'APPROVED',
                    approved_by = EXCLUDED.approved_by,
                    source_reference = EXCLUDED.source_reference,
                    updated_at = :now
                """
            ),
            {
                "cid": cfg_id,
                "cat": cat,
                "sub": sub,
                "dc": req.department_code.strip().upper() or "UNCONFIGURED",
                "stg": req.stage_name.strip().upper(),
                "hrs": int(req.target_hours),
                "mode": req.calendar_mode,
                "ar": float(req.at_risk_threshold_pct),
                "im": float(req.imminent_threshold_pct),
                "pa": bool(req.pause_allowed),
                "ext": int(req.max_extension_hours),
                "by": scope.actor_ref,
                "eff": now_utc,
                "ref": req.source_reference.strip(),
                "now": now_utc,
            },
        )
        if sub:
            await session.execute(
                text(
                    "UPDATE public.cipher_category_master "
                    "SET sla_hours = :hrs, sla_calendar_mode = :mode, updated_at = :now "
                    "WHERE category_code = :cat AND subcategory_code = :sub"
                ),
                {"hrs": int(req.target_hours), "mode": req.calendar_mode, "now": now_utc, "cat": cat, "sub": sub},
            )
        else:
            await session.execute(
                text(
                    "UPDATE public.cipher_category_master "
                    "SET sla_hours = :hrs, sla_calendar_mode = :mode, updated_at = :now "
                    "WHERE category_code = :cat"
                ),
                {"hrs": int(req.target_hours), "mode": req.calendar_mode, "now": now_utc, "cat": cat},
            )
        await record_audit_event(
            session,
            event_type="sla_config_approved",
            actor_ref=scope.actor_ref,
            details={"sla_config_id": cfg_id, "category_code": cat, "target_hours": req.target_hours, "source_reference": req.source_reference.strip()},
        )
        await session.commit()
        invalidate_predictive_caches()
        return {"sla_config_id": cfg_id, "category_code": cat, "target_hours": req.target_hours, "approval_status": "APPROVED"}

    async def seed_statutory_sla_configs(
        self,
        session: AsyncSession,
        scope: AdminScope,
    ) -> dict[str, Any]:
        """Idempotently load verified statutory SLA targets from domain_sla_benchmarks.json."""
        if scope.role not in DISTRICT_ADMIN_ROLES:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only District Administrators may approve statutory SLA rules.",
            )
        if not BENCHMARKS_JSON_PATH.exists():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Statutory benchmark configuration file is missing.",
            )
        raw = json.loads(BENCHMARKS_JSON_PATH.read_text(encoding="utf-8"))
        domains = raw.get("domains") or {}
        cyber = domains.get("CYBERCRIME") or {}
        women = domains.get("WOMEN_SAFETY") or {}
        child = domains.get("CHILD_PROTECTION") or {}

        cyber_slas = cyber.get("statutory_slas") or {}
        women_slas = women.get("statutory_slas") or {}
        child_slas = child.get("statutory_slas") or {}

        rules = [
            SlaConfigCreateRequest(
                category_code="CYBERCRIME",
                department_code="DEPT_CYBERCRIME",
                stage_name="RESOLUTION",
                target_hours=int(cyber_slas.get("efir_registration_hours") or 72),
                calendar_mode="CALENDAR_24X7",
                source_reference=str(cyber_slas.get("rbi_2017_2026_framework") or "e-FIR 72h statutory benchmark"),
            ),
            SlaConfigCreateRequest(
                category_code="ONLINE_FRAUD",
                department_code="DEPT_ONLINE_FRAUD",
                stage_name="RESOLUTION",
                target_hours=int(cyber_slas.get("golden_hour_freeze_hours") or 24),
                calendar_mode="CALENDAR_24X7",
                source_reference="Golden Hour Freeze 24h / " + str(cyber_slas.get("rbi_2017_2026_framework") or "RBI Zero-Liability Circular"),
            ),
            SlaConfigCreateRequest(
                category_code="WOMEN_SAFETY",
                department_code="DEPT_WOMEN_SAFETY",
                stage_name="RESOLUTION",
                target_hours=int(women_slas.get("meity_ncii_takedown_hours") or 24),
                calendar_mode="CALENDAR_24X7",
                source_reference="MeitY NCII 24h Takedown / " + str(women_slas.get("confidentiality_statute") or "BNS Sec. 72"),
            ),
            SlaConfigCreateRequest(
                category_code="CHILD_SAFETY",
                department_code="DEPT_CHILD_SAFETY",
                stage_name="RESOLUTION",
                target_hours=int(child_slas.get("cwc_production_hours") or 24),
                calendar_mode="CALENDAR_24X7",
                source_reference=str(child_slas.get("cwc_statute") or "POCSO Sec. 19(6) / JJ Act Sec. 31"),
            ),
        ]
        seeded: list[dict[str, Any]] = []
        for rule in rules:
            res = await self.create_sla_config(session, scope, rule)
            seeded.append(res)
        return {"seeded_count": len(seeded), "configs": seeded, "source": "domain_sla_benchmarks.json"}

    async def run_sla_escalation_check(
        self,
        session: AsyncSession,
        scope: AdminScope,
        *,
        limit: int = 50,
    ) -> dict[str, Any]:
        """Generate idempotent escalation recommendation alerts for BREACHED/BREACH_IMMINENT cases.

        Preserves safeguarding restrictions for WOMEN_SAFETY / CHILD_SAFETY (never auto-mutates).
        """
        now_utc = datetime.now(timezone.utc)
        configs = await self._load_sla_configs(session)
        rows = (
            await session.execute(
                text(
                    "SELECT grievance_id, domain_id, subgroup_id, status, sensitivity_flag, "
                    "provenance_json, created_at FROM public.grievances "
                    "WHERE LOWER(status) NOT IN ('resolved', 'closed') "
                    "ORDER BY created_at ASC LIMIT :lim"
                ),
                {"lim": max(1, min(100, limit))},
            )
        ).mappings().all()

        escalations_created = 0
        flagged_cases: list[dict[str, Any]] = []
        for r in rows:
            dom = str(r["domain_id"]).strip().upper() if r.get("domain_id") else None
            is_sens = bool(r.get("sensitivity_flag"))
            if not scope.can_access_grievance_row(dom, is_sens):
                continue
            prov = _safe_json_loads(r.get("provenance_json")) or {}
            if not isinstance(prov, dict):
                prov = {}
            sla_res = evaluate_sla_risk(
                category_code=dom,
                subcategory_code=str(r["subgroup_id"]).upper() if r.get("subgroup_id") else None,
                status=str(r["status"]),
                started_at=r["created_at"],
                now=now_utc,
                configs=configs,
                assigned_officer=str(prov.get("assigned_officer") or "").strip() or None,
            )
            if sla_res.risk_state not in {"BREACHED", "BREACH_IMMINENT"}:
                continue
            rec_scope = (
                "RESTRICTED_SPECIALIST"
                if (is_sens or (dom in RESTRICTED_DOMAINS))
                else "DISTRICT_SUPERVISOR"
            )
            al = await self._persist_idempotent_alert(
                session,
                alert_type="SLA_ESCALATION_RECOMMENDED",
                grievance_id=str(r["grievance_id"]),
                root_incident_id=None,
                domain_id=dom,
                severity="CRITICAL" if sla_res.risk_state == "BREACHED" else "HIGH",
                prediction_id=None,
                recipient_scope=rec_scope,
                evidence={
                    "risk_state": sla_res.risk_state,
                    "explanation": sla_res.explanation,
                    "elapsed_hours": sla_res.elapsed_hours,
                    "remaining_hours": sla_res.remaining_hours,
                    "deadline_at": sla_res.deadline_at.isoformat() if sla_res.deadline_at else None,
                    "assigned_department": prov.get("assigned_department"),
                    "assigned_officer": prov.get("assigned_officer_label") or prov.get("assigned_officer"),
                    "safeguarding_hold": bool(is_sens or (dom in RESTRICTED_DOMAINS)),
                },
                reason_codes=sla_res.reason_codes + ["ESCALATION_RECOMMENDED"],
                policy_version=sla_res.sla_config_version or "none",
                trace_id=f"esc-{now_utc.strftime('%Y%m%d')}",
                now_utc=now_utc,
            )
            if al:
                escalations_created += 1
            flagged_cases.append(
                {
                    "grievance_id": str(r["grievance_id"]),
                    "domain_id": dom,
                    "risk_state": sla_res.risk_state,
                    "remaining_hours": sla_res.remaining_hours,
                    "safeguarding_hold": bool(is_sens or (dom in RESTRICTED_DOMAINS)),
                    "alert_created": bool(al),
                }
            )
        await session.commit()
        return {
            "checked": len(rows),
            "flagged_for_escalation": len(flagged_cases),
            "escalations_created": escalations_created,
            "cases": flagged_cases[:25],
            "evaluated_at": now_utc.isoformat(),
        }
