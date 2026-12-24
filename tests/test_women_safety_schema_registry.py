"""Comprehensive tests for CIPHER Women Safety 15-Subcategory Schema Registry & Safety Engine.

Covers:
- All 15 exact live Category Master subcategories (distinct blueprints, sensitivity defaults)
- Emergency pathway (112 / 181 / 1930) in en / hi / mr
- Child Safety safeguarding boundary (minor / under 18 / CSAM)
- Restricted intimate-media quarantine (never processed by OCR/LLM/preview)
- Safe-contact neutral notification previews & suppression when unsafe
- NCRP anonymous-route restriction (only IMAGE_BASED_ABUSE & VOYEURISM)
- Complete 135-combination matrix (15 subcategories × 3 channels × 3 languages)
- FastAPI router contract tests
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.intake.women_safety import (
    WOMEN_SAFETY_NCRP_MAPPINGS,
    WOMEN_SAFETY_SCHEMA_REGISTRY,
    WOMEN_SAFETY_SCHEMA_VERSION,
    SafeContactPreference,
    build_neutral_notification_preview,
    evaluate_women_safety_completion,
    get_women_safety_blueprint,
    list_women_safety_blueprints,
)
from app.intake.women_safety.router import router as ws_router
from fastapi import FastAPI

EXACT_15_WOMEN_SAFETY_CODES = [
    "ACID_ATTACKS",
    "CYBER_HARASSMENT_AGAINST_WOMEN",
    "DOMESTIC_VIOLENCE",
    "DOWRY_RELATED_HARASSMENT",
    "FORCED_MARRIAGE_RELATED_THREATS",
    "IMAGE_BASED_ABUSE",
    "ONLINE_THREATS_AND_INTIMIDATION",
    "OTHER_SUPPORTED_WOMEN_SAFETY_AND_DIGNITY_VIOLATIONS",
    "PHYSICAL_ASSAULT",
    "SEXUAL_ASSAULT",
    "SEXUAL_HARASSMENT",
    "STALKING",
    "TRAFFICKING_AND_EXPLOITATION",
    "VOYEURISM",
    "WORKPLACE_SEXUAL_HARASSMENT",
]

CHANNELS = ["web_portal", "telegram", "email"]
LANGUAGES = ["en", "hi", "mr"]


def _test_client() -> TestClient:
    app = FastAPI()
    app.include_router(ws_router)
    return TestClient(app)


def test_exact_15_subcategories_present_and_distinct():
    blueprints = list_women_safety_blueprints()
    codes = [bp.subcategory_code for bp in blueprints]
    assert codes == EXACT_15_WOMEN_SAFETY_CODES
    assert len(codes) == 15

    specific_signatures = set()
    for bp in blueprints:
        assert bp.primary_domain == "WOMEN_SAFETY"
        assert bp.schema_version == WOMEN_SAFETY_SCHEMA_VERSION
        assert bp.sensitive_by_default is True
        assert bp.identity_hiding_recommended is True
        assert bp.subcategory_code in WOMEN_SAFETY_NCRP_MAPPINGS
        sig = tuple(sorted(f.canonical_key for f in bp.fields if f.batch_group == "subcategory_specific"))
        assert len(sig) >= 4
        assert sig not in specific_signatures, f"Duplicate blueprint fields for {bp.subcategory_code}"
        specific_signatures.add(sig)


@pytest.mark.parametrize("code", EXACT_15_WOMEN_SAFETY_CODES)
def test_unknown_suspect_never_blocks_internal_registration(code: str):
    bp, readiness, ncrp = evaluate_women_safety_completion(
        subcategory_code=code,
        fields={
            "incident_narrative": "A person contacted me repeatedly and threatened me, and I do not know who they are.",
            "incident_date_approx": "last week",
            "incident_recurrence": "repeated",
        },
        language="en",
    )
    assert bp.subcategory_code == code
    assert readiness.internal_registration_ready is True
    assert readiness.is_externally_submitted_to_ncrp is False
    assert ncrp.submission_status == "NOT_SUBMITTED_MANUAL_CITIZEN_ACTION_REQUIRED"


def test_immediate_danger_triggers_112_181_multilingual():
    for lang, expected_phrase in [
        ("en", "112"),
        ("hi", "181"),
        ("mr", "112"),
    ]:
        _, readiness, _ = evaluate_women_safety_completion(
            subcategory_code="STALKING",
            fields={
                "incident_narrative": "He is outside my house right now threatening to hurt me and I am in immediate danger.",
                "incident_date_approx": "today",
                "incident_recurrence": "ongoing",
            },
            language=lang,
        )
        assert readiness.safety_context.emergency_pathway_triggered is True
        assert "112" in readiness.safety_context.helplines_surfaced
        assert "181" in readiness.safety_context.helplines_surfaced
        assert expected_phrase in readiness.safety_context.advisory_message


def test_financial_extortion_links_1930_and_online_fraud_flag():
    _, readiness, _ = evaluate_women_safety_completion(
        subcategory_code="IMAGE_BASED_ABUSE",
        fields={
            "incident_narrative": "A caller is threatening to post private photos unless I pay INR 25000 via UPI.",
            "sextortion_demand_present": True,
            "financial_demand_or_payment": True,
        },
        language="en",
    )
    assert readiness.linked_online_fraud_activated is True
    assert "1930" in readiness.safety_context.helplines_surfaced
    assert "sextortion_deadline" in readiness.missing_conditional_mandatory


def test_intimate_image_report_without_upload_and_accidental_upload_quarantine():
    # Without uploading media: registration still works!
    _, rd_no_media, _ = evaluate_women_safety_completion(
        subcategory_code="IMAGE_BASED_ABUSE",
        fields={
            "incident_narrative": "Someone threatened to share my private image online unless I reply to them.",
            "media_distribution_status": "THREATENED_DISTRIBUTION",
            "platforms_and_urls": ["https://example.invalid/profile/suspect"],
        },
        evidence_refs=[],
    )
    assert rd_no_media.internal_registration_ready is True
    assert rd_no_media.restricted_evidence.intimate_media_involved is True
    assert rd_no_media.restricted_evidence.inline_preview_blocked is True

    # Accidental intimate attachment: quarantined from AI/OCR/preview/notifications!
    _, rd_quarantined, ncrp = evaluate_women_safety_completion(
        subcategory_code="IMAGE_BASED_ABUSE",
        fields={
            "incident_narrative": "Threatened to post private image on social media.",
            "media_distribution_status": "ACTUAL_DISTRIBUTION",
        },
        evidence_refs=["safe_threat_sms_1", "bad_intimate_file_1"],
        evidence_metadata=[
            {"ref": "safe_threat_sms_1", "filename": "threat_sms.png"},
            {"ref": "bad_intimate_file_1", "filename": "private_nude_image.jpg", "is_intimate_or_explicit": True},
        ],
    )
    assert rd_quarantined.restricted_evidence.quarantined_attachment_refs == ["bad_intimate_file_1"]
    assert rd_quarantined.restricted_evidence.standard_ai_processing_blocked is True
    assert rd_quarantined.restricted_evidence.notification_forwarding_blocked is True
    assert rd_quarantined.restricted_evidence_handling == "QUARANTINED_RESTRICTED"
    assert "safe_threat_sms_1" in ncrp.safe_evidence_refs
    assert "bad_intimate_file_1" not in ncrp.safe_evidence_refs
    assert ncrp.restricted_evidence_count == 1


def test_child_safety_safeguarding_boundary():
    _, readiness, _ = evaluate_women_safety_completion(
        subcategory_code="IMAGE_BASED_ABUSE",
        fields={
            "incident_narrative": "A 15-year-old school girl is being threatened with private photos online.",
        },
    )
    assert readiness.child_safety_referral.referral_required is True
    assert readiness.child_safety_referral.target_domain == "CHILD_SAFETY"
    assert readiness.child_safety_referral.block_women_safety_case_memory is True
    assert readiness.child_safety_referral.block_standard_ai_and_ocr is True


def test_safe_contact_neutral_preview_and_suppression():
    unsafe = SafeContactPreference(preferred_channel="telegram", current_channel_safe="UNSAFE_DO_NOT_CONTACT")
    suppressed = build_neutral_notification_preview(unsafe, language="en", reference_id="CIPHER-123")
    assert suppressed["send_allowed"] == "false"

    safe = SafeContactPreference(preferred_channel="email", current_channel_safe="SAFE")
    for lang in LANGUAGES:
        msg = build_neutral_notification_preview(safe, language=lang, reference_id="CIPHER-123")
        assert msg["send_allowed"] == "true"
        assert "CIPHER-123" in msg["body"]
        assert "sexual" not in msg["subject"].lower()
        assert "nude" not in msg["body"].lower()


def test_ncrp_anonymous_route_not_universal():
    eligible = {k for k, v in WOMEN_SAFETY_NCRP_MAPPINGS.items() if v["anonymous_eligible"]}
    assert eligible == {"IMAGE_BASED_ABUSE", "VOYEURISM"}


def test_third_party_complainant_conditional_relationship():
    _, readiness, _ = evaluate_women_safety_completion(
        subcategory_code="DOMESTIC_VIOLENCE",
        fields={
            "incident_narrative": "I am reporting ongoing threats faced by my sister at home.",
            "complainant_role": "third_party_on_behalf",
        },
    )
    assert "relationship_to_affected" in readiness.missing_conditional_mandatory


@pytest.mark.parametrize("code", EXACT_15_WOMEN_SAFETY_CODES)
@pytest.mark.parametrize("channel", CHANNELS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_135_subcategory_channel_language_matrix(code: str, channel: str, language: str):
    bp, readiness, ncrp = evaluate_women_safety_completion(
        subcategory_code=code,
        fields={
            "incident_narrative": f"Test Women Safety incident report via {channel} in {language}.",
            "incident_date_approx": "2026-12-19",
            "incident_recurrence": "one_time",
            "safe_contact_channel": "email" if channel == "email" else ("telegram" if channel == "telegram" else "web_portal"),
            "current_channel_safe": "SAFE",
        },
        language=language,
    )
    assert bp.subcategory_code == code
    assert readiness.internal_registration_ready is True
    assert readiness.is_externally_submitted_to_ncrp is False
    assert ncrp.submission_status == "NOT_SUBMITTED_MANUAL_CITIZEN_ACTION_REQUIRED"
    assert bp.schema_version == WOMEN_SAFETY_SCHEMA_VERSION


def test_router_contracts():
    client = _test_client()
    r = client.get("/api/v1/intake/women-safety/schemas")
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 15
    assert body["schema_version"] == WOMEN_SAFETY_SCHEMA_VERSION

    r_one = client.get("/api/v1/intake/women-safety/schemas/STALKING")
    assert r_one.status_code == 200
    assert r_one.json()["subcategory_code"] == "STALKING"

    r_404 = client.get("/api/v1/intake/women-safety/schemas/DOES_NOT_EXIST")
    assert r_404.status_code == 404

    r_eval = client.post(
        "/api/v1/intake/women-safety/evaluate",
        json={
            "subcategory_code": "CYBER_HARASSMENT_AGAINST_WOMEN",
            "language": "hi",
            "fields": {
                "incident_narrative": "मुझे ऑनलाइन बार-बार अपमानजनक संदेश भेजे जा रहे हैं।",
                "harassment_pattern": "fake_or_impersonating_profile",
            },
        },
    )
    assert r_eval.status_code == 200
    assert "fake_profile_url_or_username" in r_eval.json()["readiness"]["missing_conditional_mandatory"]

    r_adv = client.get("/api/v1/intake/women-safety/emergency-advisory?language=mr&include_financial_1930=true")
    assert r_adv.status_code == 200
    assert "1930" in r_adv.json()["helplines"]

    r_child = client.post(
        "/api/v1/intake/women-safety/check-child-safety-boundary",
        json={"incident_narrative": "minor student affected"},
    )
    assert r_child.status_code == 200
    assert r_child.json()["referral_required"] is True
