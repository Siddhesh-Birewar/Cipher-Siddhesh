"""Comprehensive tests for CIPHER Unified Multi-Channel Grievance Engine (24 scenarios)."""

from __future__ import annotations

import time
import pytest

from app.intake.telegram_sarvam_agent import (
    LANGUAGE_CATALOG,
    detect_and_redact_sensitive_input,
    get_language_capability,
    resolve_language_selection,
)
from app.intake.unified_engine import (
    ChannelIsolationError,
    LocalModeUnavailableError,
    RegistrationProtocolError,
    SESSION_STATES,
    UnifiedIntakeEnvelope,
    build_channel_outbox_record,
    build_storage_object_key,
    check_evidence_completion_barrier,
    check_registration_preconditions,
    classify_domain_from_text,
    compute_missing_fields,
    compute_operational_metrics,
    compute_snapshot_digest,
    enforce_processing_mode,
    get_domain_field_specs,
    is_automated_email_sender,
    merge_and_detect_contradictions,
    route_evidence_queue,
    sanitize_error_for_log,
    strip_gmail_quoted_reply,
    validate_state_transition,
    verify_local_processing_available,
)
from app.intake.whatsapp_cloud import (
    build_whatsapp_language_list,
    check_service_window,
    is_allowed_meta_media_url,
    normalize_whatsapp_webhook,
    should_advance_delivery_status,
)


def test_telegram_freeform_and_guided_converge_on_workflow_00_envelope() -> None:
    env_free = UnifiedIntakeEnvelope(
        session_id="tg:1001:1001",
        channel="telegram",
        message_id="upd_1",
        citizen_id="cit_1",
        message_text="Fraudulent UPI debit in Pune",
        source_language="en-IN",
        processing_mode="online",
        intake_mode="FREEFORM",
    )
    env_guided = UnifiedIntakeEnvelope(
        session_id="tg:1002:1002",
        channel="telegram",
        message_id="upd_2",
        citizen_id="cit_2",
        message_text="/start guided",
        source_language="hi-IN",
        processing_mode="online",
        intake_mode="GUIDED",
    )
    assert env_free.intake_mode == "FREEFORM"
    assert env_guided.intake_mode == "GUIDED"
    assert route_evidence_queue("telegram", "online")["queue"] == "online_sarvam"
    with pytest.raises(ChannelIsolationError):
        enforce_processing_mode("telegram", "local")
    with pytest.raises(ChannelIsolationError):
        enforce_processing_mode("gmail", "local")
    with pytest.raises(ChannelIsolationError):
        enforce_processing_mode("whatsapp", "local")


def test_multilingual_selection_voice_and_domain_schemas() -> None:
    assert len(LANGUAGE_CATALOG) == 11
    assert resolve_language_selection("मराठी") == "mr-IN"
    assert resolve_language_selection("اردو") == "ur-IN"
    assert get_language_capability("ur-IN")["requires_translation_bridge"] is True
    assert classify_domain_from_text("Unauthorized UPI debit from bank") == "financial_fraud"
    assert classify_domain_from_text("Village land encroachment near Khasra 42") == "land_property"
    land_keys = {f["key"] for f in get_domain_field_specs("land_property")}
    assert {"title", "incident_description", "location", "survey_or_parcel_number"}.issubset(land_keys)


def test_gmail_thread_quoted_stripping_and_auto_reply_filtering() -> None:
    raw_email = (
        "Attached is my bank statement showing Rs. 15,000 debit on Dec 5.\n\n"
        "On Dec 5, 2026 at 10:00 AM CIPHER <thecoresapiens@gmail.com> wrote:\n"
        "> Please share the transaction date and statement.\n"
    )
    stripped = strip_gmail_quoted_reply(raw_email)
    assert "bank statement showing Rs. 15,000 debit" in stripped
    assert "Please share the transaction date" not in stripped
    assert is_automated_email_sender("mailer-daemon@googlemail.com") is True
    assert is_automated_email_sender("citizen@example.com", {"Auto-Submitted": "auto-replied"}) is True
    assert is_automated_email_sender("citizen@example.com", {}) is False


def test_whatsapp_multimedia_statuses_and_pii_free_storage_keys() -> None:
    events = normalize_whatsapp_webhook(
        {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "id": "waba_1",
                    "changes": [
                        {
                            "field": "messages",
                            "value": {
                                "metadata": {"phone_number_id": "1493579687178185"},
                                "messages": [
                                    {"from": "919999900001", "id": "wamid.T1", "timestamp": "1796970000", "type": "voice", "voice": {"id": "m1", "mime_type": "audio/ogg"}},
                                    {"from": "919999900001", "id": "wamid.T2", "timestamp": "1796970005", "type": "image", "image": {"id": "m2", "mime_type": "image/jpeg", "caption": "Receipt"}},
                                ],
                                "statuses": [
                                    {"id": "wamid.OUT1", "status": "delivered", "timestamp": "1796970010", "recipient_id": "919999900001"}
                                ],
                            },
                        }
                    ],
                }
            ],
        }
    )
    assert [e.kind for e in events] == ["message", "message", "status"]
    assert events[0].initial_evidence_state == "STORED_PENDING_REVIEW"
    assert events[1].initial_evidence_state == "STORED_PENDING_REVIEW"
    assert should_advance_delivery_status("read", "sent") is False
    assert is_allowed_meta_media_url("https://lookaside.fbsbx.com/whatsapp_business/attachments/?mid=1") is True
    assert check_service_window(time.time() - 100, time.time())[0] is True
    assert len(build_whatsapp_language_list(1)["action"]["sections"][0]["rows"]) == 10

    obj_key = build_storage_object_key("whatsapp", "sess_99", "art_abc123", "jpg")
    assert "919999900001" not in obj_key
    assert obj_key.startswith("whatsapp/") and obj_key.endswith("/art_abc123.jpg")


def test_evidence_barrier_complementary_docs_contradictions_and_corrections() -> None:
    ok_wait, blocking, _ = check_evidence_completion_barrier(
        [{"artifact_id": "a1", "artifact_status": "SUCCEEDED"}, {"artifact_id": "a2", "artifact_status": "PROCESSING"}]
    )
    assert ok_wait is False and blocking == ["a2"]

    ok_fail, _, manual = check_evidence_completion_barrier(
        [{"artifact_id": "a1", "artifact_status": "SUCCEEDED"}, {"artifact_id": "a2", "artifact_status": "UNSUPPORTED"}]
    )
    assert ok_fail is True and manual == ["a2"]

    fields, _, _ = merge_and_detect_contradictions({}, {"incident_date": "2026-12-01", "title": "UPI Debit"}, source="citizen")
    fields, _, _ = merge_and_detect_contradictions(fields, {"location": "Pune"}, source="artifact_ocr", source_artifact_id="a1")
    fields, contradictions, _ = merge_and_detect_contradictions(
        fields, {"incident_date": "2026-12-03"}, source="artifact_ocr", source_artifact_id="a1"
    )
    assert len(contradictions) == 1
    assert fields["incident_date"]["value_status"] == "CONFLICTING"
    assert len(fields["incident_date"]["original_values"]) == 2
    assert any(m["key"] == "incident_date" for m in compute_missing_fields("financial_fraud", fields))

    # Citizen correction resolves conflict cleanly without redaction failure
    fields, _, _ = merge_and_detect_contradictions(fields, {"incident_date": "2026-12-01"}, source="citizen_correction")
    assert fields["incident_date"]["value_status"] == "PROVIDED"
    assert detect_and_redact_sensitive_input("my UPI PIN is 1234").detected is True


def test_registration_protocol_outbox_local_no_fallback_and_monitoring() -> None:
    assert len(SESSION_STATES) == 11
    validate_state_transition("COLLECTING", "PROCESSING_ARTIFACTS")
    validate_state_transition("AWAITING_REVIEW", "AWAITING_CONFIRMATION")
    with pytest.raises(RegistrationProtocolError):
        validate_state_transition("COLLECTING", "SUBMITTED")

    with pytest.raises(LocalModeUnavailableError):
        verify_local_processing_available(False)

    fields = {
        "title": {"value_text": "Road Damage", "value_status": "PROVIDED"},
        "incident_description": {"value_text": "Large pothole", "value_status": "PROVIDED"},
        "incident_date": {"value_text": "2026-12-05", "value_status": "PROVIDED"},
        "location": {"value_text": "Pune", "value_status": "PROVIDED"},
        "impact": {"value_text": "Traffic hazard", "value_status": "PROVIDED"},
        "requested_resolution": {"value_text": "Repair road", "value_status": "PROVIDED"},
        "utility_service_type": {"value_text": "roads", "value_status": "PROVIDED"},
    }
    artifacts = [{"artifact_id": "a1", "artifact_status": "SUCCEEDED"}]
    assert check_registration_preconditions("AWAITING_CONFIRMATION", "public_utilities", fields, artifacts, True)["already_registered"] is False
    assert check_registration_preconditions("AWAITING_CONFIRMATION", "public_utilities", fields, artifacts, True, already_registered_grievance_id="GRV-001")["already_registered"] is True

    digest1 = compute_snapshot_digest(fields, ["a1"])
    digest2 = compute_snapshot_digest(fields, ["a1", "a2"])
    assert digest1 != digest2

    outbox = build_channel_outbox_record(
        outbox_id="out_1",
        grievance_id="GRV-001",
        conversation_id="conv_1",
        channel="gmail",
        recipient_ref="citizen@example.com",
        reply_context={"threadId": "th_1"},
        language_code="en-IN",
    )
    assert outbox["idempotency_key"] == "reg_ack:GRV-001:gmail"
    assert "not an official police FIR" in outbox["payload_json"]

    assert "[REDACTED_SECRET]" in sanitize_error_for_log("Failed with key sk_live_abc12345")
    metrics = compute_operational_metrics(
        sessions=[{"session_state": "AWAITING_CONFIRMATION"}, {"session_state": "SUBMITTED"}],
        artifact_jobs=[{"artifact_status": "PROCESSING", "processing_mode": "online", "provider_name": "sarvam-doc", "attempt_count": 1}],
        outbox_items=[{"status": "FAILED"}],
        latencies_ms=[120.0, 180.0],
    )
    assert metrics["active_intake_sessions"] == 1
    assert metrics["registered_grievances"] == 1
    assert metrics["pending_artifacts"] == 1
    assert metrics["notification_failures"] == 1
