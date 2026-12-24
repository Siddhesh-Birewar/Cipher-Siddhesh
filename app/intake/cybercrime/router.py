"""Shared canonical Cybercrime Schema Registry & multi-channel intake adapter router.

Used identically by Web Citizen Portal, Telegram (Workflow 02 - Ir69KVHCOONTKtEQ),
and Gmail (Workflow 03 - SVFIJJkQJ2IaS8uV) — zero competing engines.
"""

from __future__ import annotations

import json
import re
import uuid
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.db.models import ConversationRecord, GrievanceDraftRecord, IntakeMessageRecord
from app.governance.security import sanitize_untrusted_text
from app.intake.cybercrime.completion_engine import run_dynamic_cybercrime_completion
from app.intake.cybercrime.evaluator import (
    evaluate_cybercrime_completion,
    merge_field_with_provenance,
)
from app.intake.cybercrime.registry import (
    CYBERCRIME_SCHEMA_REGISTRY,
    get_cybercrime_blueprint,
    list_cybercrime_blueprints,
)
from app.intake.cybercrime.schema_types import (
    CYBERCRIME_SCHEMA_VERSION,
    FieldConflict,
    FieldProvenanceEntry,
    TransactionRecord,
)
from app.intake.language_detector import detect_text_language
from app.notifications.i18n import resolve_language

router = APIRouter(prefix="/api/v1/intake/cybercrime", tags=["cybercrime-schema-intake"])

_QUOTE_SPLIT_RE = re.compile(
    r"(?:\r?\nOn\s.+?wrote:|\r?\n-{2,}\s*Original Message|\r?\nFrom:\s.+\r?\nSent:|\r?\n_{5,})",
    re.IGNORECASE,
)


def strip_email_quotes(text: str) -> str:
    """Remove quoted previous correspondence before extraction."""
    head = _QUOTE_SPLIT_RE.split(text or "", maxsplit=1)[0]
    cleaned = re.sub(r"^>.*$", "", head, flags=re.MULTILINE).strip()
    return cleaned or (text or "").strip()


class EvaluateCybercrimeRequest(BaseModel):
    subcategory_code: str | None = None
    fields: dict[str, Any] = Field(default_factory=dict)
    transactions: list[TransactionRecord] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    asked_fields: list[str] = Field(default_factory=list)


class ChannelTurnRequest(BaseModel):
    channel: Literal["web_portal", "telegram", "gmail"]
    external_user_id: str = Field(..., min_length=1, max_length=128)
    external_thread_id: str = Field(..., min_length=1, max_length=128)
    message_id: str = Field(..., min_length=1, max_length=128)
    message_text: str = Field(..., min_length=1, max_length=12000)
    preferred_language: str | None = None
    processing_mode: Literal["online", "offline"] = "online"
    evidence_refs: list[str] = Field(default_factory=list)
    evidence_excerpts: list[dict[str, Any]] = Field(default_factory=list)
    is_email_reply: bool = False


@router.get("/schemas")
async def get_all_cybercrime_schemas() -> dict[str, Any]:
    blueprints = list_cybercrime_blueprints()
    return {
        "schema_version": CYBERCRIME_SCHEMA_VERSION,
        "primary_domain": "CYBERCRIME",
        "count": len(blueprints),
        "schemas": [bp.model_dump() for bp in blueprints],
    }


@router.get("/schemas/{subcategory_code}")
async def get_one_cybercrime_schema(subcategory_code: str) -> dict[str, Any]:
    norm = subcategory_code.strip().upper()
    if norm not in CYBERCRIME_SCHEMA_REGISTRY:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown Cybercrime subcategory '{subcategory_code}'.",
        )
    return CYBERCRIME_SCHEMA_REGISTRY[norm].model_dump()


@router.post("/evaluate")
async def evaluate_cybercrime_schema(payload: EvaluateCybercrimeRequest) -> dict[str, Any]:
    bp, readiness, ncrp_pkg = evaluate_cybercrime_completion(
        subcategory_code=payload.subcategory_code,
        fields=payload.fields,
        transactions=payload.transactions,
        evidence_refs=payload.evidence_refs,
        asked_fields=payload.asked_fields,
    )
    return {
        "schema_version": bp.schema_version,
        "subcategory_code": bp.subcategory_code,
        "display_name": bp.display_name,
        "readiness": readiness.model_dump(),
        "ncrp_package": ncrp_pkg.model_dump(),
    }


@router.post("/channel-turn")
async def process_channel_turn(payload: ChannelTurnRequest, request: Request) -> dict[str, Any]:
    """Canonical idempotent turn handler for Telegram, Gmail, and Web Portal adapters.

    Never merges identities across channels without verified linkage.
    """
    session_factory = getattr(request.app.state, "session_factory", None)
    cfg = request.app.state.settings
    ai_runtime = getattr(request.app.state, "ai_runtime", None)
    sarvam_client = getattr(request.app.state, "sarvam_client", None)
    if session_factory is None:
        raise HTTPException(status_code=503, detail="Database not initialized.")

    raw_text = strip_email_quotes(payload.message_text) if payload.channel == "gmail" or payload.is_email_reply else payload.message_text
    safe_text = sanitize_untrusted_text(raw_text)
    conv_id = f"{payload.channel[:2]}:{payload.external_user_id[:24]}:{payload.external_thread_id[:28]}"[:64]
    idem_key = f"{payload.channel}:{payload.message_id}"[:128]

    async with session_factory() as db:
        # Idempotency guard for duplicate Telegram/Gmail deliveries
        dup = (
            await db.execute(
                select(IntakeMessageRecord).where(IntakeMessageRecord.idempotency_key == idem_key)
            )
        ).scalar_one_or_none()
        if dup is not None:
            return {
                "duplicate_ignored": True,
                "conversation_id": dup.conversation_id,
                "message_id": dup.message_id,
            }

        conv = (
            await db.execute(
                select(ConversationRecord).where(
                    ConversationRecord.conversation_id == conv_id,
                    ConversationRecord.channel == payload.channel,
                )
            )
        ).scalar_one_or_none()
        draft: GrievanceDraftRecord | None = None

        src_lang = detect_text_language(safe_text, preferred_language=payload.preferred_language or "English")
        pref_lang_meta = resolve_language(
            payload.preferred_language
            or (conv.preferred_language if conv else src_lang.source_language)
        )

        if conv is None:
            draft_id = f"draft-{uuid.uuid4().hex[:12]}"
            conv = ConversationRecord(
                conversation_id=conv_id,
                draft_id=draft_id,
                channel=payload.channel,
                external_user_id=payload.external_user_id,
                external_chat_id=payload.external_thread_id[:64],
                preferred_language=pref_lang_meta.english_name,
                preferred_language_code=pref_lang_meta.code,
                state="collecting",
                intake_mode="FREEFORM",
                session_state="AWAITING_DETAILS",
                processing_mode=payload.processing_mode,
                draft_status="ACTIVE",
            )
            draft = GrievanceDraftRecord(
                draft_id=draft_id,
                conversation_id=conv_id,
                telegram_user_id=payload.external_user_id[:64],
                telegram_chat_id=payload.external_thread_id[:64],
                draft_version=1,
                processing_status="DRAFTING",
                citizen_confirmation_status="PENDING",
                structured_grievance_json=json.dumps({"_cc_state": {}}, ensure_ascii=False),
            )
            db.add(conv)
            db.add(draft)
            await db.flush()
        else:
            draft = (
                await db.execute(
                    select(GrievanceDraftRecord).where(GrievanceDraftRecord.conversation_id == conv.conversation_id)
                )
            ).scalar_one_or_none()

        assert draft is not None
        raw_struct = json.loads(draft.structured_grievance_json or "{}")
        cc_state = dict(raw_struct.get("_cc_state") or {})
        fields = dict(cc_state.get("fields") or {})
        asked_fields = list(cc_state.get("asked_fields") or [])
        current_sub = cc_state.get("subcategory_code")
        tx_objs = [TransactionRecord.model_validate(t) for t in (cc_state.get("transactions") or [])]
        prov_map = {
            k: FieldProvenanceEntry.model_validate(v)
            for k, v in (cc_state.get("provenance") or {}).items()
        }
        ev_refs = sorted(set(list(cc_state.get("evidence_refs") or []) + list(payload.evidence_refs)))

        db.add(
            IntakeMessageRecord(
                message_id=f"msg-{uuid.uuid4().hex[:12]}",
                conversation_id=conv.conversation_id,
                draft_id=draft.draft_id,
                role="citizen",
                input_type="text",
                processing_mode=payload.processing_mode,
                original_text=safe_text,
                selected_language=pref_lang_meta.english_name,
                processing_status="COMPLETED",
                idempotency_key=idem_key,
            )
        )
        await db.flush()

        history_rows = (
            await db.execute(
                select(IntakeMessageRecord)
                .where(IntakeMessageRecord.conversation_id == conv.conversation_id)
                .order_by(IntakeMessageRecord.id.asc())
            )
        ).scalars().all()
        recent_history = [{"role": m.role, "text": m.original_text} for m in history_rows[-8:]]

        llm_res = await run_dynamic_cybercrime_completion(
            mode=payload.processing_mode,
            settings=cfg,
            ai_runtime=ai_runtime,
            sarvam_client=sarvam_client,
            language=pref_lang_meta.english_name,
            user_message=safe_text,
            current_subcategory=current_sub,
            current_fields=fields,
            provenance_map=prov_map,
            transactions=tx_objs,
            evidence_refs=ev_refs,
            evidence_excerpts=payload.evidence_excerpts,
            asked_fields=asked_fields,
            recent_history=recent_history,
            db_session=db,
        )

        if not llm_res["ok"]:
            await db.commit()
            return {
                "ok": False,
                "channel": payload.channel,
                "conversation_id": conv.conversation_id,
                "draft_id": draft.draft_id,
                "provider_name": llm_res["provider_name"],
                "model_name": llm_res["model_name"],
                "reply_text": llm_res["message"],
                "error": llm_res["error"],
                "readiness": llm_res["readiness"],
            }

        out = llm_res["output"]
        conflicts: list[FieldConflict] = []
        for k, v in (out.extracted_fields or {}).items():
            c = merge_field_with_provenance(
                prov_map,
                field_key=k,
                new_value=v,
                source="CITIZEN_PROVIDED",
                confidence=out.classification_confidence,
            )
            if c:
                conflicts.append(c)
            elif v not in (None, ""):
                fields[k] = v
        for uk in out.unknown_fields or []:
            merge_field_with_provenance(
                prov_map,
                field_key=uk,
                new_value="UNKNOWN",
                source="CITIZEN_PROVIDED",
            )
            fields[uk] = "UNKNOWN"
        if out.transactions:
            tx_objs = list(out.transactions)

        new_asked = sorted(set(asked_fields + list(out.missing_batch_fields or [])))
        bp, readiness, ncrp_pkg = evaluate_cybercrime_completion(
            subcategory_code=out.subcategory_code,
            fields=fields,
            provenance_map=prov_map,
            transactions=tx_objs,
            evidence_refs=ev_refs,
            asked_fields=new_asked,
            conflicts=conflicts,
        )

        cc_state = {
            "schema_version": bp.schema_version,
            "subcategory_code": bp.subcategory_code,
            "fields": fields,
            "transactions": [t.model_dump() for t in tx_objs],
            "provenance": {k: v.model_dump() for k, v in prov_map.items()},
            "asked_fields": new_asked,
            "evidence_refs": ev_refs,
            "decision_summary": out.decision_summary,
            "field_reasons": out.field_reasons,
            "readiness": readiness.model_dump(),
            "ncrp_package": ncrp_pkg.model_dump(),
        }
        raw_struct["_cc_state"] = cc_state
        draft.structured_grievance_json = json.dumps(raw_struct, ensure_ascii=False)
        draft.draft_version += 1
        conv.domain_code = "CYBERCRIME"
        conv.session_state = "AWAITING_REVIEW" if readiness.internal_registration_ready else "AWAITING_DETAILS"

        reply_text = out.batch_follow_up_message or out.citizen_narrative
        if payload.channel == "telegram" and len(reply_text) > 3900:
            reply_text = reply_text[:3900] + "\n..."

        db.add(
            IntakeMessageRecord(
                message_id=f"msg-{uuid.uuid4().hex[:12]}",
                conversation_id=conv.conversation_id,
                draft_id=draft.draft_id,
                role="assistant",
                input_type="text",
                processing_mode=payload.processing_mode,
                original_text=reply_text,
                selected_language=pref_lang_meta.english_name,
                processing_status="COMPLETED",
            )
        )
        await db.commit()

        return {
            "ok": True,
            "duplicate_ignored": False,
            "channel": payload.channel,
            "conversation_id": conv.conversation_id,
            "draft_id": draft.draft_id,
            "draft_version": draft.draft_version,
            "provider_name": llm_res["provider_name"],
            "model_name": llm_res["model_name"],
            "duration_ms": llm_res["duration_ms"],
            "detected_language": src_lang.source_language,
            "preferred_language": pref_lang_meta.english_name,
            "subcategory_code": bp.subcategory_code,
            "schema_version": bp.schema_version,
            "reply_text": reply_text,
            "batch_fields_requested": out.missing_batch_fields,
            "decision_summary": out.decision_summary,
            "readiness": readiness.model_dump(),
            "ncrp_package": ncrp_pkg.model_dump(),
            "provenance": {k: v.model_dump() for k, v in prov_map.items()},
        }
