"""Authenticated FastAPI routes for the live CIPHER Administrator Queue Dashboard."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Literal

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from pydantic import ValidationError

from app.admin_dashboard.authz import (
    ALL_CIPHER_DOMAINS,
    DISTRICT_ADMIN_ROLES,
    DOMAIN_ADMIN_PROFILES,
    AdminScope,
    default_redirect_path,
    require_admin_mutation,
    require_admin_scope,
    resolve_admin_scope_from_user,
)
from app.admin_dashboard.communication import (
    CommunicationContextResponse,
    CommunicationSendRequest,
    CommunicationSendResponse,
    get_communication_context,
    send_or_log_communication,
)
from app.admin_dashboard.schemas import (
    AdminAnalyticsResponse,
    AdminAssignableOptionsResponse,
    AdminBulkTriageRequest,
    AdminBulkTriageResponse,
    AdminCaseDashboardResponse,
    AdminCaseDecisionTraceResponse,
    AdminCaseDetailResponse,
    AdminFilterOptionsResponse,
    AdminKpisResponse,
    AdminLoginRequest,
    AdminLoginResponse,
    AdminPrincipalOut,
    AdminProvisionRequest,
    AdminProvisionResponse,
    AdminQueueResponse,
    AdminRefreshRequest,
    AdminTriageActionRequest,
    AdminTriageActionResponse,
    DepartmentListResponse,
    DepartmentRegistryItemOut,
    GovernanceFlagItemOut,
    GovernanceFlagListResponse,
    GovernanceFlagUpdateRequest,
)
from app.admin_dashboard.service import AdminDashboardService, invalidate_admin_dashboard_cache
from app.citizen.auth import fetch_supabase_user
from app.db.models import DepartmentRegistryRecord
from app.departments.onboarder import DepartmentConfigPayload, list_departments, onboard_department
from app.governance.control_plane import AgentControlPlane
from app.governance.security import record_audit_event

router = APIRouter(prefix="/api/v1/admin", tags=["admin-dashboard"])
_service = AdminDashboardService()
_control_plane = AgentControlPlane()
invalidate_dashboard_caches = invalidate_admin_dashboard_cache


def _to_principal_out(scope: AdminScope) -> AdminPrincipalOut:
    return AdminPrincipalOut(
        subject=scope.subject,
        email=scope.email,
        display_name=scope.display_name,
        role=scope.role,
        allowed_domains=list(scope.allowed_domains),
        sensitive_clearance=scope.sensitive_clearance,
        can_view_restricted_content=scope.can_view_restricted_content,
        can_view_cross_domain_aggregates=scope.can_view_cross_domain_aggregates,
        can_mutate=scope.can_mutate,
        is_read_only=scope.is_read_only,
        department_code=scope.department_code,
        jurisdiction_scope=scope.jurisdiction_scope,
        workspace_slug=scope.workspace_slug,
        profile_label=scope.profile_label,
        auth_source=scope.auth_source,
    )


@router.post("/auth/login", response_model=AdminLoginResponse)
async def admin_login(
    payload: AdminLoginRequest,
    request: Request,
) -> AdminLoginResponse:
    """Authenticate an administrator via local dev auth (when enabled) or Supabase Auth."""
    settings = request.app.state.settings
    if getattr(settings, "is_local_auth_allowed", lambda: False)():
        from sqlalchemy import text as _sql_text
        from app.admin_dashboard.authz import resolve_admin_scope_from_local_user
        from app.local_auth.service import issue_session_pair, verify_password

        clean_email = payload.email.strip().lower()
        sf = request.app.state.session_factory
        async with sf() as session:
            row = (
                await session.execute(
                    _sql_text(
                        "SELECT user_id, email, full_name, role, password_hash, allowed_domains_json, "
                        "department_code, jurisdiction_scope, sensitive_clearance, is_active "
                        "FROM local_auth_users WHERE email = :email"
                    ),
                    {"email": clean_email},
                )
            ).mappings().first()
            if row is None or not row["is_active"] or not verify_password(str(row["password_hash"]), payload.password):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid administrator email or password.",
                )
            scope = resolve_admin_scope_from_local_user(dict(row))
            if payload.expected_domain:
                exp_dom = payload.expected_domain.strip().upper()
                if exp_dom in ALL_CIPHER_DOMAINS and not scope.can_access_domain(exp_dom):
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Your account is not authorized for the selected administrator domain.",
                    )
            pair = await issue_session_pair(session, user=dict(row), settings=settings)
            await session.commit()
        return AdminLoginResponse(
            access_token=pair["access_token"],
            refresh_token=pair["refresh_token"],
            expires_in=pair["expires_in"],
            principal=_to_principal_out(scope),
            redirect_path=default_redirect_path(scope),
        )

    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase Auth is not configured on the backend.",
        )

    url = f"{settings.supabase_url.rstrip('/')}/auth/v1/token?grant_type=password"
    headers = {
        "apikey": settings.supabase_publishable_key,
        "Content-Type": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(
                url,
                headers=headers,
                json={"email": payload.email.strip().lower(), "password": payload.password},
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service temporarily unavailable.",
        ) from exc

    if resp.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid administrator email or password.",
        )

    tok_data = resp.json()
    access_token = str(tok_data.get("access_token") or "").strip()
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication provider did not return an access token.",
        )

    user = await fetch_supabase_user(access_token, settings)
    scope = resolve_admin_scope_from_user(user)

    # Selecting another domain card on the login page cannot grant access to that domain.
    if payload.expected_domain:
        exp_dom = payload.expected_domain.strip().upper()
        if exp_dom in ALL_CIPHER_DOMAINS and not scope.can_access_domain(exp_dom):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your account is not authorized for the selected administrator domain.",
            )

    return AdminLoginResponse(
        access_token=access_token,
        refresh_token=tok_data.get("refresh_token"),
        expires_in=tok_data.get("expires_in"),
        principal=_to_principal_out(scope),
        redirect_path=default_redirect_path(scope),
    )


@router.post("/auth/refresh", response_model=AdminLoginResponse)
async def admin_refresh_session(
    payload: AdminRefreshRequest,
    request: Request,
) -> AdminLoginResponse:
    """Refresh an administrator session via local dev auth (when enabled) or Supabase Auth."""
    settings = request.app.state.settings
    if getattr(settings, "is_local_auth_allowed", lambda: False)():
        from sqlalchemy import text as _sql_text
        from app.admin_dashboard.authz import resolve_admin_scope_from_local_user
        from app.local_auth.service import rotate_refresh_token

        sf = request.app.state.session_factory
        async with sf() as session:
            pair = await rotate_refresh_token(session, raw_refresh=payload.refresh_token, settings=settings)
            row = (
                await session.execute(
                    _sql_text(
                        "SELECT user_id, email, full_name, role, allowed_domains_json, "
                        "department_code, jurisdiction_scope, sensitive_clearance "
                        "FROM local_auth_users WHERE user_id = :uid"
                    ),
                    {"uid": str(pair["user"]["id"])},
                )
            ).mappings().first()
            await session.commit()
        if row is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Administrator account not found.")
        scope = resolve_admin_scope_from_local_user(dict(row))
        return AdminLoginResponse(
            access_token=pair["access_token"],
            refresh_token=pair["refresh_token"],
            expires_in=pair["expires_in"],
            principal=_to_principal_out(scope),
            redirect_path=default_redirect_path(scope),
        )

    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase Auth is not configured on the backend.",
        )

    url = f"{settings.supabase_url.rstrip('/')}/auth/v1/token?grant_type=refresh_token"
    headers = {
        "apikey": settings.supabase_publishable_key,
        "Content-Type": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(
                url,
                headers=headers,
                json={"refresh_token": payload.refresh_token},
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service temporarily unavailable.",
        ) from exc

    if resp.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session refresh token is invalid or expired.",
        )

    tok_data = resp.json()
    access_token = str(tok_data.get("access_token") or "").strip()
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication provider did not return an access token.",
        )

    user = await fetch_supabase_user(access_token, settings)
    scope = resolve_admin_scope_from_user(user)
    return AdminLoginResponse(
        access_token=access_token,
        refresh_token=tok_data.get("refresh_token"),
        expires_in=tok_data.get("expires_in"),
        principal=_to_principal_out(scope),
        redirect_path=default_redirect_path(scope),
    )


@router.post("/auth/provision", response_model=AdminProvisionResponse)
async def admin_provision_account(
    payload: AdminProvisionRequest,
    request: Request,
    scope: AdminScope = Depends(require_admin_scope),
) -> AdminProvisionResponse:
    """Server-side administrator provisioning using Supabase Admin API (District Admin only)."""
    if scope.role not in DISTRICT_ADMIN_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only District Administrators may provision administrator accounts.",
        )

    settings = request.app.state.settings
    secret_key = settings.get_supabase_secret_key()
    if not settings.supabase_url or not secret_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase Admin API key (SUPABASE_SECRET_KEY) is not configured on the server.",
        )

    role = payload.cipher_role.lower()
    if role in DOMAIN_ADMIN_PROFILES:
        dom, _, _, def_clear = DOMAIN_ADMIN_PROFILES[role]
        domains = [dom]
        clearance = (
            payload.cipher_sensitive_clearance
            if payload.cipher_sensitive_clearance is not None
            else def_clear
        )
    elif role in DISTRICT_ADMIN_ROLES:
        domains = [d for d in (payload.cipher_domains or list(ALL_CIPHER_DOMAINS)) if d.upper() in ALL_CIPHER_DOMAINS]
        clearance = bool(payload.cipher_sensitive_clearance) if payload.cipher_sensitive_clearance is not None else False
    else:
        domains = [d.upper() for d in (payload.cipher_domains or []) if d.upper() in ALL_CIPHER_DOMAINS]
        clearance = bool(payload.cipher_sensitive_clearance) if payload.cipher_sensitive_clearance is not None else False

    app_metadata: dict[str, Any] = {
        "cipher_role": role,
        "cipher_domains": domains,
        "cipher_sensitive_clearance": clearance,
    }
    if payload.display_name:
        app_metadata["display_name"] = payload.display_name.strip()
    if payload.department_code:
        app_metadata["department_code"] = payload.department_code.strip().upper()
    if payload.jurisdiction_scope:
        app_metadata["jurisdiction_scope"] = payload.jurisdiction_scope.strip()

    email_norm = payload.email.strip().lower()
    admin_headers = {
        "apikey": secret_key,
        "Authorization": f"Bearer {secret_key}",
        "Content-Type": "application/json",
    }
    base = settings.supabase_url.rstrip("/")

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            if payload.password:
                body: dict[str, Any] = {
                    "email": email_norm,
                    "password": payload.password,
                    "email_confirm": True,
                    "app_metadata": app_metadata,
                }
                if payload.display_name:
                    body["user_metadata"] = {"full_name": payload.display_name.strip()}
                r = await client.post(f"{base}/auth/v1/admin/users", headers=admin_headers, json=body)
                action = "CREATED"
            else:
                r = await client.post(
                    f"{base}/auth/v1/invite",
                    headers=admin_headers,
                    json={"email": email_norm, "data": {"full_name": payload.display_name or ""}},
                )
                action = "INVITED"
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase Admin API unreachable.",
        ) from exc

    if r.status_code not in (200, 201):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Supabase Admin API returned HTTP {r.status_code}.",
        )

    user_obj = r.json()
    user_id = str(user_obj.get("id") or "").strip()
    if action == "INVITED" and user_id:
        async with httpx.AsyncClient(timeout=15.0) as client:
            await client.put(
                f"{base}/auth/v1/admin/users/{user_id}",
                headers=admin_headers,
                json={"app_metadata": app_metadata},
            )

    sf = request.app.state.session_factory
    async with sf() as session:
        await record_audit_event(
            session,
            event_type="admin_account_provisioned",
            actor_ref=scope.actor_ref,
            details={
                "target_user_id": user_id,
                "target_email": email_norm,
                "cipher_role": role,
                "cipher_domains": domains,
                "cipher_sensitive_clearance": clearance,
                "action": action,
            },
        )
        await session.commit()

    return AdminProvisionResponse(
        user_id=user_id,
        email=email_norm,
        cipher_role=role,
        cipher_domains=domains,
        cipher_sensitive_clearance=clearance,
        action=action,  # type: ignore[arg-type]
        audit_event_recorded=True,
    )


@router.get("/me", response_model=AdminPrincipalOut)
async def get_admin_me(
    scope: AdminScope = Depends(require_admin_scope),
) -> AdminPrincipalOut:
    """Return the server-verified administrator identity and domain scope."""
    return _to_principal_out(scope)


@router.get("/filter-options", response_model=AdminFilterOptionsResponse)
async def get_admin_filter_options(
    request: Request,
    scope: AdminScope = Depends(require_admin_scope),
) -> AdminFilterOptionsResponse:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.get_filter_options(session, scope)


@router.get("/kpis", response_model=AdminKpisResponse)
async def get_admin_kpis(
    request: Request,
    domain: str | None = Query(default=None),
    period_days: int = Query(default=30, ge=1, le=365),
    scope: AdminScope = Depends(require_admin_scope),
) -> AdminKpisResponse:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.get_kpis(session, scope, domain=domain, period_days=period_days)


def _deny_admin_grievance_access(scope: AdminScope) -> None:
    """Enforce strict HITL-only boundary: administrators cannot access grievance or citizen records."""
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={
            "code": "ADMIN_HITL_ONLY_ACCESS_DENIED",
            "message": (
                "Administrator accounts are restricted exclusively to sanitized Human-in-the-Loop (HITL) "
                "review endpoints (/api/v1/admin/hitl/*). Access to grievance listings, details, citizen "
                "identities, and evidence is denied."
            ),
            "role": scope.role,
        },
    )


from app.admin_dashboard.hitl_service import (
    ACTIVE_HITL_RUN_STATUSES,
    PERMITTED_HITL_DECISIONS as _PERMITTED_HITL_DECISIONS,
    fetch_hitl_task_detail,
    process_hitl_decision,
)


class HitlDecisionRequest(BaseModel if False else __import__("pydantic").BaseModel):
    decision: str
    rationale: str = ""


@router.get("/hitl/tasks")
async def list_admin_hitl_tasks(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    scope: AdminScope = Depends(require_admin_scope),
) -> dict[str, Any]:
    """Return strictly sanitized HITL review tasks scoped to the administrator's allowed domains."""
    from sqlalchemy import text

    sf = request.app.state.session_factory
    items: list[dict[str, Any]] = []
    allowed = [d.upper() for d in scope.allowed_domains]
    if not allowed:
        return {"total": 0, "items": [], "allowed_domains": [], "pii_redacted": True}

    status_placeholders = ", ".join(f"'{s}'" for s in ACTIVE_HITL_RUN_STATUSES)
    async with sf() as session:
        rows = (
            await session.execute(
                text(
                    f"""
                    SELECT execution_id, status, primary_domain, subcategory, channel,
                           provider_name, model_name, created_at, updated_at
                    FROM public.developer_execution_runs
                    WHERE UPPER(status) IN ({status_placeholders})
                    ORDER BY updated_at DESC
                    LIMIT :lim
                    """
                ),
                {"lim": limit},
            )
        ).mappings().all()
        for r in rows:
            dom = str(r["primary_domain"] or "").strip().upper()
            if dom and not scope.can_access_domain(dom):
                continue
            items.append(
                {
                    "task_id": f"hitl-{str(r['execution_id'])[:12]}",
                    "execution_id": str(r["execution_id"]),
                    "review_status": str(r["status"]),
                    "primary_domain": dom or "UNCLASSIFIED",
                    "subcategory": r["subcategory"],
                    "responsible_agent": "MASTER",
                    "reason_summary": f"Execution entered {r['status']} requiring authorized human decision.",
                    "permitted_decisions": list(_PERMITTED_HITL_DECISIONS.keys()),
                    "created_at": r["created_at"].isoformat() if hasattr(r["created_at"], "isoformat") else str(r["created_at"]),
                    "updated_at": r["updated_at"].isoformat() if hasattr(r["updated_at"], "isoformat") else str(r["updated_at"]),
                    "pii_redacted": True,
                }
            )
    return {
        "total": len(items),
        "items": items,
        "allowed_domains": allowed,
        "pii_redacted": True,
    }


@router.get("/hitl/tasks/{execution_id}")
async def get_admin_hitl_task_detail(
    execution_id: str,
    request: Request,
    scope: AdminScope = Depends(require_admin_scope),
) -> dict[str, Any]:
    """Return sanitized context for a single HITL task backed by authoritative public.policy_decisions."""
    sf = request.app.state.session_factory
    async with sf() as session:
        return await fetch_hitl_task_detail(session, execution_id, scope)


@router.post("/hitl/tasks/{execution_id}/decision")
async def submit_admin_hitl_decision(
    execution_id: str,
    payload: HitlDecisionRequest,
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    """Persist an authenticated human decision transactionally and run approval continuation."""
    from app.developer_observatory.emitter import ExecutionEventEmitter

    decision_key = (payload.decision or "").strip().upper()
    if decision_key not in _PERMITTED_HITL_DECISIONS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported HITL decision. Permitted: {sorted(_PERMITTED_HITL_DECISIONS.keys())}",
        )
    sf = getattr(request.app.state, "session_factory", None)
    if decision_key == "REQUEST_REEVALUATION":
        from app.policy.security_controls import check_security_controls

        paused, pause_reason = await check_security_controls(sf)
        if paused:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"code": "EMERGENCY_STOP_ACTIVE", "message": pause_reason},
            )

    durable_cont_id: str | None = None
    durable_created_new = True
    async with sf() as session:
        resp = await process_hitl_decision(
            session,
            execution_id=execution_id,
            decision_key=decision_key,
            rationale=payload.rationale,
            scope=scope,
        )
        if resp.get("idempotent_replay"):
            resp["checkpoint_sync"] = {"synced": True, "idempotent_replay": True}
            return resp
        meta = resp.pop("_meta", {})
        grievance_id = meta.get("grievance_id")
        dom = meta.get("dom") or ""

        if decision_key == "REQUEST_REEVALUATION" and grievance_id:
            from app.orchestrator.continuation import DurableContinuationWorker

            try:
                durable_cont_id, durable_created_new = await DurableContinuationWorker.enqueue_in_tx(
                    session,
                    execution_id=execution_id,
                    grievance_id=grievance_id,
                    decision=decision_key,
                )
            except Exception as exc:
                await session.rollback()
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail={
                        "code": "DURABLE_CONTINUATION_UNAVAILABLE",
                        "message": (
                            "Durable continuation queue (migration 0026_master_continuation_queue) is unavailable; "
                            "reevaluation was safely rolled back rather than falling back to an unsafe queue."
                        ),
                        "error": type(exc).__name__,
                    },
                ) from exc

        await session.commit()

    emitter = ExecutionEventEmitter(session_factory=sf)

    # Return 202 Accepted promptly; the durable continuation worker polls
    # public.master_continuation_jobs and executes the exact same execution_id
    # once (never double-scheduled via in-process ContinuationManager).
    if decision_key == "REQUEST_REEVALUATION" and grievance_id:
        from fastapi.responses import JSONResponse

        await emitter.emit_event(
            execution_id,
            grievance_id=grievance_id,
            stage="master_orchestration",
            agent_name="MASTER",
            event_type="continuation_scheduled",
            status="QUEUED",
            domain=dom or None,
            output_payload={
                "continuation_id": durable_cont_id,
                "decision": decision_key,
                "already_active": not durable_created_new,
                "durable_queue": True,
            },
        )
        resp.update(
            {
                "accepted": True,
                "continuation_id": durable_cont_id,
                "processing_status": "QUEUED",
                "durable_queue": True,
                "idempotent_replay": not durable_created_new,
            }
        )
        return JSONResponse(status_code=status.HTTP_202_ACCEPTED, content=resp)

    # Synchronize the authoritative HITL decision into the LangGraph thread checkpoint.
    try:
        from app.config import get_settings as _get_settings
        from app.orchestrator.langgraph_checkpoint import sync_hitl_decision_to_checkpoint

        _cfg = _get_settings()
        _cp_secret = getattr(_cfg, "checkpoint_database_url", None)
        _cp_url = (
            _cp_secret.get_secret_value()
            if _cp_secret is not None and hasattr(_cp_secret, "get_secret_value")
            else (_cp_secret if isinstance(_cp_secret, str) else None)
        )
        cp_sync = await sync_hitl_decision_to_checkpoint(
            _cp_url,
            execution_id=execution_id,
            decision_key=decision_key,
            new_status=str(resp.get("new_status") or decision_key),
            human_review_required=str(resp.get("new_status") or "").upper() in {"AWAITING_HUMAN", "CLARIFICATION_REQUIRED"},
            department_code=resp.get("department_code"),
            assigned_officer_id=resp.get("assigned_officer_id"),
            primary_domain=dom or None,
            decided_by=resp.get("decided_by"),
            rationale=payload.rationale or "",
        )
        resp["checkpoint_sync"] = cp_sync
    except Exception as cp_exc:
        resp["checkpoint_sync"] = {"synced": False, "error": f"{type(cp_exc).__name__}: {cp_exc}"}

    return resp


@router.get("/queue", response_model=AdminQueueResponse)
async def get_admin_queue(
    request: Request,
    search: str | None = Query(default=None, max_length=200),
    domain: str | None = Query(default=None),
    subcategory: str | None = Query(default=None),
    status: str | None = Query(default=None),
    channel: str | None = Query(default=None),
    sla_status: str | None = Query(default=None),
    human_review_only: bool = Query(default=False),
    unassigned_only: bool = Query(default=False),
    emergency_only: bool = Query(default=False),
    sensitivity_only: bool = Query(default=False),
    grouped_only: bool = Query(default=False),
    from_date: datetime | None = Query(default=None),
    to_date: datetime | None = Query(default=None),
    sort_by: str = Query(default="created_at"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    scope: AdminScope = Depends(require_admin_scope),
) -> AdminQueueResponse:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.get_queue(
            session,
            scope,
            search=search,
            domain=domain,
            subcategory=subcategory,
            status_filter=status,
            channel=channel,
            sla_status=sla_status,
            human_review_only=human_review_only,
            unassigned_only=unassigned_only,
            emergency_only=emergency_only,
            sensitivity_only=sensitivity_only,
            grouped_only=grouped_only,
            from_date=from_date,
            to_date=to_date,
            sort_by=sort_by,
            sort_dir=sort_dir,
            page=page,
            page_size=page_size,
        )


@router.get("/analytics", response_model=AdminAnalyticsResponse)
async def get_admin_analytics(
    request: Request,
    domain: str | None = Query(default=None),
    scope: AdminScope = Depends(require_admin_scope),
) -> AdminAnalyticsResponse:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.get_analytics(session, scope, domain=domain)


@router.get("/cases/{grievance_id}", response_model=AdminCaseDetailResponse)
async def get_admin_case_detail(
    grievance_id: str,
    request: Request,
    scope: AdminScope = Depends(require_admin_scope),
) -> AdminCaseDetailResponse:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.get_case_detail(session, scope, grievance_id)


@router.post("/cases/{grievance_id}/triage", response_model=AdminTriageActionResponse)
async def execute_admin_triage(
    grievance_id: str,
    payload: AdminTriageActionRequest,
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> AdminTriageActionResponse:
    sf = request.app.state.session_factory
    settings = request.app.state.settings
    async with sf() as session:
        return await _service.execute_triage_action(
            session, scope, grievance_id, payload, settings=settings
        )


@router.get("/assignable-admins", response_model=AdminAssignableOptionsResponse)
async def get_assignable_admins(
    request: Request,
    domain: str | None = Query(default=None, max_length=32),
    scope: AdminScope = Depends(require_admin_scope),
) -> AdminAssignableOptionsResponse:
    if scope.role not in DISTRICT_ADMIN_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only District Administrators may assign or reassign grievances.",
        )
    sf = request.app.state.session_factory
    settings = request.app.state.settings
    async with sf() as session:
        return await _service.get_assignable_admins(session, settings, scope, domain=domain)


@router.get("/cases/{grievance_id}/dashboard", response_model=AdminCaseDashboardResponse)
async def get_admin_case_dashboard(
    grievance_id: str,
    request: Request,
    activity_limit: int = Query(default=80, ge=1, le=200),
    activity_cursor: str | None = Query(default=None, max_length=256),
    scope: AdminScope = Depends(require_admin_scope),
) -> AdminCaseDashboardResponse:
    sf = request.app.state.session_factory
    settings = request.app.state.settings
    async with sf() as session:
        return await _service.get_case_dashboard(
            session,
            settings,
            scope,
            grievance_id,
            activity_limit=activity_limit,
            activity_cursor=activity_cursor,
        )


@router.get(
    "/cases/{grievance_id}/summary.pdf",
    responses={200: {"content": {"application/pdf": {}}, "description": "Printable A4 PDF summary."}},
)
async def get_admin_case_summary_pdf(
    grievance_id: str,
    request: Request,
    download: bool = Query(default=False),
    scope: AdminScope = Depends(require_admin_scope),
) -> Response:
    import asyncio

    from app.admin_dashboard.pdf_summary import render_case_summary_pdf

    sf = request.app.state.session_factory
    settings = request.app.state.settings
    async with sf() as session:
        dashboard = await _service.get_case_dashboard(session, settings, scope, grievance_id)
    pdf_bytes = await asyncio.to_thread(
        render_case_summary_pdf, dashboard, profile_label=scope.profile_label
    )
    safe_id = "".join(c for c in grievance_id if c.isalnum() or c in "-_")[:64] or "case"
    disposition = "attachment" if download else "inline"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disposition}; filename="CIPHER-{safe_id}-summary.pdf"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/cases/{grievance_id}/evaluate")
async def evaluate_admin_case_schema(
    grievance_id: str,
    request: Request,
    scope: AdminScope = Depends(require_admin_scope),
) -> dict[str, Any]:
    sf = request.app.state.session_factory
    async with sf() as session:
        detail = await _service.get_case_detail(session, scope, grievance_id)
    g = detail.grievance
    dom = (g.primary_domain or "").upper()
    if dom == "CYBERCRIME":
        from app.intake.cybercrime.evaluator import evaluate_cybercrime_completion

        bp, readiness, ncrp_pkg = evaluate_cybercrime_completion(
            subcategory_code=g.subcategory_code,
            fields={
                "complaint_narrative": detail.description or g.summary or "",
                "incident_location": g.location or "",
            },
            evidence_refs=[e.evidence_id for e in detail.evidence],
        )
        return {
            "domain": "CYBERCRIME",
            "schema_version": bp.schema_version,
            "subcategory_code": bp.subcategory_code,
            "display_name": bp.display_name,
            "readiness": readiness.model_dump(),
            "ncrp_package": ncrp_pkg.model_dump(),
        }
    if dom == "WOMEN_SAFETY":
        from app.intake.women_safety.evaluator import evaluate_women_safety_completion

        bp, readiness, ncrp_pkg = evaluate_women_safety_completion(
            subcategory_code=g.subcategory_code,
            fields={
                "incident_narrative": detail.description or g.summary or "",
                "location_state_district": g.location or "",
            },
            evidence_refs=[e.evidence_id for e in detail.evidence],
        )
        return {
            "domain": "WOMEN_SAFETY",
            "schema_version": bp.schema_version,
            "subcategory_code": bp.subcategory_code,
            "display_name": bp.display_name,
            "readiness": readiness.model_dump(),
            "ncrp_package": ncrp_pkg.model_dump(),
        }
    return {"domain": dom or None, "status": "NOT_APPLICABLE"}


@router.get("/cases/{grievance_id}/communication", response_model=CommunicationContextResponse)
async def get_admin_case_communication(
    grievance_id: str,
    request: Request,
    scope: AdminScope = Depends(require_admin_scope),
) -> CommunicationContextResponse:
    sf = request.app.state.session_factory
    settings = request.app.state.settings
    async with sf() as session:
        return await get_communication_context(session, settings, scope, grievance_id)


@router.post("/cases/{grievance_id}/communication/send", response_model=CommunicationSendResponse)
async def send_admin_case_communication(
    grievance_id: str,
    payload: CommunicationSendRequest,
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> CommunicationSendResponse:
    sf = request.app.state.session_factory
    settings = request.app.state.settings
    async with sf() as session:
        return await send_or_log_communication(session, settings, scope, grievance_id, payload)


@router.post("/cases/{grievance_id}/ai-brief/generate")
async def generate_admin_case_ai_brief(
    grievance_id: str,
    request: Request,
    mode: Literal["auto", "online", "offline"] = Query(default="auto"),
    force_regenerate: bool = Query(default=False),
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    ai_svc = getattr(request.app.state, "ai_summary_service", None)
    if ai_svc is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="GrievanceAISummaryService is not initialized.",
        )
    sf = request.app.state.session_factory
    async with sf() as session:
        await _service.get_case_detail(session, scope, grievance_id)
    result = await ai_svc.generate_for_grievance(
        grievance_id,
        mode=mode,
        force_regenerate=force_regenerate,
        actor_ref=scope.actor_ref,
    )
    invalidate_dashboard_caches()
    return result


@router.post("/ai-brief/backfill")
async def backfill_admin_ai_briefs(
    request: Request,
    limit: int = Query(default=5, ge=1, le=25),
    mode: Literal["auto", "online", "offline"] = Query(default="auto"),
    include_restricted: bool = Query(default=False),
    dry_run: bool = Query(default=False),
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    if scope.role not in DISTRICT_ADMIN_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only District Administrators may trigger AI Case Brief backfill.",
        )
    ai_svc = getattr(request.app.state, "ai_summary_service", None)
    if ai_svc is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="GrievanceAISummaryService is not initialized.",
        )
    result = await ai_svc.backfill_genuine_grievances(
        limit=limit,
        mode=mode,
        include_restricted=include_restricted,
        dry_run=dry_run,
        actor_ref=scope.actor_ref,
    )
    if not dry_run:
        invalidate_dashboard_caches()
    return result


@router.post("/cases/{grievance_id}/reassess-priority")
async def reassess_case_priority(
    grievance_id: str,
    request: Request,
    reason: str = Query(default="Manual reassessment", max_length=300),
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    from app.admin_dashboard.prioritization import reassess_grievance_priority

    sf = request.app.state.session_factory
    async with sf() as session:
        res = await reassess_grievance_priority(session, scope, grievance_id, reason=reason)
    if res.get("changed"):
        invalidate_dashboard_caches()
    return res


@router.post("/prioritization/recalculate")
async def recalculate_all_priorities(
    request: Request,
    limit: int = Query(default=100, ge=1, le=250),
    scope: AdminScope = Depends(require_admin_mutation),
) -> dict[str, Any]:
    from app.admin_dashboard.prioritization import recalculate_queue_priorities

    sf = request.app.state.session_factory
    async with sf() as session:
        res = await recalculate_queue_priorities(session, scope, limit=limit)
    invalidate_dashboard_caches()
    return res


@router.get("/incident-clusters")
async def list_incident_clusters(
    request: Request,
    limit: int = Query(default=30, ge=1, le=100),
    scope: AdminScope = Depends(require_admin_scope),
) -> list[dict[str, Any]]:
    from app.admin_dashboard.prioritization import get_incident_clusters

    sf = request.app.state.session_factory
    async with sf() as session:
        return await get_incident_clusters(session, scope, limit=limit)


@router.post("/queue/bulk-triage", response_model=AdminBulkTriageResponse)
async def bulk_triage_queue(
    payload: AdminBulkTriageRequest,
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> AdminBulkTriageResponse:
    sf = request.app.state.session_factory
    settings = request.app.state.settings
    async with sf() as session:
        return await _service.execute_bulk_triage(session, scope, payload, settings=settings)


@router.get("/reports/operational")
async def get_operational_report(
    request: Request,
    period_days: int = Query(default=30, ge=1, le=365),
    domain: str | None = Query(default=None),
    department_code: str | None = Query(default=None),
    priority_level: str | None = Query(default=None),
    status: str | None = Query(default=None),
    refresh: bool = Query(default=False),
    scope: AdminScope = Depends(require_admin_scope),
) -> dict[str, Any]:
    from app.admin_dashboard.reporting import OperationalReportingService

    sf = request.app.state.session_factory
    async with sf() as session:
        return await OperationalReportingService().generate_operational_report(
            session,
            scope,
            period_days=period_days,
            domain=domain,
            department_code=department_code,
            priority_level=priority_level,
            status_filter=status,
            force_refresh=refresh,
        )


@router.get("/governance/flags", response_model=GovernanceFlagListResponse)
async def list_governance_flags(
    request: Request,
    _scope: AdminScope = Depends(require_admin_scope),
) -> GovernanceFlagListResponse:
    sf = request.app.state.session_factory
    async with sf() as session:
        flags = await _control_plane.list_flags(session)
    items = [GovernanceFlagItemOut(**item) for item in flags]
    return GovernanceFlagListResponse(flags=items, count=len(items))


@router.patch("/governance/flags/{node_name}", response_model=GovernanceFlagItemOut)
async def update_governance_flag(
    node_name: str,
    payload: GovernanceFlagUpdateRequest,
    request: Request,
    scope: AdminScope = Depends(require_admin_mutation),
) -> GovernanceFlagItemOut:
    if scope.role not in DISTRICT_ADMIN_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only District Administrators may modify Governance Control Plane flags.",
        )
    clean_node = node_name.strip()
    if not clean_node:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="node_name must not be empty.",
        )
    sf = request.app.state.session_factory
    async with sf() as session:
        updated = await _control_plane.set_flag(
            session,
            node_name=clean_node,
            is_enabled=payload.is_enabled,
            actor_id=scope.actor_ref,
            reason=payload.reason.strip(),
            fallback_mode=payload.fallback_mode,
        )
    return GovernanceFlagItemOut(**updated)


@router.get("/departments", response_model=DepartmentListResponse)
async def list_registered_departments(
    request: Request,
    _scope: AdminScope = Depends(require_admin_scope),
) -> DepartmentListResponse:
    sf = request.app.state.session_factory
    async with sf() as session:
        rows = await list_departments(session)
    items = [DepartmentRegistryItemOut(**row) for row in rows]
    return DepartmentListResponse(departments=items, count=len(items))


@router.post("/departments/onboard", response_model=DepartmentRegistryItemOut)
async def onboard_modular_department(
    request: Request,
    config_json: str = Form(...),
    sop_pdf: UploadFile | None = File(default=None),
    sop_pdfs: list[UploadFile] | None = File(default=None),
    scope: AdminScope = Depends(require_admin_mutation),
) -> DepartmentRegistryItemOut:
    if scope.role not in DISTRICT_ADMIN_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only District Administrators may onboard modular departments.",
        )
    try:
        raw_cfg = json.loads(config_json)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid config_json payload: {exc}",
        ) from exc
    if not isinstance(raw_cfg, dict):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="config_json must decode to a JSON object.",
        )
    try:
        cfg = DepartmentConfigPayload.model_validate(raw_cfg)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.errors(),
        ) from exc

    uploaded_sops: list[tuple[str, bytes]] = []
    if sop_pdf is not None and sop_pdf.filename:
        raw = await sop_pdf.read()
        if raw:
            uploaded_sops.append((sop_pdf.filename, raw))
    for item_file in sop_pdfs or []:
        if item_file is not None and item_file.filename:
            raw = await item_file.read()
            if raw:
                uploaded_sops.append((item_file.filename, raw))

    sf = request.app.state.session_factory
    async with sf() as session:
        res = await onboard_department(
            session,
            config=cfg,
            sop_files=uploaded_sops or None,
            actor_id=scope.actor_ref,
        )
    invalidate_admin_dashboard_cache()
    return DepartmentRegistryItemOut(**res)


@router.post("/departments/{department_id}/sops", response_model=DepartmentRegistryItemOut)
async def add_department_sops(
    department_id: str,
    request: Request,
    sop_pdfs: list[UploadFile] | None = File(default=None),
    sop_pdf: UploadFile | None = File(default=None),
    scope: AdminScope = Depends(require_admin_mutation),
) -> DepartmentRegistryItemOut:
    if scope.role not in DISTRICT_ADMIN_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only District Administrators may attach SOP rulebooks.",
        )
    uploaded_sops: list[tuple[str, bytes]] = []
    if sop_pdf is not None and sop_pdf.filename:
        raw = await sop_pdf.read()
        if raw:
            uploaded_sops.append((sop_pdf.filename, raw))
    for item_file in sop_pdfs or []:
        if item_file is not None and item_file.filename:
            raw = await item_file.read()
            if raw:
                uploaded_sops.append((item_file.filename, raw))
    if not uploaded_sops:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one non-empty SOP PDF file is required.",
        )

    dept_key = department_id.strip().upper()
    sf = request.app.state.session_factory
    async with sf() as session:
        rec = await session.get(DepartmentRegistryRecord, dept_key)
        if rec is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Department '{dept_key}' not found in registry.",
            )
        prev_cfg = rec.config_json if isinstance(rec.config_json, dict) else {}
        cfg = DepartmentConfigPayload(
            department_id=rec.department_id,
            display_name=rec.display_name,
            clearance_level=rec.clearance_level,  # type: ignore[arg-type]
            intake_fields=list(prev_cfg.get("intake_fields") or []),
            tier1_hard_overrides=list(prev_cfg.get("tier1_hard_overrides") or []),
            default_sla_hours=int(prev_cfg.get("default_sla_hours") or 72),
            roles=list(prev_cfg.get("roles") or []),
        )
        res = await onboard_department(
            session,
            config=cfg,
            sop_files=uploaded_sops,
            actor_id=scope.actor_ref,
        )
    invalidate_admin_dashboard_cache()
    return DepartmentRegistryItemOut(**res)


@router.get("/cases/{grievance_id}/decision-trace", response_model=AdminCaseDecisionTraceResponse)
async def get_admin_case_decision_trace(
    grievance_id: str,
    request: Request,
    scope: AdminScope = Depends(require_admin_scope),
) -> AdminCaseDecisionTraceResponse:
    sf = request.app.state.session_factory
    async with sf() as session:
        return await _service.get_case_decision_trace(session, scope, grievance_id)
