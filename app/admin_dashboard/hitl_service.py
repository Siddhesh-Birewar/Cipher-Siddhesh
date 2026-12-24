"""Authoritative HITL detail, clearance validation, and transactional approval continuation service.

Strictly preserves the Administrator HITL-only privacy boundary:
- Never exposes raw grievance descriptions, citizen names, citizen emails, or evidence files.
- Always reads policy status, reason codes, and allowed actions from public.policy_decisions.
- Never substitutes developer_execution_events.status for policy_decisions.decision.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin_dashboard.authz import AdminScope
from app.classification.four_category import SUBCATEGORIES_BY_PRIMARY
from app.governance.security import record_audit_event
from app.policy.authority_policy import POLICY_VERSION


def _slug_sub(label: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", (label or "").strip().upper()).strip("_")


def parse_hitl_reclassification_instruction(rationale: str) -> dict[str, str | None] | None:
    """Deterministically extract an authoritative category/subcategory directive from HITL rationale.

    Never invents categories or departments — only matches codes present in SUBCATEGORIES_BY_PRIMARY.
    """
    text_up = (rationale or "").upper()
    if not text_up.strip():
        return None
    if not re.search(
        r"\b(?:PUT|MOVE|RECLASSIF\w*|ASSIGN|ROUTE|SET|CHANGE|PLACE|CLASSIF\w*|SWITCH|TRANSFER)\b",
        text_up,
    ):
        return None

    sub_pairs: list[tuple[str, str]] = []
    for prim, subs in SUBCATEGORIES_BY_PRIMARY.items():
        for s in subs:
            code = _slug_sub(s)
            if code:
                sub_pairs.append((code, prim))
    sub_pairs.sort(key=lambda pair: len(pair[0]), reverse=True)
    for code, prim in sub_pairs:
        if re.search(rf"(?<![A-Z0-9_]){re.escape(code)}(?![A-Z0-9_])", text_up):
            return {"target_domain": prim, "target_subcategory": code, "matched_token": code}

    for prim in sorted(SUBCATEGORIES_BY_PRIMARY.keys(), key=len, reverse=True):
        if re.search(rf"(?<![A-Z0-9_]){re.escape(prim)}(?![A-Z0-9_])", text_up):
            return {"target_domain": prim, "target_subcategory": None, "matched_token": prim}
    return None

SENSITIVE_DOMAINS: frozenset[str] = frozenset({"WOMEN_SAFETY", "CHILD_SAFETY"})

PERMITTED_HITL_DECISIONS: dict[str, str] = {
    "APPROVE_PROPOSED_ACTION": "APPROVED_BY_HUMAN",
    "REJECT_PROPOSED_ACTION": "REJECTED_BY_HUMAN",
    "REQUEST_CLARIFICATION": "CLARIFICATION_REQUIRED",
    "REQUEST_REEVALUATION": "REPROCESSING_REQUESTED",
    "ESCALATE": "ESCALATED",
}

ACTIVE_HITL_RUN_STATUSES: tuple[str, ...] = (
    "AWAITING_HUMAN",
    "HUMAN_REVIEW",
    "REVIEW_REQUIRED",
    "CLARIFICATION_REQUIRED",
    "ESCALATED",
    "BLOCKED",
)


def _safe_json_load(raw: Any, default: Any) -> Any:
    if raw is None:
        return default
    if isinstance(raw, (list, dict)):
        return raw
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return default


def _iso(val: Any) -> str:
    return val.isoformat() if hasattr(val, "isoformat") else str(val)


def _as_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in {"true", "1", "yes", "t"}


async def _fetch_latest_policy_decision(
    session: AsyncSession,
    grievance_id: str | None,
) -> dict[str, Any] | None:
    if not grievance_id:
        return None
    row = (
        await session.execute(
            text(
                """
                SELECT decision_id, grievance_id, trace_id, decision, policy_version,
                       category_master_version, sensitive, identity_hiding,
                       human_review_required, allowed_actions_json, blocked_actions_json,
                       required_obligations_json, reason_codes_json, decision_rationale,
                       created_at
                FROM public.policy_decisions
                WHERE grievance_id = :gid
                ORDER BY created_at DESC
                LIMIT 1
                """
            ),
            {"gid": grievance_id},
        )
    ).mappings().first()
    return dict(row) if row else None


async def _fetch_classification_metadata(
    session: AsyncSession,
    execution_id: str,
) -> dict[str, Any]:
    """Read strictly sanitized classification confidence/reason from execution events."""
    meta: dict[str, Any] = {
        "classification_confidence": None,
        "classification_reason_codes": [],
        "human_review_from_classification": False,
        "corrective_reason": None,
    }
    ev_rows = (
        await session.execute(
            text(
                """
                SELECT stage, event_type, sanitized_output_json
                FROM public.developer_execution_events
                WHERE execution_id = :eid
                  AND stage IN ('classification', 'master_orchestration')
                ORDER BY sequence_no DESC
                LIMIT 12
                """
            ),
            {"eid": execution_id},
        )
    ).mappings().all()

    for ev in ev_rows:
        out = _safe_json_load(ev["sanitized_output_json"], {})
        if not isinstance(out, dict):
            continue
        if ev["stage"] == "classification":
            clf = out.get("classification") if isinstance(out.get("classification"), dict) else out
            if isinstance(clf, dict):
                if meta["classification_confidence"] is None:
                    for key in ("classification_confidence", "confidence", "confidence_score"):
                        val = clf.get(key)
                        if isinstance(val, (int, float)) and not isinstance(val, bool):
                            meta["classification_confidence"] = float(val)
                            break
                if clf.get("human_review_required") is True:
                    meta["human_review_from_classification"] = True
                rcs = clf.get("reason_codes")
                if isinstance(rcs, list) and not meta["classification_reason_codes"]:
                    meta["classification_reason_codes"] = [str(c) for c in rcs[:10]]
        if ev["event_type"] == "corrective_hitl_transition" and out.get("reason"):
            meta["corrective_reason"] = str(out["reason"])[:300]
    return meta


async def _fetch_grievance_flags(
    session: AsyncSession,
    grievance_id: str | None,
) -> dict[str, Any] | None:
    """Fetch only non-PII grievance status and classification/sensitivity flags."""
    if not grievance_id:
        return None
    row = (
        await session.execute(
            text(
                """
                SELECT grievance_id, status, domain_id, subgroup_id,
                       classification_status, human_review_required, sensitivity_flag
                FROM public.grievances
                WHERE grievance_id = :gid
                LIMIT 1
                """
            ),
            {"gid": grievance_id},
        )
    ).mappings().first()
    return dict(row) if row else None


async def _fetch_existing_work_order(
    session: AsyncSession,
    grievance_id: str | None,
) -> dict[str, Any] | None:
    if not grievance_id:
        return None
    row = (
        await session.execute(
            text(
                """
                SELECT work_order_id, grievance_id, department_code, assigned_officer_id,
                       status, priority, policy_decision_id, created_at
                FROM public.cipher_work_orders
                WHERE grievance_id = :gid
                ORDER BY created_at DESC
                LIMIT 1
                """
            ),
            {"gid": grievance_id},
        )
    ).mappings().first()
    if row is None:
        return None
    return {
        "work_order_id": str(row["work_order_id"]),
        "department_code": row["department_code"],
        "assigned_officer_id": row["assigned_officer_id"],
        "status": str(row["status"]),
        "priority": str(row["priority"]),
        "policy_decision_id": row["policy_decision_id"],
        "created_at": _iso(row["created_at"]),
    }


async def resolve_department_and_officer(
    session: AsyncSession,
    *,
    domain: str,
    needs_sensitive: bool,
    incident_location: str | None = None,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Resolve approved department and eligible officers using CIPHER's authoritative registries."""
    from app.orchestrator.jurisdiction import is_jurisdiction_eligible, resolve_incident_jurisdiction

    eff_domain = (domain or "").strip().upper()
    inc_jur = resolve_incident_jurisdiction(incident_location) if incident_location is not None else None
    recommended_dept: dict[str, Any] | None = None
    domain_matched_depts = 0
    eligible_officers: list[dict[str, Any]] = []
    ineligible_count = 0
    jur_rejected_officers = 0

    try:
        d_rows = (
            await session.execute(
                text(
                    """
                    SELECT department_code, department_name, supported_domains_json, jurisdiction_scope
                    FROM public.cipher_departments
                    WHERE is_active = TRUE AND approval_status = 'APPROVED'
                    ORDER BY department_code ASC
                    """
                )
            )
        ).mappings().all()
        for dr in d_rows:
            doms = _safe_json_load(dr["supported_domains_json"], [])
            doms_upper = {str(x).upper() for x in doms} if isinstance(doms, list) else set()
            if not (eff_domain and eff_domain in doms_upper):
                continue
            domain_matched_depts += 1
            if inc_jur is not None:
                jur_ok, _jr = is_jurisdiction_eligible(inc_jur, dr["jurisdiction_scope"])
                if not jur_ok:
                    continue
            recommended_dept = {
                "department_code": str(dr["department_code"]),
                "department_name": str(dr["department_name"]),
                "jurisdiction_scope": str(dr["jurisdiction_scope"]),
            }
            break
    except Exception:
        recommended_dept = None

    dept_code = recommended_dept["department_code"] if recommended_dept else None
    try:
        o_rows = (
            await session.execute(
                text(
                    """
                    SELECT officer_id, display_name, department_code, allowed_domains_json,
                           jurisdiction_scope, sensitive_clearance, capacity_limit
                    FROM public.cipher_officers
                    WHERE is_active = TRUE AND approval_status = 'APPROVED'
                    ORDER BY officer_id ASC
                    """
                )
            )
        ).mappings().all()
        for off in o_rows:
            off_doms = _safe_json_load(off["allowed_domains_json"], [])
            off_doms_upper = {str(x).upper() for x in off_doms} if isinstance(off_doms, list) else set()
            domain_ok = (not eff_domain) or (eff_domain in off_doms_upper)
            dept_ok = (not dept_code) or (off["department_code"] == dept_code)
            sens_ok = (not needs_sensitive) or _as_bool(off["sensitive_clearance"])
            jur_ok = True
            if inc_jur is not None and domain_ok and dept_ok:
                jur_ok, _jr = is_jurisdiction_eligible(inc_jur, off["jurisdiction_scope"])
                if not jur_ok:
                    jur_rejected_officers += 1
            if domain_ok and dept_ok and sens_ok and jur_ok:
                eligible_officers.append(
                    {
                        "officer_id": str(off["officer_id"]),
                        "display_name": str(off["display_name"]),
                        "department_code": off["department_code"],
                        "jurisdiction_scope": str(off["jurisdiction_scope"]),
                        "sensitive_clearance": _as_bool(off["sensitive_clearance"]),
                        "capacity_limit": off["capacity_limit"],
                    }
                )
            else:
                ineligible_count += 1
    except Exception:
        eligible_officers = []

    no_eligible_jur = (
        inc_jur is not None
        and ((recommended_dept is None and domain_matched_depts > 0) or (not eligible_officers and jur_rejected_officers > 0))
    )
    assignment_status = (
        "ELIGIBLE_FOUND"
        if eligible_officers and recommended_dept is not None
        else ("NO_ELIGIBLE_JURISDICTION" if no_eligible_jur else "NO_ELIGIBLE_OFFICER")
    )
    officer_eligibility = {
        "eligible_count": len(eligible_officers),
        "ineligible_count": ineligible_count,
        "recommended_officer": eligible_officers[0] if eligible_officers else None,
        "eligible_officers": eligible_officers[:10],
        "sensitive_clearance_required": needs_sensitive,
        "incident_jurisdiction": inc_jur,
        "assignment_status": assignment_status,
    }
    return recommended_dept, officer_eligibility


def _requires_sensitive_clearance(
    domain: str,
    policy_row: dict[str, Any] | None,
    grievance_row: dict[str, Any] | None,
) -> bool:
    if (domain or "").strip().upper() in SENSITIVE_DOMAINS:
        return True
    if policy_row and _as_bool(policy_row.get("sensitive")):
        return True
    if grievance_row and _as_bool(grievance_row.get("sensitivity_flag")):
        return True
    return False


async def fetch_hitl_task_detail(
    session: AsyncSession,
    execution_id: str,
    scope: AdminScope,
) -> dict[str, Any]:
    """Return strictly sanitized HITL detail backed by authoritative public.policy_decisions."""
    run = (
        await session.execute(
            text(
                """
                SELECT execution_id, grievance_id, trace_id, status, primary_domain,
                       subcategory, channel, provider_name, model_name, created_at, updated_at
                FROM public.developer_execution_runs
                WHERE execution_id = :eid
                """
            ),
            {"eid": execution_id},
        )
    ).mappings().first()
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="HITL task not found.")

    dom = str(run["primary_domain"] or "").strip().upper()
    if dom and not scope.can_access_domain(dom):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this domain.")

    grievance_id = str(run["grievance_id"]) if run["grievance_id"] else None
    policy = await _fetch_latest_policy_decision(session, grievance_id)
    grievance = await _fetch_grievance_flags(session, grievance_id)
    clf_meta = await _fetch_classification_metadata(session, execution_id)
    work_order = await _fetch_existing_work_order(session, grievance_id)

    eff_dom = dom or str((grievance or {}).get("domain_id") or "").strip().upper()
    needs_sensitive = _requires_sensitive_clearance(eff_dom, policy, grievance)
    recommended_dept, officer_eligibility = await resolve_department_and_officer(
        session,
        domain=eff_dom,
        needs_sensitive=needs_sensitive,
    )

    # Detect missing or conflicting records cleanly (never fabricate policy status)
    conflicts: list[str] = []
    if not grievance_id:
        conflicts.append("MISSING_GRIEVANCE_LINK")
    elif grievance is None:
        conflicts.append("GRIEVANCE_RECORD_NOT_FOUND")
    if policy is None:
        conflicts.append("MISSING_POLICY_DECISION")
    elif run["trace_id"] and policy.get("trace_id") and str(run["trace_id"]) != str(policy.get("trace_id")):
        conflicts.append("TRACE_ID_MISMATCH_BETWEEN_RUN_AND_POLICY")

    if policy is not None:
        policy_status = str(policy["decision"])
        policy_decision_id: str | None = str(policy["decision_id"])
        policy_version: str | None = str(policy["policy_version"])
        policy_reason_codes = [str(c) for c in _safe_json_load(policy.get("reason_codes_json"), [])]
        policy_allowed_actions = [str(a) for a in _safe_json_load(policy.get("allowed_actions_json"), [])]
        policy_blocked_actions = [str(a) for a in _safe_json_load(policy.get("blocked_actions_json"), [])]
        policy_required_obligations = [str(o) for o in _safe_json_load(policy.get("required_obligations_json"), [])]
        human_review_required = (
            _as_bool(policy.get("human_review_required"))
            or clf_meta["human_review_from_classification"]
            or str(run["status"]).upper() in set(ACTIVE_HITL_RUN_STATUSES)
        )
        reason_summary = (
            clf_meta["corrective_reason"]
            or str(policy.get("decision_rationale") or "")[:300]
            or f"Execution entered {run['status']} requiring authorized human decision."
        )
    else:
        policy_status = "MISSING_POLICY_DECISION"
        policy_decision_id = None
        policy_version = None
        policy_reason_codes = []
        policy_allowed_actions = []
        policy_blocked_actions = []
        policy_required_obligations = []
        human_review_required = (
            clf_meta["human_review_from_classification"]
            or str(run["status"]).upper() in set(ACTIVE_HITL_RUN_STATUSES)
        )
        reason_summary = (
            clf_meta["corrective_reason"]
            or f"Execution entered {run['status']} without a persisted policy_decisions record; review required."
        )

    # Combine authoritative policy reason codes with any classification-stage codes without duplicates
    combined_reason_codes = list(
        dict.fromkeys([*policy_reason_codes, *clf_meta["classification_reason_codes"]])
    )

    return {
        "task_id": f"hitl-{str(run['execution_id'])[:12]}",
        "execution_id": str(run["execution_id"]),
        "grievance_status": str(grievance["status"]) if grievance else None,
        "review_status": str(run["status"]),
        "primary_domain": eff_dom or "UNCLASSIFIED",
        "subcategory": run["subcategory"],
        "responsible_agent": "MASTER",
        "reason_summary": reason_summary,
        "policy_decision_id": policy_decision_id,
        "policy_version": policy_version,
        "policy_status": policy_status,
        "policy_reason_codes": policy_reason_codes,
        "policy_allowed_actions": policy_allowed_actions,
        "policy_blocked_actions": policy_blocked_actions,
        "policy_required_obligations": policy_required_obligations,
        "classification_reason_codes": combined_reason_codes,
        "classification_confidence": clf_meta["classification_confidence"],
        "human_review_required": human_review_required,
        "sensitive_clearance_required": needs_sensitive,
        "actor_has_sensitive_clearance": bool(scope.sensitive_clearance),
        "recommended_department": recommended_dept,
        "officer_eligibility": officer_eligibility,
        "existing_work_order": work_order,
        "record_conflict": bool(conflicts),
        "record_conflicts": conflicts,
        "permitted_decisions": list(PERMITTED_HITL_DECISIONS.keys()),
        "created_at": _iso(run["created_at"]),
        "updated_at": _iso(run["updated_at"]),
        "pii_redacted": True,
    }


async def process_hitl_decision(
    session: AsyncSession,
    *,
    execution_id: str,
    decision_key: str,
    rationale: str,
    scope: AdminScope,
) -> dict[str, Any]:
    """Transactionally validate, persist, and continue an authorized HITL decision.

    Guarantees:
    - Domain & sensitive-clearance enforcement before any write.
    - Idempotent replay without duplicate work orders or audit rows.
    - Approval resolves department/officer eligibility, creates a cipher_work_orders row
      when department business rules apply, and updates grievance + execution statuses atomically.
    - Rejection, clarification, and escalation NEVER create work orders.
    """
    if decision_key not in PERMITTED_HITL_DECISIONS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported HITL decision. Permitted: {sorted(PERMITTED_HITL_DECISIONS.keys())}",
        )

    new_status = PERMITTED_HITL_DECISIONS[decision_key]
    clean_rationale = (rationale or "").strip()[:500]
    now_utc = datetime.now(timezone.utc)

    run = (
        await session.execute(
            text(
                """
                SELECT execution_id, grievance_id, conversation_id, trace_id, status,
                       primary_domain, subcategory, preferred_language
                FROM public.developer_execution_runs
                WHERE execution_id = :eid
                """
            ),
            {"eid": execution_id},
        )
    ).mappings().first()
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="HITL task not found.")

    dom = str(run["primary_domain"] or "").strip().upper()
    if dom and not scope.can_access_domain(dom):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this domain.")

    grievance_id = str(run["grievance_id"]) if run["grievance_id"] else None
    prev_status = str(run["status"])
    policy = await _fetch_latest_policy_decision(session, grievance_id)
    grievance = await _fetch_grievance_flags(session, grievance_id)
    eff_dom = dom or str((grievance or {}).get("domain_id") or "").strip().upper()

    needs_sensitive = _requires_sensitive_clearance(eff_dom, policy, grievance)
    if needs_sensitive and not scope.sensitive_clearance:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "SENSITIVE_CLEARANCE_REQUIRED",
                "message": "This HITL task involves a sensitive case and requires sensitive clearance.",
                "domain": eff_dom,
            },
        )

    # Idempotency guard: return existing state and work order without duplicate writes
    existing_wo = await _fetch_existing_work_order(session, grievance_id)
    if prev_status.upper() == new_status.upper():
        return {
            "confirmed": True,
            "idempotent_replay": True,
            "execution_id": execution_id,
            "previous_status": prev_status,
            "new_status": new_status,
            "grievance_status": str(grievance["status"]) if grievance else None,
            "decision": decision_key,
            "decided_by": scope.actor_ref,
            "decided_at": now_utc.isoformat(),
            "policy_decision_id": str(policy["decision_id"]) if policy else None,
            "policy_status": str(policy["decision"]) if policy else "MISSING_POLICY_DECISION",
            "work_order_id": existing_wo["work_order_id"] if existing_wo else None,
            "work_order_status": existing_wo["status"] if existing_wo else None,
            "department_code": existing_wo["department_code"] if existing_wo else None,
            "assigned_officer_id": existing_wo["assigned_officer_id"] if existing_wo else None,
            "resumed": False,
            "resumption_status": prev_status,
        }

    # For APPROVAL, validate persisted policy decision exists (fail closed if missing)
    if decision_key == "APPROVE_PROPOSED_ACTION" and policy is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "MISSING_POLICY_DECISION",
                "message": "Cannot approve proposed action without an authoritative policy_decisions record.",
            },
        )

    work_order_id: str | None = existing_wo["work_order_id"] if existing_wo else None
    work_order_status: str | None = existing_wo["status"] if existing_wo else None
    dept_code: str | None = existing_wo["department_code"] if existing_wo else None
    assigned_officer_id: str | None = existing_wo["assigned_officer_id"] if existing_wo else None
    new_grievance_status: str | None = str(grievance["status"]) if grievance else None
    instruction_applied: dict[str, Any] | None = None

    try:
        # Agentic HITL instruction interpreter: honor explicit authorized reclassification
        # directives written by the admin in the rationale BEFORE routing & work-order creation.
        if decision_key in {"APPROVE_PROPOSED_ACTION", "REQUEST_REEVALUATION"}:
            parsed_dir = parse_hitl_reclassification_instruction(clean_rationale)
            if parsed_dir is not None:
                target_dom = str(parsed_dir["target_domain"])
                target_sub = parsed_dir.get("target_subcategory")
                if not scope.can_access_domain(target_dom):
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail=f"Not authorized to reclassify grievance into domain '{target_dom}'.",
                    )
                prev_dom = eff_dom
                prev_sub = str(run["subcategory"] or "") or None
                new_sens = target_dom in SENSITIVE_DOMAINS
                eff_dom = target_dom
                needs_sensitive = new_sens
                if grievance_id:
                    await session.execute(
                        text(
                            "UPDATE public.grievances "
                            "SET domain_id = :dom, subgroup_id = :sub, sensitivity_flag = :sens "
                            "WHERE grievance_id = :gid"
                        ),
                        {"dom": target_dom, "sub": target_sub, "sens": new_sens, "gid": grievance_id},
                    )
                await session.execute(
                    text(
                        "UPDATE public.developer_execution_runs "
                        "SET primary_domain = :dom, subcategory = :sub, updated_at = :ts "
                        "WHERE execution_id = :eid"
                    ),
                    {"dom": target_dom, "sub": target_sub, "ts": now_utc, "eid": execution_id},
                )
                instruction_applied = {
                    "action": "RECLASSIFY",
                    "matched_token": parsed_dir["matched_token"],
                    "previous_domain": prev_dom,
                    "previous_subcategory": prev_sub,
                    "new_domain": target_dom,
                    "new_subcategory": target_sub,
                }
                await record_audit_event(
                    session,
                    event_type="hitl_instruction_interpreted",
                    grievance_id=grievance_id,
                    actor_ref=scope.actor_ref,
                    details={
                        "execution_id": execution_id,
                        "rationale": clean_rationale,
                        **instruction_applied,
                    },
                )

        if decision_key == "APPROVE_PROPOSED_ACTION":
            inc_location = str(grievance["location"]) if (grievance and grievance.get("location")) else None
            rec_dept, off_elig = await resolve_department_and_officer(
                session,
                domain=eff_dom,
                needs_sensitive=needs_sensitive,
                incident_location=inc_location,
            )
            rec_officer = off_elig.get("recommended_officer")
            jur_status = str(off_elig.get("assignment_status") or "")
            if existing_wo is None and grievance_id and rec_dept is not None and jur_status != "NO_ELIGIBLE_JURISDICTION":
                dept_code = rec_dept["department_code"]
                assigned_officer_id = rec_officer["officer_id"] if rec_officer else None
                work_order_id = f"wo-{uuid.uuid4().hex[:14]}"
                work_order_status = "OPEN"
                wo_title = f"HITL Approved Action — {eff_dom}"
                wo_desc = (
                    f"Authorized HITL approval for execution {execution_id} "
                    f"(policy {policy['decision_id']}: {policy['decision']})."
                )
                await session.execute(
                    text(
                        """
                        INSERT INTO public.cipher_work_orders (
                            work_order_id, grievance_id, department_code, assigned_officer_id,
                            title, description, priority, status, created_by,
                            policy_decision_id, trace_id, created_at, updated_at
                        ) VALUES (
                            :wid, :gid, :dc, :oid, :ttl, :desc, :prio, 'OPEN', :by,
                            :pdid, :tid, :now, :now
                        )
                        """
                    ),
                    {
                        "wid": work_order_id,
                        "gid": grievance_id,
                        "dc": dept_code,
                        "oid": assigned_officer_id,
                        "ttl": wo_title,
                        "desc": wo_desc,
                        "prio": "P2" if needs_sensitive else "P3",
                        "by": scope.actor_ref,
                        "pdid": str(policy["decision_id"]) if policy else None,
                        "tid": run["trace_id"],
                        "now": now_utc,
                    },
                )
                new_grievance_status = "assigned" if assigned_officer_id else "approved"
            elif existing_wo is None and jur_status == "NO_ELIGIBLE_JURISDICTION":
                # Never assign or create a work order for an out-of-jurisdiction department/officer.
                dept_code = None
                assigned_officer_id = None
                work_order_id = None
                work_order_status = "NO_ELIGIBLE_JURISDICTION"
                new_status = "AWAITING_HUMAN"
                new_grievance_status = "human_review_required"
            elif existing_wo is None:
                work_order_status = "PENDING_DEPARTMENT_CONFIG"
                new_grievance_status = "approved"
            else:
                new_grievance_status = "assigned" if assigned_officer_id else "approved"

            if grievance_id:
                await session.execute(
                    text("UPDATE public.grievances SET status = :gs WHERE grievance_id = :gid"),
                    {"gs": new_grievance_status, "gid": grievance_id},
                )

        elif decision_key == "REJECT_PROPOSED_ACTION":
            # Never create work orders on rejection
            new_grievance_status = "rejected"
            if grievance_id:
                await session.execute(
                    text("UPDATE public.grievances SET status = :gs WHERE grievance_id = :gid"),
                    {"gs": new_grievance_status, "gid": grievance_id},
                )

        elif decision_key == "REQUEST_CLARIFICATION":
            # Keep task in reviewable state; never create work orders
            new_grievance_status = "clarification_required"
            if grievance_id:
                await session.execute(
                    text("UPDATE public.grievances SET status = :gs WHERE grievance_id = :gid"),
                    {"gs": new_grievance_status, "gid": grievance_id},
                )

        # Update execution run status
        await session.execute(
            text(
                "UPDATE public.developer_execution_runs SET status = :st, updated_at = :ts "
                "WHERE execution_id = :eid"
            ),
            {"st": new_status, "ts": now_utc, "eid": execution_id},
        )

        # Record authoritative audit event inside the same transaction
        await record_audit_event(
            session,
            event_type="hitl_human_decision_recorded",
            grievance_id=grievance_id,
            actor_ref=scope.actor_ref,
            details={
                "execution_id": execution_id,
                "previous_status": prev_status,
                "new_status": new_status,
                "grievance_status": new_grievance_status,
                "decision": decision_key,
                "rationale": clean_rationale,
                "policy_decision_id": str(policy["decision_id"]) if policy else None,
                "policy_status": str(policy["decision"]) if policy else "MISSING_POLICY_DECISION",
                "policy_version": POLICY_VERSION,
                "actor_role": scope.role,
                "department_code": dept_code,
                "assigned_officer_id": assigned_officer_id,
                "work_order_id": work_order_id,
                "jurisdiction_scope": scope.jurisdiction_scope,
            },
        )

        # Persist Developer Observatory hitl_review event atomically in the SAME transaction
        # so pooled-connection drops after commit can never lose the decision event.
        max_seq = (
            await session.execute(
                text(
                    "SELECT COALESCE(MAX(sequence_no), 0) "
                    "FROM public.developer_execution_events WHERE execution_id = :eid"
                ),
                {"eid": execution_id},
            )
        ).scalar() or 0
        await session.execute(
            text(
                """
                INSERT INTO public.developer_execution_events (
                    event_id, execution_id, grievance_id, sequence_no, created_at,
                    stage, agent_name, event_type, status, sanitized_output_json
                ) VALUES (
                    :evid, :eid, :gid, :seq, :now,
                    'hitl_review', 'ADMIN_HITL', 'hitl_human_decision_recorded', :st, :out
                )
                """
            ),
            {
                "evid": f"ev-{uuid.uuid4().hex[:14]}",
                "eid": execution_id,
                "gid": grievance_id,
                "seq": int(max_seq) + 1,
                "now": now_utc,
                "st": new_status,
                "out": json.dumps(
                    {
                        "decision": decision_key,
                        "previous_status": prev_status,
                        "new_status": new_status,
                        "grievance_status": new_grievance_status,
                        "policy_decision_id": str(policy["decision_id"]) if policy else None,
                        "work_order_id": work_order_id,
                        "department_code": dept_code,
                        "assigned_officer_id": assigned_officer_id,
                        "decided_by": scope.actor_ref,
                        "rationale": clean_rationale,
                        "instruction_applied": instruction_applied,
                    }
                ),
            },
        )
    except HTTPException:
        await session.rollback()
        raise
    except Exception:
        await session.rollback()
        raise

    return {
        "confirmed": True,
        "idempotent_replay": False,
        "execution_id": execution_id,
        "previous_status": prev_status,
        "new_status": new_status,
        "grievance_status": new_grievance_status,
        "decision": decision_key,
        "instruction_applied": instruction_applied,
        "decided_by": scope.actor_ref,
        "decided_at": now_utc.isoformat(),
        "policy_decision_id": str(policy["decision_id"]) if policy else None,
        "policy_status": str(policy["decision"]) if policy else "MISSING_POLICY_DECISION",
        "work_order_id": work_order_id,
        "work_order_status": work_order_status,
        "department_code": dept_code,
        "assigned_officer_id": assigned_officer_id,
        "_meta": {
            "grievance_id": grievance_id,
            "dom": eff_dom,
            "trace_id": run["trace_id"],
            "subcategory": run["subcategory"],
            "preferred_language": run["preferred_language"] or "English",
            "rationale": clean_rationale,
        },
    }
