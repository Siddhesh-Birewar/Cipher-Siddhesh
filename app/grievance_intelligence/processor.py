"""Sequential, idempotent historical grievance intelligence processor (Qwen3 8B only)."""

import hashlib
import json
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai_runtime.model_manager import AIRuntimeManager
from app.classification.classifier import CrimeClassifier
from app.db.models import EvidenceRecord, GrievanceAIAnalysisRecord, GrievanceRecord
from app.governance.security import record_audit_event, sanitize_untrusted_text
from app.grievance_intelligence.schemas import BatchExecutionReport, DryRunReport
from app.intake.language import detect_language, normalize_text

PROMPT_VERSION = "hist-v1.0"
MODEL_VERSION = "qwen3:8b-ollama"

_EMAIL_PII_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_PII_RE = re.compile(r"(?<!\d)(?:\+91[-.\s]?)?[6-9]\d{9}(?!\d)")


def compute_source_record_hash(g: GrievanceRecord) -> str:
    """Compute deterministic SHA-256 hash of source grievance fields without mutating source."""
    canonical = "|".join(
        [
            g.grievance_id or "",
            g.original_text or "",
            g.normalized_text or "",
            g.description or "",
            g.location or "",
            g.category or "",
            g.evidence_ids_json or "",
        ]
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def minimize_pii_for_llm(text: str) -> str:
    """Strip unnecessary personal contact details (emails, phone numbers) before LLM prompt."""
    sanitized = sanitize_untrusted_text(text)
    sanitized = _EMAIL_PII_RE.sub("[REDACTED_EMAIL]", sanitized)
    sanitized = _PHONE_PII_RE.sub("[REDACTED_PHONE]", sanitized)
    return sanitized


class HistoricalGrievanceProcessor:
    """Processes existing grievances sequentially using offline Qwen3 8B without mutating source rows."""

    def __init__(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        ai_runtime: AIRuntimeManager,
        classifier: CrimeClassifier,
        taxonomy_version: str = "CIPHER-V1-UNCONFIGURED",
    ) -> None:
        self._session_factory = session_factory
        self._ai_runtime = ai_runtime
        self._classifier = classifier
        self._taxonomy_version = taxonomy_version

    async def _find_existing_analysis(
        self,
        session: AsyncSession,
        *,
        grievance_id: str,
        source_hash: str,
    ) -> GrievanceAIAnalysisRecord | None:
        stmt = (
            select(GrievanceAIAnalysisRecord)
            .where(
                GrievanceAIAnalysisRecord.grievance_id == grievance_id,
                GrievanceAIAnalysisRecord.model_name == "qwen3:8b",
                GrievanceAIAnalysisRecord.model_version == MODEL_VERSION,
                GrievanceAIAnalysisRecord.prompt_version == PROMPT_VERSION,
                GrievanceAIAnalysisRecord.taxonomy_version == self._taxonomy_version,
                GrievanceAIAnalysisRecord.source_record_hash == source_hash,
                GrievanceAIAnalysisRecord.processing_status.in_(["COMPLETED", "REVIEW_REQUIRED"]),
            )
            .limit(1)
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    async def dry_run(
        self,
        *,
        grievance_ids: list[str] | None = None,
        include_restricted: bool = False,
    ) -> DryRunReport:
        async with self._session_factory() as session:
            stmt = select(GrievanceRecord).order_by(GrievanceRecord.created_at.asc())
            if grievance_ids:
                stmt = stmt.where(GrievanceRecord.grievance_id.in_(grievance_ids))
            rows = (await session.execute(stmt)).scalars().all()

            already_processed = 0
            sensitive = 0
            missing_desc = 0
            invalid = 0
            eligible = 0

            for g in rows:
                if not g.grievance_id:
                    invalid += 1
                    continue
                if g.sensitivity_flag and not include_restricted:
                    sensitive += 1
                    continue
                text_body = (g.description or g.original_text or "").strip()
                if not text_body:
                    missing_desc += 1
                    continue
                src_hash = compute_source_record_hash(g)
                existing = await self._find_existing_analysis(
                    session, grievance_id=g.grievance_id, source_hash=src_hash
                )
                if existing is not None:
                    already_processed += 1
                    continue
                eligible += 1

            return DryRunReport(
                total_records=len(rows),
                eligible_records=eligible,
                already_processed_records=already_processed,
                sensitive_restricted_records=sensitive,
                missing_description_records=missing_desc,
                invalid_records=invalid,
                expected_processing_count=eligible,
            )

    async def process_batch(
        self,
        *,
        limit: int | None = None,
        grievance_ids: list[str] | None = None,
        reprocess: bool = False,
        include_restricted: bool = False,
        retry_failed_only: bool = False,
    ) -> BatchExecutionReport:
        t_start = time.perf_counter()
        processed_ok = 0
        review_req = 0
        skipped = 0
        failed = 0
        inference_timings: list[float] = []

        async with self._session_factory() as session:
            stmt = select(GrievanceRecord).order_by(GrievanceRecord.created_at.asc())
            if grievance_ids:
                stmt = stmt.where(GrievanceRecord.grievance_id.in_(grievance_ids))
            grievances = (await session.execute(stmt)).scalars().all()

        for g in grievances:
            if limit is not None and (processed_ok + review_req + failed) >= limit:
                break

            if g.sensitivity_flag and not include_restricted:
                skipped += 1
                continue

            raw_text = (g.description or g.original_text or "").strip()
            if not raw_text:
                skipped += 1
                continue

            src_hash = compute_source_record_hash(g)

            async with self._session_factory() as session:
                if not reprocess:
                    existing = await self._find_existing_analysis(
                        session, grievance_id=g.grievance_id, source_hash=src_hash
                    )
                    if existing is not None:
                        skipped += 1
                        continue

                if retry_failed_only:
                    failed_row = (
                        await session.execute(
                            select(GrievanceAIAnalysisRecord).where(
                                GrievanceAIAnalysisRecord.grievance_id == g.grievance_id,
                                GrievanceAIAnalysisRecord.processing_status == "FAILED",
                            )
                        )
                    ).scalar_one_or_none()
                    if failed_row is None:
                        skipped += 1
                        continue

                analysis_id = f"ana-{uuid.uuid4().hex[:12]}"
                started_at = datetime.now(timezone.utc)
                rec = GrievanceAIAnalysisRecord(
                    analysis_id=analysis_id,
                    grievance_id=g.grievance_id,
                    model_name="qwen3:8b",
                    model_version=MODEL_VERSION,
                    prompt_version=PROMPT_VERSION,
                    taxonomy_version=self._taxonomy_version,
                    source_record_hash=src_hash,
                    processing_status="PROCESSING",
                    human_review_status="PENDING_REVIEW",
                    processing_started_at=started_at,
                )
                session.add(rec)
                await session.commit()

            # Sequential single-record inference with PII minimization
            t_inf = time.perf_counter()
            try:
                detected_lang = detect_language(raw_text, preferred_language=g.language)
                normalized_desc = normalize_text(raw_text, detected_lang)
                minimized_text = minimize_pii_for_llm(raw_text)

                extraction = await self._ai_runtime.extract_serialized(
                    complaint_text=minimized_text,
                    compact_summary="",
                    response_language=detected_lang,
                )
                clf = self._classifier.classify(normalized_desc, detected_language=detected_lang)

                async with self._session_factory() as session:
                    ev_rows = (
                        await session.execute(
                            select(EvidenceRecord).where(EvidenceRecord.grievance_id == g.grievance_id)
                        )
                    ).scalars().all()
                    ev_refs = [
                        {
                            "evidence_id": e.evidence_id,
                            "evidence_type": e.evidence_type,
                            "mime_type": e.detected_mime_type,
                            "processing_status": e.processing_status,
                            "has_derived_artifacts": bool(e.derived_artifacts_json),
                        }
                        for e in ev_rows
                    ]

                    incident_facts = {
                        "incident_datetime": extraction.incident_datetime,
                        "incident_location": extraction.incident_location or g.location,
                        "city_district_state": extraction.city_district_state,
                        "involved_parties": extraction.involved_parties,
                        "platform_or_service": extraction.platform_or_service,
                        "financial_loss_amount": extraction.financial_loss_amount,
                        "impact_and_harm": extraction.impact_and_harm,
                        "is_ongoing": extraction.is_ongoing,
                        "urgent_safety_concern": extraction.urgent_safety_concern,
                        "provenance": {
                            "source_description": "CITIZEN_PROVIDED",
                            "extracted_facts": "AI_INFERRED",
                        },
                    }
                    sensitivity_flags = {
                        "source_sensitive": bool(g.sensitivity_flag),
                        "classifier_sensitive": bool(clf.sensitivity_flag),
                        "ai_sensitivity_detected": bool(extraction.sensitivity_detected),
                    }
                    needs_review = (
                        clf.human_review_required
                        or clf.status in ("UNCERTAIN", "OUT_OF_SCOPE", "REQUIRES_CLARIFICATION", "RESTRICTED_REVIEW")
                        or any(sensitivity_flags.values())
                    )
                    final_status = "REVIEW_REQUIRED" if needs_review else "COMPLETED"

                    row = await session.get(GrievanceAIAnalysisRecord, analysis_id)
                    if row is not None:
                        row.detected_language = detected_lang
                        row.normalized_description = normalized_desc
                        row.structured_summary = extraction.incident_summary or normalized_desc[:300]
                        row.incident_facts_json = json.dumps(incident_facts, ensure_ascii=False)
                        row.classification_result_json = clf.model_dump_json()
                        row.classification_status = clf.status
                        row.confidence_metadata_json = json.dumps(
                            {
                                "score": clf.confidence,
                                "score_type": clf.score_type,
                                "calibrated": False,
                                "reason_codes": clf.reason_codes,
                            }
                        )
                        row.missing_fields_json = json.dumps(extraction.missing_fields)
                        row.suggested_clarification_questions_json = json.dumps(
                            [extraction.proposed_followup_question]
                            if extraction.proposed_followup_question
                            else [],
                            ensure_ascii=False,
                        )
                        row.sensitivity_flags_json = json.dumps(sensitivity_flags)
                        row.evidence_references_json = json.dumps(ev_refs)
                        row.related_case_suggestions_json = json.dumps([])
                        row.processing_status = final_status
                        row.human_review_status = "REVIEW_REQUIRED" if needs_review else "PENDING_REVIEW"
                        row.processing_completed_at = datetime.now(timezone.utc)

                    inf_ms = round((time.perf_counter() - t_inf) * 1000.0, 2)
                    inference_timings.append(inf_ms)

                    await record_audit_event(
                        session,
                        event_type="historical_ai_analysis",
                        grievance_id=g.grievance_id,
                        actor_ref="AI_SYSTEM",
                        details={
                            "analysis_id": analysis_id,
                            "model_name": "qwen3:8b",
                            "model_version": MODEL_VERSION,
                            "prompt_version": PROMPT_VERSION,
                            "taxonomy_version": self._taxonomy_version,
                            "processing_status": final_status,
                            "classification_status": clf.status,
                            "reason_codes": clf.reason_codes,
                            "duration_ms": inf_ms,
                        },
                    )
                    await session.commit()

                if final_status == "REVIEW_REQUIRED":
                    review_req += 1
                else:
                    processed_ok += 1

            except Exception as exc:
                failed += 1
                async with self._session_factory() as session:
                    row = await session.get(GrievanceAIAnalysisRecord, analysis_id)
                    if row is not None:
                        row.processing_status = "FAILED"
                        row.error_details = str(exc)
                        row.processing_completed_at = datetime.now(timezone.utc)
                    await record_audit_event(
                        session,
                        event_type="historical_ai_analysis_failed",
                        grievance_id=g.grievance_id,
                        actor_ref="AI_SYSTEM",
                        details={"analysis_id": analysis_id, "error": str(exc)},
                    )
                    await session.commit()

        total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        avg_ms = round(sum(inference_timings) / len(inference_timings), 2) if inference_timings else None
        return BatchExecutionReport(
            total_scanned=len(grievances),
            processed_success=processed_ok,
            review_required=review_req,
            skipped=skipped,
            failed=failed,
            total_duration_ms=total_ms,
            avg_inference_ms=avg_ms,
            model_tag="qwen3:8b",
            prompt_version=PROMPT_VERSION,
            taxonomy_version=self._taxonomy_version,
        )
