"""Unified Evidence Management Service with quarantine, SHA-256, and access control."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import re
import uuid
from collections.abc import Collection
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.admin_dashboard.authz import DISTRICT_ADMIN_ROLES, RESTRICTED_DOMAINS
from app.db.models import EvidenceAccessLog, EvidenceRecord
from app.evidence.scanner import MalwareScanner
from app.storage.base import PrivateObjectStorage

try:
    from app.storage.base import QuarantineCapableStorage  # type: ignore[attr-defined]
except ImportError:  # pragma: no cover - defensive fallback before adapter lands
    QuarantineCapableStorage = None  # type: ignore[assignment,misc]

logger = logging.getLogger(__name__)

_AUTHORIZED_STAFF_ROLES: frozenset[str] = frozenset(
    {
        "admin",
        "district_admin",
        "cybercrime_admin",
        "online_fraud_admin",
        "women_safety_admin",
        "child_safety_admin",
        "supervisor",
        "intake_officer",
        "investigator",
        "restricted_specialist",
        "auditor",
    }
)
_KNOWN_QUARANTINE_STATUSES: frozenset[str] = frozenset(
    {"infected", "rejected", "unverified", "scanner_unavailable"}
)
_DISCARD_ON_SCAN_STATUSES: frozenset[str] = frozenset({"infected", "rejected"})
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")
_UNSAFE_FILENAME_CHARS_RE = re.compile(r"[^A-Za-z0-9._-]")
_MAX_SANITIZED_FILENAME_LEN = 180


def sanitize_evidence_filename(raw_filename: str | None) -> str:
    """Sanitize untrusted upload filename for display metadata only (never used in storage keys)."""
    if not raw_filename:
        return "attachment.bin"
    normalized = str(raw_filename).replace("\\", "/")
    cleaned = os.path.basename(normalized)
    cleaned = _CONTROL_CHARS_RE.sub("", cleaned)
    cleaned = _UNSAFE_FILENAME_CHARS_RE.sub("_", cleaned)
    cleaned = cleaned.lstrip("._")
    if not cleaned:
        return "attachment.bin"
    if len(cleaned) > _MAX_SANITIZED_FILENAME_LEN:
        stem, ext = os.path.splitext(cleaned)
        if ext and len(ext) <= 16:
            cleaned = f"{stem[: _MAX_SANITIZED_FILENAME_LEN - len(ext)]}{ext}"
        else:
            cleaned = cleaned[:_MAX_SANITIZED_FILENAME_LEN]
        cleaned = cleaned.lstrip("._")
    return cleaned or "attachment.bin"


def _is_quarantine_capable(storage: Any) -> bool:
    if QuarantineCapableStorage is not None and isinstance(storage, QuarantineCapableStorage):
        return True
    return all(
        callable(getattr(storage, name, None))
        for name in (
            "put_quarantine_object",
            "promote_quarantined_object",
            "discard_quarantined_object",
            "rollback_promoted_object",
        )
    )


class EvidenceSecurityError(PermissionError):
    """Raised when an unauthorized role/actor attempts to access evidence."""


class EvidenceQuarantineError(ValueError):
    """Raised when an uploaded file fails validation or malware scanning."""


class EvidenceService:
    """Handles secure evidence ingestion, metadata persistence, and scoped access."""

    def __init__(
        self,
        storage: PrivateObjectStorage,
        scanner: MalwareScanner | None = None,
        audit_session_factory: async_sessionmaker[AsyncSession] | None = None,
    ) -> None:
        self._storage = storage
        self._scanner = scanner or MalwareScanner()
        self._audit_session_factory = audit_session_factory

    async def rollback_stored_object(self, storage_key: str) -> None:
        """Compensating cleanup for callers when DB commit fails after promotion/storage."""
        if not storage_key or storage_key.startswith("quarantine/"):
            return
        rollback_fn = getattr(self._storage, "rollback_promoted_object", None)
        if callable(rollback_fn):
            await rollback_fn(storage_key)

    async def _discard_quarantine_safe(self, opaque_id: str) -> None:
        discard_fn = getattr(self._storage, "discard_quarantined_object", None)
        if not callable(discard_fn):
            return
        try:
            await discard_fn(opaque_id)
        except Exception as exc:
            logger.warning("Failed to discard quarantine object '%s': %s", opaque_id, type(exc).__name__)

    async def _record_access_audit(
        self,
        session: AsyncSession,
        *,
        evidence_id: str,
        actor_id: str,
        actor_role: str,
        action: str,
        allowed: bool,
        reason: str | None,
    ) -> None:
        """Persist access audit durably via independent session when configured."""
        safe_reason = reason[:255] if reason else None
        if self._audit_session_factory is not None:
            try:
                async with self._audit_session_factory() as audit_session:
                    audit_session.add(
                        EvidenceAccessLog(
                            evidence_id=evidence_id,
                            actor_id=actor_id,
                            actor_role=actor_role,
                            action=action,
                            allowed=allowed,
                            reason=safe_reason,
                        )
                    )
                    await audit_session.commit()
                return
            except IntegrityError:
                # Caller record may not yet be committed, or evidence_id does not exist.
                logger.warning(
                    "Independent audit commit hit FK constraint for evidence_id=%s; falling back to caller session.",
                    evidence_id,
                )
        session.add(
            EvidenceAccessLog(
                evidence_id=evidence_id,
                actor_id=actor_id,
                actor_role=actor_role,
                action=action,
                allowed=allowed,
                reason=safe_reason,
            )
        )
        await session.flush()

    async def ingest_evidence(
        self,
        session: AsyncSession,
        *,
        conversation_id: str,
        draft_id: str,
        evidence_type: str,
        original_filename: str,
        mime_type: str,
        data: bytes,
        telegram_message_id: str | None = None,
        telegram_file_id: str | None = None,
        uploaded_by_ref: str | None = None,
        access_scope: str = "intake_officer",
    ) -> EvidenceRecord:
        """Quarantine -> scan -> SHA-256 verification -> atomic promote -> DB persist -> rollback on failure."""
        evidence_id = f"ev-{uuid.uuid4().hex[:12]}"
        sanitized_filename = sanitize_evidence_filename(original_filename)
        sha256_hash = hashlib.sha256(data).hexdigest()

        quarantine_capable = _is_quarantine_capable(self._storage)
        opaque_quarantine_id = f"q_{uuid.uuid4().hex}"
        quarantine_written = False
        quarantine_discarded = False

        # Stage 1: Quarantine isolated write (when backend supports physical quarantine and payload is non-empty)
        if quarantine_capable and data:
            q_id, q_size, q_sha256 = await self._storage.put_quarantine_object(
                data,
                max_bytes=max(len(data), 1),
            )
            opaque_quarantine_id = q_id
            quarantine_written = True
            if q_size != len(data) or not hmac.compare_digest(q_sha256.lower(), sha256_hash.lower()):
                await self._discard_quarantine_safe(opaque_quarantine_id)
                quarantine_discarded = True
                quarantined = EvidenceRecord(
                    evidence_id=evidence_id,
                    draft_id=draft_id,
                    conversation_id=conversation_id,
                    original_filename=sanitized_filename,
                    detected_mime_type=mime_type,
                    file_size=len(data),
                    sha256_hash=sha256_hash,
                    storage_object_key=f"quarantine/{opaque_quarantine_id}",
                    telegram_message_id=telegram_message_id,
                    telegram_file_id=telegram_file_id,
                    uploaded_by_ref=uploaded_by_ref,
                    malware_scan_status="rejected",
                    processing_status="quarantined",
                    evidence_type=evidence_type,
                    access_scope="restricted_specialist",
                )
                session.add(quarantined)
                await session.flush()
                raise EvidenceQuarantineError("Quarantined payload integrity verification failed.")

        # Stage 2: Scan (fail-closed)
        try:
            scan_result = await self._scanner.scan(data, mime_type=mime_type)
        except BaseException:
            if quarantine_written and not quarantine_discarded:
                await self._discard_quarantine_safe(opaque_quarantine_id)
            raise

        is_verified_clean = (
            scan_result.clean is True
            and scan_result.status == "clean"
            and getattr(scan_result, "antivirus_verified", False) is True
        )

        if not is_verified_clean:
            effective_status = (
                scan_result.status
                if scan_result.status in _KNOWN_QUARANTINE_STATUSES
                else "unverified"
            )
            if quarantine_written and effective_status in _DISCARD_ON_SCAN_STATUSES:
                await self._discard_quarantine_safe(opaque_quarantine_id)
                quarantine_discarded = True

            quarantined = EvidenceRecord(
                evidence_id=evidence_id,
                draft_id=draft_id,
                conversation_id=conversation_id,
                original_filename=sanitized_filename,
                detected_mime_type=mime_type,
                file_size=len(data),
                sha256_hash=sha256_hash,
                storage_object_key=f"quarantine/{opaque_quarantine_id}",
                telegram_message_id=telegram_message_id,
                telegram_file_id=telegram_file_id,
                uploaded_by_ref=uploaded_by_ref,
                malware_scan_status=effective_status,
                processing_status="quarantined",
                evidence_type=evidence_type,
                access_scope="restricted_specialist",
            )
            try:
                session.add(quarantined)
                await session.flush()
            except BaseException:
                if quarantine_written and not quarantine_discarded:
                    await self._discard_quarantine_safe(opaque_quarantine_id)
                raise
            raise EvidenceQuarantineError(
                scan_result.reason or f"File failed security verification (status={effective_status})."
            )

        # Stage 3 & 4: SHA-256 verification & atomic promotion using opaque key (no filename / no dedup)
        target_key = f"ev_{uuid.uuid4().hex}"
        if quarantine_capable and quarantine_written:
            try:
                stored_key = await self._storage.promote_quarantined_object(
                    opaque_quarantine_id=opaque_quarantine_id,
                    target_key=target_key,
                    expected_sha256=sha256_hash,
                )
            except BaseException:
                await self._discard_quarantine_safe(opaque_quarantine_id)
                raise
        else:
            stored_key = await self._storage.put_object(
                target_key,
                data,
                content_type=mime_type,
            )

        # Stage 5 & 6: DB persist with rollback compensation on failure
        record = EvidenceRecord(
            evidence_id=evidence_id,
            draft_id=draft_id,
            conversation_id=conversation_id,
            original_filename=sanitized_filename,
            detected_mime_type=mime_type,
            file_size=len(data),
            sha256_hash=sha256_hash,
            storage_object_key=stored_key,
            telegram_message_id=telegram_message_id,
            telegram_file_id=telegram_file_id,
            uploaded_by_ref=uploaded_by_ref,
            malware_scan_status="clean",
            processing_status="stored",
            evidence_type=evidence_type,
            access_scope=access_scope,
            retention_metadata="STANDARD_CASE_RETENTION",
        )
        try:
            session.add(record)
            await session.flush()
        except BaseException:
            try:
                await self.rollback_stored_object(stored_key)
            except Exception as rollback_exc:
                logger.error(
                    "Rollback compensation failed for storage key '%s': %s",
                    stored_key,
                    type(rollback_exc).__name__,
                )
            raise
        return record

    async def attach_derived_artifact(
        self,
        session: AsyncSession,
        evidence_id: str,
        *,
        artifact_type: str,
        payload: dict[str, Any],
    ) -> None:
        """Store OCR/transcript/translation separately without mutating original evidence."""
        rec = await session.get(EvidenceRecord, evidence_id)
        if rec is None:
            return
        artifacts = json.loads(rec.derived_artifacts_json) if rec.derived_artifacts_json else {}
        artifacts[artifact_type] = payload
        rec.derived_artifacts_json = json.dumps(artifacts, ensure_ascii=False)
        await session.flush()

    async def link_draft_evidence_to_grievance(
        self,
        session: AsyncSession,
        *,
        draft_id: str,
        grievance_id: str,
        restricted: bool = False,
    ) -> list[str]:
        """Bind only antivirus-clean stored evidence for a draft to the newly registered grievance."""
        stmt = select(EvidenceRecord).where(
            EvidenceRecord.draft_id == draft_id,
            EvidenceRecord.processing_status == "stored",
            EvidenceRecord.malware_scan_status == "clean",
        )
        records = (await session.execute(stmt)).scalars().all()
        ids = [r.evidence_id for r in records]
        if ids:
            values: dict[str, Any] = {"grievance_id": grievance_id}
            if restricted:
                values["access_scope"] = "restricted_specialist"
            await session.execute(
                update(EvidenceRecord)
                .where(EvidenceRecord.evidence_id.in_(ids))
                .values(**values)
            )
            await session.flush()
        return ids

    async def request_signed_access(
        self,
        session: AsyncSession,
        *,
        evidence_id: str,
        actor_id: str,
        actor_role: str,
        sensitive_clearance: bool = False,
        expires_in_seconds: int = 300,
        grievance_domain: str | None = None,
        sensitivity_flag: bool = False,
        allowed_domains: Collection[str] | None = None,
        assigned_officer_id: str | None = None,
        is_citizen_owner: bool = False,
    ) -> str:
        """Enforce role/domain/ownership/clearance permissions, audit durably, and return a signed URL."""
        rec = await session.get(EvidenceRecord, evidence_id)
        if (
            rec is None
            or rec.processing_status != "stored"
            or rec.malware_scan_status != "clean"
        ):
            await self._record_access_audit(
                session,
                evidence_id=evidence_id,
                actor_id=actor_id,
                actor_role=actor_role,
                action="signed_url_request",
                allowed=False,
                reason="Evidence not found, unverified, or quarantined.",
            )
            raise EvidenceSecurityError("Evidence is unavailable or quarantined.")

        role = (actor_role or "").strip().lower()
        norm_domain = (
            grievance_domain.strip().upper()
            if grievance_domain and grievance_domain.strip()
            else None
        )
        norm_allowed_domains = (
            {str(d).strip().upper() for d in allowed_domains if d and str(d).strip()}
            if allowed_domains is not None
            else None
        )
        is_verified_citizen_owner = bool(
            role == "citizen"
            and is_citizen_owner is True
            and actor_id
            and rec.uploaded_by_ref
            and actor_id == rec.uploaded_by_ref
        )
        is_restricted = bool(
            sensitivity_flag
            or (norm_domain in RESTRICTED_DOMAINS)
            or rec.access_scope == "restricted_specialist"
        )
        is_private = rec.access_scope == "private"

        allowed = False
        deny_reason: str | None = None

        if role == "citizen":
            if not is_verified_citizen_owner:
                deny_reason = "Citizen actor is not the verified owner of this evidence."
            elif is_restricted:
                deny_reason = (
                    "Restricted or sensitive evidence requires specialist role or explicit policy approval."
                )
            else:
                allowed = True
        elif role not in _AUTHORIZED_STAFF_ROLES:
            deny_reason = "Insufficient role for evidence access."
        elif norm_domain is not None and norm_allowed_domains is not None and norm_domain not in norm_allowed_domains:
            deny_reason = "Actor domain scope does not permit access to this grievance domain."
        elif is_private and not (
            role == "restricted_specialist"
            or (role in DISTRICT_ADMIN_ROLES and bool(sensitive_clearance))
            or (assigned_officer_id is not None and assigned_officer_id == actor_id)
        ):
            deny_reason = "Private evidence scope requires owner, assigned officer, or cleared specialist/admin."
        elif is_restricted and not (
            role == "restricted_specialist" or bool(sensitive_clearance)
        ):
            deny_reason = "Restricted evidence requires specialist role or sensitive clearance."
        elif role == "investigator" and assigned_officer_id is not None and assigned_officer_id != actor_id:
            deny_reason = "Investigator is not assigned to this case."
        else:
            allowed = True

        await self._record_access_audit(
            session,
            evidence_id=evidence_id,
            actor_id=actor_id,
            actor_role=actor_role,
            action="signed_url_request",
            allowed=allowed,
            reason=None if allowed else deny_reason,
        )

        if not allowed:
            raise EvidenceSecurityError("Unauthorized evidence access attempt.")

        if hasattr(self._storage, "create_signed_download_url"):
            return await self._storage.create_signed_download_url(
                rec.storage_object_key,
                expires_in_seconds=expires_in_seconds,
            )
        return self._storage.generate_signed_url(
            rec.storage_object_key,
            actor_id=actor_id,
            expires_in_seconds=expires_in_seconds,
        )
