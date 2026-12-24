"""FastAPI router for citizen authentication, profile prefill, and AI mode availability."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.citizen.auth import (
    _DEFAULT_TOKEN_TTL_SECONDS,
    fetch_supabase_user,
    get_authenticated_citizen,
    issue_citizen_session_token,
)
from app.citizen.profile_service import get_or_create_citizen_profile, to_profile_out
from app.citizen.schemas import (
    CitizenAuthResponse,
    CitizenProfileOut,
    CitizenProfileUpdateRequest,
    CitizenSessionAuthRequest,
    ProcessingModeAvailability,
    ProcessingModesStatusResponse,
    SupabaseTokenExchangeRequest,
)
from app.db.models import CitizenProfileRecord
from app.governance.security import record_audit_event

router = APIRouter(prefix="/api/v1/citizen", tags=["citizen-auth"])


async def _get_session(request: Request):
    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        yield session


@router.post("/auth/session", response_model=CitizenAuthResponse)
async def create_citizen_session(
    payload: CitizenSessionAuthRequest,
    request: Request,
    session: AsyncSession = Depends(_get_session),
) -> CitizenAuthResponse:
    """Authenticate a citizen account and issue a backend-verified session token."""
    email_clean = payload.email.strip().lower()
    if "@" not in email_clean or "." not in email_clean.split("@", 1)[-1]:
        raise HTTPException(status_code=422, detail="Please enter a valid email address.")

    profile = await get_or_create_citizen_profile(
        session,
        auth_provider="cipher_verified_account",
        auth_subject=f"email:{email_clean}",
        email=email_clean,
        email_verified=payload.email_verified,
        full_name=payload.full_name,
        account_identity_ref=f"gmail:{email_clean}" if email_clean.endswith("@gmail.com") else f"email:{email_clean}",
        preferred_language=payload.preferred_language,
    )
    await record_audit_event(
        session,
        event_type="citizen_authenticated",
        actor_ref=profile.citizen_id,
        details={"auth_provider": profile.auth_provider, "email_verified": profile.email_verified},
    )
    await session.commit()

    token = issue_citizen_session_token(
        citizen_id=profile.citizen_id,
        email=profile.email,
        settings=request.app.state.settings,
    )
    return CitizenAuthResponse(
        session_token=token,
        expires_in_seconds=_DEFAULT_TOKEN_TTL_SECONDS,
        profile=to_profile_out(profile),
    )


@router.post("/auth/supabase", response_model=CitizenAuthResponse)
async def exchange_supabase_auth(
    payload: SupabaseTokenExchangeRequest,
    request: Request,
    session: AsyncSession = Depends(_get_session),
) -> CitizenAuthResponse:
    """Verify a Supabase Auth JWT and bind it to a CIPHER citizen profile."""
    settings = request.app.state.settings
    user_data = await fetch_supabase_user(payload.access_token, settings)
    user_id = str(user_data.get("id") or "")
    email = str(user_data.get("email") or "").strip().lower()
    if not user_id or not email:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Supabase user missing id or email.")

    meta = user_data.get("user_metadata") or {}
    full_name = str(meta.get("full_name") or meta.get("name") or "").strip() or None
    email_verified = bool(user_data.get("email_confirmed_at"))

    profile = await get_or_create_citizen_profile(
        session,
        auth_provider="supabase",
        auth_subject=f"supabase:{user_id}",
        email=email,
        email_verified=email_verified,
        full_name=full_name,
        account_identity_ref=f"supabase:{user_id}",
        preferred_language=payload.preferred_language,
    )
    await record_audit_event(
        session,
        event_type="citizen_supabase_authenticated",
        actor_ref=profile.citizen_id,
        details={"email_verified": email_verified},
    )
    await session.commit()

    token = issue_citizen_session_token(
        citizen_id=profile.citizen_id,
        email=profile.email,
        settings=settings,
    )
    return CitizenAuthResponse(
        session_token=token,
        expires_in_seconds=_DEFAULT_TOKEN_TTL_SECONDS,
        profile=to_profile_out(profile),
    )


@router.get("/profile", response_model=CitizenProfileOut)
async def get_citizen_profile(
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
) -> CitizenProfileOut:
    return to_profile_out(citizen)


@router.patch("/profile", response_model=CitizenProfileOut)
async def update_citizen_profile(
    payload: CitizenProfileUpdateRequest,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> CitizenProfileOut:
    """Update account profile (separate from grievance intake conversation)."""
    db_rec = (
        await session.execute(
            select(CitizenProfileRecord).where(CitizenProfileRecord.citizen_id == citizen.citizen_id)
        )
    ).scalar_one()
    db_rec.full_name = payload.full_name.strip()
    if payload.preferred_language:
        db_rec.preferred_language = payload.preferred_language
    await session.commit()
    return to_profile_out(db_rec)


@router.get("/modes/status", response_model=ProcessingModesStatusResponse)
async def get_processing_modes_status(request: Request) -> ProcessingModesStatusResponse:
    """Check real availability of Online (Sarvam) and Offline (Ollama Qwen3 8B + Whisper Small) modes."""
    settings = request.app.state.settings
    ai_runtime = getattr(request.app.state, "ai_runtime", None)
    taxonomy_bundle = getattr(request.app.state, "taxonomy_bundle", None)

    sarvam_stt_ok = settings.get_sarvam_stt_key() is not None
    sarvam_llm_ok = settings.get_sarvam_llm_key() is not None and settings.sarvam_llm_enabled
    online_available = sarvam_stt_ok and sarvam_llm_ok
    online_reason = None
    if not online_available:
        missing = []
        if not sarvam_stt_ok:
            missing.append("SARVAM_STT_API_KEY")
        if not sarvam_llm_ok:
            missing.append("SARVAM_LLM_API_KEY")
        online_reason = f"Sarvam credentials missing on backend: {', '.join(missing)}"

    offline_available = False
    offline_reason = "Local AI runtime not initialized."
    if ai_runtime is not None:
        try:
            snap = await ai_runtime.health_snapshot()
            ollama_ok = bool(snap.ollama_available and snap.qwen3_8b_installed)
            whisper_ok = bool(snap.whisper_small_ready)
            offline_available = ollama_ok
            if not ollama_ok:
                offline_reason = f"Ollama model '{settings.ollama_chat_model}' is unreachable or not installed."
            elif not whisper_ok:
                offline_reason = "Ollama Qwen3 8B is ready; Whisper Small will initialize on first audio."
            else:
                offline_reason = None
        except Exception as exc:
            offline_reason = f"Local AI health check failed: {exc}"

    missing_files = list(taxonomy_bundle.missing_files) if taxonomy_bundle else []
    return ProcessingModesStatusResponse(
        online=ProcessingModeAvailability(
            mode="online",
            available=online_available,
            provider="Sarvam AI",
            stt_service=f"Sarvam STT ({settings.sarvam_stt_model})",
            llm_service=f"Sarvam LLM ({settings.sarvam_llm_model})",
            requires_consent=True,
            disclosure=(
                "In Online Mode, your complaint text and voice recordings are transmitted securely "
                "via the CIPHER backend to Sarvam AI (India) for speech-to-text and grievance structuring."
            ),
            unavailable_reason=online_reason,
        ),
        offline=ProcessingModeAvailability(
            mode="offline",
            available=offline_available,
            provider="Local CIPHER Inference",
            stt_service=f"faster-whisper ({settings.whisper_model})",
            llm_service=f"Ollama ({settings.ollama_chat_model})",
            requires_consent=False,
            disclosure=(
                "In Offline Mode, all voice transcription and grievance structuring run locally on "
                "CIPHER's inference hardware. No complaint data leaves the local server."
            ),
            unavailable_reason=offline_reason,
        ),
        taxonomy_configured=bool(taxonomy_bundle and not missing_files),
        missing_taxonomy_files=missing_files,
    )
