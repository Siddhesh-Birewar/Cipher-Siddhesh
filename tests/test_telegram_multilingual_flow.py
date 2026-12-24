"""Focused tests for Telegram /language command, multilingual onboarding, switching, and bilingual registration."""

from __future__ import annotations

import json
from pathlib import Path

from app.intake.telegram_sarvam_agent import (
    VERIFIED_TELEGRAM_LANGUAGE_CODES,
    build_verified_language_keyboard,
    resolve_language_selection,
)
from app.intake.unified_engine import (
    apply_language_switch_to_session,
    build_bilingual_grievance_payload,
    process_grievance_turn,
    resolve_authoritative_language_context,
    validate_grievance_completeness,
)
from app.telegram.commands import handle_bot_command


def test_language_command_and_bot_mention_recognition() -> None:
    reply, sel = handle_bot_command("/language@CIPHER_Intake_Bot")
    assert sel is None
    assert "CIPHER supports" in reply

    reply_mr, sel_mr = handle_bot_command("/language@CIPHER_Intake_Bot", "Marathi")
    assert sel_mr == "Marathi"
    assert "Marathi" in reply_mr

    reply_bad, sel_bad = handle_bot_command("/language", "Klingon")
    assert sel_bad is None
    assert "not in the supported language list" in reply_bad


def test_verified_10_language_inline_keyboard_and_callbacks() -> None:
    kb = build_verified_language_keyboard()
    buttons = [btn for row in kb for btn in row]
    assert len(buttons) == 10
    assert [b["callback_data"] for b in buttons] == [f"lang:{c}" for c in VERIFIED_TELEGRAM_LANGUAGE_CODES]
    labels = {b["callback_data"]: b["text"] for b in buttons}
    assert labels["lang:en-IN"] == "English"
    assert labels["lang:hi-IN"] == "हिन्दी — Hindi"
    assert labels["lang:mr-IN"] == "मराठी — Marathi"
    assert resolve_language_selection("lang:mr-IN") == "mr-IN"
    assert resolve_language_selection("मराठी") == "mr-IN"


def test_authoritative_language_context_and_mid_session_switch_preserves_draft() -> None:
    ctx_mr = resolve_authoritative_language_context(selected_code="mr-IN", selection_source="explicit_selection")
    assert ctx_mr["language_code"] == "mr-IN"
    assert ctx_mr["language_name"] == "Marathi"
    assert ctx_mr["native_name"] == "मराठी"
    assert ctx_mr["translation_model"] == "mayura:v1"

    fields = {
        "incident_description": {"value_text": "शिवाजी नगरमधील पथदिवे १० दिवसांपासून बंद आहेत.", "value_status": "PROVIDED"},
        "location": {"value_text": "शिवाजी नगर बस स्टॉप जवळ", "value_status": "PROVIDED"},
        "incident_duration": {"value_text": "10 दिवस", "value_status": "PROVIDED"},
    }
    switched = apply_language_switch_to_session(
        session_fields=fields,
        original_complaint_text="शिवाजी नगरमधील पथदिवे १० दिवसांपासून बंद आहेत.",
        normalized_complaint_text="Streetlights in Shivaji Nagar have not been working for 10 days.",
        new_language_code="hi-IN",
        session_state="AWAITING_DETAILS",
        current_question_key="requested_resolution",
        source_language_code="mr-IN",
    )
    assert switched["draft_preserved"] is True
    assert switched["language_context"]["language_code"] == "hi-IN"
    assert switched["original_complaint_text"] == "शिवाजी नगरमधील पथदिवे १० दिवसांपासून बंद आहेत."
    assert switched["original_source_language"] == "mr-IN"
    assert switched["fields"]["location"]["value_text"] == "शिवाजी नगर बस स्टॉप जवळ"
    assert switched["current_question_key"] == "requested_resolution"


def test_bilingual_grievance_registration_keeps_citizen_language_primary() -> None:
    payload = build_bilingual_grievance_payload(
        citizen_language_code="mr-IN",
        original_text="शिवाजी नगरमधील पथदिवे १० दिवसांपासून बंद आहेत. कृपया तात्काळ दुरुस्ती करावी.",
        normalized_english_text="Streetlights in Shivaji Nagar have not been working for 10 days. Please repair immediately.",
        structured_fields={"location": {"value_text": "शिवाजी नगर"}},
        translation_provenance={"provider": "sarvam", "model": "mayura:v1"},
    )
    assert payload["language"] == "Marathi"
    assert payload["language_code"] == "mr-IN"
    assert payload["description"] == payload["original_text"]
    assert "शिवाजी नगरमधील" in payload["description"]
    assert "Streetlights in Shivaji Nagar" in payload["normalized_text"]
    assert payload["provenance"]["translation_provenance"]["model"] == "mayura:v1"


def test_workflows_00_and_02_have_multilingual_and_language_command_nodes() -> None:
    w02 = json.loads(Path("docs/integrations/n8n/workflows/production/02_cipher_telegram_intake.json").read_text(encoding="utf-8"))
    w02_names = {n["name"] for n in w02["nodes"]}
    assert "Lookup Citizen Language Preference" in w02_names
    assert "Send Language Picker Keyboard" in w02_names
    assert "Persist Citizen Language Preference" in w02_names
    assert "Send First-Time Language Picker" in w02_names
    assert "Sarvam Translate Language Reply" in w02_names

    w00 = json.loads(Path("docs/integrations/n8n/workflows/production/00_cipher_core_grievance_processor.json").read_text(encoding="utf-8"))
    w00_names = {n["name"] for n in w00["nodes"]}
    assert "Build Channel Output Envelope" in w00_names
    assert "Needs Citizen Reply Translation?" in w00_names
    assert "Sarvam Translate Citizen Reply" in w00_names
    assert "Finalize Translated Reply" in w00_names


def test_theft_narrative_and_email_do_not_corrupt_description_or_citizen_name() -> None:
    """Reproduces Tests C, D, E: 'I am concerned that...' must never set citizen_name; email must never overwrite description."""
    theft_msg = (
        "I want to report a mobile phone theft that occurred near the Shivaji Nagar bus stand in Pune. "
        "Yesterday evening, I was waiting for a bus when I noticed that my mobile phone was missing from my bag. "
        "I am concerned that the phone may be misused to access my personal information. "
        "I request the police department to register my complaint, investigate the incident, and help trace the stolen phone.\n"
        "Grievance Category: Crime – Theft\n"
        "Location: Near Shivaji Nagar Bus Stand, Pune\n"
        "Issue Duration: Yesterday evening\n"
        "Requested Resolution: Register the complaint, investigate the theft, and help recover the stolen phone."
    )
    t1 = process_grievance_turn(message_text=theft_msg, intake_mode="FREEFORM", session_state="AWAITING_DETAILS")
    assert "mobile phone theft" in t1["fields"]["incident_description"]["value_text"]
    assert "citizen_name" not in t1["fields"] or t1["fields"].get("citizen_name", {}).get("value_text") != "concerned that the"
    assert t1["current_question_key"] == "citizen_name"

    # Tap Edit Details then send email -> email goes ONLY to citizen_email, never overwrites incident_description
    t_edit = process_grievance_turn(
        message_text="confirm:edit",
        intake_mode="FREEFORM",
        session_state="AWAITING_CONFIRMATION",
        existing_fields=t1["fields"],
    )
    assert t_edit["current_question_key"] != "incident_description"

    t_email = process_grievance_turn(
        message_text="my gmail is shubham392007@gmail.com",
        intake_mode="FREEFORM",
        session_state="AWAITING_DETAILS",
        existing_fields=t_edit["fields"],
        current_question_key=t_edit["current_question_key"],
    )
    assert t_email["fields"]["citizen_email"]["value_text"] == "shubham392007@gmail.com"
    assert "mobile phone theft" in t_email["fields"]["incident_description"]["value_text"]
    assert "shubham392007@gmail.com" not in t_email["fields"]["incident_description"]["value_text"]


def test_corrupted_draft_rejected_before_review_and_registration() -> None:
    """Reproduces Tests F & G: corrupted description/name blocks review and confirmation registration."""
    corrupted = {
        "incident_description": {"value_text": "my gmail is shubham392007@gmail.com", "value_status": "PROVIDED"},
        "location": {"value_text": "Near Shivaji Nagar Bus Stand, Pune", "value_status": "PROVIDED"},
        "incident_duration": {"value_text": "Yesterday evening", "value_status": "PROVIDED"},
        "requested_resolution": {"value_text": "Register and investigate the theft", "value_status": "PROVIDED"},
        "citizen_name": {"value_text": "concerned that the", "value_status": "PROVIDED"},
        "citizen_phone": {"value_text": "8530823034", "value_status": "PROVIDED"},
        "citizen_email": {"value_text": "shubham392007@gmail.com", "value_status": "PROVIDED"},
    }
    comp = validate_grievance_completeness(corrupted)
    assert comp["is_complete"] is False
    invalid_keys = {x["key"] for x in comp["invalid_fields"]}
    assert invalid_keys == {"incident_description", "citizen_name"}

    # Confirming with corrupted fields must block registration
    t_conf = process_grievance_turn(
        message_text="confirm:submit",
        intake_mode="FREEFORM",
        session_state="AWAITING_CONFIRMATION",
        existing_fields=corrupted,
    )
    assert t_conf["should_register"] is False
    assert t_conf["session_state"] == "AWAITING_DETAILS"


def test_rohan_mehta_upi_fraud_extracts_spaced_phone_date_location_without_stale_data() -> None:
    msg = (
        "Hello, my name is Rohan Mehta. I am from Pune. I want to report an online payment fraud that happened to me on 12 December 2026.\n"
        "I received a phone call from someone claiming to be a customer support executive. He told me that I needed to complete a verification process and sent me a link. "
        "After I opened the link, ₹8,500 was unexpectedly deducted from my bank account through UPI.\n"
        "Please help me investigate this incident, trace the transaction and recover my money.\n"
        "My name is Rohan Mehta, my mobile number is +91 90000 00000, and my email address is rohan.mehta.cybertest@example.com."
    )
    t = process_grievance_turn(message_text=msg, intake_mode="FREEFORM", session_state="NEW")
    assert t["fields"]["citizen_name"]["value_text"] == "Rohan Mehta"
    assert t["fields"]["citizen_phone"]["value_text"] == "9000000000"
    assert t["fields"]["citizen_email"]["value_text"] == "rohan.mehta.cybertest@example.com"
    assert t["fields"]["location"]["value_text"] == "Pune"
    assert t["fields"]["incident_duration"]["value_text"] == "12 December 2026"
    assert t["fields"]["category"]["value_text"] == "Financial / Cyber Grievance"
    assert t["session_state"] == "AWAITING_CONFIRMATION"

