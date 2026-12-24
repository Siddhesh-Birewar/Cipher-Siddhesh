"""Server-side Citizen Portal authentication, ALTCHA PoW verification, and isolated profile management."""

import base64
import json
import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import altcha
import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.citizen.auth import fetch_supabase_user
from app.config import Settings
from app.db.models import AltchaConsumedChallengeRecord, CitizenPortalProfileRecord
from app.governance.security import record_audit_event

router = APIRouter(prefix="/api/v1/citizen/auth", tags=["citizen-portal-auth"])

_GEO_PATH = Path(__file__).resolve().parent / "geo_data.json"
_ALLOWED_GENDERS = {"Male", "Female", "Transgender"}
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_HTML_TAG_RE = re.compile(r"<[^>]+>")


@lru_cache(maxsize=1)
def load_geo_data() -> dict[str, Any]:
    return json.loads(_GEO_PATH.read_text(encoding="utf-8"))


async def _get_session(request: Request):
    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        yield session


class PortalRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=160)
    gender: str = Field(..., min_length=1, max_length=32)
    address: str = Field(..., min_length=1, max_length=500)
    country_code: str = Field(default="IN", min_length=2, max_length=2)
    state_code: str | None = Field(default=None, max_length=16)
    district_code: str | None = Field(default=None, max_length=64)
    postal_code: str = Field(..., min_length=1, max_length=20)
    mobile_number: str = Field(..., min_length=6, max_length=24)
    secondary_phone: str | None = Field(default=None, max_length=24)
    email: str = Field(..., min_length=3, max_length=254)
    altcha_payload: str = Field(..., min_length=1, max_length=8192)


class PortalProfileUpdateRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=160)
    gender: str = Field(..., min_length=1, max_length=32)
    address: str = Field(..., min_length=1, max_length=500)
    country_code: str = Field(default="IN", min_length=2, max_length=2)
    state_code: str | None = Field(default=None, max_length=16)
    district_code: str | None = Field(default=None, max_length=64)
    postal_code: str = Field(..., min_length=1, max_length=20)
    mobile_number: str = Field(..., min_length=6, max_length=24)
    secondary_phone: str | None = Field(default=None, max_length=24)


class ResendActivationRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)


def _normalize_phone(raw: str, country: dict[str, Any], *, required: bool) -> tuple[bool, str | None, str | None]:
    cleaned = re.sub(r"[\s().-]+", "", (raw or "").strip())
    if not cleaned:
        if required:
            return False, None, "Mobile number is required."
        return True, None, None

    cc = country["code"]
    dial = country.get("dial_code", "+")
    if cc == "IN":
        m = re.match(r"^(?:\+?91)?([6-9]\d{9})$", cleaned)
        if not m:
            return False, None, "Enter a valid 10-digit Indian mobile number starting with 6–9."
        return True, f"+91{m.group(1)}", None

    digits = cleaned.lstrip("+")
    if not digits.isdigit() or len(digits) < 7 or len(digits) > 15:
        return False, None, "Enter a valid international phone number (7–15 digits)."
    if cleaned.startswith("+"):
        return True, f"+{digits}", None
    dial_digits = dial.lstrip("+")
    if dial_digits and not digits.startswith(dial_digits):
        return True, f"+{dial_digits}{digits}", None
    return True, f"+{digits}", None


def validate_portal_profile_fields(payload: PortalRegisterRequest | PortalProfileUpdateRequest) -> dict[str, Any]:
    """Validate all registration/profile fields and return normalized dict or raise 422 with field_errors."""
    geo = load_geo_data()
    countries_by_code = {c["code"]: c for c in geo["countries"]}
    states_by_code = {s["code"]: s for s in geo["india_states"]}

    errors: dict[str, str] = {}

    full_name = re.sub(r"\s+", " ", (payload.full_name or "").strip())
    if len(full_name) < 2 or len(full_name) > 120 or _HTML_TAG_RE.search(full_name):
        errors["full_name"] = "Please enter your full name (2–120 characters)."

    gender = (payload.gender or "").strip()
    if gender not in _ALLOWED_GENDERS:
        errors["gender"] = "Please select Male, Female, or Transgender."

    address = re.sub(r"\s+", " ", (payload.address or "").strip())
    if len(address) < 5 or len(address) > 400 or _HTML_TAG_RE.search(address):
        errors["address"] = "Please enter your residential address (at least 5 characters)."

    country_code = (payload.country_code or "IN").strip().upper()
    country = countries_by_code.get(country_code)
    if not country:
        errors["country_code"] = "Please select a valid country."
        country = countries_by_code["IN"]

    state_code = (payload.state_code or "").strip().upper() or None
    district_code = (payload.district_code or "").strip() or None
    postal_code = (payload.postal_code or "").strip()

    if country_code == "IN":
        state_obj = states_by_code.get(state_code or "")
        if not state_obj:
            errors["state_code"] = "Please select an Indian State or Union Territory."
        elif not district_code or district_code not in state_obj["districts"]:
            errors["district_code"] = "Please select a valid district for the chosen state."
        if not re.match(r"^[1-9][0-9]{5}$", postal_code):
            errors["postal_code"] = "Enter a valid 6-digit Indian PIN code."
    else:
        state_code = None
        district_code = None
        if not re.match(country["postal_regex"], postal_code):
            errors["postal_code"] = f"Enter a valid {country['postal_label']} for {country['name']}."

    ok_mob, norm_mob, mob_err = _normalize_phone(payload.mobile_number, country, required=True)
    if not ok_mob and mob_err:
        errors["mobile_number"] = mob_err

    sec_raw = (payload.secondary_phone or "").strip()
    norm_sec: str | None = None
    if sec_raw:
        sec_clean = re.sub(r"[\s().-]+", "", sec_raw)
        if not re.match(r"^\+?[0-9]{6,15}$", sec_clean):
            errors["secondary_phone"] = "Enter a valid secondary/landline phone number (6–15 digits)."
        else:
            norm_sec = sec_clean

    email_norm: str | None = None
    if isinstance(payload, PortalRegisterRequest):
        email_norm = (payload.email or "").strip().lower()
        if not _EMAIL_RE.match(email_norm):
            errors["email"] = "Please enter a valid email address."

    if errors:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": "Please correct the highlighted registration fields.", "field_errors": errors},
        )

    return {
        "full_name": full_name,
        "gender": gender,
        "address": address,
        "country_code": country_code,
        "state_code": state_code,
        "district_code": district_code,
        "postal_code": postal_code,
        "mobile_number": norm_mob,
        "secondary_phone": norm_sec,
        **({"email": email_norm} if email_norm is not None else {}),
    }


def _decode_altcha_challenge(payload: str) -> tuple[str, datetime]:
    try:
        padded = payload + "=" * (-len(payload) % 4)
        obj = json.loads(base64.b64decode(padded.encode("utf-8")).decode("utf-8"))
        challenge = str(obj.get("challenge") or "").strip()
        if not challenge:
            raise ValueError("Missing challenge")
        salt = str(obj.get("salt") or "")
        exp_ts: datetime | None = None
        m = re.search(r"expires=(\d+)", salt)
        if m:
            exp_ts = datetime.fromtimestamp(int(m.group(1)), tz=timezone.utc)
        return challenge, exp_ts or (datetime.now(timezone.utc) + timedelta(minutes=10))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": "Invalid ALTCHA verification payload.", "field_errors": {"altcha_payload": "Invalid verification payload."}},
        ) from exc


async def verify_and_consume_altcha(
    session: AsyncSession,
    payload: str,
    settings: Settings,
) -> None:
    hmac_key = settings.get_altcha_hmac_key()
    if not hmac_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ALTCHA verification is not configured on the server.",
        )

    ok, err = altcha.verify_solution_v1(payload, hmac_key, check_expires=True)
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "ALTCHA verification failed or expired. Please complete the verification again.",
                "field_errors": {"altcha_payload": err or "ALTCHA verification failed or expired."},
            },
        )

    challenge, expires_at = _decode_altcha_challenge(payload)
    now = datetime.now(timezone.utc)
    await session.execute(
        delete(AltchaConsumedChallengeRecord).where(AltchaConsumedChallengeRecord.expires_at < now)
    )
    existing = await session.scalar(
        select(AltchaConsumedChallengeRecord).where(AltchaConsumedChallengeRecord.challenge == challenge)
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "This ALTCHA verification has already been used. Please solve a fresh challenge.",
                "field_errors": {"altcha_payload": "Challenge already consumed. Please retry."},
            },
        )

    session.add(
        AltchaConsumedChallengeRecord(
            challenge=challenge,
            expires_at=expires_at,
            consumed_at=now,
        )
    )


def _profile_to_dict(rec: CitizenPortalProfileRecord, email: str | None = None) -> dict[str, Any]:
    return {
        "auth_user_id": rec.auth_user_id,
        "email": email,
        "full_name": rec.full_name,
        "gender": rec.gender,
        "address": rec.address,
        "country_code": rec.country_code,
        "state_code": rec.state_code,
        "district_code": rec.district_code,
        "postal_code": rec.postal_code,
        "mobile_number": rec.mobile_number,
        "secondary_phone": rec.secondary_phone,
        "profile_status": rec.profile_status,
        "mobile_verified": False,
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
        "updated_at": rec.updated_at.isoformat() if rec.updated_at else None,
    }


@router.get("/geo")
async def get_geo_dataset() -> dict[str, Any]:
    """Return the versioned countries and Indian States/UTs + Districts dataset."""
    return load_geo_data()


@router.get("/altcha/challenge")
async def get_altcha_challenge(request: Request) -> dict[str, Any]:
    """Generate a fresh server-signed ALTCHA proof-of-work challenge."""
    settings: Settings = request.app.state.settings
    hmac_key = settings.get_altcha_hmac_key()
    if not hmac_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ALTCHA verification is not configured on the server.",
        )

    expires = datetime.now(timezone.utc) + timedelta(seconds=settings.altcha_challenge_ttl_seconds)
    ch = altcha.create_challenge_v1(
        altcha.ChallengeOptionsV1(
            hmac_key=hmac_key,
            max_number=settings.altcha_max_number,
            expires=expires,
        )
    )
    return {
        "algorithm": ch.algorithm,
        "challenge": ch.challenge,
        "maxnumber": ch.max_number,
        "salt": ch.salt,
        "signature": ch.signature,
    }


@router.post("/register", status_code=status.HTTP_202_ACCEPTED)
async def register_citizen_portal_account(
    payload: PortalRegisterRequest,
    request: Request,
    session: AsyncSession = Depends(_get_session),
) -> dict[str, Any]:
    """Verify ALTCHA, validate registration fields, create Supabase Auth account via Admin API, and persist profile."""
    settings: Settings = request.app.state.settings
    await verify_and_consume_altcha(session, payload.altcha_payload, settings)
    cleaned = validate_portal_profile_fields(payload)

    supabase_url = (settings.supabase_url or "").rstrip("/")
    service_key = settings.get_supabase_secret_key()
    if not supabase_url or not service_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase Auth administration is not configured on the backend.",
        )

    redirect_to = f"{settings.portal_base_url.rstrip('/')}/#/portal/auth/activate"
    invite_url = f"{supabase_url}/auth/v1/invite"
    headers = {
        "Authorization": f"Bearer {service_key}",
        "apikey": service_key,
        "Content-Type": "application/json",
    }
    invite_body = {
        "email": cleaned["email"],
        "data": {
            "full_name": cleaned["full_name"],
            "portal_channel": "web_portal",
        },
    }

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            invite_url,
            params={"redirect_to": redirect_to},
            headers=headers,
            json=invite_body,
        )

    if resp.status_code in (200, 201):
        user_data = resp.json()
        user_id = str(user_data.get("id") or "")
        if not user_id:
            raise HTTPException(status_code=502, detail="Supabase Auth did not return a user ID.")

        existing_prof = await session.scalar(
            select(CitizenPortalProfileRecord).where(CitizenPortalProfileRecord.auth_user_id == user_id)
        )
        if existing_prof is None:
            session.add(
                CitizenPortalProfileRecord(
                    auth_user_id=user_id,
                    full_name=cleaned["full_name"],
                    gender=cleaned["gender"],
                    address=cleaned["address"],
                    country_code=cleaned["country_code"],
                    state_code=cleaned["state_code"],
                    district_code=cleaned["district_code"],
                    postal_code=cleaned["postal_code"],
                    mobile_number=cleaned["mobile_number"],
                    secondary_phone=cleaned["secondary_phone"],
                    profile_status="PENDING_ACTIVATION",
                )
            )
        await record_audit_event(
            session,
            event_type="citizen_portal_registration_initiated",
            actor_ref=user_id,
            details={"country_code": cleaned["country_code"], "profile_status": "PENDING_ACTIVATION"},
        )
        await session.commit()
        return {
            "status": "pending_activation",
            "message": "Registration received. An account activation link has been sent to your email address.",
            "email": cleaned["email"],
        }

    # Privacy-preserving response for existing emails (do not leak account existence)
    if resp.status_code in (400, 422):
        await session.commit()
        return {
            "status": "pending_activation",
            "message": "If this email is eligible, an account activation link has been sent. If you already activated your account, please sign in or use Forgot Password.",
            "email": cleaned["email"],
        }

    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="Unable to send activation email right now. Please try again shortly.",
    )


@router.post("/resend-activation")
async def resend_activation_email(
    payload: ResendActivationRequest,
    request: Request,
) -> dict[str, str]:
    """Privacy-preserving resend of account activation link for unconfirmed accounts."""
    settings: Settings = request.app.state.settings
    email = (payload.email or "").strip().lower()
    if not _EMAIL_RE.match(email):
        raise HTTPException(status_code=422, detail="Please enter a valid email address.")

    supabase_url = (settings.supabase_url or "").rstrip("/")
    service_key = settings.get_supabase_secret_key()
    if supabase_url and service_key:
        redirect_to = f"{settings.portal_base_url.rstrip('/')}/#/portal/auth/activate"
        headers = {
            "Authorization": f"Bearer {service_key}",
            "apikey": service_key,
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            await client.post(
                f"{supabase_url}/auth/v1/invite",
                params={"redirect_to": redirect_to},
                headers=headers,
                json={"email": email},
            )

    return {
        "status": "sent_if_eligible",
        "message": "If an unactivated account exists for this email, a new activation link has been sent.",
    }


async def _require_supabase_bearer(
    request: Request,
    authorization: str | None = Header(default=None, alias="Authorization"),
    session: AsyncSession = Depends(_get_session),
) -> dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token.")
    settings = request.app.state.settings
    if getattr(settings, "is_local_auth_allowed", lambda: False)():
        from app.local_auth.service import verify_local_access_token

        verified = await verify_local_access_token(session, token, settings)
        u = verified["user"]
        return {
            "id": str(u["user_id"]),
            "email": str(u["email"]),
            "email_confirmed_at": "local-dev",
            "user_metadata": {"full_name": str(u["full_name"]), "role": str(u["role"])},
            "_local_auth": True,
        }
    return await fetch_supabase_user(token, settings)


@router.post("/activate-complete")
async def complete_account_activation(
    request: Request,
    user_data: dict[str, Any] = Depends(_require_supabase_bearer),
    session: AsyncSession = Depends(_get_session),
) -> dict[str, Any]:
    """Mark citizen portal profile ACTIVE after Supabase email activation and password setup."""
    user_id = str(user_data.get("id") or "")
    email = str(user_data.get("email") or "").strip().lower()
    if not user_id or not user_data.get("email_confirmed_at"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email activation must be completed before activating the profile.",
        )

    prof = await session.scalar(
        select(CitizenPortalProfileRecord).where(CitizenPortalProfileRecord.auth_user_id == user_id)
    )
    if prof is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Citizen portal profile not found.")

    prof.profile_status = "ACTIVE"
    await record_audit_event(
        session,
        event_type="citizen_portal_account_activated",
        actor_ref=user_id,
        details={"profile_status": "ACTIVE"},
    )
    await session.commit()
    await session.refresh(prof)
    return {"profile": _profile_to_dict(prof, email=email)}


@router.get("/profile")
async def get_portal_profile(
    user_data: dict[str, Any] = Depends(_require_supabase_bearer),
    session: AsyncSession = Depends(_get_session),
) -> dict[str, Any]:
    """Return the authenticated citizen's own portal profile."""
    user_id = str(user_data.get("id") or "")
    email = str(user_data.get("email") or "").strip().lower()
    if user_data.get("_local_auth"):
        meta = user_data.get("user_metadata") or {}
        return {
            "profile": {
                "auth_user_id": user_id,
                "email": email,
                "full_name": str(meta.get("full_name") or email.split("@", 1)[0]),
                "profile_status": "ACTIVE",
                "country_code": "IN",
                "auth_provider": "local_dev_auth",
            },
            "initialized": True,
        }
    prof = await session.scalar(
        select(CitizenPortalProfileRecord).where(CitizenPortalProfileRecord.auth_user_id == user_id)
    )
    if prof is None:
        return {"profile": None, "initialized": False, "email": email or None}
    return {"profile": _profile_to_dict(prof, email=email), "initialized": True}


@router.put("/profile")
async def update_portal_profile(
    payload: PortalProfileUpdateRequest,
    user_data: dict[str, Any] = Depends(_require_supabase_bearer),
    session: AsyncSession = Depends(_get_session),
) -> dict[str, Any]:
    """Update permitted profile fields for the authenticated citizen only."""
    user_id = str(user_data.get("id") or "")
    email = str(user_data.get("email") or "").strip().lower()
    cleaned = validate_portal_profile_fields(payload)

    prof = await session.scalar(
        select(CitizenPortalProfileRecord).where(CitizenPortalProfileRecord.auth_user_id == user_id)
    )
    if prof is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Citizen portal profile not found.")

    prof.full_name = cleaned["full_name"]
    prof.gender = cleaned["gender"]
    prof.address = cleaned["address"]
    prof.country_code = cleaned["country_code"]
    prof.state_code = cleaned["state_code"]
    prof.district_code = cleaned["district_code"]
    prof.postal_code = cleaned["postal_code"]
    prof.mobile_number = cleaned["mobile_number"]
    prof.secondary_phone = cleaned["secondary_phone"]

    await record_audit_event(
        session,
        event_type="citizen_portal_profile_updated",
        actor_ref=user_id,
        details={"country_code": cleaned["country_code"]},
    )
    await session.commit()
    await session.refresh(prof)
    return {"profile": _profile_to_dict(prof, email=email)}
