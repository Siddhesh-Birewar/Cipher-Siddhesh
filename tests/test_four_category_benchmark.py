"""Comprehensive CIPHER Four-Category Intelligent Grievance Intake Benchmark & Tests."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.classification.four_category import (
    classify_four_category_deterministic,
    evaluate_safety_triage,
    get_out_of_scope_message,
    is_csam_risk_attachment,
)
from app.config import Settings
from app.intake.field_registry import build_category_details_objects, validate_category_completeness
from app.main import create_app


def _test_settings(tmp_path: Path) -> Settings:
    db_file = tmp_path / "four_cat.db"
    return Settings(
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{db_file.as_posix()}",
        storage_backend="local",
        evidence_storage_dir=str(tmp_path / "evidence"),
        media_storage_dir=str(tmp_path / "media"),
        telegram_bot_token=None,
        gmail_enabled=False,
        gmail_token_encryption_key=Fernet.generate_key().decode("utf-8"),
        sarvam_stt_api_key="sk_test_stt",
        sarvam_llm_api_key="sk_test_llm",
        sarvam_llm_enabled=True,
        ollama_chat_model="qwen3:8b",
        whisper_model="small",
    )


def _auth_citizen(client: TestClient, *, name: str, email: str) -> str:
    r = client.post(
        "/api/v1/citizen/auth/session",
        json={"full_name": name, "email": email, "email_verified": True, "preferred_language": "English"},
    )
    assert r.status_code == 200
    return r.json()["session_token"]


def test_cybercrime_benchmark_examples() -> None:
    examples = [
        ("Someone hacked my Instagram account and changed my password.", "Account hacking and unauthorized account access"),
        ("A fake Facebook profile has been created using my photographs.", "Social media impersonation"),
        ("Someone is repeatedly threatening me through anonymous messages.", "Online threats and digital harassment"),
        ("My email account is being accessed without my permission.", "Email account compromise"),
    ]
    for msg, expected_sub in examples:
        res = classify_four_category_deterministic(msg)
        assert res.is_supported is True
        assert res.primary_category == "CYBERCRIME"
        assert res.subcategory == expected_sub


def test_online_fraud_benchmark_examples() -> None:
    examples = [
        ("I lost ₹15,000 through an unauthorized UPI transaction.", "UPI fraud"),
        ("Someone pretending to be bank support cheated me.", "Fraud calls and vishing"),
        ("I invested in an online trading platform and cannot withdraw my money.", "Investment and trading scams"),
        ("I paid for a product online, but the seller disappeared.", "Online shopping fraud"),
    ]
    for msg, expected_sub in examples:
        res = classify_four_category_deterministic(msg)
        assert res.is_supported is True
        assert res.primary_category == "ONLINE_FRAUD"
        assert res.subcategory == expected_sub
        safety = evaluate_safety_triage(msg, primary_category=res.primary_category)
        assert "1930" in safety.helplines


def test_women_safety_benchmark_examples() -> None:
    examples = [
        ("A person follows me every evening even after I have asked him to stop.", "Stalking"),
        ("My husband repeatedly threatens and physically assaults me.", "Domestic violence"),
        ("Someone has shared private photographs without my consent.", "Image-based abuse"),
        ("I am facing sexual harassment at my workplace.", "Workplace sexual harassment"),
    ]
    for msg, expected_sub in examples:
        res = classify_four_category_deterministic(msg)
        assert res.is_supported is True
        assert res.primary_category == "WOMEN_SAFETY"
        assert res.subcategory == expected_sub
        safety = evaluate_safety_triage(msg, primary_category=res.primary_category)
        assert "181" in safety.helplines and "112" in safety.helplines


def test_child_safety_benchmark_examples() -> None:
    examples = [
        ("My child is being bullied and threatened by students online.", "Child cyberbullying"),
        ("Someone is trying to contact and manipulate my child through social media.", "Online grooming"),
        ("A student is being physically punished by school staff.", "Corporal punishment"),
        ("A child in my neighbourhood may be experiencing abuse.", "Physical abuse"),
    ]
    for msg, expected_sub in examples:
        res = classify_four_category_deterministic(msg)
        assert res.is_supported is True
        assert res.primary_category == "CHILD_SAFETY"
        assert res.subcategory == expected_sub
        safety = evaluate_safety_triage(msg, primary_category=res.primary_category)
        assert "1098" in safety.helplines


def test_overlapping_and_precedence_rules() -> None:
    # Ordinary UPI scam affecting a woman -> ONLINE_FRAUD (not WOMEN_SAFETY)
    r_woman_upi = classify_four_category_deterministic(
        "My name is Neha. ₹8,000 was deducted from my Google Pay UPI account via a fake refund link."
    )
    assert r_woman_upi.primary_category == "ONLINE_FRAUD"

    # Child subjected to online grooming -> CHILD_SAFETY primary + CYBERCRIME secondary
    r_groom = classify_four_category_deterministic(
        "Someone created a fake Instagram profile and is grooming my 13 year old child online."
    )
    assert r_groom.primary_category == "CHILD_SAFETY"
    assert "CYBERCRIME" in r_groom.secondary_categories

    # Child affected by online financial scam -> CHILD_SAFETY primary + ONLINE_FRAUD secondary
    r_child_scam = classify_four_category_deterministic(
        "My 14 year old son lost ₹5,000 through a gaming UPI scam link."
    )
    assert r_child_scam.primary_category == "CHILD_SAFETY"
    assert "ONLINE_FRAUD" in r_child_scam.secondary_categories

    # Woman facing online blackmail/threats for financial extortion -> WOMEN_SAFETY primary + CYBERCRIME/ONLINE_FRAUD secondary
    r_w_extort = classify_four_category_deterministic(
        "Someone is threatening to share a woman's private photographs online unless she pays ₹25,000 via UPI blackmail."
    )
    assert r_w_extort.primary_category == "WOMEN_SAFETY"
    assert "CYBERCRIME" in r_w_extort.secondary_categories or "ONLINE_FRAUD" in r_w_extort.secondary_categories

    # Woman experiencing physical stalking + cyber harassment
    r_w_stalk = classify_four_category_deterministic(
        "A man follows me home every evening and sends cyberbullying threats from a fake Instagram account."
    )
    assert r_w_stalk.primary_category == "WOMEN_SAFETY"
    assert "CYBERCRIME" in r_w_stalk.secondary_categories


def test_out_of_scope_and_uncertainty_and_language_parity() -> None:
    oos_examples = [
        "There are large road potholes near my society.",
        "Garbage collection has not happened on our street for 5 days.",
        "Severe water shortage in our colony since Tuesday.",
        "Frequent electricity outage and broken street lights in our lane.",
        "Hospital maintenance and dirty wards need cleaning.",
        "My neighbour has a property boundary land dispute with me.",
    ]
    for msg in oos_examples:
        res = classify_four_category_deterministic(msg)
        assert res.is_supported is False
        assert res.classification_status == "OUT_OF_SCOPE"
        assert res.primary_category is None

    for lang in ("English", "Hindi", "Marathi", "Gujarati"):
        txt = get_out_of_scope_message(lang)
        assert len(txt) > 30

    # Vague ambiguous statements -> CLARIFICATION_REQUIRED (never asks user to pick a category)
    vague_examples = [
        "Someone is troubling me online.",
        "I have lost something through an online transaction.",
        "My daughter is facing problems.",
        "I am being threatened.",
    ]
    for msg in vague_examples:
        res = classify_four_category_deterministic(msg)
        assert res.classification_status == "CLARIFICATION_REQUIRED"
        assert res.missing_clarification is not None
        assert "select a category" not in res.missing_clarification.lower()


def test_category_field_dependencies_and_portal_scope_gate(tmp_path: Path) -> None:
    # Non-financial CYBERCRIME never asks for UTR/transaction_or_ref_id
    c_comp = validate_category_completeness(
        primary_category="CYBERCRIME",
        fields_dict={"complaint_narrative": "My Instagram account was hacked yesterday.", "incident_date": "yesterday"},
        language="English",
    )
    assert "transaction_or_ref_id" not in c_comp["missing_mandatory_fields"]
    assert "transaction_or_ref_id" not in c_comp["missing_recommended_fields"]
    assert c_comp["next_question_field"] == "platform_name"

    details = build_category_details_objects(
        primary_category="CYBERCRIME",
        secondary_categories=[],
        fields_dict={"platform_name": "Instagram", "incident_date": "yesterday"},
    )
    assert details["cybercrime_details"] is not None
    assert details["financial_fraud_details"] is None

    # CSAM upload guard blocks explicit minor imagery
    assert is_csam_risk_attachment(filename="nude_minor_video.mp4", primary_category="CHILD_SAFETY") is True

    # Portal integration: out-of-scope complaint CANNOT be registered
    settings = _test_settings(tmp_path)
    app = create_app(settings)
    with TestClient(app) as client:
        tok = _auth_citizen(client, name="Rohan Mehta", email="rohan@example.com")
        headers = {"Authorization": f"Bearer {tok}"}

        app.state.ai_runtime.ollama.chat_json = AsyncMock(
            return_value={
                "primary_category": "OUT_OF_SCOPE",
                "is_supported": False,
                "classification_status": "OUT_OF_SCOPE",
                "citizen_response": "Outside scope.",
                "extracted_fields": {"complaint_narrative": "Broken streetlight on FC Road for 10 days."},
                "uncertain_fields": [],
            }
        )
        sess = client.post(
            "/api/v1/intake/sessions",
            headers=headers,
            json={"processing_mode": "offline", "preferred_language": "English"},
        ).json()
        cid = sess["conversation_id"]
        msg_resp = client.post(
            f"/api/v1/intake/sessions/{cid}/messages",
            headers=headers,
            json={"message_text": "Streetlights on FC Road have been broken for 10 days."},
        )
        assert msg_resp.status_code == 200
        assert msg_resp.json()["session_state"] == "OUT_OF_SCOPE"
        assert msg_resp.json()["classification"]["is_supported"] is False

        reg_attempt = client.post(
            f"/api/v1/intake/sessions/{cid}/register",
            headers=headers,
            json={"confirmed": True},
        )
        assert reg_attempt.status_code == 400
