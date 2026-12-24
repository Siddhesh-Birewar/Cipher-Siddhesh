"""Shared multilingual Sarvam-powered Grievance Intake Agent (Telegram, Gmail & future channels)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Literal

SubmissionMode = Literal["quick", "guided"]
ResponsePreference = Literal["text_only", "text_and_voice"]
FieldStatus = Literal["KNOWN", "UNKNOWN", "NOT_PROVIDED", "CONFLICTING", "REQUIRES_REVIEW"]

LANGUAGE_CATALOG: dict[str, dict[str, Any]] = {
    "en-IN": {
        "name": "English", "native": "English", "script": "Latin",
        "aliases": ("english", "en", "en-in"),
        "llm_direct": True, "translation_model": "mayura:v1", "stt_model": "saaras:v4", "tts_model": "bulbul:v4",
        "local_ocr_tesseract": True, "online_doc_ai": True, "advertised_in_telegram_picker": True,
    },
    "hi-IN": {
        "name": "Hindi", "native": "हिन्दी", "script": "Devanagari",
        "aliases": ("hindi", "हिन्दी", "हिंदी", "hi", "hi-in"),
        "llm_direct": True, "translation_model": "mayura:v1", "stt_model": "saaras:v4", "tts_model": "bulbul:v4",
        "local_ocr_tesseract": True, "online_doc_ai": True, "advertised_in_telegram_picker": True,
    },
    "mr-IN": {
        "name": "Marathi", "native": "मराठी", "script": "Devanagari",
        "aliases": ("marathi", "मराठी", "mr", "mr-in"),
        "llm_direct": True, "translation_model": "mayura:v1", "stt_model": "saaras:v4", "tts_model": "bulbul:v4",
        "local_ocr_tesseract": True, "online_doc_ai": True, "advertised_in_telegram_picker": True,
    },
    "ta-IN": {
        "name": "Tamil", "native": "தமிழ்", "script": "Tamil",
        "aliases": ("tamil", "தமிழ்", "ta", "ta-in"),
        "llm_direct": True, "translation_model": "mayura:v1", "stt_model": "saaras:v4", "tts_model": "bulbul:v4",
        "local_ocr_tesseract": False, "online_doc_ai": True, "advertised_in_telegram_picker": True,
    },
    "te-IN": {
        "name": "Telugu", "native": "తెలుగు", "script": "Telugu",
        "aliases": ("telugu", "తెలుగు", "te", "te-in"),
        "llm_direct": True, "translation_model": "mayura:v1", "stt_model": "saaras:v4", "tts_model": "bulbul:v4",
        "local_ocr_tesseract": False, "online_doc_ai": True, "advertised_in_telegram_picker": True,
    },
    "gu-IN": {
        "name": "Gujarati", "native": "ગુજરાતી", "script": "Gujarati",
        "aliases": ("gujarati", "ગુજરાતી", "gu", "gu-in"),
        "llm_direct": True, "translation_model": "mayura:v1", "stt_model": "saaras:v4", "tts_model": "bulbul:v4",
        "local_ocr_tesseract": False, "online_doc_ai": True, "advertised_in_telegram_picker": True,
    },
    "ml-IN": {
        "name": "Malayalam", "native": "മലയാളം", "script": "Malayalam",
        "aliases": ("malayalam", "മലയാളം", "ml", "ml-in"),
        "llm_direct": True, "translation_model": "mayura:v1", "stt_model": "saaras:v4", "tts_model": "bulbul:v3",
        "local_ocr_tesseract": False, "online_doc_ai": True, "advertised_in_telegram_picker": True,
    },
    "bn-IN": {
        "name": "Bengali", "native": "বাংলা", "script": "Bengali",
        "aliases": ("bengali", "bangla", "বাংলা", "bn", "bn-in"),
        "llm_direct": True, "translation_model": "mayura:v1", "stt_model": "saaras:v4", "tts_model": "bulbul:v4",
        "local_ocr_tesseract": False, "online_doc_ai": True, "advertised_in_telegram_picker": True,
    },
    "ur-IN": {
        "name": "Urdu", "native": "اردو", "script": "Perso-Arabic",
        "aliases": ("urdu", "اردو", "ur", "ur-in"),
        "llm_direct": False, "translation_model": "sarvam-translate:v1", "stt_model": "saaras:v4", "tts_model": None,
        "local_ocr_tesseract": False, "online_doc_ai": True, "advertised_in_telegram_picker": False,
    },
    "pa-IN": {
        "name": "Punjabi", "native": "ਪੰਜਾਬੀ", "script": "Gurmukhi",
        "aliases": ("punjabi", "ਪੰਜਾਬੀ", "pa", "pa-in"),
        "llm_direct": True, "translation_model": "mayura:v1", "stt_model": "saaras:v4", "tts_model": "bulbul:v4",
        "local_ocr_tesseract": False, "online_doc_ai": True, "advertised_in_telegram_picker": True,
    },
    "kn-IN": {
        "name": "Kannada", "native": "ಕನ್ನಡ", "script": "Kannada",
        "aliases": ("kannada", "ಕನ್ನಡ", "kn", "kn-in"),
        "llm_direct": True, "translation_model": "mayura:v1", "stt_model": "saaras:v4", "tts_model": "bulbul:v4",
        "local_ocr_tesseract": False, "online_doc_ai": True, "advertised_in_telegram_picker": True,
    },
}

WELCOME_MESSAGE = (
    "Welcome to CIPHER Citizen Grievance Assistance. I can help you submit a grievance, "
    "provide supporting documents, and receive updates about your submission. You can communicate "
    "using text or voice and choose your preferred language."
)

QUICK_MODE_PROMPT = (
    "Please describe what happened in your own words. Include as many details as you know, "
    "such as what happened, when and where it occurred, the people or services involved, "
    "and any loss or impact. You may send a text message, voice note, or multiple messages. "
    "You can also attach supporting documents."
)

_SENSITIVE_LABEL_RE = re.compile(
    r"\b(upi\s*pin|atm\s*pin|mpin|otp|one[\s-]*time[\s-]*password|cvv|cvc|pin|password|passcode|card\s*security\s*code|recovery\s*code|bank\s*login)\b",
    re.IGNORECASE,
)
_CARD_NUMBER_RE = re.compile(r"\b(?:\d[ -]*?){13,19}\b")


def resolve_language_selection(text: str) -> str | None:
    """Resolve button callback ('lang:hi-IN') or typed language name/native script to BCP-47 code."""
    cleaned = (text or "").strip()
    if not cleaned:
        return None
    if cleaned.lower().startswith("lang:"):
        code = cleaned.split(":", 1)[1].strip()
        for k in LANGUAGE_CATALOG:
            if k.lower() == code.lower():
                return k
    low = cleaned.lower()
    for code, meta in LANGUAGE_CATALOG.items():
        if low in meta["aliases"]:
            return code
    return None


VERIFIED_TELEGRAM_LANGUAGE_CODES: tuple[str, ...] = (
    "en-IN",
    "hi-IN",
    "mr-IN",
    "bn-IN",
    "gu-IN",
    "ta-IN",
    "te-IN",
    "kn-IN",
    "ml-IN",
    "pa-IN",
)


def build_language_keyboard() -> list[list[dict[str, str]]]:
    """Return 11-language Telegram inline keyboard with native scripts."""
    items = [{"text": f"{meta['native']} ({meta['name']})", "callback_data": f"lang:{code}"} for code, meta in LANGUAGE_CATALOG.items()]
    return [items[i : i + 2] for i in range(0, len(items), 2)]


def build_verified_language_keyboard() -> list[list[dict[str, str]]]:
    """Return the 10 Sarvam mayura:v1 verified languages with English + native script labels."""
    items: list[dict[str, str]] = []
    for code in VERIFIED_TELEGRAM_LANGUAGE_CODES:
        meta = LANGUAGE_CATALOG[code]
        label = "English" if code == "en-IN" else f"{meta['native']} — {meta['name']}"
        items.append({"text": label, "callback_data": f"lang:{code}"})
    return [items[i : i + 2] for i in range(0, len(items), 2)]


def build_welcome_keyboard() -> list[list[dict[str, str]]]:
    return [
        [{"text": "Submit a New Grievance", "callback_data": "menu:new_grievance"}],
        [{"text": "Continue Existing Draft", "callback_data": "menu:continue_draft"}],
        [{"text": "Help", "callback_data": "menu:help"}, {"text": "Change Language", "callback_data": "menu:change_language"}],
    ]


def build_submission_mode_keyboard() -> list[list[dict[str, str]]]:
    return [
        [{"text": "Provide All Details at Once", "callback_data": "mode:quick"}],
        [{"text": "Proceed Step by Step", "callback_data": "mode:guided"}],
    ]


def build_review_keyboard() -> list[list[dict[str, str]]]:
    return [
        [{"text": "Confirm & Submit", "callback_data": "review:confirm_submit"}],
        [{"text": "Edit Information", "callback_data": "review:edit"}],
        [{"text": "Start Again", "callback_data": "review:start_again"}],
    ]


@dataclass(slots=True)
class SensitiveCheckResult:
    detected: bool
    redacted_text: str
    reason: str | None = None
    warning_message: str | None = None


def detect_and_redact_sensitive_input(text: str, *, current_question_key: str | None = None) -> SensitiveCheckResult:
    """Detect PINs, OTPs, CVVs, passwords, and card numbers before LLM/logging/persistence."""
    raw = (text or "").strip()
    if not raw:
        return SensitiveCheckResult(detected=False, redacted_text="")

    has_label = bool(_SENSITIVE_LABEL_RE.search(raw))
    has_card = bool(_CARD_NUMBER_RE.search(raw))
    is_bare_pin = bool(current_question_key == "payment_platform" and re.fullmatch(r"\d{4,6}", raw))

    if has_label or has_card or is_bare_pin:
        redacted = _SENSITIVE_LABEL_RE.sub("[REDACTED_CREDENTIAL_TERM]", raw)
        redacted = _CARD_NUMBER_RE.sub("[REDACTED_CARD_NUMBER]", redacted)
        if is_bare_pin:
            redacted = "[REDACTED_PIN]"
        return SensitiveCheckResult(
            detected=True,
            redacted_text=redacted,
            reason="sensitive_credential_detected",
            warning_message=(
                "For your security, please never share your UPI PIN, ATM PIN, OTP, CVV, password, "
                "or card security codes. I have not saved that value. Please enter only the bank "
                "or payment app name (for example: Google Pay, PhonePe, SBI), or tap Skip."
            ),
        )
    return SensitiveCheckResult(detected=False, redacted_text=raw)


def normalize_payment_platform_answer(
    answer: str,
    *,
    current_question_key: str | None = "payment_platform",
) -> dict[str, Any]:
    """Ensure 'UPI PIN' or secret labels are never recorded as payment_platform."""
    check = detect_and_redact_sensitive_input(answer, current_question_key=current_question_key)
    if check.detected:
        return {
            "accepted": False,
            "payment_platform": None,
            "sensitive_credential_detected": True,
            "warning_message": check.warning_message,
        }
    return {
        "accepted": True,
        "payment_platform": answer.strip(),
        "sensitive_credential_detected": False,
        "warning_message": None,
    }


def get_language_capability(lang_code: str) -> dict[str, Any]:
    """Return full capability metadata for a language from the central registry."""
    resolved = lang_code if lang_code in LANGUAGE_CATALOG else "en-IN"
    meta = LANGUAGE_CATALOG[resolved]
    return {
        "lang_code": resolved,
        "name": meta["name"],
        "native": meta["native"],
        "script": meta["script"],
        "text_input": True,
        "llm_understanding": True,
        "text_generation": True,
        "stt_model": meta["stt_model"],
        "llm_model": "sarvam-105b-conversations",
        "requires_translation_bridge": not meta["llm_direct"],
        "bridge_provider": "sarvam-translate" if not meta["llm_direct"] else None,
        "translation_model": meta["translation_model"],
        "tts_supported": meta["tts_model"] is not None,
        "tts_model": meta["tts_model"],
        "local_ocr_tesseract": meta["local_ocr_tesseract"],
        "online_doc_ai": meta["online_doc_ai"],
        "advertised_in_telegram_picker": meta["advertised_in_telegram_picker"],
    }


def get_advertised_language_registry() -> list[dict[str, Any]]:
    """Return capability records for every language advertised in the Telegram picker."""
    return [get_language_capability(code) for code in VERIFIED_TELEGRAM_LANGUAGE_CODES]


@dataclass(slots=True)
class DraftReviewModel:
    draft_id: str
    draft_version: int
    language_code: str
    submission_mode: SubmissionMode
    citizen_name: str | None = None
    contact_email: str | None = None
    contact_status: str = "SELF_DECLARED_UNVERIFIED"
    incident_description: str = ""
    incident_date: str | None = None
    incident_time: str | None = None
    incident_location: str | None = None
    financial_loss: str | None = None
    payment_platform: str | None = None
    financial_institution: str | None = None
    transaction_reference: str | None = None
    predicted_category: str = "UNCONFIGURED_REQUIRES_REVIEW"
    evidence_items: list[dict[str, str]] = field(default_factory=list)


def render_review_summary(model: DraftReviewModel) -> str:
    """Render honest, grounded pre-submission review summary with PREDICTED & FIR disclaimer."""
    lines = [
        f"Grievance Draft Review (v{model.draft_version}) — Language: {LANGUAGE_CATALOG.get(model.language_code, {}).get('name', 'English')}",
        f"Name: {model.citizen_name or 'Not provided'}",
        f"Email: {model.contact_email or 'Skipped'} ({model.contact_status})",
        f"Incident: {model.incident_description or 'Not provided'}",
        f"Date / Time: {model.incident_date or 'Unknown'} {model.incident_time or ''}".strip(),
        f"Location: {model.incident_location or 'Unknown'}",
        f"Payment App / Institution: {model.payment_platform or 'Not provided'} / {model.financial_institution or 'Not provided'}",
        f"Transaction Ref: {model.transaction_reference or 'Not provided'}",
        f"Financial Loss: {model.financial_loss or 'Not provided'}",
        f"Category [PREDICTED]: {model.predicted_category}",
    ]
    if model.evidence_items:
        ev_str = ", ".join(f"{e['filename']} ({e.get('status', 'STORED_PENDING_REVIEW')})" for e in model.evidence_items)
        lines.append(f"Attached Evidence: {ev_str}")
    else:
        lines.append("Attached Evidence: None")
    lines.append(
        "Note: A CIPHER grievance reference is for intake tracking only and is NOT an official police FIR."
    )
    return "\n".join(lines)
