"""Automated tests for CIPHER per-turn multilingual TTS language switching."""

from __future__ import annotations

import pytest

from app.intake.voice_agent.language_switcher import (
    CIPHER_VOICE_LANG_CONFIG,
    VoiceLanguageDecision,
    VoiceLanguageSession,
    apply_tts_language_switch,
    detect_explicit_language_switch,
    detect_script_language,
    normalize_bcp47,
    resolve_voice,
)


ALL_10_LANGS = list(CIPHER_VOICE_LANG_CONFIG.keys())


@pytest.mark.parametrize("lang", ALL_10_LANGS)
def test_all_10_languages_supported_and_selectable(lang: str):
    session = VoiceLanguageSession(default_language="en-IN")
    decision = session.select_for_turn(stt_language_code=lang, transcript="test")
    assert decision.target_language == lang
    assert decision.voice == resolve_voice(lang)
    assert decision.model == "bulbul:v3"
    assert decision.fallback_used is False


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Please speak in Hindi", "hi-IN"),
        ("Can we switch to Marathi?", "mr-IN"),
        ("Please reply in Tamil", "ta-IN"),
        ("Switch to Telugu please", "te-IN"),
        ("Talk in Gujarati", "gu-IN"),
        ("Continue in Malayalam", "ml-IN"),
        ("Speak in Bengali", "bn-IN"),
        ("Change to Punjabi", "pa-IN"),
        ("Switch to Kannada", "kn-IN"),
        ("मराठीत बोला कृपया", "mr-IN"),
        ("हिंदी में बोलिए", "hi-IN"),
        ("Switch back to English", "en-IN"),
    ],
)
def test_deliberate_mid_call_language_switch(text: str, expected: str):
    assert detect_explicit_language_switch(text) == expected
    session = VoiceLanguageSession(default_language="en-IN")
    session.conversation_state["citizen_name"] = "Aarav Test"
    session.conversation_state["domain"] = "ONLINE_FRAUD"
    d = session.select_for_turn(transcript=text)
    assert d.target_language == expected
    assert d.reason == "explicit_switch"
    # Conversation state preserved across switch
    assert session.conversation_state["citizen_name"] == "Aarav Test"
    assert session.conversation_state["domain"] == "ONLINE_FRAUD"


def test_code_switching_does_not_randomly_flip_language():
    session = VoiceLanguageSession(default_language="en-IN")
    # Lock to Hindi on turn 1
    d1 = session.select_for_turn(
        stt_language_code="hi-IN",
        transcript="मेरे साथ ऑनलाइन UPI फ्रॉड हुआ है।",
    )
    assert d1.target_language == "hi-IN"
    # Turn 2 contains English bank/tech terms mixed in (code-switching)
    d2 = session.select_for_turn(
        stt_language_code="en-IN",
        transcript="UTR number is ABC123456 on Google Pay app, amount 10000.",
    )
    assert d2.target_language == "hi-IN"
    assert d2.reason == "maintained_sticky"


def test_unsupported_language_and_voice_fallback():
    assert normalize_bcp47("fr-FR") is None
    assert normalize_bcp47("unknown") is None
    session = VoiceLanguageSession(default_language="hi-IN")
    d = session.select_for_turn(stt_language_code="fr-FR", preferred_voice="nonexistent_voice")
    assert d.target_language == "hi-IN"
    assert d.voice == "shubh"
    assert d.fallback_used is True


def test_script_detection_marathi_vs_hindi():
    assert detect_script_language("नमस्कार, मला तक्रार नोंदवायची आहे.") == "mr-IN"
    assert detect_script_language("नमस्ते, मुझे शिकायत दर्ज करनी है।") == "hi-IN"
    assert detect_script_language("வணக்கம், புகார் அளிக்க வேண்டும்") == "ta-IN"


@pytest.mark.asyncio
async def test_pipecat_adapter_runtime_switch_and_provider_failure():
    class FakeLangEnum:
        HI = "LANG_HI"
        MR = "LANG_MR"
        EN = "LANG_EN"

    class FakeSettings:
        def __init__(self, model, voice, language):
            self.model = model
            self.voice = voice
            self.language = language

    class FakeTTS:
        def __init__(self, fail: bool = False):
            self.fail = fail
            self.applied = []

        async def _update_settings(self, delta):
            if self.fail:
                raise RuntimeError("Sarvam TTS temporary outage")
            self.applied.append((delta.model, delta.voice, delta.language))

    decision = VoiceLanguageDecision(
        target_language="mr-IN", voice="shubh", model="bulbul:v3", changed=True, pipecat_language_name="MR"
    )
    ok_tts = FakeTTS(fail=False)
    assert await apply_tts_language_switch(ok_tts, FakeSettings, FakeLangEnum, decision) is True
    assert ok_tts.applied == [("bulbul:v3", "shubh", "LANG_MR")]

    failing_tts = FakeTTS(fail=True)
    assert await apply_tts_language_switch(failing_tts, FakeSettings, FakeLangEnum, decision) is False
