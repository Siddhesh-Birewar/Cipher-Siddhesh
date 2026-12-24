"""Authenticated FastAPI routes for the rebuilt CIPHER Citizen Web Portal Intake."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.citizen.auth import get_authenticated_citizen
from app.db.models import CitizenProfileRecord
from app.intake.portal_schemas import (
    ConfirmRegistrationRequest,
    CreateIntakeSessionRequest,
    EditFieldRequest,
    PortalDraftSessionOut,
    RegistrationResponseOut,
    SendPortalMessageRequest,
    SwitchIntakeMethodRequest,
    SwitchModeRequest,
    UpdateLanguagePortalRequest,
)

router = APIRouter(prefix="/api/v1/intake", tags=["citizen-portal-intake"])


async def _get_session(request: Request):
    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        yield session


_CAPABILITIES_CACHE: dict[str, Any] = {"ts": 0.0, "payload": None}


@router.get("/capabilities")
async def get_intake_capabilities(request: Request) -> dict[str, Any]:
    import time as _time

    now_mono = _time.monotonic()
    cached = _CAPABILITIES_CACHE.get("payload")
    if cached is not None and (now_mono - float(_CAPABILITIES_CACHE["ts"])) < 15.0:
        return cached
    svc = request.app.state.portal_intake_service
    payload = await svc.get_capabilities()
    _CAPABILITIES_CACHE["ts"] = now_mono
    _CAPABILITIES_CACHE["payload"] = payload
    return payload


@router.get("/languages")
async def list_supported_languages(include_unadvertised: bool = False) -> dict[str, Any]:
    """Return central machine-readable language registry & Online/Offline modality matrix."""
    from app.intake.language_registry import get_picker_languages

    langs = get_picker_languages(include_unadvertised=include_unadvertised)
    return {
        "languages": langs,
        "count": len(langs),
        "source": "local_verified_registry",
    }


@router.get("/offline/health")
async def get_offline_ai_readiness(request: Request) -> dict[str, Any]:
    """Detailed component-level readiness check for CIPHER's local offline AI stack."""
    svc = request.app.state.portal_intake_service
    caps = await svc.get_capabilities()
    return caps["offline"]


@router.get("/sessions")
async def list_intake_sessions(
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> dict[str, Any]:
    svc = request.app.state.portal_intake_service
    return {"sessions": await svc.list_sessions(session, citizen=citizen)}


@router.post("/sessions", response_model=PortalDraftSessionOut)
async def create_intake_session(
    payload: CreateIntakeSessionRequest,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> PortalDraftSessionOut:
    svc = request.app.state.portal_intake_service
    return await svc.create_session(
        session,
        citizen=citizen,
        processing_mode=payload.processing_mode,
        intake_mode=payload.intake_mode,
        online_consent_given=payload.online_consent_given,
        preferred_language=payload.preferred_language,
    )


@router.get("/sessions/{conversation_id}", response_model=PortalDraftSessionOut)
async def get_intake_session(
    conversation_id: str,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> PortalDraftSessionOut:
    svc = request.app.state.portal_intake_service
    return await svc.get_session(session, citizen=citizen, conversation_id=conversation_id)


@router.delete("/sessions/{conversation_id}")
async def delete_intake_session(
    conversation_id: str,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> dict[str, Any]:
    svc = request.app.state.portal_intake_service
    return await svc.delete_session(session, citizen=citizen, conversation_id=conversation_id)


@router.post("/sessions/{conversation_id}/mode", response_model=PortalDraftSessionOut)
async def switch_processing_mode(
    conversation_id: str,
    payload: SwitchModeRequest,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> PortalDraftSessionOut:
    svc = request.app.state.portal_intake_service
    return await svc.switch_mode(
        session,
        citizen=citizen,
        conversation_id=conversation_id,
        processing_mode=payload.processing_mode,
        online_consent_given=payload.online_consent_given,
    )


@router.patch("/sessions/{conversation_id}/language", response_model=PortalDraftSessionOut)
async def update_session_language(
    conversation_id: str,
    payload: UpdateLanguagePortalRequest,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> PortalDraftSessionOut:
    svc = request.app.state.portal_intake_service
    return await svc.update_language(
        session,
        citizen=citizen,
        conversation_id=conversation_id,
        preferred_language=payload.preferred_language,
    )


@router.post("/sessions/{conversation_id}/messages", response_model=PortalDraftSessionOut)
async def send_intake_message(
    conversation_id: str,
    payload: SendPortalMessageRequest,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> PortalDraftSessionOut:
    svc = request.app.state.portal_intake_service
    return await svc.process_citizen_input(
        session,
        citizen=citizen,
        conversation_id=conversation_id,
        message_id=f"msg-{uuid.uuid4().hex[:12]}",
        processing_mode=None,
        input_text=payload.message_text,
        idempotency_key=payload.idempotency_key,
        input_type=payload.input_type,
        raw_transcript=payload.raw_transcript,
        corrected_transcript=payload.corrected_transcript,
        transcription_language=payload.transcription_language,
        transcription_provider=payload.transcription_provider,
        stt_request_id=payload.stt_request_id,
        audio_evidence_id=payload.audio_evidence_id,
    )


@router.post("/sessions/{conversation_id}/voice/transcribe")
async def transcribe_voice_input(
    conversation_id: str,
    request: Request,
    audio: UploadFile = File(...),
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> dict[str, Any]:
    svc = request.app.state.portal_intake_service
    audio_bytes = await audio.read()
    return await svc.transcribe_voice_clip(
        session,
        citizen=citizen,
        conversation_id=conversation_id,
        filename=audio.filename or "voice.webm",
        mime_type=audio.content_type or "audio/webm",
        audio_bytes=audio_bytes,
    )


@router.post("/sessions/{conversation_id}/evidence", response_model=PortalDraftSessionOut)
async def upload_session_evidence(
    conversation_id: str,
    request: Request,
    file: UploadFile = File(...),
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> PortalDraftSessionOut:
    svc = request.app.state.portal_intake_service
    data = await file.read()
    return await svc.upload_evidence(
        session,
        citizen=citizen,
        conversation_id=conversation_id,
        filename=file.filename or "document.bin",
        mime_type=file.content_type or "application/octet-stream",
        data=data,
    )


@router.delete("/sessions/{conversation_id}/evidence/{evidence_id}", response_model=PortalDraftSessionOut)
async def remove_session_evidence(
    conversation_id: str,
    evidence_id: str,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> PortalDraftSessionOut:
    svc = request.app.state.portal_intake_service
    return await svc.remove_evidence(
        session,
        citizen=citizen,
        conversation_id=conversation_id,
        evidence_id=evidence_id,
    )


@router.patch("/sessions/{conversation_id}/fields", response_model=PortalDraftSessionOut)
async def edit_draft_field(
    conversation_id: str,
    payload: EditFieldRequest,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> PortalDraftSessionOut:
    svc = request.app.state.portal_intake_service
    return await svc.edit_field(
        session,
        citizen=citizen,
        conversation_id=conversation_id,
        field_key=payload.field_key,
        value=payload.value,
    )


@router.post("/sessions/{conversation_id}/register", response_model=RegistrationResponseOut)
async def confirm_and_register_grievance(
    conversation_id: str,
    payload: ConfirmRegistrationRequest,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> RegistrationResponseOut:
    svc = request.app.state.portal_intake_service
    return await svc.confirm_and_register(
        session,
        citizen=citizen,
        conversation_id=conversation_id,
        confirmed=payload.confirmed,
    )


@router.post("/sessions/{conversation_id}/intake-method", response_model=PortalDraftSessionOut)
async def switch_intake_method(
    conversation_id: str,
    payload: SwitchIntakeMethodRequest,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> PortalDraftSessionOut:
    svc = request.app.state.portal_intake_service
    return await svc.switch_intake_method(
        session,
        citizen=citizen,
        conversation_id=conversation_id,
        intake_mode=payload.intake_mode,
    )


@router.post("/sessions/{conversation_id}/pause", response_model=PortalDraftSessionOut)
async def pause_intake_session(
    conversation_id: str,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> PortalDraftSessionOut:
    svc = request.app.state.portal_intake_service
    return await svc.pause_session(session, citizen=citizen, conversation_id=conversation_id)


@router.post("/sessions/{conversation_id}/resume", response_model=PortalDraftSessionOut)
async def resume_intake_session(
    conversation_id: str,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> PortalDraftSessionOut:
    svc = request.app.state.portal_intake_service
    return await svc.resume_session(session, citizen=citizen, conversation_id=conversation_id)


@router.get("/sessions/{conversation_id}/evidence/{evidence_id}/status")
async def get_evidence_processing_status(
    conversation_id: str,
    evidence_id: str,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> dict[str, Any]:
    svc = request.app.state.portal_intake_service
    return await svc.get_evidence_status(
        session, citizen=citizen, conversation_id=conversation_id, evidence_id=evidence_id
    )


@router.get("/grievances")
async def list_portal_grievances(
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> dict[str, Any]:
    svc = request.app.state.portal_intake_service
    return {"grievances": await svc.list_citizen_grievances(session, citizen=citizen)}


@router.get("/grievances/{grievance_id}")
async def get_portal_grievance_detail(
    grievance_id: str,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> dict[str, Any]:
    svc = request.app.state.portal_intake_service
    return {"grievance": await svc.get_citizen_grievance(session, citizen=citizen, grievance_id=grievance_id)}


@router.get("/grievances/{grievance_id}/resolution")
async def get_portal_grievance_resolution(
    grievance_id: str,
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> dict[str, Any]:
    svc = request.app.state.portal_intake_service
    res = await svc.get_citizen_grievance_resolution(session, citizen=citizen, grievance_id=grievance_id)
    return {"resolution": res}


@router.get("/grievances/{grievance_id}/events")
async def get_portal_grievance_events(
    grievance_id: str,
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    cursor: str | None = Query(default=None, max_length=256),
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> dict[str, Any]:
    svc = request.app.state.portal_intake_service
    return await svc.get_citizen_grievance_events(
        session,
        citizen=citizen,
        grievance_id=grievance_id,
        limit=limit,
        cursor=cursor,
    )


@router.get("/updates")
async def list_portal_updates(
    request: Request,
    citizen: CitizenProfileRecord = Depends(get_authenticated_citizen),
    session: AsyncSession = Depends(_get_session),
) -> dict[str, Any]:
    svc = request.app.state.portal_intake_service
    return {"updates": await svc.list_citizen_updates(session, citizen=citizen)}


@router.post("/unified/detect-language")
async def unified_detect_language(payload: dict[str, Any]) -> dict[str, Any]:
    """Detect incoming text language, script type, transliteration, code-switching, and ambiguity."""
    from app.intake.language_detector import detect_text_language

    text = str(payload.get("text") or payload.get("message_text") or "").strip()
    preferred = str(payload.get("preferred_language") or payload.get("language") or "English")
    return detect_text_language(text, preferred_language=preferred).model_dump()


@router.post("/unified/classify-and-validate")
async def unified_classify_and_validate(payload: dict[str, Any]) -> dict[str, Any]:
    """Authoritative Python endpoint for 4-category classification, safety triage, and category completeness."""
    from app.classification.four_category import classify_four_category_deterministic, evaluate_safety_triage, get_out_of_scope_message
    from app.intake.field_registry import build_category_details_objects, validate_category_completeness
    from app.intake.language_detector import detect_text_language
    from app.intake.multimodal_fusion import extract_evidence_candidates, fuse_multimodal_fields

    text = str(payload.get("text") or payload.get("complaint_narrative") or "").strip()
    language = str(payload.get("language") or payload.get("preferred_language") or "English")
    intake_mode = str(payload.get("intake_mode") or "FREEFORM")
    fields = dict(payload.get("fields") or {})
    if text and not fields.get("complaint_narrative"):
        fields["complaint_narrative"] = text

    lang_det = detect_text_language(text, preferred_language=language)
    discrepancies: list[dict[str, Any]] = []
    provenance: dict[str, str] = {}
    provenance_details: dict[str, dict[str, str]] = {}
    doc_languages: list[str] = []

    evidence_texts = payload.get("evidence_texts") or []
    if isinstance(evidence_texts, list) and evidence_texts:
        # Also extract candidate fields from narrative text first if not explicitly in fields
        base_cands = extract_evidence_candidates(text, source_language=lang_det.source_language)
        for bk, bv in base_cands.items():
            if not str(fields.get(bk) or "").strip():
                fields[bk] = bv
                provenance[bk] = f"citizen_statement:{lang_det.source_language}"
                provenance_details[bk] = {
                    "source": "citizen_statement",
                    "ref": "narrative",
                    "language": lang_det.source_language,
                }
        for idx, ev_item in enumerate(evidence_texts):
            if isinstance(ev_item, dict):
                ev_text = str(ev_item.get("text") or "").strip()
                ev_name = str(ev_item.get("filename") or f"evidence_{idx + 1}")
            else:
                ev_text = str(ev_item or "").strip()
                ev_name = f"evidence_{idx + 1}"
            if not ev_text:
                continue
            ev_lang = detect_text_language(ev_text, preferred_language=language)
            if ev_lang.source_language not in doc_languages:
                doc_languages.append(ev_lang.source_language)
            cands = extract_evidence_candidates(ev_text, filename=ev_name, source_language=ev_lang.source_language)
            fusion = fuse_multimodal_fields(
                fields,
                cands,
                existing_provenance=provenance,
                existing_provenance_details=provenance_details,
                existing_discrepancies=discrepancies,
                source_tag="document_extraction",
                source_ref=ev_name,
                source_language=ev_lang.source_language,
            )
            fields = fusion.fields
            provenance = fusion.provenance
            provenance_details = fusion.provenance_details
            discrepancies = [d.model_dump() for d in fusion.discrepancies]

    cls_res = classify_four_category_deterministic(
        text,
        llm_proposal=payload.get("llm_proposal"),
        language=language,
    )
    safety = evaluate_safety_triage(text, primary_category=cls_res.primary_category, language=language)
    comp = validate_category_completeness(
        primary_category=cls_res.primary_category,
        fields_dict=fields,
        asked_or_closed_fields=payload.get("asked_fields") or [],
        language=language,
        intake_mode=intake_mode,
    )
    return {
        "classification": cls_res.model_dump(),
        "language_detection": lang_det.model_dump(),
        "evidence_fusion": {
            "fields": fields,
            "provenance": provenance,
            "provenance_details": provenance_details,
            "document_languages": doc_languages,
            "discrepancies": discrepancies,
        }
        if evidence_texts
        else None,
        "safety_triage": safety.model_dump(),
        "completeness": comp,
        "category_details": build_category_details_objects(
            primary_category=cls_res.primary_category,
            secondary_categories=cls_res.secondary_categories,
            fields_dict=fields,
        ),
        "out_of_scope_message": get_out_of_scope_message(language) if not cls_res.is_supported else None,
    }
