"""Language identification and text normalization for CIPHER's 11 supported languages."""

import re

SUPPORTED_LANGUAGES: tuple[str, ...] = (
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
)

_MARATHI_MARKERS = (
    "आहे",
    "नाही",
    "रस्ता",
    "पुणे",
    "मुंबई",
    "मध्ये",
    "तक्रार",
    "माझ्या",
    "खराब",
    "पाणी",
    "नोंदवायची",
    "करायची",
    "येथे",
    "तुटलेला",
    "फसवणूक",
    "बँक",
    "खात्यातून",
    "काल",
    "झाली",
    "मिळाले",
    "पुण्यात",
    "द्वारे",
)

_HINDI_MARKERS = (
    "है",
    "नहीं",
    "सड़क",
    "शिकायत",
    "मेरा",
    "मेरी",
    "में",
    "खराब",
    "पानी",
    "दर्ज",
    "करना",
    "यहाँ",
    "टूटी",
    "धोखाधड़ी",
    "बैंक",
    "कल",
    "हुई",
)

# Common Hindi / Marathi civic terms normalized to English for downstream extraction.
_MULTILINGUAL_TERM_MAP: dict[str, str] = {
    "सड़क": "road",
    "रस्ता": "road",
    "गड्ढे": "potholes",
    "खड्डे": "potholes",
    "टूटी": "damaged",
    "तुटलेला": "damaged",
    "खराब": "damaged",
    "शिकायत": "grievance",
    "तक्रार": "grievance",
    "पानी": "water",
    "पाणी": "water",
    "बिजली": "electricity",
    "वीज": "electricity",
    "कचरा": "garbage",
    "नाली": "drainage",
    "गटार": "drainage",
    "पुणे": "Pune",
    "पुण्यात": "in Pune",
    "मुंबई": "Mumbai",
    "दिल्ली": "Delhi",
    "नागपूर": "Nagpur",
    "हाँ": "yes",
    "हो": "yes",
    "होय": "yes",
    "नहीं": "no",
    "नाही": "no",
}


def detect_language(text: str, preferred_language: str | None = None) -> str:
    """Identify one of the 11 supported languages from Unicode script and markers."""
    cleaned = (text or "").strip()
    if not cleaned:
        return preferred_language if preferred_language in SUPPORTED_LANGUAGES else "English"

    if re.search(r"[\u0900-\u0963\u0966-\u097F]", cleaned):
        marathi_hits = sum(1 for m in _MARATHI_MARKERS if m in cleaned)
        hindi_hits = sum(1 for h in _HINDI_MARKERS if h in cleaned)
        if marathi_hits > hindi_hits:
            return "Marathi"
        if hindi_hits > marathi_hits:
            return "Hindi"
        if preferred_language in ("Marathi", "Hindi"):
            return preferred_language
        return "Hindi"

    script_ranges: tuple[tuple[str, str], ...] = (
        (r"[\u0B80-\u0BFF]", "Tamil"),
        (r"[\u0C00-\u0C7F]", "Telugu"),
        (r"[\u0A80-\u0AFF]", "Gujarati"),
        (r"[\u0D00-\u0D7F]", "Malayalam"),
        (r"[\u0980-\u09FF]", "Bengali"),
        (r"[\u0600-\u06FF]", "Urdu"),
        (r"[\u0A00-\u0A7F]", "Punjabi"),
        (r"[\u0C80-\u0CFF]", "Kannada"),
    )
    for pattern, lang in script_ranges:
        if re.search(pattern, cleaned):
            return lang

    return "English"


def normalize_text(text: str, detected_language: str) -> str:
    """Normalize whitespace and produce an English-normalized representation separately."""
    collapsed = re.sub(r"\s+", " ", (text or "").strip())
    if not collapsed:
        return ""
    if detected_language == "English":
        return collapsed

    normalized = collapsed
    for src, dst in _MULTILINGUAL_TERM_MAP.items():
        normalized = normalized.replace(src, dst)
    return f"[{detected_language}] {normalized}"
