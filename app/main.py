"""FastAPI application entrypoint for CIPHER."""

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.ai_runtime.model_manager import AIRuntimeManager
from app.citizen.routes import router as citizen_router
from app.citizen.portal_auth import router as citizen_portal_auth_router
from app.classification.classifier import CrimeClassifier
from app.classification.router import router as classification_router
from app.classification.taxonomy_loader import load_taxonomy_bundle
from app.config import Settings, get_settings
from app.conversation.manager import ConversationManager
from app.cross_channel.router import citizen_cross_channel_router, n8n_cross_channel_router
from app.cross_channel.service import CrossChannelService
from app.db.database import create_engine_and_sessionmaker, init_db
from app.evidence.extraction_service import EvidenceExtractionService
from app.evidence.scanner import ClamAVEngine, MalwareScanner
from app.evidence.service import EvidenceService
from app.failures.auth import OperatorPrincipal, require_operator_read
from app.failures.router import router as failure_operator_router
from app.failures.service import FailureManagementService
from app.observability import OperationalMetrics, RequestContextAndSecurityMiddleware
from app.gmail.client import GmailAPIClient
from app.gmail.ingestion_service import GmailIngestionService
from app.gmail.oauth import GmailOAuthService
from app.gmail.polling_worker import GmailPollingWorker
from app.gmail.router import router as gmail_router
from app.gmail.security import OAuthStateStore
from app.gmail.sync_service import GmailSyncService
from app.grievance_intelligence.router import router as intelligence_router
from app.grievance_intelligence.summary_service import GrievanceAISummaryService
from app.intake.gateway import UnifiedIntakeGateway
from app.local_auth.router import router as local_auth_router
from app.intake.portal_routes import router as portal_intake_router
from app.intake.portal_service import PortalIntakeService
from app.intake.question_engine import DynamicQuestionEngine
from app.intake.schemas import UnifiedIntakeRequest, UnifiedIntakeResponse
from app.intake.voice import VoiceService
from app.logging_config import configure_logging
from app.n8n.auth import N8nBodyCacheMiddleware
from app.n8n.router import router as n8n_router
from app.n8n.service import N8nIntegrationService
from app.notifications.dispatcher import DownstreamNotificationDispatcher
from app.orchestrator.master_graph import MasterOrchestrator
from app.admin_dashboard.router import router as admin_dashboard_router
from app.action_orchestrator.router import router as action_orchestrator_router
from app.predictive_intelligence.router import router as predictive_intelligence_router
from app.duplicate_detection.router import router as duplicate_detection_router
from app.policy.router import router as policy_router
from app.developer_observatory.emitter import ExecutionEventEmitter
from app.app_admin.router import app_admin_router
from app.intake.child_safety.router import router as child_safety_schema_router
from app.developer_observatory.central_review import central_router as developer_central_review_router
from app.developer_observatory.router import router as developer_observatory_router
from app.intake.child_safety.router import router as child_safety_schema_router
from app.intake.cybercrime.router import router as cybercrime_schema_router
from app.intake.online_fraud.router import router as online_fraud_schema_router
from app.intake.voice_agent.router import router as voice_agent_router
from app.intake.women_safety.router import router as women_safety_schema_router
from app.integrations.exocall_fastapi_router import router as exocall_webhook_router
from app.integrations.whatsapp_fastapi_router import router as whatsapp_webhook_router
from app.registration.router import n8n_registration_router, portal_registration_router
from app.registration.service import ConfirmationRegistrationService
from app.storage.local_private import LocalPrivateStorage
from app.storage.supabase_storage import SupabaseStorageAdapter, SupabaseStorageError
from app.test_intake.router import router as test_intake_router
from app.test_intake.sarvam_client import SarvamClient
from app.test_intake.store import TestSessionStore
from app.telegram.adapter import TelegramAdapter
from app.telegram.client import TelegramAPIError, TelegramClient
from app.telegram.poller import TelegramPoller
from app.telegram.rate_limit import SlidingWindowRateLimiter
from app.telegram.router import router as telegram_router

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the CIPHER FastAPI application."""
    cfg = settings or get_settings()
    secrets = [
        s
        for s in (
            cfg.get_bot_token(),
            cfg.get_webhook_secret(),
            cfg.get_evidence_signing_secret(),
            cfg.get_supabase_secret_key(),
            cfg.get_sarvam_stt_key(),
            cfg.get_sarvam_llm_key(),
            cfg.get_gmail_client_secret(),
            cfg.get_gmail_token_encryption_key(),
            cfg.get_n8n_service_token(),
            cfg.get_n8n_webhook_signing_secret(),
            cfg.get_developer_password_hash(),
            cfg.get_developer_session_secret(),
        )
        if s
    ]
    configure_logging(level=cfg.log_level, secrets=secrets)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        cfg.validate_environment_separation()
        if cfg.auth_provider == "local" and cfg.app_env.strip().lower() not in {"development", "test"}:
            raise RuntimeError(
                f"AUTH_PROVIDER=local is strictly prohibited in APP_ENV={cfg.app_env}."
            )
        app.state.settings = cfg
        app.state.metrics = metrics
        logger.info("CIPHER startup environment summary: %s", cfg.non_secret_startup_summary())
        engine, session_factory = create_engine_and_sessionmaker(cfg.database_url)
        should_auto_create = (
            cfg.auto_create_tables
            if cfg.auto_create_tables is not None
            else (engine.dialect.name == "sqlite")
        )
        if should_auto_create:
            try:
                await init_db(engine)
            except Exception as exc:
                logger.warning("Database initialization deferred (transient connectivity issue): %s", exc)
        app.state.db_engine = engine
        app.state.session_factory = session_factory

        # Load authoritative taxonomy configuration & isolate missing files
        taxonomy_bundle = load_taxonomy_bundle(cfg.taxonomy_dir, cfg.reports_dir)
        if taxonomy_bundle.missing_files:
            logger.warning(
                "Authoritative taxonomy files missing (isolated fallback active): %s",
                ", ".join(taxonomy_bundle.missing_files),
            )
        app.state.taxonomy_bundle = taxonomy_bundle

        classifier = CrimeClassifier(taxonomy_bundle=taxonomy_bundle)
        app.state.crime_classifier = classifier

        supabase_key = cfg.get_supabase_secret_key()
        if cfg.storage_backend == "supabase":
            if not cfg.supabase_url or not supabase_key:
                raise RuntimeError(
                    "STORAGE_BACKEND=supabase requires SUPABASE_URL and SUPABASE_SECRET_KEY; refusing silent fallback to local storage."
                )
            storage = SupabaseStorageAdapter(
                supabase_url=cfg.supabase_url,
                secret_key=supabase_key,
                bucket=cfg.supabase_storage_bucket,
                is_private=cfg.supabase_storage_private,
            )
            try:
                await storage.ensure_private_bucket()
            except Exception as exc:
                logger.warning("Supabase Storage bucket check deferred: %s", exc)
        else:
            storage = LocalPrivateStorage(
                base_dir=cfg.evidence_storage_dir,
                signing_secret=cfg.get_evidence_signing_secret(),
            )
        app.state.evidence_storage = storage
        av_host = cfg.clamd_host or (os.getenv("CLAMD_HOST") or "").strip() or None
        av_sock = cfg.clamd_unix_socket or (os.getenv("CLAMD_UNIX_SOCKET") or "").strip() or None
        av_scanner = (
            MalwareScanner(av_engine=ClamAVEngine(unix_socket=av_sock, host=av_host, port=cfg.clamd_port))
            if (av_host or av_sock)
            else MalwareScanner()
        )
        evidence_service = EvidenceService(storage=storage, scanner=av_scanner)
        app.state.evidence_service = evidence_service
        extraction_service = EvidenceExtractionService(settings=cfg, storage=storage)
        app.state.extraction_service = extraction_service
        async with session_factory() as init_session:
            await extraction_service.recover_interrupted_jobs(init_session)
        app.state.failure_service = FailureManagementService(
            settings=cfg,
            extraction_service=extraction_service,
        )
        app.state.cross_channel_service = CrossChannelService(
            rate_limiter=SlidingWindowRateLimiter(15),
        )

        ai_runtime = AIRuntimeManager(cfg)
        app.state.ai_runtime = ai_runtime

        voice_service = VoiceService(
            stt_provider_name="faster-whisper-small-int8",
            stt_provider=ai_runtime.whisper,
        )
        app.state.voice_service = voice_service

        execution_emitter = ExecutionEventEmitter(session_factory=session_factory)
        app.state.execution_emitter = execution_emitter

        orchestrator = MasterOrchestrator(classifier=classifier, emitter=execution_emitter)
        app.state.master_orchestrator = orchestrator

        token = cfg.get_bot_token()
        client: TelegramClient | None = None
        if token:
            client = TelegramClient(
                bot_token=token,
                api_base_url=cfg.telegram_api_base_url,
            )

        notifier = DownstreamNotificationDispatcher(client=client)
        question_engine = DynamicQuestionEngine(taxonomy_bundle=taxonomy_bundle)
        conversation_manager = ConversationManager(
            classifier=classifier,
            question_engine=question_engine,
            evidence_service=evidence_service,
            ai_runtime=ai_runtime,
            orchestrator=orchestrator,
            notification_dispatcher=notifier,
        )
        app.state.conversation_manager = conversation_manager
        app.state.registration_service = ConfirmationRegistrationService(
            settings=cfg,
            conversation_manager=conversation_manager,
            cross_channel_service=app.state.cross_channel_service,
            taxonomy_bundle=taxonomy_bundle,
            failure_service=app.state.failure_service,
            rate_limiter=SlidingWindowRateLimiter(15),
        )

        app.state.test_intake_store = TestSessionStore()
        sarvam_client = SarvamClient(
            stt_api_key=cfg.get_sarvam_stt_key(),
            llm_api_key=cfg.get_sarvam_llm_key(),
            stt_model=cfg.sarvam_stt_model,
            stt_mode=cfg.sarvam_stt_mode,
            llm_model=cfg.sarvam_llm_model,
            llm_api_version=cfg.sarvam_llm_api_version,
            llm_temperature=cfg.sarvam_llm_temperature,
            llm_max_tokens=cfg.sarvam_llm_max_tokens,
        )
        app.state.sarvam_client = sarvam_client

        ai_summary_service = GrievanceAISummaryService(
            session_factory=session_factory,
            ai_runtime=ai_runtime,
            sarvam_client=sarvam_client,
            classifier=classifier,
            taxonomy_version=taxonomy_bundle.taxonomy_version,
        )
        app.state.ai_summary_service = ai_summary_service
        if hasattr(app.state.registration_service, "_ai_summary_service"):
            app.state.registration_service._ai_summary_service = ai_summary_service

        gateway = UnifiedIntakeGateway()
        app.state.intake_gateway = gateway
        app.state.portal_intake_service = PortalIntakeService(
            settings=cfg,
            classifier=classifier,
            taxonomy_bundle=taxonomy_bundle,
            evidence_service=evidence_service,
            ai_runtime=ai_runtime,
            sarvam_client=sarvam_client,
            orchestrator=orchestrator,
            emitter=execution_emitter,
        )
        app.state.n8n_service = N8nIntegrationService(
            settings=cfg,
            classifier=classifier,
            taxonomy_bundle=taxonomy_bundle,
            evidence_service=evidence_service,
            evidence_storage=storage,
            conversation_manager=conversation_manager,
            extraction_service=extraction_service,
        )

        gmail_client = GmailAPIClient(cfg)
        gmail_state_store = OAuthStateStore(ttl_seconds=600)
        gmail_oauth_service = GmailOAuthService(cfg, gmail_client, gmail_state_store)
        gmail_ingestion_service = GmailIngestionService(
            settings=cfg,
            client=gmail_client,
            conversation_manager=conversation_manager,
            evidence_service=evidence_service,
        )
        gmail_sync_service = GmailSyncService(
            settings=cfg,
            client=gmail_client,
            oauth_service=gmail_oauth_service,
            ingestion_service=gmail_ingestion_service,
        )
        gmail_polling_worker = GmailPollingWorker(
            settings=cfg,
            session_factory=session_factory,
            sync_service=gmail_sync_service,
        )
        app.state.gmail_client = gmail_client
        app.state.gmail_oauth_service = gmail_oauth_service
        app.state.gmail_ingestion_service = gmail_ingestion_service
        app.state.gmail_sync_service = gmail_sync_service
        app.state.gmail_polling_worker = gmail_polling_worker
        if cfg.gmail_oauth_setup_only:
            logger.info("CIPHER started in Gmail OAuth-setup-only mode (Gmail and Telegram pollers disabled).")
        elif cfg.gmail_enabled:
            gmail_polling_worker.start()

        app.state.telegram_bot_info = None
        app.state.telegram_client = client
        app.state.telegram_adapter = None
        app.state.telegram_poller = None

        if cfg.gmail_oauth_setup_only:
            pass
        elif client is None:
            logger.warning(
                "TELEGRAM_BOT_TOKEN is not set. Create/retrieve your token via @BotFather "
                "on Telegram and save it in your local .env file."
            )
        else:
            adapter = TelegramAdapter(
                client=client,
                conversation_manager=conversation_manager,
                evidence_service=evidence_service,
                voice_service=voice_service,
                session_factory=session_factory,
                max_media_size_bytes=cfg.max_media_size_bytes,
                rate_limiter=SlidingWindowRateLimiter(cfg.rate_limit_per_minute),
            )
            app.state.telegram_adapter = adapter

            if cfg.telegram_mode == "polling":
                poller = TelegramPoller(
                    client=client,
                    adapter=adapter,
                    poll_timeout=cfg.telegram_poll_timeout,
                )
                app.state.telegram_poller = poller
                try:
                    await poller.verify_and_start()
                    app.state.telegram_bot_info = {
                        "id": poller.bot_id,
                        "username": poller.bot_username,
                    }
                except TelegramAPIError as exc:
                    logger.error("Failed to start Telegram polling: %s", exc)
            else:
                try:
                    me = await client.get_me()
                    app.state.telegram_bot_info = me
                    logger.info(
                        "Telegram bot verified in webhook mode: username=@%s bot_id=%s",
                        me.get("username"),
                        me.get("id"),
                    )
                except TelegramAPIError as exc:
                    logger.error("Failed to verify Telegram bot in webhook mode: %s", exc)

        try:
            from app.orchestrator.continuation import DurableContinuationWorker

            durable_emitter = ExecutionEventEmitter(session_factory=session_factory)
            durable_worker = DurableContinuationWorker(max_concurrency=2, poll_interval_seconds=1.5)

            async def _run_durable_continuation(job: dict) -> dict:
                from types import SimpleNamespace
                from sqlalchemy import text as _text

                cid = job["continuation_id"]
                eid = job["execution_id"]
                gid = job["grievance_id"]
                dec = job.get("decision") or "REQUEST_REEVALUATION"
                if not gid:
                    return {"orchestration_status": "FAILED", "error": "missing_grievance_id"}
                await durable_emitter.emit_event(
                    eid,
                    grievance_id=gid,
                    stage="master_orchestration",
                    agent_name="MASTER",
                    event_type="continuation_started",
                    status="RUNNING",
                    output_payload={"continuation_id": cid, "decision": dec, "attempt": job.get("attempts", 1)},
                )
                try:
                    async with session_factory() as resume_db:
                        g_row = (
                            await resume_db.execute(
                                _text(
                                    "SELECT grievance_id, conversation_id, domain_id, description, normalized_text, language "
                                    "FROM public.grievances WHERE grievance_id = :gid"
                                ),
                                {"gid": gid},
                            )
                        ).mappings().first()
                        if g_row is None:
                            raise RuntimeError(f"Grievance {gid} not found for durable continuation.")
                        dom_val = str(g_row["domain_id"] or "")
                        g_obj = SimpleNamespace(
                            grievance_id=str(g_row["grievance_id"]),
                            conversation_id=g_row["conversation_id"],
                            domain_id=dom_val or None,
                            subgroup_id=None,
                            description=g_row["description"] or "",
                            normalized_text=g_row["normalized_text"] or g_row["description"] or "",
                            language=g_row["language"] or "English",
                            location=None,
                            sensitivity_flag=(dom_val in {"WOMEN_SAFETY", "CHILD_SAFETY"}),
                            originating_channel="web_portal",
                        )
                        out = await orchestrator.run_post_registration_pipeline(
                            resume_db,
                            grievance=g_obj,
                            execution_id=eid,
                            human_decision={"decision": dec, "continuation_id": cid},
                        )
                    await durable_emitter.emit_event(
                        eid,
                        grievance_id=gid,
                        stage="master_orchestration",
                        agent_name="MASTER",
                        event_type="continuation_completed",
                        status=str(out.get("orchestration_status") or "COMPLETED"),
                        domain=dom_val or None,
                        output_payload={
                            "continuation_id": cid,
                            "decision": dec,
                            "orchestration_status": out.get("orchestration_status"),
                            "checkpoint_id": out.get("checkpoint_id"),
                            "resumed_from_checkpoint_id": out.get("resumed_from_checkpoint_id"),
                            "invoked_tools": out.get("invoked_tools"),
                        },
                    )
                    return out
                except Exception as exc:
                    await durable_emitter.emit_event(
                        eid,
                        grievance_id=gid,
                        stage="master_orchestration",
                        agent_name="MASTER",
                        event_type="continuation_failed",
                        status="FAILED",
                        error_detail=f"{type(exc).__name__}: {str(exc)[:240]}",
                        output_payload={"continuation_id": cid, "decision": dec, "attempt": job.get("attempts", 1)},
                    )
                    raise

            app.state.durable_continuation_worker = durable_worker
            if engine.dialect.name == "postgresql":
                durable_worker.start(session_factory, _run_durable_continuation)
        except Exception as exc:
            logger.warning("DurableContinuationWorker startup deferred: %s", type(exc).__name__)
            app.state.durable_continuation_worker = None

        try:
            yield
        finally:
            if getattr(app.state, "durable_continuation_worker", None) is not None:
                await app.state.durable_continuation_worker.stop()
            if getattr(app.state, "gmail_polling_worker", None) is not None:
                await app.state.gmail_polling_worker.stop()
            if app.state.telegram_poller is not None:
                await app.state.telegram_poller.stop()
            if app.state.telegram_client is not None:
                await app.state.telegram_client.close()
            if hasattr(storage, "close"):
                await storage.close()
            await ai_runtime.close()
            await sarvam_client.close()
            await engine.dispose()

    metrics = OperationalMetrics()
    app = FastAPI(
        title="CIPHER Intake Gateway",
        version="0.2.0",
        lifespan=lifespan,
    )
    app.state.metrics = metrics
    app.add_middleware(RequestContextAndSecurityMiddleware, metrics=metrics)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.get_cors_allowed_origins(),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-Request-ID",
            "X-N8N-Service-Token",
            "X-N8N-Timestamp",
            "X-N8N-Signature",
            "X-Telegram-Bot-Api-Secret-Token",
            "X-CSRF-Token",
            "Last-Event-ID",
        ],
    )
    app.add_middleware(N8nBodyCacheMiddleware, max_body_bytes=cfg.n8n_max_request_bytes)
    app.include_router(telegram_router)
    app.include_router(classification_router)
    app.include_router(intelligence_router)
    app.include_router(test_intake_router)
    app.include_router(gmail_router)
    app.include_router(citizen_router)
    app.include_router(citizen_portal_auth_router)
    app.include_router(local_auth_router)
    app.include_router(portal_intake_router)
    app.include_router(n8n_router)
    app.include_router(failure_operator_router)
    app.include_router(citizen_cross_channel_router)
    app.include_router(n8n_cross_channel_router)
    app.include_router(portal_registration_router)
    app.include_router(n8n_registration_router)
    app.include_router(policy_router)
    app.include_router(duplicate_detection_router)
    app.include_router(admin_dashboard_router)
    app.include_router(predictive_intelligence_router)
    app.include_router(action_orchestrator_router)
    app.include_router(developer_observatory_router)
    app.include_router(app_admin_router)
    app.include_router(child_safety_schema_router)
    app.include_router(developer_central_review_router)
    app.include_router(cybercrime_schema_router)
    app.include_router(online_fraud_schema_router)
    app.include_router(voice_agent_router)
    app.include_router(women_safety_schema_router)
    app.include_router(exocall_webhook_router)
    app.include_router(whatsapp_webhook_router)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ai")
    async def health_ai(request: Request) -> dict[str, object]:
        runtime = getattr(request.app.state, "ai_runtime", None)
        if runtime is None:
            raise HTTPException(status_code=503, detail="AI runtime not initialized.")
        snapshot = await runtime.health_snapshot()
        return snapshot.model_dump()

    @app.get("/health/database")
    async def health_database(request: Request) -> dict[str, object]:
        session_factory = getattr(request.app.state, "session_factory", None)
        if session_factory is None:
            raise HTTPException(status_code=503, detail="Database not initialized.")
        try:
            async with session_factory() as session:
                await session.execute(text("SELECT 1"))
            dialect = request.app.state.db_engine.dialect.name
            return {"status": "ok", "database": "connected", "dialect": dialect}
        except Exception:
            raise HTTPException(status_code=503, detail="Database connectivity check failed.")

    @app.get("/health/storage")
    async def health_storage(request: Request) -> dict[str, object]:
        storage_backend = getattr(request.app.state, "evidence_storage", None)
        if storage_backend is None:
            raise HTTPException(status_code=503, detail="Storage not initialized.")
        if isinstance(storage_backend, SupabaseStorageAdapter):
            try:
                bucket_info = await storage_backend.ensure_private_bucket()
                return {
                    "status": "ok",
                    "backend": "supabase",
                    "private": not bool(bucket_info.get("public", False)),
                }
            except (SupabaseStorageError, Exception):
                raise HTTPException(status_code=503, detail="Supabase Storage connectivity check failed.")
        return {"status": "ok", "backend": "local", "private": True}

    _ready_cache: dict[str, object] = {"ts": 0.0, "payload": None}

    @app.get("/health/ready")
    async def health_ready(request: Request) -> dict[str, object]:
        """Production readiness check: verifies DB, storage, and taxonomy status without exposing secrets."""
        import time as _time

        now_mono = _time.monotonic()
        cached_payload = _ready_cache.get("payload")
        if cached_payload is not None and (now_mono - float(_ready_cache["ts"])) < 15.0:
            return cached_payload  # type: ignore[return-value]
        session_factory = getattr(request.app.state, "session_factory", None)
        storage_backend = getattr(request.app.state, "evidence_storage", None)
        taxonomy_bundle = getattr(request.app.state, "taxonomy_bundle", None)
        if session_factory is None or storage_backend is None:
            raise HTTPException(status_code=503, detail="Core services not initialized.")
        try:
            async with session_factory() as session:
                await session.execute(text("SELECT 1"))
        except Exception:
            metrics.db_health_failures_total += 1
            raise HTTPException(status_code=503, detail="Database readiness check failed.")
        if isinstance(storage_backend, SupabaseStorageAdapter):
            try:
                await storage_backend.ensure_private_bucket()
            except Exception:
                metrics.storage_health_failures_total += 1
                raise HTTPException(status_code=503, detail="Storage readiness check failed.")
        missing_files = list(getattr(taxonomy_bundle, "missing_files", []) or [])
        taxonomy_status = str(getattr(taxonomy_bundle, "taxonomy_status", "unavailable"))
        if taxonomy_status == "configured" and missing_files:
            taxonomy_status = "partial"
        payload: dict[str, object] = {
            "status": "ready",
            "app_env": cfg.app_env,
            "database": "connected",
            "storage_backend": cfg.storage_backend,
            "taxonomy_configured": taxonomy_status == "configured",
            "taxonomy_status": taxonomy_status,
            "taxonomy_version": str(getattr(taxonomy_bundle, "taxonomy_version", "CIPHER-V1-UNCONFIGURED")),
            "taxonomy_missing_files_count": len(missing_files),
        }
        _ready_cache["ts"] = now_mono
        _ready_cache["payload"] = payload
        return payload

    @app.get("/metrics/operational")
    async def operational_metrics(
        request: Request,
        _principal: OperatorPrincipal = Depends(require_operator_read),
    ) -> dict[str, object]:
        """Authenticated operator endpoint returning non-PII operational counters."""
        return request.app.state.metrics.snapshot()

    @app.post("/intake", response_model=UnifiedIntakeResponse)
    async def unified_intake(
        payload: UnifiedIntakeRequest,
        request: Request,
    ) -> UnifiedIntakeResponse:
        session_factory = getattr(request.app.state, "session_factory", None)
        gateway = getattr(request.app.state, "intake_gateway", None)
        if session_factory is None or gateway is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="CIPHER intake service is not initialized.",
            )
        async with session_factory() as session:
            response = await gateway.handle_intake(session, payload)
            await session.commit()
            return response

    return app


app = create_app()
