"""Central Operations Review backend for authorized cross-department administration.

Security boundary:
- `developer_observer_readonly` is STRICTLY read-only and ALWAYS receives 403 Forbidden
  on any mutation endpoint in this module.
- Mutations require a separately provisioned, explicitly authorized
  `cross_department_admin` (or authorized Admin Portal bearer token via `require_admin_scope`)
  session.
- Reuses `app.admin_dashboard.hitl_service.process_hitl_decision` so every decision runs
  through the exact same OPA, sensitive-clearance, department-scope, atomic audit,
  work-order, and LangGraph continuation guarantees.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin_dashboard.authz import AdminScope, RESTRICTED_DOMAINS, require_admin_scope
from app.admin_dashboard.hitl_service import (
    PERMITTED_HITL_DECISIONS,
    process_hitl_decision,
)
from app.config import Settings
from app.developer_observatory.auth import (
    DeveloperPrincipal,
    require_developer_observer,
)
from app.developer_observatory.redaction import redact_payload

central_router = APIRouter(prefix="/api/v1/developer/central-review", tags=["central-operations-review"])

CENTRAL_ADMIN_COOKIE = "cipher_central_admin_token"
CENTRAL_ADMIN_ROLES = frozenset({"cross_department_admin", "central_admin", "district_admin", "state_admin", "super_admin"})

# Explicit in-process session store (revoked on logout or expiry; dev-only local mode uses PG too)
_CENTRAL_SESSIONS: dict[str, dict[str, Any]] = {}


class CentralAdminLoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=256)
    password: str = Field(..., min_length=1, max_length=256)


class CentralDecisionRequest(BaseModel):
    decision: str = Field(..., min_length=3, max_length=64)
    rationale: str = Field(..., min_length=3, max_length=500)


class SlaConfigCreateRequest(BaseModel):
    category_code: str = Field(..., min_length=2, max_length=64)
    subcategory_code: str | None = Field(default=None, max_length=96)
    department_code: str = Field(..., min_length=2, max_length=64)
    stage_name: str = Field(default="resolution", min_length=2, max_length=64)
    target_hours: int = Field(..., gt=0, le=8760)
    calendar_mode: str = Field(default="CALENDAR_HOURS", min_length=2, max_length=32)
    at_risk_threshold_pct: float = Field(default=0.75, gt=0.0, lt=1.0)
    imminent_threshold_pct: float = Field(default=0.9, gt=0.0, le=1.0)
    pause_allowed: bool = False
    max_extension_hours: int = Field(default=0, ge=0, le=720)
    source_reference: str = Field(..., min_length=5, max_length=500)


def _safe_json(raw: Any, default: Any) -> Any:
    if raw is None:
        return default
    if isinstance(raw, (list, dict)):
        return raw
    try:
        return json.loads(str(raw))
    except (ValueError, TypeError):
        return default


def _build_admin_scope_from_local(user_row: dict[str, Any]) -> AdminScope:
    role = str(user_row.get("role") or "").strip().lower()
    raw_juris = str(user_row.get("jurisdiction_code") or "").strip() or None
    sensitive = bool(user_row.get("sensitive_clearance", False))
    depts = _safe_json(user_row.get("assigned_departments_json"), [])
    allowed_depts = [str(d).strip().upper() for d in depts if str(d).strip()] if isinstance(depts, list) else []
    allowed_domains: list[str] = ["CYBERCRIME", "ONLINE_FRAUD"]
    if sensitive:
        allowed_domains.extend(["WOMEN_SAFETY", "CHILD_SAFETY"])
    return AdminScope(
        subject=str(user_row["user_id"]),
        email=str(user_row["email"]),
        display_name=str(user_row.get("full_name") or user_row["email"]),
        role=role,
        allowed_domains=tuple(allowed_domains),
        sensitive_clearance=sensitive,
        can_view_restricted_content=sensitive,
        can_view_cross_domain_aggregates=True,
        can_mutate=True,
        is_read_only=False,
        department_code=allowed_depts[0] if allowed_depts else None,
        jurisdiction_scope=raw_juris,
        workspace_slug="central-review",
        profile_label="Cross-Department Administrator" if role == "cross_department_admin" else role.replace("_", " ").title(),
        auth_source="local_dev_auth",
    )


def _resolve_central_scope(request: Request) -> AdminScope | None:
    """Resolve an active separately-authenticated cross_department_admin session."""
    tok = (
        request.cookies.get(CENTRAL_ADMIN_COOKIE)
        or (request.headers.get("X-Central-Admin-Token") or "").strip()
    )
    if not tok:
        return None
    rec = _CENTRAL_SESSIONS.get(tok)
    if not rec:
        return None
    exp: datetime = rec["expires_at"]
    if datetime.now(timezone.utc) >= exp:
        _CENTRAL_SESSIONS.pop(tok, None)
        return None
    return rec["scope"]


@central_router.get("/session")
async def get_central_session(
    request: Request,
    principal: DeveloperPrincipal = Depends(require_developer_observer),
) -> dict[str, Any]:
    """Report whether the caller also holds a separately authenticated cross_department_admin session."""
    scope = _resolve_central_scope(request)
    return {
        "observer_username": principal.username,
        "observer_role": principal.role,
        "central_admin_authenticated": scope is not None,
        "central_admin_email": scope.email if scope else None,
        "central_admin_role": scope.role if scope else None,
        "sensitive_clearance": bool(scope.sensitive_clearance) if scope else False,
        "allowed_domains": list(scope.allowed_domains) if scope else [],
    }


@central_router.post("/auth/login")
async def central_admin_login(
    payload: CentralAdminLoginRequest,
    request: Request,
    response: Response,
    _principal: DeveloperPrincipal = Depends(require_developer_observer),
) -> dict[str, Any]:
    """Authenticate a separately provisioned cross_department_admin account (never elevates developer)."""
    cfg: Settings = request.app.state.settings
    if not cfg.is_local_auth_allowed():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Central admin local login is permitted only in development/test environments. Use Admin Portal SSO.",
        )

    from app.local_auth.service import verify_password

    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")

    async with session_factory() as db:
        row = (
            await db.execute(
                text(
                    "SELECT user_id, email, role, password_hash, is_active "
                    "FROM public.local_auth_users WHERE email = :email"
                ),
                {"email": payload.email.strip().lower()},
            )
        ).mappings().first()

    if row is None or not row["is_active"]:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

    role = str(row["role"] or "").strip().lower()
    if role not in CENTRAL_ADMIN_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account does not have cross-department or admin authorization. Developers cannot self-elevate.",
        )

    if not verify_password(str(row["password_hash"]), payload.password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

    # Resolve real admin clearance/scope from local_auth_users or admin_users; never fabricate higher clearance
    sensitive = False
    juris: str | None = None
    dept_codes: list[str] = []
    async with session_factory() as db:
        try:
            lau = (
                await db.execute(
                    text(
                        "SELECT department_code, jurisdiction_scope, sensitive_clearance, allowed_domains_json "
                        "FROM public.local_auth_users WHERE user_id = :uid LIMIT 1"
                    ),
                    {"uid": row["user_id"]},
                )
            ).mappings().first()
            if lau:
                sensitive = bool(lau.get("sensitive_clearance"))
                juris = str(lau.get("jurisdiction_scope") or "") or None
                if lau.get("department_code"):
                    dept_codes.append(str(lau["department_code"]))
        except Exception:
            pass
        if not sensitive and not dept_codes:
            try:
                adm = (
                    await db.execute(
                        text(
                            "SELECT role, jurisdiction_state, jurisdiction_district, department_code, sensitive_clearance "
                            "FROM public.admin_users WHERE LOWER(email) = :email LIMIT 1"
                        ),
                        {"email": str(row["email"]).strip().lower()},
                    )
                ).mappings().first()
                if adm:
                    sensitive = bool(adm.get("sensitive_clearance"))
                    juris = str(adm.get("jurisdiction_district") or adm.get("jurisdiction_state") or "") or None
                    if adm.get("department_code"):
                        dept_codes.append(str(adm["department_code"]))
            except Exception:
                pass

    scope = _build_admin_scope_from_local(
        {
            "user_id": row["user_id"],
            "email": row["email"],
            "role": role,
            "jurisdiction_code": juris,
            "sensitive_clearance": sensitive,
            "assigned_departments_json": dept_codes,
        }
    )
    tok = f"cadm-{uuid.uuid4().hex}"
    expires_at = datetime.now(timezone.utc) + timedelta(hours=4)
    _CENTRAL_SESSIONS[tok] = {"scope": scope, "expires_at": expires_at}
    response.set_cookie(
        key=CENTRAL_ADMIN_COOKIE,
        value=tok,
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=4 * 3600,
    )
    return {
        "central_admin_authenticated": True,
        "central_admin_email": scope.email,
        "central_admin_role": scope.role,
        "sensitive_clearance": scope.sensitive_clearance,
        "allowed_domains": list(scope.allowed_domains),
        "expires_at": expires_at.isoformat(),
    }


@central_router.post("/auth/logout")
async def central_admin_logout(
    request: Request,
    response: Response,
    _principal: DeveloperPrincipal = Depends(require_developer_observer),
) -> dict[str, bool]:
    tok = request.cookies.get(CENTRAL_ADMIN_COOKIE)
    if tok:
        _CENTRAL_SESSIONS.pop(tok, None)
    response.delete_cookie(CENTRAL_ADMIN_COOKIE)
    return {"logged_out": True}


@central_router.get("/queue")
async def get_central_review_queue(
    request: Request,
    _principal: DeveloperPrincipal = Depends(require_developer_observer),
    domain: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    """Return practical sanitized case queue enriched with real policy, duplicate, work-order, and SLA honesty state."""
    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")

    scope = _resolve_central_scope(request)

    async with session_factory() as db:
        sla_count = 0
        try:
            sla_count = int(
                (await db.execute(text("SELECT COUNT(*) FROM public.predictive_sla_configs WHERE approval_status = 'APPROVED'"))).scalar() or 0
            )
        except Exception:
            sla_count = 0

        clauses: list[str] = []
        params: dict[str, Any] = {"lim": limit}
        if domain:
            clauses.append("UPPER(r.primary_domain) = :dom")
            params["dom"] = domain.strip().upper()
        if status_filter:
            clauses.append("UPPER(r.status) = :st")
            params["st"] = status_filter.strip().upper()
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        rows = (
            await db.execute(
                text(
                    f"""
                    SELECT r.execution_id, r.grievance_id, r.status, r.primary_domain,
                           r.subcategory, r.channel, r.updated_at, r.created_at,
                           g.status AS grievance_status, g.priority_score, g.sensitivity_flag,
                           g.human_review_required
                    FROM public.developer_execution_runs r
                    LEFT JOIN public.grievances g ON g.grievance_id = r.grievance_id
                    {where_sql}
                    ORDER BY r.updated_at DESC
                    LIMIT :lim
                    """
                ),
                params,
            )
        ).mappings().all()

        gids = [str(r["grievance_id"]) for r in rows if r["grievance_id"]]
        policy_by_gid: dict[str, dict[str, Any]] = {}
        dup_by_gid: dict[str, str] = {}
        wo_by_gid: dict[str, dict[str, Any]] = {}
        conf_by_eid: dict[str, float | None] = {}

        if gids:
            try:
                p_rows = (
                    await db.execute(
                        text(
                            """
                            SELECT DISTINCT ON (grievance_id)
                                   grievance_id, decision_id, decision, policy_version,
                                   sensitive, human_review_required, reason_codes_json,
                                   allowed_actions_json, blocked_actions_json, decision_rationale
                            FROM public.policy_decisions
                            WHERE grievance_id = ANY(:gids)
                            ORDER BY grievance_id, created_at DESC
                            """
                        ),
                        {"gids": gids},
                    )
                ).mappings().all()
                for pr in p_rows:
                    policy_by_gid[str(pr["grievance_id"])] = dict(pr)
            except Exception:
                pass

            try:
                d_rows = (
                    await db.execute(
                        text(
                            """
                            SELECT grievance_id, root_incident_id
                            FROM public.grievance_match_events
                            WHERE grievance_id = ANY(:gids)
                            ORDER BY created_at DESC
                            """
                        ),
                        {"gids": gids},
                    )
                ).mappings().all()
                for dr in d_rows:
                    gid = str(dr["grievance_id"])
                    if gid not in dup_by_gid and dr["root_incident_id"]:
                        dup_by_gid[gid] = str(dr["root_incident_id"])
            except Exception:
                pass

            try:
                w_rows = (
                    await db.execute(
                        text(
                            """
                            SELECT DISTINCT ON (grievance_id)
                                   grievance_id, work_order_id, status, department_code, assigned_officer_id, priority
                            FROM public.cipher_work_orders
                            WHERE grievance_id = ANY(:gids)
                            ORDER BY grievance_id, created_at DESC
                            """
                        ),
                        {"gids": gids},
                    )
                ).mappings().all()
                for wr in w_rows:
                    wo_by_gid[str(wr["grievance_id"])] = dict(wr)
            except Exception:
                pass

        eids = [str(r["execution_id"]) for r in rows]
        if eids:
            try:
                ev_rows = (
                    await db.execute(
                        text(
                            """
                            SELECT execution_id, sanitized_output_json
                            FROM public.developer_execution_events
                            WHERE execution_id = ANY(:eids) AND stage = 'classification'
                            ORDER BY sequence_no DESC
                            """
                        ),
                        {"eids": eids},
                    )
                ).mappings().all()
                for er in ev_rows:
                    eid = str(er["execution_id"])
                    if eid in conf_by_eid:
                        continue
                    out = _safe_json(er["sanitized_output_json"], {})
                    if isinstance(out, dict) and isinstance(out.get("confidence"), (int, float)):
                        conf_by_eid[eid] = round(float(out["confidence"]), 4)
            except Exception:
                pass

        items: list[dict[str, Any]] = []
        for r in rows:
            eid = str(r["execution_id"])
            gid = str(r["grievance_id"]) if r["grievance_id"] else None
            dom = str(r["primary_domain"] or "UNCLASSIFIED").upper()
            is_sensitive = dom in RESTRICTED_DOMAINS
            pol = policy_by_gid.get(gid) if gid else None
            wo = wo_by_gid.get(gid) if gid else None

            reason_codes = _safe_json(pol.get("reason_codes_json"), []) if pol else []
            rc_list = [str(x) for x in reason_codes] if isinstance(reason_codes, list) else []
            has_pending_pol = any(c.startswith("POLICY_COVERAGE_") and c != "POLICY_COVERAGE_APPROVED" for c in rc_list)
            has_ops_exc = any(
                c in {"LOW_CLASSIFICATION_CONFIDENCE", "CLASSIFICATION_CONFIDENCE_MISSING", "OPA_ERROR_FAIL_CLOSED", "RUNTIME_EXECUTION_ERROR", "TOOL_SELECTION_UNCERTAIN"}
                for c in rc_list
            )
            if is_sensitive or bool(r["sensitivity_flag"]):
                escalation_target = "SENSITIVE_SPECIALIST"
            elif has_ops_exc:
                escalation_target = "CENTRAL_OPERATIONS"
            elif has_pending_pol:
                escalation_target = "POLICY_GOVERNANCE"
            elif str(r["status"] or "").upper() in {"FAILED", "DEGRADED", "ERROR"}:
                escalation_target = "CENTRAL_OPERATIONS"
            else:
                escalation_target = "NONE"

            # Determine permitted actions strictly respecting sensitive domain & caller authorization
            can_act = scope is not None and (not is_sensitive or scope.sensitive_clearance)
            if can_act and str(r["status"] or "").upper() in {"AWAITING_HUMAN", "HUMAN_REVIEW", "REVIEW_REQUIRED", "CLARIFICATION_REQUIRED", "ESCALATED", "BLOCKED"}:
                permitted = ["APPROVE_PROPOSED_ACTION", "REQUEST_CLARIFICATION", "REQUEST_REEVALUATION", "ESCALATE"]
                if not is_sensitive:
                    permitted.append("REJECT_PROPOSED_ACTION")
            else:
                permitted = []

            summary_raw = (
                f"{dom.replace('_', ' ').title()} case ({r['subcategory'] or 'unspecified subcategory'}) "
                f"in status {r['status']}."
            )
            if is_sensitive and (scope is None or not scope.sensitive_clearance):
                summary_raw = "Restricted sensitive-domain case (clearance required to view details or decide)."

            items.append(
                {
                    "execution_id": eid,
                    "grievance_id": gid,
                    "citizen_safe_summary": redact_payload(summary_raw, domain=dom, restricted_domain=False).value,
                    "domain": dom,
                    "subcategory": r["subcategory"],
                    "department": (wo.get("department_code") if wo else None) or "UNCONFIGURED",
                    "priority": (wo.get("priority") if wo else None) or (str(r["priority_score"]) if r["priority_score"] is not None else "UNSET"),
                    "confidence": conf_by_eid.get(eid),
                    "execution_status": str(r["status"]),
                    "grievance_status": r["grievance_status"],
                    "policy_status": pol.get("decision") if pol else "UNRECORDED",
                    "policy_version": pol.get("policy_version") if pol else None,
                    "policy_review_reason": (
                        ", ".join(str(x) for x in reason_codes)
                        if isinstance(reason_codes, list) and reason_codes
                        else (pol.get("decision_rationale") if pol else "No policy decision recorded")
                    ),
                    "sensitive_domain": is_sensitive or bool(r["sensitivity_flag"]),
                    "escalation_target": escalation_target,
                    "duplicate_group_ref": dup_by_gid.get(gid) if gid else None,
                    "sla_risk": "UNCONFIGURED_NO_SLA_DATA" if sla_count == 0 else "DATA_PRESENT_EVALUATE",
                    "assigned_officer": (wo.get("assigned_officer_id") if wo else None),
                    "work_order_id": wo.get("work_order_id") if wo else None,
                    "permitted_actions": permitted,
                    "updated_at": r["updated_at"].isoformat() if hasattr(r["updated_at"], "isoformat") else str(r["updated_at"]),
                }
            )

    return {
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "sla_configs_approved": sla_count,
        "central_admin_authenticated": scope is not None,
        "total": len(items),
        "items": items,
    }


@central_router.post("/cases/{execution_id}/decision")
async def submit_central_review_decision(
    execution_id: str,
    payload: CentralDecisionRequest,
    request: Request,
    _principal: DeveloperPrincipal = Depends(require_developer_observer),
) -> dict[str, Any]:
    """Execute an authorized HITL decision ONLY for a separately authenticated cross_department_admin.

    `developer_observer_readonly` callers without a valid central-admin session ALWAYS receive 403.
    """
    scope = _resolve_central_scope(request)
    if scope is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="DEVELOPER_OBSERVER_READONLY cannot mutate cases. Sign in with an authorized cross_department_admin account.",
        )

    decision_key = payload.decision.strip().upper()
    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")

    async with session_factory() as db:
        # Extra safeguard: sensitive domains can never be rejected via automated/central quick action
        run_dom = (
            await db.execute(
                text("SELECT primary_domain FROM public.developer_execution_runs WHERE execution_id = :eid"),
                {"eid": execution_id},
            )
        ).scalar()
        if str(run_dom or "").strip().upper() in RESTRICTED_DOMAINS:
            if not scope.sensitive_clearance:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Sensitive-domain clearance is required to act on this case.",
                )
            if decision_key == "REJECT_PROPOSED_ACTION":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Sensitive-domain cases (WOMEN_SAFETY / CHILD_SAFETY) cannot be rejected or closed here.",
                )

        result = await process_hitl_decision(
            db,
            execution_id=execution_id,
            decision_key=decision_key,
            rationale=payload.rationale,
            scope=scope,
        )
        return result


@central_router.get("/sla-configs")
async def list_sla_configs(
    request: Request,
    _principal: DeveloperPrincipal = Depends(require_developer_observer),
) -> dict[str, Any]:
    """List SLA configs (PENDING_APPROVAL and APPROVED) honestly without inventing defaults."""
    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")
    async with session_factory() as db:
        rows = (
            await db.execute(
                text(
                    """
                    SELECT sla_config_id, config_version, category_code, subcategory_code,
                           department_code, stage_name, target_hours, calendar_mode,
                           at_risk_threshold_pct, imminent_threshold_pct, pause_allowed,
                           max_extension_hours, approval_status, approved_by,
                           effective_from, effective_to, source_reference, created_at
                    FROM public.predictive_sla_configs
                    ORDER BY created_at DESC
                    LIMIT 100
                    """
                )
            )
        ).mappings().all()
    items = [
        {
            **dict(r),
            "effective_from": r["effective_from"].isoformat() if hasattr(r["effective_from"], "isoformat") else str(r["effective_from"]),
            "effective_to": r["effective_to"].isoformat() if r["effective_to"] and hasattr(r["effective_to"], "isoformat") else None,
            "created_at": r["created_at"].isoformat() if hasattr(r["created_at"], "isoformat") else str(r["created_at"]),
        }
        for r in rows
    ]
    approved_count = sum(1 for x in items if x["approval_status"] == "APPROVED")
    return {
        "status": "CONFIGURED" if approved_count > 0 else "UNCONFIGURED",
        "approved_count": approved_count,
        "total": len(items),
        "items": items,
    }


@central_router.post("/sla-configs", status_code=status.HTTP_201_CREATED)
async def create_sla_config_draft(
    payload: SlaConfigCreateRequest,
    request: Request,
    _principal: DeveloperPrincipal = Depends(require_developer_observer),
) -> dict[str, Any]:
    """Create a PENDING_APPROVAL SLA definition requiring explicit authorized approval before activation."""
    scope = _resolve_central_scope(request)
    if scope is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an authenticated cross_department_admin can submit SLA definitions.",
        )
    if payload.imminent_threshold_pct <= payload.at_risk_threshold_pct:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="imminent_threshold_pct must be greater than at_risk_threshold_pct.",
        )
    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")

    sla_id = f"sla-{uuid.uuid4().hex[:12]}"
    now_utc = datetime.now(timezone.utc)
    async with session_factory() as db:
        await db.execute(
            text(
                """
                INSERT INTO public.predictive_sla_configs (
                    sla_config_id, config_version, category_code, subcategory_code,
                    department_code, stage_name, target_hours, calendar_mode,
                    at_risk_threshold_pct, imminent_threshold_pct, pause_allowed,
                    max_extension_hours, approval_status, approved_by,
                    effective_from, effective_to, source_reference, created_at, updated_at
                ) VALUES (
                    :sid, 'v1.0.0', :cat, :sub,
                    :dept, :stage, :hrs, :cal,
                    :at_risk, :imminent, :pause,
                    :ext, 'PENDING_APPROVAL', NULL,
                    :now, NULL, :src, :now, :now
                )
                """
            ),
            {
                "sid": sla_id,
                "cat": payload.category_code.strip().upper(),
                "sub": payload.subcategory_code.strip().upper() if payload.subcategory_code else None,
                "dept": payload.department_code.strip().upper(),
                "stage": payload.stage_name.strip().lower(),
                "hrs": payload.target_hours,
                "cal": payload.calendar_mode.strip().upper(),
                "at_risk": payload.at_risk_threshold_pct,
                "imminent": payload.imminent_threshold_pct,
                "pause": payload.pause_allowed,
                "ext": payload.max_extension_hours,
                "src": payload.source_reference.strip(),
                "now": now_utc,
            },
        )
        await db.commit()
    return {
        "sla_config_id": sla_id,
        "approval_status": "PENDING_APPROVAL",
        "submitted_by": scope.email,
        "source_reference": payload.source_reference.strip(),
    }


@central_router.post("/sla-configs/{sla_config_id}/approve")
async def approve_sla_config(
    sla_config_id: str,
    request: Request,
    _principal: DeveloperPrincipal = Depends(require_developer_observer),
) -> dict[str, Any]:
    """Explicitly approve a PENDING_APPROVAL SLA config so predictive risk calculations may activate it."""
    scope = _resolve_central_scope(request)
    if scope is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an authenticated cross_department_admin can approve SLA definitions.",
        )
    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")

    now_utc = datetime.now(timezone.utc)
    async with session_factory() as db:
        row = (
            await db.execute(
                text("SELECT sla_config_id, approval_status FROM public.predictive_sla_configs WHERE sla_config_id = :sid"),
                {"sid": sla_config_id},
            )
        ).mappings().first()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SLA configuration not found.")
        await db.execute(
            text(
                """
                UPDATE public.predictive_sla_configs
                SET approval_status = 'APPROVED', approved_by = :by, updated_at = :now
                WHERE sla_config_id = :sid
                """
            ),
            {"sid": sla_config_id, "by": scope.email, "now": now_utc},
        )
        await db.commit()
    return {
        "sla_config_id": sla_config_id,
        "approval_status": "APPROVED",
        "approved_by": scope.email,
    }
