"""Automated tests for CIPHER Multilingual Sarvam Telegram Agent & Deferred Document AI."""

from __future__ import annotations

from unittest.mock import AsyncMock

import httpx
import pytest

from app.evidence.sarvam_doc_ai import (
    InitialEvidenceState,
    OfficerDocumentAIRequest,
    SarvamDocumentAIClient,
)
from app.intake.telegram_sarvam_agent import (
    LANGUAGE_CATALOG,
    DraftReviewModel,
    build_language_keyboard,
    build_submission_mode_keyboard,
    build_welcome_keyboard,
    detect_and_redact_sensitive_input,
    get_language_capability,
    normalize_payment_platform_answer,
    render_review_summary,
    resolve_language_selection,
)


def test_11_languages_buttons_and_typed_native_selection() -> None:
    assert len(LANGUAGE_CATALOG) == 11
    kb = build_language_keyboard()
    flat_callbacks = [btn["callback_data"] for row in kb for btn in row]
    assert len(flat_callbacks) == 11
    assert set(flat_callbacks) == {f"lang:{code}" for code in LANGUAGE_CATALOG}

    # Typed English & native-script names resolve accurately
    assert resolve_language_selection("lang:mr-IN") == "mr-IN"
    assert resolve_language_selection("Hindi") == "hi-IN"
    assert resolve_language_selection("हिन्दी") == "hi-IN"
    assert resolve_language_selection("मराठी") == "mr-IN"
    assert resolve_language_selection("اردو") == "ur-IN"
    assert resolve_language_selection("தமிழ்") == "ta-IN"
    assert resolve_language_selection("ಕನ್ನಡ") == "kn-IN"

    # Welcome and Quick/Guided mode keyboards
    w_cb = {b["callback_data"] for r in build_welcome_keyboard() for b in r}
    assert w_cb == {"menu:new_grievance", "menu:continue_draft", "menu:help", "menu:change_language"}
    m_cb = {b["callback_data"] for r in build_submission_mode_keyboard() for b in r}
    assert m_cb == {"mode:quick", "mode:guided"}


def test_upi_pin_and_sensitive_credential_guard() -> None:
    # Entering "UPI PIN" when asked for payment_platform must NEVER save it as payment_platform
    res = normalize_payment_platform_answer("UPI PIN", current_question_key="payment_platform")
    assert res["accepted"] is False
    assert res["payment_platform"] is None
    assert res["sensitive_credential_detected"] is True
    assert "never share" in (res["warning_message"] or "").lower()

    # Raw 4-digit PIN or OTP or CVV is redacted before LLM/logs
    chk_pin = detect_and_redact_sensitive_input("1234", current_question_key="payment_platform")
    assert chk_pin.detected is True
    assert "1234" not in chk_pin.redacted_text

    chk_otp = detect_and_redact_sensitive_input("My OTP is 987654 and CVV 321")
    assert chk_otp.detected is True
    assert "[REDACTED_CREDENTIAL_TERM]" in chk_otp.redacted_text

    # Valid payment platform passes cleanly
    ok = normalize_payment_platform_answer("Google Pay", current_question_key="payment_platform")
    assert ok["accepted"] is True
    assert ok["payment_platform"] == "Google Pay"
    assert ok["sensitive_credential_detected"] is False


def test_urdu_translation_bridge_and_tts_capabilities() -> None:
    ur = get_language_capability("ur-IN")
    assert ur["requires_translation_bridge"] is True
    assert ur["bridge_provider"] == "sarvam-translate"
    assert ur["tts_supported"] is False
    assert ur["tts_model"] is None

    ml = get_language_capability("ml-IN")
    assert ml["requires_translation_bridge"] is False
    assert ml["tts_supported"] is True
    assert ml["tts_model"] == "bulbul:v3"

    hi = get_language_capability("hi-IN")
    assert hi["tts_model"] == "bulbul:v4"

    review = render_review_summary(
        DraftReviewModel(
            draft_id="draft-1",
            draft_version=2,
            language_code="mr-IN",
            submission_mode="guided",
            citizen_name="Aarav",
            incident_description="Unauthorized UPI debit",
            incident_location="Pune",
            payment_platform="PhonePe",
            financial_loss="15000",
            evidence_items=[{"filename": "receipt.pdf", "status": InitialEvidenceState}],
        )
    )
    assert "Category [PREDICTED]: UNCONFIGURED_REQUIRES_REVIEW" in review
    assert "STORED_PENDING_REVIEW" in review
    assert "NOT an official police FIR" in review


@pytest.mark.asyncio
async def test_deferred_officer_only_sarvam_document_ai() -> None:
    mock_client = AsyncMock(spec=httpx.AsyncClient)
    mock_client.post = AsyncMock(
        return_value=httpx.Response(
            200,
            json={"job_id": "job-docai-123"},
            request=httpx.Request("POST", "https://api.sarvam.ai/doc-ai/v1/jobs"),
        )
    )
    mock_client.get = AsyncMock(
        return_value=httpx.Response(
            200,
            json={
                "status": "COMPLETED",
                "extracted_text": "Bank statement Rs 15,000",
                "structured_fields": {"amount": "15000"},
                "page_metadata": [{"page": 1}],
            },
            request=httpx.Request("GET", "https://api.sarvam.ai/doc-ai/v1/jobs/job-docai-123"),
        )
    )
    doc_ai = SarvamDocumentAIClient(api_key="test-key", http_client=mock_client)

    # Citizen role cannot trigger Document AI
    with pytest.raises(PermissionError):
        await doc_ai.process_on_officer_request(
            OfficerDocumentAIRequest(
                evidence_id="ev-1",
                officer_id="cit-1",
                officer_role="citizen",
                action="Digitise",
                purpose="unauthorized",
            ),
            file_bytes=b"%PDF-1.4",
            filename="doc.pdf",
            mime_type="application/pdf",
        )

    # Authorized officer triggers Sarvam Vision 1.5 Digitise on demand
    res = await doc_ai.process_on_officer_request(
        OfficerDocumentAIRequest(
            evidence_id="ev-1",
            officer_id="officer-1",
            officer_role="intake_officer",
            action="Digitise",
            purpose="grievance_verification",
            language_code="hi-IN",
        ),
        file_bytes=b"%PDF-1.4",
        filename="doc.pdf",
        mime_type="application/pdf",
    )
    assert res.sarvam_job_id == "job-docai-123"
    assert res.engine == "sarvam-vision-1.5"
    assert res.extracted_text_untrusted is True
    assert res.officer_id == "officer-1"
