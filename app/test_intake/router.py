"""Isolated FastAPI router for /citizen/intake Sample Testing Portal."""

import io
import uuid
import wave
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile, status

from app.test_intake.sarvam_client import SarvamAPIError, SarvamClient
from app.test_intake.schemas import (
    CreateTestSessionRequest,
    SendTestMessageRequest,
    TestDiagnosticsEvent,
    TestMessageItem,
    TestSessionState,
    UpdateLanguageRequest,
    UpdateTestFieldsRequest,
)
from app.test_intake.store import TestSessionStore

router = APIRouter(prefix="/api/v1/test/intake", tags=["test-intake-portal"])


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _require_test_mode(request: Request) -> None:
    settings = request.app.state.settings
    if not getattr(settings, "test_intake_mode", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Test intake portal is disabled (TEST_INTAKE_MODE=false).",
        )


def _get_store(request: Request) -> TestSessionStore:
    return request.app.state.test_intake_store


def _get_sarvam(request: Request) -> SarvamClient:
    return request.app.state.sarvam_client


def _taxonomy_configured(request: Request) -> bool:
    bundle = getattr(request.app.state, "taxonomy_bundle", None)
    return bool(bundle and not bundle.missing_files)


@router.get("/config")
async def get_test_config(request: Request) -> dict[str, Any]:
    """Return non-secret Sarvam & test-mode status for the diagnostics panel."""
    _require_test_mode(request)
    s = request.app.state.settings
    return {
        "test_intake_mode": s.test_intake_mode,
        "stt_configured": s.get_sarvam_stt_key() is not None,
        "llm_configured": s.get_sarvam_llm_key() is not None and s.sarvam_llm_enabled,
        "stt_model": s.sarvam_stt_model,
        "stt_mode": s.sarvam_stt_mode,
        "llm_model": s.sarvam_llm_model,
        "llm_api_version": s.sarvam_llm_api_version,
        "taxonomy_configured": _taxonomy_configured(request),
    }


@router.post("/test-sarvam")
async def test_sarvam_connection(request: Request) -> dict[str, Any]:
    """Run a live diagnostic ping against Sarvam LLM and Sarvam STT."""
    _require_test_mode(request)
    sarvam = _get_sarvam(request)
    llm_diag: dict[str, Any]
    stt_diag: dict[str, Any]

    try:
        _, llm_diag = await sarvam.structure_intake_turn(
            session_state=TestSessionState(session_id="diag-probe"),
            user_message="Diagnostic connectivity check: road pothole in Pune.",
            taxonomy_configured=_taxonomy_configured(request),
        )
    except SarvamAPIError as exc:
        llm_diag = exc.diagnostics or {"status": "error", "error": str(exc)}

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 8000)
    try:
        _, stt_diag = await sarvam.transcribe_audio(
            audio_bytes=buf.getvalue(),
            filename="diag.wav",
            mime_type="audio/wav",
            language_code="en-IN",
        )
    except SarvamAPIError as exc:
        stt_diag = exc.diagnostics or {"status": "error", "error": str(exc)}

    return {"llm": llm_diag, "stt": stt_diag}


@router.post("/sessions", response_model=TestSessionState)
async def create_session(
    payload: CreateTestSessionRequest,
    request: Request,
) -> TestSessionState:
    _require_test_mode(request)
    return _get_store(request).create(
        selected_language=payload.selected_language,
        selected_language_code=payload.selected_language_code,
        taxonomy_configured=_taxonomy_configured(request),
    )


@router.get("/sessions/{session_id}", response_model=TestSessionState)
async def get_session(session_id: str, request: Request) -> TestSessionState:
    _require_test_mode(request)
    sess = _get_store(request).get(session_id)
    if sess is None:
        raise HTTPException(status_code=404, detail="Test session not found or expired.")
    return sess


@router.patch("/sessions/{session_id}/language", response_model=TestSessionState)
async def update_language(
    session_id: str,
    payload: UpdateLanguageRequest,
    request: Request,
) -> TestSessionState:
    _require_test_mode(request)
    sess = _get_store(request).get(session_id)
    if sess is None:
        raise HTTPException(status_code=404, detail="Test session not found.")
    sess.selected_language = payload.selected_language
    sess.selected_language_code = payload.selected_language_code
    sess.updated_at = _utc_iso()
    sess.events.append(
        TestDiagnosticsEvent(
            label=f"Language changed to {payload.selected_language} ({payload.selected_language_code})",
            kind="session",
        )
    )
    return sess


@router.post("/sessions/{session_id}/messages", response_model=TestSessionState)
async def send_message(
    session_id: str,
    payload: SendTestMessageRequest,
    request: Request,
) -> TestSessionState:
    _require_test_mode(request)
    sess = _get_store(request).get(session_id)
    if sess is None:
        raise HTTPException(status_code=404, detail="Test session not found.")

    clean_text = payload.text.strip()
    if not clean_text:
        raise HTTPException(status_code=400, detail="Message text cannot be empty.")

    sess.messages.append(
        TestMessageItem(
            id=f"msg-{uuid.uuid4().hex[:8]}",
            role="citizen",
            text=clean_text,
            original_language=payload.original_language or sess.selected_language_code,
            source=payload.source,
        )
    )
    sess.events.append(
        TestDiagnosticsEvent(
            label=f"Citizen submitted {payload.source} input",
            kind="session",
        )
    )

    sarvam = _get_sarvam(request)
    sess.events.append(TestDiagnosticsEvent(label="Sarvam LLM request initiated", kind="llm"))

    try:
        llm_out, llm_diag = await sarvam.structure_intake_turn(
            session_state=sess,
            user_message=clean_text,
            taxonomy_configured=_taxonomy_configured(request),
        )
    except SarvamAPIError as exc:
        sess.last_llm_diag = exc.diagnostics
        sess.events.append(
            TestDiagnosticsEvent(label=f"Sarvam LLM failed: {exc}", kind="error", details=exc.diagnostics)
        )
        raise HTTPException(status_code=exc.http_status or 502, detail=str(exc)) from exc

    sess.last_llm_diag = llm_diag
    sess.events.append(
        TestDiagnosticsEvent(
            label="Sarvam LLM completed",
            kind="llm",
            details={"latency_ms": llm_diag.get("latency_ms"), "request_id": llm_diag.get("request_id")},
        )
    )

    # Merge non-null extracted fields while preserving citizen-edited/existing values
    incoming = llm_out.extracted_fields.model_dump()
    current = sess.extracted_fields.model_dump()
    for k, v in incoming.items():
        if v is not None and str(v).strip():
            current[k] = v
            if k not in sess.field_provenance:
                sess.field_provenance[k] = (
                    "Transcript derived" if payload.source == "voice_transcript" else "Extracted by AI"
                )
    for k, prov in llm_out.field_provenance.items():
        if prov and k not in sess.field_provenance:
            sess.field_provenance[k] = prov

    sess.extracted_fields = sess.extracted_fields.model_validate(current)
    sess.classification_proposal = llm_out.classification_proposal
    sess.missing_fields = llm_out.missing_fields
    sess.next_question = llm_out.next_question or ""
    sess.completeness_status = llm_out.completeness_status
    sess.stage = "review" if llm_out.completeness_status == "READY_FOR_REVIEW" else "details"

    assistant_reply = llm_out.citizen_response
    if llm_out.next_question and llm_out.next_question not in assistant_reply:
        assistant_reply = f"{assistant_reply}\n\n{llm_out.next_question}"

    sess.messages.append(
        TestMessageItem(
            id=f"msg-{uuid.uuid4().hex[:8]}",
            role="assistant",
            text=assistant_reply,
            original_language=sess.selected_language_code,
            source="llm",
        )
    )
    sess.events.append(TestDiagnosticsEvent(label="Structured grievance updated", kind="llm"))
    sess.events.append(TestDiagnosticsEvent(label="Response returned to portal", kind="session"))
    sess.updated_at = _utc_iso()
    return sess


@router.post("/transcribe")
async def transcribe_voice(
    request: Request,
    file: UploadFile = File(...),
    session_id: str | None = Form(default=None),
    language_code: str = Form(default="unknown"),
) -> dict[str, Any]:
    _require_test_mode(request)
    audio_bytes = await file.read()
    sarvam = _get_sarvam(request)
    store = _get_store(request)
    sess = store.get(session_id) if session_id else None

    if sess is not None:
        sess.events.append(TestDiagnosticsEvent(label="Sarvam STT request initiated", kind="stt"))

    try:
        result, diag = await sarvam.transcribe_audio(
            audio_bytes=audio_bytes,
            filename=file.filename or "recording.webm",
            mime_type=file.content_type or "audio/webm",
            language_code=language_code,
        )
    except SarvamAPIError as exc:
        if sess is not None:
            sess.last_stt_diag = exc.diagnostics
            sess.events.append(
                TestDiagnosticsEvent(label=f"Sarvam STT failed: {exc}", kind="error", details=exc.diagnostics)
            )
        raise HTTPException(status_code=exc.http_status or 502, detail=str(exc)) from exc

    if sess is not None:
        sess.last_stt_diag = diag
        sess.detected_input_language = result.get("language_code")
        sess.events.append(
            TestDiagnosticsEvent(
                label="Sarvam STT completed — Transcript received",
                kind="stt",
                details={"duration_ms": diag.get("duration_ms"), "request_id": diag.get("request_id")},
            )
        )
        sess.updated_at = _utc_iso()

    return {"result": result, "diagnostics": diag}


@router.post("/sessions/{session_id}/attachments", response_model=TestSessionState)
async def upload_attachment(
    session_id: str,
    request: Request,
    file: UploadFile = File(...),
) -> TestSessionState:
    _require_test_mode(request)
    store = _get_store(request)
    sess = store.get(session_id)
    if sess is None:
        raise HTTPException(status_code=404, detail="Test session not found.")

    data = await file.read()
    try:
        item = store.stage_attachment(
            session_id,
            filename=file.filename or "attachment",
            mime_type=file.content_type or "application/octet-stream",
            data=data,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    sess.attachments.append(item)
    sess.events.append(
        TestDiagnosticsEvent(label=f"Attachment locally staged: {item.filename}", kind="session")
    )
    sess.updated_at = _utc_iso()
    return sess


@router.delete("/sessions/{session_id}/attachments/{attachment_id}", response_model=TestSessionState)
async def remove_attachment(
    session_id: str,
    attachment_id: str,
    request: Request,
) -> TestSessionState:
    _require_test_mode(request)
    sess = _get_store(request).get(session_id)
    if sess is None:
        raise HTTPException(status_code=404, detail="Test session not found.")
    sess.attachments = [a for a in sess.attachments if a.attachment_id != attachment_id]
    sess.updated_at = _utc_iso()
    return sess


@router.patch("/sessions/{session_id}/fields", response_model=TestSessionState)
async def edit_session_fields(
    session_id: str,
    payload: UpdateTestFieldsRequest,
    request: Request,
) -> TestSessionState:
    _require_test_mode(request)
    sess = _get_store(request).get(session_id)
    if sess is None:
        raise HTTPException(status_code=404, detail="Test session not found.")
    old_map = sess.extracted_fields.model_dump()
    new_map = payload.extracted_fields.model_dump()
    for k, v in new_map.items():
        if v != old_map.get(k) and v:
            sess.field_provenance[k] = "Citizen provided"
    sess.extracted_fields = payload.extracted_fields
    sess.events.append(TestDiagnosticsEvent(label="Citizen edited extracted fields", kind="session"))
    sess.updated_at = _utc_iso()
    return sess


@router.post("/sessions/{session_id}/save-draft", response_model=TestSessionState)
async def save_test_draft(session_id: str, request: Request) -> TestSessionState:
    """Save an isolated test draft ONLY (never creates an official CIPHER grievance)."""
    _require_test_mode(request)
    store = _get_store(request)
    sess = store.get(session_id)
    if sess is None:
        raise HTTPException(status_code=404, detail="Test session not found.")
    if not sess.test_reference_id:
        sess.test_reference_id = store.next_test_reference()
    sess.stage = "saved"
    sess.events.append(
        TestDiagnosticsEvent(
            label=f"Test draft saved ({sess.test_reference_id}) — NOT an official grievance",
            kind="session",
        )
    )
    sess.updated_at = _utc_iso()
    return sess


@router.delete("/sessions/{session_id}")
async def reset_session(session_id: str, request: Request) -> dict[str, bool]:
    _require_test_mode(request)
    deleted = _get_store(request).delete(session_id)
    return {"deleted": deleted}
