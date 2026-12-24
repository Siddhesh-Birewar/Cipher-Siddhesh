"""Comprehensive tests for CIPHER Child Safety Subcategory Schema Registry (all 15 exact subcategories),
CSAM/prohibited-media quarantine barrier, direct-child pathway, safe guardian contact, POCSO escalation
boundary, official route mapping, Observatory redaction, 135-combination matrix, and FastAPI routes.

Uses strictly harmless synthetic metadata placeholders — NEVER actual CSAM or explicit material.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.intake.child_safety import (
    CHILD_SAFETY_OFFICIAL_ROUTE_MAPPINGS,
    CHILD_SAFETY_SCHEMA_REGISTRY,
    CHILD_SAFETY_SCHEMA_VERSION,
    SafeGuardianContactPreference,
    build_neutral_child_notification_preview,
    classify_child_safety_evidence_barrier,
    evaluate_child_safety_completion,
    get_child_emergency_advisory,
    make_pseudonymous_child_ref,
    redact_child_safety_for_observatory,
)
from app.intake.child_safety.common_fields import CS_HIGHLY_RESTRICTED_IDENTITY_KEYS
from app.intake.child_safety.router import router as child_safety_router
from app.policy.master import SUBCATEGORIES_BY_PRIMARY, _slug_code


def _make_test_client() -> TestClient:
    app = FastAPI()
    app.include_router(child_safety_router)
    return TestClient(app)


def test_exact_15_child_safety_subcategories_match_category_master() -> None:
    expected = [_slug_code(label) for label in SUBCATEGORIES_BY_PRIMARY["CHILD_SAFETY"]]
    assert len(expected) == 15
    assert list(CHILD_SAFETY_SCHEMA_REGISTRY.keys()) == expected
    assert set(CHILD_SAFETY_OFFICIAL_ROUTE_MAPPINGS.keys()) == set(expected)

    # Every blueprint must have distinct subcategory-specific fields and no restricted identity collection
    specific_signatures: set[tuple[str, ...]] = set()
    for code, bp in CHILD_SAFETY_SCHEMA_REGISTRY.items():
        assert bp.primary_domain == "CHILD_SAFETY"
        assert bp.schema_version == CHILD_SAFETY_SCHEMA_VERSION
        field_keys = {f.canonical_key for f in bp.fields}
        assert field_keys.isdisjoint(CS_HIGHLY_RESTRICTED_IDENTITY_KEYS), f"Restricted identity key in {code}"
        spec = tuple(sorted(f.canonical_key for f in bp.fields if f.field_group == "subcategory_specific"))
        assert len(spec) >= 3, f"Too few specific fields in {code}"
        specific_signatures.add(spec)
    assert len(specific_signatures) == 15, "All 15 subcategories must have distinct field sets"


def test_official_route_mappings_do_not_over_assign_ncrp_anonymous() -> None:
    eligible = [c for c, m in CHILD_SAFETY_OFFICIAL_ROUTE_MAPPINGS.items() if m["ncrp_anonymous_eligible"]]
    assert set(eligible) == {"CHILD_SEXUAL_ABUSE_CONCERNS", "ONLINE_EXPLOITATION"}
    for offline in ("PHYSICAL_ABUSE", "CORPORAL_PUNISHMENT", "CHILD_LABOUR_AND_EXPLOITATION", "NEGLECT_AND_ABANDONMENT", "MISSING_OR_ENDANGERED_CHILDREN", "UNSAFE_SCHOOL_TRANSPORT"):
        assert CHILD_SAFETY_OFFICIAL_ROUTE_MAPPINGS[offline]["ncrp_anonymous_eligible"] is False


def test_csam_evidence_barrier_blocks_all_ai_and_previews() -> None:
    barrier = classify_child_safety_evidence_barrier(
        [
            {"evidence_id": "synth-ev-1", "upload_category": "csam_suspected_media", "note": "harmless synthetic test"},
            {"evidence_id": "synth-ev-2", "description": "platform report ticket confirmation ID"},
        ],
        subcategory_code="ONLINE_EXPLOITATION",
    )
    assert barrier.prohibited_content_suspected is True
    assert barrier.quarantine_status == "QUARANTINED_NO_AI_NO_PREVIEW"
    assert barrier.allow_ocr is False
    assert barrier.allow_llm_processing is False
    assert barrier.allow_vision_model is False
    assert barrier.allow_transcription is False
    assert barrier.allow_embedding_or_case_memory is False
    assert barrier.allow_inline_preview_or_thumbnail is False
    assert barrier.allow_ordinary_download is False
    assert barrier.allow_notification_forwarding is False
    assert barrier.legal_safeguarding_review_required is True
    assert barrier.blocked_evidence_refs == ["synth-ev-1"]
    assert barrier.safe_metadata_only_refs == ["synth-ev-2"]

    unknown = classify_child_safety_evidence_barrier(
        [{"evidence_id": "synth-unk-1", "safety_verified": False}]
    )
    assert unknown.quarantine_status == "UNKNOWN_HELD_FROM_AUTOMATION"
    assert unknown.allow_ocr is False
    assert unknown.allow_llm_processing is False


def test_direct_child_pathway_and_immediate_danger_escalation() -> None:
    bp, readiness, pkg = evaluate_child_safety_completion(
        subcategory_code="ONLINE_GROOMING",
        fields={
            "reporter_is_affected_child": True,
            "complainant_role": "direct_child",
            "child_currently_safe": "NO",
            "incident_description_safe": "An unknown person from an online game asked for a planned meeting alone and told me not to tell my parents.",
        },
        language="mr",
    )
    assert bp.subcategory_code == "ONLINE_GROOMING"
    assert len(readiness.recommended_batch) <= 3
    assert readiness.safety_context.emergency_pathway_triggered is True
    assert readiness.safety_context.planned_meeting_with_suspect is True
    assert readiness.safety_context.pocso_escalation_review_required is True
    assert readiness.safety_context.pocso_legal_determination_made_by_ai is False
    assert readiness.human_safeguarding_review_status == "URGENT_ESCALATION_PENDING"
    assert readiness.case_memory_status == "NO_CORPUS_AVAILABLE"
    assert "112" in readiness.safety_context.advisory_message
    assert "1098" in readiness.safety_context.advisory_message
    assert pkg.external_submission_status == "NOT_SUBMITTED_MANUAL_ACTION_REQUIRED"


def test_conditional_financial_field_in_blackmail() -> None:
    _, r_no_pay, _ = evaluate_child_safety_completion(
        subcategory_code="ONLINE_BLACKMAIL_AND_THREATS",
        fields={"incident_description_safe": "Unknown account threatened to spread edited photos.", "communication_channel": "Instagram", "payment_demanded": False},
    )
    assert "payment_amount_and_method" not in r_no_pay.missing_conditional_fields

    _, r_pay, _ = evaluate_child_safety_completion(
        subcategory_code="ONLINE_BLACKMAIL_AND_THREATS",
        fields={"incident_description_safe": "Unknown account demanded money and threatened to post edited photos.", "communication_channel": "Instagram", "payment_demanded": True},
    )
    assert "payment_amount_and_method" in r_pay.missing_conditional_fields


def test_safe_contact_notifications_and_observatory_redaction() -> None:
    blocked = build_neutral_child_notification_preview(
        SafeGuardianContactPreference(current_channel_safe="UNSAFE_DO_NOT_CONTACT"),
        language="en",
        reference_id="CIPHER-TEST-1",
    )
    assert blocked["send_permitted"] is False
    assert blocked["auto_notify_guardian"] is False

    safe = build_neutral_child_notification_preview(
        SafeGuardianContactPreference(preferred_channel="email", current_channel_safe="SAFE"),
        language="hi",
        reference_id="CIPHER-TEST-2",
    )
    assert safe["send_permitted"] is True
    assert safe["attachments_permitted"] is False
    assert safe["auto_notify_guardian"] is False
    assert "CIPHER-TEST-2" in safe["body"]

    redacted = redact_child_safety_for_observatory(
        {
            "child_full_name": "Synthetic Minor",
            "child_school_name": "Example School",
            "incident_description_safe": "Sensitive narrative",
            "status": "URGENT_ESCALATION_PENDING",
            "nested": {"suspect_identifier": "@bad_actor"},
        }
    )
    assert redacted["child_full_name"] == "[REDACTED_CHILD_SAFETY]"
    assert redacted["child_school_name"] == "[REDACTED_CHILD_SAFETY]"
    assert redacted["incident_description_safe"] == "[REDACTED_CHILD_SAFETY]"
    assert redacted["nested"]["suspect_identifier"] == "[REDACTED_CHILD_SAFETY]"
    assert redacted["status"] == "URGENT_ESCALATION_PENDING"
    assert make_pseudonymous_child_ref("seed-1").startswith("CS-REF-")


def test_135_combination_matrix_all_15_subcategories_3_channels_3_languages() -> None:
    channels = ("web_portal", "telegram", "email")
    languages = ("en", "hi", "mr")
    combos = 0
    for code in CHILD_SAFETY_SCHEMA_REGISTRY:
        for ch in channels:
            for lang in languages:
                bp, readiness, pkg = evaluate_child_safety_completion(
                    subcategory_code=code,
                    fields={
                        "incident_description_safe": "Harmless synthetic child-safety metadata test report for schema validation.",
                        "safe_contact_channel": ch,
                    },
                    language=lang,
                )
                assert bp.subcategory_code == code
                assert readiness.case_memory_status == "NO_CORPUS_AVAILABLE"
                assert readiness.evidence_barrier.allow_embedding_or_case_memory is False
                assert pkg.external_submission_status == "NOT_SUBMITTED_MANUAL_ACTION_REQUIRED"
                assert get_child_emergency_advisory(lang)
                combos += 1
    assert combos == 135


def test_child_safety_fastapi_router_endpoints() -> None:
    client = _make_test_client()
    r_all = client.get("/api/v1/intake/child-safety/schemas")
    assert r_all.status_code == 200
    assert r_all.json()["count"] == 15
    assert r_all.json()["case_memory_status"] == "NO_CORPUS_AVAILABLE"

    r_one = client.get("/api/v1/intake/child-safety/schemas/ONLINE_GROOMING")
    assert r_one.status_code == 200
    assert "official_route_mapping" in r_one.json()

    assert client.get("/api/v1/intake/child-safety/schemas/DOES_NOT_EXIST").status_code == 404

    r_eval = client.post(
        "/api/v1/intake/child-safety/evaluate",
        json={"subcategory_code": "MISSING_OR_ENDANGERED_CHILDREN", "fields": {"incident_description_safe": "Child is missing near main bus stand since morning."}},
    )
    assert r_eval.status_code == 200
    assert r_eval.json()["readiness"]["safety_context"]["emergency_pathway_triggered"] is True

    r_bar = client.post(
        "/api/v1/intake/child-safety/check-evidence-barrier",
        json={"subcategory_code": "ONLINE_EXPLOITATION", "evidence_metadata": [{"evidence_id": "e1", "upload_category": "csam_suspected_media"}]},
    )
    assert r_bar.status_code == 200
    assert r_bar.json()["quarantine_status"] == "QUARANTINED_NO_AI_NO_PREVIEW"

    r_adv = client.get("/api/v1/intake/child-safety/emergency-advisory?language=mr&direct_child=true")
    assert r_adv.status_code == 200
    assert "1098" in r_adv.json()["helplines"]
    assert "112" in r_adv.json()["helplines"]
