"""Intelligent Prioritization Engine & Incident Cluster Prioritization.

Explainable, configurable, rule-based operational scoring — never treats AI-generated
allegations as verified facts and never silently merges or deletes grievances.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin_dashboard.authz import DISTRICT_ADMIN_ROLES, RESTRICTED_DOMAINS, AdminScope
from app.governance.security import record_audit_event

PriorityLevel = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]

# Documented configurable weights (0-100 bounded final score)
PRIORITY_WEIGHTS: dict[str, float] = {
    "emergency_flag": 35.0,
    "severity_critical": 30.0,
    "severity_high": 22.0,
    "severity_medium": 10.0,
    "severity_low": 2.0,
    "urgency_immediate": 20.0,
    "urgency_high": 12.0,
    "vulnerability_safeguarding": 22.0,  # WOMEN_SAFETY / CHILD_SAFETY / sensitive_flag
    "sla_breached": 28.0,
    "sla_imminent": 20.0,
    "sla_at_risk": 12.0,
    "age_per_day": 1.5,
    "age_cap": 15.0,
    "cluster_per_extra_case": 4.0,
    "cluster_cap": 16.0,
    "human_review_pending": 6.0,
    "escalation_status": 15.0,
}

LEVEL_THRESHOLDS: list[tuple[float, PriorityLevel]] = [
    (80.0, "CRITICAL"),
    (60.0, "HIGH"),
    (35.0, "MEDIUM"),
    (0.0, "LOW"),
]


@dataclass(slots=True)
class PriorityScoreResult:
    score: float
    level: PriorityLevel
    reasons: list[str] = field(default_factory=list)
    needs_human_review: bool = False
    uncertainty_reasons: list[str] = field(default_factory=list)
    cluster_size: int = 1
    cluster_boost: float = 0.0
    sla_remaining_hours: float | None = None
    is_overdue: bool = False
    recommended_next_action: str = "Review intake record and assign responsible owner."
    ai_caveat: str = (
        "Priority score is a rule-based operational triage signal, not a verified legal determination."
    )


def _score_to_level(score: float) -> PriorityLevel:
    for thresh, lvl in LEVEL_THRESHOLDS:
        if score >= thresh:
            return lvl
    return "LOW"


class IntelligentPrioritizationEngine:
    """Calculates explainable operational priority scores across live grievance records."""

    def __init__(self, weights: dict[str, float] | None = None) -> None:
        self.weights = dict(PRIORITY_WEIGHTS)
        if weights:
            self.weights.update(weights)

    def score_grievance(
        self,
        *,
        domain_id: str | None,
        status: str,
        created_at: datetime,
        severity: str | None = None,
        urgency: str | None = None,
        is_emergency: bool = False,
        sensitivity_flag: bool = False,
        human_review_required: bool = False,
        sla_status: str = "UNCONFIGURED",
        sla_remaining_hours: float | None = None,
        classification_status: str | None = None,
        ai_confidence: float | None = None,
        cluster_size: int = 1,
        similarity_score: float | None = None,
        has_assignee: bool = False,
        now_utc: datetime | None = None,
    ) -> PriorityScoreResult:
        now = now_utc or datetime.now(timezone.utc)
        st = (status or "").strip().lower()
        dom = (domain_id or "").strip().upper()
        w = self.weights

        if st in {"resolved", "closed"}:
            return PriorityScoreResult(
                score=0.0,
                level="LOW",
                reasons=["Case is resolved/closed"],
                cluster_size=max(1, cluster_size),
                sla_remaining_hours=sla_remaining_hours,
                is_overdue=False,
                recommended_next_action="Archive and verify citizen acknowledgement.",
            )

        score = 0.0
        reasons: list[str] = []
        uncertainty: list[str] = []

        # 1. Emergency / immediate harm
        if is_emergency:
            score += w["emergency_flag"]
            reasons.append("Emergency harm flag active")

        # 2. Severity input
        sev = (severity or "").strip().upper()
        if sev == "CRITICAL":
            score += w["severity_critical"]
            reasons.append("Critical severity")
        elif sev == "HIGH":
            score += w["severity_high"]
            reasons.append("High severity")
        elif sev == "MEDIUM":
            score += w["severity_medium"]
            reasons.append("Medium severity")
        elif sev == "LOW":
            score += w["severity_low"]
        else:
            uncertainty.append("Severity not yet assessed")

        # 3. Urgency input
        urg = (urgency or "").strip().upper()
        if urg in {"IMMEDIATE", "CRITICAL"}:
            score += w["urgency_immediate"]
            reasons.append("Immediate urgency")
        elif urg == "HIGH":
            score += w["urgency_high"]
            reasons.append("High urgency")

        # 4. Vulnerability / safeguarding (Women & Child Safety or sensitive flag)
        is_vulnerable = sensitivity_flag or dom in RESTRICTED_DOMAINS
        if is_vulnerable:
            score += w["vulnerability_safeguarding"]
            reasons.append(f"Safeguarding / sensitive ({dom or 'RESTRICTED'})")

        # 5. Statutory SLA / overdue risk
        sla_up = (sla_status or "UNCONFIGURED").upper()
        is_overdue = sla_up == "BREACHED" or (sla_remaining_hours is not None and sla_remaining_hours < 0)
        if is_overdue:
            score += w["sla_breached"]
            reasons.append(
                f"SLA overdue ({abs(round(sla_remaining_hours, 1))}h past)"
                if sla_remaining_hours is not None
                else "SLA overdue"
            )
        elif sla_up == "BREACH_IMMINENT":
            score += w["sla_imminent"]
            reasons.append(
                f"SLA breach imminent ({round(sla_remaining_hours, 1)}h left)"
                if sla_remaining_hours is not None
                else "SLA breach imminent"
            )
        elif sla_up == "AT_RISK":
            score += w["sla_at_risk"]
            reasons.append(
                f"SLA at risk ({round(sla_remaining_hours, 1)}h left)"
                if sla_remaining_hours is not None
                else "SLA at risk"
            )

        # 6. Escalation state
        if st == "escalated":
            score += w["escalation_status"]
            reasons.append("Escalated case status")

        # 7. Unresolved age
        created_utc = created_at.replace(tzinfo=timezone.utc) if created_at.tzinfo is None else created_at
        age_days = max(0.0, (now - created_utc).total_seconds() / 86400.0)
        age_boost = min(w["age_cap"], age_days * w["age_per_day"])
        if age_boost >= 3.0:
            score += age_boost
            reasons.append(f"Unresolved {int(age_days)}d")

        # 8. Incident cluster impact boost (never merges cases)
        eff_cluster = max(1, int(cluster_size))
        cluster_boost = 0.0
        if eff_cluster > 1:
            cluster_boost = min(w["cluster_cap"], (eff_cluster - 1) * w["cluster_per_extra_case"])
            score += cluster_boost
            reasons.append(f"Related cluster ({eff_cluster} grievances)")

        # 9. Uncertainty & human-review checks
        if human_review_required:
            score += w["human_review_pending"]
            reasons.append("Human review required")
        cls_up = (classification_status or "").strip().upper()
        if cls_up in {"UNCERTAIN", "OUT_OF_SCOPE", "REQUIRES_CLARIFICATION", "RESTRICTED_REVIEW"}:
            uncertainty.append(f"Classification status: {cls_up}")
        if ai_confidence is not None and ai_confidence < 0.70:
            uncertainty.append(f"Low AI confidence ({int(round(ai_confidence * 100))}%)")
        if similarity_score is not None and 0.0 < similarity_score < 0.85:
            uncertainty.append(f"Uncertain incident link ({int(round(similarity_score * 100))}%)")
        if not dom:
            uncertainty.append("Domain unassigned")

        bounded = round(max(0.0, min(100.0, score)), 1)
        level = _score_to_level(bounded)
        needs_hr = bool(human_review_required or is_vulnerable or uncertainty)

        if is_overdue:
            next_action = "Escalate immediately — statutory SLA breached."
        elif is_vulnerable and needs_hr:
            next_action = "Complete mandatory safeguarding human review."
        elif human_review_required or uncertainty:
            next_action = "Verify AI assessment and complete human review."
        elif not has_assignee:
            next_action = "Assign department and responsible officer."
        elif eff_cluster > 1:
            next_action = "Inspect related incident cluster (keep IDs separate)."
        else:
            next_action = "Advance investigation and update complainant."

        return PriorityScoreResult(
            score=bounded,
            level=level,
            reasons=reasons or ["Standard intake queue priority"],
            needs_human_review=needs_hr,
            uncertainty_reasons=uncertainty,
            cluster_size=eff_cluster,
            cluster_boost=round(cluster_boost, 1),
            sla_remaining_hours=round(sla_remaining_hours, 2) if sla_remaining_hours is not None else None,
            is_overdue=is_overdue,
            recommended_next_action=next_action,
        )


_default_engine = IntelligentPrioritizationEngine()


async def reassess_grievance_priority(
    session: AsyncSession,
    scope: AdminScope,
    grievance_id: str,
    *,
    reason: str = "Manual reassessment",
) -> dict[str, Any]:
    """Recompute and persist priority score with immutable audit history on change."""
    row = (
        await session.execute(
            text(
                "SELECT g.grievance_id, g.conversation_id, g.domain_id, g.status, g.created_at, "
                "g.sensitivity_flag, g.human_review_required, g.classification_status, "
                "g.priority_score, g.provenance_json, "
                "(SELECT COUNT(*) FROM public.root_incident_members m2 "
                " WHERE m2.active = true AND m2.root_incident_id = ("
                "   SELECT m1.root_incident_id FROM public.root_incident_members m1 "
                "   WHERE m1.grievance_id = g.grievance_id AND m1.active = true LIMIT 1"
                " )) AS cluster_size "
                "FROM public.grievances g WHERE g.grievance_id = :gid"
            ),
            {"gid": grievance_id},
        )
    ).mappings().first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")
    dom = str(row["domain_id"]).strip().upper() if row.get("domain_id") else None
    if not scope.can_access_grievance_row(dom, bool(row.get("sensitivity_flag"))):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

    pj = row.get("provenance_json")
    prov = pj if isinstance(pj, dict) else {}
    if isinstance(pj, str):
        try:
            parsed = json.loads(pj)
            prov = parsed if isinstance(parsed, dict) else {}
        except Exception:
            prov = {}

    res = _default_engine.score_grievance(
        domain_id=dom,
        status=str(row["status"]),
        created_at=row["created_at"],
        severity=str(prov.get("severity") or "") or None,
        urgency=str(prov.get("urgency") or "") or None,
        is_emergency=bool(prov.get("emergency_flag") is True),
        sensitivity_flag=bool(row.get("sensitivity_flag")),
        human_review_required=bool(row.get("human_review_required")),
        classification_status=str(row.get("classification_status") or "") or None,
        cluster_size=int(row.get("cluster_size") or 1),
        has_assignee=bool(prov.get("assigned_officer") or prov.get("assigned_department")),
    )
    prev_score = float(row["priority_score"]) if row.get("priority_score") is not None else None
    changed = prev_score is None or abs(prev_score - res.score) >= 0.5
    if changed:
        await session.execute(
            text(
                "UPDATE public.grievances "
                "SET priority_score = :ps, priority_reasons = CAST(:pr AS jsonb) "
                "WHERE grievance_id = :gid"
            ),
            {
                "ps": res.score,
                "pr": json.dumps(res.reasons),
                "gid": grievance_id,
            },
        )
        await record_audit_event(
            session,
            event_type="priority_reassessed",
            conversation_id=str(row["conversation_id"]),
            grievance_id=grievance_id,
            actor_ref=scope.actor_ref,
            details={
                "previous_score": prev_score,
                "new_score": res.score,
                "priority_level": res.level,
                "reasons": res.reasons,
                "uncertainty_reasons": res.uncertainty_reasons,
                "trigger_reason": reason,
            },
        )
        await session.commit()
    return {
        "grievance_id": grievance_id,
        "changed": changed,
        "previous_score": prev_score,
        "priority_score": res.score,
        "priority_level": res.level,
        "reasons": res.reasons,
        "needs_human_review": res.needs_human_review,
        "uncertainty_reasons": res.uncertainty_reasons,
        "recommended_next_action": res.recommended_next_action,
    }


async def recalculate_queue_priorities(
    session: AsyncSession,
    scope: AdminScope,
    *,
    limit: int = 100,
) -> dict[str, Any]:
    """Batch-recalculate operational priority scores for active authorized grievances."""
    if scope.role not in DISTRICT_ADMIN_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only District Administrators may run batch priority recalculation.",
        )
    rows = (
        await session.execute(
            text(
                "SELECT grievance_id FROM public.grievances "
                "WHERE LOWER(status) NOT IN ('resolved', 'closed') "
                "ORDER BY created_at DESC LIMIT :lim"
            ),
            {"lim": max(1, min(250, limit))},
        )
    ).scalars().all()
    updated = 0
    for gid in rows:
        out = await reassess_grievance_priority(
            session, scope, str(gid), reason="Scheduled batch priority recalculation"
        )
        if out["changed"]:
            updated += 1
    return {"scanned": len(rows), "updated": updated}


async def get_incident_clusters(
    session: AsyncSession,
    scope: AdminScope,
    *,
    limit: int = 30,
) -> list[dict[str, Any]]:
    """Return prioritized incident groups without merging or mutating individual grievances."""
    rows = (
        await session.execute(
            text(
                """
                SELECT ri.root_incident_id, ri.primary_domain, ri.human_approval_status AS incident_status,
                       ri.created_at,
                       COUNT(m.grievance_id) AS member_count,
                       MIN(m.similarity_score) AS min_similarity,
                       MAX(m.similarity_score) AS max_similarity,
                       ARRAY_AGG(DISTINCT m.relationship_type) AS rel_types,
                       ARRAY_AGG(m.grievance_id ORDER BY m.created_at DESC) AS grievance_ids,
                       BOOL_OR(g.sensitivity_flag) AS any_sensitive,
                       BOOL_OR(g.human_review_required) AS any_human_review,
                       MAX(COALESCE(g.priority_score, 0)) AS max_priority_score,
                       ARRAY_AGG(DISTINCT NULLIF(g.location, 'Unspecified')) AS locations
                FROM public.root_incidents ri
                JOIN public.root_incident_members m
                  ON m.root_incident_id = ri.root_incident_id AND m.active = true
                JOIN public.grievances g ON g.grievance_id = m.grievance_id
                GROUP BY ri.root_incident_id, ri.primary_domain, ri.human_approval_status, ri.created_at
                HAVING COUNT(m.grievance_id) >= 1
                ORDER BY COUNT(m.grievance_id) DESC, MAX(COALESCE(g.priority_score, 0)) DESC
                LIMIT :lim
                """
            ),
            {"lim": max(1, min(100, limit))},
        )
    ).mappings().all()
    out: list[dict[str, Any]] = []
    for r in rows:
        dom = str(r["primary_domain"]).strip().upper() if r.get("primary_domain") else None
        any_sens = bool(r.get("any_sensitive"))
        if not scope.can_access_grievance_row(dom, any_sens):
            continue
        member_cnt = int(r["member_count"] or 0)
        min_sim = float(r["min_similarity"]) if r.get("min_similarity") is not None else None
        max_prio = float(r["max_priority_score"] or 0.0)
        combined = round(min(100.0, max_prio + max(0, member_cnt - 1) * 5.0), 1)
        rel_types = [str(x) for x in (r.get("rel_types") or []) if x]
        uncertain = bool(min_sim is not None and min_sim < 0.85)
        locs = [str(x) for x in (r.get("locations") or []) if x]
        out.append(
            {
                "root_incident_id": str(r["root_incident_id"]),
                "primary_domain": dom,
                "incident_status": str(r["incident_status"]),
                "member_count": member_cnt,
                "combined_priority_score": combined,
                "priority_level": _score_to_level(combined),
                "relationship_types": rel_types,
                "grouping_reason": f"Grouped by {', '.join(rel_types) or 'similarity match'} (individual IDs preserved).",
                "needs_human_review": uncertain or bool(r.get("any_human_review")),
                "min_similarity": round(min_sim, 3) if min_sim is not None else None,
                "locations": [] if (any_sens and not scope.sensitive_clearance) else locs[:4],
                "grievance_ids": [str(x) for x in (r.get("grievance_ids") or [])][:10],
                "created_at": r["created_at"].isoformat() if r.get("created_at") else None,
            }
        )
    out.sort(key=lambda c: (-c["combined_priority_score"], -c["member_count"]))
    return out
