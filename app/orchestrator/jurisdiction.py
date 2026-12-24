"""Deterministic jurisdiction resolution and eligibility matching.

Resolves incident location text against canonical Indian state/district scopes
and strictly blocks cross-jurisdiction routing or officer assignment.
"""

from __future__ import annotations

import re
from typing import Any

# Ordered most-specific (district/city) to state-level.
_DISTRICT_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    ("MH_PNQ", "MH", re.compile(r"\b(pune|lonavala|pimpri|chinchwad|baramati|hinjewadi|kothrud|hadapsar)\b", re.I)),
    ("MH_MUM", "MH", re.compile(r"\b(mumbai|thane|navi\s*mumbai|bandra|andheri|dadar|borivali|kalyan)\b", re.I)),
    ("MH_NGP", "MH", re.compile(r"\b(nagpur)\b", re.I)),
    ("KA_BLR", "KA", re.compile(r"\b(bengaluru|bangalore|koramangala|indiranagar|whitefield|jayanagar|mg\s*road\s*,?\s*bengaluru|electronic\s*city)\b", re.I)),
    ("KA_MYS", "KA", re.compile(r"\b(mysuru|mysore)\b", re.I)),
    ("DL_DEL", "DL", re.compile(r"\b(new\s*delhi|delhi|noida|dwarka|rohini|saket)\b", re.I)),
    ("TN_CHN", "TN", re.compile(r"\b(chennai|madras|adyar|t\.?\s*nagar)\b", re.I)),
    ("TS_HYD", "TS", re.compile(r"\b(hyderabad|secunderabad|gachibowli|hitech\s*city)\b", re.I)),
    ("GJ_AMD", "GJ", re.compile(r"\b(ahmedabad|gandhinagar)\b", re.I)),
    ("WB_KOL", "WB", re.compile(r"\b(kolkata|calcutta|salt\s*lake)\b", re.I)),
    ("UP_LKO", "UP", re.compile(r"\b(lucknow)\b", re.I)),
    ("RJ_JPR", "RJ", re.compile(r"\b(jaipur)\b", re.I)),
]

_STATE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("MH", re.compile(r"\b(maharashtra)\b", re.I)),
    ("KA", re.compile(r"\b(karnataka)\b", re.I)),
    ("DL", re.compile(r"\b(delhi|nct\s*of\s*delhi)\b", re.I)),
    ("TN", re.compile(r"\b(tamil\s*nadu)\b", re.I)),
    ("TS", re.compile(r"\b(telangana)\b", re.I)),
    ("GJ", re.compile(r"\b(gujarat)\b", re.I)),
    ("WB", re.compile(r"\b(west\s*bengal)\b", re.I)),
    ("UP", re.compile(r"\b(uttar\s*pradesh)\b", re.I)),
    ("RJ", re.compile(r"\b(rajasthan)\b", re.I)),
    ("KL", re.compile(r"\b(kerala)\b", re.I)),
    ("AP", re.compile(r"\b(andhra\s*pradesh)\b", re.I)),
]

_NATIONAL_SCOPES = frozenset({"ALL", "PAN_INDIA", "NATIONAL", "INDIA", "*"})


def resolve_incident_jurisdiction(location_text: str | None) -> dict[str, Any]:
    """Resolve an incident location string into a canonical jurisdiction descriptor.

    Returns ``{"code": str | None, "state_code": str | None, "status": "RESOLVED" | "UNVERIFIED", "raw_location": str | None}``.
    Never invents or defaults to a hardcoded city when the location is unparseable.
    """
    raw = str(location_text or "").strip()
    if not raw:
        return {
            "code": None,
            "state_code": None,
            "status": "UNVERIFIED",
            "raw_location": None,
        }

    for dist_code, state_code, pat in _DISTRICT_PATTERNS:
        if pat.search(raw):
            return {
                "code": dist_code,
                "state_code": state_code,
                "status": "RESOLVED",
                "raw_location": raw,
            }

    for state_code, pat in _STATE_PATTERNS:
        if pat.search(raw):
            return {
                "code": f"{state_code}_STATE",
                "state_code": state_code,
                "status": "RESOLVED",
                "raw_location": raw,
            }

    return {
        "code": None,
        "state_code": None,
        "status": "UNVERIFIED",
        "raw_location": raw,
    }


def is_jurisdiction_eligible(
    incident_jurisdiction: dict[str, Any] | str | None,
    entity_scope: str | None,
) -> tuple[bool, str]:
    """Check whether a department or officer ``jurisdiction_scope`` may handle the incident.

    Returns ``(eligible, reason_code)``.
    - Cross-state or cross-district mismatches (e.g. ``MH_PNQ`` vs ``KA_BLR``) always return ``(False, "JURISDICTION_MISMATCH")``.
    - National scopes (``PAN_INDIA``, ``NATIONAL``, ``ALL``) are eligible for any resolved location.
    - If incident location is unresolved/unverified, returns ``(False, "JURISDICTION_UNVERIFIED")`` unless scope is national.
    """
    norm_entity = str(entity_scope or "").strip().upper()
    if not norm_entity:
        return False, "ENTITY_JURISDICTION_MISSING"
    if norm_entity in _NATIONAL_SCOPES:
        return True, "NATIONAL_SCOPE_MATCH"

    if isinstance(incident_jurisdiction, str):
        inc_code = incident_jurisdiction.strip().upper() or None
        inc_state = inc_code.split("_", 1)[0] if inc_code else None
    elif isinstance(incident_jurisdiction, dict):
        inc_code = str(incident_jurisdiction.get("code") or "").strip().upper() or None
        inc_state = str(incident_jurisdiction.get("state_code") or "").strip().upper() or (
            inc_code.split("_", 1)[0] if inc_code else None
        )
    else:
        inc_code = None
        inc_state = None

    if not inc_code or not inc_state:
        return False, "JURISDICTION_UNVERIFIED"

    if norm_entity == inc_code:
        return True, "EXACT_JURISDICTION_MATCH"

    ent_parts = norm_entity.split("_", 1)
    ent_state = ent_parts[0]
    ent_sub = ent_parts[1] if len(ent_parts) > 1 else ""

    # State-wide department/officer (e.g. MH_STATE / MH_ALL / MH) may cover districts in the same state.
    if ent_state == inc_state and ent_sub in {"", "STATE", "ALL", "*"}:
        return True, "STATE_SCOPE_MATCH"

    return False, "JURISDICTION_MISMATCH"
