"""Automated language-parity test suite generated from CIPHER's central language registry."""

from __future__ import annotations

import pytest

from app.intake.language import detect_language
from app.intake.telegram_sarvam_agent import (
    VERIFIED_TELEGRAM_LANGUAGE_CODES,
    build_verified_language_keyboard,
    get_advertised_language_registry,
    resolve_language_selection,
)
from app.intake.unified_engine import (
    apply_language_switch_to_session,
    build_bilingual_grievance_payload,
    process_grievance_turn,
    resolve_authoritative_language_context,
    validate_person_name,
)

# Controlled, semantically equivalent streetlight grievance fixtures in each advertised language & script
_NATIVE_FIXTURES: dict[str, dict[str, str]] = {
    "en-IN": {
        "expected_detect": "English",
        "narrative": "Streetlights near Shivaji Nagar bus stand have not been working for 10 days. Please repair them immediately.",
        "location": "Shivaji Nagar bus stand, Pune",
        "duration": "10 days",
        "resolution": "Repair all non-functional streetlights",
        "name": "Shubham Pokale",
    },
    "hi-IN": {
        "expected_detect": "Hindi",
        "narrative": "शिवाजी नगर बस स्टैंड के पास स्ट्रीट लाइट 10 दिनों से खराब है। कृपया तुरंत मरम्मत करें।",
        "location": "शिवाजी नगर बस स्टैंड, पुणे",
        "duration": "10 दिन",
        "resolution": "सभी खराब स्ट्रीट लाइट की मरम्मत करें",
        "name": "शुभम पोकले",
    },
    "mr-IN": {
        "expected_detect": "Marathi",
        "narrative": "शिवाजी नगर बस स्टॉप जवळचे पथदिवे १० दिवसांपासून बंद आहेत. कृपया तात्काळ दुरुस्ती करावी.",
        "location": "शिवाजी नगर बस स्टॉप, पुणे",
        "duration": "10 दिवस",
        "resolution": "सर्व बंद पथदिवे तात्काळ दुरुस्त करावेत",
        "name": "शुभम पोकळे",
    },
    "bn-IN": {
        "expected_detect": "Bengali",
        "narrative": "শিবাজী নগর বাস স্ট্যান্ডের কাছে ১০ দিন ধরে রাস্তার আলো কাজ করছে না। অনুগ্রহ করে দ্রুত মেরামত করুন।",
        "location": "শিবাজী নগর বাস স্ট্যান্ড, পুনে",
        "duration": "10 দিন",
        "resolution": "রাস্তার সমস্ত নষ্ট আলো মেরামত করুন",
        "name": "শুভম পোকলে",
    },
    "gu-IN": {
        "expected_detect": "Gujarati",
        "narrative": "શિવાજી નગર બસ સ્ટેન્ડ પાસે ૧૦ દિવસથી સ્ટ્રીટ લાઇટ બંધ છે. કૃપા કરીને તાત્કાલિક સમારકામ કરો.",
        "location": "શિવાજી નગર બસ સ્ટેન્ડ, પુણે",
        "duration": "10 દિવસ",
        "resolution": "તમામ બંધ સ્ટ્રીટ લાઇટનું સમારકામ કરો",
        "name": "શુભમ પોકળે",
    },
    "ta-IN": {
        "expected_detect": "Tamil",
        "narrative": "சிவாஜி நகர் பேருந்து நிலையம் அருகே 10 நாட்களாக தெருவிளக்கு எரியவில்லை. உடனே சரிசெய்யவும்.",
        "location": "சிவாஜி நகர் பேருந்து நிலையம், புனே",
        "duration": "10 நாட்கள்",
        "resolution": "பழுதான அனைத்து தெருவிளக்குகளையும் சரிசெய்யவும்",
        "name": "சுபம் போகலே",
    },
    "te-IN": {
        "expected_detect": "Telugu",
        "narrative": "శివాజీ నగర్ బస్ స్టాండ్ వద్ద 10 రోజులుగా వీధి దీపాలు పనిచేయడం లేదు. దయచేసి వెంటనే మరమ్మత్తు చేయండి.",
        "location": "శివాజీ నగర్ బస్ స్టాండ్, పూణే",
        "duration": "10 రోజులు",
        "resolution": "పనిచేయని వీధి దీపాలను వెంటనే మరమ్మత్తు చేయండి",
        "name": "శుభం పోకలే",
    },
    "kn-IN": {
        "expected_detect": "Kannada",
        "narrative": "ಶಿವಾಜಿ ನಗರ ಬಸ್ ನಿಲ್ದಾಣದ ಬಳಿ 10 ದಿನಗಳಿಂದ ಬೀದಿ ದೀಪಗಳು ಕೆಲಸ ಮಾಡುತ್ತಿಲ್ಲ. ದಯವಿಟ್ಟು ತಕ್ಷಣ ದುರಸ್ತಿ ಮಾಡಿ.",
        "location": "ಶಿವಾಜಿ ನಗರ ಬಸ್ ನಿಲ್ದಾಣ, ಪುಣೆ",
        "duration": "10 ದಿನಗಳು",
        "resolution": "ಕೆಟ್ಟಿರುವ ಎಲ್ಲಾ ಬೀದಿ ದೀಪಗಳನ್ನು ದುರಸ್ತಿ ಮಾಡಿ",
        "name": "ಶುಭಂ ಪೋಕಳೆ",
    },
    "ml-IN": {
        "expected_detect": "Malayalam",
        "narrative": "ശിവാജി നഗർ ബസ് സ്റ്റാൻഡിന് സമീപം 10 ദിവസമായി തെരുവുവിളക്കുകൾ പ്രവർത്തിക്കുന്നില്ല. ദയവായി ഉടൻ നന്നാക്കുക.",
        "location": "ശിവാജി നഗർ ബസ് സ്റ്റാൻഡ്, പൂനെ",
        "duration": "10 ദിവസം",
        "resolution": "കേടായ എല്ലാ തെരുവുവിളക്കുകളും നന്നാക്കുക",
        "name": "ശുഭം പോകലെ",
    },
    "pa-IN": {
        "expected_detect": "Punjabi",
        "narrative": "ਸ਼ਿਵਾਜੀ ਨਗਰ ਬੱਸ ਸਟੈਂਡ ਨੇੜੇ 10 ਦਿਨਾਂ ਤੋਂ ਸਟਰੀਟ ਲਾਈਟਾਂ ਖਰਾਬ ਹਨ। ਕਿਰਪਾ ਕਰਕੇ ਤੁਰੰਤ ਮੁਰੰਮਤ ਕਰੋ।",
        "location": "ਸ਼ਿਵਾਜੀ ਨਗਰ ਬੱਸ ਸਟੈਂਡ, ਪੁਣੇ",
        "duration": "10 ਦਿਨ",
        "resolution": "ਸਾਰੀਆਂ ਖਰਾਬ ਸਟਰੀਟ ਲਾਈਟਾਂ ਦੀ ਮੁਰੰਮਤ ਕਰੋ",
        "name": "ਸ਼ੁਭਮ ਪੋਕਲੇ",
    },
}


def test_registry_covers_all_advertised_languages_without_gaps() -> None:
    registry = get_advertised_language_registry()
    assert [r["lang_code"] for r in registry] == list(VERIFIED_TELEGRAM_LANGUAGE_CODES)
    assert set(_NATIVE_FIXTURES.keys()) == set(VERIFIED_TELEGRAM_LANGUAGE_CODES)
    kb_callbacks = {b["callback_data"] for row in build_verified_language_keyboard() for b in row}
    assert kb_callbacks == {f"lang:{c}" for c in VERIFIED_TELEGRAM_LANGUAGE_CODES}


@pytest.mark.parametrize("lang_entry", get_advertised_language_registry(), ids=lambda e: e["lang_code"])
def test_full_grievance_lifecycle_parity_for_every_advertised_language(lang_entry: dict) -> None:
    code = lang_entry["lang_code"]
    fx = _NATIVE_FIXTURES[code]

    # 1. Capability & callback selection
    assert lang_entry["text_input"] is True
    assert lang_entry["llm_understanding"] is True
    assert lang_entry["text_generation"] is True
    assert lang_entry["translation_model"] == "mayura:v1"
    assert resolve_language_selection(f"lang:{code}") == code
    assert resolve_language_selection(lang_entry["native"]) == code

    # 2. Native-script detection & Unicode person-name validation
    assert detect_language(fx["narrative"], preferred_language=lang_entry["name"]) == fx["expected_detect"]
    ok_name, norm_name = validate_person_name(fx["name"])
    assert ok_name is True and norm_name == fx["name"]

    # 3. Authoritative language context
    ctx = resolve_authoritative_language_context(selected_code=code)
    assert ctx["language_code"] == code
    assert ctx["native_name"] == lang_entry["native"]

    # 4. Complete grievance turn (simulating normalized English extraction + native-script values)
    t1 = process_grievance_turn(
        message_text=fx["narrative"],
        intake_mode="FREEFORM",
        session_state="AWAITING_DETAILS",
        llm_extracted={
            "incident_description": _NATIVE_FIXTURES["en-IN"]["narrative"],
            "location": fx["location"],
            "incident_duration": fx["duration"],
            "requested_resolution": fx["resolution"],
            "citizen_name": fx["name"],
            "citizen_phone": "9876543210",
            "category": "Electricity / Streetlight Maintenance",
            "responsible_department": "Municipal Corporation – Electrical Department",
        },
    )
    assert t1["session_state"] == "AWAITING_CONFIRMATION"
    assert t1["show_review_buttons"] is True
    assert t1["should_register"] is False

    # 5. Pause & resume preserves fields
    t_pause = process_grievance_turn(
        message_text="confirm:pause",
        intake_mode="FREEFORM",
        session_state=t1["session_state"],
        existing_fields=t1["fields"],
    )
    assert t_pause["draft_status"] == "PAUSED"
    t_res = process_grievance_turn(
        message_text="confirm:resume",
        intake_mode="FREEFORM",
        session_state=t_pause["session_state"],
        draft_status="PAUSED",
        existing_fields=t_pause["fields"],
    )
    assert t_res["draft_status"] == "ACTIVE"
    assert t_res["session_state"] == "AWAITING_CONFIRMATION"

    # 6. Mid-session language switch preserves draft & native original text
    switched = apply_language_switch_to_session(
        session_fields=t_res["fields"],
        original_complaint_text=fx["narrative"],
        normalized_complaint_text=_NATIVE_FIXTURES["en-IN"]["narrative"],
        new_language_code="en-IN" if code != "en-IN" else "hi-IN",
        session_state="AWAITING_CONFIRMATION",
        current_question_key=None,
        source_language_code=code,
    )
    assert switched["draft_preserved"] is True
    assert switched["original_complaint_text"] == fx["narrative"]

    # 7. Explicit confirmation & bilingual registration payload
    t_conf = process_grievance_turn(
        message_text="confirm:submit",
        intake_mode="FREEFORM",
        session_state="AWAITING_CONFIRMATION",
        existing_fields=t_res["fields"],
    )
    assert t_conf["should_register"] is True
    assert t_conf["session_state"] in {"AWAITING_CONFIRMATION", "SUBMITTED"}

    reg = build_bilingual_grievance_payload(
        citizen_language_code=code,
        original_text=fx["narrative"],
        normalized_english_text=_NATIVE_FIXTURES["en-IN"]["narrative"],
        structured_fields=t_res["fields"],
        translation_provenance={"model": "mayura:v1"},
    )
    assert reg["language"] == lang_entry["name"]
    assert reg["language_code"] == code
    assert reg["description"] == fx["narrative"]
    assert reg["original_text"] == fx["narrative"]
    assert reg["normalized_text"] == _NATIVE_FIXTURES["en-IN"]["narrative"]
