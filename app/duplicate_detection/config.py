"""Central configuration for CIPHER Duplicate Detection & Incident Grouping Agent.

All numerical thresholds are provisional engineering parameters pending labelled
CIPHER-owned calibration data (never calibrated on external mock datasets).
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class DuplicateDetectionConfig:
    embedding_model: str = "bge-m3"
    embedding_dim: int = 1024
    ollama_base_url: str = "http://127.0.0.1:11434"

    # Candidate retrieval limits
    candidate_top_k: int = 10
    candidate_min_similarity: float = 0.45

    # Provisional semantic thresholds (cosine similarity on normalized bge-m3 vectors)
    text_sim_same_event: float = 0.84
    text_sim_related: float = 0.72
    text_sim_review: float = 0.65

    # Geographic thresholds (meters)
    same_location_m: float = 500.0
    different_location_m: float = 5000.0

    # Category-aware temporal compatibility windows (hours)
    default_time_match_hours: float = 24.0
    default_time_contradict_hours: float = 168.0
    domain_time_match_hours: dict[str, float] = field(
        default_factory=lambda: {
            "CYBERCRIME": 72.0,
            "ONLINE_FRAUD": 48.0,
            "WOMEN_SAFETY": 24.0,
            "CHILD_SAFETY": 24.0,
        }
    )
    domain_time_contradict_hours: dict[str, float] = field(
        default_factory=lambda: {
            "CYBERCRIME": 720.0,
            "ONLINE_FRAUD": 336.0,
            "WOMEN_SAFETY": 168.0,
            "CHILD_SAFETY": 168.0,
        }
    )

    # Domains where city-level proximity alone is treated as weak evidence
    online_domains: frozenset[str] = frozenset({"CYBERCRIME", "ONLINE_FRAUD"})
    sensitive_domains: frozenset[str] = frozenset({"WOMEN_SAFETY", "CHILD_SAFETY"})

    threshold_version: str = "cipher-dup-provisional-v1"

    def time_match_hours_for(self, domain: str | None) -> float:
        key = (domain or "").strip().upper()
        return self.domain_time_match_hours.get(key, self.default_time_match_hours)

    def time_contradict_hours_for(self, domain: str | None) -> float:
        key = (domain or "").strip().upper()
        return self.domain_time_contradict_hours.get(key, self.default_time_contradict_hours)
