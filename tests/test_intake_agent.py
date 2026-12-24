"""Unit tests for CIPHER Intake Agent multilingual & confirmation workflow."""

from app.intake.agent import IntakeAgent
from app.intake.language import SUPPORTED_LANGUAGES, detect_language, normalize_text


def test_supported_languages_count_and_entries() -> None:
    expected = {
        "English",
        "Hindi",
        "Marathi",
        "Tamil",
        "Telugu",
        "Gujarati",
        "Malayalam",
        "Bengali",
        "Urdu",
        "Punjabi",
        "Kannada",
    }
    assert set(SUPPORTED_LANGUAGES) == expected


def test_multilingual_detection_and_normalization() -> None:
    en = "I want to report a road damage grievance in Pune."
    assert detect_language(en) == "English"
    assert normalize_text(en, "English") == en

    hi = "मेरे क्षेत्र में सड़क खराब है"
    assert detect_language(hi) == "Hindi"
    hi_norm = normalize_text(hi, "Hindi")
    assert hi_norm.startswith("[Hindi]")
    assert "road" in hi_norm

    mr = "पुणे मध्ये रस्ता खूप खराब आहे आणि तक्रार नोंदवायची आहे"
    assert detect_language(mr) == "Marathi"
    mr_norm = normalize_text(mr, "Marathi")
    assert mr_norm.startswith("[Marathi]")
    assert "Pune" in mr_norm
    assert "road" in mr_norm


def test_agent_requires_confirmation_before_registration() -> None:
    agent = IntakeAgent()
    reply, lang, norm, intent, draft, should_register = agent.process_turn(
        original_text="I want to report a road damage grievance in Pune.",
        preferred_language=None,
        current_state="idle",
        current_draft=None,
        media=None,
    )
    assert lang == "English"
    assert intent == "grievance_report"
    assert draft.category == "Road Damage"
    assert draft.location == "Pune"
    assert should_register is False
    assert "Reply YES to confirm" in reply

    # Now confirm
    reply2, _, _, intent2, _, should_register2 = agent.process_turn(
        original_text="YES",
        preferred_language=lang,
        current_state="awaiting_confirmation",
        current_draft=draft,
        media=None,
    )
    assert intent2 == "confirmation_yes"
    assert should_register2 is True


def test_agent_asks_clarification_when_location_missing() -> None:
    agent = IntakeAgent()
    reply, _, _, _, draft, should_register = agent.process_turn(
        original_text="There is severe water pipe leakage.",
        preferred_language=None,
        current_state="idle",
        current_draft=None,
        media=None,
    )
    assert draft.category == "Water Supply"
    assert draft.location is None
    assert should_register is False
    assert "location" in reply.lower()
