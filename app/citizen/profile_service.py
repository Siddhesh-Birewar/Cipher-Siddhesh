"""Citizen profile persistence and completeness validation."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.citizen.schemas import CitizenProfileOut
from app.db.models import CitizenProfileRecord


def to_profile_out(record: CitizenProfileRecord) -> CitizenProfileOut:
    name_clean = (record.full_name or "").strip() or None
    email_clean = (record.email or "").strip()
    missing_parts: list[str] = []
    if not name_clean:
        missing_parts.append("full_name")
    if not email_clean:
        missing_parts.append("email")
    profile_complete = len(missing_parts) == 0
    profile_issue = None
    if not profile_complete:
        profile_issue = (
            "Your authenticated account profile is missing required identity details "
            f"({', '.join(missing_parts)}). Please update your account profile before starting grievance intake."
        )
    return CitizenProfileOut(
        citizen_id=record.citizen_id,
        auth_provider=record.auth_provider,
        full_name=name_clean,
        email=email_clean,
        email_verified=bool(record.email_verified),
        account_identity_ref=record.account_identity_ref,
        preferred_language=record.preferred_language,
        profile_complete=profile_complete,
        profile_issue=profile_issue,
    )


async def get_or_create_citizen_profile(
    session: AsyncSession,
    *,
    auth_provider: str,
    auth_subject: str,
    email: str,
    email_verified: bool,
    full_name: str | None = None,
    account_identity_ref: str | None = None,
    preferred_language: str = "English",
) -> CitizenProfileRecord:
    subject_norm = auth_subject.strip().lower()
    email_norm = email.strip().lower()
    stmt = select(CitizenProfileRecord).where(CitizenProfileRecord.auth_subject == subject_norm)
    record = (await session.execute(stmt)).scalar_one_or_none()
    if record is None:
        record = CitizenProfileRecord(
            citizen_id=f"cit-{uuid.uuid4().hex[:12]}",
            auth_provider=auth_provider,
            auth_subject=subject_norm,
            full_name=(full_name or "").strip() or None,
            email=email_norm,
            email_verified=bool(email_verified),
            account_identity_ref=account_identity_ref or f"{auth_provider}:{subject_norm}",
            preferred_language=preferred_language or "English",
        )
        session.add(record)
        await session.flush()
    else:
        record.email = email_norm
        record.email_verified = bool(email_verified)
        if full_name is not None and full_name.strip():
            record.full_name = full_name.strip()
        if preferred_language:
            record.preferred_language = preferred_language
        await session.flush()
    return record
