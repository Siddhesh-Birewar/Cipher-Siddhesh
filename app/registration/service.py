"""Authoritative Citizen Confirmation & Official Grievance Registration Service (Phase 2.11)."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.classification.taxonomy_loader import TaxonomyBundle
from app.config import Settings
from app.conversation.manager import ConversationManager
from app.cross_channel.service import CrossChannelService
from app.db.models import (
    AuditEventRecord,
    CanonicalConversationLinkRecord,
    CitizenProfileRecord,
    ConversationRecord,
    EvidenceRecord,
    GrievanceConfirmationChallengeRecord,
    GrievanceDraftRecord,
    GrievanceDraftRevisionRecord,
    GrievanceRecord,
)
from app.failures.schemas import FailureReportRequest
from app.failures.service import FailureManagementService
from app.governance.security import record_audit_event, sanitize_untrusted_text
from app.telegram.client import TelegramAPIError, TelegramClient
from app.telegram.rate_limit import SlidingWindowRateLimiter
from app.registration.schemas import (
    ChannelConfirmChallengeRequest,
    ConfirmationChallengeRequest,
    ConfirmationChallengeResponse,
    DraftAuditHistoryResponse,
    DraftCorrectionRequest,
    PortalConfirmRegisterRequest,
    RegistrationResultResponse,
    ReviewSummaryResponse,
)

_ALLOWED_CORRECTION_FIELDS = frozenset(
    {
        "complaint_summary",
        "incident_description",
        "incident_date",
        "incident_time",
        "incident_location",
        "city",
        "district",
        "state",
        "financial_loss_amount",
        "currency",
        "affected_property",
        "department_or_authority",
        "category",
        "subcategory",
        "title",
        "mobile_number",
    }
)

_AMBIGUOUS_CONFIRM_TEXTS = frozenset(
    {"yes", "y", "ok", "okay", "sure", "thanks", "thank you", "haan", "ha", "ho", "ठीक है", "हाँ", "होय"}
)
_EXACT_CONFIRM_RE = re.compile(r"^CONFIRM\s+([A-Za-z0-9]{6,32})$", re.IGNORECASE)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _hash_challenge(code: str) -> str:
    return hashlib.sha256(code.strip().upper().encode("utf-8")).hexdigest()


class ConfirmationRegistrationService:
    """Enforces versioned review, cryptographic confirmation challenges, and idempotent registration."""

    def __init__(
        self,
        *,
        settings: Settings,
        conversation_manager: ConversationManager,
        cross_channel_service: CrossChannelService,
        taxonomy_bundle: TaxonomyBundle | None = None,
        telegram_client: TelegramClient | None = None,
        failure_service: FailureManagementService | None = None,
        rate_limiter: SlidingWindowRateLimiter | None = None,
    ) -> None:
        self._settings = settings
        self._conversation_manager = conversation_manager
        self._cross_channel_service = cross_channel_service
        self._taxonomy_bundle = taxonomy_bundle
        self._telegram_client = telegram_client
        self._failure_service = failure_service
        self._rate_limiter = rate_limiter or SlidingWindowRateLimiter(15)

    def _check_rate_limit(self, key: str) -> None:
        if hasattr(self._rate_limiter, "allow") and not self._rate_limiter.allow(key):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Confirmation rate limit exceeded. Please wait briefly.",
            )

    @staticmethod
    def _load_json(raw: str | None, default: Any) -> Any:
        if not raw:
            return default
        try:
            return json.loads(raw)
        except Exception:
            return default

    def compute_snapshot_digest(
        self,
        draft: GrievanceDraftRecord,
        evidence_ids: list[str],
    ) -> str:
        canonical = {
            "draft_id": draft.draft_id,
            "draft_version": int(draft.draft_version),
            "structured": self._load_json(draft.structured_grievance_json, {}),
            "missing": self._load_json(draft.missing_fields_json, []),
            "evidence_ids": sorted(evidence_ids),
        }
        return hashlib.sha256(json.dumps(canonical, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()

    async def _authorize_draft_for_citizen(
        self,
        session: AsyncSession,
        *,
        draft_id: str,
        citizen_id: str,
    ) -> tuple[GrievanceDraftRecord, ConversationRecord]:
        draft = await session.get(GrievanceDraftRecord, draft_id)
        if draft is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance draft not found.")
        convs, _ = await self._cross_channel_service._authorized_conversations_for_citizen(session, citizen_id)
        conv_map = {c.conversation_id: c for c in convs}
        if draft.conversation_id not in conv_map:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to access or confirm this grievance draft.",
            )
        return draft, conv_map[draft.conversation_id]

    async def _build_summary(
        self,
        session: AsyncSession,
        draft: GrievanceDraftRecord,
        conv: ConversationRecord,
    ) -> ReviewSummaryResponse:
        struct_all = self._load_json(draft.structured_grievance_json, {})
        ai_fields = dict(struct_all.get("_ai_extracted") or {k: v for k, v in struct_all.items() if not k.startswith("_")})
        corrected_fields = dict(struct_all.get("_citizen_corrected") or {})
        effective = {**ai_fields, **corrected_fields}

        clf = self._load_json(draft.provisional_classification_json or conv.provisional_classification_json, {})
        missing = self._load_json(draft.missing_fields_json, [])
        ev_ids = self._load_json(draft.evidence_references_json, [])
        ev_refs: list[dict[str, Any]] = []
        if ev_ids:
            ev_rows = (
                await session.execute(select(EvidenceRecord).where(EvidenceRecord.evidence_id.in_(ev_ids)))
            ).scalars().all()
            ev_refs = [
                {
                    "evidence_id": e.evidence_id,
                    "file_name": e.original_filename,
                    "mime_type": e.detected_mime_type,
                    "sha256_hash": e.sha256_hash,
                    "processing_status": e.processing_status,
                }
                for e in ev_rows
            ]

        digest = self.compute_snapshot_digest(draft, ev_ids)
        taxonomy_unconfigured = bool(self._taxonomy_bundle and self._taxonomy_bundle.missing_files)

        if conv.grievance_id or draft.processing_status == "CONFIRMED":
            lifecycle = "REGISTERED"
            reg_status = "REGISTERED"
        elif draft.processing_status == "CANCELLED":
            lifecycle = "CANCELLED"
            reg_status = "CANCELLED"
        elif draft.processing_status in {
            "AWAITING_CONFIRMATION",
            "CONFIRMATION_EXPIRED",
            "CONFIRMED",
            "REGISTRATION_PENDING",
            "REGISTRATION_FAILED",
        }:
            lifecycle = draft.processing_status
            reg_status = draft.processing_status
        elif missing:
            lifecycle = "NEEDS_CLARIFICATION"
            reg_status = "NOT_REGISTERED"
        else:
            lifecycle = "READY_FOR_REVIEW"
            reg_status = "NOT_REGISTERED"

        desc = str(
            effective.get("incident_description")
            or effective.get("complaint_summary")
            or draft.original_complaint_text
            or ""
        )
        title = str(effective.get("title") or clf.get("display_label") or "Citizen Grievance Draft")
        loss = effective.get("financial_loss_amount")
        currency = effective.get("currency") or ""
        loss_str = f"{currency} {loss}".strip() if loss not in (None, "") else None

        return ReviewSummaryResponse(
            draft_id=draft.draft_id,
            conversation_id=conv.conversation_id,
            draft_version=int(draft.draft_version),
            snapshot_digest=digest,
            originating_channel=conv.channel,
            lifecycle_state=lifecycle,
            confirmation_status=draft.citizen_confirmation_status,
            registration_status=reg_status,
            official_grievance_id=conv.grievance_id,
            title_or_subject=title,
            citizen_description=desc,
            category=effective.get("category") or clf.get("group_id"),
            subcategory=effective.get("subcategory") or clf.get("subgroup_id"),
            taxonomy_version=clf.get("taxonomy_version") or (
                "UNCONFIGURED" if taxonomy_unconfigured else self._settings.taxonomy_version
            ),
            classification_status=clf.get("status") or ("UNCONFIGURED" if taxonomy_unconfigured else "PROVISIONAL"),
            classification_provisional=True,
            incident_date=effective.get("incident_date"),
            incident_time=effective.get("incident_time"),
            incident_location=effective.get("incident_location") or effective.get("city"),
            department_or_authority=effective.get("department_or_authority"),
            financial_loss=loss_str,
            affected_property=effective.get("affected_property"),
            evidence_references=ev_refs,
            missing_fields=missing,
            uncertain_fields=[k for k, v in effective.items() if isinstance(v, str) and "approx" in v.lower()],
            ai_extracted_fields=ai_fields,
            citizen_corrected_fields=corrected_fields,
            created_at=_ensure_utc(draft.created_at) or _utc_now(),
            updated_at=_ensure_utc(draft.updated_at) or _utc_now(),
        )

    async def get_review_summary(
        self,
        session: AsyncSession,
        *,
        draft_id: str,
        citizen_id: str | None = None,
    ) -> ReviewSummaryResponse:
        if citizen_id is not None:
            draft, conv = await self._authorize_draft_for_citizen(session, draft_id=draft_id, citizen_id=citizen_id)
        else:
            draft = await session.get(GrievanceDraftRecord, draft_id)
            if draft is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance draft not found.")
            conv = await session.get(ConversationRecord, draft.conversation_id)
            if conv is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
        return await self._build_summary(session, draft, conv)

    async def apply_correction(
        self,
        session: AsyncSession,
        *,
        draft_id: str,
        actor_ref: str,
        payload: DraftCorrectionRequest,
        citizen_id: str | None = None,
    ) -> ReviewSummaryResponse:
        if citizen_id is not None:
            draft, conv = await self._authorize_draft_for_citizen(session, draft_id=draft_id, citizen_id=citizen_id)
        else:
            draft = await session.get(GrievanceDraftRecord, draft_id)
            if draft is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance draft not found.")
            conv = await session.get(ConversationRecord, draft.conversation_id)
            assert conv is not None

        if conv.grievance_id or draft.processing_status == "CONFIRMED":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Registered grievance cannot be edited as a draft.")
        if draft.processing_status == "CANCELLED":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cancelled draft cannot be edited.")

        fkey = payload.field_key.strip()
        if fkey not in _ALLOWED_CORRECTION_FIELDS:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unsupported correction field: {fkey}")

        clean_val = sanitize_untrusted_text(payload.value)
        struct_all = self._load_json(draft.structured_grievance_json, {})
        if "_ai_extracted" not in struct_all:
            struct_all["_ai_extracted"] = {k: v for k, v in struct_all.items() if not k.startswith("_")}
        corrected = dict(struct_all.get("_citizen_corrected") or {})
        old_val = corrected.get(fkey, struct_all.get(fkey))

        corrected[fkey] = clean_val
        struct_all["_citizen_corrected"] = corrected
        struct_all[fkey] = clean_val

        # Also sync conversation collected_fields_json so _register_grievance_idempotent reads updated values
        conv_collected = self._load_json(conv.collected_fields_json, {})
        conv_collected[fkey] = clean_val
        if fkey == "complaint_summary":
            conv_collected["incident_description"] = clean_val
        conv.collected_fields_json = json.dumps(conv_collected, ensure_ascii=False)

        missing = [m for m in self._load_json(draft.missing_fields_json, []) if m != fkey]
        draft.structured_grievance_json = json.dumps(struct_all, ensure_ascii=False)
        draft.missing_fields_json = json.dumps(missing)
        draft.draft_version = int(draft.draft_version) + 1
        draft.processing_status = "NEEDS_CLARIFICATION" if missing else "READY_FOR_REVIEW"
        draft.citizen_confirmation_status = "PENDING"
        now = _utc_now()
        draft.updated_at = now

        # Invalidate all prior pending confirmation challenges on edit!
        await session.execute(
            update(GrievanceConfirmationChallengeRecord)
            .where(
                GrievanceConfirmationChallengeRecord.draft_id == draft.draft_id,
                GrievanceConfirmationChallengeRecord.status == "PENDING",
            )
            .values(status="INVALIDATED")
            .execution_options(synchronize_session=False)
        )

        ev_ids = self._load_json(draft.evidence_references_json, [])
        new_digest = self.compute_snapshot_digest(draft, ev_ids)
        session.add(
            GrievanceDraftRevisionRecord(
                revision_id=f"drev-{uuid.uuid4().hex[:12]}",
                draft_id=draft.draft_id,
                draft_version=draft.draft_version,
                snapshot_digest=new_digest,
                change_source=payload.change_source,
                actor_ref=actor_ref,
                changed_fields_json=json.dumps([{"field_key": fkey, "old_value": old_val, "new_value": clean_val}]),
                created_at=now,
            )
        )
        await record_audit_event(
            session,
            event_type="grievance_draft_corrected",
            conversation_id=conv.conversation_id,
            actor_ref=actor_ref,
            details={"draft_id": draft.draft_id, "draft_version": draft.draft_version, "field_key": fkey},
        )
        await session.commit()
        return await self._build_summary(session, draft, conv)

    async def cancel_draft(
        self,
        session: AsyncSession,
        *,
        draft_id: str,
        actor_ref: str,
        citizen_id: str | None = None,
    ) -> ReviewSummaryResponse:
        if citizen_id is not None:
            draft, conv = await self._authorize_draft_for_citizen(session, draft_id=draft_id, citizen_id=citizen_id)
        else:
            draft = await session.get(GrievanceDraftRecord, draft_id)
            if draft is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance draft not found.")
            conv = await session.get(ConversationRecord, draft.conversation_id)
            assert conv is not None

        if conv.grievance_id or draft.processing_status == "CONFIRMED":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot cancel an already registered grievance.")

        draft.processing_status = "CANCELLED"
        draft.citizen_confirmation_status = "CANCELLED"
        conv.draft_status = "CANCELLED"
        await session.execute(
            update(GrievanceConfirmationChallengeRecord)
            .where(
                GrievanceConfirmationChallengeRecord.draft_id == draft.draft_id,
                GrievanceConfirmationChallengeRecord.status == "PENDING",
            )
            .values(status="INVALIDATED")
            .execution_options(synchronize_session=False)
        )
        await record_audit_event(
            session,
            event_type="grievance_draft_cancelled",
            conversation_id=conv.conversation_id,
            actor_ref=actor_ref,
            details={"draft_id": draft.draft_id, "draft_version": draft.draft_version},
        )
        await session.commit()
        return await self._build_summary(session, draft, conv)

    async def issue_confirmation_challenge(
        self,
        session: AsyncSession,
        *,
        draft_id: str,
        payload: ConfirmationChallengeRequest,
        actor_ref: str,
        citizen_id: str | None = None,
    ) -> ConfirmationChallengeResponse:
        self._check_rate_limit(f"chal:{draft_id}:{actor_ref}")
        if citizen_id is not None:
            draft, conv = await self._authorize_draft_for_citizen(session, draft_id=draft_id, citizen_id=citizen_id)
        else:
            draft = await session.get(GrievanceDraftRecord, draft_id)
            if draft is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance draft not found.")
            conv = await session.get(ConversationRecord, draft.conversation_id)
            assert conv is not None

        if conv.grievance_id or draft.processing_status == "CONFIRMED":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Grievance is already registered.")
        if draft.processing_status == "CANCELLED":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cancelled draft cannot be confirmed.")

        now = _utc_now()
        ttl = int(getattr(self._settings, "confirmation_challenge_ttl_seconds", 900))
        expires_at = now + timedelta(seconds=ttl)
        ev_ids = self._load_json(draft.evidence_references_json, [])
        digest = self.compute_snapshot_digest(draft, ev_ids)

        # Invalidate previous pending challenges for this draft
        await session.execute(
            update(GrievanceConfirmationChallengeRecord)
            .where(
                GrievanceConfirmationChallengeRecord.draft_id == draft.draft_id,
                GrievanceConfirmationChallengeRecord.status == "PENDING",
            )
            .values(status="INVALIDATED")
            .execution_options(synchronize_session=False)
        )

        raw_code = secrets.token_hex(4).upper()
        challenge_id = f"gconf-{uuid.uuid4().hex[:12]}"
        delivery_status = "PORTAL_SESSION"
        instructions = "Review the summary and confirm explicitly in the Web Portal."

        if payload.channel == "telegram":
            part = (payload.external_participant_id or "").strip()
            if self._telegram_client is not None and part:
                try:
                    await self._telegram_client.send_message(
                        chat_id=int(part),
                        text=f"CIPHER Official Registration Confirmation Code: {raw_code}\nReply `CONFIRM {raw_code}` to officially register draft {draft.draft_id} (rev {draft.draft_version}).",
                    )
                    delivery_status = "DELIVERED"
                except (TelegramAPIError, ValueError):
                    delivery_status = "PENDING_CHANNEL_DELIVERY"
            else:
                delivery_status = "PENDING_CHANNEL_DELIVERY"
            instructions = f"Reply with `CONFIRM {raw_code}` from your verified Telegram chat to register."
        elif payload.channel == "gmail":
            delivery_status = "PENDING_CHANNEL_DELIVERY"
            instructions = f"Reply `CONFIRM {raw_code}` in the original Gmail thread to register."

        challenge = GrievanceConfirmationChallengeRecord(
            challenge_id=challenge_id,
            draft_id=draft.draft_id,
            conversation_id=conv.conversation_id,
            citizen_id=citizen_id,
            channel=payload.channel,
            external_account_id=payload.external_account_id,
            external_participant_id=(
                payload.external_participant_id.strip().lower()
                if payload.channel == "gmail" and payload.external_participant_id
                else payload.external_participant_id
            ),
            draft_version=int(draft.draft_version),
            snapshot_digest=digest,
            challenge_hash=_hash_challenge(raw_code),
            purpose="register_grievance",
            status="PENDING",
            delivery_status=delivery_status,
            attempt_count=0,
            max_attempts=int(getattr(self._settings, "confirmation_max_attempts", 5)),
            expires_at=expires_at,
            created_at=now,
        )
        session.add(challenge)
        draft.processing_status = "AWAITING_CONFIRMATION"
        draft.updated_at = now

        await record_audit_event(
            session,
            event_type="confirmation_challenge_issued",
            conversation_id=conv.conversation_id,
            actor_ref=actor_ref,
            details={
                "challenge_id": challenge_id,
                "draft_id": draft.draft_id,
                "draft_version": draft.draft_version,
                "snapshot_digest": digest,
                "channel": payload.channel,
                "delivery_status": delivery_status,
            },
        )
        await session.commit()

        return ConfirmationChallengeResponse(
            challenge_id=challenge_id,
            draft_id=draft.draft_id,
            draft_version=int(draft.draft_version),
            snapshot_digest=digest,
            channel=payload.channel,
            status="PENDING",
            delivery_status=delivery_status,
            expires_at=expires_at,
            instructions=instructions,
        )

    async def confirm_and_register_portal(
        self,
        session: AsyncSession,
        *,
        draft_id: str,
        citizen: CitizenProfileRecord,
        payload: PortalConfirmRegisterRequest,
    ) -> RegistrationResultResponse:
        self._check_rate_limit(f"reg:{citizen.citizen_id}")
        if not payload.explicit_confirmation:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Explicit confirmation is required before official grievance registration.",
            )
        draft, conv = await self._authorize_draft_for_citizen(
            session, draft_id=draft_id, citizen_id=citizen.citizen_id
        )
        return await self._execute_transactional_registration(
            session,
            draft=draft,
            conv=conv,
            expected_version=payload.expected_draft_version,
            expected_digest=payload.snapshot_digest,
            actor_ref=citizen.citizen_id,
        )

    async def confirm_and_register_channel(
        self,
        session: AsyncSession,
        *,
        draft_id: str,
        payload: ChannelConfirmChallengeRequest,
    ) -> RegistrationResultResponse:
        self._check_rate_limit(f"reg_ch:{draft_id}")
        txt = payload.confirmation_text.strip()
        if txt.lower() in _AMBIGUOUS_CONFIRM_TEXTS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ambiguous response rejected. Reply with `CONFIRM <code>` to officially register.",
            )
        m = _EXACT_CONFIRM_RE.match(txt)
        if not m:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid confirmation format. Expected `CONFIRM <code>`.",
            )
        raw_code = m.group(1).upper()

        draft = await session.get(GrievanceDraftRecord, draft_id)
        if draft is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance draft not found.")
        conv = await session.get(ConversationRecord, draft.conversation_id)
        if conv is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

        if conv.grievance_id or draft.processing_status == "CONFIRMED":
            ev_ids = self._load_json(draft.evidence_references_json, [])
            return RegistrationResultResponse(
                success=True,
                grievance_id=conv.grievance_id or "",
                draft_id=draft.draft_id,
                conversation_id=conv.conversation_id,
                draft_version=int(draft.draft_version),
                snapshot_digest=self.compute_snapshot_digest(draft, ev_ids),
                lifecycle_state="REGISTERED",
                already_registered=True,
                originating_channel=conv.channel,
                message=f"Grievance {conv.grievance_id} was already registered.",
            )

        part = (
            payload.external_participant_id.strip().lower()
            if payload.channel == "gmail"
            else payload.external_participant_id.strip()
        )
        challenge = (
            await session.execute(
                select(GrievanceConfirmationChallengeRecord)
                .where(
                    GrievanceConfirmationChallengeRecord.draft_id == draft.draft_id,
                    GrievanceConfirmationChallengeRecord.channel == payload.channel,
                    GrievanceConfirmationChallengeRecord.external_account_id == payload.external_account_id.strip(),
                    GrievanceConfirmationChallengeRecord.external_participant_id == part,
                    GrievanceConfirmationChallengeRecord.status == "PENDING",
                )
                .order_by(GrievanceConfirmationChallengeRecord.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if challenge is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="No active confirmation challenge found for this channel and sender.",
            )

        now = _utc_now()
        exp = _ensure_utc(challenge.expires_at)
        if exp is not None and exp < now:
            challenge.status = "EXPIRED"
            draft.processing_status = "CONFIRMATION_EXPIRED"
            await session.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Confirmation challenge has expired; please request a new review summary.",
            )
        if challenge.attempt_count >= challenge.max_attempts:
            challenge.status = "FAILED"
            await session.commit()
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Maximum confirmation attempts exceeded.",
            )

        if not hmac.compare_digest(_hash_challenge(raw_code), challenge.challenge_hash):
            challenge.attempt_count += 1
            if challenge.attempt_count >= challenge.max_attempts:
                challenge.status = "FAILED"
            await session.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid confirmation code.",
            )

        if payload.expected_draft_version is not None and payload.expected_draft_version != challenge.draft_version:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Draft revision has changed since challenge was issued.",
            )

        res = await session.execute(
            update(GrievanceConfirmationChallengeRecord)
            .where(
                GrievanceConfirmationChallengeRecord.challenge_id == challenge.challenge_id,
                GrievanceConfirmationChallengeRecord.status == "PENDING",
            )
            .values(status="CONSUMED", consumed_at=now, attempt_count=GrievanceConfirmationChallengeRecord.attempt_count + 1)
            .execution_options(synchronize_session=False)
        )
        if not res.rowcount:
            await session.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Confirmation challenge already consumed concurrently.",
            )

        return await self._execute_transactional_registration(
            session,
            draft=draft,
            conv=conv,
            expected_version=challenge.draft_version,
            expected_digest=challenge.snapshot_digest,
            actor_ref=f"{payload.channel}:{part}",
        )

    async def _execute_transactional_registration(
        self,
        session: AsyncSession,
        *,
        draft: GrievanceDraftRecord,
        conv: ConversationRecord,
        expected_version: int,
        expected_digest: str,
        actor_ref: str,
    ) -> RegistrationResultResponse:
        ev_ids = self._load_json(draft.evidence_references_json, [])
        current_digest = self.compute_snapshot_digest(draft, ev_ids)

        if conv.grievance_id or draft.processing_status == "CONFIRMED":
            return RegistrationResultResponse(
                success=True,
                grievance_id=conv.grievance_id or "",
                draft_id=draft.draft_id,
                conversation_id=conv.conversation_id,
                draft_version=int(draft.draft_version),
                snapshot_digest=current_digest,
                lifecycle_state="REGISTERED",
                already_registered=True,
                originating_channel=conv.channel,
                message=f"Grievance {conv.grievance_id} was already registered.",
            )

        if draft.processing_status == "CANCELLED":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cancelled draft cannot be registered.")
        if int(draft.draft_version) != int(expected_version) or not hmac.compare_digest(current_digest, expected_digest):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Draft revision or summary snapshot changed; please review the latest summary before confirming.",
            )

        # Ensure collected_fields_json has incident_description before calling _register_grievance_idempotent
        collected = self._load_json(conv.collected_fields_json, {})
        if not collected.get("incident_description"):
            struct_all = self._load_json(draft.structured_grievance_json, {})
            collected["incident_description"] = (
                struct_all.get("incident_description")
                or struct_all.get("complaint_summary")
                or draft.original_complaint_text
                or "Citizen grievance"
            )
            conv.collected_fields_json = json.dumps(collected, ensure_ascii=False)

        # Shared mandatory identity enforcement across ALL channels before registering
        from app.intake.mandatory_identity import evaluate_mandatory_identity

        raw_mobile = (
            collected.get("mobile_number")
            or collected.get("phone_number")
            or self._load_json(draft.structured_grievance_json, {}).get("mobile_number")
        )
        prov_map = self._load_json(conv.field_provenance_json, {})
        identity_check = evaluate_mandatory_identity(
            full_name=conv.citizen_name,
            mobile_number=raw_mobile,
            email=conv.citizen_email,
            name_provenance=prov_map.get("citizen_name"),
            mobile_provenance=prov_map.get("mobile_number"),
            email_provenance=prov_map.get("citizen_email"),
            email_verified=(conv.email_verification_status == "VERIFIED"),
        )
        if not identity_check.is_complete:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=identity_check.to_error_detail(),
            )

        try:
            draft.processing_status = "REGISTRATION_PENDING"
            await session.flush()
            result = await self._conversation_manager._register_grievance_idempotent(session, conv)
            grievance_id = result.grievance_id or conv.grievance_id or ""

            # Link grievance_id onto any CanonicalConversationLinkRecord for this conversation
            await session.execute(
                update(CanonicalConversationLinkRecord)
                .where(CanonicalConversationLinkRecord.conversation_id == conv.conversation_id)
                .values(grievance_id=grievance_id)
                .execution_options(synchronize_session=False)
            )
            await record_audit_event(
                session,
                event_type="grievance_officially_registered",
                conversation_id=conv.conversation_id,
                grievance_id=grievance_id,
                actor_ref=actor_ref,
                details={
                    "draft_id": draft.draft_id,
                    "draft_version": draft.draft_version,
                    "snapshot_digest": current_digest,
                    "originating_channel": conv.channel,
                },
            )
            await session.commit()
        except Exception as exc:
            await session.rollback()
            draft_reload = await session.get(GrievanceDraftRecord, draft.draft_id)
            if draft_reload is not None and not draft_reload.processing_status == "CONFIRMED":
                draft_reload.processing_status = "REGISTRATION_FAILED"
                await session.commit()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Official grievance registration failed safely: {type(exc).__name__}",
            ) from exc

        return RegistrationResultResponse(
            success=True,
            grievance_id=grievance_id,
            draft_id=draft.draft_id,
            conversation_id=conv.conversation_id,
            draft_version=int(draft.draft_version),
            snapshot_digest=current_digest,
            lifecycle_state="REGISTERED",
            already_registered=False,
            originating_channel=conv.channel,
            outbound_notification_status="DELIVERED" if conv.channel == "web_portal" else "QUEUED_FOR_CHANNEL",
            message=f"Grievance {grievance_id} has been officially registered.",
        )

    async def get_audit_history(
        self,
        session: AsyncSession,
        *,
        draft_id: str,
        citizen_id: str | None = None,
    ) -> DraftAuditHistoryResponse:
        if citizen_id is not None:
            draft, conv = await self._authorize_draft_for_citizen(session, draft_id=draft_id, citizen_id=citizen_id)
        else:
            draft = await session.get(GrievanceDraftRecord, draft_id)
            if draft is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance draft not found.")
            conv = await session.get(ConversationRecord, draft.conversation_id)
            assert conv is not None

        revs = (
            await session.execute(
                select(GrievanceDraftRevisionRecord)
                .where(GrievanceDraftRevisionRecord.draft_id == draft.draft_id)
                .order_by(GrievanceDraftRevisionRecord.draft_version.asc())
            )
        ).scalars().all()
        audits = (
            await session.execute(
                select(AuditEventRecord)
                .where(AuditEventRecord.conversation_id == conv.conversation_id)
                .order_by(AuditEventRecord.created_at.asc())
                .limit(100)
            )
        ).scalars().all()

        return DraftAuditHistoryResponse(
            draft_id=draft.draft_id,
            conversation_id=conv.conversation_id,
            revisions=[
                {
                    "revision_id": r.revision_id,
                    "draft_version": r.draft_version,
                    "snapshot_digest": r.snapshot_digest,
                    "change_source": r.change_source,
                    "actor_ref": r.actor_ref,
                    "changed_fields": self._load_json(r.changed_fields_json, []),
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in revs
            ],
            audit_events=[
                {
                    "event_type": a.event_type,
                    "actor_ref": a.actor_ref,
                    "grievance_id": a.grievance_id,
                    "details": self._load_json(a.details_json, {}),
                    "created_at": a.created_at.isoformat() if a.created_at else None,
                }
                for a in audits
            ],
        )
