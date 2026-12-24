"""Targeted tests for Telegram Guided/Explain orchestration, completeness, pause/resume, and safety."""

from __future__ import annotations

from app.intake.unified_engine import (
    check_registration_preconditions,
    process_grievance_turn,
    validate_grievance_completeness,
)


def test_guided_mode_initialization_and_sequential_one_question_flow() -> None:
    # 1. Selecting Guided Grievance Registration asks first actual question immediately
    t1 = process_grievance_turn(message_text="mode:guided", intake_mode="FREEFORM", session_state="NEW")
    assert t1["intake_mode"] == "GUIDED"
    assert t1["session_state"] == "AWAITING_DETAILS"
    assert t1["current_question_key"] == "incident_description"
    assert "What problem are you facing?" in t1["reply_text"]
    assert "specific task, document" not in t1["reply_text"].lower()

    # 2. Problem description (supported CYBERCRIME incident) -> advances to location
    t2 = process_grievance_turn(
        message_text="Someone created a fake Instagram profile using my photographs and is threatening me.",
        intake_mode=t1["intake_mode"],
        session_state=t1["session_state"],
        existing_fields=t1["fields"],
        current_question_key=t1["current_question_key"],
    )
    assert t2["current_question_key"] == "location"
    assert "Where exactly is this problem occurring?" in t2["reply_text"]

    # 3. Location -> advances to duration
    t3 = process_grievance_turn(
        message_text="Kothrud, Pune",
        intake_mode=t2["intake_mode"],
        session_state=t2["session_state"],
        existing_fields=t2["fields"],
        current_question_key=t2["current_question_key"],
    )
    assert t3["current_question_key"] == "incident_duration"
    assert "Since when" in t3["reply_text"]

    # 4. Duration -> advances to requested_resolution
    t4 = process_grievance_turn(
        message_text="For the past 10 days",
        intake_mode=t3["intake_mode"],
        session_state=t3["session_state"],
        existing_fields=t3["fields"],
        current_question_key=t3["current_question_key"],
    )
    assert t4["current_question_key"] == "requested_resolution"

    # 5. Resolution -> advances to citizen_name
    t5 = process_grievance_turn(
        message_text="Investigate and remove the fake impersonating account",
        intake_mode=t4["intake_mode"],
        session_state=t4["session_state"],
        existing_fields=t4["fields"],
        current_question_key=t4["current_question_key"],
    )
    assert t5["current_question_key"] == "citizen_name"

    # 6. Name -> advances to citizen_phone
    t6 = process_grievance_turn(
        message_text="Aarav Sharma",
        intake_mode=t5["intake_mode"],
        session_state=t5["session_state"],
        existing_fields=t5["fields"],
        current_question_key=t5["current_question_key"],
    )
    assert t6["current_question_key"] == "citizen_phone"

    # 7. Valid phone -> proceeds directly to review summary (never auto-registers!)
    t7 = process_grievance_turn(
        message_text="9876543210",
        intake_mode=t6["intake_mode"],
        session_state=t6["session_state"],
        existing_fields=t6["fields"],
        current_question_key=t6["current_question_key"],
    )
    assert t7["session_state"] == "AWAITING_CONFIRMATION"
    assert t7["show_review_buttons"] is True
    assert t7["should_register"] is False
    assert "Grievance Summary" in t7["reply_text"]
    assert "Aarav Sharma" in t7["reply_text"]
    assert "9876543210" in t7["reply_text"]


def test_explain_mode_extracts_complete_narrative_and_preserves_prior_fields() -> None:
    t0 = process_grievance_turn(message_text="mode:freeform")
    assert t0["intake_mode"] == "FREEFORM"
    assert "describe your grievance" in t0["reply_text"].lower()

    narrative = (
        "Someone created a fake Instagram profile using my photographs and has been "
        "sending anonymous threatening messages for the past 10 days. I request the cybercrime unit to investigate "
        "and remove the fake profile as soon as possible.\n"
        "**Location:** Kothrud, Pune\n"
        "**Issue Duration:** 10 days\n"
        "**Requested Resolution:** Investigate and remove the impersonating social media profile."
    )
    t1 = process_grievance_turn(
        message_text=narrative,
        intake_mode=t0["intake_mode"],
        session_state=t0["session_state"],
        existing_fields=t0["fields"],
    )
    assert t1["session_state"] == "AWAITING_DETAILS"
    # Only citizen_name and citizen_phone should remain missing
    missing_keys = [m["key"] for m in t1["completeness"]["missing_fields"]]
    assert missing_keys == ["citizen_name", "citizen_phone"]
    assert t1["current_question_key"] == "citizen_name"

    # Asking "What more required details are needed?" lists actual missing fields
    t_inq = process_grievance_turn(
        message_text="What more required details are needed?",
        intake_mode=t1["intake_mode"],
        session_state=t1["session_state"],
        existing_fields=t1["fields"],
        current_question_key=t1["current_question_key"],
    )
    assert "Your full name" in t_inq["reply_text"]
    assert "Contact mobile number" in t_inq["reply_text"]
    assert "payment platform" not in t_inq["reply_text"].lower()

    # Providing name + phone in one message reaches review immediately (email remains optional)
    t2 = process_grievance_turn(
        message_text="My name is Priya Deshmukh, mobile 9823012345",
        intake_mode=t_inq["intake_mode"],
        session_state=t_inq["session_state"],
        existing_fields=t_inq["fields"],
        current_question_key=t_inq["current_question_key"],
    )
    assert t2["session_state"] == "AWAITING_CONFIRMATION"
    assert t2["show_review_buttons"] is True
    assert t2["should_register"] is False
    assert "Optional — not provided" in t2["reply_text"]


def test_payment_keywords_and_sensitive_credentials_do_not_contaminate_grievance() -> None:
    t1 = process_grievance_turn(
        message_text="Someone hacked my email account and is threatening me online for 10 days.",
        intake_mode="GUIDED",
        session_state="AWAITING_DETAILS",
        current_question_key="incident_description",
    )
    # Citizen sends a PIN -> warned, ignored, pending question preserved
    t_pin = process_grievance_turn(
        message_text="1234 is my UPI PIN",
        intake_mode=t1["intake_mode"],
        session_state=t1["session_state"],
        existing_fields=t1["fields"],
        current_question_key=t1["current_question_key"],
    )
    assert t_pin["sensitive_credential_detected"] is True
    assert "do not share PINs, OTPs, passwords" in t_pin["reply_text"]
    assert "1234" not in str(t_pin["fields"])
    assert t_pin["current_question_key"] == t1["current_question_key"]

    # Mentioning Paytm or Online must NOT switch into generic payment-platform intake
    t_paytm = process_grievance_turn(
        message_text="Paytm",
        intake_mode="GUIDED",
        session_state=t_pin["session_state"],
        existing_fields=t_pin["fields"],
        current_question_key=t_pin["current_question_key"],
    )
    assert "payment_platform" not in t_paytm["fields"]
    assert "transaction or support request" not in t_paytm["reply_text"].lower()

    t_online = process_grievance_turn(
        message_text="Online",
        intake_mode="GUIDED",
        session_state=t_paytm["session_state"],
        existing_fields=t_paytm["fields"],
        current_question_key=t_paytm["current_question_key"],
    )
    assert "payment platform" not in t_online["reply_text"].lower()


def test_pause_resume_edit_and_explicit_confirmation_gate() -> None:
    t1 = process_grievance_turn(
        message_text="Someone created a fake Facebook profile with my photos and is harassing me in Kothrud, Pune for 10 days. Requested Resolution: Take down the fake profile.",
        intake_mode="GUIDED",
        session_state="AWAITING_DETAILS",
    )
    t_pause = process_grievance_turn(
        message_text="No, I do not want to file my grievance now.",
        intake_mode=t1["intake_mode"],
        session_state=t1["session_state"],
        existing_fields=t1["fields"],
        current_question_key=t1["current_question_key"],
    )
    assert t_pause["draft_status"] == "PAUSED"
    assert t_pause["fields"] == t1["fields"]
    assert "saved" in t_pause["reply_text"].lower()

    # Resume with "File my grievance" -> restores draft, does NOT register
    t_res = process_grievance_turn(
        message_text="File my grievance",
        intake_mode=t_pause["intake_mode"],
        session_state=t_pause["session_state"],
        draft_status=t_pause["draft_status"],
        existing_fields=t_pause["fields"],
        current_question_key=t_pause["current_question_key"],
    )
    assert t_res["draft_status"] == "ACTIVE"
    assert t_res["should_register"] is False
    assert t_res["current_question_key"] == "citizen_name"

    # Complete remaining fields
    t_done = process_grievance_turn(
        message_text="Name: Rohan Kulkarni\n9876501234",
        intake_mode=t_res["intake_mode"],
        session_state=t_res["session_state"],
        existing_fields=t_res["fields"],
        current_question_key=t_res["current_question_key"],
    )
    assert t_done["session_state"] == "AWAITING_CONFIRMATION"
    assert t_done["should_register"] is False

    # Edit flow preserves draft and allows update
    t_edit = process_grievance_turn(
        message_text="confirm:edit",
        intake_mode=t_done["intake_mode"],
        session_state=t_done["session_state"],
        existing_fields=t_done["fields"],
    )
    assert t_edit["session_state"] == "AWAITING_DETAILS"

    # Explicit confirmation triggers registration; duplicate check returns already_registered
    t_conf = process_grievance_turn(
        message_text="confirm:submit",
        intake_mode=t_done["intake_mode"],
        session_state="AWAITING_CONFIRMATION",
        existing_fields=t_done["fields"],
    )
    assert t_conf["should_register"] is True
    comp = validate_grievance_completeness(t_done["fields"])
    assert comp["is_complete"] is True
    dup = check_registration_preconditions(
        "SUBMITTED",
        "CYBERCRIME",
        t_done["fields"],
        [],
        True,
        already_registered_grievance_id="CIPHER-20261214-TEST1",
    )
    assert dup == {"ok": True, "already_registered": True, "grievance_id": "CIPHER-20261214-TEST1"}

    # Out-of-scope civic complaint is rejected
    t_oos = process_grievance_turn(
        message_text="Potholes and garbage dumping near the bus stop for 2 weeks.",
        intake_mode="FREEFORM",
        session_state="NEW",
    )
    assert t_oos["session_state"] == "OUT_OF_SCOPE"
    assert t_oos["should_register"] is False
