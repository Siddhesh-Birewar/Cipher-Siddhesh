"""Shared Automatic Language Detection, Transliteration & Code-Switching Service.

Separates the detected incoming input language (`source_language`) from the
citizen's persisted response language (`preferred_response_language`) and handles
ambiguous short inputs without unwanted language switching.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

from app.intake.language_registry import get_language_entry

ScriptType = Literal["native", "latin_transliterated", "mixed", "numeric_or_symbol"]


class LanguageDetectionResult(BaseModel):
    source_language: str
    source_language_code: str
    source_language_name: str
    detected_languages: list[str] = Field(default_factory=list)
    script_type: ScriptType = "native"
    is_code_switched: bool = False
    is_ambiguous: bool = False
    confidence: float = Field(ge=0.0, le=1.0)
    effective_response_language: str


# Unicode block matchers (exclude Devanagari Danda U+0964/U+0965 shared as punctuation across Indic scripts)
_DEVANAGARI_RE = re.compile(r"[\u0900-\u0963\u0966-\u097F]")
_BENGALI_RE = re.compile(r"[\u0980-\u09FF]")
_GURMUKHI_RE = re.compile(r"[\u0A00-\u0A7F]")
_GUJARATI_RE = re.compile(r"[\u0A80-\u0AFF]")
_TAMIL_RE = re.compile(r"[\u0B80-\u0BFF]")
_TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")
_KANNADA_RE = re.compile(r"[\u0C80-\u0CFF]")
_MALAYALAM_RE = re.compile(r"[\u0D00-\u0D7F]")
_URDU_RE = re.compile(r"[\u0600-\u06FF]")
_LATIN_WORD_RE = re.compile(r"\b[A-Za-z]{2,}\b")

_AMBIGUOUS_SHORT_RE = re.compile(
    r"^\s*(yes|no|ok|okay|haan|hanji|ji|ho|hoy|nahi|nope|skip|done|confirm|submit|cancel|unknown|na|n/a|thanks|thank you|[\d\s\+\-\(\)\.,:/]+)\s*$",
    re.IGNORECASE,
)

# Marathi-specific Devanagari lexical & character cues
_MARATHI_DEVANAGARI_MARKERS: tuple[str, ...] = (
    "ळ",
    "आहे",
    "आहेत",
    "नाही",
    "मला",
    "माझ्या",
    "माझा",
    "माझी",
    "तक्रार",
    "फसवणूक",
    "पाठलाग",
    "घडली",
    "तुमच्या",
    "मध्ये",
    "येथे",
    "घेऊन",
    "करण्यात",
    "पैसे गेले",
    "काढले",
    "झाली",
    "झाले",
    "कृपया",
)
_HINDI_DEVANAGARI_MARKERS: tuple[str, ...] = (
    "है",
    "हैं",
    "नहीं",
    "मेरा",
    "मेरी",
    "मेरे",
    "मुझे",
    "शिकायत",
    "धोखाधड़ी",
    "पीछा",
    "कटे",
    "कट गए",
    "हुई",
    "हुआ",
    "पुलिस",
    "थाने",
    "करें",
    "बताएं",
    "गया",
    "गई",
    "धमकी",
)

# Latin transliteration token lexicons
_HINGLISH_WORDS = frozenset(
    {
        "mera",
        "meri",
        "mere",
        "mujhe",
        "paise",
        "paisa",
        "kat",
        "kategaye",
        "gaye",
        "gaya",
        "gayi",
        "dhoka",
        "dhokha",
        "kisi",
        "kisiko",
        "dhamki",
        "bheja",
        "khata",
        "shikayat",
        "thana",
        "madad",
        "karo",
        "kijiye",
        "raha",
        "rahi",
        "ho",
        "hai",
        "hain",
        "nahi",
        "se",
        "mein",
        "par",
        "ko",
        "kyunki",
        "aaya",
        "aayi",
        "bol",
        "chori",
    }
)
_ROMAN_MARATHI_WORDS = frozenset(
    {
        "majha",
        "majhya",
        "maza",
        "mazi",
        "mazya",
        "mala",
        "takrar",
        "fasavnuk",
        "phasavnuk",
        "pathlag",
        "ahe",
        "aahe",
        "aahet",
        "ghadli",
        "ghadla",
        "gele",
        "gelya",
        "konitari",
        "tyane",
        "tine",
        "krpaya",
        "kuthun",
        "kadhle",
        "zhali",
        "zhale",
        "jhaleli",
        "amhi",
        "tumhi",
        "tyacha",
        "madat",
    }
)
_ROMAN_GUJARATI_WORDS = frozenset(
    {
        "maru",
        "mara",
        "mari",
        "chhe",
        "che",
        "fariyad",
        "chetar",
        "chetarapindi",
        "nathi",
        "padi",
        "paisa",
        "kapaya",
        "thai",
        "thayu",
        "madad",
        "kone",
        "tamne",
    }
)


def _count_markers(text: str, markers: tuple[str, ...]) -> int:
    return sum(text.count(m) for m in markers)


def detect_text_language(
    text: str,
    *,
    preferred_language: str = "English",
) -> LanguageDetectionResult:
    """Detect incoming text language, script, code-switching, and transliteration."""
    pref_entry = get_language_entry(preferred_language)
    raw = (text or "").strip()

    # 1. Ambiguous / very short / numeric / confirmation tokens -> retain persisted preference
    if not raw or _AMBIGUOUS_SHORT_RE.match(raw):
        is_num_only = bool(raw) and not any(ch.isalpha() for ch in raw)
        return LanguageDetectionResult(
            source_language=pref_entry.bcp47,
            source_language_code=pref_entry.code,
            source_language_name=pref_entry.english_name,
            detected_languages=[pref_entry.code],
            script_type="numeric_or_symbol" if is_num_only else "native",
            is_code_switched=False,
            is_ambiguous=True,
            confidence=0.35,
            effective_response_language=pref_entry.english_name,
        )

    # Count native script occurrences
    script_counts: dict[str, int] = {
        "devanagari": len(_DEVANAGARI_RE.findall(raw)),
        "gu": len(_GUJARATI_RE.findall(raw)),
        "bn": len(_BENGALI_RE.findall(raw)),
        "ta": len(_TAMIL_RE.findall(raw)),
        "te": len(_TELUGU_RE.findall(raw)),
        "kn": len(_KANNADA_RE.findall(raw)),
        "ml": len(_MALAYALAM_RE.findall(raw)),
        "pa": len(_GURMUKHI_RE.findall(raw)),
        "ur": len(_URDU_RE.findall(raw)),
    }
    indic_scripts_present = [k for k, v in script_counts.items() if v > 0]
    latin_words = [w.lower() for w in _LATIN_WORD_RE.findall(raw)]
    latin_char_count = sum(len(w) for w in latin_words)

    detected_codes: list[str] = []

    if indic_scripts_present:
        # Resolve dominant Indic script
        for script_key, count in sorted(script_counts.items(), key=lambda kv: kv[1], reverse=True):
            if count == 0:
                continue
            if script_key == "devanagari":
                mr_score = _count_markers(raw, _MARATHI_DEVANAGARI_MARKERS)
                hi_score = _count_markers(raw, _HINDI_DEVANAGARI_MARKERS)
                if mr_score > hi_score:
                    code = "mr"
                elif hi_score > mr_score:
                    code = "hi"
                else:
                    code = pref_entry.code if pref_entry.code in ("mr", "hi") else "hi"
                if code not in detected_codes:
                    detected_codes.append(code)
            else:
                if script_key not in detected_codes:
                    detected_codes.append(script_key)

        has_latin_terms = len(latin_words) >= 1 and latin_char_count >= 3
        is_mixed = len(detected_codes) > 1 or has_latin_terms
        if has_latin_terms and "en" not in detected_codes:
            detected_codes.append("en")

        primary_code = detected_codes[0]
        entry = get_language_entry(primary_code)
        return LanguageDetectionResult(
            source_language=entry.bcp47,
            source_language_code=entry.code,
            source_language_name=entry.english_name,
            detected_languages=detected_codes,
            script_type="mixed" if is_mixed else "native",
            is_code_switched=is_mixed,
            is_ambiguous=False,
            confidence=0.92 if not is_mixed else 0.87,
            effective_response_language=pref_entry.english_name,
        )

    # Pure Latin characters -> distinguish English vs Hinglish / Roman Marathi / Roman Gujarati
    token_set = set(latin_words)
    hi_hits = len(token_set & _HINGLISH_WORDS)
    mr_hits = len(token_set & _ROMAN_MARATHI_WORDS)
    gu_hits = len(token_set & _ROMAN_GUJARATI_WORDS)

    best_translit_code: str | None = None
    best_hits = 0
    for code_cand, hits in (("mr", mr_hits), ("hi", hi_hits), ("gu", gu_hits)):
        if hits > best_hits:
            best_hits = hits
            best_translit_code = code_cand
        elif hits == best_hits and hits > 0 and pref_entry.code == code_cand:
            best_translit_code = code_cand

    if best_translit_code and best_hits >= 2:
        entry = get_language_entry(best_translit_code)
        english_ratio = max(0, len(latin_words) - best_hits)
        is_switched = english_ratio >= 2
        langs = [entry.code, "en"] if is_switched else [entry.code]
        return LanguageDetectionResult(
            source_language=entry.bcp47,
            source_language_code=entry.code,
            source_language_name=entry.english_name,
            detected_languages=langs,
            script_type="latin_transliterated",
            is_code_switched=is_switched,
            is_ambiguous=False,
            confidence=round(min(0.90, 0.72 + best_hits * 0.04), 2),
            effective_response_language=pref_entry.english_name,
        )

    # Short Latin message (< 18 chars) that didn't hit strong translit markers
    if len(raw) < 18 and len(latin_words) <= 2:
        return LanguageDetectionResult(
            source_language=pref_entry.bcp47,
            source_language_code=pref_entry.code,
            source_language_name=pref_entry.english_name,
            detected_languages=[pref_entry.code],
            script_type="native",
            is_code_switched=False,
            is_ambiguous=True,
            confidence=0.45,
            effective_response_language=pref_entry.english_name,
        )

    # Default English
    en_entry = get_language_entry("en")
    return LanguageDetectionResult(
        source_language=en_entry.bcp47,
        source_language_code="en",
        source_language_name="English",
        detected_languages=["en"],
        script_type="native",
        is_code_switched=False,
        is_ambiguous=False,
        confidence=0.90,
        effective_response_language=pref_entry.english_name,
    )
