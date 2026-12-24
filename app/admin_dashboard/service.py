"""Live PostgreSQL data service for the CIPHER Administrator Queue Dashboard.

Queries ONLY authoritative persisted CIPHER tables:
- public.grievances
- public.cipher_category_master
- public.cipher_policy_master
- public.root_incidents / public.root_incident_members / public.grievance_match_events
- public.policy_decisions
- public.grievance_ai_analyses
- public.grievance_status_events
- public.evidence_records
- public.audit_events

Never synthesizes or fabricates operational KPIs, summaries, assignments, SLA deadlines,
emergency flags, or demonstration grievance rows.
"""

from __future__ import annotations

import asyncio
import json
import math
import re
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.action_orchestrator.lifecycle import VALID_TRANSITIONS, is_transition_valid
from app.admin_dashboard.authz import (
    ALL_CIPHER_DOMAINS,
    DISTRICT_ADMIN_ROLES,
    DOMAIN_ADMIN_PROFILES,
    RESTRICTED_DOMAINS,
    AdminScope,
)
from app.admin_dashboard.resolution_prediction import (
    evaluate_case_completeness,
    evaluate_resolution_timeline,
)
from app.admin_dashboard.schemas import (
    AdminActivityItemOut,
    AdminAiBriefOut,
    AdminAnalyticsBucket,
    AdminAnalyticsResponse,
    AdminAssignableAdminOut,
    AdminAssignableOptionsResponse,
    AdminAuditItemOut,
    AdminBulkTriageRequest,
    AdminBulkTriageResponse,
    AdminCaseDashboardResponse,
    AdminCaseDecisionTraceResponse,
    AdminCaseDetailResponse,
    AdminDuplicateLinkSummary,
    AdminEvidenceItemOut,
    AdminFilterOptionsResponse,
    AdminKpisResponse,
    AdminOptionItem,
    AdminPolicySummary,
    AdminQueueItem,
    AdminQueueResponse,
    AdminRelatedIncidentMemberOut,
    AdminStatusEventOut,
    AdminTimelinePaginationOut,
    AdminTriageActionRequest,
    AdminTriageActionResponse,
)
from app.timeline_ordering import (
    paginate_sorted_timeline,
    parse_event_timestamp,
    sort_timeline_items,
)

TERMINAL_STATUSES: frozenset[str] = frozenset({"resolved", "closed"})
PRIORITY_OVERRIDE_SCORES: dict[str, int] = {
    "P1": 100,
    "P2": 75,
    "P3": 45,
    "P4": 15,
}
ALLOWED_TRANSITION_STATUSES: frozenset[str] = frozenset(
    {
        "registered",
        "pending",
        "triaged",
        "in_review",
        "under_investigation",
        "clarification_required",
        "escalated",
        "resolved",
        "disputed",
        "reopened",
        "closed",
    }
)
ALLOWED_SORT_COLUMNS: dict[str, str] = {
    "priority": "priority",
    "created_at": "created_at",
    "grievance_id": "grievance_id",
    "status": "status",
    "domain_id": "domain_id",
}

DOMAIN_LABELS: dict[str, str] = {
    "CYBERCRIME": "Cybercrime",
    "ONLINE_FRAUD": "Online Fraud",
    "WOMEN_SAFETY": "Women Safety",
    "CHILD_SAFETY": "Child Safety",
    "UNCLASSIFIED": "Unclassified / Pending Review",
}

STATUS_LABELS: dict[str, str] = {
    "registered": "Registered",
    "pending": "Pending Triage",
    "triaged": "Triaged",
    "in_review": "In Review",
    "under_investigation": "Under Investigation",
    "clarification_required": "Clarification Required",
    "escalated": "Escalated",
    "resolved": "Resolved",
    "disputed": "Disputed",
    "reopened": "Reopened",
    "closed": "Closed",
}

CHANNEL_LABELS: dict[str, str] = {
    "web_portal": "Web Portal",
    "web": "Web Intake",
    "telegram": "Telegram",
    "gmail": "Gmail",
    "whatsapp": "WhatsApp",
}


def _safe_json_loads(raw: Any) -> Any:
    if raw is None or raw == "":
        return None
    if isinstance(raw, (list, dict)):
        return raw
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return None


_PII_AUDIT_KEYS = frozenset(
    {"reason", "note", "citizen_name", "citizen_email", "email", "description", "original_text", "normalized_text", "location"}
)


def _redact_audit_details(details: Any) -> dict[str, Any]:
    if not isinstance(details, dict):
        return {}
    out: dict[str, Any] = {}
    for k, v in details.items():
        if str(k).lower() in _PII_AUDIT_KEYS:
            out[str(k)] = "[REDACTED_IDENTITY_PROTECTION]"
        else:
            out[str(k)] = v
    return out


def _mask_email(email: str | None) -> str | None:
    if not email or "@" not in email:
        return None
    local, domain = email.split("@", 1)
    if len(local) <= 2:
        return f"{local[0]}***@{domain}"
    return f"{local[:2]}***@{domain}"


def _status_label(raw: str) -> str:
    return STATUS_LABELS.get(raw.strip().lower(), raw.replace("_", " ").title())


def _domain_label(raw: str | None) -> str:
    key = (raw or "UNCLASSIFIED").strip().upper()
    return DOMAIN_LABELS.get(key, raw or "Unclassified")


def _extract_provenance_meta(provenance_raw: str | None) -> dict[str, Any]:
    data = _safe_json_loads(provenance_raw)
    if not isinstance(data, dict):
        return {}
    return data


def _compute_sla_for_row(
    *,
    created_at: datetime,
    status_val: str,
    cat_meta: dict[str, Any] | None,
    now_utc: datetime,
) -> tuple[str, int | None, float | None]:
    if status_val.strip().lower() in TERMINAL_STATUSES:
        return "NOT_APPLICABLE", None, None
    if not cat_meta:
        return "UNCONFIGURED", None, None
    cal_mode = str(cat_meta.get("sla_calendar_mode") or "UNCONFIGURED").upper()
    sla_hours = cat_meta.get("sla_hours")
    if cal_mode == "UNCONFIGURED" or sla_hours is None:
        return "UNCONFIGURED", None, None
    try:
        hours_int = int(sla_hours)
    except (TypeError, ValueError):
        return "UNCONFIGURED", None, None
    if hours_int <= 0:
        return "UNCONFIGURED", None, None
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    deadline = created_at + timedelta(hours=hours_int)
    remaining_h = round((deadline - now_utc).total_seconds() / 3600.0, 2)
    if remaining_h < 0:
        return "BREACHED", hours_int, remaining_h
    if remaining_h <= hours_int * 0.25:
        return "AT_RISK", hours_int, remaining_h
    return "ON_TRACK", hours_int, remaining_h


_REFS_CACHE_TTL_S = 300.0
_SNAPSHOT_CACHE_TTL_S = 5.0
_ADMINS_CACHE_TTL_S = 120.0
_CASE_DASHBOARD_CACHE_TTL_S = 20.0
_REFS_CACHE: dict[int, tuple[float, dict[str, Any]]] = {}
_SNAPSHOT_CACHE: dict[int, tuple[float, dict[str, Any]]] = {}
_ADMINS_CACHE: dict[tuple[int, str | None], tuple[float, AdminAssignableOptionsResponse]] = {}
_CASE_DASHBOARD_CACHE: dict[tuple[Any, ...], tuple[float, AdminCaseDashboardResponse]] = {}
_SNAPSHOT_LOCKS: dict[int, asyncio.Lock] = {}


def invalidate_dashboard_caches() -> None:
    """Clear in-process dashboard caches immediately after any admin mutation."""
    _SNAPSHOT_CACHE.clear()
    _ADMINS_CACHE.clear()
    _CASE_DASHBOARD_CACHE.clear()
    try:
        from app.admin_dashboard.reporting import invalidate_report_cache

        invalidate_report_cache()
    except Exception:
        pass
    try:
        from app.predictive_intelligence.service import invalidate_predictive_caches

        invalidate_predictive_caches()
    except Exception:
        pass


async def _load_reference_maps(
    session: AsyncSession,
) -> dict[str, Any]:
    cache_key = id(session.bind)
    now_m = time.monotonic()
    cached = _REFS_CACHE.get(cache_key)
    if cached and cached[0] > now_m:
        return cached[1]

    cat_rows = (
        await session.execute(
            text(
                "SELECT category_code, subcategory_code, description, "
                "department_code, default_assignee, sla_hours, sla_calendar_mode, "
                "priority_default, sensitive_by_default, identity_hiding_by_default, is_active "
                "FROM public.cipher_category_master "
                "ORDER BY category_code, subcategory_code"
            )
        )
    ).mappings().all()

    cats_by_sub: dict[str, dict[str, Any]] = {}
    for r in cat_rows:
        cats_by_sub[str(r["subcategory_code"]).strip().upper()] = dict(r)

    pol_rows = (
        await session.execute(
            text(
                "SELECT approval_status, COUNT(*) AS cnt "
                "FROM public.cipher_policy_master "
                "GROUP BY approval_status"
            )
        )
    ).mappings().all()
    pol_approval = {str(r["approval_status"]): int(r["cnt"]) for r in pol_rows}

    result = {
        "categories": [dict(r) for r in cat_rows],
        "cats_by_sub": cats_by_sub,
        "policy_approval": pol_approval,
    }
    _REFS_CACHE[cache_key] = (now_m + _REFS_CACHE_TTL_S, result)
    return result


_SEED_MARKER_RE = re.compile(r"\[CIPHER_[A-Z0-9_]+\]\s*", re.IGNORECASE)

_REF_MAPS_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_ENRICHED_ROWS_CACHE: dict[tuple[Any, ...], tuple[float, list[dict[str, Any]], dict[str, Any]]] = {}
_ENRICHED_LOCKS: dict[tuple[Any, ...], asyncio.Lock] = {}


def invalidate_admin_dashboard_cache() -> None:
    """Clear short-lived dashboard read caches immediately after any triage or onboarding mutation."""
    _REF_MAPS_CACHE.clear()
    _ENRICHED_ROWS_CACHE.clear()
    try:
        invalidate_dashboard_caches()
    except Exception:
        pass


def _clean_snippet(raw_text: str | None, *, max_len: int = 160) -> str | None:
    if not raw_text:
        return None
    cleaned = _SEED_MARKER_RE.sub("", str(raw_text)).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        return None
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 1].rstrip() + "…"


def _parse_secondary_domains(raw_val: Any, prov: dict[str, Any] | None = None) -> list[str]:
    parsed = _safe_json_loads(raw_val) if isinstance(raw_val, str) else raw_val
    candidates: list[Any] = parsed if isinstance(parsed, list) else []
    if not candidates and isinstance(prov, dict):
        sec_prov = prov.get("secondary_categories")
        if isinstance(sec_prov, list):
            candidates = sec_prov
    out: list[str] = []
    for item in candidates:
        if item and str(item).strip():
            norm = str(item).strip().upper()
            if norm not in out:
                out.append(norm)
    return out


async def _fetch_raw_snapshot(
    session: AsyncSession,
    *,
    only_grievance_id: str | None = None,
) -> dict[str, Any]:
    refs = await _load_reference_maps(session)

    if only_grievance_id:
        g_rows = (
            await session.execute(
                text(
                    "SELECT grievance_id, draft_id, conversation_id, status, citizen_name, "
                    "citizen_email, email_verification_status, category, domain_id, group_id, "
                    "subgroup_id, classification_status, taxonomy_version, human_review_required, "
                    "sensitivity_flag, secondary_domains, priority_score, priority_reasons, location, description, language, original_text, normalized_text, "
                    "provenance_json, evidence_ids_json, originating_channel, created_at "
                    "FROM public.grievances "
                    "WHERE grievance_id = :gid"
                ),
                {"gid": only_grievance_id},
            )
        ).mappings().all()
        where_gid = "WHERE grievance_id = :gid"
        params_gid: dict[str, Any] = {"gid": only_grievance_id}
    else:
        # Omit large original_text / normalized_text from list snapshot (fetched on demand in detail view).
        g_rows = (
            await session.execute(
                text(
                    "SELECT grievance_id, draft_id, conversation_id, status, citizen_name, "
                    "citizen_email, email_verification_status, category, domain_id, group_id, "
                    "subgroup_id, classification_status, taxonomy_version, human_review_required, "
                    "sensitivity_flag, location, description, language, "
                    "provenance_json, evidence_ids_json, originating_channel, created_at "
                    "FROM public.grievances "
                    "ORDER BY created_at DESC, grievance_id ASC"
                )
            )
        ).mappings().all()
        where_gid = ""
        params_gid = {}

    pd_rows = (
        await session.execute(
            text(
                f"SELECT DISTINCT ON (grievance_id) "
                "decision_id, grievance_id, decision, policy_version, sensitive, "
                "identity_hiding, human_review_required, reason_codes_json, "
                "decision_rationale, created_at "
                f"FROM public.policy_decisions {where_gid} "
                "ORDER BY grievance_id, created_at DESC"
            ),
            params_gid,
        )
    ).mappings().all()
    pd_by_gid = {str(r["grievance_id"]): dict(r) for r in pd_rows}

    ai_rows = (
        await session.execute(
            text(
                f"SELECT DISTINCT ON (grievance_id) "
                "analysis_id, grievance_id, model_name, model_version, structured_summary, "
                "confidence_metadata_json, processing_status, "
                "human_review_status, sensitivity_flags_json, missing_fields_json, created_at "
                f"FROM public.grievance_ai_analyses {where_gid} "
                "ORDER BY grievance_id, created_at DESC"
            ),
            params_gid,
        )
    ).mappings().all()
    ai_by_gid = {str(r["grievance_id"]): dict(r) for r in ai_rows}

    rim_filter = "AND m.grievance_id = :gid" if only_grievance_id else ""
    rim_rows = (
        await session.execute(
            text(
                "SELECT m.grievance_id, m.root_incident_id, m.relationship_type, "
                "m.similarity_score, m.active, r.confidence, r.human_approval_status "
                "FROM public.root_incident_members m "
                "LEFT JOIN public.root_incidents r ON r.root_incident_id = m.root_incident_id "
                f"WHERE m.active = true {rim_filter} "
                "ORDER BY m.created_at DESC"
            ),
            params_gid,
        )
    ).mappings().all()
    rim_by_gid: dict[str, dict[str, Any]] = {}
    for r in rim_rows:
        gid = str(r["grievance_id"])
        if gid not in rim_by_gid:
            rim_by_gid[gid] = dict(r)

    me_rows = (
        await session.execute(
            text(
                f"SELECT DISTINCT ON (grievance_id) "
                "grievance_id, root_incident_id, relationship_type, confidence, "
                "decision_status, created_at "
                f"FROM public.grievance_match_events {where_gid} "
                "ORDER BY grievance_id, created_at DESC"
            ),
            params_gid,
        )
    ).mappings().all()
    me_by_gid = {str(r["grievance_id"]): dict(r) for r in me_rows}

    ev_filter = "AND grievance_id = :gid" if only_grievance_id else ""
    ev_rows = (
        await session.execute(
            text(
                "SELECT grievance_id, COUNT(*) AS cnt "
                "FROM public.evidence_records "
                f"WHERE grievance_id IS NOT NULL {ev_filter} "
                "GROUP BY grievance_id"
            ),
            params_gid,
        )
    ).mappings().all()
    ev_counts = {str(r["grievance_id"]): int(r["cnt"]) for r in ev_rows}

    res_filter = "AND grievance_id = :gid" if only_grievance_id else ""
    res_rows = (
        await session.execute(
            text(
                "SELECT DISTINCT ON (grievance_id) grievance_id, to_state, created_at "
                "FROM public.grievance_status_events "
                f"WHERE LOWER(to_state) IN ('resolved', 'closed') {res_filter} "
                "ORDER BY grievance_id, created_at DESC"
            ),
            params_gid,
        )
    ).mappings().all()
    res_ts_by_gid = {str(r["grievance_id"]): r["created_at"] for r in res_rows}

    return {
        "refs": refs,
        "g_rows": [dict(r) for r in g_rows],
        "pd_by_gid": pd_by_gid,
        "ai_by_gid": ai_by_gid,
        "rim_by_gid": rim_by_gid,
        "me_by_gid": me_by_gid,
        "ev_counts": ev_counts,
        "res_ts_by_gid": res_ts_by_gid,
    }


async def _load_authorized_enriched_rows(
    session: AsyncSession,
    scope: AdminScope,
    *,
    now_utc: datetime,
    only_grievance_id: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    cache_key = id(session.bind)
    if only_grievance_id:
        cached = _SNAPSHOT_CACHE.get(cache_key)
        if cached and cached[0] > time.monotonic():
            full_snap = cached[1]
            snap = {
                **full_snap,
                "g_rows": [r for r in full_snap["g_rows"] if str(r["grievance_id"]) == only_grievance_id],
            }
        else:
            snap = await _fetch_raw_snapshot(session, only_grievance_id=only_grievance_id)
    else:
        cached = _SNAPSHOT_CACHE.get(cache_key)
        if cached and cached[0] > time.monotonic():
            snap = cached[1]
        else:
            lock = _SNAPSHOT_LOCKS.setdefault(cache_key, asyncio.Lock())
            async with lock:
                cached = _SNAPSHOT_CACHE.get(cache_key)
                if cached and cached[0] > time.monotonic():
                    snap = cached[1]
                else:
                    snap = await _fetch_raw_snapshot(session)
                    _SNAPSHOT_CACHE[cache_key] = (time.monotonic() + _SNAPSHOT_CACHE_TTL_S, snap)

    refs = snap["refs"]
    g_rows = snap["g_rows"]
    pd_by_gid = snap["pd_by_gid"]
    ai_by_gid = snap["ai_by_gid"]
    rim_by_gid = snap["rim_by_gid"]
    me_by_gid = snap["me_by_gid"]
    ev_counts = snap["ev_counts"]
    res_ts_by_gid = snap["res_ts_by_gid"]

    # Compute cluster sizes in-memory from active root_incident_members (0 extra SQL)
    cluster_sizes_by_root: Counter[str] = Counter()
    for _rim in rim_by_gid.values():
        if _rim and _rim.get("active") and _rim.get("root_incident_id"):
            cluster_sizes_by_root[str(_rim["root_incident_id"])] += 1

    from app.admin_dashboard.prioritization import IntelligentPrioritizationEngine

    _prio_engine = IntelligentPrioritizationEngine()

    enriched: list[dict[str, Any]] = []
    for row in g_rows:
        gid = str(row["grievance_id"])
        dom = str(row["domain_id"]).strip().upper() if row["domain_id"] else None
        prov = _extract_provenance_meta(row["provenance_json"])
        sec_domains = _parse_secondary_domains(row.get("secondary_domains"), prov)
        is_sensitive = bool(row["sensitivity_flag"])
        pd = pd_by_gid.get(gid)
        if pd and pd.get("sensitive"):
            is_sensitive = True

        prov = _extract_provenance_meta(row["provenance_json"])
        sec_domains = _parse_secondary_domains(row.get("secondary_domains"), prov)
        assigned_officer = str(prov.get("assigned_officer") or "").strip() or None
        assigned_officer_label = str(prov.get("assigned_officer_label") or "").strip() or None
        assigned_role = str(prov.get("assigned_role") or "").strip() or None

        direct_handoff = bool(
            assigned_officer
            and (
                assigned_officer.lower() == scope.email.lower()
                or assigned_officer.lower() == f"role:{scope.role.lower()}"
                or (assigned_role and assigned_role.lower() == scope.role.lower())
            )
            and (not is_sensitive or scope.sensitive_clearance)
            and (dom not in RESTRICTED_DOMAINS or scope.sensitive_clearance)
        )
        if (
            not scope.can_access_grievance_row(dom, is_sensitive, secondary_domains=sec_domains)
            and not direct_handoff
        ):
            continue

        ai = ai_by_gid.get(gid)
        rim = rim_by_gid.get(gid)
        me = me_by_gid.get(gid)
        sub_code = str(row["subgroup_id"]).strip().upper() if row["subgroup_id"] else None
        cat_meta = refs["cats_by_sub"].get(sub_code) if sub_code else None

        summary_text = (ai.get("structured_summary") if ai else None) or None
        if summary_text:
            summary_text = _clean_snippet(str(summary_text), max_len=240)

        sla_status, sla_hours, sla_rem = _compute_sla_for_row(
            created_at=row["created_at"],
            status_val=str(row["status"]),
            cat_meta=cat_meta,
            now_utc=now_utc,
        )

        # Assignment: strictly from persisted metadata (never invented); derive domain desk if an officer is assigned without dept
        assigned_officer = str(prov.get("assigned_officer") or "").strip() or None
        assigned_dept = str(prov.get("assigned_department") or "").strip() or None
        if not assigned_dept and cat_meta:
            dc = str(cat_meta.get("department_code") or "").strip().upper()
            if dc and dc != "UNCONFIGURED":
                assigned_dept = dc
        if not assigned_dept and assigned_officer and dom:
            assigned_dept = f"{dom}_DESK"

        # Emergency flag: strictly from verified structured flag
        is_emergency = bool(prov.get("emergency_flag") is True)
        emergency_source = str(prov.get("emergency_source") or "").strip() or None if is_emergency else None

        identity_hiding = bool(pd.get("identity_hiding")) if pd else (
            bool(cat_meta.get("identity_hiding_by_default")) if cat_meta else (dom in RESTRICTED_DOMAINS)
        )

        desc_snippet = (
            None
            if identity_hiding and not scope.sensitive_clearance
            else _clean_snippet(str(row.get("description") or ""), max_len=160)
        )

        human_review = bool(row["human_review_required"]) or bool(pd and pd.get("human_review_required"))
        if ai and ai.get("human_review_status") == "REVIEW_REQUIRED":
            human_review = True

        dup_link: AdminDuplicateLinkSummary | None = None
        if rim:
            dup_link = AdminDuplicateLinkSummary(
                root_incident_id=str(rim["root_incident_id"]),
                relationship_type=str(rim["relationship_type"]),
                similarity_score=float(rim["similarity_score"]) if rim["similarity_score"] is not None else None,
                decision_status=str(me["decision_status"]) if me else None,
                confidence=float(rim["confidence"]) if rim["confidence"] is not None else None,
                human_approval_status=str(rim["human_approval_status"]) if rim["human_approval_status"] else None,
                active=bool(rim["active"]),
            )
        elif me and me.get("root_incident_id"):
            dup_link = AdminDuplicateLinkSummary(
                root_incident_id=str(me["root_incident_id"]),
                relationship_type=str(me["relationship_type"]),
                decision_status=str(me["decision_status"]),
                confidence=float(me["confidence"]) if me["confidence"] is not None else None,
                active=False,
            )

        pol_summary: AdminPolicySummary | None = None
        if pd:
            rc = _safe_json_loads(pd.get("reason_codes_json"))
            pol_summary = AdminPolicySummary(
                decision_id=str(pd["decision_id"]),
                decision=str(pd["decision"]),
                policy_version=str(pd["policy_version"]) if pd.get("policy_version") else None,
                sensitive=bool(pd["sensitive"]),
                identity_hiding=bool(pd["identity_hiding"]),
                human_review_required=bool(pd["human_review_required"]),
                reason_codes=[str(x) for x in rc] if isinstance(rc, list) else [],
                decision_rationale=str(pd["decision_rationale"]) if pd.get("decision_rationale") else None,
                created_at=pd["created_at"],
            )

        ai_conf: float | None = None
        ai_model: str | None = None
        if ai:
            ai_model = str(ai.get("model_name") or "").strip() or None
            cm = _safe_json_loads(ai.get("confidence_metadata_json"))
            if isinstance(cm, dict):
                for ck in ("classification_confidence", "confidence", "overall_confidence", "score"):
                    cv = cm.get(ck)
                    if isinstance(cv, (int, float)) and 0 <= float(cv) <= 1:
                        ai_conf = round(float(cv), 3)
                        break

        policy_rc = pol_summary.reason_codes[0] if pol_summary and pol_summary.reason_codes else None
        is_term = str(row["status"]).strip().lower() in TERMINAL_STATUSES
        att_reasons: list[str] = []
        if not is_term:
            if is_emergency:
                att_reasons.append("Urgent / Emergency")
            if human_review:
                att_reasons.append("Human review required")
            if sla_status in {"AT_RISK", "BREACHED"}:
                att_reasons.append("SLA breached" if sla_status == "BREACHED" else "SLA at risk")
            if str(row["status"]).strip().lower() == "escalated":
                att_reasons.append("Escalated")
            if dup_link is not None:
                att_reasons.append(f"Linked: {dup_link.relationship_type}")
            if assigned_officer is None and assigned_dept is None:
                att_reasons.append("Unassigned")

        c_size = (
            cluster_sizes_by_root.get(dup_link.root_incident_id, 1)
            if dup_link and dup_link.active
            else 1
        )
        prio_res = _prio_engine.score_grievance(
            domain_id=dom,
            status=str(row["status"]),
            created_at=row["created_at"],
            severity=str(prov.get("severity") or "").strip() or None,
            urgency=str(prov.get("urgency") or "").strip() or None,
            is_emergency=is_emergency,
            sensitivity_flag=is_sensitive,
            human_review_required=human_review,
            sla_status=sla_status,
            sla_remaining_hours=sla_rem,
            classification_status=str(row.get("classification_status") or "").strip() or None,
            ai_confidence=ai_conf,
            cluster_size=c_size,
            similarity_score=dup_link.similarity_score if dup_link else None,
            has_assignee=bool(assigned_officer or assigned_dept),
            now_utc=now_utc,
        )

        item = AdminQueueItem(
            grievance_id=gid,
            primary_domain=dom,
            category=str(row["category"]),
            subcategory_code=sub_code,
            summary=summary_text,
            description_snippet=desc_snippet,
            summary_status="AVAILABLE" if summary_text else "UNAVAILABLE",
            status=str(row["status"]),
            status_label=_status_label(str(row["status"])),
            originating_channel=str(row["originating_channel"]),
            language=str(row["language"]),
            location=None if identity_hiding and not scope.sensitive_clearance else str(row["location"]),
            created_at=row["created_at"],
            severity=str(prov.get("severity") or "").strip() or None,
            urgency=str(prov.get("urgency") or "").strip() or None,
            priority=str(prov.get("priority") or (cat_meta.get("priority_default") if cat_meta else "") or "").strip() or None,
            is_emergency=is_emergency,
            emergency_source=emergency_source,
            sensitivity_flag=is_sensitive,
            identity_hiding=identity_hiding,
            human_review_required=human_review,
            assigned_department=assigned_dept,
            assigned_officer=assigned_officer,
            assigned_officer_label=assigned_officer_label or assigned_officer,
            assigned_role=assigned_role,
            sla_status=sla_status,  # type: ignore[arg-type]
            sla_hours=sla_hours,
            sla_remaining_hours=sla_rem,
            duplicate_link=dup_link,
            policy_summary=pol_summary,
            policy_reason_code=policy_rc,
            ai_confidence=ai_conf,
            ai_model_name=ai_model,
            needs_attention=bool(att_reasons),
            attention_reasons=att_reasons,
            priority_score=prio_res.score,
            priority_level=prio_res.level,
            priority_reasons=prio_res.reasons,
            is_overdue=prio_res.is_overdue,
            cluster_size=prio_res.cluster_size,
            recommended_next_action=prio_res.recommended_next_action,
            evidence_count=ev_counts.get(gid, 0),
            is_restricted_masked=False,
        )
        enriched.append(
            {
                "raw": dict(row),
                "item": item,
                "pd": pd,
                "ai": ai,
                "resolved_at": res_ts_by_gid.get(gid),
            }
        )

    return enriched, refs


def _apply_filters(
    rows: list[dict[str, Any]],
    *,
    search: str | None = None,
    domain: str | None = None,
    subcategory: str | None = None,
    status_filter: str | None = None,
    channel: str | None = None,
    sla_status: str | None = None,
    human_review_only: bool = False,
    unassigned_only: bool = False,
    emergency_only: bool = False,
    sensitivity_only: bool = False,
    grouped_only: bool = False,
    needs_attention_only: bool = False,
    priority_level: str | None = None,
    overdue_only: bool = False,
    assigned_to: str | None = None,
    scope_for_me: AdminScope | None = None,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
) -> list[dict[str, Any]]:
    q = (search or "").strip().lower()
    dom = (domain or "").strip().upper()
    sub = (subcategory or "").strip().upper()
    st = (status_filter or "").strip().lower()
    ch = (channel or "").strip().lower()
    sla = (sla_status or "").strip().upper()

    out: list[dict[str, Any]] = []
    for entry in rows:
        item: AdminQueueItem = entry["item"]
        raw = entry["raw"]
        if dom:
            if dom == "UNCLASSIFIED":
                if item.primary_domain is not None:
                    continue
            elif (item.primary_domain or "").upper() != dom:
                continue
        if sub and (item.subcategory_code or "").upper() != sub:
            continue
        if st and item.status.strip().lower() != st:
            continue
        if ch and item.originating_channel.strip().lower() != ch:
            continue
        if sla:
            if sla == "AT_RISK_OR_BREACHED":
                if item.sla_status not in {"AT_RISK", "BREACHED"}:
                    continue
            elif item.sla_status != sla:
                continue
        if human_review_only and not item.human_review_required:
            continue
        if unassigned_only and (
            (not st and item.status.strip().lower() in TERMINAL_STATUSES)
            or item.assigned_officer is not None
            or item.assigned_department is not None
        ):
            continue
        if emergency_only and not item.is_emergency:
            continue
        if sensitivity_only and not item.sensitivity_flag:
            continue
        if grouped_only and item.duplicate_link is None:
            continue
        if needs_attention_only and not item.needs_attention:
            continue
        if priority_level and item.priority_level != priority_level.strip().upper():
            continue
        if overdue_only and not item.is_overdue:
            continue
        if assigned_to:
            target_a = assigned_to.strip().lower()
            ao = (item.assigned_officer or "").strip().lower()
            ar = (item.assigned_role or "").strip().lower()
            if target_a == "me" and scope_for_me is not None:
                if not ao or (
                    ao != scope_for_me.email.lower()
                    and ao != f"role:{scope_for_me.role.lower()}"
                    and ar != scope_for_me.role.lower()
                ):
                    continue
            elif ao != target_a and ar != target_a:
                continue
        if from_date and item.created_at < from_date:
            continue
        if to_date and item.created_at > to_date:
            continue
        if q:
            hay = " ".join(
                [
                    item.grievance_id,
                    item.category,
                    item.subcategory_code or "",
                    item.primary_domain or "",
                    item.summary or "",
                    item.originating_channel,
                    item.location or "",
                    str(raw.get("description") or "")[:400] if not item.identity_hiding else "",
                ]
            ).lower()
            if q not in hay:
                continue
        out.append(entry)
    return out


class AdminDashboardService:
    """Service layer powering the live CIPHER Administrator Queue Dashboard."""

    async def get_filter_options(
        self,
        session: AsyncSession,
        scope: AdminScope,
    ) -> AdminFilterOptionsResponse:
        now_utc = datetime.now(timezone.utc)
        rows, refs = await _load_authorized_enriched_rows(session, scope, now_utc=now_utc)

        dom_counts = Counter((e["item"].primary_domain or "UNCLASSIFIED") for e in rows)
        status_counts = Counter(e["item"].status.lower() for e in rows)
        chan_counts = Counter(e["item"].originating_channel.lower() for e in rows)

        domain_opts: list[AdminOptionItem] = []
        for d in ALL_CIPHER_DOMAINS:
            if scope.can_access_domain(d):
                domain_opts.append(
                    AdminOptionItem(
                        value=d,
                        label=_domain_label(d),
                        count=dom_counts.get(d, 0),
                        is_restricted=d in RESTRICTED_DOMAINS,
                    )
                )
        if dom_counts.get("UNCLASSIFIED", 0) > 0 and scope.can_access_domain(None):
            domain_opts.append(
                AdminOptionItem(
                    value="UNCLASSIFIED",
                    label="Unclassified / Pending Review",
                    count=dom_counts["UNCLASSIFIED"],
                )
            )

        sub_opts: list[AdminOptionItem] = []
        dept_set: set[str] = set()
        sla_conf = 0
        for cat in refs["categories"]:
            code = str(cat["category_code"]).upper()
            if not scope.can_access_domain(code):
                continue
            sub_opts.append(
                AdminOptionItem(
                    value=str(cat["subcategory_code"]).upper(),
                    label=str(cat["description"] or cat["subcategory_code"]),
                    domain_id=code,
                    is_restricted=code in RESTRICTED_DOMAINS,
                )
            )
            dc = str(cat.get("department_code") or "").strip().upper()
            if dc and dc != "UNCONFIGURED":
                dept_set.add(dc)
            if str(cat.get("sla_calendar_mode") or "UNCONFIGURED").upper() != "UNCONFIGURED":
                sla_conf += 1

        status_opts = [
            AdminOptionItem(value=k, label=_status_label(k), count=v)
            for k, v in sorted(status_counts.items())
        ]
        chan_opts = [
            AdminOptionItem(
                value=k,
                label=CHANNEL_LABELS.get(k, k.replace("_", " ").title()),
                count=v,
            )
            for k, v in sorted(chan_counts.items())
        ]
        dept_opts = [AdminOptionItem(value=d, label=d) for d in sorted(dept_set)]
        sla_opts = [
            AdminOptionItem(value="ON_TRACK", label="On Track"),
            AdminOptionItem(value="AT_RISK", label="At Risk"),
            AdminOptionItem(value="BREACHED", label="Breached"),
            AdminOptionItem(value="AT_RISK_OR_BREACHED", label="At Risk / Breached"),
            AdminOptionItem(value="UNCONFIGURED", label="SLA Not Configured"),
        ]

        return AdminFilterOptionsResponse(
            domains=domain_opts,
            subcategories=sub_opts,
            statuses=status_opts,
            channels=chan_opts,
            departments=dept_opts,
            sla_states=sla_opts,
            department_configuration_status="CONFIGURED" if dept_opts else "UNCONFIGURED",
            sla_configuration_status="CONFIGURED" if sla_conf > 0 else "UNCONFIGURED",
        )

    async def get_kpis(
        self,
        session: AsyncSession,
        scope: AdminScope,
        *,
        domain: str | None = None,
        period_days: int = 30,
    ) -> AdminKpisResponse:
        now_utc = datetime.now(timezone.utc)
        period_start = now_utc - timedelta(days=max(1, min(365, period_days)))

        rows, _ = await _load_authorized_enriched_rows(session, scope, now_utc=now_utc)
        scoped_rows = _apply_filters(rows, domain=domain)

        open_count = 0
        emergency_count = 0
        emergency_any_assessed = False
        unassigned_count = 0
        sla_at_risk = 0
        sla_breached = 0
        sla_unconfigured = 0
        sla_configured_seen = 0
        resolved_in_period = 0
        hr_count = 0
        grouped_count = 0
        root_ids: set[str] = set()
        policy_count = 0

        for entry in scoped_rows:
            item: AdminQueueItem = entry["item"]
            is_open = item.status.strip().lower() not in TERMINAL_STATUSES
            if is_open:
                open_count += 1
                if item.assigned_officer is None and item.assigned_department is None:
                    unassigned_count += 1
                if item.human_review_required:
                    hr_count += 1
            else:
                res_at = entry.get("resolved_at")
                if res_at is not None:
                    if res_at.tzinfo is None:
                        res_at = res_at.replace(tzinfo=timezone.utc)
                    if period_start <= res_at <= now_utc:
                        resolved_in_period += 1
            if item.is_emergency:
                emergency_count += 1
                emergency_any_assessed = True
            elif item.emergency_source is not None:
                emergency_any_assessed = True
            if item.sla_status == "AT_RISK":
                sla_at_risk += 1
                sla_configured_seen += 1
            elif item.sla_status == "BREACHED":
                sla_breached += 1
                sla_configured_seen += 1
            elif item.sla_status == "ON_TRACK":
                sla_configured_seen += 1
            elif item.sla_status == "UNCONFIGURED":
                sla_unconfigured += 1
            if item.duplicate_link is not None:
                grouped_count += 1
                if item.duplicate_link.active:
                    root_ids.add(item.duplicate_link.root_incident_id)
            if item.policy_summary is not None:
                policy_count += 1

        if sla_configured_seen > 0 and sla_unconfigured > 0:
            sla_prov = "MIXED"
        elif sla_configured_seen > 0:
            sla_prov = "CONFIGURED"
        else:
            sla_prov = "UNCONFIGURED"

        return AdminKpisResponse(
            total_accessible_grievances=len(scoped_rows),
            open_grievances=open_count,
            emergency_flagged=emergency_count,
            emergency_assessment_status="ASSESSED" if emergency_any_assessed else "NOT_ASSESSED",
            unassigned_grievances=unassigned_count,
            sla_at_risk=sla_at_risk,
            sla_breached=sla_breached,
            sla_unconfigured_count=sla_unconfigured,
            sla_provenance_status=sla_prov,  # type: ignore[arg-type]
            resolved_in_period=resolved_in_period,
            period_start=period_start,
            period_end=now_utc,
            period_days=max(1, min(365, period_days)),
            human_review_required_count=hr_count,
            duplicate_or_grouped_grievances=grouped_count,
            unique_root_incidents=len(root_ids),
            policy_decisions_count=policy_count,
            last_refreshed_at=now_utc,
            scope_domains=list(scope.allowed_domains),
            restricted_content_included=scope.sensitive_clearance,
            kpi_definitions={
                "open_grievances": "Grievances with status not in ('resolved','closed'), including registered, disputed, and reopened.",
                "emergency_flagged": "Only grievances with verified structured provenance emergency_flag=true.",
                "unassigned_grievances": "Open grievances (not resolved/closed) with neither assigned_officer nor configured department assignment.",
                "sla_at_risk_breached": "Computed only from cipher_category_master rows where sla_calendar_mode!='UNCONFIGURED' and sla_hours>0.",
                "resolved_in_period": "Grievances resolved/closed with grievance_status_events timestamp within [period_start, period_end].",
                "unique_root_incidents": "Distinct active root_incident_id values linked via public.root_incident_members.",
            },
        )

    async def get_queue(
        self,
        session: AsyncSession,
        scope: AdminScope,
        *,
        search: str | None = None,
        domain: str | None = None,
        subcategory: str | None = None,
        status_filter: str | None = None,
        channel: str | None = None,
        sla_status: str | None = None,
        human_review_only: bool = False,
        unassigned_only: bool = False,
        emergency_only: bool = False,
        sensitivity_only: bool = False,
        grouped_only: bool = False,
        needs_attention_only: bool = False,
        priority_level: str | None = None,
        overdue_only: bool = False,
        assigned_to: str | None = None,
        queue_view: str = "all",
        from_date: datetime | None = None,
        to_date: datetime | None = None,
        sort_by: str = "priority",
        sort_dir: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> AdminQueueResponse:
        now_utc = datetime.now(timezone.utc)
        norm_domain = (domain or "").strip().upper()
        if norm_domain and norm_domain not in {"", "UNCLASSIFIED"} and not scope.can_access_domain(norm_domain):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"You are not authorized to access domain '{norm_domain}'.",
            )

        rows, _ = await _load_authorized_enriched_rows(session, scope, now_utc=now_utc)
        domain_scoped_for_counts = _apply_filters(rows, domain=domain)
        resolved_count = sum(
            1
            for e in domain_scoped_for_counts
            if e["item"].status.strip().lower() in TERMINAL_STATUSES
        )
        active_count = len(domain_scoped_for_counts) - resolved_count

        filtered = _apply_filters(
            rows,
            search=search,
            domain=domain,
            subcategory=subcategory,
            status_filter=status_filter,
            channel=channel,
            sla_status=sla_status,
            human_review_only=human_review_only,
            unassigned_only=unassigned_only,
            emergency_only=emergency_only,
            sensitivity_only=sensitivity_only,
            grouped_only=grouped_only,
            needs_attention_only=needs_attention_only,
            priority_level=priority_level,
            overdue_only=overdue_only,
            assigned_to=assigned_to,
            scope_for_me=scope,
            from_date=from_date,
            to_date=to_date,
        )
        qv = (queue_view or "all").strip().lower()
        if qv == "active":
            filtered = [
                e for e in filtered if e["item"].status.strip().lower() not in TERMINAL_STATUSES
            ]
        elif qv == "resolved":
            filtered = [
                e for e in filtered if e["item"].status.strip().lower() in TERMINAL_STATUSES
            ]

        safe_sort_col = ALLOWED_SORT_COLUMNS.get(sort_by, "priority")
        reverse = sort_dir.lower() != "asc"

        def sort_key(entry: dict[str, Any]) -> Any:
            it: AdminQueueItem = entry["item"]
            if safe_sort_col == "priority":
                return (it.priority_score, it.created_at, it.grievance_id)
            if safe_sort_col == "grievance_id":
                return it.grievance_id
            if safe_sort_col == "status":
                return (it.status, it.grievance_id)
            if safe_sort_col == "domain_id":
                return (it.primary_domain or "ZZZ", it.grievance_id)
            return (it.created_at, it.grievance_id)

        filtered.sort(key=sort_key, reverse=reverse)
        # Emergency-pinned cases stay prominent only when they actually carry a verified emergency flag
        filtered.sort(key=lambda e: 0 if e["item"].is_emergency else 1)

        safe_page_size = max(1, min(100, page_size))
        total = len(filtered)
        total_pages = max(1, math.ceil(total / safe_page_size)) if total > 0 else 1
        safe_page = max(1, min(total_pages, page))
        offset = (safe_page - 1) * safe_page_size
        page_items = [e["item"] for e in filtered[offset : offset + safe_page_size]]

        return AdminQueueResponse(
            items=page_items,
            total=total,
            active_count=active_count,
            resolved_count=resolved_count,
            page=safe_page,
            page_size=safe_page_size,
            total_pages=total_pages,
            sort_by=safe_sort_col,
            sort_dir="desc" if reverse else "asc",
            last_refreshed_at=now_utc,
            applied_scope_domains=list(scope.allowed_domains),
        )

    async def get_analytics(
        self,
        session: AsyncSession,
        scope: AdminScope,
        *,
        domain: str | None = None,
    ) -> AdminAnalyticsResponse:
        now_utc = datetime.now(timezone.utc)
        rows, refs = await _load_authorized_enriched_rows(session, scope, now_utc=now_utc)
        scoped_rows = _apply_filters(rows, domain=domain)

        dom_c = Counter((e["item"].primary_domain or "UNCLASSIFIED") for e in scoped_rows)
        st_c = Counter(e["item"].status.lower() for e in scoped_rows)
        ch_c = Counter(e["item"].originating_channel.lower() for e in scoped_rows)
        hr_c = Counter(
            "HUMAN_REVIEW_REQUIRED" if e["item"].human_review_required else "STANDARD_TRIAGE"
            for e in scoped_rows
        )
        dup_c = Counter(
            e["item"].duplicate_link.relationship_type if e["item"].duplicate_link else "UNGROUPED"
            for e in scoped_rows
        )
        root_ids = {
            e["item"].duplicate_link.root_incident_id
            for e in scoped_rows
            if e["item"].duplicate_link and e["item"].duplicate_link.active
        }

        sla_conf = sum(
            1
            for c in refs["categories"]
            if str(c.get("sla_calendar_mode") or "UNCONFIGURED").upper() != "UNCONFIGURED"
        )
        sla_unconf = len(refs["categories"]) - sla_conf

        restricted_note: str | None = None
        if not scope.sensitive_clearance and scope.can_view_cross_domain_aggregates:
            restricted_note = (
                "Restricted Women Safety and Child Safety narratives and identities are excluded "
                "from your scope; specialist clearance is required to view protected records."
            )

        return AdminAnalyticsResponse(
            total_grievances=len(scoped_rows),
            by_domain=[
                AdminAnalyticsBucket(
                    key=k,
                    label=_domain_label(k),
                    count=v,
                    is_restricted=k in RESTRICTED_DOMAINS,
                )
                for k, v in dom_c.most_common()
            ],
            by_status=[
                AdminAnalyticsBucket(key=k, label=_status_label(k), count=v)
                for k, v in st_c.most_common()
            ],
            by_channel=[
                AdminAnalyticsBucket(
                    key=k,
                    label=CHANNEL_LABELS.get(k, k.replace("_", " ").title()),
                    count=v,
                )
                for k, v in ch_c.most_common()
            ],
            by_review_state=[
                AdminAnalyticsBucket(
                    key=k,
                    label="Human Review Required" if k == "HUMAN_REVIEW_REQUIRED" else "Standard Triage",
                    count=v,
                )
                for k, v in hr_c.most_common()
            ],
            by_policy_approval=[
                AdminAnalyticsBucket(
                    key=k,
                    label=k.replace("_", " ").title(),
                    count=v,
                )
                for k, v in sorted(refs["policy_approval"].items())
            ],
            by_duplicate_relationship=[
                AdminAnalyticsBucket(
                    key=k,
                    label=k.replace("_", " ").title(),
                    count=v,
                )
                for k, v in dup_c.most_common()
            ],
            unique_root_incidents=len(root_ids),
            sla_configured_subcategories=sla_conf,
            sla_unconfigured_subcategories=sla_unconf,
            restricted_aggregate_note=restricted_note,
            last_refreshed_at=now_utc,
        )

    async def get_assignable_admins(
        self,
        session: AsyncSession,
        settings: Any,
        scope: AdminScope,
        *,
        domain: str | None = None,
    ) -> AdminAssignableOptionsResponse:
        target_domain = (domain or "").strip().upper() or None
        cache_key = (id(session.bind), target_domain)
        cached = _ADMINS_CACHE.get(cache_key)
        if cached and cached[0] > time.monotonic():
            return cached[1]
        admins: list[AdminAssignableAdminOut] = []
        seen_ids: set[str] = set()
        notes: list[str] = []

        # 1. Active approved officers persisted in public.cipher_officers (authoritative registry)
        seen_emails: set[str] = set()
        domains_with_real_officer: set[str] = set()
        off_rows = (
            await session.execute(
                text(
                    "SELECT officer_id, identity_ref, display_name, department_code, "
                    "allowed_domains_json, sensitive_clearance "
                    "FROM public.cipher_officers "
                    "WHERE is_active = true AND approval_status = 'APPROVED' "
                    "ORDER BY display_name"
                )
            )
        ).mappings().all()
        for r in off_rows:
            ident = str(r["identity_ref"] or r["officer_id"]).strip()
            oid = str(r["officer_id"]).strip()
            if not ident or ident in seen_ids or oid in seen_ids:
                continue
            parsed_domains = _safe_json_loads(r.get("allowed_domains_json"))
            allowed_off = (
                [str(d).strip().upper() for d in parsed_domains if str(d).strip()]
                if isinstance(parsed_domains, list)
                else list(ALL_CIPHER_DOMAINS)
            )
            seen_ids.add(ident)
            seen_ids.add(oid)
            if "@" in ident:
                seen_emails.add(ident.lower())
            for dom_c in allowed_off:
                domains_with_real_officer.add(dom_c)
            eff_role = "restricted_specialist" if bool(r.get("sensitive_clearance")) else "officer"
            admins.append(
                AdminAssignableAdminOut(
                    identifier=ident,
                    display_name=str(r["display_name"] or ident),
                    email=ident.lower() if "@" in ident else None,
                    role=eff_role,
                    allowed_domains=allowed_off,
                    department_code=str(r["department_code"] or "").strip().upper() or None,
                    source="cipher_officers",
                    is_domain_match=bool(target_domain and target_domain in allowed_off),
                )
            )

        # 2. Authorized admin accounts from Supabase Auth (deduplicated against cipher_officers)
        roles_with_live_account: set[str] = set()
        secret_key = settings.get_supabase_secret_key() if settings else None
        if settings and settings.supabase_url and secret_key:
            base = settings.supabase_url.rstrip("/")
            headers = {"apikey": secret_key, "Authorization": f"Bearer {secret_key}"}
            try:
                async with httpx.AsyncClient(timeout=8.0) as client:
                    resp = await client.get(f"{base}/auth/v1/admin/users?per_page=100", headers=headers)
                if resp.status_code == 200:
                    for u in resp.json().get("users", []):
                        am = u.get("app_metadata") or {}
                        role = str(am.get("cipher_role") or "").strip().lower()
                        if not role or role == "auditor":
                            continue
                        raw_domains = am.get("cipher_domains") or []
                        allowed = [str(d).strip().upper() for d in raw_domains if str(d).strip()]
                        if not allowed and role in DOMAIN_ADMIN_PROFILES:
                            allowed = [DOMAIN_ADMIN_PROFILES[role][0]]
                        elif not allowed and role in DISTRICT_ADMIN_ROLES:
                            allowed = list(ALL_CIPHER_DOMAINS)
                        email = str(u.get("email") or "").strip().lower()
                        roles_with_live_account.add(role)
                        for dom_c in allowed:
                            domains_with_real_officer.add(dom_c)
                        ident = email or str(u.get("id") or "").strip()
                        if not ident or ident in seen_ids or (email and email in seen_emails):
                            continue
                        seen_ids.add(ident)
                        display = str(
                            am.get("display_name")
                            or (u.get("user_metadata") or {}).get("full_name")
                            or email
                        ).strip()
                        admins.append(
                            AdminAssignableAdminOut(
                                identifier=ident,
                                display_name=display or ident,
                                email=email or None,
                                role=role,
                                allowed_domains=allowed,
                                department_code=str(am.get("department_code") or "").strip().upper() or None,
                                source="supabase_auth",
                                is_domain_match=bool(target_domain and target_domain in allowed),
                            )
                        )
            except Exception:
                notes.append("Supabase Auth admin directory temporarily unreachable.")

        # 3. Domain role queue fallback ONLY when no real officer/account covers that domain
        for role_key, (dom_code, _slug, label, _def_clear) in DOMAIN_ADMIN_PROFILES.items():
            if role_key in roles_with_live_account or dom_code in domains_with_real_officer:
                continue
            role_ident = f"role:{role_key}"
            if role_ident in seen_ids:
                continue
            seen_ids.add(role_ident)
            admins.append(
                AdminAssignableAdminOut(
                    identifier=role_ident,
                    display_name=f"{label} ({_domain_label(dom_code)} Queue)",
                    role=role_key,
                    allowed_domains=[dom_code],
                    department_code=None,
                    source="domain_role_queue",
                    is_domain_match=bool(target_domain and target_domain == dom_code),
                )
            )

        # Prioritize matching domain admin first, then verified cipher_officers, supabase_auth, then role queues
        admins.sort(
            key=lambda a: (
                0 if a.is_domain_match else 1,
                0 if a.source == "cipher_officers" else (1 if a.source == "supabase_auth" else 2),
                a.display_name.lower(),
            )
        )

        # 4. Configured departments from public.cipher_departments
        dept_rows = (
            await session.execute(
                text(
                    "SELECT department_code, department_name "
                    "FROM public.cipher_departments "
                    "WHERE is_active = true "
                    "ORDER BY department_code"
                )
            )
        ).mappings().all()
        departments = [
            AdminOptionItem(
                value=str(r["department_code"]).strip().upper(),
                label=str(r["department_name"] or r["department_code"]),
            )
            for r in dept_rows
        ]

        role_queue_count = sum(1 for a in admins if a.source == "domain_role_queue")
        if role_queue_count > 0:
            notes.append(
                f"Includes {role_queue_count} domain admin role queue(s). "
                "Assigning routes the grievance to that admin's queue immediately; "
                "separate login emails can be linked anytime via scripts/provision_admin_user.py."
            )

        result = AdminAssignableOptionsResponse(
            admins=admins,
            departments=departments,
            domain_filter=target_domain,
            note=" ".join(notes) if notes else None,
        )
        _ADMINS_CACHE[cache_key] = (time.monotonic() + _ADMINS_CACHE_TTL_S, result)
        return result

    async def get_case_detail(
        self,
        session: AsyncSession,
        scope: AdminScope,
        grievance_id: str,
    ) -> AdminCaseDetailResponse:
        now_utc = datetime.now(timezone.utc)
        rows, _ = await _load_authorized_enriched_rows(
            session, scope, now_utc=now_utc, only_grievance_id=grievance_id
        )
        match = next((e for e in rows if e["item"].grievance_id == grievance_id), None)
        if not match:
            # 404 masking prevents revealing whether a restricted record exists
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Grievance not found in your authorized workspace.",
            )

        item: AdminQueueItem = match["item"]
        raw = match["raw"]
        ai = match.get("ai")

        # Policy decision history
        pd_rows = (
            await session.execute(
                text(
                    "SELECT decision_id, decision, policy_version, sensitive, "
                    "identity_hiding, human_review_required, reason_codes_json, "
                    "decision_rationale, created_at "
                    "FROM public.policy_decisions "
                    "WHERE grievance_id = :gid ORDER BY created_at DESC LIMIT 20"
                ),
                {"gid": grievance_id},
            )
        ).mappings().all()
        policy_hist = [
            AdminPolicySummary(
                decision_id=str(r["decision_id"]),
                decision=str(r["decision"]),
                policy_version=str(r["policy_version"]) if r.get("policy_version") else None,
                sensitive=bool(r["sensitive"]),
                identity_hiding=bool(r["identity_hiding"]),
                human_review_required=bool(r["human_review_required"]),
                reason_codes=[str(x) for x in (_safe_json_loads(r.get("reason_codes_json")) or [])],
                decision_rationale=str(r["decision_rationale"]) if r.get("decision_rationale") else None,
                created_at=r["created_at"],
            )
            for r in pd_rows
        ]

        # Match events
        me_rows = (
            await session.execute(
                text(
                    "SELECT match_event_id, root_incident_id, relationship_type, confidence, "
                    "decision_status, reason_codes_json, explanation, embedding_model, "
                    "audit_actor, created_at "
                    "FROM public.grievance_match_events "
                    "WHERE grievance_id = :gid ORDER BY created_at DESC LIMIT 10"
                ),
                {"gid": grievance_id},
            )
        ).mappings().all()
        hide_pii = item.identity_hiding and not scope.sensitive_clearance
        match_events = [
            {
                "match_event_id": str(r["match_event_id"]),
                "root_incident_id": str(r["root_incident_id"]) if r["root_incident_id"] else None,
                "relationship_type": str(r["relationship_type"]),
                "confidence": float(r["confidence"]) if r["confidence"] is not None else None,
                "decision_status": str(r["decision_status"]),
                "reason_codes": _safe_json_loads(r.get("reason_codes_json")) or [],
                "explanation": (
                    "[REDACTED_IDENTITY_PROTECTION]"
                    if hide_pii and r.get("explanation")
                    else (str(r["explanation"]) if r.get("explanation") else None)
                ),
                "embedding_model": str(r["embedding_model"]) if r.get("embedding_model") else None,
                "audit_actor": str(r["audit_actor"]) if r.get("audit_actor") else None,
                "created_at": r["created_at"].isoformat(),
            }
            for r in me_rows
        ]

        # Evidence metadata
        ev_rows = (
            await session.execute(
                text(
                    "SELECT evidence_id, original_filename, detected_mime_type, file_size, "
                    "malware_scan_status, processing_status, evidence_type, uploaded_at "
                    "FROM public.evidence_records "
                    "WHERE grievance_id = :gid ORDER BY uploaded_at DESC"
                ),
                {"gid": grievance_id},
            )
        ).mappings().all()
        evidence = [
            AdminEvidenceItemOut(
                evidence_id=str(r["evidence_id"]),
                original_filename=str(r["original_filename"]),
                detected_mime_type=str(r["detected_mime_type"]),
                file_size=int(r["file_size"]),
                malware_scan_status=str(r["malware_scan_status"]),
                processing_status=str(r["processing_status"]),
                evidence_type=str(r["evidence_type"]),
                uploaded_at=r["uploaded_at"],
            )
            for r in ev_rows
        ]

        # Status events
        se_rows = (
            await session.execute(
                text(
                    "SELECT id, from_state, to_state, reason, created_at "
                    "FROM public.grievance_status_events "
                    "WHERE grievance_id = :gid "
                    "ORDER BY (created_at IS NULL) ASC, created_at DESC, id DESC LIMIT 100"
                ),
                {"gid": grievance_id},
            )
        ).mappings().all()
        status_events = []
        for r in se_rows:
            se_dt, se_status = parse_event_timestamp(r["created_at"])
            status_events.append(
                AdminStatusEventOut(
                    id=int(r["id"]),
                    from_state=str(r["from_state"]) if r["from_state"] else None,
                    to_state=str(r["to_state"]),
                    reason=str(r["reason"]) if r["reason"] else None,
                    created_at=se_dt,
                    timestamp_status=se_status,
                )
            )
        status_events = sort_timeline_items(
            status_events,
            get_timestamp=lambda e: e.created_at,
            get_id=lambda e: f"se-{e.id}",
            order="desc",
        )

        # Audit events
        au_rows = (
            await session.execute(
                text(
                    "SELECT id, event_type, actor_ref, details_json, created_at "
                    "FROM public.audit_events "
                    "WHERE grievance_id = :gid "
                    "ORDER BY (created_at IS NULL) ASC, created_at DESC, id DESC LIMIT 100"
                ),
                {"gid": grievance_id},
            )
        ).mappings().all()
        audit_items = []
        for r in au_rows:
            au_dt, au_status = parse_event_timestamp(r["created_at"])
            audit_items.append(
                AdminAuditItemOut(
                    id=int(r["id"]),
                    event_type=str(r["event_type"]),
                    actor_ref=str(r["actor_ref"]) if r["actor_ref"] else None,
                    details=(
                        _redact_audit_details(_safe_json_loads(r.get("details_json")))
                        if hide_pii
                        else (
                            _safe_json_loads(r.get("details_json"))
                            if isinstance(_safe_json_loads(r.get("details_json")), dict)
                            else {}
                        )
                    ),
                    created_at=au_dt,
                    timestamp_status=au_status,
                )
            )
        audit_items = sort_timeline_items(
            audit_items,
            get_timestamp=lambda e: e.created_at,
            get_id=lambda e: f"au-{e.id}",
            order="desc",
        )

        missing_fields = []
        if ai and ai.get("missing_fields_json"):
            parsed_mf = _safe_json_loads(ai["missing_fields_json"])
            if isinstance(parsed_mf, list):
                missing_fields = [str(x) for x in parsed_mf]

        orig_text = raw.get("original_text")
        norm_text = raw.get("normalized_text")
        if not hide_pii and (orig_text is None or norm_text is None):
            txt_row = (
                await session.execute(
                    text("SELECT original_text, normalized_text FROM public.grievances WHERE grievance_id = :gid"),
                    {"gid": grievance_id},
                )
            ).mappings().first()
            if txt_row:
                orig_text = txt_row["original_text"]
                norm_text = txt_row["normalized_text"]

        allowed_actions: list[str] = []
        if scope.can_mutate and not scope.is_read_only:
            allowed_actions = [
                "acknowledge_review",
                "update_status",
                "reassign_department",
                "override_priority",
                "record_note",
            ]
            if scope.role in DISTRICT_ADMIN_ROLES:
                allowed_actions.insert(2, "assign_admin")

        case_mem_status = (
            "NO_CORPUS_AVAILABLE"
            if item.primary_domain == "CHILD_SAFETY"
            else ("ACCESS_RESTRICTED" if item.primary_domain == "WOMEN_SAFETY" and not scope.sensitive_clearance else "READY")
        )

        return AdminCaseDetailResponse(
            grievance=item,
            description=None if hide_pii else str(raw["description"]),
            original_text=None if hide_pii else str(orig_text or ""),
            normalized_text=None if hide_pii else str(norm_text or ""),
            citizen_name=None if hide_pii else (str(raw["citizen_name"]) if raw["citizen_name"] else None),
            citizen_email_masked=None if hide_pii else _mask_email(raw.get("citizen_email")),
            email_verification_status=str(raw["email_verification_status"]) if raw.get("email_verification_status") else None,
            classification_status=str(raw["classification_status"]) if raw.get("classification_status") else None,
            taxonomy_version=str(raw["taxonomy_version"]) if raw.get("taxonomy_version") else None,
            missing_fields=missing_fields,
            policy_history=policy_hist,
            match_events=match_events,
            evidence=evidence,
            status_events=status_events,
            recent_audit=audit_items,
            ai_analysis_status="AVAILABLE" if ai else "NOT_ASSESSED",
            case_memory_status=case_mem_status,  # type: ignore[arg-type]
            related_cases=await self._load_related_cases_readonly(
                session,
                grievance_id=grievance_id,
                case_mem_status=case_mem_status,
                primary_domain=item.primary_domain,
                query_text=str(raw.get("description") or raw.get("normalized_text") or ""),
                sensitive_clearance=bool(scope.sensitive_clearance),
            ),
            allowed_triage_actions=allowed_actions,
        )

    async def _load_related_cases_readonly(
        self,
        session: AsyncSession,
        *,
        grievance_id: str,
        case_mem_status: str,
        primary_domain: str | None = None,
        query_text: str = "",
        sensitive_clearance: bool = False,
    ) -> list[Any]:
        """Load advisory Case Memory retrieved cases from checkpoint or local SQLite embeddings (read-only)."""
        from app.admin_dashboard.schemas import AdminRelatedCaseItemOut

        if case_mem_status != "READY":
            return []
        try:
            from app.config import get_settings

            cfg = get_settings()
            row = (
                await session.execute(
                    text(
                        "SELECT execution_id FROM public.developer_execution_runs "
                        "WHERE grievance_id = :gid ORDER BY created_at DESC LIMIT 1"
                    ),
                    {"gid": grievance_id},
                )
            ).mappings().first()
            cp_secret = getattr(cfg, "checkpoint_database_url", None)
            cp_url = (
                cp_secret.get_secret_value()
                if cp_secret is not None and hasattr(cp_secret, "get_secret_value")
                else (cp_secret if isinstance(cp_secret, str) else None)
            )
            if row and row["execution_id"] and cp_url:
                exec_id = str(row["execution_id"])
                from app.orchestrator.langgraph_checkpoint import build_thread_config, open_langgraph_checkpointer

                async with open_langgraph_checkpointer(cp_url, run_setup=False) as saver:
                    tup = await saver.aget_tuple(build_thread_config(exec_id))
                if tup is not None and isinstance(tup.checkpoint, dict):
                    cm_res = (tup.checkpoint.get("channel_values") or {}).get("case_memory_result")
                    if isinstance(cm_res, dict) and cm_res.get("matched_cases"):
                        out: list[AdminRelatedCaseItemOut] = []
                        for m in (cm_res.get("matched_cases") or [])[:10]:
                            if not isinstance(m, dict):
                                continue
                            src_ids = m.get("source_record_ids") or []
                            out.append(
                                AdminRelatedCaseItemOut(
                                    case_id=str(m.get("document_id") or ""),
                                    source_record_id=str(src_ids[0]) if src_ids else None,
                                    domain=str(m.get("category") or "") or None,
                                    subcategory=str(m.get("subcategory") or "") or None,
                                    jurisdiction=str(m.get("jurisdiction") or "") or None,
                                    similarity_score=(
                                        float(m["dense_score"])
                                        if isinstance(m.get("dense_score"), (int, float))
                                        else None
                                    ),
                                    summary=str(m.get("sanitized_excerpt") or "")[:360] or None,
                                    source_dataset=str(m.get("source_dataset") or "") or None,
                                    has_documented_resolution=bool(m.get("has_documented_resolution")),
                                )
                            )
                        return out

            # Local SQLite read-only Case Memory fallback (uses prebuilt bge-m3 embeddings directly)
            if getattr(cfg, "case_memory_backend", "pgvector") != "local":
                return []
            clean_q = (query_text or "").strip()
            dom_up = (primary_domain or "").strip().upper()
            if not clean_q or not dom_up or dom_up == "CHILD_SAFETY":
                return []

            _dom_collections: dict[str, tuple[list[str], list[str]]] = {
                "ONLINE_FRAUD": (
                    ["cipher_online_fraud_memory", "cipher_hinglish_scam_positive_aux"],
                    ["CIPHER_INTERNAL"],
                ),
                "CYBERCRIME": (
                    ["cipher_cybercrime_memory"],
                    ["CIPHER_INTERNAL"],
                ),
                "WOMEN_SAFETY": (
                    ["cipher_women_safety_restricted_memory"],
                    ["RESTRICTED_WOMEN_SAFETY"] if sensitive_clearance else [],
                ),
            }
            col_spec = _dom_collections.get(dom_up)
            if not col_spec or not col_spec[1]:
                return []
            collections, allowed_scopes = col_spec

            cache_store = getattr(self, "_local_cm_cache", None)
            if cache_store is None:
                cache_store = {}
                self._local_cm_cache = cache_store
            cm_key = (grievance_id, dom_up, bool(sensitive_clearance))
            now_m = time.monotonic()
            cached = cache_store.get(cm_key)
            if cached and cached[0] > now_m:
                return cached[1]

            from app.case_memory.local_sqlite_retrieval import LocalSqliteCaseMemoryBackend
            from app.case_memory.pipeline import OllamaEmbedClient

            backend = LocalSqliteCaseMemoryBackend(cfg.case_memory_local_db_path)
            if not backend.exists():
                return []
            embed_model = (getattr(cfg, "ollama_embed_model", "") or "bge-m3:latest").strip()
            embed_client = OllamaEmbedClient(
                base_url=getattr(cfg, "ollama_base_url", "http://127.0.0.1:11434"),
                model=embed_model,
            )
            try:
                vecs = await embed_client.embed_batch(
                    [clean_q[:2000]],
                    is_query=True,
                    max_retries=1,
                )
            finally:
                await embed_client.close()
            if not vecs:
                return []
            q_vec = vecs[0]
            hits = await asyncio.to_thread(
                backend.search,
                query_vector=q_vec,
                collections=collections,
                allowed_scopes=allowed_scopes,
                model_name=embed_model,
                top_k=5,
            )
            local_out: list[AdminRelatedCaseItemOut] = []
            for h in hits:
                rids = h.get("record_ids") or []
                local_out.append(
                    AdminRelatedCaseItemOut(
                        case_id=str(h.get("document_id") or ""),
                        source_record_id=str(rids[0]) if rids else None,
                        domain=str(h.get("cipher_domain") or "") or None,
                        subcategory=str(h.get("cipher_subcategory") or h.get("cipher_category") or "") or None,
                        jurisdiction=None,
                        similarity_score=float(h["similarity"]) if isinstance(h.get("similarity"), (int, float)) else None,
                        summary=str(h.get("sanitized_embedding_text") or "")[:360] or None,
                        source_dataset=str(h.get("source_dataset") or "") or None,
                        has_documented_resolution=False,
                    )
                )
            cache_store[cm_key] = (now_m + 300.0, local_out)
            return local_out
        except Exception:
            return []

    async def _fetch_case_bundle(
        self,
        session: AsyncSession,
        grievance_id: str,
    ) -> dict[str, Any] | None:
        """Fetch an entire case dashboard dataset in ONE PostgreSQL round-trip via JSON CTEs."""
        row = (
            await session.execute(
                text(
                    """
                    SELECT
                      to_jsonb(g) AS g_row,
                      (SELECT to_jsonb(a) FROM (
                        SELECT model_name, model_version, detected_language, structured_summary,
                               normalized_description, incident_facts_json, confidence_metadata_json,
                               missing_fields_json, sensitivity_flags_json, related_case_suggestions_json,
                               suggested_clarification_questions_json, human_review_status,
                               processing_status, error_details, processing_completed_at, created_at
                        FROM public.grievance_ai_analyses
                        WHERE grievance_id = g.grievance_id
                        ORDER BY created_at DESC LIMIT 1
                      ) a) AS ai_row,
                      COALESCE((SELECT jsonb_agg(to_jsonb(p) ORDER BY p.created_at DESC NULLS LAST, p.decision_id DESC) FROM (
                        SELECT decision_id, decision, policy_version, sensitive, identity_hiding,
                               human_review_required, reason_codes_json, decision_rationale, created_at
                        FROM public.policy_decisions
                        WHERE grievance_id = g.grievance_id
                        ORDER BY created_at DESC NULLS LAST, decision_id DESC LIMIT 50
                      ) p), '[]'::jsonb) AS pd_rows,
                      COALESCE((SELECT jsonb_agg(to_jsonb(me) ORDER BY me.created_at DESC NULLS LAST, me.match_event_id DESC) FROM (
                        SELECT match_event_id, root_incident_id, relationship_type, confidence,
                               decision_status, reason_codes_json, explanation, embedding_model,
                               audit_actor, created_at
                        FROM public.grievance_match_events
                        WHERE grievance_id = g.grievance_id
                        ORDER BY created_at DESC NULLS LAST, match_event_id DESC LIMIT 25
                      ) me), '[]'::jsonb) AS me_rows,
                      (SELECT to_jsonb(rim) FROM (
                        SELECT root_incident_id, relationship_type, similarity_score,
                               active, created_at
                        FROM public.root_incident_members
                        WHERE grievance_id = g.grievance_id AND active = true
                        ORDER BY created_at DESC NULLS LAST, root_incident_id DESC LIMIT 1
                      ) rim) AS rim_row,
                      COALESCE((SELECT jsonb_agg(to_jsonb(sib) ORDER BY sib.created_at DESC NULLS LAST, sib.grievance_id DESC) FROM (
                        SELECT m.grievance_id, m.root_incident_id, m.relationship_type, m.similarity_score,
                               sg.domain_id, sg.status, sg.sensitivity_flag, sg.location, sg.created_at
                        FROM public.root_incident_members m
                        JOIN public.grievances sg ON sg.grievance_id = m.grievance_id
                        WHERE m.active = true
                          AND m.root_incident_id = (
                            SELECT rm.root_incident_id FROM public.root_incident_members rm
                            WHERE rm.grievance_id = g.grievance_id AND rm.active = true
                            ORDER BY rm.created_at DESC NULLS LAST, rm.root_incident_id DESC LIMIT 1
                          )
                        ORDER BY m.created_at DESC NULLS LAST, m.grievance_id DESC LIMIT 20
                      ) sib), '[]'::jsonb) AS sib_rows,
                      COALESCE((SELECT jsonb_agg(to_jsonb(ev) ORDER BY ev.uploaded_at DESC NULLS LAST, ev.evidence_id DESC) FROM (
                        SELECT evidence_id, evidence_type, original_filename, detected_mime_type,
                               file_size, malware_scan_status, processing_status, uploaded_at
                        FROM public.evidence_records
                        WHERE grievance_id = g.grievance_id
                        ORDER BY uploaded_at DESC NULLS LAST, evidence_id DESC LIMIT 50
                      ) ev), '[]'::jsonb) AS ev_rows,
                      COALESCE((SELECT jsonb_agg(to_jsonb(se) ORDER BY se.created_at DESC NULLS LAST, se.id DESC) FROM (
                        SELECT id, from_state, to_state, reason, created_at
                        FROM public.grievance_status_events
                        WHERE grievance_id = g.grievance_id
                        ORDER BY created_at DESC NULLS LAST, id DESC LIMIT 100
                      ) se), '[]'::jsonb) AS se_rows,
                      (SELECT MAX(created_at) FROM public.grievance_status_events
                       WHERE grievance_id = g.grievance_id AND LOWER(to_state) IN ('resolved', 'closed')
                      ) AS resolved_at,
                      COALESCE((SELECT jsonb_agg(to_jsonb(au) ORDER BY au.created_at DESC NULLS LAST, au.id DESC) FROM (
                        SELECT id, event_type, actor_ref, details_json, created_at
                        FROM public.audit_events
                        WHERE grievance_id = g.grievance_id
                        ORDER BY created_at DESC NULLS LAST, id DESC LIMIT 200
                      ) au), '[]'::jsonb) AS au_rows,
                      COALESCE((SELECT jsonb_agg(to_jsonb(do_r) ORDER BY do_r.created_at DESC NULLS LAST, do_r.outbox_id DESC) FROM (
                        SELECT outbox_id, channel, status, payload_json, created_at
                        FROM public.delivery_outbox
                        WHERE grievance_id = g.grievance_id
                        ORDER BY created_at DESC NULLS LAST, outbox_id DESC LIMIT 50
                      ) do_r), '[]'::jsonb) AS comm_rows
                    FROM public.grievances g
                    WHERE g.grievance_id = :gid
                    """
                ),
                {"gid": grievance_id},
            )
        ).mappings().first()
        return dict(row) if row else None

    async def get_case_dashboard(
        self,
        session: AsyncSession,
        settings: Any,
        scope: AdminScope,
        grievance_id: str,
        *,
        activity_limit: int = 80,
        activity_cursor: str | None = None,
    ) -> AdminCaseDashboardResponse:
        safe_limit = max(1, min(int(activity_limit or 80), 200))
        cache_key = (
            id(session.bind),
            grievance_id,
            scope.role,
            scope.sensitive_clearance,
            scope.allowed_domains,
            safe_limit,
            activity_cursor or "",
        )
        now_m = time.monotonic()
        cached = _CASE_DASHBOARD_CACHE.get(cache_key)
        if cached and cached[0] > now_m:
            return cached[1]

        now_utc = datetime.now(timezone.utc)

        def _parse_dt(val: Any) -> datetime:
            if isinstance(val, datetime):
                return val if val.tzinfo else val.replace(tzinfo=timezone.utc)
            if val:
                try:
                    dt = datetime.fromisoformat(str(val).replace("Z", "+00:00"))
                    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
                except Exception:
                    pass
            return now_utc

        # Single-round-trip CTE query for Postgres; fall back to existing multi-query path on SQLite
        dialect = session.bind.dialect.name if session.bind is not None else ""
        if dialect == "postgresql":
            bundle = await self._fetch_case_bundle(session, grievance_id)
            if not bundle or not bundle.get("g_row"):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")
            raw = _safe_json_loads(bundle["g_row"]) or {}
            dom = str(raw["domain_id"]).strip().upper() if raw.get("domain_id") else None
            is_sensitive = bool(raw.get("sensitivity_flag"))
            pd_rows = _safe_json_loads(bundle.get("pd_rows")) or []
            pd_first = pd_rows[0] if pd_rows else None
            if pd_first and pd_first.get("sensitive"):
                is_sensitive = True
            prov = _extract_provenance_meta(raw.get("provenance_json"))
            assigned_officer = str(prov.get("assigned_officer") or "").strip() or None
            assigned_officer_label = str(prov.get("assigned_officer_label") or "").strip() or None
            assigned_role = str(prov.get("assigned_role") or "").strip() or None
            direct_handoff = bool(
                assigned_officer
                and (
                    assigned_officer.lower() == scope.email.lower()
                    or assigned_officer.lower() == f"role:{scope.role.lower()}"
                    or (assigned_role and assigned_role.lower() == scope.role.lower())
                )
                and (not is_sensitive or scope.sensitive_clearance)
                and (dom not in RESTRICTED_DOMAINS or scope.sensitive_clearance)
            )
            if not scope.can_access_grievance_row(dom, is_sensitive) and not direct_handoff:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

            refs = await _load_reference_maps(session)
            sub_code = str(raw["subgroup_id"]).strip().upper() if raw.get("subgroup_id") else None
            cat_meta = refs["cats_by_sub"].get(sub_code) if sub_code else None
            ai_full = _safe_json_loads(bundle.get("ai_row"))
            me_rows = _safe_json_loads(bundle.get("me_rows")) or []
            rim = _safe_json_loads(bundle.get("rim_row"))
            sib_rows = _safe_json_loads(bundle.get("sib_rows")) or []
            ev_rows = _safe_json_loads(bundle.get("ev_rows")) or []
            se_rows = _safe_json_loads(bundle.get("se_rows")) or []
            au_rows = _safe_json_loads(bundle.get("au_rows")) or []
            comm_rows = _safe_json_loads(bundle.get("comm_rows")) or []
            resolved_at = _parse_dt(bundle["resolved_at"]) if bundle.get("resolved_at") else None

            created_dt = _parse_dt(raw.get("created_at"))
            sla_status, sla_hours, sla_rem = _compute_sla_for_row(
                created_at=created_dt,
                status_val=str(raw["status"]),
                cat_meta=cat_meta,
                now_utc=now_utc,
            )
            assigned_dept = str(prov.get("assigned_department") or "").strip() or None
            if not assigned_dept and cat_meta:
                dc = str(cat_meta.get("department_code") or "").strip().upper()
                if dc and dc != "UNCONFIGURED":
                    assigned_dept = dc
            is_emergency = bool(prov.get("emergency_flag") is True)
            emergency_source = str(prov.get("emergency_source") or "").strip() or None if is_emergency else None
            identity_hiding = bool(pd_first.get("identity_hiding")) if pd_first else (
                bool(cat_meta.get("identity_hiding_by_default")) if cat_meta else (dom in RESTRICTED_DOMAINS)
            )
            human_review = bool(raw.get("human_review_required")) or bool(pd_first and pd_first.get("human_review_required"))
            if ai_full and ai_full.get("human_review_status") == "REVIEW_REQUIRED":
                human_review = True
            hide_pii = identity_hiding and not scope.sensitive_clearance

            dup_link = None
            if rim:
                dup_link = AdminDuplicateLinkSummary(
                    root_incident_id=str(rim["root_incident_id"]),
                    relationship_type=str(rim["relationship_type"]),
                    similarity_score=float(rim["similarity_score"]) if rim.get("similarity_score") is not None else None,
                    decision_status=str(me_rows[0]["decision_status"]) if me_rows else None,
                    confidence=float(rim["confidence"]) if rim.get("confidence") is not None else None,
                    human_approval_status=str(rim["human_approval_status"]) if rim.get("human_approval_status") else None,
                    active=bool(rim.get("active")),
                )

            policy_hist = [
                AdminPolicySummary(
                    decision_id=str(r["decision_id"]),
                    decision=str(r["decision"]),
                    policy_version=str(r["policy_version"]) if r.get("policy_version") else None,
                    sensitive=bool(r["sensitive"]),
                    identity_hiding=bool(r["identity_hiding"]),
                    human_review_required=bool(r["human_review_required"]),
                    reason_codes=[str(x) for x in (_safe_json_loads(r.get("reason_codes_json")) or [])],
                    decision_rationale=str(r["decision_rationale"]) if r.get("decision_rationale") else None,
                    created_at=_parse_dt(r.get("created_at")),
                )
                for r in pd_rows
            ]
            pol_summary = policy_hist[0] if policy_hist else None

            ai_conf: float | None = None
            ai_model: str | None = None
            summary_text: str | None = None
            if ai_full:
                ai_model = str(ai_full.get("model_name") or "").strip() or None
                summary_text = str(ai_full.get("structured_summary") or "").strip() or None
                cm = _safe_json_loads(ai_full.get("confidence_metadata_json"))
                if isinstance(cm, dict):
                    for ck in ("classification_confidence", "confidence", "overall_confidence", "score"):
                        cv = cm.get(ck)
                        if isinstance(cv, (int, float)) and 0 <= float(cv) <= 1:
                            ai_conf = round(float(cv), 3)
                            break

            from app.admin_dashboard.prioritization import IntelligentPrioritizationEngine

            c_size = max(1, len(sib_rows)) if rim else 1
            prio_res = IntelligentPrioritizationEngine().score_grievance(
                domain_id=dom,
                status=str(raw["status"]),
                created_at=created_dt,
                severity=str(prov.get("severity") or "").strip() or None,
                urgency=str(prov.get("urgency") or "").strip() or None,
                is_emergency=is_emergency,
                sensitivity_flag=is_sensitive,
                human_review_required=human_review,
                sla_status=sla_status,
                sla_remaining_hours=sla_rem,
                classification_status=str(raw.get("classification_status") or "").strip() or None,
                ai_confidence=ai_conf,
                cluster_size=c_size,
                similarity_score=dup_link.similarity_score if dup_link else None,
                has_assignee=bool(assigned_officer or assigned_dept),
                now_utc=now_utc,
            )

            item = AdminQueueItem(
                grievance_id=grievance_id,
                primary_domain=dom,
                category=str(raw.get("category") or "Uncategorized"),
                subcategory_code=sub_code,
                summary=summary_text,
                summary_status="AVAILABLE" if summary_text else "UNAVAILABLE",
                status=str(raw["status"]),
                status_label=_status_label(str(raw["status"])),
                originating_channel=str(raw.get("originating_channel") or "web_portal"),
                language=str(raw.get("language") or "English"),
                location=None if hide_pii else (str(raw.get("location")) if raw.get("location") else None),
                created_at=created_dt,
                severity=str(prov.get("severity") or "").strip() or None,
                urgency=str(prov.get("urgency") or "").strip() or None,
                priority=str(prov.get("priority") or (cat_meta.get("priority_default") if cat_meta else "") or "").strip() or None,
                is_emergency=is_emergency,
                emergency_source=emergency_source,
                sensitivity_flag=is_sensitive,
                identity_hiding=identity_hiding,
                human_review_required=human_review,
                assigned_department=assigned_dept,
                assigned_officer=assigned_officer,
                assigned_officer_label=assigned_officer_label or assigned_officer,
                assigned_role=assigned_role,
                sla_status=sla_status,  # type: ignore[arg-type]
                sla_hours=sla_hours,
                sla_remaining_hours=sla_rem,
                duplicate_link=dup_link,
                policy_summary=pol_summary,
                policy_reason_code=pol_summary.reason_codes[0] if pol_summary and pol_summary.reason_codes else None,
                ai_confidence=ai_conf,
                ai_model_name=ai_model,
                needs_attention=bool(prio_res.level in {"CRITICAL", "HIGH"} or human_review or is_emergency),
                attention_reasons=prio_res.reasons,
                priority_score=prio_res.score,
                priority_level=prio_res.level,
                priority_reasons=prio_res.reasons,
                is_overdue=prio_res.is_overdue,
                cluster_size=prio_res.cluster_size,
                recommended_next_action=prio_res.recommended_next_action,
                evidence_count=len(ev_rows),
                is_restricted_masked=False,
            )

            match_events = [
                {
                    "match_event_id": str(r["match_event_id"]),
                    "root_incident_id": str(r["root_incident_id"]) if r.get("root_incident_id") else None,
                    "relationship_type": str(r["relationship_type"]),
                    "confidence": float(r["confidence"]) if r.get("confidence") is not None else None,
                    "decision_status": str(r["decision_status"]),
                    "reason_codes": _safe_json_loads(r.get("reason_codes_json")) or [],
                    "explanation": None if hide_pii else (str(r["explanation"]) if r.get("explanation") else None),
                    "embedding_model": str(r["embedding_model"]) if r.get("embedding_model") else None,
                    "audit_actor": str(r["audit_actor"]) if r.get("audit_actor") else "AI_SYSTEM",
                    "created_at": str(r.get("created_at")),
                }
                for r in me_rows
            ]
            evidence = [
                AdminEvidenceItemOut(
                    evidence_id=str(r["evidence_id"]),
                    evidence_type=str(r["evidence_type"]),
                    original_filename="[PROTECTED_ATTACHMENT]" if hide_pii else (str(r["original_filename"]) if r.get("original_filename") else None),
                    detected_mime_type=str(r["detected_mime_type"]) if r.get("detected_mime_type") else None,
                    file_size=int(r["file_size"] or 0),
                    malware_scan_status=str(r["malware_scan_status"]),
                    processing_status=str(r["processing_status"]),
                    uploaded_at=_parse_dt(r.get("uploaded_at")),
                )
                for r in ev_rows
            ]
            status_events = []
            for r in se_rows:
                se_dt, se_status = parse_event_timestamp(r.get("created_at"))
                status_events.append(
                    AdminStatusEventOut(
                        id=int(r["id"]),
                        from_state=str(r["from_state"]) if r.get("from_state") else None,
                        to_state=str(r["to_state"]),
                        reason=None if hide_pii else (str(r["reason"]) if r.get("reason") else None),
                        created_at=se_dt,
                        timestamp_status=se_status,
                    )
                )
            status_events = sort_timeline_items(
                status_events,
                get_timestamp=lambda e: e.created_at,
                get_id=lambda e: f"se-{e.id}",
                order="desc",
            )
            audit_items = []
            for r in au_rows:
                au_dt, au_status = parse_event_timestamp(r.get("created_at"))
                audit_items.append(
                    AdminAuditItemOut(
                        id=int(r["id"]),
                        event_type=str(r["event_type"]),
                        actor_ref=str(r["actor_ref"]) if r.get("actor_ref") else None,
                        details=(
                            _redact_audit_details(_safe_json_loads(r.get("details_json")) or {})
                            if hide_pii
                            else (_safe_json_loads(r.get("details_json")) or {})
                        ),
                        created_at=au_dt,
                        timestamp_status=au_status,
                    )
                )
            audit_items = sort_timeline_items(
                audit_items,
                get_timestamp=lambda e: e.created_at,
                get_id=lambda e: f"au-{e.id}",
                order="desc",
            )
            missing_fields = []
            if ai_full and ai_full.get("missing_fields_json"):
                parsed_mf = _safe_json_loads(ai_full["missing_fields_json"])
                if isinstance(parsed_mf, list):
                    missing_fields = [str(x) for x in parsed_mf]

            allowed_actions: list[str] = []
            if scope.can_mutate and not scope.is_read_only:
                allowed_actions = ["acknowledge_review", "update_status", "record_note"]
                if scope.role in DISTRICT_ADMIN_ROLES:
                    allowed_actions.insert(2, "assign_admin")

            case_mem_status = (
                "NO_CORPUS_AVAILABLE"
                if item.primary_domain == "CHILD_SAFETY"
                else ("ACCESS_RESTRICTED" if item.primary_domain == "WOMEN_SAFETY" and not scope.sensitive_clearance else "READY")
            )
            detail = AdminCaseDetailResponse(
                grievance=item,
                description=None if hide_pii else str(raw.get("description") or ""),
                original_text=None if hide_pii else str(raw.get("original_text") or ""),
                normalized_text=None if hide_pii else str(raw.get("normalized_text") or ""),
                citizen_name=None if hide_pii else (str(raw["citizen_name"]) if raw.get("citizen_name") else None),
                citizen_email_masked=None if hide_pii else _mask_email(raw.get("citizen_email")),
                email_verification_status=str(raw["email_verification_status"]) if raw.get("email_verification_status") else None,
                classification_status=str(raw["classification_status"]) if raw.get("classification_status") else None,
                taxonomy_version=str(raw["taxonomy_version"]) if raw.get("taxonomy_version") else None,
                missing_fields=missing_fields,
                policy_history=policy_hist,
                match_events=match_events,
                evidence=evidence,
                status_events=status_events,
                recent_audit=audit_items,
                ai_analysis_status="AVAILABLE" if ai_full else "NOT_ASSESSED",
                case_memory_status=case_mem_status,  # type: ignore[arg-type]
                related_cases=await self._load_related_cases_readonly(
                    session,
                    grievance_id=grievance_id,
                    case_mem_status=case_mem_status,
                    primary_domain=item.primary_domain,
                    query_text=str(raw.get("description") or raw.get("normalized_text") or ""),
                    sensitive_clearance=bool(scope.sensitive_clearance),
                ),
                allowed_triage_actions=allowed_actions,
            )

            resolution_pred = await asyncio.to_thread(
                evaluate_resolution_timeline,
                grievance_id=item.grievance_id,
                primary_domain=item.primary_domain,
                subcategory_code=item.subcategory_code,
                category_label=item.category,
                case_status=item.status,
                created_at=item.created_at,
                resolved_at=resolved_at,
                originating_channel=item.originating_channel,
                location=item.location,
                severity=item.severity,
                urgency=item.urgency,
                is_emergency=item.is_emergency,
                evidence_count=len(detail.evidence),
                status_events_count=len(detail.status_events),
                now_utc=now_utc,
            )
            completeness = evaluate_case_completeness(
                primary_domain=item.primary_domain,
                subcategory_code=item.subcategory_code,
                has_description=bool(detail.description and detail.description.strip()),
                location=item.location,
                evidence_count=len(detail.evidence),
                has_policy_decision=len(detail.policy_history) > 0,
                has_assigned_owner=bool(item.assigned_officer or item.assigned_department),
                missing_fields=detail.missing_fields,
                is_duplicate_checked=bool(item.duplicate_link or detail.match_events),
            )
            pred_intel = None
            pred_err: str | None = None
            try:
                from app.predictive_intelligence.service import PredictiveIntelligenceService

                pred_intel = await PredictiveIntelligenceService().evaluate_grievance_from_bundle(
                    session,
                    grievance_id=grievance_id,
                    domain_id=dom,
                    subcategory_code=sub_code,
                    status_val=item.status,
                    created_at=created_dt,
                    sensitivity_flag=is_sensitive,
                    provenance=prov,
                    cluster_members=sib_rows,
                    now_utc=now_utc,
                )
            except Exception as exc:
                pred_err = f"{type(exc).__name__}: {exc}"

            if scope.role in DISTRICT_ADMIN_ROLES:
                assignable = await self.get_assignable_admins(
                    session, settings, scope, domain=item.primary_domain
                )
            else:
                assignable = AdminAssignableOptionsResponse(
                    admins=[],
                    departments=[],
                    domain_filter=item.primary_domain,
                    note="Only District Administrators may assign or reassign grievances.",
                )

            ai_brief = AdminAiBriefOut(available=False)
            if ai_full:
                facts = _safe_json_loads(ai_full.get("incident_facts_json"))
                facts_dict = facts if isinstance(facts, dict) else {}
                conf_meta = _safe_json_loads(ai_full.get("confidence_metadata_json"))
                conf_dict = conf_meta if isinstance(conf_meta, dict) else {}
                s_flags_raw = _safe_json_loads(ai_full.get("sensitivity_flags_json"))
                if isinstance(s_flags_raw, list):
                    s_flags = [str(x) for x in s_flags_raw]
                elif isinstance(s_flags_raw, dict):
                    s_flags = [str(k) for k, v in s_flags_raw.items() if v]
                else:
                    s_flags = []
                rel_sugg = _safe_json_loads(ai_full.get("related_case_suggestions_json"))
                clar_qs = _safe_json_loads(ai_full.get("suggested_clarification_questions_json"))
                proc_st = str(ai_full["processing_status"]) if ai_full.get("processing_status") else None
                has_summary = bool(ai_full.get("structured_summary"))
                ai_brief = AdminAiBriefOut(
                    available=has_summary and proc_st not in ("FAILED", "PROCESSING"),
                    model_name=str(ai_full["model_name"]) if ai_full.get("model_name") else None,
                    model_version=str(ai_full["model_version"]) if ai_full.get("model_version") else None,
                    detected_language=str(ai_full["detected_language"]) if ai_full.get("detected_language") else None,
                    structured_summary=str(ai_full["structured_summary"]) if has_summary else None,
                    normalized_description=None if hide_pii else (str(ai_full["normalized_description"]) if ai_full.get("normalized_description") else None),
                    incident_facts={} if hide_pii else facts_dict,
                    confidence_metadata=conf_dict,
                    sensitivity_flags=s_flags,
                    related_case_suggestions=[x for x in rel_sugg if isinstance(x, dict)][:5] if isinstance(rel_sugg, list) else [],
                    suggested_clarification_questions=[str(x) for x in clar_qs][:6] if isinstance(clar_qs, list) else [],
                    human_review_status=str(ai_full["human_review_status"]) if ai_full.get("human_review_status") else None,
                    processing_status=proc_st,
                    error_details=str(ai_full["error_details"]) if ai_full.get("error_details") else None,
                    severity=str(facts_dict["severity"]) if facts_dict.get("severity") else None,
                    urgency=str(facts_dict["urgency"]) if facts_dict.get("urgency") else None,
                    affected_population=None if hide_pii else (str(facts_dict["affected_population"]) if facts_dict.get("affected_population") else None),
                    recommended_next_action=str(facts_dict["recommended_next_action"]) if facts_dict.get("recommended_next_action") else None,
                    llm_mode=str(facts_dict.get("llm_mode") or conf_dict.get("llm_mode")) if (facts_dict.get("llm_mode") or conf_dict.get("llm_mode")) else None,
                    processing_completed_at=_parse_dt(ai_full.get("processing_completed_at") or ai_full.get("created_at")),
                )

            related_members: list[AdminRelatedIncidentMemberOut] = []
            for sr in sib_rows:
                s_dom = str(sr["domain_id"]).upper() if sr.get("domain_id") else None
                if not scope.can_access_grievance_row(s_dom, bool(sr.get("sensitivity_flag"))):
                    continue
                related_members.append(
                    AdminRelatedIncidentMemberOut(
                        grievance_id=str(sr["grievance_id"]),
                        root_incident_id=str(sr["root_incident_id"]),
                        primary_domain=s_dom,
                        status=str(sr["status"]),
                        relationship_type=str(sr["relationship_type"]),
                        similarity_score=float(sr["similarity_score"]) if sr.get("similarity_score") is not None else None,
                        location=None if hide_pii else (str(sr["location"]) if sr.get("location") else None),
                        created_at=_parse_dt(sr.get("created_at")),
                        is_current=str(sr["grievance_id"]) == grievance_id,
                    )
                )

            activity: list[AdminActivityItemOut] = [
                AdminActivityItemOut(
                    id=f"sub-{item.grievance_id}",
                    category="SUBMISSION",
                    actor_kind="CITIZEN",
                    actor_label="Complainant",
                    title=f"Grievance submitted via {item.originating_channel}",
                    summary=f"Language: {item.language} · Domain: {item.primary_domain or 'Pending classification'}",
                    timestamp=item.created_at,
                )
            ]
            if ai_brief.available and ai_brief.processing_completed_at:
                activity.append(
                    AdminActivityItemOut(
                        id=f"ai-{item.grievance_id}",
                        category="AI_ANALYSIS",
                        actor_kind="AI_SYSTEM",
                        actor_label=ai_brief.model_name or "AI_SYSTEM",
                        title="AI analysis & structured brief generated",
                        summary=f"Status: {ai_brief.human_review_status or 'Processed'}"
                        + (f" · Model: {ai_brief.model_name}" if ai_brief.model_name else ""),
                        timestamp=ai_brief.processing_completed_at,
                        metadata={"model_name": ai_brief.model_name, "model_version": ai_brief.model_version},
                    )
                )
            for pd in detail.policy_history:
                activity.append(
                    AdminActivityItemOut(
                        id=f"pd-{pd.decision_id}",
                        category="POLICY",
                        actor_kind="AI_SYSTEM",
                        actor_label="POLICY_ENGINE",
                        title=f"Policy check: {pd.decision.replace('_', ' ')}",
                        summary=pd.decision_rationale,
                        timestamp=pd.created_at,
                        metadata={"reason_codes": pd.reason_codes, "sensitive": pd.sensitive},
                    )
                )
            for me in detail.match_events:
                me_dt, me_status = parse_event_timestamp(me.get("created_at"))
                activity.append(
                    AdminActivityItemOut(
                        id=f"me-{me['match_event_id']}",
                        category="DUPLICATE",
                        actor_kind="AI_SYSTEM",
                        actor_label=str(me.get("audit_actor") or "DUPLICATE_DETECTOR"),
                        title=f"Incident check: {str(me.get('relationship_type') or 'MATCH').replace('_', ' ')}",
                        summary=me.get("explanation"),
                        timestamp=me_dt,
                        timestamp_status=me_status,
                        metadata={"confidence": me.get("confidence"), "embedding_model": me.get("embedding_model")},
                    )
                )
            for se in detail.status_events:
                tr_label = f"{se.from_state} → {se.to_state}" if se.from_state else se.to_state
                activity.append(
                    AdminActivityItemOut(
                        id=f"se-{se.id}",
                        category="STATUS",
                        actor_kind="SYSTEM",
                        actor_label="WORKFLOW",
                        title=f"Status updated: {tr_label}",
                        summary=None if hide_pii else se.reason,
                        timestamp=se.created_at,
                        timestamp_status=se.timestamp_status,
                    )
                )
            for cr in comm_rows:
                cpj = _safe_json_loads(cr.get("payload_json")) or {}
                if not isinstance(cpj, dict):
                    cpj = {}
                c_dt, c_status = parse_event_timestamp(cr.get("created_at"))
                activity.append(
                    AdminActivityItemOut(
                        id=f"comm-{cr['outbox_id']}",
                        category="COMMUNICATION",
                        actor_kind="HUMAN_ADMIN" if cpj.get("admin_actor") else "SYSTEM",
                        actor_label=str(cpj.get("admin_actor") or "NOTIFICATION_OUTBOX"),
                        title=f"Communication ({str(cr['channel']).upper()}): {cr['status']}",
                        summary=str(cpj.get("subject") or "") or None,
                        timestamp=c_dt,
                        timestamp_status=c_status,
                    )
                )
            for au in detail.recent_audit:
                is_ai = str(au.actor_ref or "").upper().startswith(("AI_", "SYSTEM", "POLICY", "DUPLICATE", "SYNTHETIC"))
                activity.append(
                    AdminActivityItemOut(
                        id=f"au-{au.id}",
                        category="AUDIT",
                        actor_kind="AI_SYSTEM" if is_ai else "HUMAN_ADMIN",
                        actor_label=au.actor_ref or "SYSTEM",
                        title=au.event_type.replace("_", " ").title(),
                        summary=str(au.details.get("reason") or "") or None,
                        timestamp=au.created_at,
                        timestamp_status=au.timestamp_status,
                        metadata=au.details,
                    )
                )
            activity = sort_timeline_items(
                activity,
                get_timestamp=lambda a: a.timestamp,
                get_id=lambda a: a.id,
                order="desc",
            )
            try:
                act_page, act_next_cursor, act_has_more, act_total = paginate_sorted_timeline(
                    activity,
                    get_timestamp=lambda a: (a.timestamp, a.timestamp_status),
                    get_id=lambda a: a.id,
                    limit=safe_limit,
                    cursor=activity_cursor,
                    order="desc",
                )
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid activity_cursor: {exc}",
                ) from exc
            resp = AdminCaseDashboardResponse(
                detail=detail,
                resolution_prediction=resolution_pred,
                predictive_intelligence=pred_intel,
                predictive_intelligence_error=pred_err,
                completeness=completeness,
                assignable_admins=assignable,
                ai_brief=ai_brief,
                related_incident_members=related_members,
                activity_feed=act_page,
                activity_pagination=AdminTimelinePaginationOut(
                    total_count=act_total,
                    limit=safe_limit,
                    has_more=act_has_more,
                    next_cursor=act_next_cursor,
                ),
                generated_at=now_utc,
            )
            _CASE_DASHBOARD_CACHE[cache_key] = (time.monotonic() + _CASE_DASHBOARD_CACHE_TTL_S, resp)
            return resp

        detail = await self.get_case_detail(session, scope, grievance_id)
        item = detail.grievance

        resolved_at: datetime | None = None
        if item.status.strip().lower() in TERMINAL_STATUSES:
            # Query MAX directly so long-lived cases (>25 events) never lose their terminal timestamp
            res_ts = (
                await session.execute(
                    text(
                        "SELECT MAX(created_at) FROM public.grievance_status_events "
                        "WHERE grievance_id = :gid AND LOWER(to_state) IN ('resolved', 'closed')"
                    ),
                    {"gid": grievance_id},
                )
            ).scalar()
            if res_ts is not None:
                resolved_at = res_ts

        resolution_pred = await asyncio.to_thread(
            evaluate_resolution_timeline,
            grievance_id=item.grievance_id,
            primary_domain=item.primary_domain,
            subcategory_code=item.subcategory_code,
            category_label=item.category,
            case_status=item.status,
            created_at=item.created_at,
            resolved_at=resolved_at,
            originating_channel=item.originating_channel,
            location=item.location,
            severity=item.severity,
            urgency=item.urgency,
            is_emergency=item.is_emergency,
            evidence_count=len(detail.evidence),
            status_events_count=len(detail.status_events),
            now_utc=now_utc,
        )

        completeness = evaluate_case_completeness(
            primary_domain=item.primary_domain,
            subcategory_code=item.subcategory_code,
            has_description=bool(detail.description and detail.description.strip()),
            location=item.location,
            evidence_count=len(detail.evidence),
            has_policy_decision=len(detail.policy_history) > 0,
            has_assigned_owner=bool(item.assigned_officer or item.assigned_department),
            missing_fields=detail.missing_fields,
            is_duplicate_checked=bool(item.duplicate_link or detail.match_events),
        )

        pred_intel = None
        pred_err: str | None = None
        try:
            from app.predictive_intelligence.service import PredictiveIntelligenceService

            pred_intel = await PredictiveIntelligenceService().evaluate_grievance(
                session, scope, grievance_id, persist=False
            )
        except Exception as exc:
            pred_err = f"{type(exc).__name__}: {exc}"

        if scope.role in DISTRICT_ADMIN_ROLES:
            assignable = await self.get_assignable_admins(
                session, settings, scope, domain=item.primary_domain
            )
        else:
            assignable = AdminAssignableOptionsResponse(
                admins=[],
                departments=[],
                domain_filter=item.primary_domain,
                note="Only District Administrators may assign or reassign grievances.",
            )

        hide_pii = item.identity_hiding and not scope.sensitive_clearance

        # 1. Real AI Case Brief from public.grievance_ai_analyses
        ai_brief = AdminAiBriefOut(available=False)
        ai_full = (
            await session.execute(
                text(
                    "SELECT model_name, model_version, detected_language, structured_summary, "
                    "normalized_description, incident_facts_json, confidence_metadata_json, "
                    "sensitivity_flags_json, related_case_suggestions_json, "
                    "suggested_clarification_questions_json, human_review_status, "
                    "processing_status, error_details, "
                    "processing_completed_at, created_at "
                    "FROM public.grievance_ai_analyses "
                    "WHERE grievance_id = :gid ORDER BY created_at DESC LIMIT 1"
                ),
                {"gid": grievance_id},
            )
        ).mappings().first()
        if ai_full:
            facts = _safe_json_loads(ai_full.get("incident_facts_json"))
            facts_dict = facts if isinstance(facts, dict) else {}
            conf_meta = _safe_json_loads(ai_full.get("confidence_metadata_json"))
            conf_dict = conf_meta if isinstance(conf_meta, dict) else {}
            s_flags_raw = _safe_json_loads(ai_full.get("sensitivity_flags_json"))
            if isinstance(s_flags_raw, list):
                s_flags = [str(x) for x in s_flags_raw]
            elif isinstance(s_flags_raw, dict):
                s_flags = [str(k) for k, v in s_flags_raw.items() if v]
            else:
                s_flags = []
            rel_sugg = _safe_json_loads(ai_full.get("related_case_suggestions_json"))
            clar_qs = _safe_json_loads(ai_full.get("suggested_clarification_questions_json"))
            proc_st = str(ai_full["processing_status"]) if ai_full.get("processing_status") else None
            has_summary = bool(ai_full.get("structured_summary"))
            ai_brief = AdminAiBriefOut(
                available=has_summary and proc_st not in ("FAILED", "PROCESSING"),
                model_name=str(ai_full["model_name"]) if ai_full.get("model_name") else None,
                model_version=str(ai_full["model_version"]) if ai_full.get("model_version") else None,
                detected_language=str(ai_full["detected_language"]) if ai_full.get("detected_language") else None,
                structured_summary=str(ai_full["structured_summary"]) if has_summary else None,
                normalized_description=None if hide_pii else (str(ai_full["normalized_description"]) if ai_full.get("normalized_description") else None),
                incident_facts={} if hide_pii else facts_dict,
                confidence_metadata=conf_dict,
                sensitivity_flags=s_flags,
                related_case_suggestions=[x for x in rel_sugg if isinstance(x, dict)][:5] if isinstance(rel_sugg, list) else [],
                suggested_clarification_questions=[str(x) for x in clar_qs][:6] if isinstance(clar_qs, list) else [],
                human_review_status=str(ai_full["human_review_status"]) if ai_full.get("human_review_status") else None,
                processing_status=proc_st,
                error_details=str(ai_full["error_details"]) if ai_full.get("error_details") else None,
                severity=str(facts_dict["severity"]) if facts_dict.get("severity") else None,
                urgency=str(facts_dict["urgency"]) if facts_dict.get("urgency") else None,
                affected_population=None if hide_pii else (str(facts_dict["affected_population"]) if facts_dict.get("affected_population") else None),
                recommended_next_action=str(facts_dict["recommended_next_action"]) if facts_dict.get("recommended_next_action") else None,
                llm_mode=str(facts_dict.get("llm_mode") or conf_dict.get("llm_mode")) if (facts_dict.get("llm_mode") or conf_dict.get("llm_mode")) else None,
                processing_completed_at=ai_full.get("processing_completed_at") or ai_full.get("created_at"),
            )

        # 2. Related incident sibling grievances (strictly RBAC-filtered)
        related_members: list[AdminRelatedIncidentMemberOut] = []
        root_id = item.duplicate_link.root_incident_id if item.duplicate_link else None
        if root_id:
            sib_rows = (
                await session.execute(
                    text(
                        "SELECT m.grievance_id, m.root_incident_id, m.relationship_type, m.similarity_score, "
                        "g.domain_id, g.status, g.sensitivity_flag, g.location, g.created_at "
                        "FROM public.root_incident_members m "
                        "JOIN public.grievances g ON g.grievance_id = m.grievance_id "
                        "WHERE m.root_incident_id = :rid AND m.active = true "
                        "ORDER BY m.created_at DESC LIMIT 20"
                    ),
                    {"rid": root_id},
                )
            ).mappings().all()
            for sr in sib_rows:
                s_dom = str(sr["domain_id"]).upper() if sr.get("domain_id") else None
                s_sens = bool(sr.get("sensitivity_flag"))
                if not scope.can_access_grievance_row(s_dom, s_sens):
                    continue
                related_members.append(
                    AdminRelatedIncidentMemberOut(
                        grievance_id=str(sr["grievance_id"]),
                        root_incident_id=str(sr["root_incident_id"]),
                        primary_domain=s_dom,
                        status=str(sr["status"]),
                        relationship_type=str(sr["relationship_type"]),
                        similarity_score=float(sr["similarity_score"]) if sr.get("similarity_score") is not None else None,
                        location=None if hide_pii else (str(sr["location"]) if sr.get("location") else None),
                        created_at=sr["created_at"],
                        is_current=str(sr["grievance_id"]) == grievance_id,
                    )
                )

        # 3. Unified chronological activity feed (AI_SYSTEM vs HUMAN_ADMIN vs CITIZEN)
        activity: list[AdminActivityItemOut] = [
            AdminActivityItemOut(
                id=f"sub-{item.grievance_id}",
                category="SUBMISSION",
                actor_kind="CITIZEN",
                actor_label="Complainant",
                title=f"Grievance submitted via {item.originating_channel}",
                summary=f"Language: {item.language} · Domain: {item.primary_domain or 'Pending classification'}",
                timestamp=item.created_at,
            )
        ]
        if ai_brief.available and ai_brief.processing_completed_at:
            activity.append(
                AdminActivityItemOut(
                    id=f"ai-{item.grievance_id}",
                    category="AI_ANALYSIS",
                    actor_kind="AI_SYSTEM",
                    actor_label=ai_brief.model_name or "AI_SYSTEM",
                    title="AI analysis & structured brief generated",
                    summary=f"Status: {ai_brief.human_review_status or 'Processed'}"
                    + (f" · Model: {ai_brief.model_name}" if ai_brief.model_name else ""),
                    timestamp=ai_brief.processing_completed_at,
                    metadata={"model_name": ai_brief.model_name, "model_version": ai_brief.model_version},
                )
            )
        for pd in detail.policy_history:
            activity.append(
                AdminActivityItemOut(
                    id=f"pd-{pd.decision_id}",
                    category="POLICY",
                    actor_kind="AI_SYSTEM",
                    actor_label="POLICY_ENGINE",
                    title=f"Policy check: {pd.decision.replace('_', ' ')}",
                    summary=pd.decision_rationale,
                    timestamp=pd.created_at,
                    metadata={"reason_codes": pd.reason_codes, "sensitive": pd.sensitive},
                )
            )
        for me in detail.match_events:
            me_dt, me_status = parse_event_timestamp(me.get("created_at"))
            activity.append(
                AdminActivityItemOut(
                    id=f"me-{me['match_event_id']}",
                    category="DUPLICATE",
                    actor_kind="AI_SYSTEM",
                    actor_label=str(me.get("audit_actor") or "DUPLICATE_DETECTOR"),
                    title=f"Incident check: {str(me.get('relationship_type') or 'MATCH').replace('_', ' ')}",
                    summary=me.get("explanation"),
                    timestamp=me_dt,
                    timestamp_status=me_status,
                    metadata={"confidence": me.get("confidence"), "embedding_model": me.get("embedding_model")},
                )
            )
        for se in detail.status_events:
            tr_label = f"{se.from_state} → {se.to_state}" if se.from_state else se.to_state
            activity.append(
                AdminActivityItemOut(
                    id=f"se-{se.id}",
                    category="STATUS",
                    actor_kind="SYSTEM",
                    actor_label="WORKFLOW",
                    title=f"Status updated: {tr_label}",
                    summary=None if hide_pii else se.reason,
                    timestamp=se.created_at,
                    timestamp_status=se.timestamp_status,
                )
            )
        comm_rows = (
            await session.execute(
                text(
                    "SELECT outbox_id, channel, status, payload_json, created_at "
                    "FROM public.delivery_outbox WHERE grievance_id = :gid "
                    "ORDER BY (created_at IS NULL) ASC, created_at DESC, outbox_id DESC LIMIT 50"
                ),
                {"gid": grievance_id},
            )
        ).mappings().all()
        for cr in comm_rows:
            cpj = _safe_json_loads(cr.get("payload_json")) or {}
            if not isinstance(cpj, dict):
                cpj = {}
            c_dt, c_status = parse_event_timestamp(cr.get("created_at"))
            activity.append(
                AdminActivityItemOut(
                    id=f"comm-{cr['outbox_id']}",
                    category="COMMUNICATION",
                    actor_kind="HUMAN_ADMIN" if cpj.get("admin_actor") else "SYSTEM",
                    actor_label=str(cpj.get("admin_actor") or "NOTIFICATION_OUTBOX"),
                    title=f"Communication ({str(cr['channel']).upper()}): {cr['status']}",
                    summary=str(cpj.get("subject") or "") or None,
                    timestamp=c_dt,
                    timestamp_status=c_status,
                )
            )
        for au in detail.recent_audit:
            is_ai = str(au.actor_ref or "").upper().startswith(("AI_", "SYSTEM", "POLICY", "DUPLICATE", "SYNTHETIC"))
            activity.append(
                AdminActivityItemOut(
                    id=f"au-{au.id}",
                    category="AUDIT",
                    actor_kind="AI_SYSTEM" if is_ai else "HUMAN_ADMIN",
                    actor_label=au.actor_ref or "SYSTEM",
                    title=au.event_type.replace("_", " ").title(),
                    summary=str(au.details.get("reason") or "") or None,
                    timestamp=au.created_at,
                    timestamp_status=au.timestamp_status,
                    metadata=au.details,
                )
            )
        activity = sort_timeline_items(
            activity,
            get_timestamp=lambda a: a.timestamp,
            get_id=lambda a: a.id,
            order="desc",
        )
        try:
            act_page, act_next_cursor, act_has_more, act_total = paginate_sorted_timeline(
                activity,
                get_timestamp=lambda a: (a.timestamp, a.timestamp_status),
                get_id=lambda a: a.id,
                limit=safe_limit,
                cursor=activity_cursor,
                order="desc",
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid activity_cursor: {exc}",
            ) from exc

        return AdminCaseDashboardResponse(
            detail=detail,
            resolution_prediction=resolution_pred,
            predictive_intelligence=pred_intel,
            predictive_intelligence_error=pred_err,
            completeness=completeness,
            assignable_admins=assignable,
            ai_brief=ai_brief,
            related_incident_members=related_members,
            activity_feed=act_page,
            activity_pagination=AdminTimelinePaginationOut(
                total_count=act_total,
                limit=safe_limit,
                has_more=act_has_more,
                next_cursor=act_next_cursor,
            ),
            generated_at=now_utc,
        )

    async def get_case_decision_trace(
        self,
        session: AsyncSession,
        scope: AdminScope,
        grievance_id: str,
    ) -> AdminCaseDecisionTraceResponse:
        row = (
            await session.execute(
                text(
                    "SELECT grievance_id, domain_id, subgroup_id, status, sensitivity_flag, "
                    "secondary_domains, priority_score, priority_reasons, is_ood, "
                    "prompt_injection_flag, syndicate_cluster_id, evidence_sha256, provenance_json "
                    "FROM public.grievances WHERE grievance_id = :gid"
                ),
                {"gid": grievance_id},
            )
        ).mappings().first()
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Grievance not found in your authorized workspace.",
            )

        dom = str(row["domain_id"]).strip().upper() if row.get("domain_id") else None
        prov = _extract_provenance_meta(row.get("provenance_json"))
        sec_domains = _parse_secondary_domains(row.get("secondary_domains"), prov)
        if not scope.can_access_grievance_row(
            dom, bool(row["sensitivity_flag"]), secondary_domains=sec_domains
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Grievance not found in your authorized workspace.",
            )

        raw_reasons = row.get("priority_reasons")
        parsed_reasons = (
            _safe_json_loads(raw_reasons) if isinstance(raw_reasons, str) else raw_reasons
        )
        priority_reasons = (
            [str(x) for x in parsed_reasons if str(x).strip()]
            if isinstance(parsed_reasons, list)
            else []
        )

        raw_score = row.get("priority_score")
        score_int = int(raw_score) if raw_score is not None else None
        derived_prio: str | None = None
        if score_int is not None:
            if score_int >= 80:
                derived_prio = "P1"
            elif score_int >= 60:
                derived_prio = "P2"
            elif score_int >= 35:
                derived_prio = "P3"
            else:
                derived_prio = "P4"
        elif prov.get("priority"):
            derived_prio = str(prov["priority"]).strip().upper() or None

        se_rows = (
            await session.execute(
                text(
                    "SELECT id, from_state, to_state, reason, created_at "
                    "FROM public.grievance_status_events "
                    "WHERE grievance_id = :gid "
                    "ORDER BY (created_at IS NULL) ASC, created_at DESC, id DESC LIMIT 50"
                ),
                {"gid": grievance_id},
            )
        ).mappings().all()
        status_events = []
        for r in se_rows:
            se_dt, se_status = parse_event_timestamp(r["created_at"])
            status_events.append(
                AdminStatusEventOut(
                    id=int(r["id"]),
                    from_state=str(r["from_state"]) if r["from_state"] else None,
                    to_state=str(r["to_state"]),
                    reason=str(r["reason"]) if r["reason"] else None,
                    created_at=se_dt,
                    timestamp_status=se_status,
                )
            )
        status_events = sort_timeline_items(
            status_events,
            get_timestamp=lambda e: e.created_at,
            get_id=lambda e: f"se-{e.id}",
            order="desc",
        )

        au_rows = (
            await session.execute(
                text(
                    "SELECT id, event_type, actor_ref, details_json, created_at "
                    "FROM public.audit_events "
                    "WHERE grievance_id = :gid "
                    "ORDER BY (created_at IS NULL) ASC, created_at DESC, id DESC LIMIT 50"
                ),
                {"gid": grievance_id},
            )
        ).mappings().all()
        audit_items = []
        for r in au_rows:
            au_dt, au_status = parse_event_timestamp(r["created_at"])
            audit_items.append(
                AdminAuditItemOut(
                    id=int(r["id"]),
                    event_type=str(r["event_type"]),
                    actor_ref=str(r["actor_ref"]) if r["actor_ref"] else None,
                    details=(
                        _safe_json_loads(r.get("details_json"))
                        if isinstance(_safe_json_loads(r.get("details_json")), dict)
                        else {}
                    ),
                    created_at=au_dt,
                    timestamp_status=au_status,
                )
            )
        audit_items = sort_timeline_items(
            audit_items,
            get_timestamp=lambda e: e.created_at,
            get_id=lambda e: f"au-{e.id}",
            order="desc",
        )

        return AdminCaseDecisionTraceResponse(
            grievance_id=grievance_id,
            primary_domain=dom,
            subcategory_code=str(row["subgroup_id"]).strip().upper() if row.get("subgroup_id") else None,
            status=str(row["status"]),
            priority=derived_prio,
            priority_score=score_int,
            priority_reasons=priority_reasons,
            is_ood=bool(row.get("is_ood")),
            prompt_injection_flag=bool(row.get("prompt_injection_flag")),
            syndicate_cluster_id=str(row["syndicate_cluster_id"]) if row.get("syndicate_cluster_id") else None,
            evidence_sha256=str(row["evidence_sha256"]) if row.get("evidence_sha256") else None,
            secondary_domains=sec_domains,
            status_events=status_events,
            recent_audit=audit_items,
        )

    async def execute_triage_action(
        self,
        session: AsyncSession,
        scope: AdminScope,
        grievance_id: str,
        payload: AdminTriageActionRequest,
        settings: Any = None,
    ) -> AdminTriageActionResponse:
        now_utc = datetime.now(timezone.utc)
        row = (
            await session.execute(
                text(
                    "SELECT grievance_id, conversation_id, status, domain_id, "
                    "sensitivity_flag, secondary_domains, priority_score, priority_reasons, "
                    "provenance_json, human_review_required "
                    "FROM public.grievances WHERE grievance_id = :gid"
                ),
                {"gid": grievance_id},
            )
        ).mappings().first()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

        dom = str(row["domain_id"]).strip().upper() if row["domain_id"] else None
        sec_domains = _parse_secondary_domains(row.get("secondary_domains"))
        if not scope.can_access_grievance_row(
            dom, bool(row["sensitivity_flag"]), secondary_domains=sec_domains
        ):
            # 404 masking for unauthorized restricted records
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

        justification = (payload.notes or payload.reason or "").strip()
        if len(justification) < 3:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Triage justification (reason or notes) must be at least 3 characters.",
            )

        current_status = str(row["status"])
        new_status = current_status
        new_hr = bool(row["human_review_required"])
        prov = _extract_provenance_meta(row["provenance_json"])
        prev_officer = str(prov.get("assigned_officer") or "").strip() or None
        prev_dept = str(prov.get("assigned_department") or "").strip() or None
        new_officer = prev_officer
        new_officer_label = str(prov.get("assigned_officer_label") or "").strip() or prev_officer
        new_role = str(prov.get("assigned_role") or "").strip() or None
        new_dept = prev_dept
        event_type = "admin_triage_note"
        msg = "Triage note recorded."
        out_priority: str | None = payload.override_priority
        out_assigned_department: str | None = None
        out_priority_score: int | None = (
            int(row["priority_score"]) if row.get("priority_score") is not None else None
        )
        raw_reasons = (
            _safe_json_loads(row.get("priority_reasons"))
            if isinstance(row.get("priority_reasons"), str)
            else row.get("priority_reasons")
        )
        existing_reasons: list[str] = (
            [str(x) for x in raw_reasons if str(x).strip()] if isinstance(raw_reasons, list) else []
        )
        out_priority_reasons: list[str] | None = existing_reasons or None

        if payload.action == "acknowledge_review":
            new_hr = False
            event_type = "admin_review_acknowledged"
            pre_review_statuses = {"registered", "pending", "triaged"}
            if current_status.lower() in pre_review_statuses:
                new_status = "in_review"
                await session.execute(
                    text(
                        "UPDATE public.grievances "
                        "SET human_review_required = false, status = :st "
                        "WHERE grievance_id = :gid"
                    ),
                    {"st": new_status, "gid": grievance_id},
                )
                await session.execute(
                    text(
                        "INSERT INTO public.grievance_status_events "
                        "(conversation_id, grievance_id, from_state, to_state, reason, created_at) "
                        "VALUES (:cid, :gid, :fs, :ts, :rsn, :now)"
                    ),
                    {
                        "cid": str(row["conversation_id"]),
                        "gid": grievance_id,
                        "fs": current_status,
                        "ts": new_status,
                        "rsn": payload.reason,
                        "now": now_utc,
                    },
                )
                msg = (
                    f"Human review acknowledged. Status updated from "
                    f"'{current_status}' to '{new_status}'."
                )
            else:
                await session.execute(
                    text("UPDATE public.grievances SET human_review_required = false WHERE grievance_id = :gid"),
                    {"gid": grievance_id},
                )
                msg = (
                    f"Human review requirement acknowledged "
                    f"(status '{current_status}' retained)."
                )
        elif payload.action == "assign_admin":
            if scope.role not in DISTRICT_ADMIN_ROLES:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only District Administrators may assign or reassign grievances.",
                )
            target_officer = (payload.assigned_officer or "").strip() or None
            target_dept = (payload.assigned_department or "").strip().upper() or None
            new_officer = target_officer
            new_officer_label = target_officer
            new_role = None
            routed_domain: str | None = None
            if payload.assigned_department is not None:
                new_dept = target_dept
            if new_officer:
                # Reject explicitly inactive or unapproved officers in public.cipher_officers
                off_check = (
                    await session.execute(
                        text(
                            "SELECT is_active, approval_status FROM public.cipher_officers "
                            "WHERE LOWER(officer_id) = LOWER(:ident) OR LOWER(identity_ref) = LOWER(:ident) "
                            "LIMIT 1"
                        ),
                        {"ident": new_officer},
                    )
                ).mappings().first()
                if off_check and (not bool(off_check["is_active"]) or str(off_check["approval_status"]) != "APPROVED"):
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail="Cannot assign grievance to an inactive or unapproved officer.",
                    )
                # Validate assignee against live authorized directory & enforce sensitive clearance
                allowed_opts = await self.get_assignable_admins(
                    session, settings, scope, domain=dom
                )
                matched = next(
                    (a for a in allowed_opts.admins if a.identifier.lower() == new_officer.lower()),
                    None,
                )
                if matched is None:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail="Selected administrator/officer is not in the authorized directory.",
                    )
                if (bool(row["sensitivity_flag"]) or dom in RESTRICTED_DOMAINS) and matched.role not in (
                    DISTRICT_ADMIN_ROLES | {"women_safety_admin", "child_safety_admin", "restricted_specialist"}
                ):
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Restricted or sensitive grievances can only be assigned to cleared administrators.",
                    )
                new_officer = matched.identifier
                new_officer_label = matched.display_name
                new_role = matched.role
                prov["assigned_officer"] = new_officer
                if new_officer.startswith("role:"):
                    rk = new_officer.split(":", 1)[1].strip().lower()
                    if rk in DOMAIN_ADMIN_PROFILES and not dom:
                        routed_domain = DOMAIN_ADMIN_PROFILES[rk][0]
                prov["assigned_officer_label"] = new_officer_label
                if new_role:
                    prov["assigned_role"] = new_role
                else:
                    prov.pop("assigned_role", None)
            else:
                prov.pop("assigned_officer", None)
                prov.pop("assigned_officer_label", None)
                prov.pop("assigned_role", None)
            if new_dept:
                prov["assigned_department"] = new_dept
            else:
                prov.pop("assigned_department", None)
            prov["assigned_by"] = scope.actor_ref
            prov["assigned_at"] = now_utc.isoformat()
            event_type = "admin_assigned"
            if routed_domain:
                await session.execute(
                    text("UPDATE public.grievances SET provenance_json = :pj, domain_id = :dom WHERE grievance_id = :gid"),
                    {"pj": json.dumps(prov), "dom": routed_domain, "gid": grievance_id},
                )
            else:
                await session.execute(
                    text("UPDATE public.grievances SET provenance_json = :pj WHERE grievance_id = :gid"),
                    {"pj": json.dumps(prov), "gid": grievance_id},
                )
            if new_officer:
                dept_suffix = f" ({new_dept})" if new_dept else ""
                route_suffix = f" and routed to {routed_domain}" if routed_domain else ""
                msg = f"Grievance assigned to {new_officer_label}{dept_suffix}{route_suffix}."
            else:
                msg = "Grievance assignment cleared."
        elif payload.action == "update_status":
            target = (payload.new_status or "").strip().lower()
            if target not in ALLOWED_TRANSITION_STATUSES:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Unsupported status '{payload.new_status}'.",
                )
            if not is_transition_valid(current_status, target):
                allowed = sorted(VALID_TRANSITIONS.get(current_status.strip().lower(), frozenset()))
                allowed_desc = ", ".join(allowed) if allowed else "none"
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"Invalid status transition from '{current_status}' to '{target}'. "
                        f"Allowed transitions from '{current_status}': {allowed_desc}."
                    ),
                )
            new_status = target
            event_type = "admin_status_updated"
            await session.execute(
                text("UPDATE public.grievances SET status = :st WHERE grievance_id = :gid"),
                {"st": new_status, "gid": grievance_id},
            )
            await session.execute(
                text(
                    "INSERT INTO public.grievance_status_events "
                    "(conversation_id, grievance_id, from_state, to_state, reason, created_at) "
                    "VALUES (:cid, :gid, :fs, :ts, :rsn, :now)"
                ),
                {
                    "cid": str(row["conversation_id"]),
                    "gid": grievance_id,
                    "fs": current_status,
                    "ts": new_status,
                    "rsn": justification,
                    "now": now_utc,
                },
            )
            msg = f"Status updated from '{current_status}' to '{new_status}'."
        elif payload.action == "reassign_department":
            target_dept = (payload.target_department or "").strip().upper()
            target_dom = (payload.target_domain or "").strip().upper() or None
            if not target_dept and target_dom:
                target_dept = target_dom
            if not target_dept:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="target_department or target_domain is required.",
                )
            if target_dom is None and target_dept in ALL_CIPHER_DOMAINS:
                target_dom = target_dept

            prov_raw = row.get("provenance_json") if "provenance_json" in row else None
            prov_obj = _extract_provenance_meta(prov_raw)
            prov_obj["assigned_department"] = target_dept
            prov_obj["reassigned_by"] = scope.actor_ref
            prov_obj["reassigned_at"] = now_utc.isoformat()

            if target_dom and target_dom in ALL_CIPHER_DOMAINS:
                is_restr = bool(row["sensitivity_flag"]) or (target_dom in RESTRICTED_DOMAINS)
                await session.execute(
                    text(
                        "UPDATE public.grievances "
                        "SET domain_id = :dom, sensitivity_flag = :sens, provenance_json = :pj "
                        "WHERE grievance_id = :gid"
                    ),
                    {
                        "dom": target_dom,
                        "sens": is_restr,
                        "pj": json.dumps(prov_obj),
                        "gid": grievance_id,
                    },
                )
            else:
                await session.execute(
                    text("UPDATE public.grievances SET provenance_json = :pj WHERE grievance_id = :gid"),
                    {"pj": json.dumps(prov_obj), "gid": grievance_id},
                )
            out_assigned_department = target_dept
            event_type = "admin_department_reassigned"
            msg = f"Reassigned to department '{target_dept}'."

        if payload.action == "override_priority" or payload.override_priority is not None:
            if payload.override_priority is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="override_priority ('P1'|'P2'|'P3'|'P4') is required.",
                )
            target_prio = payload.override_priority
            new_score = PRIORITY_OVERRIDE_SCORES[target_prio]
            override_tag = f"TIER3_HITL_OVERRIDE:{scope.actor_ref}"
            updated_reasons = list(
                dict.fromkeys([*existing_reasons, override_tag, f"TIER3_PRIORITY_{target_prio}"])
            )
            dialect = session.get_bind().dialect.name if session.get_bind() is not None else "postgresql"
            reasons_expr = "CAST(:pr AS jsonb)" if dialect == "postgresql" else ":pr"
            await session.execute(
                text(
                    f"UPDATE public.grievances SET priority_score = :ps, priority_reasons = {reasons_expr} "
                    "WHERE grievance_id = :gid"
                ),
                {"ps": new_score, "pr": json.dumps(updated_reasons), "gid": grievance_id},
            )
            out_priority = target_prio
            out_priority_score = new_score
            out_priority_reasons = updated_reasons
            if payload.action == "override_priority":
                event_type = "admin_priority_override"
                msg = f"Priority overridden to '{target_prio}' (score={new_score}) by {scope.actor_ref}."

        await session.execute(
            text(
                "INSERT INTO public.audit_events "
                "(event_type, conversation_id, grievance_id, actor_ref, details_json, created_at) "
                "VALUES (:et, :cid, :gid, :ar, :dj, :now)"
            ),
            {
                "et": event_type,
                "cid": str(row["conversation_id"]),
                "gid": grievance_id,
                "ar": scope.actor_ref,
                "dj": json.dumps(
                    {
                        "action": payload.action,
                        "from_status": current_status,
                        "to_status": new_status,
                        "from_officer": prev_officer,
                        "to_officer": new_officer,
                        "from_department": prev_dept,
                        "to_department": new_dept,
                        "reason": payload.reason,
                    }
                ),
                "now": now_utc,
            },
        )
        await session.commit()
        invalidate_dashboard_caches()
        invalidate_admin_dashboard_cache()

        return AdminTriageActionResponse(
            grievance_id=grievance_id,
            action=payload.action,
            status=new_status,
            human_review_required=new_hr,
            assigned_officer=new_officer,
            assigned_officer_label=new_officer_label,
            assigned_role=new_role,
            assigned_department=out_assigned_department or new_dept,
            actor_ref=scope.actor_ref,
            audit_event_recorded=True,
            executed_at=now_utc,
            message=msg,
            priority=out_priority,
            priority_score=out_priority_score,
            priority_reasons=out_priority_reasons,
        )

    async def execute_bulk_triage(
        self,
        session: AsyncSession,
        scope: AdminScope,
        payload: AdminBulkTriageRequest,
        settings: Any = None,
    ) -> AdminBulkTriageResponse:
        """Execute safe bulk acknowledge / non-terminal status update / District-Admin assign."""
        if payload.action == "update_status" and (payload.new_status or "").strip().lower() in TERMINAL_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Terminal statuses (resolved/closed) require individual case verification.",
            )
        if payload.action == "assign_admin" and scope.role not in DISTRICT_ADMIN_ROLES:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only District Administrators may bulk-assign grievances.",
            )
        results: list[dict[str, Any]] = []
        ok = 0
        fail = 0
        for gid in dict.fromkeys(g.strip() for g in payload.grievance_ids if g.strip()):
            try:
                res = await self.execute_triage_action(
                    session,
                    scope,
                    gid,
                    AdminTriageActionRequest(
                        action=payload.action,
                        new_status=payload.new_status,
                        assigned_officer=payload.assigned_officer,
                        assigned_department=payload.assigned_department,
                        reason=payload.reason,
                    ),
                    settings=settings,
                )
                ok += 1
                results.append({"grievance_id": gid, "ok": True, "status": res.status, "message": res.message})
            except Exception as exc:
                fail += 1
                results.append({"grievance_id": gid, "ok": False, "error": getattr(exc, "detail", str(exc))})
        invalidate_dashboard_caches()
        return AdminBulkTriageResponse(
            requested=len(results),
            succeeded=ok,
            failed=fail,
            results=results,
        )
