"""Persistent multi-stage conversational intake officer for CIPHER."""

import json
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai_runtime.inference_scheduler import InferenceQueueFullError
from app.ai_runtime.model_manager import AIRuntimeManager
from app.ai_runtime.ollama_client import OllamaUnavailableError
from app.classification.classifier import CrimeClassifier
from app.db.models import (
    ConversationRecord,
    EvidenceRecord,
    GrievanceDraftRecord,
    GrievanceRecord,
    OrchestratorOutboxRecord,
)
from app.evidence.service import EvidenceService
from app.governance.security import record_audit_event, sanitize_untrusted_text
from app.intake.language import detect_language, normalize_text
from app.intake.question_engine import DynamicQuestionEngine
from app.notifications.dispatcher import DownstreamNotificationDispatcher
from app.notifications.i18n import LANGUAGES, resolve_language, t
from app.orchestrator.master_graph import MasterOrchestrator

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_CONFIRM_WORDS = {"yes", "y", "confirm", "confirmed", "submit", "haan", "ha", "हो", "होय", "हाँ"}
_CANCEL_WORDS = {"no", "n", "cancel", "stop", "nahi", "na", "नहीं", "नाही"}
_SKIP_WORDS = {"skip", "i don't know", "dont know", "unknown", "prefer not to share", "na"}


@dataclass(slots=True)
class ConversationalTurnResult:
    conversation_id: str
    draft_id: str | None
    reply_text: str
    inline_keyboard: list[list[dict[str, str]]] | None = None
    state: str = "welcome"
    detected_language: str = "English"
    selected_language: str = "English"
    normalized_text: str = ""
    grievance_id: str | None = None
    extra_fields: dict[str, Any] = field(default_factory=dict)


def _new_conversation_id() -> str:
    return f"conv-{uuid.uuid4().hex[:12]}"


def _new_draft_id() -> str:
    return f"draft-{uuid.uuid4().hex[:12]}"


def _new_grievance_id() -> str:
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    return f"CIPHER-{date_part}-{uuid.uuid4().hex[:6].upper()}"


def _welcome_keyboard(lang: str) -> list[list[dict[str, str]]]:
    return [
        [{"text": t("btn_new", lang), "callback_data": "action:new"}],
        [{"text": t("btn_continue", lang), "callback_data": "action:continue"}],
        [
            {"text": t("btn_help", lang), "callback_data": "action:help"},
            {"text": t("btn_lang", lang), "callback_data": "action:language"},
        ],
    ]


def language_keyboard() -> list[list[dict[str, str]]]:
    rows: list[list[dict[str, str]]] = []
    row: list[dict[str, str]] = []
    for meta in LANGUAGES:
        row.append({"text": meta.native_label, "callback_data": f"lang:{meta.code}"})
        if len(row) == 3:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return rows


def _classification_keyboard(lang: str) -> list[list[dict[str, str]]]:
    return [[
        {"text": t("btn_clf_yes", lang), "callback_data": "clf:yes"},
        {"text": t("btn_clf_no", lang), "callback_data": "clf:no"},
        {"text": t("btn_clf_unsure", lang), "callback_data": "clf:unsure"},
    ]]


def _review_keyboard(lang: str) -> list[list[dict[str, str]]]:
    return [
        [{"text": t("btn_confirm", lang), "callback_data": "confirm:submit"}],
        [
            {"text": t("btn_edit", lang), "callback_data": "confirm:edit"},
            {"text": t("btn_start_again", lang), "callback_data": "confirm:restart"},
        ],
    ]


def _edit_complete_keyboard(lang: str) -> list[list[dict[str, str]]]:
    return [
        [{"text": t("btn_edit_another", lang), "callback_data": "confirm:edit"}],
        [{"text": t("btn_review_complete", lang), "callback_data": "edit:review"}],
        [{"text": t("btn_start_again", lang), "callback_data": "confirm:restart"}],
    ]


def _restart_confirm_keyboard(lang: str) -> list[list[dict[str, str]]]:
    return [[
        {"text": t("btn_restart_yes", lang), "callback_data": "restart:yes"},
        {"text": t("btn_restart_no", lang), "callback_data": "restart:no"},
    ]]


class ConversationManager:
    """Manages persistent multi-stage conversational grievance intake, editing, and restart."""

    def __init__(
        self,
        *,
        classifier: CrimeClassifier,
        question_engine: DynamicQuestionEngine,
        evidence_service: EvidenceService | None = None,
        ai_runtime: AIRuntimeManager | None = None,
        orchestrator: MasterOrchestrator | None = None,
        notification_dispatcher: DownstreamNotificationDispatcher | None = None,
    ) -> None:
        self._classifier = classifier
        self._question_engine = question_engine
        self._evidence_service = evidence_service
        self._ai_runtime = ai_runtime
        self._orchestrator = orchestrator
        self._notifier = notification_dispatcher

    async def get_or_create_active(
        self,
        session: AsyncSession,
        *,
        channel: str,
        external_user_id: str | None,
        external_chat_id: str,
    ) -> ConversationRecord:
        stmt = (
            select(ConversationRecord)
            .where(
                ConversationRecord.channel == channel,
                ConversationRecord.external_chat_id == external_chat_id,
                ConversationRecord.state.notin_(["registered", "SUBMITTED"]),
            )
            .order_by(ConversationRecord.updated_at.desc())
            .limit(1)
        )
        conv = (await session.execute(stmt)).scalar_one_or_none()
        if conv is None:
            conv = ConversationRecord(
                conversation_id=_new_conversation_id(),
                draft_id=_new_draft_id(),
                channel=channel,
                external_user_id=external_user_id,
                external_chat_id=external_chat_id,
                preferred_language="English",
                preferred_language_code="en",
                state="welcome",
                state_version=1,
                draft_status="ACTIVE",
                collected_fields_json="{}",
                field_provenance_json="{}",
                change_history_json="[]",
            )
            session.add(conv)
            await session.flush()
        elif not conv.draft_id:
            conv.draft_id = _new_draft_id()
            await session.flush()
        return conv

    def _load_json_dict(self, raw: str | None) -> dict[str, Any]:
        if not raw:
            return {}
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else {}
        except ValueError:
            return {}

    def _load_json_list(self, raw: str | None) -> list[dict[str, Any]]:
        if not raw:
            return []
        try:
            data = json.loads(raw)
            return data if isinstance(data, list) else []
        except ValueError:
            return []

    def _record_change(
        self,
        conv: ConversationRecord,
        *,
        field_key: str,
        old_value: Any,
        new_value: Any,
        provenance: str,
    ) -> None:
        history = self._load_json_list(conv.change_history_json)
        history.append(
            {
                "field": field_key,
                "old_value": old_value,
                "new_value": new_value,
                "provenance": provenance,
                "changed_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        conv.change_history_json = json.dumps(history, ensure_ascii=False)

    def _transition(self, conv: ConversationRecord, new_state: str) -> None:
        conv.state = new_state
        conv.state_version = (conv.state_version or 1) + 1

    async def _sync_grievance_draft(
        self,
        session: AsyncSession,
        conv: ConversationRecord,
        *,
        update_id: int | None = None,
        processing_status: str = "DRAFTING",
        confirmation_status: str = "PENDING",
    ) -> GrievanceDraftRecord:
        """Create or update the single active GrievanceDraftRecord for this conversation."""
        collected = self._load_json_dict(conv.collected_fields_json)
        clf_data = self._load_json_dict(conv.provisional_classification_json)
        prov = self._load_json_dict(conv.field_provenance_json)

        ev_rows = (
            await session.execute(
                select(EvidenceRecord).where(
                    EvidenceRecord.draft_id == conv.draft_id,
                    EvidenceRecord.processing_status == "stored",
                )
            )
        ).scalars().all()
        ev_refs = [
            {
                "evidence_id": e.evidence_id,
                "original_filename": e.original_filename,
                "evidence_type": e.evidence_type,
                "storage_object_key": e.storage_object_key,
                "processing_status": e.processing_status,
            }
            for e in ev_rows
        ]

        missing_fields: list[str] = []
        if not conv.citizen_name:
            missing_fields.append("citizen_name")
        if not conv.citizen_email:
            missing_fields.append("citizen_email")
        if not collected.get("incident_datetime"):
            missing_fields.append("incident_datetime")
        if not collected.get("incident_location"):
            missing_fields.append("incident_location")

        structured_payload = {
            "citizen": {
                "name": conv.citizen_name,
                "email": conv.citizen_email,
                "email_verification_status": conv.email_verification_status,
                "preferred_language": conv.preferred_language,
                "telegram_user_id": conv.external_user_id,
                "telegram_chat_id": conv.external_chat_id,
            },
            "incident": {
                "incident_title": collected.get("incident_title"),
                "incident_summary": collected.get("incident_summary") or conv.compact_summary,
                "original_description": collected.get("incident_description"),
                "normalized_description": collected.get("normalized_description"),
                "input_language": conv.detected_input_language,
                "incident_date": collected.get("incident_date"),
                "incident_time": collected.get("incident_time"),
                "incident_datetime": collected.get("incident_datetime"),
                "incident_location": collected.get("incident_location"),
                "platform_or_service": collected.get("payment_platform") or collected.get("platform_name"),
                "financial_loss_amount": collected.get("financial_loss_amount"),
                "involved_parties": collected.get("involved_parties"),
                "impact_and_harm": collected.get("impact_and_harm"),
            },
            "classification": clf_data,
            "evidence": ev_refs,
            "completeness": {
                "missing_fields": missing_fields,
                "provenance": prov,
            },
            "workflow": {
                "conversation_id": conv.conversation_id,
                "draft_id": conv.draft_id,
                "source_channel": conv.channel,
                "state": conv.state,
            },
        }

        draft = await session.get(GrievanceDraftRecord, conv.draft_id) if conv.draft_id else None
        if draft is None:
            draft = GrievanceDraftRecord(
                draft_id=conv.draft_id or _new_draft_id(),
                conversation_id=conv.conversation_id,
                telegram_user_id=conv.external_user_id,
                telegram_chat_id=conv.external_chat_id,
                draft_version=1,
                original_complaint_text=collected.get("incident_description") or "",
                normalized_complaint_text=collected.get("normalized_description") or "",
                structured_grievance_json=json.dumps(structured_payload, ensure_ascii=False),
                provisional_classification_json=conv.provisional_classification_json,
                evidence_references_json=json.dumps(ev_refs),
                missing_fields_json=json.dumps(missing_fields),
                processing_status=processing_status,
                citizen_confirmation_status=confirmation_status,
                last_processed_update_id=update_id,
            )
            session.add(draft)
        else:
            draft.draft_version = (draft.draft_version or 1) + 1
            draft.original_complaint_text = collected.get("incident_description") or ""
            draft.normalized_complaint_text = collected.get("normalized_description") or ""
            draft.structured_grievance_json = json.dumps(structured_payload, ensure_ascii=False)
            draft.provisional_classification_json = conv.provisional_classification_json
            draft.evidence_references_json = json.dumps(ev_refs)
            draft.missing_fields_json = json.dumps(missing_fields)
            draft.processing_status = processing_status
            draft.citizen_confirmation_status = confirmation_status
            if update_id is not None:
                draft.last_processed_update_id = update_id

        await session.flush()
        return draft

    def _format_live_preview(
        self,
        conv: ConversationRecord,
        draft: GrievanceDraftRecord,
        lang_code: str,
    ) -> str:
        """Render a concise citizen-readable preview of the current structured draft."""
        collected = self._load_json_dict(conv.collected_fields_json)
        ev_refs = self._load_json_list(draft.evidence_references_json)
        lines = [t("preview_sofar", lang_code, version=draft.draft_version)]

        title = collected.get("incident_title") or collected.get("incident_summary") or conv.compact_summary
        if title:
            lines.append(f"- Incident: {title}")
        if collected.get("financial_loss_amount"):
            lines.append(f"- Reported loss: {collected['financial_loss_amount']}")
        if collected.get("incident_datetime"):
            lines.append(f"- Date/Time: {collected['incident_datetime']}")
        if collected.get("incident_location"):
            lines.append(f"- Location: {collected['incident_location']}")
        platform = collected.get("payment_platform") or collected.get("platform_name")
        if platform:
            lines.append(f"- Platform/Method: {platform}")
        if ev_refs:
            lines.append(f"- Evidence attached: {len(ev_refs)} file(s)")

        if len(lines) == 1:
            return ""
        return "\n".join(lines)

    async def _run_qwen_merge(
        self,
        conv: ConversationRecord,
        *,
        new_text: str,
        collected: dict[str, Any],
        prov: dict[str, str],
    ) -> None:
        """Run Qwen3 8B structured extraction and merge non-null fields into draft."""
        if self._ai_runtime is None:
            return
        try:
            ai_ext = await self._ai_runtime.extract_serialized(
                complaint_text=new_text,
                compact_summary=conv.compact_summary or "",
                response_language=conv.preferred_language,
            )
            dt_combined = ai_ext.incident_datetime
            if not dt_combined and (ai_ext.incident_date or ai_ext.incident_time):
                dt_combined = " ".join(x for x in (ai_ext.incident_date, ai_ext.incident_time) if x)

            ai_map = {
                "incident_title": ai_ext.incident_title,
                "incident_summary": ai_ext.incident_summary,
                "incident_date": ai_ext.incident_date,
                "incident_time": ai_ext.incident_time,
                "incident_datetime": dt_combined,
                "incident_location": ai_ext.incident_location or ai_ext.city_district_state,
                "financial_loss_amount": ai_ext.financial_loss_amount,
                "payment_platform": ai_ext.platform_or_service,
                "involved_parties": ai_ext.involved_parties,
                "impact_and_harm": ai_ext.impact_and_harm,
            }
            for k, v in ai_map.items():
                if v and not collected.get(k):
                    collected[k] = str(v)
                    prov[k] = "AI_INFERRED"
            if ai_ext.incident_summary:
                conv.compact_summary = ai_ext.incident_summary[:600]
        except (OllamaUnavailableError, InferenceQueueFullError):
            pass

    def _extract_initial_entities(
        self,
        normalized_text: str,
        collected: dict[str, str],
        provenance: dict[str, str],
    ) -> None:
        loc_match = re.search(
            r"\b(?:in|at|near)\s+([A-Za-z][A-Za-z0-9\s,.-]{1,40}?)(?:[.!?]|$)",
            normalized_text,
            flags=re.IGNORECASE,
        )
        if loc_match and "incident_location" not in collected:
            collected["incident_location"] = loc_match.group(1).strip(" ,.-")
            provenance["incident_location"] = "AI_INFERRED"

        amt_match = re.search(
            r"(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d{1,2})?)",
            normalized_text,
            flags=re.IGNORECASE,
        )
        if amt_match and "financial_loss_amount" not in collected:
            collected["financial_loss_amount"] = amt_match.group(0).strip()
            provenance["financial_loss_amount"] = "AI_INFERRED"

    async def handle_command(
        self,
        session: AsyncSession,
        *,
        channel: str,
        external_user_id: str | None,
        external_chat_id: str,
        command: str,
        args: str | None = None,
    ) -> ConversationalTurnResult:
        conv = await self.get_or_create_active(
            session,
            channel=channel,
            external_user_id=external_user_id,
            external_chat_id=external_chat_id,
        )
        lang = conv.preferred_language_code or "en"

        if command == "/start":
            if conv.state in ("welcome", "registered", "SUBMITTED", "ABANDONED"):
                self._transition(conv, "welcome")
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=t("welcome", lang),
                inline_keyboard=_welcome_keyboard(lang),
                state=conv.state,
                selected_language=conv.preferred_language,
            )

        if command == "/language":
            if args:
                meta = resolve_language(args)
                conv.preferred_language = meta.english_name
                conv.preferred_language_code = meta.code
                await session.flush()
                return ConversationalTurnResult(
                    conversation_id=conv.conversation_id,
                    draft_id=conv.draft_id,
                    reply_text=t("language_updated", meta.code, lang_name=meta.native_label),
                    state=conv.state,
                    selected_language=meta.english_name,
                )
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=t("choose_language", lang),
                inline_keyboard=language_keyboard(),
                state=conv.state,
                selected_language=conv.preferred_language,
            )

        help_text = (
            f"{t('welcome', lang)}\n\n"
            "Commands:\n"
            "/start - Main menu\n"
            "/language - Choose preferred language (11 supported)\n"
            "/help - Assistance guide"
        )
        return ConversationalTurnResult(
            conversation_id=conv.conversation_id,
            draft_id=conv.draft_id,
            reply_text=help_text,
            inline_keyboard=_welcome_keyboard(lang),
            state=conv.state,
            selected_language=conv.preferred_language,
        )

    async def handle_callback(
        self,
        session: AsyncSession,
        *,
        channel: str,
        external_user_id: str | None,
        external_chat_id: str,
        callback_data: str,
    ) -> ConversationalTurnResult:
        conv = await self.get_or_create_active(
            session,
            channel=channel,
            external_user_id=external_user_id,
            external_chat_id=external_chat_id,
        )
        lang = conv.preferred_language_code or "en"

        # Guard: never allow editing or restarting an already-submitted draft
        if conv.grievance_id or conv.state in ("registered", "SUBMITTED"):
            return await self._register_grievance_idempotent(session, conv)

        if callback_data.startswith("lang:"):
            code = callback_data.split(":", 1)[1]
            meta = resolve_language(code)
            conv.preferred_language = meta.english_name
            conv.preferred_language_code = meta.code
            if conv.state in ("welcome", "language"):
                self._transition(conv, "identity_name")
                reply = f"{t('language_updated', meta.code, lang_name=meta.native_label)}\n\n{t('ask_name', meta.code)}"
            else:
                reply = t("language_updated", meta.code, lang_name=meta.native_label)
            await session.flush()
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=reply,
                state=conv.state,
                selected_language=meta.english_name,
            )

        if callback_data == "action:new":
            self._transition(conv, "language")
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=t("choose_language", lang),
                inline_keyboard=language_keyboard(),
                state=conv.state,
                selected_language=conv.preferred_language,
            )

        if callback_data == "action:continue":
            return await self._resume_prompt(session, conv)

        if callback_data == "action:language":
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=t("choose_language", lang),
                inline_keyboard=language_keyboard(),
                state=conv.state,
                selected_language=conv.preferred_language,
            )

        if callback_data == "action:help":
            return await self.handle_command(
                session,
                channel=channel,
                external_user_id=external_user_id,
                external_chat_id=external_chat_id,
                command="/help",
            )

        if callback_data.startswith("clf:"):
            choice = callback_data.split(":", 1)[1]
            clf_data = self._load_json_dict(conv.provisional_classification_json)
            clf_data["citizen_feedback"] = choice
            if choice in ("no", "unsure"):
                clf_data["human_review_required"] = True
            conv.provisional_classification_json = json.dumps(clf_data)
            self._transition(conv, "COLLECTING_INFORMATION")
            await session.flush()
            return await self._ask_next_question_or_evidence(session, conv)

        if callback_data == "skip:unknown":
            collected = self._load_json_dict(conv.collected_fields_json)
            if conv.current_question_key:
                collected[f"_skipped_{conv.current_question_key}"] = "1"
                conv.collected_fields_json = json.dumps(collected)
                conv.current_question_key = None
                await session.flush()
            return await self._ask_next_question_or_evidence(session, conv)

        if callback_data in ("evidence:done", "edit:review"):
            return await self._build_readback(session, conv)

        if callback_data == "confirm:submit":
            if conv.state not in ("DRAFT_READY", "CONFIRMATION_PENDING", "review_readback"):
                # Check if this chat already submitted a grievance (repeated button click)
                last_sub = (
                    await session.execute(
                        select(ConversationRecord)
                        .where(
                            ConversationRecord.channel == channel,
                            ConversationRecord.external_chat_id == external_chat_id,
                            ConversationRecord.state.in_(["registered", "SUBMITTED"]),
                        )
                        .order_by(ConversationRecord.updated_at.desc())
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if last_sub is not None and last_sub.grievance_id:
                    return await self._register_grievance_idempotent(session, last_sub)
                return await self._resume_prompt(session, conv)
            return await self._register_grievance_idempotent(session, conv)

        if callback_data == "confirm:edit":
            return await self._show_edit_field_selection(session, conv)

        if callback_data.startswith("editfield:"):
            field_key = callback_data.split(":", 1)[1]
            return await self._start_editing_field(session, conv, field_key)

        if callback_data in ("confirm:restart", "confirm:cancel"):
            self._transition(conv, "RESTART_CONFIRMATION")
            await session.flush()
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=t("restart_confirm_prompt", lang),
                inline_keyboard=_restart_confirm_keyboard(lang),
                state=conv.state,
                selected_language=conv.preferred_language,
            )

        if callback_data == "restart:yes":
            return await self._execute_restart(session, conv)

        if callback_data == "restart:no":
            return await self._build_readback(session, conv)

        if callback_data == "confirm:evidence":
            return await self._start_editing_field(session, conv, "evidence")

        return await self._resume_prompt(session, conv)

    async def handle_text_or_transcript(
        self,
        session: AsyncSession,
        *,
        channel: str,
        external_user_id: str | None,
        external_chat_id: str,
        raw_text: str,
        provenance_source: str = "CITIZEN_PROVIDED",
        update_id: int | None = None,
    ) -> ConversationalTurnResult:
        conv = await self.get_or_create_active(
            session,
            channel=channel,
            external_user_id=external_user_id,
            external_chat_id=external_chat_id,
        )
        lang = conv.preferred_language_code or "en"
        safe_text = sanitize_untrusted_text(raw_text)
        detected_lang = detect_language(safe_text, preferred_language=conv.preferred_language)
        normalized = normalize_text(safe_text, detected_lang)
        conv.detected_input_language = detected_lang

        if conv.grievance_id or conv.state in ("registered", "SUBMITTED"):
            return await self._register_grievance_idempotent(session, conv)

        if conv.state == "EDITING_FIELD" and conv.editing_field_key:
            return await self._apply_field_edit(
                session,
                conv,
                safe_text=safe_text,
                normalized_text=normalized,
                detected_lang=detected_lang,
                provenance_source=provenance_source,
            )

        if conv.state == "EDIT_FIELD_SELECTION":
            return await self._show_edit_field_selection(session, conv)

        if conv.state == "EDITING_COMPLETE":
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=t("edit_updated_next", lang),
                inline_keyboard=_edit_complete_keyboard(lang),
                state=conv.state,
                detected_language=detected_lang,
                selected_language=conv.preferred_language,
                normalized_text=normalized,
            )

        if conv.state == "RESTART_CONFIRMATION":
            lowered = safe_text.lower().strip()
            if lowered in _CONFIRM_WORDS:
                return await self._execute_restart(session, conv)
            if lowered in _CANCEL_WORDS:
                return await self._build_readback(session, conv)
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=t("restart_confirm_prompt", lang),
                inline_keyboard=_restart_confirm_keyboard(lang),
                state=conv.state,
                detected_language=detected_lang,
                selected_language=conv.preferred_language,
                normalized_text=normalized,
            )

        if conv.state in ("welcome", "language"):
            if len(safe_text) >= 15 and safe_text.lower() not in {"hi", "hello", "hey", "namaste", "start"}:
                collected = self._load_json_dict(conv.collected_fields_json)
                prov = self._load_json_dict(conv.field_provenance_json)
                collected["incident_description"] = safe_text
                collected["normalized_description"] = normalized
                prov["incident_description"] = provenance_source
                self._extract_initial_entities(normalized, collected, prov)
                await self._run_qwen_merge(conv, new_text=normalized, collected=collected, prov=prov)
                clf_result = self._classifier.classify(normalized, detected_language=detected_lang)
                conv.collected_fields_json = json.dumps(collected, ensure_ascii=False)
                conv.field_provenance_json = json.dumps(prov)
                conv.provisional_classification_json = clf_result.model_dump_json()
                self._transition(conv, "identity_name")
                draft = await self._sync_grievance_draft(session, conv, update_id=update_id)
                preview = self._format_live_preview(conv, draft, lang)
                reply = f"{preview}\n\n{t('ask_name', lang)}" if preview else t("ask_name", lang)
                return ConversationalTurnResult(
                    conversation_id=conv.conversation_id,
                    draft_id=conv.draft_id,
                    reply_text=reply,
                    state=conv.state,
                    detected_language=detected_lang,
                    selected_language=conv.preferred_language,
                    normalized_text=normalized,
                )
            self._transition(conv, "identity_name")
            await session.flush()
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=t("ask_name", lang),
                state=conv.state,
                detected_language=detected_lang,
                selected_language=conv.preferred_language,
                normalized_text=normalized,
            )

        if conv.state == "identity_name":
            from app.intake.mandatory_identity import validate_full_name

            ok_name, norm_name, _code, _err = validate_full_name(safe_text)
            if not ok_name or not norm_name:
                return ConversationalTurnResult(
                    conversation_id=conv.conversation_id,
                    draft_id=conv.draft_id,
                    reply_text=t("invalid_name", lang),
                    state=conv.state,
                    detected_language=detected_lang,
                    selected_language=conv.preferred_language,
                    normalized_text=normalized,
                )
            conv.citizen_name = norm_name[:200]
            prov = self._load_json_dict(conv.field_provenance_json)
            prov["citizen_name"] = provenance_source
            conv.field_provenance_json = json.dumps(prov)
            self._transition(conv, "identity_phone")
            await session.flush()
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=(
                    "Please enter your mobile number with country code (for example, +919876543210). "
                    "This is required so CIPHER can register your grievance and send updates."
                ),
                state=conv.state,
                detected_language=detected_lang,
                selected_language=conv.preferred_language,
                normalized_text=normalized,
            )

        if conv.state == "identity_phone":
            from app.intake.mandatory_identity import validate_mobile_number

            ok_mob, norm_mob, _code, mob_err = validate_mobile_number(safe_text)
            if not ok_mob or not norm_mob:
                return ConversationalTurnResult(
                    conversation_id=conv.conversation_id,
                    draft_id=conv.draft_id,
                    reply_text=mob_err or "Please enter a valid mobile number (7–15 digits, optional + country code).",
                    state=conv.state,
                    detected_language=detected_lang,
                    selected_language=conv.preferred_language,
                    normalized_text=normalized,
                )
            collected = self._load_json_dict(conv.collected_fields_json)
            collected["mobile_number"] = norm_mob
            collected["mobile_number_raw"] = safe_text.strip()
            conv.collected_fields_json = json.dumps(collected, ensure_ascii=False)
            prov = self._load_json_dict(conv.field_provenance_json)
            prov["mobile_number"] = provenance_source
            conv.field_provenance_json = json.dumps(prov)
            self._transition(conv, "identity_email")
            await session.flush()
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=t("ask_email", lang, name=conv.citizen_name),
                state=conv.state,
                detected_language=detected_lang,
                selected_language=conv.preferred_language,
                normalized_text=normalized,
            )

        if conv.state == "identity_email":
            from app.intake.mandatory_identity import validate_email_address

            ok_em, norm_em, _code, _err = validate_email_address(safe_text)
            if not ok_em or not norm_em:
                return ConversationalTurnResult(
                    conversation_id=conv.conversation_id,
                    draft_id=conv.draft_id,
                    reply_text=t("invalid_email", lang),
                    state=conv.state,
                    detected_language=detected_lang,
                    selected_language=conv.preferred_language,
                    normalized_text=normalized,
                )
            conv.citizen_email = norm_em
            conv.email_verification_status = "UNVERIFIED"
            prov = self._load_json_dict(conv.field_provenance_json)
            prov["citizen_email"] = provenance_source
            conv.field_provenance_json = json.dumps(prov)
            self._transition(conv, "incident_description")
            await session.flush()
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=t("ask_incident", lang),
                state=conv.state,
                detected_language=detected_lang,
                selected_language=conv.preferred_language,
                normalized_text=normalized,
            )

        if conv.state == "incident_description":
            collected = self._load_json_dict(conv.collected_fields_json)
            prov = self._load_json_dict(conv.field_provenance_json)

            prev_desc = collected.get("incident_description", "")
            collected["incident_description"] = (
                f"{prev_desc}\n{safe_text}".strip() if prev_desc else safe_text
            )
            collected["normalized_description"] = (
                f"{collected.get('normalized_description', '')}\n{normalized}".strip()
                if collected.get("normalized_description")
                else normalized
            )
            prov["incident_description"] = provenance_source
            self._extract_initial_entities(normalized, collected, prov)
            await self._run_qwen_merge(
                conv,
                new_text=collected["normalized_description"],
                collected=collected,
                prov=prov,
            )

            clf_result = self._classifier.classify(
                collected["normalized_description"],
                detected_language=detected_lang,
            )
            conv.collected_fields_json = json.dumps(collected, ensure_ascii=False)
            conv.field_provenance_json = json.dumps(prov)
            conv.provisional_classification_json = clf_result.model_dump_json()
            draft = await self._sync_grievance_draft(session, conv, update_id=update_id)
            preview = self._format_live_preview(conv, draft, lang)

            if clf_result.status == "RESTRICTED_REVIEW":
                self._transition(conv, "COLLECTING_INFORMATION")
                await session.flush()
                next_turn = await self._ask_next_question_or_evidence(session, conv)
                prefix = f"{preview}\n\n" if preview else ""
                next_turn.reply_text = f"{prefix}{t('restricted_notice', lang)}\n\n{next_turn.reply_text}"
                return next_turn

            if clf_result.status == "PREDICTED" and clf_result.group_id:
                self._transition(conv, "CLASSIFICATION_REVIEW")
                await session.flush()
                prefix = f"{preview}\n\n" if preview else ""
                return ConversationalTurnResult(
                    conversation_id=conv.conversation_id,
                    draft_id=conv.draft_id,
                    reply_text=f"{prefix}{t('classification_prompt', lang, summary=clf_result.display_label)}",
                    inline_keyboard=_classification_keyboard(lang),
                    state=conv.state,
                    detected_language=detected_lang,
                    selected_language=conv.preferred_language,
                    normalized_text=normalized,
                )

            self._transition(conv, "COLLECTING_INFORMATION")
            await session.flush()
            next_turn = await self._ask_next_question_or_evidence(session, conv)
            prefix = f"{preview}\n\n" if preview else ""
            next_turn.reply_text = f"{prefix}{t('classification_uncertain', lang)}\n\n{next_turn.reply_text}"
            return next_turn

        if conv.state in ("COLLECTING_INFORMATION", "dynamic_questions"):
            collected = self._load_json_dict(conv.collected_fields_json)
            prov = self._load_json_dict(conv.field_provenance_json)
            if conv.current_question_key:
                if safe_text.lower() in _SKIP_WORDS:
                    collected[f"_skipped_{conv.current_question_key}"] = "1"
                else:
                    collected[conv.current_question_key] = safe_text
                    prov[conv.current_question_key] = provenance_source
                conv.collected_fields_json = json.dumps(collected, ensure_ascii=False)
                conv.field_provenance_json = json.dumps(prov)
                conv.current_question_key = None
            await self._run_qwen_merge(conv, new_text=normalized, collected=collected, prov=prov)
            conv.collected_fields_json = json.dumps(collected, ensure_ascii=False)
            conv.field_provenance_json = json.dumps(prov)
            draft = await self._sync_grievance_draft(session, conv, update_id=update_id)
            preview = self._format_live_preview(conv, draft, lang)
            next_turn = await self._ask_next_question_or_evidence(session, conv)
            if preview:
                next_turn.reply_text = f"{preview}\n\n{next_turn.reply_text}"
            return next_turn

        if conv.state in ("COLLECTING_EVIDENCE", "evidence_prompt"):
            return await self._build_readback(session, conv)

        if conv.state in ("DRAFT_READY", "CONFIRMATION_PENDING", "review_readback"):
            lowered = safe_text.lower().strip()
            if lowered in _CONFIRM_WORDS:
                return await self._register_grievance_idempotent(session, conv)
            if lowered in _CANCEL_WORDS:
                self._transition(conv, "RESTART_CONFIRMATION")
                await session.flush()
                return ConversationalTurnResult(
                    conversation_id=conv.conversation_id,
                    draft_id=conv.draft_id,
                    reply_text=t("restart_confirm_prompt", lang),
                    inline_keyboard=_restart_confirm_keyboard(lang),
                    state=conv.state,
                    detected_language=detected_lang,
                    selected_language=conv.preferred_language,
                    normalized_text=normalized,
                )
            return await self._build_readback(session, conv)

        return await self._resume_prompt(session, conv)

    async def _show_edit_field_selection(
        self,
        session: AsyncSession,
        conv: ConversationRecord,
    ) -> ConversationalTurnResult:
        lang = conv.preferred_language_code or "en"
        collected = self._load_json_dict(conv.collected_fields_json)
        self._transition(conv, "EDIT_FIELD_SELECTION")
        conv.editing_field_key = None
        await session.flush()

        buttons: list[list[dict[str, str]]] = []
        if conv.citizen_name:
            buttons.append([{"text": t("field_label_citizen_name", lang), "callback_data": "editfield:citizen_name"}])
        if conv.citizen_email:
            buttons.append([{"text": t("field_label_citizen_email", lang), "callback_data": "editfield:citizen_email"}])
        if collected.get("incident_description"):
            buttons.append([{"text": t("field_label_incident_description", lang), "callback_data": "editfield:incident_description"}])
        if "incident_datetime" in collected:
            buttons.append([{"text": t("field_label_incident_datetime", lang), "callback_data": "editfield:incident_datetime"}])
        if "incident_location" in collected:
            buttons.append([{"text": t("field_label_incident_location", lang), "callback_data": "editfield:incident_location"}])
        if conv.provisional_classification_json:
            buttons.append([{"text": t("field_label_classification", lang), "callback_data": "editfield:classification"}])
        if "financial_loss_amount" in collected:
            buttons.append([{"text": t("field_label_financial_loss_amount", lang), "callback_data": "editfield:financial_loss_amount"}])

        # Include any other category-specific collected fields dynamically
        standard_keys = {
            "incident_description",
            "normalized_description",
            "incident_datetime",
            "incident_location",
            "financial_loss_amount",
        }
        for key in collected:
            if key.startswith("_skipped_") or key in standard_keys:
                continue
            label = key.replace("_", " ").title()
            buttons.append([{"text": label, "callback_data": f"editfield:{key}"}])

        buttons.append([{"text": t("field_label_evidence", lang), "callback_data": "editfield:evidence"}])
        buttons.append([{"text": t("btn_back_summary", lang), "callback_data": "edit:review"}])

        return ConversationalTurnResult(
            conversation_id=conv.conversation_id,
            draft_id=conv.draft_id,
            reply_text=t("edit_which_field", lang),
            inline_keyboard=buttons,
            state=conv.state,
            selected_language=conv.preferred_language,
        )

    async def _start_editing_field(
        self,
        session: AsyncSession,
        conv: ConversationRecord,
        field_key: str,
    ) -> ConversationalTurnResult:
        lang = conv.preferred_language_code or "en"
        self._transition(conv, "EDITING_FIELD")
        conv.editing_field_key = field_key
        await session.flush()

        prompt_key = f"edit_prompt_{field_key}"
        known_prompt_keys = {
            "edit_prompt_citizen_name",
            "edit_prompt_citizen_email",
            "edit_prompt_incident_datetime",
            "edit_prompt_incident_location",
            "edit_prompt_incident_description",
            "edit_prompt_classification",
            "edit_prompt_evidence",
        }
        if prompt_key in known_prompt_keys:
            prompt = t(prompt_key, lang)
        else:
            label = t(f"field_label_{field_key}", lang)
            if label == f"field_label_{field_key}":
                label = field_key.replace("_", " ").title()
            prompt = t("edit_prompt_generic", lang, field_label=label)

        kb = [[{"text": t("btn_back_summary", lang), "callback_data": "edit:review"}]]
        return ConversationalTurnResult(
            conversation_id=conv.conversation_id,
            draft_id=conv.draft_id,
            reply_text=prompt,
            inline_keyboard=kb,
            state=conv.state,
            selected_language=conv.preferred_language,
        )

    async def _apply_field_edit(
        self,
        session: AsyncSession,
        conv: ConversationRecord,
        *,
        safe_text: str,
        normalized_text: str,
        detected_lang: str,
        provenance_source: str,
    ) -> ConversationalTurnResult:
        lang = conv.preferred_language_code or "en"
        field_key = conv.editing_field_key or ""
        collected = self._load_json_dict(conv.collected_fields_json)
        prov = self._load_json_dict(conv.field_provenance_json)

        if field_key == "citizen_name":
            if len(safe_text) < 2 or "@" in safe_text:
                return ConversationalTurnResult(
                    conversation_id=conv.conversation_id,
                    draft_id=conv.draft_id,
                    reply_text=t("invalid_name", lang),
                    state="EDITING_FIELD",
                    detected_language=detected_lang,
                    selected_language=conv.preferred_language,
                    normalized_text=normalized_text,
                )
            old_val = conv.citizen_name
            conv.citizen_name = safe_text[:200]
            prov["citizen_name"] = provenance_source
            self._record_change(conv, field_key=field_key, old_value=old_val, new_value=conv.citizen_name, provenance=provenance_source)

        elif field_key == "citizen_email":
            if not _EMAIL_RE.match(safe_text.strip()):
                return ConversationalTurnResult(
                    conversation_id=conv.conversation_id,
                    draft_id=conv.draft_id,
                    reply_text=t("invalid_email", lang),
                    state="EDITING_FIELD",
                    detected_language=detected_lang,
                    selected_language=conv.preferred_language,
                    normalized_text=normalized_text,
                )
            old_val = conv.citizen_email
            conv.citizen_email = safe_text.strip()
            conv.email_verification_status = "UNVERIFIED"
            prov["citizen_email"] = provenance_source
            self._record_change(conv, field_key=field_key, old_value=old_val, new_value=conv.citizen_email, provenance=provenance_source)

        elif field_key == "incident_description":
            old_val = collected.get("incident_description")
            collected["incident_description"] = safe_text
            collected["normalized_description"] = normalized_text
            prov["incident_description"] = provenance_source
            clf_result = self._classifier.classify(normalized_text, detected_language=detected_lang)
            conv.provisional_classification_json = clf_result.model_dump_json()
            self._record_change(conv, field_key=field_key, old_value=old_val, new_value=safe_text, provenance=provenance_source)

        elif field_key == "classification":
            old_clf = self._load_json_dict(conv.provisional_classification_json)
            if safe_text.lower().strip() == "re-evaluate":
                desc = collected.get("normalized_description") or collected.get("incident_description") or ""
                clf_result = self._classifier.classify(desc, detected_language=detected_lang)
                conv.provisional_classification_json = clf_result.model_dump_json()
            else:
                # Record citizen's category note without inventing subgroups; route to human review
                updated_clf = dict(old_clf)
                updated_clf["citizen_suggested_category"] = safe_text
                updated_clf["status"] = "UNCERTAIN"
                updated_clf["subgroup_id"] = None
                updated_clf["human_review_required"] = True
                conv.provisional_classification_json = json.dumps(updated_clf, ensure_ascii=False)
            self._record_change(conv, field_key="classification", old_value=old_clf.get("display_label"), new_value=safe_text, provenance=provenance_source)

        elif field_key == "evidence":
            lowered = safe_text.lower().strip()
            if lowered.startswith("remove "):
                target_name = safe_text[7:].strip()
                ev_stmt = select(EvidenceRecord).where(
                    EvidenceRecord.draft_id == conv.draft_id,
                    EvidenceRecord.original_filename == target_name,
                    EvidenceRecord.processing_status == "stored",
                )
                ev_row = (await session.execute(ev_stmt)).scalar_one_or_none()
                if ev_row is not None:
                    ev_row.draft_id = None
                    ev_row.processing_status = "detached_by_citizen"
                    ev_row.retention_metadata = "DETACHED_PRESERVED_FOR_AUDIT"
                    self._record_change(conv, field_key="evidence", old_value=target_name, new_value="detached", provenance=provenance_source)
            else:
                self._record_change(conv, field_key="evidence_note", old_value=None, new_value=safe_text, provenance=provenance_source)

        else:
            old_val = collected.get(field_key)
            collected[field_key] = safe_text
            collected.pop(f"_skipped_{field_key}", None)
            prov[field_key] = provenance_source
            self._record_change(conv, field_key=field_key, old_value=old_val, new_value=safe_text, provenance=provenance_source)

        conv.collected_fields_json = json.dumps(collected, ensure_ascii=False)
        conv.field_provenance_json = json.dumps(prov)
        conv.editing_field_key = None
        self._transition(conv, "EDITING_COMPLETE")
        await self._sync_grievance_draft(session, conv)
        await session.flush()

        await record_audit_event(
            session,
            event_type="draft_field_edited",
            conversation_id=conv.conversation_id,
            actor_ref=conv.external_user_id,
            details={"draft_id": conv.draft_id, "field": field_key, "provenance": provenance_source},
        )

        return ConversationalTurnResult(
            conversation_id=conv.conversation_id,
            draft_id=conv.draft_id,
            reply_text=t("edit_updated_next", lang),
            inline_keyboard=_edit_complete_keyboard(lang),
            state=conv.state,
            detected_language=detected_lang,
            selected_language=conv.preferred_language,
            normalized_text=normalized_text,
        )

    async def mark_evidence_edit_complete(
        self,
        session: AsyncSession,
        conv: ConversationRecord,
        *,
        filename: str,
    ) -> ConversationalTurnResult:
        """Called when a citizen uploads an attachment while in EDITING_FIELD(evidence)."""
        lang = conv.preferred_language_code or "en"
        self._record_change(
            conv,
            field_key="evidence",
            old_value=None,
            new_value=filename,
            provenance="CITIZEN_PROVIDED",
        )
        conv.editing_field_key = None
        self._transition(conv, "EDITING_COMPLETE")
        await self._sync_grievance_draft(session, conv)
        await session.flush()
        return ConversationalTurnResult(
            conversation_id=conv.conversation_id,
            draft_id=conv.draft_id,
            reply_text=t("edit_updated_next", lang),
            inline_keyboard=_edit_complete_keyboard(lang),
            state=conv.state,
            selected_language=conv.preferred_language,
        )

    async def _execute_restart(
        self,
        session: AsyncSession,
        conv: ConversationRecord,
    ) -> ConversationalTurnResult:
        lang = conv.preferred_language_code or "en"
        old_draft_id = conv.draft_id

        # Preserve uploaded evidence records & mark old GrievanceDraftRecord ABANDONED
        if old_draft_id:
            await session.execute(
                update(EvidenceRecord)
                .where(EvidenceRecord.draft_id == old_draft_id)
                .values(retention_metadata="ABANDONED_DRAFT_RETENTION")
            )
            old_draft = await session.get(GrievanceDraftRecord, old_draft_id)
            if old_draft is not None:
                old_draft.processing_status = "ABANDONED"
                old_draft.citizen_confirmation_status = "CANCELLED"

        await record_audit_event(
            session,
            event_type="draft_abandoned",
            conversation_id=conv.conversation_id,
            actor_ref=conv.external_user_id,
            details={
                "abandoned_draft_id": old_draft_id,
                "change_history": self._load_json_list(conv.change_history_json),
            },
        )

        # Reset active draft while preserving conversation_id & preferred_language
        conv.draft_id = _new_draft_id()
        conv.draft_status = "ACTIVE"
        conv.citizen_name = None
        conv.citizen_email = None
        conv.email_verification_status = "UNVERIFIED"
        conv.current_question_key = None
        conv.editing_field_key = None
        conv.collected_fields_json = "{}"
        conv.missing_fields_json = None
        conv.field_provenance_json = "{}"
        conv.change_history_json = "[]"
        conv.provisional_classification_json = None
        self._transition(conv, "welcome")
        await session.flush()

        return ConversationalTurnResult(
            conversation_id=conv.conversation_id,
            draft_id=conv.draft_id,
            reply_text=t("welcome", lang),
            inline_keyboard=_welcome_keyboard(lang),
            state=conv.state,
            selected_language=conv.preferred_language,
        )

    async def _ask_next_question_or_evidence(
        self,
        session: AsyncSession,
        conv: ConversationRecord,
    ) -> ConversationalTurnResult:
        lang = conv.preferred_language_code or "en"
        collected = self._load_json_dict(conv.collected_fields_json)
        clf_data = self._load_json_dict(conv.provisional_classification_json)
        group_id = clf_data.get("group_id")
        restricted = clf_data.get("status") == "RESTRICTED_REVIEW"

        skipped = {
            k.replace("_skipped_", "", 1)
            for k in collected
            if k.startswith("_skipped_")
        }
        q_spec = self._question_engine.next_question(
            group_id=group_id,
            collected_fields=collected,
            skipped_fields=skipped,
            restricted=restricted,
        )
        if q_spec is not None:
            self._transition(conv, "COLLECTING_INFORMATION")
            conv.current_question_key = q_spec.field_key
            await session.flush()
            kb = None if q_spec.required else [[{"text": t("btn_skip", lang), "callback_data": "skip:unknown"}]]
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=q_spec.prompt_for(lang),
                inline_keyboard=kb,
                state=conv.state,
                selected_language=conv.preferred_language,
            )

        self._transition(conv, "COLLECTING_EVIDENCE")
        conv.current_question_key = None
        await session.flush()
        return ConversationalTurnResult(
            conversation_id=conv.conversation_id,
            draft_id=conv.draft_id,
            reply_text=t("evidence_prompt", lang),
            inline_keyboard=[[{"text": t("btn_review", lang), "callback_data": "evidence:done"}]],
            state=conv.state,
            selected_language=conv.preferred_language,
        )

    async def _build_readback(
        self,
        session: AsyncSession,
        conv: ConversationRecord,
    ) -> ConversationalTurnResult:
        lang = conv.preferred_language_code or "en"
        collected = self._load_json_dict(conv.collected_fields_json)
        clf_data = self._load_json_dict(conv.provisional_classification_json)

        ev_stmt = select(EvidenceRecord).where(
            EvidenceRecord.draft_id == conv.draft_id,
            EvidenceRecord.processing_status == "stored",
        )
        ev_rows = (await session.execute(ev_stmt)).scalars().all()
        ev_summary = ", ".join(e.original_filename for e in ev_rows) if ev_rows else "None"

        self._transition(conv, "DRAFT_READY")
        conv.editing_field_key = None
        await self._sync_grievance_draft(session, conv, processing_status="READY_FOR_REVIEW")
        await session.flush()

        extra_details = []
        skip_display = {
            "incident_description",
            "normalized_description",
            "incident_datetime",
            "incident_location",
            "financial_loss_amount",
        }
        for k, v in collected.items():
            if k.startswith("_skipped_") or k in skip_display:
                continue
            extra_details.append(f"  - {k.replace('_', ' ').title()}: {v}")
        details_block = ("\n" + "\n".join(extra_details)) if extra_details else ""

        readback = (
            f"{t('readback_header', lang)}\n\n"
            f"- Name: {conv.citizen_name or 'Not provided'}\n"
            f"- Email: {conv.citizen_email or 'Not provided'} ({conv.email_verification_status})\n"
            f"- Language: {conv.preferred_language}\n"
            f"- Incident: {collected.get('incident_description', 'Not provided')}\n"
            f"- Date/Time: {collected.get('incident_datetime', 'Not specified')}\n"
            f"- Location: {collected.get('incident_location', 'Not specified')}\n"
            f"- Impact / Loss: {collected.get('financial_loss_amount', 'Not specified')}\n"
            f"- Proposed Category: {clf_data.get('display_label', 'Pending Human Review')} "
            f"[{clf_data.get('status', 'UNCERTAIN')}]"
            f"{details_block}\n"
            f"- Supporting Evidence: {ev_summary}"
        )
        return ConversationalTurnResult(
            conversation_id=conv.conversation_id,
            draft_id=conv.draft_id,
            reply_text=readback,
            inline_keyboard=_review_keyboard(lang),
            state=conv.state,
            selected_language=conv.preferred_language,
        )

    async def _register_grievance_idempotent(
        self,
        session: AsyncSession,
        conv: ConversationRecord,
    ) -> ConversationalTurnResult:
        lang = conv.preferred_language_code or "en"
        if conv.grievance_id:
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=t(
                    "registered_ack",
                    lang,
                    grievance_id=conv.grievance_id,
                    conversation_id=conv.conversation_id,
                    category="Registered",
                    evidence_count=0,
                ),
                state="SUBMITTED",
                selected_language=conv.preferred_language,
                grievance_id=conv.grievance_id,
            )

        collected = self._load_json_dict(conv.collected_fields_json)
        clf_data = self._load_json_dict(conv.provisional_classification_json)

        # Shared mandatory identity enforcement at registration boundary
        from app.intake.mandatory_identity import evaluate_mandatory_identity

        id_res = evaluate_mandatory_identity(
            full_name=conv.citizen_name,
            mobile_number=collected.get("mobile_number") or collected.get("phone_number"),
            email=conv.citizen_email,
            email_verified=(conv.email_verification_status == "VERIFIED"),
        )
        if not id_res.is_complete:
            missing_list = ", ".join(id_res.missing_fields + list(id_res.invalid_fields.keys()))
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=(
                    f"Cannot register grievance yet. Mandatory contact details missing or invalid: {missing_list}."
                ),
                state=conv.state,
                selected_language=conv.preferred_language,
                grievance_id=None,
            )

        grievance_id = _new_grievance_id()

        restricted = clf_data.get("status") == "RESTRICTED_REVIEW"
        evidence_ids: list[str] = []
        if self._evidence_service and conv.draft_id:
            evidence_ids = await self._evidence_service.link_draft_evidence_to_grievance(
                session,
                draft_id=conv.draft_id,
                grievance_id=grievance_id,
                restricted=restricted,
            )

        grievance = GrievanceRecord(
            grievance_id=grievance_id,
            draft_id=conv.draft_id,
            conversation_id=conv.conversation_id,
            status="registered",
            citizen_name=conv.citizen_name,
            citizen_email=conv.citizen_email,
            email_verification_status=conv.email_verification_status,
            category=clf_data.get("display_label") or "Pending Human Review",
            domain_id=clf_data.get("domain_id"),
            group_id=clf_data.get("group_id"),
            subgroup_id=clf_data.get("subgroup_id"),
            classification_status=clf_data.get("status") or "UNCERTAIN",
            taxonomy_version=clf_data.get("taxonomy_version"),
            human_review_required=bool(clf_data.get("human_review_required", True)),
            sensitivity_flag=restricted,
            location=collected.get("incident_location") or "Unspecified",
            description=collected.get("incident_description") or "",
            language=conv.preferred_language,
            original_text=collected.get("incident_description") or "",
            normalized_text=collected.get("normalized_description") or "",
            provenance_json=conv.field_provenance_json,
            evidence_ids_json=json.dumps(evidence_ids),
            originating_channel=conv.channel,
            originating_chat_id=conv.external_chat_id,
        )
        session.add(grievance)
        conv.draft_status = "SUBMITTED"
        conv.grievance_id = grievance_id
        self._transition(conv, "SUBMITTED")
        if conv.draft_id:
            final_draft = await session.get(GrievanceDraftRecord, conv.draft_id)
            if final_draft is not None:
                final_draft.processing_status = "CONFIRMED"
                final_draft.citizen_confirmation_status = "CONFIRMED"

        correlation_id = f"corr-{uuid.uuid4().hex[:12]}"
        outbox_payload = {
            "grievance_id": grievance_id,
            "correlation_id": correlation_id,
            "case_version": conv.state_version or 1,
            "complaint_text": grievance.original_text,
            "normalized_text": grievance.normalized_text,
            "detected_language": conv.detected_input_language or conv.preferred_language,
            "preferred_language": conv.preferred_language,
            "evidence_references": evidence_ids,
            "field_provenance": self._load_json_dict(conv.field_provenance_json),
            "sensitivity_flag": restricted,
        }
        outbox = OrchestratorOutboxRecord(
            outbox_id=f"out-{uuid.uuid4().hex[:12]}",
            grievance_id=grievance_id,
            correlation_id=correlation_id,
            payload_json=json.dumps(outbox_payload, ensure_ascii=False),
            status="PENDING",
            attempts=0,
        )
        session.add(outbox)
        await session.flush()

        # Dispatch to LangGraph Master Orchestrator & return downstream updates to same chat
        if self._orchestrator is not None:
            try:
                outbox.attempts += 1
                orch_state = await self._orchestrator.dispatch(outbox_payload)
                outbox.status = "DISPATCHED"
                outbox.dispatched_at = datetime.now(timezone.utc)
                if self._notifier is not None and conv.external_chat_id:
                    for ev in orch_state.get("downstream_events") or []:
                        await self._notifier.send_downstream_event(
                            session,
                            grievance_id=grievance_id,
                            telegram_chat_id=conv.external_chat_id,
                            event_type=ev["event_type"],
                            detail=ev.get("detail", ""),
                            language=conv.preferred_language,
                        )
            except Exception as exc:
                outbox.status = "FAILED"
                outbox.last_error = str(exc)
        await session.flush()

        await record_audit_event(
            session,
            event_type="grievance_registered",
            conversation_id=conv.conversation_id,
            grievance_id=grievance_id,
            actor_ref=conv.external_user_id,
            details={
                "classification_status": grievance.classification_status,
                "evidence_count": len(evidence_ids),
                "change_history_count": len(self._load_json_list(conv.change_history_json)),
            },
        )

        return ConversationalTurnResult(
            conversation_id=conv.conversation_id,
            draft_id=conv.draft_id,
            reply_text=t(
                "registered_ack",
                lang,
                grievance_id=grievance_id,
                conversation_id=conv.conversation_id,
                category=grievance.category,
                evidence_count=len(evidence_ids),
            ),
            state="SUBMITTED",
            selected_language=conv.preferred_language,
            grievance_id=grievance_id,
        )

    async def _resume_prompt(
        self,
        session: AsyncSession,
        conv: ConversationRecord,
    ) -> ConversationalTurnResult:
        lang = conv.preferred_language_code or "en"
        if conv.state == "identity_name":
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=t("ask_name", lang),
                state=conv.state,
                selected_language=conv.preferred_language,
            )
        if conv.state == "identity_email":
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=t("ask_email", lang, name=conv.citizen_name or "Citizen"),
                state=conv.state,
                selected_language=conv.preferred_language,
            )
        if conv.state == "incident_description":
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=t("ask_incident", lang),
                state=conv.state,
                selected_language=conv.preferred_language,
            )
        if conv.state in ("COLLECTING_INFORMATION", "dynamic_questions"):
            return await self._ask_next_question_or_evidence(session, conv)
        if conv.state == "EDIT_FIELD_SELECTION":
            return await self._show_edit_field_selection(session, conv)
        if conv.state == "EDITING_FIELD" and conv.editing_field_key:
            return await self._start_editing_field(session, conv, conv.editing_field_key)
        if conv.state == "EDITING_COMPLETE":
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=t("edit_updated_next", lang),
                inline_keyboard=_edit_complete_keyboard(lang),
                state=conv.state,
                selected_language=conv.preferred_language,
            )
        if conv.state == "RESTART_CONFIRMATION":
            return ConversationalTurnResult(
                conversation_id=conv.conversation_id,
                draft_id=conv.draft_id,
                reply_text=t("restart_confirm_prompt", lang),
                inline_keyboard=_restart_confirm_keyboard(lang),
                state=conv.state,
                selected_language=conv.preferred_language,
            )
        if conv.state in (
            "COLLECTING_EVIDENCE",
            "evidence_prompt",
            "DRAFT_READY",
            "CONFIRMATION_PENDING",
            "review_readback",
        ):
            return await self._build_readback(session, conv)
        return ConversationalTurnResult(
            conversation_id=conv.conversation_id,
            draft_id=conv.draft_id,
            reply_text=t("welcome", lang),
            inline_keyboard=_welcome_keyboard(lang),
            state=conv.state,
            selected_language=conv.preferred_language,
        )
