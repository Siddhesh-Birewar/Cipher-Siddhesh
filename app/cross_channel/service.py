"""Authoritative Cross-Channel Identity, Shared Context, and Unified Timeline Service (Phase 2.10)."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    AuditEventRecord,
    CanonicalConversationLinkRecord,
    ChannelLinkChallengeRecord,
    CitizenChannelIdentityRecord,
    CitizenProfileRecord,
    ConversationRecord,
    EvidenceExtractionRecord,
    EvidenceRecord,
    GrievanceDraftRecord,
    GrievanceRecord,
    IntakeMessageRecord,
)
from app.governance.security import record_audit_event
from app.telegram.client import TelegramAPIError, TelegramClient
from app.telegram.rate_limit import SlidingWindowRateLimiter
from app.cross_channel.schemas import (
    AssociateConversationRequest,
    AssociateConversationResponse,
    ChannelIdentityListResponse,
    ChannelIdentityOut,
    ChannelLinkChallengeResponse,
    ChannelLinkRequest,
    ChannelLinkVerifyRequest,
    ChannelProofVerifyRequest,
    CrossChannelConversationListResponse,
    CrossChannelConversationSummary,
    CrossChannelEvidenceRef,
    SharedContextResponse,
    TimelineEventItem,
    UnifiedTimelineResponse,
)

_CHALLENGE_TTL_MINUTES = 10


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _hash_code(code: str) -> str:
    return hashlib.sha256(code.strip().upper().encode("utf-8")).hexdigest()


def _parse_external_account(conv: ConversationRecord) -> tuple[str | None, str | None]:
    raw = (conv.external_chat_id or "").strip()
    parts = raw.split(":")
    if len(parts) >= 3 and parts[0] in {"telegram", "gmail"}:
        return parts[1], ":".join(parts[2:])
    if conv.channel == "web_portal":
        return "web_portal", conv.external_user_id or raw
    return None, conv.external_user_id or raw


class CrossChannelService:
    """Manages verified cross-channel citizen identities, shared context, and unified timelines."""

    def __init__(
        self,
        *,
        telegram_client: TelegramClient | None = None,
        rate_limiter: SlidingWindowRateLimiter | None = None,
    ) -> None:
        self._telegram_client = telegram_client
        self._rate_limiter = rate_limiter or SlidingWindowRateLimiter(15)

    def _check_rate_limit(self, key: str) -> None:
        if hasattr(self._rate_limiter, "allow") and not self._rate_limiter.allow(key):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Cross-channel rate limit exceeded. Please try again shortly.",
            )

    @staticmethod
    def _to_identity_out(rec: CitizenChannelIdentityRecord) -> ChannelIdentityOut:
        return ChannelIdentityOut(
            identity_id=rec.identity_id,
            citizen_id=rec.citizen_id,
            channel=rec.channel,  # type: ignore[arg-type]
            external_account_id=rec.external_account_id,
            external_participant_id=rec.external_participant_id,
            verification_state=rec.verification_state,
            verification_method=rec.verification_method,
            created_at=_ensure_utc(rec.created_at) or _utc_now(),
            last_verified_at=_ensure_utc(rec.last_verified_at),
            revoked_at=_ensure_utc(rec.revoked_at),
        )

    async def list_identities(self, session: AsyncSession, citizen_id: str) -> ChannelIdentityListResponse:
        rows = (
            await session.execute(
                select(CitizenChannelIdentityRecord)
                .where(CitizenChannelIdentityRecord.citizen_id == citizen_id)
                .order_by(CitizenChannelIdentityRecord.created_at.asc())
            )
        ).scalars().all()
        return ChannelIdentityListResponse(
            count=len(rows),
            identities=[self._to_identity_out(r) for r in rows],
        )

    async def request_channel_link(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        payload: ChannelLinkRequest,
    ) -> ChannelLinkChallengeResponse:
        self._check_rate_limit(f"link:{citizen.citizen_id}")
        now = _utc_now()
        channel = payload.channel.strip().lower()
        account_id = payload.external_account_id.strip()
        participant_id = payload.external_participant_id.strip()
        if channel == "gmail":
            participant_id = participant_id.lower()

        # Prevent hijacking a channel identity already VERIFIED for a DIFFERENT citizen
        existing = (
            await session.execute(
                select(CitizenChannelIdentityRecord).where(
                    CitizenChannelIdentityRecord.channel == channel,
                    CitizenChannelIdentityRecord.external_account_id == account_id,
                    CitizenChannelIdentityRecord.external_participant_id == participant_id,
                )
            )
        ).scalar_one_or_none()
        if existing is not None and existing.verification_state == "VERIFIED" and existing.citizen_id != citizen.citizen_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This channel identity is already verified for another citizen account.",
            )

        raw_code = secrets.token_hex(4).upper()
        challenge_id = f"chl-{uuid.uuid4().hex[:12]}"
        expires_at = now + timedelta(minutes=_CHALLENGE_TTL_MINUTES)

        delivery_status = "PENDING_CHANNEL_PROOF"
        instructions = (
            f"Send `/verify {raw_code}` from your {channel} account ({participant_id}) "
            f"within {_CHALLENGE_TTL_MINUTES} minutes to prove ownership."
        )

        if channel == "telegram" and self._telegram_client is not None:
            try:
                await self._telegram_client.send_message(
                    chat_id=int(participant_id),
                    text=(
                        f"CIPHER Channel Link Verification Code: {raw_code}\n"
                        f"Enter this code in the CIPHER Web Portal within {_CHALLENGE_TTL_MINUTES} minutes "
                        f"to link this Telegram chat. If you did not request this, ignore it."
                    ),
                )
                delivery_status = "DELIVERED"
                instructions = (
                    f"A single-use verification code was delivered to your Telegram chat ({participant_id}). "
                    f"Enter it in the portal to complete linking."
                )
            except (TelegramAPIError, ValueError):
                delivery_status = "PENDING_CHANNEL_PROOF"

        challenge = ChannelLinkChallengeRecord(
            challenge_id=challenge_id,
            citizen_id=citizen.citizen_id,
            channel=channel,
            external_account_id=account_id,
            external_participant_id=participant_id,
            allowed_action="link_channel",
            challenge_code_hash=_hash_code(raw_code),
            status="PENDING",
            attempt_count=0,
            max_attempts=5,
            delivery_status=delivery_status,
            expires_at=expires_at,
            created_at=now,
        )
        session.add(challenge)

        if existing is None:
            session.add(
                CitizenChannelIdentityRecord(
                    identity_id=f"cid-{uuid.uuid4().hex[:12]}",
                    citizen_id=citizen.citizen_id,
                    channel=channel,
                    external_account_id=account_id,
                    external_participant_id=participant_id,
                    verification_state="PENDING_VERIFICATION",
                    initiated_by_ref=citizen.citizen_id,
                    created_at=now,
                    updated_at=now,
                )
            )

        await record_audit_event(
            session,
            event_type="channel_link_requested",
            actor_ref=citizen.citizen_id,
            details={
                "challenge_id": challenge_id,
                "channel": channel,
                "external_account_id": account_id,
                "delivery_status": delivery_status,
            },
        )
        await session.commit()

        return ChannelLinkChallengeResponse(
            challenge_id=challenge_id,
            channel=channel,
            external_account_id=account_id,
            external_participant_id=participant_id,
            status="PENDING",
            delivery_status=delivery_status,
            expires_at=expires_at,
            instructions=instructions,
        )

    async def verify_channel_link_portal(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        payload: ChannelLinkVerifyRequest,
    ) -> ChannelIdentityOut:
        self._check_rate_limit(f"verify:{citizen.citizen_id}")
        challenge = await session.get(ChannelLinkChallengeRecord, payload.challenge_id.strip())
        if challenge is None or challenge.citizen_id != citizen.citizen_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Verification challenge not found.")
        if challenge.delivery_status != "DELIVERED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Direct portal code verification requires channel delivery; submit proof from the target channel instead.",
            )
        return await self._consume_and_link(
            session,
            challenge=challenge,
            verification_code=payload.verification_code,
            verification_method="portal_challenge_delivery",
            actor_ref=citizen.citizen_id,
        )

    async def verify_challenge_from_channel(
        self,
        session: AsyncSession,
        *,
        payload: ChannelProofVerifyRequest,
    ) -> ChannelIdentityOut:
        channel = payload.channel.strip().lower()
        account_id = payload.external_account_id.strip()
        participant_id = payload.external_participant_id.strip()
        if channel == "gmail":
            participant_id = participant_id.lower()
        code_hash = _hash_code(payload.verification_code)

        challenge = (
            await session.execute(
                select(ChannelLinkChallengeRecord)
                .where(
                    ChannelLinkChallengeRecord.channel == channel,
                    ChannelLinkChallengeRecord.external_account_id == account_id,
                    ChannelLinkChallengeRecord.external_participant_id == participant_id,
                    ChannelLinkChallengeRecord.challenge_code_hash == code_hash,
                    ChannelLinkChallengeRecord.status == "PENDING",
                )
                .order_by(ChannelLinkChallengeRecord.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if challenge is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid, expired, or already consumed channel verification code.",
            )
        return await self._consume_and_link(
            session,
            challenge=challenge,
            verification_code=payload.verification_code,
            verification_method=f"{channel}_channel_proof",
            actor_ref=f"{channel}:{participant_id}",
        )

    async def _consume_and_link(
        self,
        session: AsyncSession,
        *,
        challenge: ChannelLinkChallengeRecord,
        verification_code: str,
        verification_method: str,
        actor_ref: str,
    ) -> ChannelIdentityOut:
        now = _utc_now()
        exp = _ensure_utc(challenge.expires_at)
        if challenge.status != "PENDING":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Challenge has already been consumed or closed.")
        if exp is not None and exp < now:
            challenge.status = "EXPIRED"
            await session.commit()
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Verification challenge has expired.")
        if challenge.attempt_count >= challenge.max_attempts:
            challenge.status = "FAILED"
            await session.commit()
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Maximum verification attempts exceeded.")

        provided_hash = _hash_code(verification_code)
        if not hmac.compare_digest(provided_hash, challenge.challenge_code_hash):
            challenge.attempt_count += 1
            if challenge.attempt_count >= challenge.max_attempts:
                challenge.status = "FAILED"
            await session.commit()
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect verification code.")

        res = await session.execute(
            update(ChannelLinkChallengeRecord)
            .where(
                ChannelLinkChallengeRecord.challenge_id == challenge.challenge_id,
                ChannelLinkChallengeRecord.status == "PENDING",
            )
            .values(
                status="VERIFIED",
                consumed_at=now,
                attempt_count=ChannelLinkChallengeRecord.attempt_count + 1,
            )
            .execution_options(synchronize_session=False)
        )
        if not res.rowcount:
            await session.rollback()
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Challenge was already consumed concurrently.")

        identity = (
            await session.execute(
                select(CitizenChannelIdentityRecord).where(
                    CitizenChannelIdentityRecord.channel == challenge.channel,
                    CitizenChannelIdentityRecord.external_account_id == challenge.external_account_id,
                    CitizenChannelIdentityRecord.external_participant_id == challenge.external_participant_id,
                )
            )
        ).scalar_one_or_none()
        if identity is None:
            identity = CitizenChannelIdentityRecord(
                identity_id=f"cid-{uuid.uuid4().hex[:12]}",
                citizen_id=challenge.citizen_id,
                channel=challenge.channel,
                external_account_id=challenge.external_account_id,
                external_participant_id=challenge.external_participant_id,
                verification_state="VERIFIED",
                verification_method=verification_method,
                initiated_by_ref=challenge.citizen_id,
                verified_by_ref=actor_ref,
                created_at=now,
                last_verified_at=now,
                updated_at=now,
            )
            session.add(identity)
        else:
            identity.citizen_id = challenge.citizen_id
            identity.verification_state = "VERIFIED"
            identity.verification_method = verification_method
            identity.verified_by_ref = actor_ref
            identity.last_verified_at = now
            identity.revoked_at = None
            identity.updated_at = now

        await record_audit_event(
            session,
            event_type="channel_identity_verified",
            actor_ref=actor_ref,
            details={
                "identity_id": identity.identity_id,
                "citizen_id": challenge.citizen_id,
                "channel": challenge.channel,
                "verification_method": verification_method,
            },
        )
        await session.commit()
        return self._to_identity_out(identity)

    async def revoke_channel_identity(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        identity_id: str,
    ) -> ChannelIdentityOut:
        identity = await session.get(CitizenChannelIdentityRecord, identity_id)
        if identity is None or identity.citizen_id != citizen.citizen_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Channel identity not found.")
        now = _utc_now()
        identity.verification_state = "REVOKED"
        identity.revoked_at = now
        identity.updated_at = now
        await record_audit_event(
            session,
            event_type="channel_identity_revoked",
            actor_ref=citizen.citizen_id,
            details={"identity_id": identity.identity_id, "channel": identity.channel},
        )
        await session.commit()
        return self._to_identity_out(identity)

    async def _authorized_conversations_for_citizen(
        self,
        session: AsyncSession,
        citizen_id: str,
    ) -> tuple[list[ConversationRecord], dict[str, CanonicalConversationLinkRecord]]:
        # 1. Verified channel identities ONLY (REVOKED / PENDING_VERIFICATION excluded!)
        verified_ids = (
            await session.execute(
                select(CitizenChannelIdentityRecord).where(
                    CitizenChannelIdentityRecord.citizen_id == citizen_id,
                    CitizenChannelIdentityRecord.verification_state == "VERIFIED",
                )
            )
        ).scalars().all()

        # 2. Direct portal messages owned by citizen_id
        msg_conv_ids = set(
            (
                await session.execute(
                    select(IntakeMessageRecord.conversation_id)
                    .where(IntakeMessageRecord.citizen_id == citizen_id)
                    .distinct()
                )
            )
            .scalars()
            .all()
        )

        # 3. Canonical links owned by citizen_id
        links = (
            await session.execute(
                select(CanonicalConversationLinkRecord).where(
                    CanonicalConversationLinkRecord.citizen_id == citizen_id
                )
            )
        ).scalars().all()
        link_by_conv = {lnk.conversation_id: lnk for lnk in links}

        # Filter conversations strictly
        all_convs = (
            await session.execute(select(ConversationRecord).order_by(ConversationRecord.updated_at.desc()))
        ).scalars().all()

        verified_tuples = {
            (vi.channel, vi.external_account_id, vi.external_participant_id)
            for vi in verified_ids
        }

        authorized: list[ConversationRecord] = []
        for conv in all_convs:
            if conv.conversation_id in msg_conv_ids or conv.conversation_id in link_by_conv:
                authorized.append(conv)
                continue
            if conv.channel == "web_portal" and conv.external_user_id == citizen_id:
                authorized.append(conv)
                continue
            acct, part = _parse_external_account(conv)
            if acct and part and (conv.channel, acct, part) in verified_tuples:
                authorized.append(conv)
                continue
            # Also check gmail:{acct}:{part} or telegram:{acct}:{part} prefix
            for ch, v_acct, v_part in verified_tuples:
                if conv.channel == ch and conv.external_chat_id == f"{ch}:{v_acct}:{v_part}":
                    authorized.append(conv)
                    break

        return authorized, link_by_conv

    async def list_citizen_conversations(
        self,
        session: AsyncSession,
        *,
        citizen_id: str,
        channel: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> CrossChannelConversationListResponse:
        self._check_rate_limit(f"list:{citizen_id}")
        convs, link_by_conv = await self._authorized_conversations_for_citizen(session, citizen_id)
        if channel:
            ch_clean = channel.strip().lower()
            convs = [c for c in convs if c.channel == ch_clean]
        total = len(convs)
        sliced = convs[offset : offset + limit]
        items: list[CrossChannelConversationSummary] = []
        for c in sliced:
            acct, _ = _parse_external_account(c)
            lnk = link_by_conv.get(c.conversation_id)
            items.append(
                CrossChannelConversationSummary(
                    conversation_id=c.conversation_id,
                    canonical_conversation_id=lnk.canonical_conversation_id if lnk else c.conversation_id,
                    channel=c.channel,
                    external_account_id=acct,
                    state=c.state,
                    draft_status=c.draft_status,
                    grievance_id=c.grievance_id,
                    preferred_language=c.preferred_language,
                    created_at=_ensure_utc(c.created_at) or _utc_now(),
                    updated_at=_ensure_utc(c.updated_at) or _utc_now(),
                )
            )
        return CrossChannelConversationListResponse(count=len(items), total=total, conversations=items)

    async def _resolve_authorized_group(
        self,
        session: AsyncSession,
        *,
        citizen_id: str,
        conversation_id: str,
    ) -> tuple[str, list[ConversationRecord]]:
        convs, link_by_conv = await self._authorized_conversations_for_citizen(session, citizen_id)
        auth_ids = {c.conversation_id for c in convs}
        if conversation_id not in auth_ids:
            # Check if conversation exists at all to return 403 vs 404
            exists = await session.get(ConversationRecord, conversation_id)
            if exists is not None:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You are not authorized to access this conversation.",
                )
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

        lnk = link_by_conv.get(conversation_id)
        canonical_id = lnk.canonical_conversation_id if lnk else conversation_id
        group_convs = [
            c
            for c in convs
            if (link_by_conv.get(c.conversation_id).canonical_conversation_id if c.conversation_id in link_by_conv else c.conversation_id) == canonical_id
        ]
        return canonical_id, group_convs

    async def get_unified_timeline(
        self,
        session: AsyncSession,
        *,
        citizen_id: str,
        conversation_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> UnifiedTimelineResponse:
        self._check_rate_limit(f"timeline:{citizen_id}")
        canonical_id, group_convs = await self._resolve_authorized_group(
            session, citizen_id=citizen_id, conversation_id=conversation_id
        )
        conv_ids = [c.conversation_id for c in group_convs]
        conv_channel = {c.conversation_id: c.channel for c in group_convs}
        grievance_id = next((c.grievance_id for c in group_convs if c.grievance_id), None)

        events: list[TimelineEventItem] = []

        msgs = (
            await session.execute(
                select(IntakeMessageRecord).where(IntakeMessageRecord.conversation_id.in_(conv_ids))
            )
        ).scalars().all()
        for m in msgs:
            is_ai = m.role == "assistant"
            events.append(
                TimelineEventItem(
                    event_id=m.message_id,
                    event_kind="assistant_response" if is_ai else "citizen_message",
                    source_channel=m.channel or conv_channel.get(m.conversation_id, "unknown"),
                    conversation_id=m.conversation_id,
                    timestamp=_ensure_utc(m.created_at),
                    is_ai_generated=is_ai,
                    is_system_generated=False,
                    content_summary=(m.corrected_transcript or m.original_text)[:1000],
                    untrusted=False,
                    metadata={"input_type": m.input_type, "processing_status": m.processing_status},
                )
            )

        evs = (
            await session.execute(
                select(EvidenceRecord).where(EvidenceRecord.conversation_id.in_(conv_ids))
            )
        ).scalars().all()
        ev_ids = [e.evidence_id for e in evs]
        ext_by_ev: dict[str, EvidenceExtractionRecord] = {}
        if ev_ids:
            for ex in (
                await session.execute(
                    select(EvidenceExtractionRecord).where(EvidenceExtractionRecord.evidence_id.in_(ev_ids))
                )
            ).scalars().all():
                ext_by_ev[ex.evidence_id] = ex

        for e in evs:
            ch = conv_channel.get(e.conversation_id, "unknown")
            events.append(
                TimelineEventItem(
                    event_id=e.evidence_id,
                    event_kind="evidence_upload",
                    source_channel=ch,
                    conversation_id=e.conversation_id,
                    timestamp=_ensure_utc(e.uploaded_at),
                    is_ai_generated=False,
                    is_system_generated=False,
                    content_summary=f"Uploaded {e.original_filename} ({e.detected_mime_type})",
                    untrusted=False,
                    metadata={"sha256_hash": e.sha256_hash, "processing_status": e.processing_status},
                )
            )
            ex = ext_by_ev.get(e.evidence_id)
            if ex is not None:
                events.append(
                    TimelineEventItem(
                        event_id=ex.extraction_id,
                        event_kind="evidence_extraction",
                        source_channel=ch,
                        conversation_id=e.conversation_id,
                        timestamp=_ensure_utc(ex.completed_at or ex.updated_at),
                        is_ai_generated=True,
                        is_system_generated=True,
                        content_summary=(ex.extracted_text or f"Extraction status: {ex.processing_status}")[:500],
                        untrusted=True,
                        metadata={"evidence_id": e.evidence_id, "extraction_status": ex.processing_status, "engine": ex.engine_name},
                    )
                )

        if grievance_id:
            g = await session.get(GrievanceRecord, grievance_id)
            if g is not None:
                events.append(
                    TimelineEventItem(
                        event_id=g.grievance_id,
                        event_kind="grievance_registered",
                        source_channel=g.originating_channel,
                        conversation_id=g.conversation_id,
                        timestamp=_ensure_utc(g.created_at),
                        is_ai_generated=False,
                        is_system_generated=True,
                        content_summary=f"Official grievance {g.grievance_id} registered ({g.status}).",
                        untrusted=False,
                    )
                )

        events.sort(key=lambda x: x.timestamp or datetime.min.replace(tzinfo=timezone.utc))
        total = len(events)
        paged = events[offset : offset + limit]
        await record_audit_event(
            session,
            event_type="cross_channel_timeline_accessed",
            conversation_id=conversation_id,
            grievance_id=grievance_id,
            actor_ref=citizen_id,
            details={"canonical_conversation_id": canonical_id, "event_count": len(paged)},
        )
        await session.commit()

        return UnifiedTimelineResponse(
            canonical_conversation_id=canonical_id,
            requested_conversation_id=conversation_id,
            grievance_id=grievance_id,
            channels_involved=sorted({c.channel for c in group_convs}),
            total=total,
            limit=limit,
            offset=offset,
            events=paged,
        )

    async def get_shared_context(
        self,
        session: AsyncSession,
        *,
        conversation_id: str,
        citizen_id: str | None = None,
        channel: str | None = None,
        external_account_id: str | None = None,
        external_participant_id: str | None = None,
    ) -> SharedContextResponse:
        resolved_cid = citizen_id
        if resolved_cid is None and channel and external_account_id and external_participant_id:
            part = external_participant_id.strip().lower() if channel == "gmail" else external_participant_id.strip()
            ident = (
                await session.execute(
                    select(CitizenChannelIdentityRecord).where(
                        CitizenChannelIdentityRecord.channel == channel.strip().lower(),
                        CitizenChannelIdentityRecord.external_account_id == external_account_id.strip(),
                        CitizenChannelIdentityRecord.external_participant_id == part,
                        CitizenChannelIdentityRecord.verification_state == "VERIFIED",
                    )
                )
            ).scalar_one_or_none()
            if ident is not None:
                resolved_cid = ident.citizen_id

        if resolved_cid:
            canonical_id, group_convs = await self._resolve_authorized_group(
                session, citizen_id=resolved_cid, conversation_id=conversation_id
            )
        else:
            conv = await session.get(ConversationRecord, conversation_id)
            if conv is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
            canonical_id = conv.conversation_id
            group_convs = [conv]

        conv_ids = [c.conversation_id for c in group_convs]
        conv_channel = {c.conversation_id: c.channel for c in group_convs}
        grievance_id = next((c.grievance_id for c in group_convs if c.grievance_id), None)

        msgs = (
            await session.execute(
                select(IntakeMessageRecord)
                .where(IntakeMessageRecord.conversation_id.in_(conv_ids), IntakeMessageRecord.role == "citizen")
                .order_by(IntakeMessageRecord.created_at.desc())
                .limit(20)
            )
        ).scalars().all()
        citizen_statements = [
            {
                "message_id": m.message_id,
                "source_channel": m.channel or conv_channel.get(m.conversation_id, "unknown"),
                "text": (m.corrected_transcript or m.original_text)[:1000],
                "timestamp": m.created_at.isoformat() if m.created_at else None,
            }
            for m in reversed(msgs)
        ]

        drafts = (
            await session.execute(
                select(GrievanceDraftRecord).where(GrievanceDraftRecord.conversation_id.in_(conv_ids))
            )
        ).scalars().all()
        ai_summaries = [
            {
                "draft_id": d.draft_id,
                "source_channel": conv_channel.get(d.conversation_id, "unknown"),
                "provisional_classification": json.loads(d.provisional_classification_json or "{}"),
                "structured_fields": json.loads(d.structured_grievance_json or "{}"),
                "ai_generated_unverified": True,
            }
            for d in drafts
        ]

        evs = (
            await session.execute(
                select(EvidenceRecord).where(EvidenceRecord.conversation_id.in_(conv_ids))
            )
        ).scalars().all()
        ext_by_ev: dict[str, EvidenceExtractionRecord] = {}
        if evs:
            for ex in (
                await session.execute(
                    select(EvidenceExtractionRecord).where(
                        EvidenceExtractionRecord.evidence_id.in_([e.evidence_id for e in evs])
                    )
                )
            ).scalars().all():
                ext_by_ev[ex.evidence_id] = ex

        ev_refs = [
            CrossChannelEvidenceRef(
                evidence_id=e.evidence_id,
                source_channel=conv_channel.get(e.conversation_id, "unknown"),
                conversation_id=e.conversation_id,
                file_name=e.original_filename,
                mime_type=e.detected_mime_type,
                sha256_hash=e.sha256_hash,
                processing_status=e.processing_status,
                extraction_status=ext_by_ev[e.evidence_id].processing_status if e.evidence_id in ext_by_ev else None,
                extracted_text_preview=(
                    ext_by_ev[e.evidence_id].extracted_text[:500]
                    if e.evidence_id in ext_by_ev and ext_by_ev[e.evidence_id].extracted_text
                    else None
                ),
                extracted_text_untrusted=True,
            )
            for e in evs
        ]

        return SharedContextResponse(
            citizen_id=resolved_cid,
            canonical_conversation_id=canonical_id,
            conversation_id=conversation_id,
            grievance_id=grievance_id,
            linked_channels=sorted({c.channel for c in group_convs}),
            verified_citizen_statements=citizen_statements,
            ai_generated_summaries=ai_summaries,
            extracted_evidence=ev_refs,
            officer_updates=[],
            confirmation_required_for_registration=True,
        )

    async def associate_to_conversation(
        self,
        session: AsyncSession,
        *,
        citizen_id: str,
        payload: AssociateConversationRequest,
    ) -> AssociateConversationResponse:
        self._check_rate_limit(f"assoc:{citizen_id}")
        convs, link_by_conv = await self._authorized_conversations_for_citizen(session, citizen_id)
        auth_by_id = {c.conversation_id: c for c in convs}

        if payload.source_conversation_id not in auth_by_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Source conversation is not owned by this verified citizen.",
            )

        target_conv: ConversationRecord | None = None
        if payload.target_conversation_id:
            if payload.target_conversation_id not in auth_by_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Target conversation is not owned by this verified citizen.",
                )
            target_conv = auth_by_id[payload.target_conversation_id]
        elif payload.grievance_id:
            matches = [c for c in convs if c.grievance_id == payload.grievance_id]
            if not matches:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="No authorized conversation found for the specified grievance_id.",
                )
            target_conv = matches[0]
        else:
            candidates = [c for c in convs if c.conversation_id != payload.source_conversation_id]
            if len(candidates) > 1:
                return AssociateConversationResponse(
                    associated=False,
                    clarification_required=True,
                    source_conversation_id=payload.source_conversation_id,
                    candidate_conversations=[
                        CrossChannelConversationSummary(
                            conversation_id=c.conversation_id,
                            canonical_conversation_id=(
                                link_by_conv[c.conversation_id].canonical_conversation_id
                                if c.conversation_id in link_by_conv
                                else c.conversation_id
                            ),
                            channel=c.channel,
                            state=c.state,
                            draft_status=c.draft_status,
                            grievance_id=c.grievance_id,
                            preferred_language=c.preferred_language,
                            created_at=_ensure_utc(c.created_at) or _utc_now(),
                            updated_at=_ensure_utc(c.updated_at) or _utc_now(),
                        )
                        for c in candidates[:10]
                    ],
                    message="Multiple existing conversations/grievances found; explicit citizen selection is required.",
                )
            if len(candidates) == 1:
                target_conv = candidates[0]
            else:
                return AssociateConversationResponse(
                    associated=False,
                    clarification_required=False,
                    source_conversation_id=payload.source_conversation_id,
                    message="No other conversation available to associate.",
                )

        assert target_conv is not None
        target_lnk = link_by_conv.get(target_conv.conversation_id)
        canonical_id = target_lnk.canonical_conversation_id if target_lnk else target_conv.conversation_id
        now = _utc_now()

        if target_lnk is None:
            session.add(
                CanonicalConversationLinkRecord(
                    link_id=f"clink-{uuid.uuid4().hex[:12]}",
                    canonical_conversation_id=canonical_id,
                    conversation_id=target_conv.conversation_id,
                    citizen_id=citizen_id,
                    grievance_id=target_conv.grievance_id,
                    association_method="explicit_citizen_selection",
                    associated_by_ref=citizen_id,
                    created_at=now,
                )
            )

        src_lnk = link_by_conv.get(payload.source_conversation_id)
        if src_lnk is None:
            session.add(
                CanonicalConversationLinkRecord(
                    link_id=f"clink-{uuid.uuid4().hex[:12]}",
                    canonical_conversation_id=canonical_id,
                    conversation_id=payload.source_conversation_id,
                    citizen_id=citizen_id,
                    grievance_id=target_conv.grievance_id,
                    association_method="explicit_citizen_selection",
                    associated_by_ref=citizen_id,
                    created_at=now,
                )
            )
        else:
            src_lnk.canonical_conversation_id = canonical_id
            src_lnk.grievance_id = target_conv.grievance_id or src_lnk.grievance_id

        await record_audit_event(
            session,
            event_type="cross_channel_conversation_associated",
            conversation_id=payload.source_conversation_id,
            grievance_id=target_conv.grievance_id,
            actor_ref=citizen_id,
            details={
                "canonical_conversation_id": canonical_id,
                "target_conversation_id": target_conv.conversation_id,
            },
        )
        await session.commit()

        return AssociateConversationResponse(
            associated=True,
            clarification_required=False,
            canonical_conversation_id=canonical_id,
            source_conversation_id=payload.source_conversation_id,
            target_conversation_id=target_conv.conversation_id,
            grievance_id=target_conv.grievance_id,
            message="Conversations explicitly associated under canonical case without altering source records.",
        )
