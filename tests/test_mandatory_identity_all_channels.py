"""Comprehensive tests for shared mandatory identity validation across all 5 CIPHER channels."""

from __future__ import annotations

from types import SimpleNamespace
import uuid

import pytest
from fastapi import HTTPException

from app.intake.mandatory_identity import (
    PROVENANCE_CITIZEN_PROVIDED,
    PROVENANCE_EXTERNALLY_VERIFIED,
    build_whatsapp_phone_candidate,
    evaluate_mandatory_identity,
    extract_gmail_sender_identity,
    extract_portal_identity,
    merge_identity_field,
    validate_email_address,
    validate_full_name,
    validate_mobile_number,
)
from app.intake.whatsapp_cloud import normalize_whatsapp_webhook
from app.intake.voice_agent.schemas import VoiceRegistrationRequest
from app.intake.voice_agent.service import evaluate_voice_turn, register_voice_grievance
from app.intake.voice_agent.schemas import VoiceIntakeEvaluateRequest


def test_full_name_accepts_unicode_indian_and_single_word_names() -> None:
    for valid_name in ("Aarav", "शुभम पोकळे", "அருண் குமார்", "Riya Sharma-Patel", "José García", "  Priya   Nair "):
        ok, norm, code, err = validate_full_name(valid_name)
        assert ok is True, f"Expected valid for {valid_name!r}, got {code}: {err}"
        assert norm is not None and len(norm) >= 2


def test_full_name_rejects_placeholders_emails_and_html() -> None:
    for bad in ("", "   ", None, "N/A", "test", "unknown", "anonymous", "user@example.com", "<b>Bob</b>", "12345", "a"):
        ok, _norm, code, _err = validate_full_name(bad)
        assert ok is False, f"Expected invalid for {bad!r}"
        assert code in {"MISSING_FULL_NAME", "INVALID_FULL_NAME"}


def test_mobile_number_supports_india_and_international_e164() -> None:
    ok_in, norm_in, _, _ = validate_mobile_number("98234 56789", default_country_code="IN")
    assert ok_in is True and norm_in == "+919823456789"

    ok_us, norm_us, _, _ = validate_mobile_number("+1 (415) 555-0199")
    assert ok_us is True and norm_us == "+14155550199"

    ok_uk, norm_uk, _, _ = validate_mobile_number("+44 20 7946 0958")
    assert ok_uk is True and norm_uk == "+442079460958"


def test_mobile_number_rejects_placeholders_and_invalid_values() -> None:
    for bad in ("", None, "0000000000", "9999999999", "1234567890", "12345", "abc9876543210", "+1234"):
        ok, _norm, code, _err = validate_mobile_number(bad)
        assert ok is False, f"Expected invalid for {bad!r}"
        assert code in {"MISSING_MOBILE_NUMBER", "INVALID_MOBILE_NUMBER"}


def test_email_accepts_standard_and_international_and_rejects_placeholders() -> None:
    ok1, norm1, _, _ = validate_email_address("  Citizen.Name+1@Gov.IN ")
    assert ok1 is True and norm1 == "Citizen.Name+1@gov.in"

    ok2, norm2, _, _ = validate_email_address("user@bücher.example")
    assert ok2 is True and norm2 is not None

    for bad in ("", None, "not-an-email", "a b@test.com", "test@test.com", "none@example.com", "user@invalid"):
        ok, _norm, code, _err = validate_email_address(bad)
        assert ok is False, f"Expected invalid for {bad!r}"
        assert code in {"MISSING_EMAIL", "INVALID_EMAIL"}


def test_merge_identity_field_preserves_valid_and_detects_conflicts() -> None:
    # Malformed update must not overwrite previously accepted valid phone
    val, st, err = merge_identity_field(
        field_key="mobile_number",
        existing_value="+919823456789",
        candidate_value="0000000000",
    )
    assert val == "+919823456789" and st == "VALID" and err is not None

    # Different valid value without explicit correction flags CONFLICT
    val, st, _err = merge_identity_field(
        field_key="email",
        existing_value="old@gov.in",
        candidate_value="new@gov.in",
        allow_correction=False,
    )
    assert val == "old@gov.in" and st == "CONFLICT"

    # Explicit correction updates field
    val, st, err = merge_identity_field(
        field_key="email",
        existing_value="old@gov.in",
        candidate_value="new@gov.in",
        allow_correction=True,
    )
    assert val == "new@gov.in" and st == "VALID" and err is None


def test_web_portal_identity_extraction_and_missing_fields() -> None:
    citizen = SimpleNamespace(full_name="Aarav Sharma", email="aarav@gov.in", email_verified=True)
    prof_full = SimpleNamespace(full_name="Aarav Sharma", mobile_number="+919823456789", country_code="IN")
    res = extract_portal_identity(citizen=citizen, portal_profile=prof_full)
    assert res.is_complete is True
    assert res.email.provenance == PROVENANCE_EXTERNALLY_VERIFIED
    assert res.full_name.provenance == PROVENANCE_CITIZEN_PROVIDED
    assert res.mobile_number.provenance == PROVENANCE_CITIZEN_PROVIDED

    prof_missing_phone = SimpleNamespace(full_name="Aarav Sharma", mobile_number="", country_code="IN")
    res_miss = extract_portal_identity(citizen=citizen, portal_profile=prof_missing_phone)
    assert res_miss.is_complete is False
    assert "mobile_number" in res_miss.missing_fields
    detail = res_miss.to_error_detail()
    assert detail["error_code"] == "MANDATORY_IDENTITY_INCOMPLETE"


def test_whatsapp_sender_number_is_unconfirmed_candidate_only() -> None:
    cand = build_whatsapp_phone_candidate("919823456789")
    assert cand is not None
    assert cand["candidate_e164"] == "+919823456789"
    assert cand["status"] == "UNCONFIRMED"
    assert cand["verified"] is False

    res = evaluate_mandatory_identity(
        full_name="Aarav Sharma",
        mobile_number=cand["candidate_e164"],
        email="aarav@gov.in",
        mobile_unconfirmed=True,
    )
    assert res.is_complete is False
    assert "mobile_number" in res.unconfirmed_fields

    payload = {
        "entry": [
            {
                "id": "waba-1",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "metadata": {"phone_number_id": "12345"},
                            "messages": [{"id": "wamid.1", "from": "919823456789", "timestamp": "1700000000", "type": "text", "text": {"body": "Help"}}],
                        },
                    }
                ],
            }
        ]
    }
    events = normalize_whatsapp_webhook(payload)
    assert len(events) == 1
    assert events[0].phone_candidate is not None
    assert events[0].phone_candidate["status"] == "UNCONFIRMED"


def test_gmail_extracts_sender_email_but_never_trusts_display_name() -> None:
    info = extract_gmail_sender_identity(sender_email="citizen@gov.in", sender_verified=False)
    assert info["email"] == "citizen@gov.in"
    assert info["verified"] is False
    assert info["provenance"] == PROVENANCE_CITIZEN_PROVIDED
    assert info["full_name_status"] == "MISSING"
    assert info["mobile_number_status"] == "MISSING"


def test_voice_evaluate_turn_rejects_placeholder_name_and_bad_phone() -> None:
    out = evaluate_voice_turn(
        VoiceIntakeEvaluateRequest(
            call_id="call-eval-1",
            session_id="sess-eval-1",
            citizen_language="en-IN",
            domain="ONLINE_FRAUD",
            subcategory="UPI_FRAUD",
            citizen_name="test",
            mobile_number="1234567890",
            email="test@test.com",
            location="Pune",
            english_complaint="Lost money via unauthorized UPI link.",
        )
    )
    assert out.ready_for_confirmation is False
    assert "citizen_name" in out.missing_mandatory_fields
    assert "mobile_number" in out.missing_mandatory_fields
    assert "email" in out.missing_mandatory_fields
    assert "mobile_number" in out.validation_errors
    assert "email" in out.validation_errors


@pytest.mark.asyncio
async def test_voice_register_blocks_missing_identity_even_when_confirmed(tmp_path) -> None:
    from app.db.database import create_engine_and_sessionmaker, init_db

    engine, session_factory = create_engine_and_sessionmaker(f"sqlite+aiosqlite:///{tmp_path / 'id_test.db'}")
    await init_db(engine)
    try:
        async with session_factory() as db_session:
            req = VoiceRegistrationRequest(
                call_id=f"call-{uuid.uuid4().hex[:8]}",
                session_id="sess-1",
                submission_id="sub-1",
                citizen_language="en-IN",
                domain="ONLINE_FRAUD",
                subcategory="UPI_FRAUD",
                citizen_name="unknown",
                mobile_number="0000000000",
                email="not-an-email",
                location="Pune",
                original_complaint="Lost Rs 5000 via phishing link.",
                english_complaint="Lost Rs 5000 via phishing link.",
                citizen_confirmation=True,
            )
            res = await register_voice_grievance(db_session, req)
            assert res.registered is False
            assert res.status == "validation_failed"
            assert "citizen_name" in res.missing_fields
            assert "mobile_number" in res.missing_fields
            assert "email" in res.missing_fields
    finally:
        await engine.dispose()
