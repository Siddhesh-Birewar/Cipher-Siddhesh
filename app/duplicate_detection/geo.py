"""Geographic helpers and offline gazetteer geocoder.

Adapted from CIPHER reference module `cipher_grouping` v3.2 (commit afe40ca).
Coordinates are never invented when no gazetteer entry matches.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Optional


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r * math.asin(math.sqrt(a))


def slug(value: Optional[str]) -> Optional[str]:
    if not value or not value.strip():
        return None
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or None


def locality_key(area: Optional[str], city: Optional[str]) -> Optional[str]:
    """Require both area and city so broad city-only strings do not cluster physical incidents."""
    a, c = slug(area), slug(city)
    return f"{c}:{a}" if a and c else None


@dataclass(slots=True)
class GeocodeResult:
    latitude: float
    longitude: float
    precision_m: float
    confidence: float
    provider: str


class GazetteerGeocoder:
    """Offline deterministic geocoder over caller-supplied `{name: (lat, lon, precision_m)}`."""

    name = "cipher-gazetteer-geocoder"

    def __init__(self, gazetteer: Optional[dict[str, tuple[float, float, float]]] = None) -> None:
        self._entries = {k.lower(): v for k, v in (gazetteer or {}).items()}

    def geocode(self, query: str) -> Optional[GeocodeResult]:
        if not query or not self._entries:
            return None
        q = query.lower()
        hits = [k for k in self._entries if k in q]
        if not hits:
            return None
        best = max(hits, key=len)
        lat, lon, prec = self._entries[best]
        conf = 0.9 if prec <= 500 else 0.6
        return GeocodeResult(
            latitude=lat,
            longitude=lon,
            precision_m=prec,
            confidence=conf,
            provider=self.name,
        )
