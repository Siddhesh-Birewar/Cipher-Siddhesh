"""FastAPI router for n8n service integration (Phase 2.1 + Phase 2.4)."""

from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.failures.auth import (
    OPERATOR_MUTATION_ROLES,
    OperatorPrincipal,
    require_operator_mutation,
    require_operator_read,
)
from app.failures.schemas import (
    FailureCancelRequest,
    FailureClaimRequest,
    FailureDueListResponse,
    FailureListResponse,
    FailureRecordResponse,
    FailureRecoveryPlanResponse,
    FailureReportRequest,
    FailureResolveRequest,
    FailureRetryResultRequest,
    FailureSummaryResponse,
    OperatorFailureActionRequest,
)
from app.n8n.auth import N8nServiceContext, require_n8n_service_auth
from app.n8n.schemas import (
    N8nAIFailureRequest,
    N8nAIFailureResponse,
    N8nAIResultRequest,
    N8nAIResultResponse,
    N8nChannel,
    N8nConfirmRegistrationRequest,
    N8nConfirmRegistrationResponse,
    N8nContextResponse,
    N8nEvidenceUploadResponse,
    N8nExtractionEnqueueRequest,
    N8nExtractionFailureRequest,
    N8nExtractionStatusResponse,
    N8nIngestRequest,
    N8nIngestResponse,
    N8nPendingExtractionItem,
    N8nPendingExtractionListResponse,
)
from app.storage.supabase_storage import SupabaseStorageAdapter

router = APIRouter(prefix="/api/v1/n8n", tags=["n8n-integration"])


class N8nStatusResponse(BaseModel):
    status: str
    service: str
    n8n_enabled: bool
    hmac_signing_enabled: bool
    database_configured: bool
    storage_backend: str
    evidence_bucket: str
    evidence_bucket_private: bool
    taxonomy_configured: bool


async def _get_session(request: Request):
    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        yield session


@router.get("/status", response_model=N8nStatusResponse)
async def n8n_status(
    request: Request,
    ctx: N8nServiceContext = Depends(require_n8n_service_auth),
) -> N8nStatusResponse:
    """Return non-sensitive CIPHER backend readiness for authenticated n8n workflows."""
    settings = request.app.state.settings
    taxonomy_bundle = getattr(request.app.state, "taxonomy_bundle", None)
    taxonomy_ok = bool(taxonomy_bundle and not taxonomy_bundle.missing_files)
    db_ok = getattr(request.app.state, "session_factory", None) is not None
    evidence_storage = getattr(request.app.state, "evidence_storage", None)
    active_storage = (
        "supabase"
        if isinstance(evidence_storage, SupabaseStorageAdapter)
        else ("local" if evidence_storage is not None else "unconfigured")
    )

    return N8nStatusResponse(
        status="ok",
        service="cipher-n8n-gateway",
        n8n_enabled=bool(settings.n8n_enabled),
        hmac_signing_enabled=bool(settings.get_n8n_webhook_signing_secret() or ctx.hmac_verified),
        database_configured=db_ok,
        storage_backend=active_storage,
        evidence_bucket=settings.supabase_storage_bucket,
        evidence_bucket_private=bool(settings.supabase_storage_private),
        taxonomy_configured=taxonomy_ok,
    )


@router.post("/intake/ingest", response_model=N8nIngestResponse)
async def n8n_ingest_message(
    payload: N8nIngestRequest,
    request: Request,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> N8nIngestResponse:
    """Persist an external channel message idempotently before AI processing."""
    svc = request.app.state.n8n_service
    return await svc.ingest_external_message(session, payload)


@router.get("/conversations/context", response_model=N8nContextResponse)
async def n8n_get_conversation_context(
    request: Request,
    conversation_id: str = Query(..., min_length=1, max_length=64),
    channel: N8nChannel = Query(...),
    external_account_id: str = Query(..., min_length=1, max_length=128),
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> N8nContextResponse:
    """Retrieve channel-isolated conversation history, question ledger, and evidence metadata."""
    svc = request.app.state.n8n_service
    return await svc.get_conversation_context(
        session,
        conversation_id=conversation_id,
        channel=channel,
        external_account_id=external_account_id,
    )


@router.post("/evidence", response_model=N8nEvidenceUploadResponse)
async def n8n_upload_evidence(
    request: Request,
    channel: N8nChannel = Form(...),
    external_account_id: str = Form(..., min_length=1, max_length=128),
    conversation_id: str = Form(..., min_length=1, max_length=64),
    draft_id: str = Form(..., min_length=1, max_length=64),
    message_id: str = Form(..., min_length=1, max_length=64),
    file: UploadFile = File(...),
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> N8nEvidenceUploadResponse:
    """Validate, malware-scan, hash, and store citizen evidence in private Supabase Storage."""
    svc = request.app.state.n8n_service
    data = await file.read()
    return await svc.upload_evidence(
        session,
        channel=channel,
        external_account_id=external_account_id,
        conversation_id=conversation_id,
        draft_id=draft_id,
        message_id=message_id,
        filename=file.filename or "attachment.bin",
        mime_type=file.content_type or "application/octet-stream",
        data=data,
    )


@router.post("/intake/ai-result", response_model=N8nAIResultResponse)
async def n8n_submit_ai_result(
    payload: N8nAIResultRequest,
    request: Request,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> N8nAIResultResponse:
    """Validate and persist n8n Sarvam AI structured extraction while enforcing OneTimeQuestionEngine."""
    svc = request.app.state.n8n_service
    return await svc.submit_ai_result(session, payload)


@router.post("/intake/ai-failure", response_model=N8nAIFailureResponse)
async def n8n_report_ai_failure(
    payload: N8nAIFailureRequest,
    request: Request,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> N8nAIFailureResponse:
    """Record an explicit AI processing failure while preserving original citizen input for retry."""
    svc = request.app.state.n8n_service
    return await svc.report_ai_failure(session, payload)


@router.post("/intake/confirm", response_model=N8nConfirmRegistrationResponse)
async def n8n_confirm_registration(
    payload: N8nConfirmRegistrationRequest,
    request: Request,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> N8nConfirmRegistrationResponse:
    """Relay explicit citizen confirmation to the authoritative CIPHER registration service."""
    svc = request.app.state.n8n_service
    return await svc.confirm_registration(session, payload)


@router.get("/evidence/pending", response_model=N8nPendingExtractionListResponse)
async def n8n_list_pending_extractions(
    request: Request,
    limit: int = Query(default=10, ge=1, le=50),
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> N8nPendingExtractionListResponse:
    """List pending/queued/retryable evidence extraction jobs for n8n orchestration."""
    ext_svc = request.app.state.extraction_service
    jobs = await ext_svc.list_pending_jobs(session, limit=limit)
    return N8nPendingExtractionListResponse(
        count=len(jobs),
        jobs=[N8nPendingExtractionItem(**j) for j in jobs],
    )


@router.post("/evidence/{evidence_id}/extract", response_model=N8nExtractionStatusResponse)
async def n8n_enqueue_extraction(
    evidence_id: str,
    request: Request,
    payload: N8nExtractionEnqueueRequest | None = None,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> N8nExtractionStatusResponse:
    """Idempotently enqueue (or return completed) extraction for an evidence item."""
    ext_svc = request.app.state.extraction_service
    run_inline = bool(payload.run_inline) if payload is not None else False
    try:
        await ext_svc.enqueue_extraction(
            session,
            evidence_id=evidence_id,
            session_factory=request.app.state.session_factory,
            run_inline=run_inline,
        )
        data = await ext_svc.get_status_dict(session, evidence_id=evidence_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    return N8nExtractionStatusResponse(**data)


@router.get("/evidence/{evidence_id}/extraction", response_model=N8nExtractionStatusResponse)
async def n8n_get_extraction_status(
    evidence_id: str,
    request: Request,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> N8nExtractionStatusResponse:
    """Retrieve extraction job status, engine metadata, and untrusted extracted text."""
    ext_svc = request.app.state.extraction_service
    try:
        data = await ext_svc.get_status_dict(session, evidence_id=evidence_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return N8nExtractionStatusResponse(**data)


@router.post("/evidence/{evidence_id}/extraction-failure", response_model=N8nExtractionStatusResponse)
async def n8n_record_extraction_failure(
    evidence_id: str,
    payload: N8nExtractionFailureRequest,
    request: Request,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> N8nExtractionStatusResponse:
    """Record a safe extraction failure with bounded retries while preserving original evidence."""
    ext_svc = request.app.state.extraction_service
    try:
        await ext_svc.record_failure(
            session,
            evidence_id=evidence_id,
            error_code=payload.error_code,
            error_message=payload.error_message,
        )
        data = await ext_svc.get_status_dict(session, evidence_id=evidence_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return N8nExtractionStatusResponse(**data)


@router.post("/failures/report", response_model=FailureRecordResponse)
async def n8n_report_failure(
    payload: FailureReportRequest,
    request: Request,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> FailureRecordResponse:
    """Idempotently record and classify a processing or workflow failure."""
    svc = request.app.state.failure_service
    return await svc.report_failure(session, payload)


@router.get("/failures", response_model=FailureListResponse)
async def n8n_list_failures(
    request: Request,
    channel: str | None = Query(default=None, max_length=32),
    operation_type: str | None = Query(default=None, max_length=64),
    failure_category: str | None = Query(default=None, max_length=48),
    state: str | None = Query(default=None, max_length=32),
    from_time: datetime | None = Query(default=None),
    to_time: datetime | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> FailureListResponse:
    """Retrieve filtered failure records and aggregate summary counts."""
    svc = request.app.state.failure_service
    return await svc.list_failures(
        session,
        channel=channel,
        operation_type=operation_type,
        failure_category=failure_category,
        state=state,
        from_time=from_time,
        to_time=to_time,
        limit=limit,
    )


@router.get("/failures/due", response_model=FailureDueListResponse)
async def n8n_get_due_failures(
    request: Request,
    limit: int = Query(default=20, ge=1, le=50),
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> FailureDueListResponse:
    """Retrieve bounded due retries eligible for atomic claim."""
    svc = request.app.state.failure_service
    return await svc.get_due_retries(session, limit=limit)


@router.get("/failures/summary", response_model=FailureSummaryResponse)
async def n8n_failures_summary(
    request: Request,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> FailureSummaryResponse:
    """Return aggregate operational failure counts across lifecycle states."""
    svc = request.app.state.failure_service
    return await svc.get_summary(session)


@router.post("/failures/{failure_id}/claim", response_model=FailureRecordResponse)
async def n8n_claim_failure_retry(
    failure_id: str,
    request: Request,
    payload: FailureClaimRequest | None = None,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> FailureRecordResponse:
    """Atomically claim an eligible due retry to prevent concurrent duplicate execution."""
    svc = request.app.state.failure_service
    return await svc.claim_retry(
        session,
        failure_id=failure_id,
        payload=payload or FailureClaimRequest(),
    )


@router.post("/failures/{failure_id}/retry-result", response_model=FailureRecordResponse)
async def n8n_record_failure_retry_result(
    failure_id: str,
    payload: FailureRetryResultRequest,
    request: Request,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> FailureRecordResponse:
    """Persist retry outcome, advancing to RESOLVED, RETRY_SCHEDULED, EXHAUSTED, or NEEDS_OPERATOR."""
    svc = request.app.state.failure_service
    return await svc.record_retry_result(session, failure_id=failure_id, payload=payload)


@router.post("/failures/{failure_id}/recover", response_model=FailureRecoveryPlanResponse)
async def n8n_prepare_failure_recovery(
    failure_id: str,
    request: Request,
    _ctx: N8nServiceContext = Depends(require_n8n_service_auth),
    session: AsyncSession = Depends(_get_session),
) -> FailureRecoveryPlanResponse:
    """Execute domain-specific recovery adapter validation and return safe replay plan."""
    svc = request.app.state.failure_service
    return await svc.prepare_recovery(
        session,
        failure_id=failure_id,
        session_factory=request.app.state.session_factory,
    )


@router.post("/failures/{failure_id}/resolve", response_model=FailureRecordResponse)
async def n8n_resolve_failure(
    failure_id: str,
    request: Request,
    payload: FailureResolveRequest | None = None,
    principal: OperatorPrincipal = Depends(require_operator_mutation),
    session: AsyncSession = Depends(_get_session),
) -> FailureRecordResponse:
    """Mark an eligible failure as RESOLVED (requires verified human operator)."""
    svc = request.app.state.failure_service
    req = payload or FailureResolveRequest()
    return await svc.resolve_failure(
        session,
        failure_id=failure_id,
        payload=FailureResolveRequest(
            resolution_note=req.resolution_note,
            actor_ref=principal.actor_ref,
        ),
    )


@router.post("/failures/{failure_id}/cancel", response_model=FailureRecordResponse)
async def n8n_cancel_failure(
    failure_id: str,
    request: Request,
    payload: FailureCancelRequest | None = None,
    principal: OperatorPrincipal = Depends(require_operator_mutation),
    session: AsyncSession = Depends(_get_session),
) -> FailureRecordResponse:
    """Cancel an eligible pending/operator failure (requires verified human operator)."""
    svc = request.app.state.failure_service
    req = payload or FailureCancelRequest()
    return await svc.cancel_failure(
        session,
        failure_id=failure_id,
        payload=FailureCancelRequest(
            reason=req.reason,
            actor_ref=principal.actor_ref,
        ),
    )


@router.post("/failures/{failure_id}/operator-action", response_model=FailureRecordResponse)
async def n8n_operator_failure_action(
    failure_id: str,
    payload: OperatorFailureActionRequest,
    request: Request,
    principal: OperatorPrincipal = Depends(require_operator_read),
    session: AsyncSession = Depends(_get_session),
) -> FailureRecordResponse:
    """Controlled manual operator recovery requiring server-verified human operator auth."""
    if payload.action != "inspect" and principal.role not in OPERATOR_MUTATION_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Supervisor or admin role required for operator failure mutations.",
        )
    svc = request.app.state.failure_service
    return await svc.operator_action(
        session,
        failure_id=failure_id,
        principal=principal,
        payload=payload,
    )
