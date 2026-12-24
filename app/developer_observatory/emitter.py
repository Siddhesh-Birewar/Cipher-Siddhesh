"""Failure-isolated, append-only execution event emitter for Developer Observatory."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import DeveloperExecutionEventRecord, DeveloperExecutionRunRecord
from app.developer_observatory.redaction import dumps_sanitized_json, is_restricted_domain, sanitize_text

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ExecutionEventEmitter:
    """Writes redacted, append-only execution runs and events without blocking grievance flow.

    Uses an independent short-lived DB session per write when ``session_factory`` is supplied,
    ensuring live SSE subscribers observe events immediately and observability failures never
    roll back or corrupt the caller's grievance transaction.
    """

    def __init__(self, *, session_factory: async_sessionmaker[AsyncSession] | None = None) -> None:
        self._session_factory = session_factory
        self._seq_locks: dict[str, asyncio.Lock] = {}

    def _get_lock(self, execution_id: str) -> asyncio.Lock:
        lock = self._seq_locks.get(execution_id)
        if lock is None:
            lock = asyncio.Lock()
            self._seq_locks[execution_id] = lock
        return lock

    async def start_run(
        self,
        *,
        execution_id: str | None = None,
        grievance_id: str | None = None,
        conversation_id: str | None = None,
        trace_id: str | None = None,
        channel: str = "web_portal",
        status: str = "RUNNING",
        primary_domain: str | None = None,
        subcategory: str | None = None,
        detected_language: str | None = None,
        preferred_language: str | None = None,
        runtime_mode: str | None = None,
        provider_name: str | None = None,
        model_name: str | None = None,
        metadata: dict[str, Any] | None = None,
        session: AsyncSession | None = None,
    ) -> str:
        exec_id = execution_id or f"exec-{uuid.uuid4().hex[:12]}"
        tid = trace_id or f"tr-{uuid.uuid4().hex[:16]}"
        restricted = is_restricted_domain(primary_domain)

        async def _write(db: AsyncSession) -> None:
            existing = await db.get(DeveloperExecutionRunRecord, exec_id)
            if existing is not None:
                return
            meta_json, _ = dumps_sanitized_json(metadata or {}, restricted_domain=restricted)
            now = _utc_now()
            db.add(
                DeveloperExecutionRunRecord(
                    execution_id=exec_id,
                    grievance_id=grievance_id,
                    conversation_id=conversation_id,
                    trace_id=tid,
                    channel=channel[:32],
                    status=status[:32],
                    primary_domain=primary_domain[:64] if primary_domain else None,
                    subcategory=subcategory[:128] if subcategory else None,
                    detected_language=detected_language[:64] if detected_language else None,
                    preferred_language=preferred_language[:64] if preferred_language else None,
                    runtime_mode=runtime_mode[:32] if runtime_mode else None,
                    provider_name=provider_name[:128] if provider_name else None,
                    model_name=model_name[:128] if model_name else None,
                    is_restricted_domain=restricted,
                    metadata_json=meta_json,
                    created_at=now,
                    updated_at=now,
                )
            )
            await db.commit()

        try:
            if self._session_factory is not None:
                async with self._session_factory() as db:
                    await _write(db)
            elif session is not None:
                await _write(session)
        except Exception as exc:
            logger.warning("Developer Observatory start_run failed for %s: %s", exec_id, exc)
        return exec_id

    async def update_run(
        self,
        execution_id: str,
        *,
        grievance_id: str | None = None,
        conversation_id: str | None = None,
        trace_id: str | None = None,
        status: str | None = None,
        primary_domain: str | None = None,
        subcategory: str | None = None,
        detected_language: str | None = None,
        preferred_language: str | None = None,
        runtime_mode: str | None = None,
        provider_name: str | None = None,
        model_name: str | None = None,
        metadata_patch: dict[str, Any] | None = None,
        mark_completed: bool = False,
        session: AsyncSession | None = None,
    ) -> None:
        if not execution_id:
            return

        async def _write(db: AsyncSession) -> None:
            run = await db.get(DeveloperExecutionRunRecord, execution_id)
            if run is None:
                return
            if grievance_id:
                run.grievance_id = grievance_id[:64]
            if conversation_id:
                run.conversation_id = conversation_id[:64]
            if trace_id:
                run.trace_id = trace_id[:64]
            if status:
                run.status = status[:32]
            if primary_domain:
                run.primary_domain = primary_domain[:64]
                if is_restricted_domain(primary_domain):
                    run.is_restricted_domain = True
            if subcategory:
                run.subcategory = subcategory[:128]
            if detected_language:
                run.detected_language = detected_language[:64]
            if preferred_language:
                run.preferred_language = preferred_language[:64]
            if runtime_mode:
                run.runtime_mode = runtime_mode[:32]
            if provider_name:
                run.provider_name = provider_name[:128]
            if model_name:
                run.model_name = model_name[:128]
            if metadata_patch:
                try:
                    current_meta = json.loads(run.metadata_json or "{}")
                except Exception:
                    current_meta = {}
                current_meta.update(metadata_patch)
                run.metadata_json, _ = dumps_sanitized_json(
                    current_meta,
                    restricted_domain=run.is_restricted_domain,
                )
            now = _utc_now()
            run.updated_at = now
            if mark_completed:
                run.completed_at = now
            await db.commit()

        try:
            if self._session_factory is not None:
                async with self._session_factory() as db:
                    await _write(db)
            elif session is not None:
                await _write(session)
        except Exception as exc:
            logger.warning("Developer Observatory update_run failed for %s: %s", execution_id, exc)

    async def emit_event(
        self,
        execution_id: str,
        *,
        stage: str,
        agent_name: str,
        event_type: str,
        status: str,
        grievance_id: str | None = None,
        duration_ms: int | None = None,
        provider_name: str | None = None,
        model_name: str | None = None,
        runtime_mode: str | None = None,
        input_payload: Any = None,
        output_payload: Any = None,
        metadata: dict[str, Any] | None = None,
        error_detail: str | None = None,
        domain: str | None = None,
        restricted_domain: bool | None = None,
        artifact_key: str | None = None,
        session: AsyncSession | None = None,
    ) -> int | None:
        if not execution_id:
            return None

        async def _write_once(db: AsyncSession) -> int:
            run = await db.get(DeveloperExecutionRunRecord, execution_id)
            effective_domain = domain or (run.primary_domain if run else None)
            effective_restricted = (
                bool(restricted_domain)
                or is_restricted_domain(effective_domain)
                or bool(run.is_restricted_domain if run else False)
            )
            effective_grievance = grievance_id or (run.grievance_id if run else None)

            if run is None:
                now = _utc_now()
                db.add(
                    DeveloperExecutionRunRecord(
                        execution_id=execution_id,
                        grievance_id=effective_grievance,
                        channel="web_portal",
                        status="RUNNING",
                        primary_domain=effective_domain,
                        is_restricted_domain=effective_restricted,
                        created_at=now,
                        updated_at=now,
                    )
                )
                await db.flush()

            max_seq = (
                await db.execute(
                    select(func.coalesce(func.max(DeveloperExecutionEventRecord.sequence_no), 0)).where(
                        DeveloperExecutionEventRecord.execution_id == execution_id
                    )
                )
            ).scalar_one()
            seq = int(max_seq) + 1

            in_json, in_redaction = dumps_sanitized_json(
                input_payload,
                domain=effective_domain,
                restricted_domain=effective_restricted,
            )
            out_json, out_redaction = dumps_sanitized_json(
                output_payload,
                domain=effective_domain,
                restricted_domain=effective_restricted,
            )
            merged_meta = dict(metadata or {})
            if artifact_key:
                merged_meta["artifact_key"] = artifact_key
            merged_meta["input_redaction"] = in_redaction
            merged_meta["output_redaction"] = out_redaction
            meta_json, _ = dumps_sanitized_json(
                merged_meta,
                domain=effective_domain,
                restricted_domain=effective_restricted,
            )

            safe_error = None
            if error_detail:
                safe_error, _, _ = sanitize_text(error_detail, restricted_domain=False, max_len=1500)

            db.add(
                DeveloperExecutionEventRecord(
                    event_id=f"devevt-{uuid.uuid4().hex[:14]}",
                    execution_id=execution_id,
                    grievance_id=effective_grievance,
                    sequence_no=seq,
                    created_at=_utc_now(),
                    stage=stage[:64],
                    agent_name=agent_name[:64],
                    event_type=event_type[:64],
                    status=status[:32],
                    duration_ms=int(duration_ms) if duration_ms is not None else None,
                    provider_name=provider_name[:128] if provider_name else None,
                    model_name=model_name[:128] if model_name else None,
                    runtime_mode=runtime_mode[:32] if runtime_mode else None,
                    sanitized_input_json=in_json,
                    sanitized_output_json=out_json,
                    metadata_json=meta_json,
                    error_detail=safe_error,
                )
            )
            if run is not None:
                run.updated_at = _utc_now()
            await db.commit()
            return seq

        try:
            async with self._get_lock(execution_id):
                for attempt in range(3):
                    try:
                        if self._session_factory is not None:
                            async with self._session_factory() as db:
                                return await _write_once(db)
                        elif session is not None:
                            return await _write_once(session)
                        return None
                    except IntegrityError:
                        if attempt == 2:
                            raise
        except Exception as exc:
            logger.warning(
                "Developer Observatory emit_event failed (%s/%s): %s",
                execution_id,
                event_type,
                exc,
            )
        return None
