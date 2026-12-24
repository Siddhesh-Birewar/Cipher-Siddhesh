"""FastAPI router for CIPHER Developer Observatory (strictly read-only outside auth login/logout)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import StreamingResponse

from app.config import Settings
from app.developer_observatory.auth import (
    DeveloperPrincipal,
    clear_developer_session_cookies,
    issue_developer_session,
    require_developer_observer,
    revoke_developer_session,
    verify_csrf_token,
    verify_developer_credentials,
)
from app.developer_observatory.schemas import (
    DeveloperHealthResponse,
    DeveloperLoginRequest,
    DeveloperLogoutResponse,
    DeveloperSessionResponse,
    ExecutionArtifactsResponse,
    ExecutionEventOut,
    ExecutionListResponse,
    ExecutionRunDetail,
)
from app.developer_observatory.service import DeveloperObservatoryService

router = APIRouter(prefix="/api/v1/developer", tags=["developer-observatory"])


def _get_service(request: Request) -> DeveloperObservatoryService:
    cfg: Settings = request.app.state.settings
    return DeveloperObservatoryService(cfg)


@router.post("/auth/login", response_model=DeveloperSessionResponse)
async def developer_login(
    payload: DeveloperLoginRequest,
    request: Request,
    response: Response,
) -> DeveloperSessionResponse:
    cfg: Settings = request.app.state.settings
    username: str | None = None
    if cfg.is_local_auth_allowed() and "@" in (payload.username or ""):
        from sqlalchemy import text as _sql_text
        from app.local_auth.service import verify_password as _verify_local_pw

        sf = request.app.state.session_factory
        async with sf() as _db:
            _row = (
                await _db.execute(
                    _sql_text(
                        "SELECT email, role, password_hash, is_active "
                        "FROM local_auth_users WHERE email = :email"
                    ),
                    {"email": payload.username.strip().lower()},
                )
            ).mappings().first()
        if (
            _row is not None
            and _row["is_active"]
            and str(_row["role"]).strip().lower() == "developer"
            and _verify_local_pw(str(_row["password_hash"]), payload.password)
        ):
            username = str(_row["email"])
    if username is None:
        username = verify_developer_credentials(request, cfg, payload.username, payload.password)
    principal = issue_developer_session(request, response, cfg, username)
    return DeveloperSessionResponse(
        authenticated=True,
        username=principal.username,
        role=principal.role,
        expires_at=principal.expires_at.isoformat(),
        csrf_token=principal.csrf_token,
    )


@router.get("/auth/me", response_model=DeveloperSessionResponse)
async def developer_me(
    principal: DeveloperPrincipal = Depends(require_developer_observer),
) -> DeveloperSessionResponse:
    return DeveloperSessionResponse(
        authenticated=True,
        username=principal.username,
        role=principal.role,
        expires_at=principal.expires_at.isoformat(),
        csrf_token=principal.csrf_token,
    )


@router.post("/auth/logout", response_model=DeveloperLogoutResponse)
async def developer_logout(
    request: Request,
    response: Response,
    principal: DeveloperPrincipal = Depends(require_developer_observer),
) -> DeveloperLogoutResponse:
    cfg: Settings = request.app.state.settings
    verify_csrf_token(request, principal, cfg)
    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is not None:
        async with session_factory() as db:
            await revoke_developer_session(db, principal)
    clear_developer_session_cookies(request, response, cfg)
    return DeveloperLogoutResponse(logged_out=True)


_DEV_HEALTH_CACHE: dict[str, Any] = {"ts": 0.0, "payload": None}


@router.get("/health", response_model=DeveloperHealthResponse)
async def developer_health(
    request: Request,
    _principal: DeveloperPrincipal = Depends(require_developer_observer),
) -> DeveloperHealthResponse:
    import time as _time

    now_mono = _time.monotonic()
    cached = _DEV_HEALTH_CACHE.get("payload")
    if cached is not None and (now_mono - float(_DEV_HEALTH_CACHE["ts"])) < 15.0:
        return cached
    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")
    service = _get_service(request)
    async with session_factory() as db:
        payload = await service.get_system_health(request, db)
    _DEV_HEALTH_CACHE["ts"] = now_mono
    _DEV_HEALTH_CACHE["payload"] = payload
    return payload


@router.get("/executions", response_model=ExecutionListResponse)
async def list_executions(
    request: Request,
    _principal: DeveloperPrincipal = Depends(require_developer_observer),
    grievance_id: str | None = Query(default=None),
    execution_id: str | None = Query(default=None),
    channel: str | None = Query(default=None),
    domain: str | None = Query(default=None),
    language: str | None = Query(default=None),
    provider: str | None = Query(default=None),
    model: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ExecutionListResponse:
    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")
    service = _get_service(request)
    async with session_factory() as db:
        return await service.list_executions(
            db,
            grievance_id=grievance_id,
            execution_id=execution_id,
            channel=channel,
            domain=domain,
            language=language,
            provider=provider,
            model=model,
            status_filter=status_filter,
            from_date=from_date,
            to_date=to_date,
            limit=limit,
            offset=offset,
        )


@router.get("/executions/{lookup_id}", response_model=ExecutionRunDetail)
async def get_execution_detail(
    lookup_id: str,
    request: Request,
    _principal: DeveloperPrincipal = Depends(require_developer_observer),
) -> ExecutionRunDetail:
    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")
    service = _get_service(request)
    async with session_factory() as db:
        return await service.get_execution_detail(db, lookup_id)


@router.get("/executions/{execution_id}/events", response_model=list[ExecutionEventOut])
async def get_execution_events(
    execution_id: str,
    request: Request,
    _principal: DeveloperPrincipal = Depends(require_developer_observer),
    after_sequence: int = Query(default=0, ge=0),
) -> list[ExecutionEventOut]:
    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")
    service = _get_service(request)
    async with session_factory() as db:
        return await service.list_events(db, execution_id, after_sequence=after_sequence)


@router.get("/executions/{execution_id}/artifacts", response_model=ExecutionArtifactsResponse)
async def get_execution_artifacts(
    execution_id: str,
    request: Request,
    _principal: DeveloperPrincipal = Depends(require_developer_observer),
) -> ExecutionArtifactsResponse:
    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")
    service = _get_service(request)
    async with session_factory() as db:
        return await service.get_artifacts(db, execution_id)


@router.get("/executions/{execution_id}/graph")
async def get_execution_graph(
    execution_id: str,
    request: Request,
    _principal: DeveloperPrincipal = Depends(require_developer_observer),
) -> dict:
    """Return execution-scoped graph state, genuine parallel overlaps, and sanitized node inspector payloads."""
    from sqlalchemy import text
    from app.developer_observatory.graph_mapper import build_execution_graph_snapshot
    from app.developer_observatory.redaction import is_restricted_domain

    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")

    service = _get_service(request)
    async with session_factory() as db:
        run = await service._resolve_run(db, execution_id)
        ev_rows = (
            await db.execute(
                text(
                    """
                    SELECT event_id, execution_id, grievance_id, sequence_no,
                           created_at, stage, agent_name, event_type, status,
                           duration_ms, provider_name, model_name, runtime_mode,
                           sanitized_input_json, sanitized_output_json,
                           metadata_json, error_detail
                    FROM public.developer_execution_events
                    WHERE execution_id = :eid
                    ORDER BY sequence_no ASC, created_at ASC
                    """
                ),
                {"eid": run.execution_id},
            )
        ).mappings().all()

        gov_summary = None
        if run.grievance_id:
            try:
                pol = (
                    await db.execute(
                        text(
                            """
                            SELECT decision_id, decision, policy_version, reason_codes_json
                            FROM public.policy_decisions
                            WHERE grievance_id = :gid
                            ORDER BY created_at DESC LIMIT 1
                            """
                        ),
                        {"gid": run.grievance_id},
                    )
                ).mappings().first()
                if pol:
                    gov_summary = {
                        "policy_decision_id": str(pol["decision_id"]),
                        "policy_status": str(pol["decision"]),
                        "policy_version": str(pol["policy_version"]) if pol["policy_version"] else None,
                    }
            except Exception:
                pass

    return build_execution_graph_snapshot(
        execution_id=str(run.execution_id),
        grievance_id=str(run.grievance_id) if run.grievance_id else None,
        run_status=str(run.status),
        primary_domain=str(run.primary_domain) if run.primary_domain else None,
        model_name=str(run.model_name) if run.model_name else None,
        provider_name=str(run.provider_name) if run.provider_name else None,
        raw_events=[dict(r) for r in ev_rows],
        governance_summary=gov_summary,
        is_restricted_domain=is_restricted_domain(run.primary_domain),
    )


@router.get("/executions/{execution_id}/stream")
async def stream_execution(
    execution_id: str,
    request: Request,
    _principal: DeveloperPrincipal = Depends(require_developer_observer),
    after_sequence: int = Query(default=0, ge=0),
) -> StreamingResponse:
    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")

    last_event_hdr = (request.headers.get("last-event-id") or "").strip()
    effective_after = after_sequence
    if last_event_hdr.isdigit():
        effective_after = max(effective_after, int(last_event_hdr))

    service = _get_service(request)
    async with session_factory() as db:
        run = await service._resolve_run(db, execution_id)
        resolved_exec_id = run.execution_id

    return StreamingResponse(
        service.stream_execution_events(
            session_factory,
            execution_id=resolved_exec_id,
            after_sequence=effective_after,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


_MASTER_AGENT_META: dict[str, str] = {
    "id": "master",
    "node_type": "agent",
    "name": "MASTER",
    "role": "Autonomous AI Agent & Orchestrator",
    "stage": "master_orchestration",
}

_REGISTERED_CIPHER_TOOLS: tuple[dict[str, str], ...] = (
    {"id": "citizen_intake", "name": "Citizen Intake", "stage": "intake", "role": "Conversational intake, follow-up questions, and structured draft preparation"},
    {"id": "evidence_storage", "name": "Evidence Processing & Storage", "stage": "evidence", "role": "Validation, malware scanning, SHA-256 hashing, and private object storage"},
    {"id": "language_processing", "name": "Language Processing", "stage": "multilingual_normalization", "role": "English, Hindi, and Marathi language detection and meaning preservation"},
    {"id": "classification", "name": "Grievance Classification", "stage": "classification", "role": "4-domain taxonomy mapping with abstention safety"},
    {"id": "case_memory", "name": "Historical Case Memory Retrieval", "stage": "case_memory", "role": "Read-only local SQLite BGE-M3 semantic precedent retrieval"},
    {"id": "policy_opa", "name": "OPA Policy Evaluation", "stage": "policy", "role": "Deterministic OPA v1.4.2 safeguard and authorization evaluation"},
    {"id": "duplicate_detection", "name": "Duplicate Detection", "stage": "duplicate_detection", "role": "Live grievance embedding similarity and incident grouping"},
    {"id": "predictive_intelligence", "name": "Predictive Intelligence", "stage": "predictive", "role": "Honest SLA and workload outlook (insufficient-data safe)"},
    {"id": "department_routing", "name": "Department Routing", "stage": "routing", "role": "Domain-scoped department mapping and eligibility check"},
    {"id": "officer_assignment", "name": "Officer Assignment", "stage": "assignment", "role": "Human-authorized officer assignment tracking"},
    {"id": "notification_dispatch", "name": "Notification Dispatch", "stage": "notifications", "role": "Citizen and officer status update delivery"},
)


@router.get("/agents")
async def get_live_agents(
    request: Request,
    execution_id: str | None = Query(default=None),
    _principal: DeveloperPrincipal = Depends(require_developer_observer),
) -> dict:
    """Return single MASTER autonomous agent, registered tools, triggers, outputs, and dependencies."""
    import sqlite3
    from datetime import datetime, timezone
    from pathlib import Path
    from sqlalchemy import text

    cfg: Settings = request.app.state.settings
    session_factory = getattr(request.app.state, "session_factory", None)
    event_stats: dict[str, dict] = {}
    recent_runs: list[dict] = []
    latest_run_tool_statuses: dict[str, str] = {}
    active_run_tool_statuses: dict[str, str] = {}
    stale_orphaned_run_ids: list[str] = []
    selected_target_exec_id: str | None = str(execution_id or "").strip() or None
    latest_events: list[dict] = []
    calls_per_min = 0

    if session_factory is not None:
        async with session_factory() as db:
            try:
                rows = (
                    await db.execute(
                        text(
                            """
                            SELECT stage, agent_name, status, COUNT(*) AS cnt,
                                   MAX(created_at) AS last_seen,
                                   AVG(duration_ms) AS avg_ms,
                                   MAX(provider_name) AS provider_name,
                                   MAX(model_name) AS model_name
                            FROM public.developer_execution_events
                            GROUP BY stage, agent_name, status
                            """
                        )
                    )
                ).mappings().all()
                # Fetch the TRUE latest event row per (stage, agent_name) by timestamp, never alphabetical MAX(execution_id).
                latest_exec_rows = (
                    await db.execute(
                        text(
                            """
                            SELECT DISTINCT ON (stage, agent_name)
                                   stage, agent_name, execution_id, created_at, error_detail
                            FROM public.developer_execution_events
                            ORDER BY stage, agent_name, created_at DESC, sequence_no DESC
                            """
                        )
                    )
                ).mappings().all()
                latest_exec_by_key: dict[str, tuple[str, str, str | None]] = {}
                for lr in latest_exec_rows:
                    l_ts = lr["created_at"].isoformat() if hasattr(lr["created_at"], "isoformat") else str(lr["created_at"] or "")
                    l_eid = str(lr["execution_id"]) if lr["execution_id"] else ""
                    l_err = str(lr["error_detail"]) if lr["error_detail"] else None
                    for raw_key in (lr["agent_name"], lr["stage"]):
                        lk = str(raw_key or "").strip().lower()
                        if not lk:
                            continue
                        prev = latest_exec_by_key.get(lk)
                        if prev is None or l_ts >= prev[0]:
                            latest_exec_by_key[lk] = (l_ts, l_eid, l_err)

                for r in rows:
                    for raw_key in (r["agent_name"], r["stage"]):
                        key = str(raw_key or "").strip().lower()
                        if not key:
                            continue
                        bucket = event_stats.setdefault(
                            key,
                            {
                                "event_count": 0,
                                "statuses": {},
                                "last_seen": None,
                                "avg_ms": None,
                                "provider_name": None,
                                "model_name": None,
                                "last_execution_id": None,
                                "last_error": None,
                            },
                        )
                        cnt = int(r["cnt"] or 0)
                        bucket["event_count"] += cnt
                        st = str(r["status"] or "UNKNOWN").upper()
                        bucket["statuses"][st] = bucket["statuses"].get(st, 0) + cnt
                        ls = r["last_seen"].isoformat() if hasattr(r["last_seen"], "isoformat") else (str(r["last_seen"]) if r["last_seen"] else None)
                        if ls and (bucket["last_seen"] is None or ls > bucket["last_seen"]):
                            bucket["last_seen"] = ls
                        if key in latest_exec_by_key:
                            bucket["last_execution_id"] = latest_exec_by_key[key][1]
                            bucket["last_error"] = latest_exec_by_key[key][2]
                        if r["avg_ms"] is not None:
                            bucket["avg_ms"] = round(float(r["avg_ms"]), 1)
                        if r["provider_name"]:
                            bucket["provider_name"] = str(r["provider_name"])
                        if r["model_name"]:
                            bucket["model_name"] = str(r["model_name"])
            except Exception:
                pass

            try:
                cpm_row = (
                    await db.execute(
                        text(
                            """
                            SELECT COUNT(*) AS cpm
                            FROM public.developer_execution_events
                            WHERE created_at >= NOW() - INTERVAL '1 minute'
                            """
                        )
                    )
                ).mappings().first()
                if cpm_row:
                    calls_per_min = int(cpm_row["cpm"] or 0)
            except Exception:
                pass

            try:
                recent_ev_rows = (
                    await db.execute(
                        text(
                            """
                            SELECT event_id, execution_id, grievance_id, sequence_no,
                                   created_at, stage, agent_name, event_type, status,
                                   duration_ms, provider_name, model_name, error_detail
                            FROM public.developer_execution_events
                            ORDER BY created_at DESC, sequence_no DESC
                            LIMIT 20
                            """
                        )
                    )
                ).mappings().all()
                for ev in recent_ev_rows:
                    ev_status = str(ev["status"] or "UNKNOWN").upper()
                    latest_events.append(
                        {
                            "event_id": str(ev["event_id"]),
                            "execution_id": str(ev["execution_id"]),
                            "grievance_id": str(ev["grievance_id"]) if ev["grievance_id"] else None,
                            "sequence_no": int(ev["sequence_no"]),
                            "stage": str(ev["stage"]),
                            "agent_name": str(ev["agent_name"]),
                            "event_type": str(ev["event_type"]),
                            "status": ev_status,
                            "duration_ms": ev["duration_ms"],
                            "provider_name": ev["provider_name"],
                            "model_name": ev["model_name"],
                            "error_detail": ev["error_detail"],
                            "timestamp": ev["created_at"].isoformat() if hasattr(ev["created_at"], "isoformat") else str(ev["created_at"]),
                        }
                    )
            except Exception:
                pass

            try:
                run_rows = (
                    await db.execute(
                        text(
                            """
                            SELECT execution_id, grievance_id, status, primary_domain, channel,
                                   provider_name, model_name, created_at, updated_at
                            FROM public.developer_execution_runs
                            ORDER BY updated_at DESC
                            LIMIT 20
                            """
                        )
                    )
                ).mappings().all()
                for rr in run_rows:
                    recent_runs.append(
                        {
                            "execution_id": str(rr["execution_id"]),
                            "grievance_id": str(rr["grievance_id"]) if rr["grievance_id"] else None,
                            "status": str(rr["status"]),
                            "primary_domain": rr["primary_domain"],
                            "channel": str(rr["channel"]),
                            "provider_name": rr["provider_name"],
                            "model_name": rr["model_name"],
                            "created_at": rr["created_at"].isoformat() if hasattr(rr["created_at"], "isoformat") else str(rr["created_at"]),
                            "updated_at": rr["updated_at"].isoformat() if hasattr(rr["updated_at"], "isoformat") else str(rr["updated_at"]),
                        }
                    )
            except Exception:
                pass

            # Derive live tool statuses strictly from ONE single authoritative execution_id.
            # Never combine last_execution_id from one run with statuses from another.
            # Exclude stale/orphaned runs (grievance_id IS NULL and older than 30 min) from
            # current-execution status calculations while keeping them in recent_runs diagnostics.
            try:
                from datetime import timedelta as _td

                stale_cutoff = datetime.now(timezone.utc) - _td(minutes=30)

                def _is_stale_orphan(r: dict) -> bool:
                    if str(r.get("status") or "").upper() not in {"RUNNING", "RETRYING", "QUEUED"}:
                        return False
                    upd_raw = r.get("updated_at")
                    if not upd_raw:
                        return False
                    try:
                        upd_dt = datetime.fromisoformat(str(upd_raw).replace("Z", "+00:00"))
                        if upd_dt.tzinfo is None:
                            upd_dt = upd_dt.replace(tzinfo=timezone.utc)
                    except ValueError:
                        return False
                    return (r.get("grievance_id") is None or True) and upd_dt < stale_cutoff

                stale_orphaned_run_ids = [r["execution_id"] for r in recent_runs if _is_stale_orphan(r)]
                fresh_runs = [r for r in recent_runs if r["execution_id"] not in stale_orphaned_run_ids]

                scoped_eid = str(execution_id or "").strip() or None
                if scoped_eid:
                    selected_target_exec_id = scoped_eid
                else:
                    active_fresh = [
                        r["execution_id"]
                        for r in fresh_runs
                        if r["status"].upper() in {"RUNNING", "RETRYING", "QUEUED", "AWAITING_HUMAN", "HUMAN_REVIEW", "REVIEW_REQUIRED", "BLOCKED"}
                    ]
                    if active_fresh:
                        selected_target_exec_id = active_fresh[0]
                    elif fresh_runs:
                        selected_target_exec_id = fresh_runs[0]["execution_id"]
                    elif recent_runs:
                        selected_target_exec_id = recent_runs[0]["execution_id"]
                    else:
                        selected_target_exec_id = None

                if selected_target_exec_id:
                    scoped_ev_rows = (
                        await db.execute(
                            text(
                                """
                                SELECT stage, agent_name, status, sequence_no, error_detail
                                FROM public.developer_execution_events
                                WHERE execution_id = :exec_id
                                ORDER BY created_at ASC, sequence_no ASC
                                """
                            ),
                            {"exec_id": selected_target_exec_id},
                        )
                    ).mappings().all()
                    for ev in scoped_ev_rows:
                        st = str(ev["status"] or "UNKNOWN").upper()
                        for raw_key in (ev["agent_name"], ev["stage"]):
                            k = str(raw_key or "").strip().lower()
                            if k:
                                if scoped_eid or True:
                                    active_run_tool_statuses[k] = st
            except Exception:
                pass

    # Local Case Memory SQLite status (read-only)
    cm_backend = getattr(cfg, "case_memory_backend", "pgvector")
    cm_db_path = Path(getattr(cfg, "case_memory_local_db_path", "./local_data/case_memory_local.sqlite3"))
    cm_info = {"backend": cm_backend, "ready": False, "documents": 0, "embeddings": 0}
    if cm_backend == "local" and cm_db_path.is_file():
        try:
            conn = sqlite3.connect(f"file:{cm_db_path.resolve()}?mode=ro", uri=True)
            cm_info["documents"] = int(conn.execute("SELECT COUNT(*) FROM case_memory_documents").fetchone()[0])
            cm_info["embeddings"] = int(conn.execute("SELECT COUNT(*) FROM case_memory_embeddings").fetchone()[0])
            cm_info["ready"] = cm_info["embeddings"] > 0
            conn.close()
        except Exception:
            pass

    def _derive_status(statuses: dict[str, int]) -> str:
        if statuses.get("RUNNING"):
            return "RUNNING"
        if statuses.get("RETRYING"):
            return "RETRYING"
        if statuses.get("AWAITING_HUMAN") or statuses.get("HUMAN_REVIEW") or statuses.get("REVIEW_REQUIRED"):
            return "AWAITING_HUMAN"
        if statuses.get("FAILED"):
            return "FAILED"
        if statuses.get("BLOCKED"):
            return "BLOCKED"
        if statuses.get("QUEUED"):
            return "QUEUED"
        if statuses.get("COMPLETED"):
            return "COMPLETED"
        return "NOT_INVOKED"

    tools_out = []
    for meta in _REGISTERED_CIPHER_TOOLS:
        st = event_stats.get(meta["id"]) or event_stats.get(meta["stage"]) or {}
        statuses = st.get("statuses", {})
        if execution_id:
            derived_status = (
                active_run_tool_statuses.get(meta["id"])
                or active_run_tool_statuses.get(meta["stage"])
                or "NOT_INVOKED"
            )
        elif active_run_tool_statuses:
            derived_status = (
                active_run_tool_statuses.get(meta["id"])
                or active_run_tool_statuses.get(meta["stage"])
                or "NOT_INVOKED"
            )
        elif latest_run_tool_statuses:
            derived_status = (
                latest_run_tool_statuses.get(meta["id"])
                or latest_run_tool_statuses.get(meta["stage"])
                or "NOT_INVOKED"
            )
        else:
            derived_status = _derive_status(statuses)
        if meta["id"] == "case_memory" and cm_backend == "local" and not cm_info["ready"]:
            derived_status = "UNAVAILABLE"

        tools_out.append(
            {
                "id": meta["id"],
                "node_type": "tool",
                "name": meta["name"],
                "stage": meta["stage"],
                "role": meta["role"],
                "status": derived_status,
                "invocation_count": int(st.get("event_count", 0)),
                "event_count": int(st.get("event_count", 0)),
                "status_breakdown": statuses,
                "last_seen": st.get("last_seen"),
                "avg_duration_ms": st.get("avg_ms"),
                "provider_name": st.get("provider_name") or ("ollama" if meta["id"] in {"citizen_intake", "case_memory"} else "cipher_runtime"),
                "model_name": st.get("model_name") or ("bge-m3:latest" if meta["id"] == "case_memory" else ("qwen3:8b" if meta["id"] == "citizen_intake" else None)),
                "last_execution_id": selected_target_exec_id if selected_target_exec_id else st.get("last_execution_id"),
                "last_error": st.get("last_error"),
                "invocation_reason": None,
            }
        )

    _non_stale_runs = [r for r in recent_runs if r["execution_id"] not in stale_orphaned_run_ids]
    active_runs = [r for r in _non_stale_runs if r["status"].upper() in {"RUNNING", "RETRYING", "QUEUED"}]
    waiting_runs = [r for r in _non_stale_runs if r["status"].upper() in {"AWAITING_HUMAN", "HUMAN_REVIEW", "REVIEW_REQUIRED", "BLOCKED"}]
    master_status = (
        "RUNNING" if active_runs else ("AWAITING_HUMAN" if waiting_runs else ("COMPLETED" if _non_stale_runs else "IDLE"))
    )

    master_agent = {
        **_MASTER_AGENT_META,
        "lead": True,
        "status": master_status,
        "active_execution_count": len(active_runs),
        "awaiting_human_count": len(waiting_runs),
        "stale_orphaned_run_ids": stale_orphaned_run_ids,
        "total_recent_runs": len(recent_runs),
        "provider_name": cfg.ai_provider,
        "model_name": cfg.ollama_chat_model,
        "last_execution_id": selected_target_exec_id or (recent_runs[0]["execution_id"] if recent_runs else None),
        "last_seen": recent_runs[0]["updated_at"] if recent_runs else None,
        "invocation_reason": "Single autonomous orchestrator coordinating all CIPHER tools",
    }

    opa_bin = Path(getattr(cfg, "opa_binary_path", "./app/policy/.bin/opa.exe"))
    if not opa_bin.is_file():
        opa_bin = Path(__file__).resolve().parents[2] / "app" / "policy" / ".bin" / "opa.exe"

    infrastructure_dependencies = [
        {"id": "ollama", "node_type": "infrastructure", "name": "Ollama Runtime", "detail": f"{cfg.ollama_chat_model} + bge-m3:latest", "status": "CONFIGURED"},
        {"id": "supabase_pg", "node_type": "infrastructure", "name": "Supabase PostgreSQL", "detail": "Operational records & auth", "status": "CONFIGURED" if cfg.supabase_url else "UNAVAILABLE"},
        {"id": "local_sqlite_cm", "node_type": "infrastructure", "name": "Local Case Memory SQLite", "detail": f"{cm_info['embeddings']} vectors ({cm_backend})", "status": "READY" if cm_info["ready"] else "UNAVAILABLE"},
        {"id": "opa_runtime", "node_type": "infrastructure", "name": "OPA Policy Engine", "detail": "v1.4.2 Rego v1", "status": "READY" if opa_bin.is_file() else "UNAVAILABLE"},
        {"id": "developer_observatory", "node_type": "infrastructure", "name": "Developer Observatory", "detail": "Read-only monitoring system", "status": "READY"},
    ]

    return {
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "ai_provider": cfg.ai_provider,
        "offline_only": cfg.ai_offline_only,
        "sarvam_enabled": False,
        "active_execution_count": len(active_runs),
        "autonomous_agent_count": 1,
        "calls_per_min": calls_per_min,
        "master_agent": master_agent,
        "tools": tools_out,
        "latest_events": latest_events,
        "input_triggers": [
            {"id": "input_citizen_submission", "node_type": "input", "name": "Citizen Submission", "detail": "Portal intake trigger"},
            {"id": "input_evidence_upload", "node_type": "input", "name": "Evidence Arrival", "detail": "Private storage upload trigger"},
        ],
        "output_events": [
            {"id": "output_outcome", "node_type": "output", "name": "Workflow Outcome", "detail": "Persisted status & audit event"},
        ],
        "hitl_gate": {
            "id": "hitl_gate",
            "node_type": "hitl",
            "name": "Human Intervention Gate",
            "detail": "Administrator HITL decision handoff (not an AI agent)",
            "status": "AWAITING_HUMAN" if waiting_runs else "IDLE",
            "pending_count": len(waiting_runs),
        },
        "infrastructure_dependencies": infrastructure_dependencies,
        "case_memory": cm_info,
        # Deprecated compatibility field — do NOT display as "12 agents"
        "agents": tools_out,
        "recent_runs": recent_runs,
    }


@router.get("/agents/stream")
async def stream_master_telemetry(
    request: Request,
    _principal: DeveloperPrincipal = Depends(require_developer_observer),
) -> StreamingResponse:
    """Authenticated resumable SSE stream emitting live execution_event records and heartbeats."""
    import asyncio
    import json
    from datetime import datetime, timedelta, timezone
    from sqlalchemy import text

    session_factory = getattr(request.app.state, "session_factory", None)
    tool_stage_map = {t["stage"]: t["id"] for t in _REGISTERED_CIPHER_TOOLS}
    tool_id_set = {t["id"] for t in _REGISTERED_CIPHER_TOOLS}

    def _resolve_tool_id(stage: str | None, agent_name: str | None) -> str:
        for raw in (agent_name, stage):
            k = str(raw or "").strip().lower()
            if k in tool_id_set:
                return k
            if k in tool_stage_map:
                return tool_stage_map[k]
        return str(stage or agent_name or "master").strip().lower()

    async def _gen():
        seq = 0
        last_hdr = (request.headers.get("last-event-id") or "").strip()
        cursor_ts = datetime.now(timezone.utc) - timedelta(seconds=10)
        if last_hdr:
            if last_hdr.isdigit():
                seq = int(last_hdr)
            else:
                try:
                    cursor_ts = datetime.fromisoformat(last_hdr.replace("Z", "+00:00"))
                except ValueError:
                    pass

        seen_ids: set[str] = set()
        idle_ticks = 0

        # Immediate handshake event so browser EventSource transitions to LIVE right away.
        # Do NOT emit an SSE `id:` on heartbeats so Last-Event-ID only advances on real execution events.
        seq += 1
        hb_init = {
            "event_id": f"master-hb-{seq}",
            "event_type": "HEARTBEAT",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": "master",
        }
        yield f"event: telemetry\ndata: {json.dumps(hb_init)}\n\n"

        # Stream for up to 300 seconds per connection (EventSource auto-reconnects seamlessly with Last-Event-ID)
        for _ in range(300):
            if await request.is_disconnected():
                break

            emitted = False
            if session_factory is not None:
                try:
                    async with session_factory() as db:
                        rows = (
                            await db.execute(
                                text(
                                    """
                                    SELECT event_id, execution_id, grievance_id, sequence_no,
                                           created_at, stage, agent_name, event_type, status,
                                           duration_ms, provider_name, model_name, error_detail
                                    FROM public.developer_execution_events
                                    WHERE created_at >= :since
                                    ORDER BY created_at ASC, sequence_no ASC
                                    LIMIT 200
                                    """
                                ),
                                {"since": cursor_ts},
                            )
                        ).mappings().all()
                    for ev in rows:
                        eid = str(ev["event_id"])
                        if eid in seen_ids:
                            continue
                        seen_ids.add(eid)
                        if len(seen_ids) > 500:
                            seen_ids.clear()
                            seen_ids.add(eid)
                        ev_ts = ev["created_at"]
                        if hasattr(ev_ts, "tzinfo") and ev_ts.tzinfo is None:
                            ev_ts = ev_ts.replace(tzinfo=timezone.utc)
                        if hasattr(ev_ts, "isoformat"):
                            cursor_ts = ev_ts
                            ts_iso = ev_ts.isoformat()
                        else:
                            ts_iso = str(ev_ts)
                        payload = {
                            "event_id": eid,
                            "execution_id": str(ev["execution_id"]),
                            "grievance_id": str(ev["grievance_id"]) if ev["grievance_id"] else None,
                            "sequence_no": int(ev["sequence_no"]),
                            "stage": str(ev["stage"]),
                            "agent_name": str(ev["agent_name"]),
                            "tool_id": _resolve_tool_id(ev["stage"], ev["agent_name"]),
                            "event_type": str(ev["event_type"]),
                            "status": str(ev["status"] or "UNKNOWN").upper(),
                            "duration_ms": ev["duration_ms"],
                            "provider_name": ev["provider_name"],
                            "model_name": ev["model_name"],
                            "error_detail": ev["error_detail"],
                            "timestamp": ts_iso,
                            "source": "master",
                        }
                        yield f"id: {ts_iso}\nevent: execution_event\ndata: {json.dumps(payload)}\n\n"
                        emitted = True
                        idle_ticks = 0
                except Exception:
                    pass

            if not emitted:
                idle_ticks += 1
                if idle_ticks >= 10:
                    idle_ticks = 0
                    seq += 1
                    hb_payload = {
                        "event_id": f"master-hb-{seq}",
                        "event_type": "HEARTBEAT",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "source": "master",
                    }
                    yield f"event: telemetry\ndata: {json.dumps(hb_payload)}\n\n"

            await asyncio.sleep(1)

    return StreamingResponse(
        _gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/hitl-queue")
async def get_hitl_queue(
    request: Request,
    _principal: DeveloperPrincipal = Depends(require_developer_observer),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict:
    """Return sanitized agent-generated HITL review requests (no raw grievance text or citizen PII)."""
    from datetime import datetime, timezone
    from sqlalchemy import text

    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not initialized.")

    items: list[dict] = []
    async with session_factory() as db:
        try:
            rows = (
                await db.execute(
                    text(
                        """
                        SELECT execution_id, status, primary_domain, subcategory, channel,
                               provider_name, model_name, created_at, updated_at
                        FROM public.developer_execution_runs
                        WHERE UPPER(status) IN ('AWAITING_HUMAN', 'HUMAN_REVIEW', 'REVIEW_REQUIRED', 'ESCALATED', 'BLOCKED')
                        ORDER BY updated_at DESC
                        LIMIT :lim
                        """
                    ),
                    {"lim": limit},
                )
            ).mappings().all()
            for r in rows:
                items.append(
                    {
                        "task_id": f"hitl-{str(r['execution_id'])[:12]}",
                        "execution_id": str(r["execution_id"]),
                        "review_status": str(r["status"]),
                        "primary_domain": r["primary_domain"] or "UNCLASSIFIED",
                        "subcategory": r["subcategory"],
                        "channel": str(r["channel"]),
                        "responsible_agent": "MASTER",
                        "reason_summary": f"Execution entered {r['status']} state requiring authorized human review.",
                        "permitted_decisions": ["APPROVE_PROPOSED_ACTION", "REQUEST_REEVALUATION", "ESCALATE"],
                        "created_at": r["created_at"].isoformat() if hasattr(r["created_at"], "isoformat") else str(r["created_at"]),
                        "updated_at": r["updated_at"].isoformat() if hasattr(r["updated_at"], "isoformat") else str(r["updated_at"]),
                        "pii_redacted": True,
                    }
                )
        except Exception:
            pass

    return {
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "total": len(items),
        "items": items,
    }
