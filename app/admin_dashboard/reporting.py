"""Cached Grievance Intelligence & Operational Reporting Service (live DB aggregations only)."""

from __future__ import annotations

import json
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin_dashboard.authz import AdminScope
from app.admin_dashboard.prioritization import IntelligentPrioritizationEngine

_REPORT_CACHE_TTL_S = 60.0
_REPORT_CACHE: dict[tuple[Any, ...], tuple[float, dict[str, Any]]] = {}


def invalidate_report_cache() -> None:
    _REPORT_CACHE.clear()


class OperationalReportingService:
    """Computes genuine periodic operational reports with caching and actionable insights."""

    def __init__(self) -> None:
        self._engine = IntelligentPrioritizationEngine()

    async def generate_operational_report(
        self,
        session: AsyncSession,
        scope: AdminScope,
        *,
        period_days: int = 30,
        domain: str | None = None,
        department_code: str | None = None,
        priority_level: str | None = None,
        status_filter: str | None = None,
        force_refresh: bool = False,
    ) -> dict[str, Any]:
        days = max(1, min(365, int(period_days)))
        norm_dom = (domain or "").strip().upper() or None
        norm_dept = (department_code or "").strip().upper() or None
        norm_prio = (priority_level or "").strip().upper() or None
        norm_st = (status_filter or "").strip().lower() or None

        cache_key = (
            id(session.bind),
            scope.role,
            scope.sensitive_clearance,
            scope.allowed_domains,
            days,
            norm_dom,
            norm_dept,
            norm_prio,
            norm_st,
        )
        now_m = time.monotonic()
        if not force_refresh:
            cached = _REPORT_CACHE.get(cache_key)
            if cached and cached[0] > now_m:
                return cached[1]

        now_utc = datetime.now(timezone.utc)
        cutoff = now_utc - timedelta(days=days)

        rows = (
            await session.execute(
                text(
                    """
                    SELECT g.grievance_id, g.domain_id, g.status, g.created_at,
                           g.sensitivity_flag, g.human_review_required, g.location,
                           g.classification_status, g.provenance_json,
                           (SELECT sa.estimated_risk FROM public.sla_alerts sa
                            WHERE sa.grievance_id = g.grievance_id
                            ORDER BY sa.created_at DESC LIMIT 1) AS latest_sla_risk,
                           (SELECT COUNT(*) FROM public.root_incident_members m2
                            WHERE m2.active = true AND m2.root_incident_id = (
                              SELECT m1.root_incident_id FROM public.root_incident_members m1
                              WHERE m1.grievance_id = g.grievance_id AND m1.active = true LIMIT 1
                            )) AS cluster_size
                    FROM public.grievances g
                    ORDER BY g.created_at DESC
                    """
                )
            )
        ).mappings().all()

        pending_approvals = int(
            (
                await session.execute(
                    text("SELECT COUNT(*) FROM public.agent_action_executions WHERE status = 'REQUIRES_HUMAN_APPROVAL'")
                )
            ).scalar()
            or 0
        )

        new_count = 0
        critical_count = 0
        high_count = 0
        unassigned_count = 0
        overdue_count = 0
        completed_count = 0
        total_authorized = 0
        cluster_grievances = 0

        geo_counter: Counter[str] = Counter()
        dept_pending: Counter[str] = Counter()
        dept_breached: Counter[str] = Counter()
        dom_counter: Counter[str] = Counter()
        prio_counter: Counter[str] = Counter()

        for r in rows:
            dom = str(r["domain_id"]).strip().upper() if r.get("domain_id") else None
            is_sens = bool(r.get("sensitivity_flag"))
            if not scope.can_access_grievance_row(dom, is_sens):
                continue
            if norm_dom and dom != norm_dom:
                continue

            st = str(r["status"]).strip().lower()
            if norm_st and st != norm_st:
                continue

            pj = r.get("provenance_json")
            prov = pj if isinstance(pj, dict) else {}
            if isinstance(pj, str):
                try:
                    parsed = json.loads(pj)
                    prov = parsed if isinstance(parsed, dict) else {}
                except Exception:
                    prov = {}

            dept = str(prov.get("assigned_department") or "").strip().upper() or None
            if norm_dept and dept != norm_dept:
                continue

            csize = int(r.get("cluster_size") or 1)
            sla_risk = str(r.get("latest_sla_risk") or "UNCONFIGURED").upper()
            scored = self._engine.score_grievance(
                domain_id=dom,
                status=st,
                created_at=r["created_at"],
                severity=str(prov.get("severity") or "") or None,
                urgency=str(prov.get("urgency") or "") or None,
                is_emergency=bool(prov.get("emergency_flag") is True),
                sensitivity_flag=is_sens,
                human_review_required=bool(r.get("human_review_required")),
                sla_status=sla_risk,
                classification_status=str(r.get("classification_status") or "") or None,
                cluster_size=csize,
                has_assignee=bool(prov.get("assigned_officer") or dept),
                now_utc=now_utc,
            )
            if norm_prio and scored.level != norm_prio:
                continue

            total_authorized += 1
            created_dt = r["created_at"]
            if created_dt.tzinfo is None:
                created_dt = created_dt.replace(tzinfo=timezone.utc)
            if created_dt >= cutoff:
                new_count += 1

            is_terminal = st in {"resolved", "closed"}
            if is_terminal:
                completed_count += 1
            else:
                dom_counter[dom or "UNCLASSIFIED"] += 1
                prio_counter[scored.level] += 1
                if scored.level == "CRITICAL":
                    critical_count += 1
                elif scored.level == "HIGH":
                    high_count += 1
                if not prov.get("assigned_officer") and not dept:
                    unassigned_count += 1
                if scored.is_overdue:
                    overdue_count += 1
                    dept_breached[dept or dom or "UNASSIGNED"] += 1
                dept_pending[dept or dom or "UNASSIGNED"] += 1
                if csize > 1:
                    cluster_grievances += 1

            loc = str(r.get("location") or "").strip()
            if (
                loc
                and loc.lower() not in {"unspecified", "unknown", "none", "n/a"}
                and not (is_sens and not scope.sensitive_clearance)
            ):
                geo_counter[loc] += 1

        insights: list[str] = []
        if overdue_count > 0:
            insights.append(f"{overdue_count} active grievance(s) have breached approved statutory SLA deadlines and need escalation.")
        if critical_count > 0:
            insights.append(f"{critical_count} active case(s) are scored CRITICAL based on severity, safeguarding flags, or SLA urgency.")
        if unassigned_count > 0:
            insights.append(f"{unassigned_count} active grievance(s) have no department or officer assigned yet.")
        if dept_breached:
            top_d, top_c = dept_breached.most_common(1)[0]
            insights.append(f"Highest SLA breach concentration is in {top_d} ({top_c} overdue case(s)).")
        if cluster_grievances > 0:
            insights.append(f"{cluster_grievances} active grievance(s) belong to related incident clusters (individual IDs preserved).")
        if not insights:
            insights.append("No overdue, critical, or unassigned bottlenecks detected in the current scope.")

        report = {
            "period_days": days,
            "generated_at": now_utc.isoformat(),
            "filters": {
                "domain": norm_dom,
                "department_code": norm_dept,
                "priority_level": norm_prio,
                "status": norm_st,
            },
            "metrics": {
                "total_authorized": total_authorized,
                "new_grievances": new_count,
                "critical_cases": critical_count,
                "high_priority_cases": high_count,
                "unassigned_cases": unassigned_count,
                "overdue_cases": overdue_count,
                "pending_approvals": pending_approvals,
                "completed_resolutions": completed_count,
                "recurring_cluster_grievances": cluster_grievances,
            },
            "by_priority": [{"key": k, "count": v} for k, v in prio_counter.most_common()],
            "by_domain": [{"key": k, "count": v} for k, v in dom_counter.most_common()],
            "geographic_hotspots": [{"location": k, "count": v} for k, v in geo_counter.most_common(8)],
            "department_workload": [
                {
                    "department_or_domain": k,
                    "pending_count": v,
                    "breached_count": dept_breached.get(k, 0),
                }
                for k, v in dept_pending.most_common(10)
            ],
            "actionable_insights": insights,
        }
        _REPORT_CACHE[cache_key] = (now_m + _REPORT_CACHE_TTL_S, report)
        return report
