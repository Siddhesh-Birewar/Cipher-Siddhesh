"""FastAPI router for the distinct Overall Application Administrator (`app_admin`) portal.

Strict RBAC:
- ONLY accounts with `role == 'app_admin'` may authenticate or invoke these endpoints.
- `developer`, `district_admin`, `domain_admin`, `cross_department_admin`, `officer`,
  and `citizen` are ALWAYS denied with 403 Forbidden.
- Backend-enforced on every route (never relies on hidden frontend controls).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.app_admin.service import get_system_escalation, resolve_system_escalation
from app.config import Settings
from app.developer_observatory.redaction import sanitize_text
from app.policy.activation import activate_candidate_rule, rollback_active_rule
from app.policy.intelligence import (
    extract_document_pages_with_ocr,
    ingest_policy_document_pages,
    retrieve_policy_guidance,
    run_policy_batch_ingestion,
    validate_rego_strict,
)

app_admin_router = APIRouter(prefix="/api/v1/app-admin", tags=["overall-application-admin"])

APP_ADMIN_COOKIE = "cipher_app_admin_token"
_APP_ADMIN_SESSIONS: dict[str, dict[str, Any]] = {}


class AppAdminLoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=256)
    password: str = Field(..., min_length=1, max_length=256)


class EscalationResolveRequest(BaseModel):
    status: str = Field(..., min_length=3, max_length=32)
    admin_response: str = Field(..., min_length=3, max_length=1000)


class CandidateRuleActionRequest(BaseModel):
    note: str = Field(default="", max_length=400)


def _require_app_admin(request: Request) -> dict[str, Any]:
    tok = (
        request.cookies.get(APP_ADMIN_COOKIE)
        or (request.headers.get("X-App-Admin-Token") or "").strip()
    )
    if not tok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Overall Application Administrator authentication required.",
        )
    rec = _APP_ADMIN_SESSIONS.get(tok)
    if not rec:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session.")
    if datetime.now(timezone.utc) >= rec["expires_at"]:
        _APP_ADMIN_SESSIONS.pop(tok, None)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired.")
    if rec.get("role") != "app_admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Requires app_admin role.")
    return rec


@app_admin_router.post("/auth/login")
async def app_admin_login(
    payload: AppAdminLoginRequest,
    request: Request,
    response: Response,
) -> dict[str, Any]:
    cfg: Settings = request.app.state.settings
    if not cfg.is_local_auth_allowed():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Local app_admin login is permitted only in development/test environments.",
        )
    from app.local_auth.service import verify_password

    sf = getattr(request.app.state, "session_factory", None)
    if sf is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")

    async with sf() as db:
        row = (
            await db.execute(
                text(
                    "SELECT user_id, email, full_name, role, password_hash, is_active "
                    "FROM public.local_auth_users WHERE email = :email"
                ),
                {"email": payload.email.strip().lower()},
            )
        ).mappings().first()

    if row is None or not row["is_active"]:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

    # Strict explicit role gate — NEVER elevates developer, department_admin, or cross_department_admin
    if str(row["role"] or "").strip().lower() != "app_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. Only explicitly provisioned app_admin accounts may access Overall Application Administration.",
        )

    if not verify_password(str(row["password_hash"]), payload.password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

    tok = f"apad-{uuid.uuid4().hex}"
    expires_at = datetime.now(timezone.utc) + timedelta(hours=4)
    _APP_ADMIN_SESSIONS[tok] = {
        "user_id": str(row["user_id"]),
        "email": str(row["email"]),
        "full_name": str(row["full_name"] or row["email"]),
        "role": "app_admin",
        "expires_at": expires_at,
    }
    response.set_cookie(
        key=APP_ADMIN_COOKIE,
        value=tok,
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=4 * 3600,
    )
    return {
        "authenticated": True,
        "email": str(row["email"]),
        "full_name": str(row["full_name"] or row["email"]),
        "role": "app_admin",
        "expires_at": expires_at.isoformat(),
    }


@app_admin_router.get("/auth/me")
async def app_admin_me(principal: dict[str, Any] = Depends(_require_app_admin)) -> dict[str, Any]:
    return {
        "authenticated": True,
        "email": principal["email"],
        "full_name": principal["full_name"],
        "role": principal["role"],
        "expires_at": principal["expires_at"].isoformat(),
    }


@app_admin_router.post("/auth/logout")
async def app_admin_logout(request: Request, response: Response) -> dict[str, bool]:
    tok = request.cookies.get(APP_ADMIN_COOKIE)
    if tok:
        _APP_ADMIN_SESSIONS.pop(tok, None)
    response.delete_cookie(APP_ADMIN_COOKIE)
    return {"logged_out": True}


@app_admin_router.get("/escalations")
async def list_system_escalations(
    request: Request,
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    _principal: dict[str, Any] = Depends(_require_app_admin),
) -> dict[str, Any]:
    sf = getattr(request.app.state, "session_factory", None)
    if sf is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")

    clauses = []
    params: dict[str, Any] = {"lim": limit}
    if status_filter:
        clauses.append("UPPER(status) = :st")
        params["st"] = status_filter.strip().upper()
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    async with sf() as db:
        rows = (
            await db.execute(
                text(
                    f"""
                    SELECT escalation_id, grievance_id, execution_id, originating_agent,
                           stage, error_category, reason_code, confidence_value,
                           confidence_source, attempted_tool, sanitized_error,
                           checkpoint_ref, retryable, status, admin_question,
                           admin_response, resolved_by, resolved_at, created_at, updated_at
                    FROM public.system_escalations
                    {where_sql}
                    ORDER BY created_at DESC
                    LIMIT :lim
                    """
                ),
                params,
            )
        ).mappings().all()

    def _clean_opt(val: Any) -> Any:
        if not isinstance(val, str) or not val:
            return val
        cleaned, _, _ = sanitize_text(val)
        return cleaned

    items = [
        {
            **dict(r),
            "sanitized_error": _clean_opt(r.get("sanitized_error")),
            "admin_question": _clean_opt(r.get("admin_question")),
            "admin_response": _clean_opt(r.get("admin_response")),
            "created_at": r["created_at"].isoformat() if hasattr(r["created_at"], "isoformat") else str(r["created_at"]),
            "updated_at": r["updated_at"].isoformat() if hasattr(r["updated_at"], "isoformat") else str(r["updated_at"]),
            "resolved_at": r["resolved_at"].isoformat() if r["resolved_at"] and hasattr(r["resolved_at"], "isoformat") else None,
        }
        for r in rows
    ]
    return {"total": len(items), "items": items}


@app_admin_router.get("/escalations/{escalation_id}")
async def get_escalation_detail(
    escalation_id: str,
    request: Request,
    _principal: dict[str, Any] = Depends(_require_app_admin),
) -> dict[str, Any]:
    sf = getattr(request.app.state, "session_factory", None)
    if sf is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")
    async with sf() as db:
        item = await get_system_escalation(db, escalation_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="System escalation not found.")
    for k in ("sanitized_error", "admin_question", "admin_response"):
        if isinstance(item.get(k), str) and item[k]:
            item[k], _, _ = sanitize_text(item[k])
    return item


@app_admin_router.post("/escalations/{escalation_id}/resolve")
async def resolve_escalation_endpoint(
    escalation_id: str,
    payload: EscalationResolveRequest,
    request: Request,
    principal: dict[str, Any] = Depends(_require_app_admin),
) -> dict[str, Any]:
    sf = getattr(request.app.state, "session_factory", None)
    if sf is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")
    async with sf() as db:
        try:
            return await resolve_system_escalation(
                db,
                escalation_id=escalation_id,
                new_status=payload.status,
                admin_response=payload.admin_response,
                actor_email=principal["email"],
            )
        except LookupError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@app_admin_router.get("/policy-documents")
async def list_policy_documents(
    request: Request,
    domain: str | None = Query(default=None),
    authority: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    version: str | None = Query(default=None),
    _principal: dict[str, Any] = Depends(_require_app_admin),
) -> dict[str, Any]:
    sf = getattr(request.app.state, "session_factory", None)
    if sf is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")
    clauses: list[str] = []
    params: dict[str, Any] = {}
    if domain:
        clauses.append("UPPER(COALESCE(policy_domain, '')) = :dom")
        params["dom"] = domain.strip().upper()
    if authority:
        clauses.append("LOWER(COALESCE(issuing_authority, '')) LIKE :auth")
        params["auth"] = f"%{authority.strip().lower()}%"
    if status_filter:
        clauses.append("UPPER(status) = :st")
        params["st"] = status_filter.strip().upper()
    if version:
        clauses.append("version = :ver")
        params["ver"] = version.strip()
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    async with sf() as db:
        rows = (
            await db.execute(
                text(
                    f"""
                    SELECT document_id, title, department_code, policy_domain,
                           issuing_authority, publication_date, effective_date,
                           source_filename, source_path, content_sha256, version,
                           page_count, chunk_count, candidate_rule_count,
                           ocr_pages_count, ocr_required_pages_count,
                           extraction_warnings_json, status, uploaded_by, created_at
                    FROM public.policy_documents
                    {where_sql}
                    ORDER BY created_at DESC
                    LIMIT 200
                    """
                ),
                params,
            )
        ).mappings().all()
    items = [
        {
            **dict(r),
            "created_at": r["created_at"].isoformat() if hasattr(r["created_at"], "isoformat") else str(r["created_at"]),
        }
        for r in rows
    ]
    return {"total": len(items), "items": items}


@app_admin_router.post("/policy-documents/batch-ingest")
async def trigger_policy_batch_ingest(
    request: Request,
    principal: dict[str, Any] = Depends(_require_app_admin),
) -> dict[str, Any]:
    """Run resumable, idempotent batch ingestion across configured policy source directories."""
    sf = getattr(request.app.state, "session_factory", None)
    if sf is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")
    async with sf() as db:
        return await run_policy_batch_ingestion(db, uploaded_by=principal["email"])


@app_admin_router.get("/policy-conflicts")
async def list_policy_conflicts(
    request: Request,
    resolution_status: str | None = Query(default=None, alias="status"),
    _principal: dict[str, Any] = Depends(_require_app_admin),
) -> dict[str, Any]:
    sf = getattr(request.app.state, "session_factory", None)
    if sf is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")
    clauses: list[str] = []
    params: dict[str, Any] = {}
    if resolution_status:
        clauses.append("UPPER(c.resolution_status) = :st")
        params["st"] = resolution_status.strip().upper()
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    async with sf() as db:
        rows = (
            await db.execute(
                text(
                    f"""
                    SELECT c.conflict_id, c.conflict_type, c.severity, c.description,
                           c.source_excerpt_a, c.source_excerpt_b, c.resolution_status,
                           c.created_at, da.title AS title_a, da.source_filename AS filename_a,
                           db.title AS title_b, db.source_filename AS filename_b
                    FROM public.policy_document_conflicts c
                    LEFT JOIN public.policy_documents da ON da.document_id = c.document_id_a
                    LEFT JOIN public.policy_documents db ON db.document_id = c.document_id_b
                    {where_sql}
                    ORDER BY c.created_at DESC
                    LIMIT 200
                    """
                ),
                params,
            )
        ).mappings().all()
    items = [
        {
            **dict(r),
            "created_at": r["created_at"].isoformat() if hasattr(r["created_at"], "isoformat") else str(r["created_at"]),
        }
        for r in rows
    ]
    return {"total": len(items), "items": items}


@app_admin_router.post("/policy-documents/ingest", status_code=status.HTTP_201_CREATED)
async def ingest_policy_pdf(
    request: Request,
    title: str = Form(...),
    department_code: str = Form(...),
    version: str = Form("v1.0.0"),
    file: UploadFile = File(...),
    principal: dict[str, Any] = Depends(_require_app_admin),
) -> dict[str, Any]:
    """Upload & ingest an authorized departmental PDF into Policy Intelligence RAG + candidate OPA rules."""
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    fname = (file.filename or "policy.pdf").strip()
    ext = extract_document_pages_with_ocr(raw, fname)
    if ext["status"] == "UNSUPPORTED":
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="; ".join(ext["warnings"]))
    if ext["status"] != "EXTRACTED":
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="; ".join(ext["warnings"]))

    sf = getattr(request.app.state, "session_factory", None)
    if sf is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")
    async with sf() as db:
        return await ingest_policy_document_pages(
            db,
            title=title,
            department_code=department_code,
            source_filename=fname,
            raw_bytes=raw,
            pages=ext["pages"],
            uploaded_by=principal["email"],
            version=version,
            ocr_pages_count=ext["ocr_pages_count"],
            ocr_required_pages_count=ext["ocr_required_pages_count"],
            extraction_warnings=ext["warnings"],
            extraction_metadata=ext["metadata"],
        )


@app_admin_router.get("/policy-intelligence/retrieve")
async def retrieve_advisory_policy(
    request: Request,
    q: str = Query(..., min_length=2),
    department_code: str | None = Query(default=None),
    policy_domain: str | None = Query(default=None),
    limit: int = Query(default=5, ge=1, le=20),
    _principal: dict[str, Any] = Depends(_require_app_admin),
) -> dict[str, Any]:
    sf = getattr(request.app.state, "session_factory", None)
    if sf is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")
    async with sf() as db:
        hits = await retrieve_policy_guidance(
            db, query=q, department_code=department_code, policy_domain=policy_domain, limit=limit
        )
    return {
        "query": q,
        "advisory_only": True,
        "can_override_opa": False,
        "total": len(hits),
        "items": hits,
    }


@app_admin_router.get("/policy-rules/candidates")
async def list_candidate_rules(
    request: Request,
    domain: str | None = Query(default=None),
    authority: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    version: str | None = Query(default=None),
    _principal: dict[str, Any] = Depends(_require_app_admin),
) -> dict[str, Any]:
    sf = getattr(request.app.state, "session_factory", None)
    if sf is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")
    clauses: list[str] = []
    params: dict[str, Any] = {}
    if domain:
        clauses.append("UPPER(COALESCE(r.policy_domain, d.policy_domain, '')) = :dom")
        params["dom"] = domain.strip().upper()
    if authority:
        clauses.append("LOWER(COALESCE(r.issuing_authority, d.issuing_authority, '')) LIKE :auth")
        params["auth"] = f"%{authority.strip().lower()}%"
    if status_filter:
        clauses.append("UPPER(r.approval_status) = :st")
        params["st"] = status_filter.strip().upper()
    if version:
        clauses.append("r.policy_version = :ver")
        params["ver"] = version.strip()
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    async with sf() as db:
        rows = (
            await db.execute(
                text(
                    f"""
                    SELECT r.rule_id, r.document_id, d.title AS document_title,
                           d.source_filename, d.department_code,
                           COALESCE(r.policy_domain, d.policy_domain) AS policy_domain,
                           COALESCE(r.issuing_authority, d.issuing_authority) AS issuing_authority,
                           COALESCE(r.publication_date, d.publication_date) AS publication_date,
                           COALESCE(r.effective_date, d.effective_date) AS effective_date,
                           r.page_number, r.section_ref, r.applicability,
                           r.required_inputs_json, r.positive_tests_json, r.negative_tests_json,
                           r.ambiguity_notes, r.clarification_required,
                           r.effective_status, r.conflict_flag,
                           r.source_provision, r.rule_summary, r.rego_snippet,
                           r.policy_version, r.approval_status, r.approved_by,
                           r.approved_at, r.validation_note, r.active_version,
                           r.bundle_path, r.opa_policy_id, r.activated_by,
                           r.activated_at, r.runtime_verification_status,
                           r.runtime_verification_note, r.rollback_history_json,
                           r.created_at
                    FROM public.policy_candidate_rules r
                    JOIN public.policy_documents d ON d.document_id = r.document_id
                    {where_sql}
                    ORDER BY r.created_at DESC
                    LIMIT 300
                    """
                ),
                params,
            )
        ).mappings().all()
    items = [
        {
            **dict(r),
            "created_at": r["created_at"].isoformat() if hasattr(r["created_at"], "isoformat") else str(r["created_at"]),
            "approved_at": r["approved_at"].isoformat() if r["approved_at"] and hasattr(r["approved_at"], "isoformat") else None,
            "activated_at": r["activated_at"].isoformat() if r["activated_at"] and hasattr(r["activated_at"], "isoformat") else None,
        }
        for r in rows
    ]
    return {"total": len(items), "items": items}


@app_admin_router.post("/policy-rules/{rule_id}/approve")
async def approve_candidate_rule(
    rule_id: str,
    payload: CandidateRuleActionRequest,
    request: Request,
    principal: dict[str, Any] = Depends(_require_app_admin),
) -> dict[str, Any]:
    """Validate candidate Rego strictly with OPA before recording APPROVED status."""
    sf = getattr(request.app.state, "session_factory", None)
    if sf is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")
    async with sf() as db:
        row = (
            await db.execute(
                text("SELECT rule_id, rego_snippet, approval_status FROM public.policy_candidate_rules WHERE rule_id = :rid"),
                {"rid": rule_id},
            )
        ).mappings().first()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate rule not found.")
        ok, msg = validate_rego_strict(str(row["rego_snippet"]))
        if not ok:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"OPA strict validation failed; rule remains PENDING_APPROVAL: {msg}",
            )
        now_utc = datetime.now(timezone.utc)
        await db.execute(
            text(
                """
                UPDATE public.policy_candidate_rules
                SET approval_status = 'APPROVED',
                    approved_by = :by,
                    approved_at = :now,
                    validation_note = :note
                WHERE rule_id = :rid
                """
            ),
            {
                "rid": rule_id,
                "by": principal["email"],
                "now": now_utc,
                "note": f"{msg}" + (f" | {payload.note.strip()}" if payload.note.strip() else ""),
            },
        )
        await db.commit()
    return {"rule_id": rule_id, "approval_status": "APPROVED", "approved_by": principal["email"], "validation": msg}


@app_admin_router.post("/policy-rules/{rule_id}/activate")
async def activate_candidate_rule_endpoint(
    rule_id: str,
    payload: CandidateRuleActionRequest,
    request: Request,
    principal: dict[str, Any] = Depends(_require_app_admin),
) -> dict[str, Any]:
    """Atomically bundle, deploy to OPA, and runtime-verify an APPROVED candidate rule."""
    sf = getattr(request.app.state, "session_factory", None)
    if sf is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")
    cfg: Settings = request.app.state.settings
    from app.policy.opa_client import OPAClient

    opa_client = OPAClient(base_url=getattr(cfg, "opa_url", "http://127.0.0.1:8181"))
    async with sf() as db:
        try:
            return await activate_candidate_rule(
                db,
                rule_id=rule_id,
                actor_email=principal["email"],
                opa_client=opa_client,
                note=payload.note,
            )
        except LookupError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@app_admin_router.post("/policy-rules/{rule_id}/rollback")
async def rollback_candidate_rule(
    rule_id: str,
    payload: CandidateRuleActionRequest,
    request: Request,
    principal: dict[str, Any] = Depends(_require_app_admin),
) -> dict[str, Any]:
    sf = getattr(request.app.state, "session_factory", None)
    if sf is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")
    cfg: Settings = request.app.state.settings
    from app.policy.opa_client import OPAClient

    opa_client = OPAClient(base_url=getattr(cfg, "opa_url", "http://127.0.0.1:8181"))
    async with sf() as db:
        try:
            return await rollback_active_rule(
                db,
                rule_id=rule_id,
                actor_email=principal["email"],
                opa_client=opa_client,
                note=payload.note,
            )
        except LookupError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
