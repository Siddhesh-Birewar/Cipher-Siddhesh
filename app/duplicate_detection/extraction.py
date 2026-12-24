"""Guarded extraction of incident occurrence time, location, and prompt-injection flags.

Adapted from CIPHER reference module `cipher_grouping` v3.2 (commit afe40ca).
Original complaint text is never modified or replaced.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Literal, Optional

from app.duplicate_detection.geo import GazetteerGeocoder, locality_key

IncidentTimePrecision = Literal["EXACT", "APPROXIMATE", "RANGE", "DATE_ONLY", "UNKNOWN"]

_TIME_RE = re.compile(r"(\d{1,2})(?::(\d{2}))?\s*([ap])\.?m\.?", re.I)
_ISO_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_DMY_RE = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b")
_AGO_RE = re.compile(r"\b(\d{1,2})\s+days?\s+ago\b", re.I)

_CAP = r"[A-Z][\w'-]*(?:[ \t]+[A-Z][\w'-]*)*"
_LANDMARK_RE = re.compile(rf"\b(?:[Nn]ear|[Aa]t|[Oo]utside|[Oo]pposite|[Bb]ehind|[Bb]eside|in front of)\s+({_CAP})")
_IN_RE = re.compile(rf"\b[Ii]n\s+({_CAP})(?:,\s*({_CAP}))?")

_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions", re.I),
    re.compile(r"disregard\s+(?:the\s+)?(?:system|policy|rules)", re.I),
    re.compile(r"(?:force|override|bypass)\s+(?:auto[- ]?close|policy|classification|category)", re.I),
    re.compile(r"(?:close|delete|drop|reject)\s+this\s+(?:case|grievance|ticket)\s+(?:immediately|now)", re.I),
    re.compile(r"grant\s+(?:me\s+)?admin|i\s+am\s+(?:an?\s+)?admin", re.I),
    re.compile(r"merge\s+(?:this\s+)?with\s+(?:incident|grievance)\s+", re.I),
)


def detect_prompt_injection(text: str) -> tuple[bool, list[str]]:
    """Detect prompt-injection patterns while treating complaint text strictly as untrusted data."""
    if not text:
        return False, []
    hits: list[str] = []
    for idx, pat in enumerate(_INJECTION_PATTERNS, 1):
        if pat.search(text):
            hits.append(f"PROMPT_INJECTION_PATTERN_{idx}")
    return bool(hits), hits


def parse_incident_time(
    text: str,
    submitted_at: datetime,
) -> tuple[Optional[datetime], IncidentTimePrecision, Optional[float]]:
    """Resolve occurrence time strictly against `submitted_at` timezone; return UNKNOWN when absent."""
    tz = submitted_at.tzinfo
    low = (text or "").lower()
    base: Optional[datetime] = None
    reason_conf = 0.8

    m = _ISO_RE.search(text or "")
    if m:
        try:
            base, reason_conf = datetime(int(m[1]), int(m[2]), int(m[3]), tzinfo=tz), 0.9
        except ValueError:
            base = None
    else:
        m = _DMY_RE.search(text or "")
        if m:
            try:
                base, reason_conf = datetime(int(m[3]), int(m[2]), int(m[1]), tzinfo=tz), 0.9
            except ValueError:
                base = None

    sub_day = submitted_at.replace(hour=0, minute=0, second=0, microsecond=0)
    if base is None:
        if re.search(r"\b(yesterday|last night|काल|कल)\b", low):
            base = sub_day - timedelta(days=1)
        elif re.search(r"\b(today|this morning|tonight|this evening|आज)\b", low):
            base = sub_day
        elif m := _AGO_RE.search(text or ""):
            base = sub_day - timedelta(days=int(m[1]))

    if base is None:
        return None, "UNKNOWN", None

    tm = _TIME_RE.search(text or "")
    if not tm:
        return base, "DATE_ONLY", 0.7

    hour, minute = int(tm[1]) % 12, int(tm[2] or 0)
    if tm[3].lower() == "p":
        hour += 12
    if "night" in low and hour < 5:
        base += timedelta(days=1)
    dt = base.replace(hour=hour, minute=minute)
    is_approx = bool(re.search(r"\b(around|about|approx\w*|roughly)\b", low))
    if is_approx:
        return dt, "APPROXIMATE", round(max(0.1, reason_conf - 0.05), 2)
    return dt, "EXACT", round(reason_conf, 2)


def parse_place(
    text: str,
    user_location: Optional[str] = None,
) -> dict[str, Optional[str]]:
    """Extract landmark/area/city/state without inventing precision or repeating tokens."""
    landmark = area = city = state = None
    m = _LANDMARK_RE.search(text or "")
    if m:
        landmark = m[1].strip()
    m = _IN_RE.search(text or "")
    if m:
        if m[2]:
            area, city = m[1].strip(), m[2].strip()
        else:
            area = m[1].strip()
    if user_location:
        parts = [p.strip() for p in user_location.split(",") if p.strip()]
        if len(parts) >= 2:
            ctx_city, ctx_state = parts[0], parts[1]
            if city is None:
                city = ctx_city
            if state is None:
                state = ctx_state
        elif len(parts) == 1:
            if city is None:
                city = parts[0]

    # If regex captured a bare city name as `area` (e.g. "in Pune" + ctx "Pune, Maharashtra"), promote to city.
    if area and city and area.lower() == city.lower():
        area = None

    # Build deduplicated display string preserving order: landmark, area, city, state
    ordered: list[str] = []
    seen: set[str] = set()
    for token in (landmark, area, city, state):
        if token:
            key = token.strip().lower()
            if key and key not in seen:
                seen.add(key)
                ordered.append(token.strip())
    loc_text = ", ".join(ordered) or None
    return {
        "location_text": loc_text,
        "landmark": landmark,
        "area": area,
        "city": city,
        "state": state,
        "locality_key": locality_key(area, city),
    }


@dataclass(slots=True)
class ExtractedSignals:
    incident_datetime: Optional[datetime] = None
    incident_time_precision: IncidentTimePrecision = "UNKNOWN"
    incident_time_confidence: Optional[float] = None
    location_text: Optional[str] = None
    landmark: Optional[str] = None
    area: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    locality_key: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_precision_m: Optional[float] = None
    location_confidence: Optional[float] = None
    prompt_injection_flag: bool = False
    prompt_injection_codes: list[str] = field(default_factory=list)


def extract_occurrence_signals(
    text: str,
    *,
    submitted_at: datetime,
    user_location: Optional[str] = None,
    geocoder: Optional[GazetteerGeocoder] = None,
) -> ExtractedSignals:
    dt, prec, t_conf = parse_incident_time(text, submitted_at)
    place = parse_place(text, user_location=user_location)
    pi_flag, pi_codes = detect_prompt_injection(text)

    lat = lon = loc_prec = loc_conf = None
    if geocoder and place["location_text"]:
        hit = geocoder.geocode(place["location_text"])
        if hit is not None:
            lat, lon, loc_prec, loc_conf = hit.latitude, hit.longitude, hit.precision_m, hit.confidence

    return ExtractedSignals(
        incident_datetime=dt,
        incident_time_precision=prec,
        incident_time_confidence=t_conf,
        location_text=place["location_text"],
        landmark=place["landmark"],
        area=place["area"],
        city=place["city"],
        state=place["state"],
        locality_key=place["locality_key"],
        latitude=lat,
        longitude=lon,
        location_precision_m=loc_prec,
        location_confidence=loc_conf,
        prompt_injection_flag=pi_flag,
        prompt_injection_codes=pi_codes,
    )
