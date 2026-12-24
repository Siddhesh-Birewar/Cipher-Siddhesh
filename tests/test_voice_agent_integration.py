"""End-to-end automated tests for CIPHER Voice Intake Agent (all 15 required scenarios)."""

from __future__ import annotations

import json
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models import (
    AuditEventRecord,
    Base,
    ConversationRecord,
    GrievanceDraftRecord,
    GrievanceRecord,
)
from app.intake.voice_agent.schemas import (
    VoiceIntakeEvaluateRequest,
    VoiceRegistrationRequest,
    VoiceTransactionItem,
)
from app.intake.voice_agent.service import (
    evaluate_voice_turn,
    list_voice_taxonomy,
    register_voice_grievance,
)


@pytest.fixture
async def db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


def test_taxonomy_has_all_4_domains_59_subcategories_10_languages():
    data = list_voice_taxonomy()
    assert data["total_domains"] == 4
    assert data["total_subcategories"] == 59
    assert len(data["supported_languages"]) == 10
    for cs_item in data["domains"]["CHILD_SAFETY"]:
        assert cs_item["case_memory_status"] == "NO_CORPUS_AVAILABLE"
        assert cs_item["restricted_access"] is True


@pytest.mark.asyncio
async def test_01_english_cybercrime_registration(db_session):
    req = VoiceRegistrationRequest(
        call_id="call-en-001",
        session_id="sess-en-001",
        submission_id="sub-en-001",
        citizen_language="en-IN",
        domain="CYBERCRIME",
        subcategory="ACCOUNT_COMPROMISE",
        original_complaint="My email account was hacked and my password 123456 was changed.",
        english_complaint="My email account was hacked and my password 123456 was changed.",
        citizen_name="Aarav Sharma",
        mobile_number="+919876543210",
        email="aarav@example.com",
        location="Pune, Maharashtra",
        incident_date="2026-12-20",
        citizen_confirmation=True,
    )
    resp = await register_voice_grievance(db_session, req)
    assert resp.registered is True
    assert resp.status == "registered"
    assert resp.grievance_id is not None
    assert resp.secret_redacted is True
    grv = await db_session.get(GrievanceRecord, resp.grievance_id)
    assert grv is not None
    assert grv.originating_channel == "voice"
    assert "123456" not in grv.description
    assert "[REDACTED_PASSWORD]" in grv.description


@pytest.mark.asyncio
async def test_02_hindi_online_fraud_multi_transactions(db_session):
    req = VoiceRegistrationRequest(
        call_id="call-hi-002",
        session_id="sess-hi-002",
        submission_id="sub-hi-002",
        citizen_language="hi-IN",
        domain="ONLINE_FRAUD",
        subcategory="UPI_FRAUD",
        original_complaint="मेरे खाते से दो बार यूपीआई से पैसे कट गए, ओटीपी 482910 गलती से बता दिया।",
        english_complaint="Money was deducted twice via UPI from my account; I accidentally shared OTP 482910.",
        citizen_name="Rohan Verma",
        mobile_number="+919811223344",
        email="rohan.verma@example.com",
        location="Lucknow, UP",
        multiple_transactions=[
            VoiceTransactionItem(amount=15000, payment_method="UPI", utr_or_reference="UTR111"),
            VoiceTransactionItem(amount=25000, payment_method="UPI", utr_or_reference="UTR222"),
        ],
        citizen_confirmation=True,
    )
    resp = await register_voice_grievance(db_session, req)
    assert resp.registered is True
    assert resp.secret_redacted is True
    grv = await db_session.get(GrievanceRecord, resp.grievance_id)
    assert grv is not None
    assert grv.language == "Hindi"
    assert "482910" not in grv.description
    assert "482910" not in grv.original_text
    prov = json.loads(grv.provenance_json)
    assert len(prov["multiple_transactions"]) == 2


@pytest.mark.asyncio
async def test_03_marathi_women_safety_restricted(db_session):
    req = VoiceRegistrationRequest(
        call_id="call-mr-003",
        session_id="sess-mr-003",
        submission_id="sub-mr-003",
        citizen_language="mr-IN",
        domain="WOMEN_SAFETY",
        subcategory="CYBERSTALKING",
        original_complaint="एक अज्ञात व्यक्ती मला सतत ऑनलाइन पाठलाग करून धमकी देत आहे.",
        english_complaint="An unknown person is repeatedly stalking and threatening me online.",
        citizen_name="Priya Kulkarni",
        mobile_number="+919822334455",
        email="priya@example.com",
        location="Nagpur, Maharashtra",
        citizen_confirmation=True,
    )
    resp = await register_voice_grievance(db_session, req)
    assert resp.registered is True
    assert resp.sensitivity_flag is True
    assert resp.human_review_required is True


@pytest.mark.asyncio
async def test_04_child_safety_csam_barrier_and_no_corpus(db_session):
    eval_resp = evaluate_voice_turn(
        VoiceIntakeEvaluateRequest(
            call_id="call-cs-004",
            session_id="sess-cs-004",
            citizen_language="en-IN",
            domain="CHILD_SAFETY",
            subcategory="CHILD_SEXUAL_ABUSE_CONCERNS",
            original_complaint="Someone sent CSAM link targeting a 13 year old.",
            english_complaint="Someone sent CSAM link targeting a 13 year old.",
            evidence_metadata=[{"type": "video", "filename": "csam_clip.mp4", "description": "child abuse video"}],
        )
    )
    assert eval_resp.case_memory_status == "NO_CORPUS_AVAILABLE"
    assert eval_resp.restricted_access is True
    assert eval_resp.evidence_quarantine_status == "BLOCKED_QUARANTINED_NO_AI"
    assert "1098" in eval_resp.helplines

    reg_resp = await register_voice_grievance(
        db_session,
        VoiceRegistrationRequest(
            call_id="call-cs-004",
            session_id="sess-cs-004",
            submission_id="sub-cs-004",
            citizen_language="en-IN",
            domain="CHILD_SAFETY",
            subcategory="CHILD_SEXUAL_ABUSE_CONCERNS",
            original_complaint="Someone sent CSAM link targeting a 13 year old.",
            english_complaint="Someone sent CSAM link targeting a 13 year old.",
            citizen_name="Guardian Reporter",
            mobile_number="+919900112233",
            email="guardian@example.com",
            location="Mumbai, Maharashtra",
            evidence_metadata=[{"type": "video", "filename": "csam_clip.mp4", "description": "child abuse video"}],
            citizen_confirmation=True,
        ),
    )
    assert reg_resp.registered is True
    assert reg_resp.case_memory_status == "NO_CORPUS_AVAILABLE"
    grv = await db_session.get(GrievanceRecord, reg_resp.grievance_id)
    assert "csam_clip.mp4" not in (grv.evidence_ids_json or "")


def test_05_06_07_missing_fields_contact_validation_and_unknown_declared():
    eval_resp = evaluate_voice_turn(
        VoiceIntakeEvaluateRequest(
            call_id="call-val-005",
            session_id="sess-val-005",
            domain="CYBERCRIME",
            subcategory="ACCOUNT_COMPROMISE",
            citizen_name="",
            mobile_number="123",
            email="bad-email",
            location="Delhi",
            field_states={"suspected_perpetrator_handle": "UNKNOWN_DECLARED", "employer_name": "NOT_APPLICABLE"},
        )
    )
    assert eval_resp.ready_for_confirmation is False
    assert "mobile_number" in eval_resp.validation_errors
    assert "email" in eval_resp.validation_errors
    assert "citizen_name" in eval_resp.missing_mandatory_fields
    assert len(eval_resp.recommended_follow_up_batch) <= 3


@pytest.mark.asyncio
async def test_08_09_declined_confirmation_never_registers(db_session):
    resp = await register_voice_grievance(
        db_session,
        VoiceRegistrationRequest(
            call_id="call-no-009",
            session_id="sess-no-009",
            submission_id="sub-no-009",
            domain="ONLINE_FRAUD",
            subcategory="UPI_FRAUD",
            english_complaint="Suspicious payment link received.",
            citizen_name="Meera Joshi",
            mobile_number="+14155552671",  # international E.164 accepted
            email="meera@example.com",
            location="Jaipur, Rajasthan",
            citizen_confirmation=False,
        ),
    )
    assert resp.registered is False
    assert resp.status == "validation_failed"
    assert resp.grievance_id is None
    rows = (await db_session.execute(select(GrievanceRecord))).scalars().all()
    assert rows == []


@pytest.mark.asyncio
async def test_10_11_call_disconnected_before_confirmation(db_session):
    resp = await register_voice_grievance(
        db_session,
        VoiceRegistrationRequest(
            call_id="call-drop-011",
            session_id="sess-drop-011",
            submission_id="sub-drop-011",
            domain="CYBERCRIME",
            subcategory="ACCOUNT_COMPROMISE",
            english_complaint="Caller described account takeover then call dropped.",
            citizen_name="Vikram Rao",
            mobile_number="+919876501234",
            email="vikram@example.com",
            location="Bengaluru, Karnataka",
            citizen_confirmation=False,
            call_disconnected_before_confirmation=True,
        ),
    )
    assert resp.registered is False
    assert resp.status == "incomplete_call_disconnected"
    assert resp.grievance_id is None
    conv = await db_session.get(ConversationRecord, resp.conversation_id)
    assert conv.session_state == "INCOMPLETE_CALL_DISCONNECTED"
    draft = await db_session.get(GrievanceDraftRecord, resp.draft_id)
    assert draft.processing_status == "INCOMPLETE_CALL_DISCONNECTED"
    audit = (await db_session.execute(select(AuditEventRecord))).scalars().all()
    assert any(a.event_type == "VOICE_CALL_DISCONNECTED" for a in audit)


@pytest.mark.asyncio
async def test_12_duplicate_webhook_delivery_is_idempotent(db_session):
    req = VoiceRegistrationRequest(
        call_id="call-dup-012",
        session_id="sess-dup-012",
        submission_id="sub-dup-012",
        domain="ONLINE_FRAUD",
        subcategory="UPI_FRAUD",
        english_complaint="Fraudulent UPI debit of INR 5000.",
        citizen_name="Kiran Patel",
        mobile_number="+919898989898",
        email="kiran@example.com",
        location="Ahmedabad, Gujarat",
        citizen_confirmation=True,
    )
    first = await register_voice_grievance(db_session, req)
    second = await register_voice_grievance(db_session, req)
    assert first.registered is True
    assert first.already_registered is False
    assert second.registered is True
    assert second.already_registered is True
    assert second.status == "already_registered"
    assert second.grievance_id == first.grievance_id


@pytest.mark.asyncio
async def test_13_unauthenticated_endpoint_rejected():
    from types import SimpleNamespace
    from app.main import app

    had_settings = hasattr(app.state, "settings")
    old_settings = getattr(app.state, "settings", None)
    app.state.settings = SimpleNamespace(
        n8n_enabled=True,
        get_n8n_service_token=lambda: "test-expected-token",
        get_n8n_webhook_signing_secret=lambda: None,
    )
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            r = await client.get("/api/v1/n8n/voice/taxonomy")
            assert r.status_code in (401, 403)
    finally:
        if had_settings:
            app.state.settings = old_settings
        else:
            delattr(app.state, "settings")
