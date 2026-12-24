"""Deterministic multi-factor duplicate and incident relationship matcher.

Adapted from CIPHER reference module `cipher_grouping` v3.2 (commit afe40ca)
with CIPHER-specific rules:
- Exact relationship types: DUPLICATE_SUBMISSION, SAME_INCIDENT, RELATED_INCIDENT,
  NEW_INCIDENT, REVIEW_REQUIRED.
- Online domains (CYBERCRIME / ONLINE_FRAUD) treat city-level location as WEAK evidence
  so unrelated same-city UPI fraud complaints are never grouped as SAME_INCIDENT.
- Same-complainant status requires exact verified authenticated identity linkage.
- Semantic similarity alone never merges two grievances.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Optional

from app.duplicate_detection.config import DuplicateDetectionConfig
from app.duplicate_detection.geo import haversine_m

RelationshipType = Literal[
    "DUPLICATE_SUBMISSION",
    "SAME_INCIDENT",
    "RELATED_INCIDENT",
    "NEW_INCIDENT",
    "REVIEW_REQUIRED",
]

_POINT_PRECISION = frozenset({"EXACT", "APPROXIMATE"})


@dataclass(slots=True)
class CandidateRecord:
    grievance_id: str
    text_hash: str
    domain_id: Optional[str]
    subgroup_id: Optional[str]
    submitted_at: datetime
    incident_datetime: Optional[datetime] = None
    incident_time_precision: str = "UNKNOWN"
    landmark: Optional[str] = None
    area: Optional[str] = None
    city: Optional[str] = None
    locality_key: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_precision_m: Optional[float] = None
    verified_complainant_id: Optional[str] = None
    evidence_fingerprints: set[str] = field(default_factory=set)
    sensitive: bool = False
    identity_hiding: bool = False
    root_incident_id: Optional[str] = None


@dataclass(slots=True)
class PairEvaluation:
    candidate_grievance_id: str
    candidate_root_incident_id: Optional[str]
    relationship: RelationshipType
    confidence: float
    signals: dict[str, Any]
    reason_codes: list[str]
    explanation: str


def compare_time(
    a: CandidateRecord,
    b: CandidateRecord,
    cfg: DuplicateDetectionConfig,
) -> tuple[str, Optional[float]]:
    if (
        a.incident_datetime is None
        or b.incident_datetime is None
        or "UNKNOWN" in (a.incident_time_precision, b.incident_time_precision)
    ):
        return "UNKNOWN", None

    diff_h = abs((a.incident_datetime - b.incident_datetime).total_seconds()) / 3600.0
    match_h = cfg.time_match_hours_for(a.domain_id or b.domain_id)
    contradict_h = cfg.time_contradict_hours_for(a.domain_id or b.domain_id)

    if a.incident_time_precision in _POINT_PRECISION and b.incident_time_precision in _POINT_PRECISION:
        if diff_h <= match_h:
            return "MATCH", round(diff_h, 2)
        if diff_h >= contradict_h:
            return "CONTRADICT", round(diff_h, 2)
        return "WEAK", round(diff_h, 2)

    da = a.incident_datetime.date()
    db = b.incident_datetime.astimezone(a.incident_datetime.tzinfo).date() if b.incident_datetime.tzinfo and a.incident_datetime.tzinfo else b.incident_datetime.date()
    day_diff = abs((da - db).days)
    if day_diff >= max(2, int(contradict_h // 24)):
        return "CONTRADICT", round(diff_h, 2)
    return "WEAK", round(diff_h, 2)


def compare_location(
    a: CandidateRecord,
    b: CandidateRecord,
    cfg: DuplicateDetectionConfig,
) -> tuple[str, Optional[float], str]:
    domain = (a.domain_id or b.domain_id or "").upper()
    is_online = domain in cfg.online_domains

    if a.latitude is not None and b.latitude is not None and a.longitude is not None and b.longitude is not None:
        dist = haversine_m(a.latitude, a.longitude, b.latitude, b.longitude)
        slack = (a.location_precision_m or 0.0) + (b.location_precision_m or 0.0)
        if dist - slack <= cfg.same_location_m:
            return ("WEAK" if is_online else "MATCH"), round(dist, 1), "COORDINATES"
        if dist - slack >= cfg.different_location_m:
            return ("WEAK" if is_online else "CONTRADICT"), round(dist, 1), "COORDINATES"
        return "WEAK", round(dist, 1), "COORDINATES"

    if (
        a.landmark
        and b.landmark
        and a.landmark.strip().lower() == b.landmark.strip().lower()
        and (a.city or "").strip().lower() == (b.city or "").strip().lower()
    ):
        return ("WEAK" if is_online else "MATCH"), None, "LANDMARK_TEXT"

    if a.city and b.city and a.city.strip().lower() != b.city.strip().lower():
        return ("UNKNOWN" if is_online else "CONTRADICT"), None, "CITY_TEXT"

    if a.locality_key and b.locality_key and a.locality_key == b.locality_key:
        return "WEAK", None, "LOCALITY_TEXT"

    if a.city and b.city and a.city.strip().lower() == b.city.strip().lower():
        return "WEAK", None, "CITY_ONLY"

    return "UNKNOWN", None, "NONE"


def compare_category(a: CandidateRecord, b: CandidateRecord) -> str:
    if not a.domain_id or not b.domain_id:
        return "UNKNOWN"
    if a.domain_id.upper() != b.domain_id.upper():
        return "DIFFERENT"
    if a.subgroup_id and b.subgroup_id and a.subgroup_id.upper() != b.subgroup_id.upper():
        return "SAME_DOMAIN_DIFF_SUBGROUP"
    return "SAME"


def evaluate_pair(
    new_rec: CandidateRecord,
    cand: CandidateRecord,
    semantic_similarity: float,
    cfg: DuplicateDetectionConfig,
    *,
    prompt_injection_flag: bool = False,
) -> PairEvaluation:
    time_verdict, time_diff_h = compare_time(new_rec, cand, cfg)
    loc_verdict, dist_m, loc_basis = compare_location(new_rec, cand, cfg)
    cat_compat = compare_category(new_rec, cand)
    exact_hash = bool(new_rec.text_hash and new_rec.text_hash == cand.text_hash)
    shared_ev = bool(new_rec.evidence_fingerprints & cand.evidence_fingerprints)
    same_complainant = bool(
        new_rec.verified_complainant_id
        and cand.verified_complainant_id
        and new_rec.verified_complainant_id == cand.verified_complainant_id
        and new_rec.grievance_id != cand.grievance_id
    )

    signals = {
        "semantic_similarity": round(semantic_similarity, 4),
        "exact_text_hash_match": exact_hash,
        "category_compatibility": cat_compat,
        "incident_time_verdict": time_verdict,
        "incident_time_diff_hours": time_diff_h,
        "submitted_at_diff_hours": round(abs((new_rec.submitted_at - cand.submitted_at).total_seconds()) / 3600.0, 2),
        "location_verdict": loc_verdict,
        "distance_m": dist_m,
        "location_basis": loc_basis,
        "shared_evidence": shared_ev,
        "same_verified_complainant": same_complainant,
        "prompt_injection_flag": prompt_injection_flag,
        "threshold_version": cfg.threshold_version,
    }

    reasons: list[str] = []
    if prompt_injection_flag:
        reasons.append("PROMPT_INJECTION_DETECTED_REVIEW")

    # Exact duplicate by same verified complainant
    if exact_hash and same_complainant:
        rel: RelationshipType = "REVIEW_REQUIRED" if (new_rec.sensitive or cand.sensitive or prompt_injection_flag) else "DUPLICATE_SUBMISSION"
        reasons.append("EXACT_TEXT_SAME_VERIFIED_COMPLAINANT")
        return PairEvaluation(
            candidate_grievance_id=cand.grievance_id,
            candidate_root_incident_id=cand.root_incident_id,
            relationship=rel,
            confidence=0.98,
            signals=signals,
            reason_codes=reasons,
            explanation="Exact text hash match from the same verified complainant.",
        )

    # Hard contradictions block same-incident grouping
    contradictions = []
    if time_verdict == "CONTRADICT":
        contradictions.append("TIME")
    if loc_verdict == "CONTRADICT":
        contradictions.append("LOCATION")
    if contradictions:
        if semantic_similarity >= cfg.text_sim_related and cat_compat in ("SAME", "SAME_DOMAIN_DIFF_SUBGROUP"):
            return PairEvaluation(
                candidate_grievance_id=cand.grievance_id,
                candidate_root_incident_id=cand.root_incident_id,
                relationship="RELATED_INCIDENT",
                confidence=round(min(0.69, semantic_similarity * 0.8), 3),
                signals=signals,
                reason_codes=reasons + [f"CONTRADICTION_{c}" for c in contradictions] + ["PATTERN_RELATED_ONLY"],
                explanation=f"Similar pattern in {new_rec.domain_id} but contradicted on {', '.join(contradictions)}.",
            )
        return PairEvaluation(
            candidate_grievance_id=cand.grievance_id,
            candidate_root_incident_id=cand.root_incident_id,
            relationship="NEW_INCIDENT",
            confidence=0.0,
            signals=signals,
            reason_codes=reasons + [f"CONTRADICTION_{c}" for c in contradictions],
            explanation=f"Candidate excluded due to {', '.join(contradictions)} contradiction.",
        )

    if cat_compat == "DIFFERENT":
        if shared_ev and semantic_similarity >= cfg.text_sim_review:
            return PairEvaluation(
                candidate_grievance_id=cand.grievance_id,
                candidate_root_incident_id=cand.root_incident_id,
                relationship="RELATED_INCIDENT",
                confidence=0.65,
                signals=signals,
                reason_codes=reasons + ["CROSS_CATEGORY_SHARED_EVIDENCE"],
                explanation="Different domains share corroborated evidence; linked as advisory RELATED_INCIDENT.",
            )
        return PairEvaluation(
            candidate_grievance_id=cand.grievance_id,
            candidate_root_incident_id=cand.root_incident_id,
            relationship="NEW_INCIDENT",
            confidence=0.0,
            signals=signals,
            reason_codes=reasons + ["CATEGORY_MISMATCH"],
            explanation="Different validated CIPHER domains without shared evidence.",
        )

    text_high = exact_hash or semantic_similarity >= cfg.text_sim_same_event
    strong_corroboration = (time_verdict == "MATCH" and loc_verdict == "MATCH") or (
        shared_ev and time_verdict != "WEAK"
    )

    if text_high and strong_corroboration:
        is_sensitive = (
            new_rec.sensitive
            or cand.sensitive
            or new_rec.identity_hiding
            or cand.identity_hiding
            or (new_rec.domain_id or "").upper() in cfg.sensitive_domains
        )
        if is_sensitive or prompt_injection_flag or cat_compat == "UNKNOWN":
            reasons.append("SENSITIVE_OR_REVIEW_GUARD")
            return PairEvaluation(
                candidate_grievance_id=cand.grievance_id,
                candidate_root_incident_id=cand.root_incident_id,
                relationship="REVIEW_REQUIRED",
                confidence=round(min(0.95, max(semantic_similarity, 0.85)), 3),
                signals=signals,
                reason_codes=reasons,
                explanation="Strong match found but requires human review due to sensitivity, identity-hiding, or unvalidated category.",
            )
        rel = "DUPLICATE_SUBMISSION" if same_complainant else "SAME_INCIDENT"
        reasons.append("SHARED_EVIDENCE" if shared_ev else "TEXT_TIME_LOCATION_MATCH")
        return PairEvaluation(
            candidate_grievance_id=cand.grievance_id,
            candidate_root_incident_id=cand.root_incident_id,
            relationship=rel,
            confidence=round(min(0.96, max(semantic_similarity, 0.85)), 3),
            signals=signals,
            reason_codes=reasons,
            explanation="High semantic similarity corroborated by compatible incident time and location/evidence.",
        )

    # Borderline / sparse metadata / city-only online fraud
    if text_high:
        missing = [
            name
            for name, val in (("TIME", time_verdict), ("LOCATION", loc_verdict))
            if val != "MATCH"
        ]
        # Online complaints in the same city without shared evidence are NOT same-incident
        if (new_rec.domain_id or "").upper() in cfg.online_domains and not shared_ev and loc_verdict in ("WEAK", "UNKNOWN"):
            return PairEvaluation(
                candidate_grievance_id=cand.grievance_id,
                candidate_root_incident_id=cand.root_incident_id,
                relationship="RELATED_INCIDENT",
                confidence=round(min(0.75, semantic_similarity * 0.85), 3),
                signals=signals,
                reason_codes=reasons + ["ONLINE_DOMAIN_CITY_OR_SPARSE_METADATA_ONLY"],
                explanation="Similar online complaint pattern without shared occurrence evidence; kept as RELATED_INCIDENT.",
            )
        return PairEvaluation(
            candidate_grievance_id=cand.grievance_id,
            candidate_root_incident_id=cand.root_incident_id,
            relationship="REVIEW_REQUIRED",
            confidence=round(min(0.78, semantic_similarity * 0.85), 3),
            signals=signals,
            reason_codes=reasons + ["TEXT_SIMILAR_METADATA_INSUFFICIENT"] + [f"{m}_NOT_CONFIRMED" for m in missing],
            explanation="High text similarity without full time/location corroboration; routed to human review.",
        )

    if semantic_similarity >= cfg.text_sim_related and time_verdict in ("MATCH", "WEAK"):
        return PairEvaluation(
            candidate_grievance_id=cand.grievance_id,
            candidate_root_incident_id=cand.root_incident_id,
            relationship="RELATED_INCIDENT",
            confidence=round(min(0.70, semantic_similarity * 0.85), 3),
            signals=signals,
            reason_codes=reasons + ["PATTERN_SIMILARITY_ONLY"],
            explanation="Related pattern without sufficient evidence for same-incident grouping.",
        )

    if semantic_similarity >= cfg.text_sim_review and time_verdict == "MATCH" and loc_verdict == "MATCH":
        return PairEvaluation(
            candidate_grievance_id=cand.grievance_id,
            candidate_root_incident_id=cand.root_incident_id,
            relationship="REVIEW_REQUIRED",
            confidence=round(semantic_similarity * 0.8, 3),
            signals=signals,
            reason_codes=reasons + ["MODERATE_TEXT_STRONG_METADATA"],
            explanation="Moderate semantic similarity with matching time and location; requires human review.",
        )

    return PairEvaluation(
        candidate_grievance_id=cand.grievance_id,
        candidate_root_incident_id=cand.root_incident_id,
        relationship="NEW_INCIDENT",
        confidence=0.0,
        signals=signals,
        reason_codes=reasons + ["BELOW_SAME_EVENT_THRESHOLD"],
        explanation="Insufficient similarity or corroboration to link to candidate.",
    )
