"""Durable, idempotent Evidence Extraction Service & bounded worker (Phase 2.7)."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai_runtime.whisper_service import WhisperSmallService
from app.config import Settings
from app.db.models import EvidenceAccessLog, EvidenceExtractionRecord, EvidenceRecord
from app.evidence.extractors import (
    ExtractionError,
    ExtractionOutput,
    classify_extraction_type,
    extract_audio_bytes,
    extract_image_bytes,
    extract_pdf_bytes,
)
from app.storage.base import PrivateObjectStorage

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _is_extractable_evidence(ev: EvidenceRecord) -> bool:
    """Only stored, antivirus-verified clean evidence may enter extraction."""
    return ev.processing_status == "stored" and ev.malware_scan_status == "clean"


class EvidenceExtractionService:
    """Orchestrates durable, idempotent PDF/OCR/Image/Audio extraction without holding DB locks."""

    def __init__(
        self,
        *,
        settings: Settings,
        storage: PrivateObjectStorage,
        whisper_service: WhisperSmallService | None = None,
    ) -> None:
        self._settings = settings
        self._storage = storage
        self._whisper = whisper_service or WhisperSmallService(
            model_name=settings.whisper_model,
            device="cpu",
            compute_type="int8",
            cpu_threads=4,
            download_dir=settings.whisper_download_dir,
        )
        self._job_semaphore = asyncio.Semaphore(settings.evidence_max_concurrent_jobs)
        self._whisper_semaphore = asyncio.Semaphore(1)
        self._active_tasks: set[asyncio.Task[Any]] = set()

    def build_idempotency_key(self, evidence_id: str, source_sha256: str) -> str:
        return f"{evidence_id}:{source_sha256}:{self._settings.evidence_extraction_pipeline_version}"

    async def ensure_job(self, session: AsyncSession, evidence: EvidenceRecord) -> EvidenceExtractionRecord:
        """Create a PENDING (or UNSUPPORTED) extraction record idempotently."""
        idem_key = self.build_idempotency_key(evidence.evidence_id, evidence.sha256_hash)
        existing = (
            await session.execute(
                select(EvidenceExtractionRecord).where(EvidenceExtractionRecord.idempotency_key == idem_key)
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

        ext_type = classify_extraction_type(evidence.detected_mime_type, evidence.original_filename)
        is_unsupported = ext_type in {"video", "unsupported"}
        now = _utc_now()
        record = EvidenceExtractionRecord(
            extraction_id=f"ext-{uuid.uuid4().hex[:12]}",
            evidence_id=evidence.evidence_id,
            source_sha256=evidence.sha256_hash,
            pipeline_version=self._settings.evidence_extraction_pipeline_version,
            idempotency_key=idem_key,
            extraction_type=ext_type,
            processing_status="UNSUPPORTED" if is_unsupported else "PENDING",
            safe_error_code="UNSUPPORTED_MEDIA_TYPE" if is_unsupported else None,
            safe_error_message="Extraction is not supported for this media type." if is_unsupported else None,
            completed_at=now if is_unsupported else None,
            created_at=now,
            updated_at=now,
        )
        try:
            async with session.begin_nested():
                session.add(record)
                await session.flush()
            return record
        except IntegrityError:
            existing = (
                await session.execute(
                    select(EvidenceExtractionRecord).where(EvidenceExtractionRecord.idempotency_key == idem_key)
                )
            ).scalar_one()
            return existing

    async def recover_interrupted_jobs(self, session: AsyncSession) -> int:
        """Recover any PROCESSING jobs left over from a prior FastAPI restart."""
        stmt = select(EvidenceExtractionRecord).where(EvidenceExtractionRecord.processing_status == "PROCESSING")
        rows = (await session.execute(stmt)).scalars().all()
        recovered = 0
        for job in rows:
            if job.attempt_count < self._settings.evidence_max_retry_attempts:
                job.processing_status = "QUEUED"
                job.worker_id = None
                job.safe_error_code = "WORKER_RESTART_RECOVERED"
            else:
                job.processing_status = "FAILED"
                job.safe_error_code = "WORKER_INTERRUPTED"
                job.safe_error_message = "Extraction exceeded retry limit after worker restart."
                job.completed_at = _utc_now()
            recovered += 1
        if recovered:
            await session.commit()
        return recovered

    async def list_pending_jobs(self, session: AsyncSession, *, limit: int = 10) -> list[dict[str, Any]]:
        stmt = (
            select(EvidenceExtractionRecord, EvidenceRecord)
            .join(EvidenceRecord, EvidenceRecord.evidence_id == EvidenceExtractionRecord.evidence_id)
            .where(
                EvidenceRecord.processing_status == "stored",
                EvidenceRecord.malware_scan_status == "clean",
                EvidenceExtractionRecord.processing_status.in_(["PENDING", "QUEUED", "FAILED"]),
            )
            .order_by(EvidenceExtractionRecord.created_at.asc())
            .limit(limit)
        )
        rows = (await session.execute(stmt)).all()
        items: list[dict[str, Any]] = []
        for job, ev in rows:
            if job.processing_status == "FAILED" and job.attempt_count >= self._settings.evidence_max_retry_attempts:
                continue
            items.append(
                {
                    "extraction_id": job.extraction_id,
                    "evidence_id": ev.evidence_id,
                    "conversation_id": ev.conversation_id,
                    "draft_id": ev.draft_id,
                    "original_filename": ev.original_filename,
                    "mime_type": ev.detected_mime_type,
                    "file_size": ev.file_size,
                    "source_sha256": job.source_sha256,
                    "extraction_type": job.extraction_type,
                    "processing_status": job.processing_status,
                    "attempt_count": job.attempt_count,
                    "max_attempts": self._settings.evidence_max_retry_attempts,
                }
            )
        return items

    async def enqueue_extraction(
        self,
        session: AsyncSession,
        *,
        evidence_id: str,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
        run_inline: bool = False,
    ) -> EvidenceExtractionRecord:
        ev = (
            await session.execute(select(EvidenceRecord).where(EvidenceRecord.evidence_id == evidence_id))
        ).scalar_one_or_none()
        if ev is None:
            raise LookupError("Evidence record not found.")
        if not _is_extractable_evidence(ev):
            session.add(
                EvidenceAccessLog(
                    evidence_id=ev.evidence_id,
                    actor_id="system_extractor",
                    actor_role="system_extractor",
                    action="evidence_extract_enqueue",
                    allowed=False,
                    reason=(
                        f"Refused extraction: processing_status={ev.processing_status}, "
                        f"malware_scan_status={ev.malware_scan_status}"
                    )[:255],
                )
            )
            await session.commit()
            raise PermissionError(
                "Evidence cannot be extracted unless processing_status='stored' "
                f"and malware_scan_status='clean' (got processing_status={ev.processing_status!r}, "
                f"malware_scan_status={ev.malware_scan_status!r})."
            )

        job = await self.ensure_job(session, ev)
        if job.processing_status in {"EXTRACTED", "NEEDS_REVIEW", "UNSUPPORTED", "PROCESSING"}:
            await session.commit()
            return job

        if job.processing_status == "FAILED" and job.attempt_count >= self._settings.evidence_max_retry_attempts:
            await session.commit()
            return job

        job.processing_status = "QUEUED"
        await session.commit()

        if run_inline and session_factory is not None:
            await self.process_job(job.extraction_id, session_factory)
            await session.refresh(job)
        elif session_factory is not None:
            task = asyncio.create_task(self.process_job(job.extraction_id, session_factory))
            self._active_tasks.add(task)
            task.add_done_callback(self._active_tasks.discard)

        return job

    async def _claim_job(self, session: AsyncSession, extraction_id: str, worker_id: str) -> dict[str, Any] | None:
        now = _utc_now()
        clean_evidence_ids = select(EvidenceRecord.evidence_id).where(
            EvidenceRecord.processing_status == "stored",
            EvidenceRecord.malware_scan_status == "clean",
        )
        stmt = (
            update(EvidenceExtractionRecord)
            .where(
                EvidenceExtractionRecord.extraction_id == extraction_id,
                EvidenceExtractionRecord.processing_status.in_(["PENDING", "QUEUED"]),
                EvidenceExtractionRecord.evidence_id.in_(clean_evidence_ids),
            )
            .values(
                processing_status="PROCESSING",
                worker_id=worker_id,
                started_at=now,
                attempt_count=EvidenceExtractionRecord.attempt_count + 1,
                safe_error_code=None,
                safe_error_message=None,
                updated_at=now,
            )
        )
        res = await session.execute(stmt)
        if not res.rowcount:
            check_row = (
                await session.execute(
                    select(EvidenceExtractionRecord, EvidenceRecord)
                    .join(EvidenceRecord, EvidenceRecord.evidence_id == EvidenceExtractionRecord.evidence_id)
                    .where(EvidenceExtractionRecord.extraction_id == extraction_id)
                )
            ).first()
            if check_row is not None:
                _chk_job, chk_ev = check_row
                if not _is_extractable_evidence(chk_ev):
                    session.add(
                        EvidenceAccessLog(
                            evidence_id=chk_ev.evidence_id,
                            actor_id=worker_id,
                            actor_role="system_extractor",
                            action="evidence_extract",
                            allowed=False,
                            reason=(
                                f"Refused claim: processing_status={chk_ev.processing_status}, "
                                f"malware_scan_status={chk_ev.malware_scan_status}"
                            )[:255],
                        )
                    )
                    await session.commit()
                    return None
            await session.rollback()
            return None

        row = (
            await session.execute(
                select(EvidenceExtractionRecord, EvidenceRecord)
                .join(EvidenceRecord, EvidenceRecord.evidence_id == EvidenceExtractionRecord.evidence_id)
                .where(EvidenceExtractionRecord.extraction_id == extraction_id)
            )
        ).first()
        await session.commit()
        if row is None:
            return None
        job, ev = row
        return {
            "extraction_id": job.extraction_id,
            "evidence_id": ev.evidence_id,
            "storage_object_key": ev.storage_object_key,
            "source_sha256": job.source_sha256,
            "mime_type": ev.detected_mime_type,
            "original_filename": ev.original_filename,
            "extraction_type": job.extraction_type,
            "attempt_count": job.attempt_count,
            "processing_status": ev.processing_status,
            "malware_scan_status": ev.malware_scan_status,
        }

    async def process_job(self, extraction_id: str, session_factory: async_sessionmaker[AsyncSession]) -> None:
        worker_id = f"wrk-{uuid.uuid4().hex[:8]}"
        async with self._job_semaphore:
            async with session_factory() as session:
                claimed = await self._claim_job(session, extraction_id, worker_id)
            if claimed is None:
                return

            if (
                claimed.get("processing_status") != "stored"
                or claimed.get("malware_scan_status") != "clean"
            ):
                async with session_factory() as session:
                    session.add(
                        EvidenceAccessLog(
                            evidence_id=claimed["evidence_id"],
                            actor_id=worker_id,
                            actor_role="system_extractor",
                            action="evidence_extract",
                            allowed=False,
                            reason=(
                                f"Refused processing: processing_status={claimed.get('processing_status')}, "
                                f"malware_scan_status={claimed.get('malware_scan_status')}"
                            )[:255],
                        )
                    )
                    await session.commit()
                return

            output: ExtractionOutput
            try:
                raw_bytes = await self._storage.get_object(claimed["storage_object_key"])
                actual_sha = hashlib.sha256(raw_bytes).hexdigest()
                if actual_sha != claimed["source_sha256"]:
                    raise ExtractionError("INTEGRITY_MISMATCH", "Stored evidence SHA-256 does not match original record.")

                ext_type = claimed["extraction_type"]
                if ext_type == "pdf":
                    output = await asyncio.wait_for(
                        asyncio.to_thread(extract_pdf_bytes, raw_bytes, self._settings),
                        timeout=self._settings.evidence_extraction_timeout_seconds,
                    )
                elif ext_type == "image":
                    output = await asyncio.wait_for(
                        asyncio.to_thread(extract_image_bytes, raw_bytes, self._settings),
                        timeout=self._settings.evidence_extraction_timeout_seconds,
                    )
                elif ext_type == "audio":
                    async with self._whisper_semaphore:
                        output = await asyncio.wait_for(
                            asyncio.to_thread(
                                extract_audio_bytes,
                                raw_bytes,
                                claimed["mime_type"],
                                claimed["original_filename"],
                                self._settings,
                                self._whisper,
                            ),
                            timeout=self._settings.evidence_extraction_timeout_seconds,
                        )
                else:
                    output = ExtractionOutput(
                        extraction_type=ext_type,
                        processing_status="UNSUPPORTED",
                        safe_error_code="UNSUPPORTED_MEDIA_TYPE",
                        safe_error_message="Extraction is not supported for this media type.",
                    )
            except TimeoutError:
                output = ExtractionOutput(
                    extraction_type=claimed["extraction_type"],
                    processing_status="FAILED",
                    safe_error_code="EXTRACTION_TIMEOUT",
                    safe_error_message="Evidence extraction timed out.",
                )
            except ExtractionError as exc:
                output = ExtractionOutput(
                    extraction_type=claimed["extraction_type"],
                    processing_status="FAILED",
                    safe_error_code=exc.code,
                    safe_error_message=exc.message[:500],
                )
            except Exception as exc:
                logger.warning("Evidence extraction failed for %s: %s", extraction_id, exc)
                output = ExtractionOutput(
                    extraction_type=claimed["extraction_type"],
                    processing_status="FAILED",
                    safe_error_code="STORAGE_OR_RUNTIME_ERROR",
                    safe_error_message=f"Extraction failed: {type(exc).__name__}",
                )

            async with session_factory() as session:
                job = (
                    await session.execute(
                        select(EvidenceExtractionRecord).where(
                            EvidenceExtractionRecord.extraction_id == extraction_id
                        )
                    )
                ).scalar_one_or_none()
                if job is None:
                    return
                now = _utc_now()
                job.processing_status = output.processing_status
                job.engine_name = output.engine_name
                job.engine_version = output.engine_version
                job.detected_language = output.detected_language
                job.language_probability = output.language_probability
                job.ocr_confidence = output.ocr_confidence
                job.extracted_text = output.extracted_text or None
                job.page_metadata_json = json.dumps(output.page_metadata, ensure_ascii=False) if output.page_metadata else None
                job.audio_segments_json = json.dumps(output.audio_segments, ensure_ascii=False) if output.audio_segments else None
                job.safe_error_code = output.safe_error_code
                job.safe_error_message = output.safe_error_message
                job.completed_at = now
                job.updated_at = now

                session.add(
                    EvidenceAccessLog(
                        evidence_id=claimed["evidence_id"],
                        actor_id=worker_id,
                        actor_role="system_extractor",
                        action="evidence_extract",
                        allowed=output.processing_status in {"EXTRACTED", "NEEDS_REVIEW", "UNSUPPORTED"},
                        reason=output.safe_error_code or output.processing_status,
                    )
                )
                await session.commit()

    async def record_failure(
        self,
        session: AsyncSession,
        *,
        evidence_id: str,
        error_code: str,
        error_message: str,
    ) -> EvidenceExtractionRecord:
        ev = (
            await session.execute(select(EvidenceRecord).where(EvidenceRecord.evidence_id == evidence_id))
        ).scalar_one_or_none()
        if ev is None:
            raise LookupError("Evidence record not found.")
        job = await self.ensure_job(session, ev)
        if job.processing_status in {"EXTRACTED", "UNSUPPORTED"}:
            await session.commit()
            return job
        job.attempt_count = min(job.attempt_count + 1, self._settings.evidence_max_retry_attempts)
        job.processing_status = "FAILED"
        job.safe_error_code = error_code[:64]
        job.safe_error_message = error_message[:500]
        job.completed_at = _utc_now()
        await session.commit()
        return job

    async def get_status_dict(self, session: AsyncSession, *, evidence_id: str) -> dict[str, Any]:
        ev = (
            await session.execute(select(EvidenceRecord).where(EvidenceRecord.evidence_id == evidence_id))
        ).scalar_one_or_none()
        if ev is None:
            raise LookupError("Evidence record not found.")
        job = (
            await session.execute(
                select(EvidenceExtractionRecord)
                .where(EvidenceExtractionRecord.evidence_id == evidence_id)
                .order_by(EvidenceExtractionRecord.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if job is None:
            job = await self.ensure_job(session, ev)
            await session.commit()

        return {
            "extraction_id": job.extraction_id,
            "evidence_id": job.evidence_id,
            "conversation_id": ev.conversation_id,
            "draft_id": ev.draft_id,
            "source_sha256": job.source_sha256,
            "pipeline_version": job.pipeline_version,
            "extraction_type": job.extraction_type,
            "processing_status": job.processing_status,
            "engine_name": job.engine_name,
            "engine_version": job.engine_version,
            "detected_language": job.detected_language,
            "language_probability": job.language_probability,
            "ocr_confidence": job.ocr_confidence,
            "extracted_text": (job.extracted_text or "")[:16000],
            "page_metadata": json.loads(job.page_metadata_json) if job.page_metadata_json else [],
            "audio_segments": json.loads(job.audio_segments_json) if job.audio_segments_json else [],
            "attempt_count": job.attempt_count,
            "max_attempts": self._settings.evidence_max_retry_attempts,
            "retry_allowed": job.attempt_count < self._settings.evidence_max_retry_attempts,
            "safe_error_code": job.safe_error_code,
            "safe_error_message": job.safe_error_message,
            "created_at": job.created_at.isoformat(),
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        }
