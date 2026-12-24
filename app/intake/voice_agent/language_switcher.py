"""CIPHER Per-Turn Multilingual TTS Language-Switching Manager & Pipecat Adapter.

Resolves Dograh's single-language `SarvamTTSConfiguration` initialization limit
without modifying Dograh internals:
- Detects preferred language from STT BCP-47 code + script/lexical cues.
- Maintains sticky session language so natural code-switching never flips TTS randomly.
- Supports deliberate mid-call language switches across all 10 CIPHER languages.
- Selects verified Sarvam `bulbul:v3` voices and falls back safely for unsupported values.
- Preserves full conversation state across language switches and provider failures.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

# Exact 10 CIPHER languages supported by Sarvam `bulbul:v3` + `saaras:v3`
CIPHER_VOICE_LANG_CONFIG: dict[str, dict[str, str]] = {
    "en-IN": {"name": "English", "default_voice": "shubh", "pipecat_code": "EN"},
    "hi-IN": {"name": "Hindi", "default_voice": "shubh", "pipecat_code": "HI"},
    "mr-IN": {"name": "Marathi", "default_voice": "shubh", "pipecat_code": "MR"},
    "ta-IN": {"name": "Tamil", "default_voice": "gokul", "pipecat_code": "TA"},
    "te-IN": {"name": "Telugu", "default_voice": "kavitha", "pipecat_code": "TE"},
    "gu-IN": {"name": "Gujarati", "default_voice": "shubh", "pipecat_code": "GU"},
    "ml-IN": {"name": "Malayalam", "default_voice": "shubh", "pipecat_code": "ML"},
    "bn-IN": {"name": "Bengali", "default_voice": "shubh", "pipecat_code": "BN"},
    "pa-IN": {"name": "Punjabi", "default_voice": "shubh", "pipecat_code": "PA"},
    "kn-IN": {"name": "Kannada", "default_voice": "kavitha", "pipecat_code": "KN"},
}

# Verified `bulbul:v3` voices from Dograh's api/services/configuration/options/sarvam.py
SARVAM_V3_VERIFIED_VOICES: frozenset[str] = frozenset(
    {
        "shubh", "aditya", "ritu", "priya", "neha", "rahul", "pooja", "rohan",
        "simran", "kavya", "amit", "dev", "ishita", "shreya", "ratan", "varun",
        "manan", "sumit", "roopa", "kabir", "aayan", "ashutosh", "advait",
        "amelia", "sophia", "anand", "tanya", "tarun", "sunny", "mani",
        "gokul", "vijay", "shruti", "suhani", "mohit", "kavitha", "rehan",
        "soham", "rupali",
    }
)

# Deliberate mid-call switch patterns (case-insensitive)
_EXPLICIT_SWITCH_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(?:speak|talk|switch|change|reply|continue)\s+(?:back\s+)?(?:in|to)\s+english\b", re.I), "en-IN"),
    (re.compile(r"\b(?:speak|talk|switch|change|reply|continue)\s+(?:back\s+)?(?:in|to)\s+hindi\b|हिंदी\s*में\s*बोल|हिन्दी\s*में\s*बात", re.I), "hi-IN"),
    (re.compile(r"\b(?:speak|talk|switch|change|reply|continue)\s+(?:back\s+)?(?:in|to)\s+marathi\b|मराठीत\s*बोल|मराठी\s*मध्ये\s*बोल", re.I), "mr-IN"),
    (re.compile(r"\b(?:speak|talk|switch|change|reply|continue)\s+(?:back\s+)?(?:in|to)\s+tamil\b|தமிழில்\s*பேசு", re.I), "ta-IN"),
    (re.compile(r"\b(?:speak|talk|switch|change|reply|continue)\s+(?:back\s+)?(?:in|to)\s+telugu\b|తెలుగులో\s*మాట్లాడండి", re.I), "te-IN"),
    (re.compile(r"\b(?:speak|talk|switch|change|reply|continue)\s+(?:back\s+)?(?:in|to)\s+gujarati\b|ગુજરાતીમાં\s*બોલો", re.I), "gu-IN"),
    (re.compile(r"\b(?:speak|talk|switch|change|reply|continue)\s+(?:back\s+)?(?:in|to)\s+malayalam\b|മലയാളത്തിൽ\s*സംസാരിക്കൂ", re.I), "ml-IN"),
    (re.compile(r"\b(?:speak|talk|switch|change|reply|continue)\s+(?:back\s+)?(?:in|to)\s+bengali\b|বাংলায়\s*বলুন", re.I), "bn-IN"),
    (re.compile(r"\b(?:speak|talk|switch|change|reply|continue)\s+(?:back\s+)?(?:in|to)\s+punjabi\b|ਪੰਜਾਬੀ\s*ਵਿੱਚ\s*ਬੋਲੋ", re.I), "pa-IN"),
    (re.compile(r"\b(?:speak|talk|switch|change|reply|continue)\s+(?:back\s+)?(?:in|to)\s+kannada\b|ಕನ್ನಡದಲ್ಲಿ\s*ಮಾತನಾಡಿ", re.I), "kn-IN"),
]

# Lexical Marathi markers (to disambiguate Devanagari vs Hindi)
_MARATHI_MARKERS = re.compile(r"(आहे|नाही|माझे|तुम्ही|मला|तक्रार|नमस्कार|कृपया|आत्ता|नोंद|करायची|मध्ये|होय|ळ)")

# Script Unicode ranges for fast deterministic detection
_SCRIPT_RANGES: list[tuple[str, re.Pattern[str]]] = [
    ("ta-IN", re.compile(r"[\u0B80-\u0BFF]")),
    ("te-IN", re.compile(r"[\u0C00-\u0C7F]")),
    ("gu-IN", re.compile(r"[\u0A80-\u0AFF]")),
    ("ml-IN", re.compile(r"[\u0D00-\u0D7F]")),
    ("bn-IN", re.compile(r"[\u0980-\u09FF]")),
    ("pa-IN", re.compile(r"[\u0A00-\u0A7F]")),
    ("kn-IN", re.compile(r"[\u0C80-\u0CFF]")),
]
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_LATIN_RE = re.compile(r"[A-Za-z]")


def normalize_bcp47(code: str | None) -> str | None:
    """Normalize short or full code to one of the 10 supported CIPHER BCP-47 codes."""
    if not code:
        return None
    raw = code.strip().lower()
    if raw in ("unknown", "auto", ""):
        return None
    for bcp47, meta in CIPHER_VOICE_LANG_CONFIG.items():
        if raw in (bcp47.lower(), bcp47.split("-")[0].lower(), meta["name"].lower()):
            return bcp47
    return None


def resolve_voice(language: str, preferred_voice: str | None = None) -> str:
    """Return a verified Sarvam `bulbul:v3` voice for the target language."""
    if preferred_voice and preferred_voice.strip().lower() in SARVAM_V3_VERIFIED_VOICES:
        return preferred_voice.strip().lower()
    cfg = CIPHER_VOICE_LANG_CONFIG.get(language)
    return cfg["default_voice"] if cfg else "shubh"


def detect_explicit_language_switch(text: str) -> str | None:
    """Detect deliberate mid-call language switch requests."""
    if not text:
        return None
    for pattern, target_lang in _EXPLICIT_SWITCH_PATTERNS:
        if pattern.search(text):
            return target_lang
    return None


def detect_script_language(text: str) -> str | None:
    """Detect dominant Indic script language from transcript text."""
    if not text:
        return None
    counts: list[tuple[int, str]] = []
    for lang, pat in _SCRIPT_RANGES:
        c = len(pat.findall(text))
        if c > 0:
            counts.append((c, lang))
    dev_count = len(_DEVANAGARI_RE.findall(text))
    if dev_count > 0:
        lang = "mr-IN" if _MARATHI_MARKERS.search(text) else "hi-IN"
        counts.append((dev_count, lang))
    latin_count = len(_LATIN_RE.findall(text))
    if latin_count > 0:
        counts.append((latin_count, "en-IN"))
    if not counts:
        return None
    counts.sort(reverse=True)
    best_count, best_lang = counts[0]
    total = sum(c for c, _ in counts)
    # Require clear dominance (>60%) so short English terms in Indic speech don't flip language
    if total > 0 and (best_count / total) >= 0.6:
        return best_lang
    return None


@dataclass
class VoiceLanguageDecision:
    target_language: str
    voice: str
    model: str = "bulbul:v3"
    changed: bool = False
    reason: str = "maintained"
    fallback_used: bool = False
    pipecat_language_name: str = "HI"


@dataclass
class VoiceLanguageSession:
    """Tracks sticky caller language, voice, and switch history without losing call state."""

    default_language: str = "en-IN"
    active_language: str | None = None
    active_voice: str | None = None
    switch_history: list[dict[str, str]] = field(default_factory=list)
    conversation_state: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        norm_default = normalize_bcp47(self.default_language) or "en-IN"
        self.default_language = norm_default
        if self.active_language is None:
            self.active_language = norm_default
        else:
            self.active_language = normalize_bcp47(self.active_language) or norm_default
        self.active_voice = resolve_voice(self.active_language, self.active_voice)

    def select_for_turn(
        self,
        *,
        stt_language_code: str | None = None,
        transcript: str = "",
        preferred_voice: str | None = None,
    ) -> VoiceLanguageDecision:
        """Choose TTS language/voice for the current turn while preserving call state."""
        prev_lang = self.active_language or self.default_language
        fallback_used = False

        # 1. Explicit mid-call language switch always wins
        explicit = detect_explicit_language_switch(transcript)
        if explicit:
            chosen = explicit
            reason = "explicit_switch"
        # 2. First real turn (before language is locked by speech) or unambiguous STT detection
        elif not self.switch_history and (
            (stt_lang := normalize_bcp47(stt_language_code)) is not None
            or (stt_lang := detect_script_language(transcript)) is not None
        ):
            chosen = stt_lang
            reason = "initial_detection"
        # 3. Unsupported explicit STT code -> keep safe active/fallback language
        elif stt_language_code and stt_language_code.strip().lower() not in ("", "unknown", "auto") and normalize_bcp47(stt_language_code) is None:
            chosen = prev_lang
            reason = "unsupported_language_fallback"
            fallback_used = True
        # 4. Otherwise keep sticky session language (prevents random flips on code-switching)
        else:
            chosen = prev_lang
            reason = "maintained_sticky"

        voice = resolve_voice(chosen, preferred_voice)
        if preferred_voice and preferred_voice.strip().lower() not in SARVAM_V3_VERIFIED_VOICES:
            fallback_used = True

        changed = (chosen != prev_lang) or (not self.switch_history and reason == "initial_detection")
        self.active_language = chosen
        self.active_voice = voice
        if changed or not self.switch_history:
            self.switch_history.append({"from": prev_lang, "to": chosen, "reason": reason, "voice": voice})

        return VoiceLanguageDecision(
            target_language=chosen,
            voice=voice,
            model="bulbul:v3",
            changed=changed,
            reason=reason,
            fallback_used=fallback_used,
            pipecat_language_name=CIPHER_VOICE_LANG_CONFIG[chosen]["pipecat_code"],
        )


async def apply_tts_language_switch(
    tts_service: Any,
    settings_cls: Any,
    language_enum: Any,
    decision: VoiceLanguageDecision,
) -> bool:
    """Apply a runtime language/voice update to Pipecat's SarvamTTSService safely.

    Returns True when settings were updated, False on provider error (caller state stays intact).
    """
    try:
        lang_val = getattr(language_enum, decision.pipecat_language_name, None)
        if lang_val is None:
            lang_val = decision.target_language
        delta = settings_cls(model=decision.model, voice=decision.voice, language=lang_val)
        await tts_service._update_settings(delta)
        return True
    except Exception:
        return False
