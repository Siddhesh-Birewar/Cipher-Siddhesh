"""Core FastAPI integration service for Phase 2.4 n8n channel orchestration."""

import asyncio
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.classification.classifier import CrimeClassifier
from app.classification.taxonomy_loader import TaxonomyBundle
from app.config import Settings
from app.conversation.manager import ConversationManager
from app.db.models import (
    ConversationRecord,
    EvidenceAccessLog,
    EvidenceExtractionRecord,
    EvidenceRecord,
    GrievanceAIAnalysisRecord,
    GrievanceDraftRecord,
    IntakeMessageRecord,
)
from app.evidence.extraction_service import EvidenceExtractionService
from app.evidence.service import EvidenceQuarantineError, EvidenceService
from app.gmail.attachments import sanitize_attachment_filename, validate_attachment_bytes
from app.gmail.exceptions import GmailAttachmentRejectedError
from app.governance.security import record_audit_event, sanitize_untrusted_text
from app.intake.agent import IntakeAgent
from app.intake.portal_schemas import StructuredFieldsOut
from app.intake.question_ledger import (
    NEVER_ASK_FIELDS,
    OneTimeQuestionEngine,
    compute_applicable_fields,
    is_field_populated,
)
from app.n8n.idempotency import (
    ingest_or_get_external_message,
    mark_processing_completed,
    mark_processing_failure,
    record_processing_attempt,
)
from app.n8n.schemas import (
    N8nAIFailureRequest,
    N8nAIFailureResponse,
    N8nAIResultRequest,
    N8nAIResultResponse,
    N8nConfirmRegistrationRequest,
    N8nConfirmRegistrationResponse,
    N8nContextEvidence,
    N8nContextMessage,
    N8nContextResponse,
    N8nEvidenceUploadResponse,
    N8nIngestRequest,
    N8nIngestResponse,
    N8nQuestionLedgerItem,
)
from app.notifications.i18n import resolve_language
from app.storage.base import PrivateObjectStorage
from app.storage.supabase_storage import SupabaseStorageAdapter

MAX_N8N_RETRY_ATTEMPTS = 5

_CONTACT_ALIASES: dict[str, tuple[str, ...]] = {
    "citizen_name": ("citizen_name", "complainant_name", "full_name", "sender_name", "name"),
    "citizen_email": ("citizen_email", "complainant_email", "sender_email", "email"),
    "citizen_phone": ("citizen_phone", "phone", "mobile", "mobile_number", "phone_number", "contact_number", "contact_phone"),
    "whatsapp_number": ("whatsapp_number", "wa_id"),
    "telegram_username": ("telegram_username", "tg_username", "username"),
}


def _persist_n8n_contact_fields(
    conv: ConversationRecord,
    fields_dict: dict[str, Any],
    provenance: dict[str, str],
    raw_source: dict[str, Any] | None,
    *,
    source_label: str,
) -> bool:
    """Safely extract and persist citizen contact fields sent via n8n metadata or callbacks."""
    if not isinstance(raw_source, dict) or not raw_source:
        return False
    lowered = {str(k).strip().lower(): v for k, v in raw_source.items() if v is not None}
    changed = False
    for canonical, aliases in _CONTACT_ALIASES.items():
        val = None
        for alias in aliases:
            cand = lowered.get(alias)
            if cand is not None and str(cand).strip():
                val = sanitize_untrusted_text(str(cand).strip())[:200]
                break
        if not val:
            continue
        if canonical == "citizen_name" and not (conv.citizen_name or "").strip():
            conv.citizen_name = val
            changed = True
        elif canonical == "citizen_email" and "@" in val and not (conv.citizen_email or "").strip():
            conv.citizen_email = val.lower()
            changed = True
        if not str(fields_dict.get(canonical) or "").strip():
            fields_dict[canonical] = val.lower() if canonical == "citizen_email" else val
            provenance.setdefault(canonical, source_label)
            changed = True
    return changed


class N8nIntegrationService:
    """Authoritative backend service handling n8n channel ingestion, context, evidence, AI callbacks, and failures."""

    def __init__(
        self,
        *,
        settings: Settings,
        classifier: CrimeClassifier,
        taxonomy_bundle: TaxonomyBundle | None,
        evidence_service: EvidenceService,
        evidence_storage: PrivateObjectStorage,
        conversation_manager: ConversationManager,
        extraction_service: EvidenceExtractionService | None = None,
    ) -> None:
        self._settings = settings
        self._classifier = classifier
        self._taxonomy_bundle = taxonomy_bundle
        self._evidence_service = evidence_service
        self._evidence_storage = evidence_storage
        self._conversation_manager = conversation_manager
        self._extraction_service = extraction_service
        self._question_engine = OneTimeQuestionEngine()
        self._chat_locks: dict[str, asyncio.Lock] = {}

    def _get_chat_lock(self, scoped_chat_id: str) -> asyncio.Lock:
        lock = self._chat_locks.get(scoped_chat_id)
        if lock is None:
            lock = asyncio.Lock()
            self._chat_locks[scoped_chat_id] = lock
        return lock

    async def _resolve_or_create_channel_conversation(
        self,
        session: AsyncSession,
        *,
        channel: str,
        external_account_id: str,
        external_chat_id: str,
        external_user_id: str | None,
        language: str,
    ) -> tuple[ConversationRecord, GrievanceDraftRecord]:
        scoped_chat_id = f"{channel}:{external_account_id}:{external_chat_id}"
        stmt = (
            select(ConversationRecord)
            .where(
                ConversationRecord.channel == channel,
                ConversationRecord.external_chat_id == scoped_chat_id,
                ConversationRecord.state != "registered",
            )
            .order_by(ConversationRecord.created_at.desc())
            .limit(1)
        )
        conv = (await session.execute(stmt)).scalar_one_or_none()
        lang_meta = resolve_language(language)

        if conv is None:
            conv_id = f"conv-{uuid.uuid4().hex[:12]}"
            draft_id = f"draft-{uuid.uuid4().hex[:12]}"
            conv = ConversationRecord(
                conversation_id=conv_id,
                draft_id=draft_id,
                channel=channel,
                external_user_id=external_user_id or external_account_id,
                external_chat_id=scoped_chat_id,
                preferred_language=lang_meta.english_name,
                preferred_language_code=lang_meta.code,
                state="collecting",
                draft_status="ACTIVE",
                field_provenance_json="{}",
            )
            session.add(conv)
            await session.flush()

            draft = GrievanceDraftRecord(
                draft_id=draft_id,
                conversation_id=conv_id,
                telegram_user_id=external_user_id or external_account_id,
                telegram_chat_id=scoped_chat_id,
                draft_version=1,
                processing_status="DRAFTING",
                citizen_confirmation_status="PENDING",
            )
            session.add(draft)
            await session.flush()
            return conv, draft

        draft = (
            await session.execute(
                select(GrievanceDraftRecord)
                .where(GrievanceDraftRecord.conversation_id == conv.conversation_id)
                .order_by(GrievanceDraftRecord.updated_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if draft is None:
            draft_id = conv.draft_id or f"draft-{uuid.uuid4().hex[:12]}"
            draft = GrievanceDraftRecord(
                draft_id=draft_id,
                conversation_id=conv.conversation_id,
                telegram_user_id=external_user_id or external_account_id,
                telegram_chat_id=scoped_chat_id,
                draft_version=1,
                processing_status="DRAFTING",
                citizen_confirmation_status="PENDING",
            )
            conv.draft_id = draft_id
            session.add(draft)
            await session.flush()

        return conv, draft

    def _verify_channel_ownership(
        self,
        conv: ConversationRecord,
        *,
        channel: str,
        external_account_id: str,
    ) -> None:
        channel_norm = channel.strip().lower()
        account_norm = external_account_id.strip()
        parts = (conv.external_chat_id or "").split(":", 2)
        if (
            conv.channel != channel_norm
            or len(parts) < 3
            or parts[0] != channel_norm
            or parts[1] != account_norm
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Conversation does not belong to the specified channel and external account.",
            )

    async def ingest_external_message(
        self,
        session: AsyncSession,
        payload: N8nIngestRequest,
    ) -> N8nIngestResponse:
        scoped_chat_id = f"{payload.channel}:{payload.external_account_id.strip()}:{payload.external_chat_id.strip()}"
        async with self._get_chat_lock(scoped_chat_id):
            bind = session.get_bind()
            if bind is not None and bind.dialect.name == "postgresql":
                await session.execute(
                    text("SELECT pg_advisory_xact_lock(hashtext(:chat_key))"),
                    {"chat_key": scoped_chat_id},
                )

            # Check if message already exists before creating a new conversation/draft
            existing_msg = (
                await session.execute(
                    select(IntakeMessageRecord).where(
                        IntakeMessageRecord.channel == payload.channel,
                        IntakeMessageRecord.external_account_id == payload.external_account_id.strip(),
                        IntakeMessageRecord.external_message_id == payload.external_message_id.strip(),
                    )
                )
            ).scalar_one_or_none()

            if existing_msg is not None:
                return N8nIngestResponse(
                    success=True,
                    message_id=existing_msg.message_id,
                    conversation_id=existing_msg.conversation_id,
                    draft_id=existing_msg.draft_id,
                    duplicate=True,
                    processing_status=existing_msg.processing_status,
                )

            conv, draft = await self._resolve_or_create_channel_conversation(
                session,
                channel=payload.channel,
                external_account_id=payload.external_account_id.strip(),
                external_chat_id=payload.external_chat_id.strip(),
                external_user_id=payload.external_user_id,
                language=payload.citizen_language,
            )

            msg_record, was_dup = await ingest_or_get_external_message(
                session,
                conversation_id=conv.conversation_id,
                draft_id=draft.draft_id,
                channel=payload.channel,
                external_account_id=payload.external_account_id.strip(),
                external_message_id=payload.external_message_id.strip(),
                original_text=payload.citizen_message,
                selected_language=conv.preferred_language,
                input_type=payload.input_type,
                n8n_workflow_id=payload.n8n_workflow_id,
                n8n_execution_id=payload.n8n_execution_id,
                idempotency_key=f"n8n:{payload.channel}:{payload.external_account_id.strip()}:{payload.external_message_id.strip()}",
            )

            if not was_dup:
                existing_cf = json.loads(conv.collected_fields_json or "{}")
                existing_prov = json.loads(conv.field_provenance_json or "{}")
                if _persist_n8n_contact_fields(
                    conv,
                    existing_cf,
                    existing_prov,
                    payload.source_metadata,
                    source_label="n8n_source_metadata",
                ):
                    conv.collected_fields_json = json.dumps(existing_cf, ensure_ascii=False)
                    conv.field_provenance_json = json.dumps(existing_prov, ensure_ascii=False)
                    draft.structured_grievance_json = conv.collected_fields_json

                applicable = compute_applicable_fields(None, self._taxonomy_bundle)
                await self._question_engine.ensure_ledger_entries(
                    session,
                    draft_id=draft.draft_id,
                    conversation_id=conv.conversation_id,
                    applicable_fields=applicable,
                )
                await record_audit_event(
                    session,
                    event_type="n8n_message_ingested",
                    conversation_id=conv.conversation_id,
                    actor_ref=f"n8n:{payload.channel}",
                    details={
                        "event_id": payload.event_id,
                        "message_id": msg_record.message_id,
                        "draft_id": draft.draft_id,
                        "channel": payload.channel,
                        "attachment_only": not bool(payload.citizen_message.strip()),
                    },
                )
            await session.commit()

            return N8nIngestResponse(
                success=True,
                message_id=msg_record.message_id,
                conversation_id=msg_record.conversation_id,
                draft_id=msg_record.draft_id,
                duplicate=was_dup,
                processing_status=msg_record.processing_status,
            )

    async def get_conversation_context(
        self,
        session: AsyncSession,
        *,
        conversation_id: str,
        channel: str,
        external_account_id: str,
    ) -> N8nContextResponse:
        conv = (
            await session.execute(
                select(ConversationRecord).where(ConversationRecord.conversation_id == conversation_id)
            )
        ).scalar_one_or_none()
        if conv is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
        self._verify_channel_ownership(conv, channel=channel, external_account_id=external_account_id)

        draft = (
            await session.execute(
                select(GrievanceDraftRecord)
                .where(GrievanceDraftRecord.conversation_id == conv.conversation_id)
                .order_by(GrievanceDraftRecord.updated_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if draft is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found.")

        struct_fields = json.loads(draft.structured_grievance_json or "{}")
        clf_raw = json.loads(draft.provisional_classification_json or "{}")
        applicable = compute_applicable_fields(clf_raw.get("group_id"), self._taxonomy_bundle)
        ledger_map = await self._question_engine.ensure_ledger_entries(
            session,
            draft_id=draft.draft_id,
            conversation_id=conv.conversation_id,
            applicable_fields=applicable,
        )

        asked_fields = [k for k, e in ledger_map.items() if e.asked_count > 0 or e.question_status != "NOT_ASKED"]
        missing_fields = [
            k
            for k in applicable
            if not is_field_populated(struct_fields.get(k))
            and (k not in ledger_map or ledger_map[k].question_status == "NOT_ASKED")
        ]

        msg_rows = (
            await session.execute(
                select(IntakeMessageRecord)
                .where(IntakeMessageRecord.conversation_id == conv.conversation_id)
                .order_by(IntakeMessageRecord.id.asc())
            )
        ).scalars().all()

        ev_ids = json.loads(draft.evidence_references_json or "[]")
        ev_items: list[N8nContextEvidence] = []
        if ev_ids:
            ev_rows = (
                await session.execute(select(EvidenceRecord).where(EvidenceRecord.evidence_id.in_(ev_ids)))
            ).scalars().all()
            ext_rows = (
                await session.execute(
                    select(EvidenceExtractionRecord).where(EvidenceExtractionRecord.evidence_id.in_(ev_ids))
                )
            ).scalars().all()
            ext_by_ev = {ex.evidence_id: ex for ex in ext_rows}
            ev_items = []
            for e in ev_rows:
                ex = ext_by_ev.get(e.evidence_id)
                preview = (ex.extracted_text[:1000] if ex and ex.extracted_text else None)
                ev_items.append(
                    N8nContextEvidence(
                        evidence_id=e.evidence_id,
                        file_name=e.original_filename,
                        mime_type=e.detected_mime_type,
                        file_size=e.file_size,
                        sha256_hash=e.sha256_hash,
                        processing_status=e.processing_status,
                        uploaded_at=e.uploaded_at,
                        extraction_status=ex.processing_status if ex else None,
                        extraction_engine=ex.engine_name if ex else None,
                        extracted_text_preview=preview,
                        extracted_text_untrusted=True,
                    )
                )

        return N8nContextResponse(
            conversation_id=conv.conversation_id,
            draft_id=draft.draft_id,
            draft_version=draft.draft_version,
            channel=conv.channel,
            external_account_id=external_account_id,
            citizen_language=conv.preferred_language,
            draft_processing_status=draft.processing_status,
            current_question_key=conv.current_question_key,
            messages=[
                N8nContextMessage(
                    message_id=m.message_id,
                    role=m.role,
                    input_type=m.input_type,
                    content=m.corrected_transcript or m.original_text,
                    processing_status=m.processing_status,
                    created_at=m.created_at,
                )
                for m in msg_rows
            ],
            asked_fields=asked_fields,
            missing_fields=missing_fields,
            required_fields=applicable,
            question_ledger=[
                N8nQuestionLedgerItem(
                    field_key=e.field_key,
                    question_status=e.question_status,
                    asked_count=e.asked_count,
                    answer_received=e.answer_received,
                    answer_status=e.answer_status,
                )
                for e in sorted(ledger_map.values(), key=lambda x: x.id)
            ],
            structured_fields=struct_fields,
            evidence=ev_items,
        )

    async def upload_evidence(
        self,
        session: AsyncSession,
        *,
        channel: str,
        external_account_id: str,
        conversation_id: str,
        draft_id: str,
        message_id: str,
        filename: str,
        mime_type: str,
        data: bytes,
    ) -> N8nEvidenceUploadResponse:
        if self._settings.storage_backend == "supabase" and not isinstance(
            self._evidence_storage, SupabaseStorageAdapter
        ):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Supabase Storage is configured but unavailable.",
            )

        conv = (
            await session.execute(
                select(ConversationRecord).where(ConversationRecord.conversation_id == conversation_id)
            )
        ).scalar_one_or_none()
        if conv is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
        self._verify_channel_ownership(conv, channel=channel, external_account_id=external_account_id)

        draft = await session.get(GrievanceDraftRecord, draft_id)
        if draft is None or draft.conversation_id != conv.conversation_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found for conversation.")

        msg = (
            await session.execute(
                select(IntakeMessageRecord).where(
                    IntakeMessageRecord.message_id == message_id,
                    IntakeMessageRecord.conversation_id == conv.conversation_id,
                )
            )
        ).scalar_one_or_none()
        if msg is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found for conversation.")

        safe_name = sanitize_attachment_filename(filename)
        try:
            evidence_type = validate_attachment_bytes(
                data,
                mime_type=mime_type,
                max_bytes=self._settings.max_media_size_bytes,
            )
        except GmailAttachmentRejectedError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        try:
            ev_record = await self._evidence_service.ingest_evidence(
                session,
                conversation_id=conv.conversation_id,
                draft_id=draft.draft_id,
                evidence_type=evidence_type,
                original_filename=safe_name,
                mime_type=mime_type,
                data=data,
                uploaded_by_ref=f"n8n:{channel}:{external_account_id}",
                access_scope="intake_officer",
            )
        except EvidenceQuarantineError as exc:
            await session.commit()
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        except Exception as exc:
            await session.rollback()
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Evidence storage failed: {exc}",
            ) from exc

        ev_ids = json.loads(draft.evidence_references_json or "[]")
        if ev_record.evidence_id not in ev_ids:
            ev_ids.append(ev_record.evidence_id)
            draft.evidence_references_json = json.dumps(ev_ids)

        session.add(
            EvidenceAccessLog(
                evidence_id=ev_record.evidence_id,
                actor_id=f"n8n:{channel}",
                actor_role="n8n_service",
                action="upload_ingest",
                allowed=True,
                reason="Ingested from n8n external channel.",
            )
        )
        if self._extraction_service is not None:
            await self._extraction_service.ensure_job(session, ev_record)

        await record_audit_event(
            session,
            event_type="n8n_evidence_uploaded",
            conversation_id=conv.conversation_id,
            actor_ref=f"n8n:{channel}",
            details={"evidence_id": ev_record.evidence_id, "sha256": ev_record.sha256_hash},
        )
        await session.commit()

        return N8nEvidenceUploadResponse(
            evidence_id=ev_record.evidence_id,
            conversation_id=conv.conversation_id,
            draft_id=draft.draft_id,
            file_name=ev_record.original_filename,
            mime_type=ev_record.detected_mime_type,
            file_size=ev_record.file_size,
            sha256_hash=ev_record.sha256_hash,
            processing_status=ev_record.processing_status,
        )

    async def submit_ai_result(
        self,
        session: AsyncSession,
        payload: N8nAIResultRequest,
    ) -> N8nAIResultResponse:
        msg_stmt = select(IntakeMessageRecord).where(IntakeMessageRecord.message_id == payload.message_id)
        bind = session.get_bind()
        if bind is not None and bind.dialect.name == "postgresql":
            msg_stmt = msg_stmt.with_for_update()
        msg = (await session.execute(msg_stmt)).scalar_one_or_none()
        if msg is None or msg.conversation_id != payload.conversation_id or msg.draft_id != payload.draft_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Persisted message/conversation/draft relationship not found.",
            )

        conv = await session.get(ConversationRecord, payload.conversation_id)
        draft = await session.get(GrievanceDraftRecord, payload.draft_id)
        if conv is None or draft is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation or draft not found.")

        # Idempotent duplicate callback guard
        if msg.processing_status == "COMPLETED" and msg.n8n_execution_id == payload.n8n_execution_id:
            existing_assistant = (
                await session.execute(
                    select(IntakeMessageRecord)
                    .where(
                        IntakeMessageRecord.conversation_id == conv.conversation_id,
                        IntakeMessageRecord.role == "assistant",
                        IntakeMessageRecord.n8n_execution_id == payload.n8n_execution_id,
                    )
                    .limit(1)
                )
            ).scalar_one_or_none()
            return N8nAIResultResponse(
                success=True,
                duplicate_callback=True,
                message_id=msg.message_id,
                conversation_id=conv.conversation_id,
                draft_id=draft.draft_id,
                draft_version=draft.draft_version,
                processing_status=msg.processing_status,
                assistant_message_id=existing_assistant.message_id if existing_assistant else None,
                permitted_citizen_response=existing_assistant.original_text if existing_assistant else "",
                next_question_key=conv.current_question_key,
                authoritative_missing_fields=json.loads(draft.missing_fields_json or "[]"),
                provisional_classification=json.loads(draft.provisional_classification_json or "{}"),
                official_grievance_registered=False,
            )

        await record_processing_attempt(
            session,
            message=msg,
            n8n_execution_id=payload.n8n_execution_id,
            n8n_workflow_id=payload.n8n_workflow_id,
        )

        # Validate and merge only allowed structured fields without touching immutable original_text
        fields_dict: dict[str, str | None] = json.loads(draft.structured_grievance_json or "{}")
        provenance: dict[str, str] = json.loads(conv.field_provenance_json or "{}")
        for key, val in payload.structured_grievance.items():
            if key in NEVER_ASK_FIELDS or key not in StructuredFieldsOut.model_fields:
                continue
            if val is not None and str(val).strip():
                fields_dict[key] = sanitize_untrusted_text(str(val).strip())
                if provenance.get(key) != "citizen_provided":
                    provenance[key] = "ai_extracted"

        _persist_n8n_contact_fields(
            conv,
            fields_dict,
            provenance,
            payload.structured_grievance,
            source_label="n8n_ai_extracted",
        )

        if not is_field_populated(fields_dict.get("complaint_narrative")):
            fields_dict["complaint_narrative"] = sanitize_untrusted_text(msg.original_text)
            provenance["complaint_narrative"] = "citizen_provided"

        narrative = fields_dict.get("complaint_narrative") or msg.original_text
        cls_res = self._classifier.classify(narrative, detected_language=conv.preferred_language)
        cls_dict = cls_res.model_dump()
        from app.classification.four_category import classify_four_category_deterministic

        c4 = classify_four_category_deterministic(narrative, language=conv.preferred_language)
        if c4.is_supported and c4.primary_category:
            is_restricted_4c = c4.primary_category in {"WOMEN_SAFETY", "CHILD_SAFETY"} or bool(cls_res.sensitivity_flag)
            cls_dict["domain_id"] = c4.primary_category
            cls_dict["subgroup_id"] = c4.subcategory
            cls_dict["display_label"] = c4.subcategory or c4.primary_category
            cls_dict["confidence"] = c4.classification_confidence
            cls_dict["secondary_categories"] = list(c4.secondary_categories)
            cls_dict["safety_flags"] = list(c4.safety_flags)
            cls_dict["sensitivity_flag"] = is_restricted_4c
            cls_dict["status"] = "RESTRICTED_REVIEW" if is_restricted_4c else "PREDICTED"
            cls_dict["workspace"] = "RESTRICTED_SPECIALIST_REVIEW" if is_restricted_4c else f"{c4.primary_category}_INTAKE"
            cls_dict["model_version"] = "cipher-four-category-deterministic-v1"
        elif c4.classification_status == "OUT_OF_SCOPE":
            cls_dict["domain_id"] = None
            cls_dict["status"] = "OUT_OF_SCOPE"
        cls_dict["human_review_required"] = True

        # Backend OneTimeQuestionEngine enforcement
        await self._question_engine.record_reply_to_active_question(
            session,
            draft_id=draft.draft_id,
            active_question_key=conv.current_question_key,
            citizen_text=msg.original_text,
            fields_dict=fields_dict,
        )
        applicable = compute_applicable_fields(cls_res.group_id, self._taxonomy_bundle)
        await self._question_engine.ensure_ledger_entries(
            session,
            draft_id=draft.draft_id,
            conversation_id=conv.conversation_id,
            applicable_fields=applicable,
        )
        await self._question_engine.sync_populated_fields(
            session,
            draft_id=draft.draft_id,
            fields_dict=fields_dict,
        )

        proposed_field = payload.follow_up.field_key if payload.follow_up else None
        proposed_text = payload.follow_up.question_text if payload.follow_up else None
        next_field, next_question = await self._question_engine.select_and_mark_next_question(
            session,
            draft_id=draft.draft_id,
            applicable_fields=applicable,
            fields_dict=fields_dict,
            language=conv.preferred_language,
            llm_proposed_field=proposed_field,
            llm_proposed_question=proposed_text,
        )
        suppressed_field = proposed_field if (proposed_field and proposed_field != next_field) else None
        conv.current_question_key = next_field

        # Authoritative missing fields & discrepancy comparison
        authoritative_missing = [
            k for k in applicable if not is_field_populated(fields_dict.get(k))
        ]
        discrepancies: list[str] = []
        ai_missing_set = set(payload.missing_fields)
        if not ai_missing_set and authoritative_missing:
            discrepancies.append(
                f"AI reported no missing fields, but backend requires/tracks: {', '.join(authoritative_missing)}"
            )

        permitted_reply = sanitize_untrusted_text(payload.citizen_response)
        if suppressed_field and next_question:
            permitted_reply = f"Thank you, I have updated your draft. {next_question}"
        elif suppressed_field and not next_question:
            permitted_reply = (
                "Thank you. I have recorded all available details in your grievance draft. "
                "Please reply to review or confirm your submission."
            )

        assistant_msg = IntakeMessageRecord(
            message_id=f"msg-{uuid.uuid4().hex[:12]}",
            conversation_id=conv.conversation_id,
            draft_id=draft.draft_id,
            role="assistant",
            input_type="text",
            processing_mode="online",
            original_text=permitted_reply,
            selected_language=conv.preferred_language,
            processing_status="COMPLETED",
            idempotency_key=f"n8n-ai-res:{msg.message_id}:{payload.n8n_execution_id}",
            channel=msg.channel,
            n8n_workflow_id=payload.n8n_workflow_id,
            n8n_execution_id=payload.n8n_execution_id,
            ai_provider=payload.ai_provider,
            ai_model=payload.ai_model,
            prompt_version=payload.prompt_version,
        )
        session.add(assistant_msg)

        draft.draft_version += 1
        draft.structured_grievance_json = json.dumps(fields_dict, ensure_ascii=False)
        draft.provisional_classification_json = json.dumps(cls_dict, ensure_ascii=False)
        draft.missing_fields_json = json.dumps(authoritative_missing)
        conv.collected_fields_json = draft.structured_grievance_json
        conv.draft_json = draft.structured_grievance_json
        conv.provisional_classification_json = draft.provisional_classification_json
        conv.field_provenance_json = json.dumps(provenance, ensure_ascii=False)
        conv.missing_fields_json = draft.missing_fields_json

        await mark_processing_completed(
            session,
            message=msg,
            ai_provider=payload.ai_provider,
            ai_model=payload.ai_model,
            prompt_version=payload.prompt_version,
        )
        await record_audit_event(
            session,
            event_type="n8n_ai_result_persisted",
            conversation_id=conv.conversation_id,
            actor_ref=f"n8n:{msg.channel}",
            details={
                "event_id": payload.event_id,
                "execution_id": payload.n8n_execution_id,
                "draft_version": draft.draft_version,
                "suppressed_field": suppressed_field,
                "discrepancies": discrepancies,
            },
        )
        await session.commit()

        return N8nAIResultResponse(
            success=True,
            duplicate_callback=False,
            message_id=msg.message_id,
            conversation_id=conv.conversation_id,
            draft_id=draft.draft_id,
            draft_version=draft.draft_version,
            processing_status="COMPLETED",
            assistant_message_id=assistant_msg.message_id,
            permitted_citizen_response=permitted_reply,
            next_question_key=next_field,
            suppressed_question_field=suppressed_field,
            authoritative_missing_fields=authoritative_missing,
            validation_discrepancies=discrepancies,
            provisional_classification=cls_dict,
            official_grievance_registered=False,
        )

    async def report_ai_failure(
        self,
        session: AsyncSession,
        payload: N8nAIFailureRequest,
    ) -> N8nAIFailureResponse:
        msg_stmt = select(IntakeMessageRecord).where(IntakeMessageRecord.message_id == payload.message_id)
        bind = session.get_bind()
        if bind is not None and bind.dialect.name == "postgresql":
            msg_stmt = msg_stmt.with_for_update()
        msg = (await session.execute(msg_stmt)).scalar_one_or_none()
        if msg is None or msg.conversation_id != payload.conversation_id or msg.draft_id != payload.draft_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Persisted message/conversation/draft relationship not found.",
            )

        if msg.processing_status == "COMPLETED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot mark an already COMPLETED message as FAILED.",
            )

        # Prevent duplicate failure callback from inflating attempt count
        if (
            msg.processing_status == "FAILED"
            and msg.n8n_execution_id == payload.n8n_execution_id
            and msg.processing_attempts >= payload.attempt_number
        ):
            retry_allowed = bool(payload.retryable and msg.processing_attempts < MAX_N8N_RETRY_ATTEMPTS)
            return N8nAIFailureResponse(
                success=True,
                duplicate_callback=True,
                message_id=msg.message_id,
                processing_status=msg.processing_status,
                processing_attempts=msg.processing_attempts,
                retry_allowed=retry_allowed,
                max_attempts=MAX_N8N_RETRY_ATTEMPTS,
            )

        if int(msg.processing_attempts or 0) >= MAX_N8N_RETRY_ATTEMPTS:
            return N8nAIFailureResponse(
                success=True,
                duplicate_callback=False,
                message_id=msg.message_id,
                processing_status=msg.processing_status,
                processing_attempts=int(msg.processing_attempts or 0),
                retry_allowed=False,
                max_attempts=MAX_N8N_RETRY_ATTEMPTS,
            )

        await record_processing_attempt(
            session,
            message=msg,
            n8n_execution_id=payload.n8n_execution_id,
            n8n_workflow_id=payload.n8n_workflow_id,
        )
        safe_err = f"[{payload.error_code}] {payload.error_message[:500]}"
        await mark_processing_failure(
            session,
            message=msg,
            error_details=safe_err,
            ai_provider=payload.provider,
            ai_model=payload.model,
        )
        await record_audit_event(
            session,
            event_type="n8n_ai_processing_failed",
            conversation_id=payload.conversation_id,
            actor_ref=f"n8n:{msg.channel}",
            details={
                "event_id": payload.event_id,
                "execution_id": payload.n8n_execution_id,
                "error_code": payload.error_code,
                "attempts": msg.processing_attempts,
                "retryable": payload.retryable,
            },
        )
        await session.commit()

        retry_allowed = bool(payload.retryable and msg.processing_attempts < MAX_N8N_RETRY_ATTEMPTS)
        return N8nAIFailureResponse(
            success=True,
            duplicate_callback=False,
            message_id=msg.message_id,
            processing_status=msg.processing_status,
            processing_attempts=msg.processing_attempts,
            retry_allowed=retry_allowed,
            max_attempts=MAX_N8N_RETRY_ATTEMPTS,
        )

    async def confirm_registration(
        self,
        session: AsyncSession,
        payload: N8nConfirmRegistrationRequest,
    ) -> N8nConfirmRegistrationResponse:
        if not payload.explicit_confirmation:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Explicit citizen confirmation is required before official registration.",
            )

        conv = await session.get(ConversationRecord, payload.conversation_id)
        if conv is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
        self._verify_channel_ownership(
            conv, channel=payload.channel, external_account_id=payload.external_account_id
        )

        draft = await session.get(GrievanceDraftRecord, payload.draft_id)
        if draft is None or draft.conversation_id != conv.conversation_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found for conversation.")
        if draft.processing_status in {"ABANDONED", "CANCELLED"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot confirm an abandoned or cancelled draft.",
            )
        if draft.draft_version != payload.expected_draft_version:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Draft version has changed since citizen confirmation was requested.",
            )

        confirm_msg = (
            await session.execute(
                select(IntakeMessageRecord).where(
                    IntakeMessageRecord.message_id == payload.confirmation_source_message_id,
                    IntakeMessageRecord.conversation_id == conv.conversation_id,
                    IntakeMessageRecord.draft_id == draft.draft_id,
                    IntakeMessageRecord.channel == payload.channel,
                    IntakeMessageRecord.external_account_id == payload.external_account_id.strip(),
                    IntakeMessageRecord.role == "citizen",
                )
            )
        ).scalar_one_or_none()
        if confirm_msg is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Confirmation source citizen message not found for this draft, channel, and account.",
            )

        intent = IntakeAgent().classify_intent(
            confirm_msg.original_text,
            "awaiting_confirmation",
            False,
        )
        if intent != "confirmation_yes" and confirm_msg.original_text.strip().upper() != "CONFIRM_SUBMIT":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Referenced citizen message does not express explicit confirmation.",
            )

        already_registered = bool(conv.grievance_id)
        result = await self._conversation_manager._register_grievance_idempotent(session, conv)
        await session.commit()

        return N8nConfirmRegistrationResponse(
            grievance_id=result.grievance_id or "",
            conversation_id=conv.conversation_id,
            draft_id=draft.draft_id,
            status="registered",
            already_registered=already_registered,
        )
