"""End-to-end contract and unit tests for CIPHER Gmail Intake (Workflows 03, 00, 04) and Unified Engine."""

import json
from pathlib import Path

from app.intake.unified_engine import (
    UnifiedIntakeEnvelope,
    is_automated_email_sender,
    process_grievance_turn,
    strip_gmail_quoted_reply,
)

PROD_DIR = Path(__file__).resolve().parents[1] / "docs" / "integrations" / "n8n" / "workflows" / "production"


def _load_wf(name: str) -> dict:
    return json.loads((PROD_DIR / name).read_text(encoding="utf-8"))


def test_gmail_quoted_reply_stripping_and_auto_sender_guard() -> None:
    raw = (
        "Yes, the location is Shivaji Nagar, near the bus stop.\n\n"
        "On Mon, Dec 14, 2026 at 10:00 AM CIPHER <thecoresapiens@gmail.com> wrote:\n"
        "> Where exactly is this problem occurring?"
    )
    assert strip_gmail_quoted_reply(raw) == "Yes, the location is Shivaji Nagar, near the bus stop."
    assert is_automated_email_sender("mailer-daemon@googlemail.com") is True
    assert is_automated_email_sender("googleaistudio-noreply@google.com") is True
    assert is_automated_email_sender("citizen@example.com", {"Auto-Submitted": "auto-replied"}) is True
    assert is_automated_email_sender("citizen@example.com", {"Auto-Submitted": "no"}) is False


def test_gmail_unified_engine_thread_scoped_multiturn_and_confirm() -> None:
    # Out-of-scope municipal complaints are politely rejected
    r_oos = process_grievance_turn(
        message_text="Illegal garbage dumping near Suryodaya Public Garden, Kothrud, Pune for 2 weeks.",
        intake_mode="FREEFORM",
        session_state="NEW",
    )
    assert r_oos["session_state"] == "OUT_OF_SCOPE"
    assert r_oos["should_register"] is False

    # Turn 1: partial supported grievance (ONLINE_FRAUD) via Gmail
    env1 = UnifiedIntakeEnvelope(
        session_id="gm:aditi@example.com:thread_001",
        channel="gmail",
        message_id="msg_001",
        citizen_id="aditi@example.com",
        message_text="₹8,500 was deducted from my Google Pay UPI account in Kothrud, Pune yesterday after clicking a fake KYC link.",
        source_language="en-IN",
        processing_mode="online",
        intake_mode="FREEFORM",
        action="MESSAGE",
    )
    r1 = process_grievance_turn(
        message_text=env1.message_text,
        intake_mode=env1.intake_mode,
        session_state="NEW",
    )
    assert r1["session_state"] == "AWAITING_DETAILS"
    missing_keys_1 = [f["key"] for f in r1["completeness"]["missing_fields"]]
    assert "incident_description" not in missing_keys_1
    assert "citizen_phone" in missing_keys_1

    # Turn 2: supply remaining details in same thread
    env2 = UnifiedIntakeEnvelope(
        session_id="gm:aditi@example.com:thread_001",
        channel="gmail",
        message_id="msg_002",
        citizen_id="aditi@example.com",
        message_text=(
            "Location: Kothrud, Pune\n"
            "Duration: 2 days\n"
            "Requested resolution: Trace the unauthorized UPI transaction and block the scammer account.\n"
            "Name: Aditi Kulkarni\n"
            "Phone: 9876501234\n"
            "Email: aditi@example.com"
        ),
        source_language="en-IN",
        processing_mode="online",
        intake_mode="FREEFORM",
        action="MESSAGE",
    )
    r2 = process_grievance_turn(
        message_text=env2.message_text,
        intake_mode=env2.intake_mode,
        session_state=r1["session_state"],
        existing_fields=r1["fields"],
    )
    assert r2["session_state"] == "AWAITING_CONFIRMATION"
    assert r2["completeness"]["missing_fields"] == []
    assert r2["completeness"]["captured_fields"]["citizen_name"] == "Aditi Kulkarni"
    assert r2["completeness"]["captured_fields"]["citizen_phone"] == "9876501234"


def test_workflow_03_gmail_intake_structure_and_guards() -> None:
    w03 = _load_wf("03_cipher_gmail_intake.json")
    assert w03["id"] == "SVFIJJkQJ2IaS8uV"
    nodes = {n["name"]: n for n in w03["nodes"]}

    trig = nodes["Gmail Trigger (thecoresapiens@gmail.com)"]
    assert trig["parameters"]["options"]["downloadAttachments"] is True
    assert "-from:thecoresapiens@gmail.com" in trig["parameters"]["filters"]["q"]

    filt_js = nodes["Filter Bounces, System Tests & Strip Quotes"]["parameters"]["jsCode"]
    assert "item.from.value" in filt_js
    assert "gm:${safeSender}:${threadId}" in filt_js
    assert "isSelf = senderEmail === 'thecoresapiens@gmail.com'" in filt_js
    assert "mr-IN" in filt_js and "hi-IN" in filt_js

    assert "Deduplicate & Restore Email Context" in nodes
    assert "Lookup Gmail Thread Session State" in nodes
    assert "Resolve Action, Language & Attachments" in nodes
    assert "Extract & Validate Email Attachments" in nodes
    assert "Collapse Attachment Batch" in nodes
    assert "Mark Gmail Message Processed" in nodes

    up = nodes["Upload Gmail Attachment to cipher-evidence-originals"]
    hdrs = {p["name"]: p["value"] for p in up["parameters"]["headerParameters"]["parameters"]}
    assert "Authorization" in hdrs and "SUPABASE_SECRET_KEY" in hdrs["Authorization"]
    assert hdrs.get("x-upsert") == "true"


def test_workflow_04_and_00_support_gmail_replies() -> None:
    w04 = _load_wf("04_cipher_evidence_processing.json")
    nodes04 = {n["name"]: n for n in w04["nodes"]}
    sw = nodes04["Has Citizen Update To Send?"]
    rules = sw["parameters"]["rules"]["values"]
    outputs = [r["outputKey"] for r in rules]
    assert "send_tg" in outputs
    assert "send_gm" in outputs
    assert "Lookup Latest Gmail Message For Thread" in nodes04
    assert "Send Updated Summary to Gmail" in nodes04

    w00 = _load_wf("00_cipher_core_grievance_processor.json")
    nodes00 = {n["name"]: n for n in w00["nodes"]}
    val_js = nodes00["Validate Provisional Schema & Merge Draft"]["parameters"]["jsCode"]
    assert "env.channel === 'gmail'" in val_js
    assert "Reply to this email with CONFIRM" in val_js
    assert "isValidLocation" in val_js and "isValidDuration" in val_js
    assert "To complete your grievance, please provide the following missing details" in val_js
