"""Central Machine-Readable Language Capability Registry for CIPHER.

Defines separate verified capability matrices for Online (Sarvam AI) and
Offline (local Ollama Qwen3 8B, Faster-Whisper, PyMuPDF, Tesseract, GLM-OCR,
Nomic Embed Text) engines across text, voice, document, and OCR modalities.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ProcessingEngineMode = Literal["online", "offline"]
ModalityKind = Literal["text", "voice", "document", "ocr", "translation"]


class OnlineSarvamCapabilities(BaseModel):
    text_understanding: bool = True
    text_generation: bool = True
    classification: bool = True
    translation: bool = True
    translation_model: str | None = "mayura:v1"
    voice_stt: bool = True
    stt_model: str | None = "saaras:v4"
    voice_tts: bool = True
    tts_model: str | None = "bulbul:v4"
    document_extraction: bool = True
    ocr: bool = True
    transliteration: bool = True
    code_switching: bool = True


class OfflineLocalCapabilities(BaseModel):
    text_understanding: bool = True
    text_generation: bool = True
    classification: bool = True
    llm_model: str = "qwen3:8b"
    voice_stt: bool = True
    stt_model: str = "faster-whisper-small"
    native_pdf: bool = True
    ocr_tesseract: bool = False
    ocr_glm: bool = True
    embeddings: bool = True
    embedding_model: str = "nomic-embed-text:v1.5"
    transliteration: bool = True
    code_switching: bool = True


class LanguageCapabilityEntry(BaseModel):
    code: str
    bcp47: str
    english_name: str
    native_name: str
    script: str
    aliases: tuple[str, ...] = ()
    advertised_in_picker: bool = True
    online_sarvam: OnlineSarvamCapabilities = Field(default_factory=OnlineSarvamCapabilities)
    offline_local: OfflineLocalCapabilities = Field(default_factory=OfflineLocalCapabilities)
    limitations: list[str] = Field(default_factory=list)


_LANGUAGE_REGISTRY: tuple[LanguageCapabilityEntry, ...] = (
    LanguageCapabilityEntry(
        code="en",
        bcp47="en-IN",
        english_name="English",
        native_name="English",
        script="Latin",
        aliases=("english", "en", "en-in", "en-us", "en-gb"),
        advertised_in_picker=True,
        online_sarvam=OnlineSarvamCapabilities(
            translation_model="mayura:v1",
            stt_model="saaras:v4",
            tts_model="bulbul:v4",
        ),
        offline_local=OfflineLocalCapabilities(
            ocr_tesseract=True,
            ocr_glm=True,
        ),
        limitations=[],
    ),
    LanguageCapabilityEntry(
        code="hi",
        bcp47="hi-IN",
        english_name="Hindi",
        native_name="हिन्दी",
        script="Devanagari",
        aliases=("hindi", "हिन्दी", "हिंदी", "hinglish", "hi", "hi-in"),
        advertised_in_picker=True,
        online_sarvam=OnlineSarvamCapabilities(
            translation_model="mayura:v1",
            stt_model="saaras:v4",
            tts_model="bulbul:v4",
        ),
        offline_local=OfflineLocalCapabilities(
            ocr_tesseract=True,
            ocr_glm=True,
        ),
        limitations=[
            "Handwritten Devanagari notes with low contrast may require manual citizen verification.",
        ],
    ),
    LanguageCapabilityEntry(
        code="mr",
        bcp47="mr-IN",
        english_name="Marathi",
        native_name="मराठी",
        script="Devanagari",
        aliases=("marathi", "मराठी", "mr", "mr-in"),
        advertised_in_picker=True,
        online_sarvam=OnlineSarvamCapabilities(
            translation_model="mayura:v1",
            stt_model="saaras:v4",
            tts_model="bulbul:v4",
        ),
        offline_local=OfflineLocalCapabilities(
            ocr_tesseract=True,
            ocr_glm=True,
        ),
        limitations=[
            "Handwritten Marathi notes with low contrast may require manual citizen verification.",
        ],
    ),
    LanguageCapabilityEntry(
        code="gu",
        bcp47="gu-IN",
        english_name="Gujarati",
        native_name="ગુજરાતી",
        script="Gujarati",
        aliases=("gujarati", "ગુજરાતી", "gu", "gu-in"),
        advertised_in_picker=True,
        online_sarvam=OnlineSarvamCapabilities(
            translation_model="mayura:v1",
            stt_model="saaras:v4",
            tts_model="bulbul:v4",
        ),
        offline_local=OfflineLocalCapabilities(
            ocr_tesseract=False,
            ocr_glm=True,
        ),
        limitations=[
            "Offline Tesseract does not include Gujarati traineddata ('guj'); scanned Gujarati images rely on glm-ocr:latest or native PDF text.",
            "Citizen should review offline Faster-Whisper transcript accuracy on regional Gujarati speech.",
        ],
    ),
    LanguageCapabilityEntry(
        code="bn",
        bcp47="bn-IN",
        english_name="Bengali",
        native_name="বাংলা",
        script="Bengali",
        aliases=("bengali", "bangla", "বাংলা", "bn", "bn-in"),
        advertised_in_picker=True,
        online_sarvam=OnlineSarvamCapabilities(
            translation_model="mayura:v1",
            stt_model="saaras:v4",
            tts_model="bulbul:v4",
        ),
        offline_local=OfflineLocalCapabilities(
            ocr_tesseract=False,
            ocr_glm=True,
        ),
        limitations=[
            "Offline Tesseract is configured only for eng/hin/mar; scanned Bengali images use glm-ocr:latest.",
            "Citizen should review offline Faster-Whisper transcript accuracy on regional Bengali speech.",
        ],
    ),
    LanguageCapabilityEntry(
        code="ta",
        bcp47="ta-IN",
        english_name="Tamil",
        native_name="தமிழ்",
        script="Tamil",
        aliases=("tamil", "தமிழ்", "ta", "ta-in"),
        advertised_in_picker=True,
        online_sarvam=OnlineSarvamCapabilities(
            translation_model="mayura:v1",
            stt_model="saaras:v4",
            tts_model="bulbul:v4",
        ),
        offline_local=OfflineLocalCapabilities(
            ocr_tesseract=False,
            ocr_glm=True,
        ),
        limitations=[
            "Offline Tesseract is configured only for eng/hin/mar; scanned Tamil images use glm-ocr:latest.",
            "Citizen should review offline Faster-Whisper transcript accuracy on Tamil audio.",
        ],
    ),
    LanguageCapabilityEntry(
        code="te",
        bcp47="te-IN",
        english_name="Telugu",
        native_name="తెలుగు",
        script="Telugu",
        aliases=("telugu", "తెలుగు", "te", "te-in"),
        advertised_in_picker=True,
        online_sarvam=OnlineSarvamCapabilities(
            translation_model="mayura:v1",
            stt_model="saaras:v4",
            tts_model="bulbul:v4",
        ),
        offline_local=OfflineLocalCapabilities(
            ocr_tesseract=False,
            ocr_glm=True,
        ),
        limitations=[
            "Offline Tesseract is configured only for eng/hin/mar; scanned Telugu images use glm-ocr:latest.",
            "Citizen should review offline Faster-Whisper transcript accuracy on Telugu audio.",
        ],
    ),
    LanguageCapabilityEntry(
        code="kn",
        bcp47="kn-IN",
        english_name="Kannada",
        native_name="ಕನ್ನಡ",
        script="Kannada",
        aliases=("kannada", "ಕನ್ನಡ", "kn", "kn-in"),
        advertised_in_picker=True,
        online_sarvam=OnlineSarvamCapabilities(
            translation_model="mayura:v1",
            stt_model="saaras:v4",
            tts_model="bulbul:v4",
        ),
        offline_local=OfflineLocalCapabilities(
            ocr_tesseract=False,
            ocr_glm=True,
        ),
        limitations=[
            "Offline Tesseract is configured only for eng/hin/mar; scanned Kannada images use glm-ocr:latest.",
            "Citizen should review offline Faster-Whisper transcript accuracy on Kannada audio.",
        ],
    ),
    LanguageCapabilityEntry(
        code="ml",
        bcp47="ml-IN",
        english_name="Malayalam",
        native_name="മലയാളം",
        script="Malayalam",
        aliases=("malayalam", "മലയാളം", "ml", "ml-in"),
        advertised_in_picker=True,
        online_sarvam=OnlineSarvamCapabilities(
            translation_model="mayura:v1",
            stt_model="saaras:v4",
            tts_model="bulbul:v3",
        ),
        offline_local=OfflineLocalCapabilities(
            ocr_tesseract=False,
            ocr_glm=True,
        ),
        limitations=[
            "Offline Tesseract is configured only for eng/hin/mar; scanned Malayalam images use glm-ocr:latest.",
            "Citizen should review offline Faster-Whisper transcript accuracy on Malayalam audio.",
        ],
    ),
    LanguageCapabilityEntry(
        code="pa",
        bcp47="pa-IN",
        english_name="Punjabi",
        native_name="ਪੰਜਾਬੀ",
        script="Gurmukhi",
        aliases=("punjabi", "ਪੰਜਾਬੀ", "pa", "pa-in"),
        advertised_in_picker=True,
        online_sarvam=OnlineSarvamCapabilities(
            translation_model="mayura:v1",
            stt_model="saaras:v4",
            tts_model="bulbul:v4",
        ),
        offline_local=OfflineLocalCapabilities(
            ocr_tesseract=False,
            ocr_glm=True,
        ),
        limitations=[
            "Offline Tesseract is configured only for eng/hin/mar; scanned Gurmukhi images use glm-ocr:latest.",
            "Citizen should review offline Faster-Whisper transcript accuracy on Punjabi audio.",
        ],
    ),
    LanguageCapabilityEntry(
        code="ur",
        bcp47="ur-IN",
        english_name="Urdu",
        native_name="اردو",
        script="Perso-Arabic",
        aliases=("urdu", "اردو", "ur", "ur-in"),
        advertised_in_picker=False,
        online_sarvam=OnlineSarvamCapabilities(
            translation_model="sarvam-translate:v1",
            stt_model="saaras:v4",
            voice_tts=False,
            tts_model=None,
        ),
        offline_local=OfflineLocalCapabilities(
            ocr_tesseract=False,
            ocr_glm=True,
        ),
        limitations=[
            "Urdu voice TTS is unavailable on Sarvam bulbul and Perso-Arabic Tesseract OCR is not installed locally; kept out of primary picker until full end-to-end verification.",
        ],
    ),
)

_BY_CODE: dict[str, LanguageCapabilityEntry] = {e.code: e for e in _LANGUAGE_REGISTRY}
_BY_BCP47: dict[str, LanguageCapabilityEntry] = {e.bcp47.lower(): e for e in _LANGUAGE_REGISTRY}
_BY_ALIAS: dict[str, LanguageCapabilityEntry] = {}
for _entry in _LANGUAGE_REGISTRY:
    _BY_ALIAS[_entry.code.lower()] = _entry
    _BY_ALIAS[_entry.bcp47.lower()] = _entry
    _BY_ALIAS[_entry.english_name.lower()] = _entry
    _BY_ALIAS[_entry.native_name.lower()] = _entry
    for _al in _entry.aliases:
        _BY_ALIAS[_al.lower()] = _entry


def get_language_registry() -> list[LanguageCapabilityEntry]:
    """Return full machine-readable language capability registry."""
    return list(_LANGUAGE_REGISTRY)


def resolve_language_entry(value: str | None) -> LanguageCapabilityEntry | None:
    """Resolve code, BCP-47 tag, English name, native name, or alias without defaulting."""
    if not value:
        return None
    key = value.strip().lower()
    if key.startswith("lang:"):
        key = key.split(":", 1)[1].strip()
    return _BY_ALIAS.get(key) or _BY_CODE.get(key) or _BY_BCP47.get(key)


def get_language_entry(value: str | None) -> LanguageCapabilityEntry:
    """Resolve language entry, defaulting safely to English when unrecognized."""
    return resolve_language_entry(value) or _BY_CODE["en"]


def get_picker_languages(*, include_unadvertised: bool = False) -> list[dict[str, Any]]:
    """Build language selector payload directly from local verified registry (no remote calls)."""
    out: list[dict[str, Any]] = []
    for entry in _LANGUAGE_REGISTRY:
        if not include_unadvertised and not entry.advertised_in_picker:
            continue
        out.append(entry.model_dump())
    return out


def check_modality_support(
    language: str | None,
    *,
    processing_mode: ProcessingEngineMode,
    modality: ModalityKind,
) -> dict[str, Any]:
    """Verify honest modality support for the selected language & processing engine."""
    entry = get_language_entry(language)
    if processing_mode == "online":
        caps = entry.online_sarvam
        supported_map = {
            "text": caps.text_understanding and caps.text_generation,
            "voice": caps.voice_stt,
            "document": caps.document_extraction,
            "ocr": caps.ocr,
            "translation": caps.translation,
        }
        engine = "online_sarvam"
    else:
        caps_off = entry.offline_local
        supported_map = {
            "text": caps_off.text_understanding and caps_off.text_generation,
            "voice": caps_off.voice_stt,
            "document": caps_off.native_pdf or caps_off.ocr_glm or caps_off.ocr_tesseract,
            "ocr": caps_off.ocr_tesseract or caps_off.ocr_glm,
            "translation": caps_off.text_understanding,
        }
        engine = "offline_local"

    supported = bool(supported_map.get(modality, False))
    return {
        "language_code": entry.code,
        "bcp47": entry.bcp47,
        "english_name": entry.english_name,
        "processing_mode": processing_mode,
        "engine": engine,
        "modality": modality,
        "supported": supported,
        "limitations": list(entry.limitations),
    }
