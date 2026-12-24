"""Centralized Failure Management & Recovery service (Phase 2.9)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.db.models import (
    ConversationRecord,
    EvidenceExtractionRecord,
    EvidenceRecord,
    GrievanceDraftRecord,
    IntakeMessageRecord,
    ProcessingFailureRecord,
    TelegramNotificationRecord,
)
from app.evidence.extraction_service import EvidenceExtractionService
from app.failures.auth import OperatorPrincipal
from app.failures.classifier import (
    TERMINAL_FAILURE_STATES,
    classify_failure,
    compute_retry_delay_seconds,
    sanitize_diagnostic_message,
    sanitize_safe_context,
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
from app.governance.security import record_audit_event


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


class FailureManagementService:
    """Authoritative FastAPI service for failure reporting, scheduling, atomic claims, and recovery."""

    def __init__(
        self,
        *,
        settings: Settings,
        extraction_service: EvidenceExtractionService | None = None,
    ) -> None:
        self._settings = settings
        self._extraction_service = extraction_service

    def _to_response(
        self,
        rec: ProcessingFailureRecord,
        *,
        duplicate_report: bool = False,
    ) -> FailureRecordResponse:
        try:
            ctx = json.loads(rec.safe_context_json or "{}")
            if not isinstance(ctx, dict):
                ctx = {}
        except Exception:
            ctx = {}

        return FailureRecordResponse(
            failure_id=rec.failure_id,
            operation_type=rec.operation_type,
            source_channel=rec.source_channel,
            source_record_ref=rec.source_record_ref,
            conversation_id=rec.conversation_id,
            draft_id=rec.draft_id,
            workflow_id=rec.workflow_id,
            execution_id=rec.execution_id,
            failure_category=rec.failure_category,
            error_code=rec.error_code,
            sanitized_diagnostic_message=rec.sanitized_diagnostic_message,
            retryable=bool(rec.retryable),
            state=rec.state,
            attempt_count=int(rec.attempt_count),
            max_attempts=int(rec.max_attempts),
            next_retry_at=_ensure_utc(rec.next_retry_at),
            first_failure_at=_ensure_utc(rec.first_failure_at) or _utc_now(),
            last_failure_at=_ensure_utc(rec.last_failure_at) or _utc_now(),
            resolved_at=_ensure_utc(rec.resolved_at),
            idempotency_key=rec.idempotency_key,
            safe_context=ctx,
            worker_id=rec.worker_id,
            last_operator_actor=rec.last_operator_actor,
            last_operator_action=rec.last_operator_action,
            resolution_note=rec.resolution_note,
            duplicate_report=duplicate_report,
        )

    def _default_idempotency_key(self, payload: FailureReportRequest) -> str:
        if payload.idempotency_key and payload.idempotency_key.strip():
            return payload.idempotency_key.strip()[:192]
        if payload.workflow_id and payload.execution_id:
            return f"exec:{payload.workflow_id.strip()}:{payload.execution_id.strip()}"[:192]
        return (
            f"fail:{payload.operation_type}:{payload.source_channel.strip().lower()}:"
            f"{payload.source_record_ref.strip()}:{payload.error_code.strip().upper()}"
        )[:192]

    def _max_attempts_for(self, operation_type: str, retryable: bool) -> int:
        if not retryable:
            return 0
        configured = int(getattr(self._settings, "failure_max_retry_attempts", 3))
        if operation_type == "evidence_extraction":
            return min(configured, int(getattr(self._settings, "evidence_max_retry_attempts", 3)))
        return configured

    async def report_failure(
        self,
        session: AsyncSession,
        payload: FailureReportRequest,
    ) -> FailureRecordResponse:
        now = _utc_now()
        channel_clean = payload.source_channel.strip().lower()
        idem_key = self._default_idempotency_key(payload)
        sanitized_msg = sanitize_diagnostic_message(payload.diagnostic_message)
        safe_ctx = sanitize_safe_context(
            {
                **payload.safe_context,
                "http_status": payload.http_status,
                "retry_after_seconds": payload.retry_after_seconds,
            }
        )

        # Deduplicate by idempotency_key OR (workflow_id, execution_id) so explicit branch + Error Trigger never duplicate
        existing: ProcessingFailureRecord | None = (
            await session.execute(
                select(ProcessingFailureRecord).where(ProcessingFailureRecord.idempotency_key == idem_key)
            )
        ).scalar_one_or_none()

        if existing is None and payload.workflow_id and payload.execution_id:
            existing = (
                await session.execute(
                    select(ProcessingFailureRecord).where(
                        ProcessingFailureRecord.workflow_id == payload.workflow_id.strip(),
                        ProcessingFailureRecord.execution_id == payload.execution_id.strip(),
                    )
                )
            ).scalar_one_or_none()

        if existing is not None:
            if existing.state in TERMINAL_FAILURE_STATES:
                await session.commit()
                return self._to_response(existing, duplicate_report=True)
            # Idempotent update of last_failure_at without inflating attempt_count or resetting schedule
            existing.last_failure_at = now
            await session.commit()
            return self._to_response(existing, duplicate_report=True)

        classification = classify_failure(
            operation_type=payload.operation_type,
            error_code=payload.error_code,
            diagnostic_message=sanitized_msg,
            http_status=payload.http_status,
            retryable_hint=payload.retryable_hint,
            delivery_ambiguous=payload.delivery_ambiguous,
            is_duplicate=payload.is_duplicate,
        )
        max_attempts = self._max_attempts_for(payload.operation_type, classification.retryable)

        next_retry_at: datetime | None = None
        if classification.initial_state == "RETRY_SCHEDULED" and classification.retryable and max_attempts > 0:
            delay_sec = compute_retry_delay_seconds(
                self._settings,
                attempt_number=1,
                retry_after_seconds=payload.retry_after_seconds,
            )
            next_retry_at = now + timedelta(seconds=delay_sec)

        record = ProcessingFailureRecord(
            failure_id=f"fail-{uuid.uuid4().hex[:12]}",
            operation_type=payload.operation_type,
            source_channel=channel_clean,
            source_record_ref=payload.source_record_ref.strip(),
            conversation_id=payload.conversation_id,
            draft_id=payload.draft_id,
            workflow_id=payload.workflow_id.strip() if payload.workflow_id else None,
            execution_id=payload.execution_id.strip() if payload.execution_id else None,
            failure_category=classification.failure_category,
            error_code=payload.error_code.strip().upper(),
            sanitized_diagnostic_message=sanitized_msg,
            retryable=classification.retryable,
            state=classification.initial_state,
            attempt_count=0,
            max_attempts=max_attempts,
            next_retry_at=next_retry_at,
            first_failure_at=now,
            last_failure_at=now,
            resolved_at=now if classification.initial_state == "RESOLVED" else None,
            idempotency_key=idem_key,
            safe_context_json=json.dumps(safe_ctx),
            resolution_note="Idempotent duplicate no-op." if classification.is_duplicate_noop else None,
            created_at=now,
            updated_at=now,
        )

        try:
            async with session.begin_nested():
                session.add(record)
                await session.flush()
        except IntegrityError:
            dup = (
                await session.execute(
                    select(ProcessingFailureRecord).where(ProcessingFailureRecord.idempotency_key == idem_key)
                )
            ).scalar_one()
            await session.commit()
            return self._to_response(dup, duplicate_report=True)

        await record_audit_event(
            session,
            event_type="failure_recorded",
            conversation_id=record.conversation_id,
            actor_ref=f"n8n:{record.source_channel}",
            details={
                "failure_id": record.failure_id,
                "operation_type": record.operation_type,
                "failure_category": record.failure_category,
                "error_code": record.error_code,
                "state": record.state,
                "retryable": record.retryable,
                "workflow_id": record.workflow_id,
                "execution_id": record.execution_id,
            },
        )
        await session.commit()
        return self._to_response(record, duplicate_report=False)

    async def get_summary(self, session: AsyncSession) -> FailureSummaryResponse:
        rows = (
            await session.execute(
                select(ProcessingFailureRecord.state, func.count(ProcessingFailureRecord.failure_id)).group_by(
                    ProcessingFailureRecord.state
                )
            )
        ).all()
        counts = {str(state): int(cnt) for state, cnt in rows}
        total = sum(counts.values())
        return FailureSummaryResponse(
            open=counts.get("OPEN", 0),
            retry_scheduled=counts.get("RETRY_SCHEDULED", 0),
            retrying=counts.get("RETRYING", 0),
            exhausted=counts.get("EXHAUSTED", 0),
            needs_operator=counts.get("NEEDS_OPERATOR", 0),
            resolved=counts.get("RESOLVED", 0),
            cancelled=counts.get("CANCELLED", 0),
            total=total,
        )

    async def list_failures(
        self,
        session: AsyncSession,
        *,
        channel: str | None = None,
        operation_type: str | None = None,
        failure_category: str | None = None,
        state: str | None = None,
        from_time: datetime | None = None,
        to_time: datetime | None = None,
        limit: int = 50,
    ) -> FailureListResponse:
        stmt = select(ProcessingFailureRecord)
        if channel:
            stmt = stmt.where(ProcessingFailureRecord.source_channel == channel.strip().lower())
        if operation_type:
            stmt = stmt.where(ProcessingFailureRecord.operation_type == operation_type.strip())
        if failure_category:
            stmt = stmt.where(ProcessingFailureRecord.failure_category == failure_category.strip().upper())
        if state:
            stmt = stmt.where(ProcessingFailureRecord.state == state.strip().upper())
        if from_time:
            stmt = stmt.where(ProcessingFailureRecord.last_failure_at >= from_time)
        if to_time:
            stmt = stmt.where(ProcessingFailureRecord.last_failure_at <= to_time)

        stmt = stmt.order_by(ProcessingFailureRecord.last_failure_at.desc()).limit(limit)
        rows = (await session.execute(stmt)).scalars().all()
        summary = await self.get_summary(session)
        return FailureListResponse(
            count=len(rows),
            summary=summary,
            failures=[self._to_response(r) for r in rows],
        )

    async def get_due_retries(self, session: AsyncSession, *, limit: int = 20) -> FailureDueListResponse:
        now = _utc_now()
        stmt = (
            select(ProcessingFailureRecord)
            .where(
                ProcessingFailureRecord.state.in_(["OPEN", "RETRY_SCHEDULED"]),
                ProcessingFailureRecord.retryable.is_(True),
                ProcessingFailureRecord.attempt_count < ProcessingFailureRecord.max_attempts,
                or_(
                    ProcessingFailureRecord.next_retry_at.is_(None),
                    ProcessingFailureRecord.next_retry_at <= now,
                ),
            )
            .order_by(ProcessingFailureRecord.next_retry_at.asc(), ProcessingFailureRecord.first_failure_at.asc())
            .limit(limit)
        )
        rows = (await session.execute(stmt)).scalars().all()
        return FailureDueListResponse(
            count=len(rows),
            failures=[self._to_response(r) for r in rows],
        )

    async def claim_retry(
        self,
        session: AsyncSession,
        *,
        failure_id: str,
        payload: FailureClaimRequest,
    ) -> FailureRecordResponse:
        now = _utc_now()
        existing = await session.get(ProcessingFailureRecord, failure_id)
        if existing is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Failure record not found.")
        if existing.state in TERMINAL_FAILURE_STATES:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot claim failure in terminal state {existing.state}.",
            )
        if not existing.retryable or existing.state in {"EXHAUSTED", "NEEDS_OPERATOR"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Failure in state {existing.state} is not eligible for automatic retry.",
            )
        if int(existing.attempt_count) >= int(existing.max_attempts):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Failure has reached maximum retry attempts.",
            )

        stmt = (
            update(ProcessingFailureRecord)
            .where(
                ProcessingFailureRecord.failure_id == failure_id,
                ProcessingFailureRecord.state.in_(["OPEN", "RETRY_SCHEDULED"]),
                ProcessingFailureRecord.retryable.is_(True),
                ProcessingFailureRecord.attempt_count < ProcessingFailureRecord.max_attempts,
                or_(
                    ProcessingFailureRecord.next_retry_at.is_(None),
                    ProcessingFailureRecord.next_retry_at <= now,
                ),
            )
            .values(
                state="RETRYING",
                worker_id=payload.worker_id.strip(),
                updated_at=now,
            )
            .execution_options(synchronize_session=False)
        )
        res = await session.execute(stmt)
        if not res.rowcount:
            await session.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Failure is not currently due or was already claimed concurrently.",
            )

        await session.commit()
        await session.refresh(existing)
        claimed = existing
        await record_audit_event(
            session,
            event_type="failure_retry_claimed",
            conversation_id=claimed.conversation_id,
            actor_ref=payload.worker_id.strip(),
            details={"failure_id": claimed.failure_id, "attempt_count": claimed.attempt_count},
        )
        await session.commit()
        return self._to_response(claimed)

    async def record_retry_result(
        self,
        session: AsyncSession,
        *,
        failure_id: str,
        payload: FailureRetryResultRequest,
    ) -> FailureRecordResponse:
        now = _utc_now()
        rec = await session.get(ProcessingFailureRecord, failure_id)
        if rec is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Failure record not found.")
        if rec.state in TERMINAL_FAILURE_STATES:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot record retry result for terminal failure in state {rec.state}.",
            )
        if rec.state != "RETRYING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Failure must be in RETRYING state to record retry result (current: {rec.state}).",
            )

        prior_state = rec.state
        rec.attempt_count = int(rec.attempt_count) + 1
        rec.worker_id = None
        rec.updated_at = now

        if payload.success:
            rec.state = "RESOLVED"
            rec.resolved_at = now
            rec.next_retry_at = None
            rec.resolution_note = sanitize_diagnostic_message(
                payload.resolution_note or "Resolved via bounded retry.",
                max_length=500,
            )
        else:
            rec.last_failure_at = now
            if payload.error_code:
                rec.error_code = payload.error_code.strip().upper()
            if payload.diagnostic_message:
                rec.sanitized_diagnostic_message = sanitize_diagnostic_message(payload.diagnostic_message)

            reclass = classify_failure(
                operation_type=rec.operation_type,
                error_code=rec.error_code,
                diagnostic_message=rec.sanitized_diagnostic_message,
                http_status=payload.http_status,
                retryable_hint=rec.retryable,
                delivery_ambiguous=payload.delivery_ambiguous,
            )
            rec.failure_category = reclass.failure_category
            rec.retryable = reclass.retryable

            if not reclass.retryable or reclass.requires_operator:
                rec.state = "NEEDS_OPERATOR"
                rec.next_retry_at = None
            elif rec.attempt_count >= rec.max_attempts:
                rec.state = "EXHAUSTED"
                rec.retryable = False
                rec.next_retry_at = None
            else:
                delay_sec = compute_retry_delay_seconds(
                    self._settings,
                    attempt_number=rec.attempt_count + 1,
                    retry_after_seconds=payload.retry_after_seconds,
                )
                rec.state = "RETRY_SCHEDULED"
                rec.next_retry_at = now + timedelta(seconds=delay_sec)

        await record_audit_event(
            session,
            event_type="failure_retry_result",
            conversation_id=rec.conversation_id,
            actor_ref="n8n:workflow-06",
            details={
                "failure_id": rec.failure_id,
                "prior_state": prior_state,
                "resulting_state": rec.state,
                "success": payload.success,
                "attempt_count": rec.attempt_count,
                "error_code": rec.error_code,
            },
        )
        await session.commit()
        return self._to_response(rec)

    async def resolve_failure(
        self,
        session: AsyncSession,
        *,
        failure_id: str,
        payload: FailureResolveRequest,
    ) -> FailureRecordResponse:
        now = _utc_now()
        rec = await session.get(ProcessingFailureRecord, failure_id)
        if rec is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Failure record not found.")
        if rec.state == "CANCELLED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot resolve a CANCELLED failure.",
            )
        if rec.state == "RESOLVED":
            return self._to_response(rec, duplicate_report=True)

        prior_state = rec.state
        rec.state = "RESOLVED"
        rec.retryable = False
        rec.next_retry_at = None
        rec.worker_id = None
        rec.resolved_at = now
        rec.updated_at = now
        if payload.resolution_note:
            rec.resolution_note = sanitize_diagnostic_message(payload.resolution_note, max_length=500)

        await record_audit_event(
            session,
            event_type="failure_resolved",
            conversation_id=rec.conversation_id,
            actor_ref=payload.actor_ref,
            details={
                "failure_id": rec.failure_id,
                "prior_state": prior_state,
                "resulting_state": rec.state,
            },
        )
        await session.commit()
        return self._to_response(rec)

    async def cancel_failure(
        self,
        session: AsyncSession,
        *,
        failure_id: str,
        payload: FailureCancelRequest,
    ) -> FailureRecordResponse:
        now = _utc_now()
        rec = await session.get(ProcessingFailureRecord, failure_id)
        if rec is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Failure record not found.")
        if rec.state == "RESOLVED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot cancel an already RESOLVED failure.",
            )
        if rec.state == "CANCELLED":
            return self._to_response(rec, duplicate_report=True)

        prior_state = rec.state
        rec.state = "CANCELLED"
        rec.retryable = False
        rec.next_retry_at = None
        rec.worker_id = None
        rec.updated_at = now
        if payload.reason:
            rec.resolution_note = sanitize_diagnostic_message(payload.reason, max_length=500)

        await record_audit_event(
            session,
            event_type="failure_cancelled",
            conversation_id=rec.conversation_id,
            actor_ref=payload.actor_ref,
            details={
                "failure_id": rec.failure_id,
                "prior_state": prior_state,
                "resulting_state": rec.state,
            },
        )
        await session.commit()
        return self._to_response(rec)

    async def prepare_recovery(
        self,
        session: AsyncSession,
        *,
        failure_id: str,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
    ) -> FailureRecoveryPlanResponse:
        """Domain-specific safe recovery adapter (no duplicate queues, no duplicate replies, no auto-registration)."""
        rec = await session.get(ProcessingFailureRecord, failure_id)
        if rec is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Failure record not found.")

        if rec.state in TERMINAL_FAILURE_STATES:
            return FailureRecoveryPlanResponse(
                failure_id=rec.failure_id,
                operation_type=rec.operation_type,
                recovery_action="resolved_idempotent_noop",
                can_execute=False,
                reason=f"Failure is already in terminal state {rec.state}.",
            )

        if rec.failure_category == "OUTBOUND_AMBIGUOUS":
            return FailureRecoveryPlanResponse(
                failure_id=rec.failure_id,
                operation_type=rec.operation_type,
                recovery_action="operator_required",
                can_execute=False,
                reason="Outbound delivery outcome is ambiguous; automatic resend is blocked to prevent duplicate replies.",
            )

        try:
            safe_ctx = json.loads(rec.safe_context_json or "{}")
        except Exception:
            safe_ctx = {}

        if rec.operation_type in {"telegram_intake", "gmail_intake", "sarvam_processing"}:
            msg_id = safe_ctx.get("message_id") or (
                rec.source_record_ref if rec.source_record_ref.startswith("msg-") else None
            )
            if not msg_id:
                return FailureRecoveryPlanResponse(
                    failure_id=rec.failure_id,
                    operation_type=rec.operation_type,
                    recovery_action="operator_required",
                    can_execute=False,
                    reason="Missing persisted message_id; refusing to replay unpersisted content.",
                )
            msg = (
                await session.execute(select(IntakeMessageRecord).where(IntakeMessageRecord.message_id == msg_id))
            ).scalar_one_or_none()
            if msg is None:
                return FailureRecoveryPlanResponse(
                    failure_id=rec.failure_id,
                    operation_type=rec.operation_type,
                    recovery_action="operator_required",
                    can_execute=False,
                    reason="Persisted source IntakeMessageRecord not found.",
                )
            if msg.processing_status == "COMPLETED":
                await self.resolve_failure(
                    session,
                    failure_id=rec.failure_id,
                    payload=FailureResolveRequest(
                        resolution_note="Source message already COMPLETED; resolved idempotently.",
                        actor_ref="recovery:intake-adapter",
                    ),
                )
                return FailureRecoveryPlanResponse(
                    failure_id=rec.failure_id,
                    operation_type=rec.operation_type,
                    recovery_action="resolved_idempotent_noop",
                    can_execute=False,
                    reason="Stored message already COMPLETED.",
                )
            conv = await session.get(ConversationRecord, msg.conversation_id)
            draft = await session.get(GrievanceDraftRecord, msg.draft_id)
            if conv is None or draft is None:
                return FailureRecoveryPlanResponse(
                    failure_id=rec.failure_id,
                    operation_type=rec.operation_type,
                    recovery_action="operator_required",
                    can_execute=False,
                    reason="Conversation or draft missing for stored message.",
                )
            if conv.grievance_id:
                return FailureRecoveryPlanResponse(
                    failure_id=rec.failure_id,
                    operation_type=rec.operation_type,
                    recovery_action="operator_required",
                    can_execute=False,
                    reason="Conversation already registered; manual review required before any replay.",
                )
            ext_chat = conv.external_chat_id.split(":")[-1] if conv.external_chat_id else ""
            prev_msgs_rows = (
                await session.execute(
                    select(IntakeMessageRecord)
                    .where(
                        IntakeMessageRecord.conversation_id == conv.conversation_id,
                        IntakeMessageRecord.message_id != msg.message_id,
                    )
                    .order_by(IntakeMessageRecord.id.asc())
                    .limit(10)
                )
            ).scalars().all()
            previous_messages = [
                {"role": m.role, "content": m.corrected_transcript or m.original_text}
                for m in prev_msgs_rows
            ]
            channel_val = msg.channel or rec.source_channel
            return FailureRecoveryPlanResponse(
                failure_id=rec.failure_id,
                operation_type=rec.operation_type,
                recovery_action="replay_stored_message_via_workflow_00",
                can_execute=True,
                reason="Stored immutable message verified; safe to invoke Workflow 00 callable.",
                replay_payload={
                    "failure_id": rec.failure_id,
                    "channel": channel_val,
                    "input_channel": channel_val,
                    "external_account_id": msg.external_account_id or safe_ctx.get("external_account_id") or "",
                    "external_chat_id": safe_ctx.get("external_chat_id") or ext_chat,
                    "conversation_id": conv.conversation_id,
                    "draft_id": draft.draft_id,
                    "message_id": msg.message_id,
                    "citizen_language": conv.preferred_language,
                    "citizen_message": msg.corrected_transcript or msg.original_text,
                    "previous_messages": previous_messages,
                    "already_asked_fields": [],
                    "required_fields": ["complaint_summary", "incident_location"],
                    "evidence_metadata": [],
                    "submitted_at": msg.created_at.isoformat(),
                    "input_type": msg.input_type,
                    "event_id": f"retry-{rec.failure_id}-a{rec.attempt_count + 1}",
                },
            )

        if rec.operation_type == "evidence_extraction":
            ev_id = safe_ctx.get("evidence_id") or (
                rec.source_record_ref if rec.source_record_ref.startswith("ev-") else None
            )
            if not ev_id or self._extraction_service is None:
                return FailureRecoveryPlanResponse(
                    failure_id=rec.failure_id,
                    operation_type=rec.operation_type,
                    recovery_action="operator_required",
                    can_execute=False,
                    reason="Evidence reference or extraction service unavailable.",
                )
            ev = await session.get(EvidenceRecord, ev_id)
            if ev is None or ev.processing_status == "quarantined":
                return FailureRecoveryPlanResponse(
                    failure_id=rec.failure_id,
                    operation_type=rec.operation_type,
                    recovery_action="operator_required",
                    can_execute=False,
                    reason="Evidence missing or quarantined; extraction refused.",
                )
            ext = (
                await session.execute(
                    select(EvidenceExtractionRecord).where(EvidenceExtractionRecord.evidence_id == ev_id)
                )
            ).scalar_one_or_none()
            if ext is not None and ext.processing_status in {"EXTRACTED", "NEEDS_REVIEW"}:
                await self.resolve_failure(
                    session,
                    failure_id=rec.failure_id,
                    payload=FailureResolveRequest(
                        resolution_note="Evidence extraction already completed in Workflow 04.",
                        actor_ref="recovery:evidence-adapter",
                    ),
                )
                return FailureRecoveryPlanResponse(
                    failure_id=rec.failure_id,
                    operation_type=rec.operation_type,
                    recovery_action="resolved_idempotent_noop",
                    can_execute=False,
                    reason="Evidence extraction already completed.",
                )
            if ext is not None and ext.attempt_count >= self._settings.evidence_max_retry_attempts:
                return FailureRecoveryPlanResponse(
                    failure_id=rec.failure_id,
                    operation_type=rec.operation_type,
                    recovery_action="operator_required",
                    can_execute=False,
                    reason="Evidence extraction exhausted its Workflow 04 retry budget.",
                )
            await self._extraction_service.enqueue_extraction(
                session,
                evidence_id=ev_id,
                session_factory=session_factory,
                run_inline=False,
            )
            return FailureRecoveryPlanResponse(
                failure_id=rec.failure_id,
                operation_type=rec.operation_type,
                recovery_action="delegate_to_evidence_worker",
                can_execute=True,
                reason="Delegated to authoritative EvidenceExtractionService (no duplicate queue created).",
                replay_payload={"evidence_id": ev_id},
            )

        if rec.operation_type == "outbound_delivery":
            idem = safe_ctx.get("delivery_idempotency_key")
            notif = None
            if idem:
                notif = (
                    await session.execute(
                        select(TelegramNotificationRecord).where(
                            TelegramNotificationRecord.idempotency_key == str(idem)
                        )
                    )
                ).scalar_one_or_none()
            if notif is not None and notif.delivery_status == "DELIVERED":
                await self.resolve_failure(
                    session,
                    failure_id=rec.failure_id,
                    payload=FailureResolveRequest(
                        resolution_note="Outbound delivery already DELIVERED; duplicate send prevented.",
                        actor_ref="recovery:outbound-adapter",
                    ),
                )
                return FailureRecoveryPlanResponse(
                    failure_id=rec.failure_id,
                    operation_type=rec.operation_type,
                    recovery_action="resolved_idempotent_noop",
                    can_execute=False,
                    reason="Outbound message already delivered.",
                )
            return FailureRecoveryPlanResponse(
                failure_id=rec.failure_id,
                operation_type=rec.operation_type,
                recovery_action="check_outbound_delivery",
                can_execute=bool(rec.retryable),
                reason="Outbound delivery verified not yet DELIVERED.",
                replay_payload={"notification_id": notif.notification_id if notif else None},
            )

        return FailureRecoveryPlanResponse(
            failure_id=rec.failure_id,
            operation_type=rec.operation_type,
            recovery_action="unsupported",
            can_execute=False,
            reason=f"Unsupported automated recovery for operation_type={rec.operation_type}.",
        )

    async def get_failure(
        self,
        session: AsyncSession,
        *,
        failure_id: str,
    ) -> FailureRecordResponse:
        rec = await session.get(ProcessingFailureRecord, failure_id)
        if rec is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Failure record not found.")
        return self._to_response(rec)

    async def operator_action(
        self,
        session: AsyncSession,
        *,
        failure_id: str,
        principal: OperatorPrincipal,
        payload: OperatorFailureActionRequest,
    ) -> FailureRecordResponse:
        now = _utc_now()
        rec = await session.get(ProcessingFailureRecord, failure_id)
        if rec is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Failure record not found.")

        actor_ref = principal.actor_ref
        prior_state = rec.state

        if payload.action == "inspect":
            await record_audit_event(
                session,
                event_type="failure_operator_inspect",
                conversation_id=rec.conversation_id,
                actor_ref=actor_ref,
                details={
                    "failure_id": rec.failure_id,
                    "operator_email": principal.email,
                    "operator_role": principal.role,
                    "auth_source": principal.auth_source,
                    "prior_state": prior_state,
                    "resulting_state": rec.state,
                },
            )
            await session.commit()
            return self._to_response(rec)

        if payload.action == "resolve":
            rec.last_operator_actor = actor_ref
            rec.last_operator_action = "resolve"
            return await self.resolve_failure(
                session,
                failure_id=failure_id,
                payload=FailureResolveRequest(resolution_note=payload.note, actor_ref=actor_ref),
            )

        if payload.action == "cancel":
            rec.last_operator_actor = actor_ref
            rec.last_operator_action = "cancel"
            return await self.cancel_failure(
                session,
                failure_id=failure_id,
                payload=FailureCancelRequest(reason=payload.note, actor_ref=actor_ref),
            )

        if payload.action == "retry":
            if rec.state in TERMINAL_FAILURE_STATES:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Cannot retry failure in terminal state {rec.state}.",
                )
            if rec.failure_category == "OUTBOUND_AMBIGUOUS":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Cannot retry ambiguous outbound delivery; resolve or cancel instead.",
                )
            rec.state = "RETRY_SCHEDULED"
            rec.retryable = True
            rec.next_retry_at = now
            if rec.attempt_count >= rec.max_attempts:
                rec.max_attempts = rec.attempt_count + 1
            rec.last_operator_actor = actor_ref
            rec.last_operator_action = "retry"
            rec.updated_at = now
            if payload.note:
                rec.resolution_note = sanitize_diagnostic_message(payload.note, max_length=500)

            await record_audit_event(
                session,
                event_type="failure_operator_retry",
                conversation_id=rec.conversation_id,
                actor_ref=actor_ref,
                details={
                    "failure_id": rec.failure_id,
                    "prior_state": prior_state,
                    "resulting_state": rec.state,
                    "max_attempts": rec.max_attempts,
                },
            )
            await session.commit()
            return self._to_response(rec)

        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported operator action.")
