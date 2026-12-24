"""Adapter around the calibrated v2_1 HybridResolutionEngine and NCRB benchmarks.

Strictly separates:
- Research-preview survival/CIF estimates (SYNTHETIC_CALIBRATED_V2, ESTIMATE_NOT_PROMISE)
- Statutory reference milestones from domain_sla_benchmarks.json (NOT active department SLAs)
- Actual elapsed / completed duration computed from live grievance_status_events
- Honest safeguarding exclusions for WOMEN_SAFETY and CHILD_SAFETY
"""

from __future__ import annotations

import json
import math
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

REPO_ROOT = Path(__file__).resolve().parents[2]
BUNDLE_DIR = REPO_ROOT / "ml" / "artifacts" / "resolution_prediction" / "v2_1" / "t12_runtime_bundle"
TRUSTED_RELEASE_PATH = (
    REPO_ROOT / "ml" / "artifacts" / "resolution_prediction" / "v2_1" / "t13_release" / "trusted_release_v2_1_t13.json"
)
BENCHMARKS_PATH = REPO_ROOT / "data-and-lifecycle" / "configs" / "calibration" / "domain_sla_benchmarks.json"

TERMINAL_STATUSES = frozenset({"resolved", "closed"})

_ENGINE_LOCK = threading.Lock()
_ENGINE_INSTANCE: Any = None
_ENGINE_ERROR: str | None = None
_BENCHMARKS_CACHE: dict[str, Any] | None = None
_MANIFEST_VERSION_CACHE: str | None = None


def _get_manifest_model_version() -> str | None:
    global _MANIFEST_VERSION_CACHE
    if _MANIFEST_VERSION_CACHE is not None:
        return _MANIFEST_VERSION_CACHE
    engine, _ = _get_engine()
    if engine is not None and getattr(engine, "bundle_runtime_version", None):
        _MANIFEST_VERSION_CACHE = str(engine.bundle_runtime_version)
        return _MANIFEST_VERSION_CACHE
    manifest_path = BUNDLE_DIR / "t12_runtime_manifest.json"
    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        val = raw.get("runtime_version") or raw.get("bundle_version") or raw.get("model_version")
        if val:
            _MANIFEST_VERSION_CACHE = str(val)
    except Exception:
        pass
    return _MANIFEST_VERSION_CACHE


class HorizonEstimateOut(BaseModel):
    horizon_hours: int
    label: str
    substantive_resolution_prob: float | None = None
    overall_closure_prob: float | None = None
    overall_survival_prob: float | None = None
    cause_specific_survival_prob: float | None = None
    supported: bool = False


class CompetingCausePointOut(BaseModel):
    cause: str
    label: str
    prob_24h: float | None = None
    prob_72h: float | None = None
    prob_168h: float | None = None


class PredictedMilestoneOut(BaseModel):
    key: str
    label: str
    source: Literal["ACTUAL", "MODEL_DERIVED", "STATUTORY_REFERENCE", "SUPPORTED_HORIZON"]
    target_hours: float | None = None
    timestamp_utc: datetime | None = None
    status: Literal["COMPLETED", "CURRENT", "PROJECTED", "EXCEEDED_ESTIMATE", "REFERENCE"]
    note: str | None = None


class UncertaintyIntervalOut(BaseModel):
    interval_label: str
    nominal_coverage: float
    available: bool
    lower_hours: float | None = None
    median_hours: float | None = None
    upper_hours: float | None = None
    calibrator_method: str | None = None
    unavailable_reason: str | None = None


class StatutoryBenchmarkOut(BaseModel):
    domain_key: str
    police_pendency_all_india_pct: float | None = None
    police_pendency_metro_pct: float | None = None
    state_police_pendency_pct: float | None = None
    matched_state: str | None = None
    court_pendency_pct: float | None = None
    recovery_rate_pct: float | None = None
    statutory_references: dict[str, Any] = Field(default_factory=dict)


class ResolutionTimelinePredictionOut(BaseModel):
    availability: Literal[
        "RESEARCH_PREVIEW",
        "COMPLETED_TERMINAL",
        "SAFEGUARDING_RESTRICTED",
        "OUT_OF_SCOPE",
        "ENGINE_UNAVAILABLE",
    ]
    mode: Literal["intake", "checkpoint"]
    model_version: str | None = None
    source_type: str = "SYNTHETIC_CALIBRATED_V2"
    fallback_origin: str | None = None
    stratum_key: str | None = None
    stratum_n_train: int | None = None
    operational_status: str = "UNAVAILABLE"
    operational_reason: str | None = None
    applicability_reasons: list[str] = Field(default_factory=list)
    is_estimate_not_promise: bool = True
    is_terminal: bool = False
    domain_mapping_note: str | None = None
    elapsed_hours: float
    actual_resolution_hours: float | None = None
    resolved_at_utc: datetime | None = None
    max_supported_horizon_hours: float | None = None
    derived_p25_hours: float | None = None
    derived_p50_median_hours: float | None = None
    derived_p75_hours: float | None = None
    derived_quantile_method: str | None = None
    remaining_median_hours: float | None = None
    progress_pct: float | None = None
    horizon_estimates: list[HorizonEstimateOut] = Field(default_factory=list)
    competing_causes: list[CompetingCausePointOut] = Field(default_factory=list)
    uncertainty_intervals: list[UncertaintyIntervalOut] = Field(default_factory=list)
    predicted_milestones: list[PredictedMilestoneOut] = Field(default_factory=list)
    statutory_benchmarks: StatutoryBenchmarkOut | None = None
    disclosures: list[str] = Field(default_factory=list)


class CaseCompletenessItemOut(BaseModel):
    key: str
    label: str
    passed: bool
    status_label: str
    detail: str


class CaseCompletenessOut(BaseModel):
    score_pct: int
    passed_count: int
    total_count: int
    ncrp_readiness_status: Literal["READY_FOR_MANUAL_FILING", "MISSING_REQUIRED_FIELDS", "NOT_APPLICABLE"]
    items: list[CaseCompletenessItemOut] = Field(default_factory=list)


def _get_engine() -> tuple[Any, str | None]:
    global _ENGINE_INSTANCE, _ENGINE_ERROR
    if _ENGINE_INSTANCE is not None or _ENGINE_ERROR is not None:
        return _ENGINE_INSTANCE, _ENGINE_ERROR
    with _ENGINE_LOCK:
        if _ENGINE_INSTANCE is not None or _ENGINE_ERROR is not None:
            return _ENGINE_INSTANCE, _ENGINE_ERROR
        try:
            from ml.resolution_prediction.runtime_engine import HybridResolutionEngine

            _ENGINE_INSTANCE = HybridResolutionEngine.from_bundle_dir(
                BUNDLE_DIR,
                trusted_release_path=TRUSTED_RELEASE_PATH,
            )
        except Exception as exc:
            _ENGINE_ERROR = f"{type(exc).__name__}: {exc}"
    return _ENGINE_INSTANCE, _ENGINE_ERROR


def _get_benchmarks() -> dict[str, Any]:
    global _BENCHMARKS_CACHE
    if _BENCHMARKS_CACHE is not None:
        return _BENCHMARKS_CACHE
    try:
        raw = json.loads(BENCHMARKS_PATH.read_text(encoding="utf-8"))
        _BENCHMARKS_CACHE = raw.get("domains") or {}
    except Exception:
        _BENCHMARKS_CACHE = {}
    return _BENCHMARKS_CACHE


_KNOWN_STATES = (
    "Andhra Pradesh",
    "Arunachal Pradesh",
    "Assam",
    "Bihar",
    "Gujarat",
    "Karnataka",
    "Kerala",
    "Madhya Pradesh",
    "Maharashtra",
    "Tamil Nadu",
    "Uttar Pradesh",
    "A&N Islands",
)

_CITY_TO_STATE = {
    "mumbai": "Maharashtra",
    "pune": "Maharashtra",
    "nagpur": "Maharashtra",
    "thane": "Maharashtra",
    "nashik": "Maharashtra",
    "aurangabad": "Maharashtra",
    "chhatrapati sambhajinagar": "Maharashtra",
    "bengaluru": "Karnataka",
    "bangalore": "Karnataka",
    "mysuru": "Karnataka",
    "mangaluru": "Karnataka",
    "hubballi": "Karnataka",
    "chennai": "Tamil Nadu",
    "coimbatore": "Tamil Nadu",
    "madurai": "Tamil Nadu",
    "lucknow": "Uttar Pradesh",
    "noida": "Uttar Pradesh",
    "ghaziabad": "Uttar Pradesh",
    "kanpur": "Uttar Pradesh",
    "varanasi": "Uttar Pradesh",
    "agra": "Uttar Pradesh",
    "ahmedabad": "Gujarat",
    "surat": "Gujarat",
    "vadodara": "Gujarat",
    "rajkot": "Gujarat",
    "kochi": "Kerala",
    "thiruvananthapuram": "Kerala",
    "kozhikode": "Kerala",
    "patna": "Bihar",
    "guwahati": "Assam",
    "bhopal": "Madhya Pradesh",
    "indore": "Madhya Pradesh",
    "jabalpur": "Madhya Pradesh",
    "gwalior": "Madhya Pradesh",
    "visakhapatnam": "Andhra Pradesh",
    "vijayawada": "Andhra Pradesh",
    "tirupati": "Andhra Pradesh",
    "hyderabad": "Telangana",
    "secunderabad": "Telangana",
    "warangal": "Telangana",
    "delhi": "Delhi",
    "new delhi": "Delhi",
    "kolkata": "West Bengal",
    "howrah": "West Bengal",
    "jaipur": "Rajasthan",
    "jodhpur": "Rajasthan",
    "udaipur": "Rajasthan",
    "chandigarh": "Chandigarh",
    "bhubaneswar": "Odisha",
    "dehradun": "Uttarakhand",
    "ranchi": "Jharkhand",
    "raipur": "Chhattisgarh",
    "shimla": "Himachal Pradesh",
    "panaji": "Goa",
    "srinagar": "Jammu & Kashmir",
}

_METRO_CITIES = (
    "mumbai", "pune", "nagpur", "thane", "bengaluru", "bangalore", "chennai",
    "ahmedabad", "surat", "kochi", "lucknow", "noida", "ghaziabad", "kanpur",
    "indore", "bhopal", "visakhapatnam", "hyderabad", "delhi", "new delhi",
    "kolkata", "jaipur", "chandigarh", "patna", "bhubaneswar", "guwahati",
)


def _resolve_state_from_location(location: str | None) -> tuple[str | None, str]:
    if not location:
        return None, "STATE_UT"
    low = location.lower()
    is_metro = any(city in low for city in _METRO_CITIES)
    for state in _KNOWN_STATES:
        if state.lower() in low:
            return state, "METRO_CITY" if is_metro else "STATE_UT"
    for city, state in _CITY_TO_STATE.items():
        if city in low:
            return state, "METRO_CITY" if is_metro else "STATE_UT"
    return None, "METRO_CITY" if is_metro else "STATE_UT"


def _map_channel(raw_channel: str | None) -> str:
    val = (raw_channel or "").strip().lower()
    if "1930" in val:
        return "HELPLINE_1930"
    if "112" in val:
        return "HELPLINE_112"
    if "station" in val or "desk" in val or "walk" in val:
        return "STATION_DESK"
    return "PORTAL"


def _map_severity(severity: str | None, urgency: str | None, is_emergency: bool) -> str:
    if is_emergency:
        return "CRITICAL"
    for cand in (severity, urgency):
        val = (cand or "").strip().upper()
        if val in {"CRITICAL", "EMERGENCY", "P1"}:
            return "CRITICAL"
        if val in {"HIGH", "URGENT", "P2"}:
            return "HIGH"
        if val in {"MEDIUM", "MODERATE", "NORMAL", "P3"}:
            return "MEDIUM"
        if val in {"LOW", "P4"}:
            return "LOW"
    return "UNKNOWN"


def _map_domain_and_category(
    primary_domain: str | None,
    subcategory_code: str | None,
    category_label: str | None,
) -> tuple[str | None, str | None, str | None, str | None, str | None]:
    """Return (model_domain, model_workspace, model_category, benchmark_key, mapping_note)."""
    dom = (primary_domain or "").strip().upper()
    sub = (subcategory_code or category_label or "").strip().upper()

    if dom == "CYBERCRIME":
        if any(k in sub for k in ("FINANC", "FRAUD", "UPI", "CARD", "BANK", "PHISH", "SCAM", "OTP", "INVEST")):
            cat = "CYBER_FINANCIAL_FRAUD"
        elif any(k in sub for k in ("HARASS", "STALK", "SOCIAL", "DEFAM", "BULLY", "IMPERSON")):
            cat = "CYBER_HARASSMENT_SOCIAL"
        elif any(k in sub for k in ("IDENTIT", "AADHAAR", "PAN", "KY", "ACCOUNT_TAKEOVER")):
            cat = "CYBER_IDENTITY_THEFT"
        elif any(k in sub for k in ("MALWARE", "RANSOM", "DDOS", "HACK", "ATTACK", "INTRUSION", "DATA_BREACH")):
            cat = "CYBER_SECURITY_ATTACKS"
        else:
            cat = "CYBER_OTHER"
        return "CYBERCRIME", "CYBERCRIME_WORKSPACE", cat, "CYBERCRIME", None

    if dom == "ONLINE_FRAUD":
        note = (
            "ONLINE_FRAUD is evaluated using the v2_1 CYBERCRIME / CYBER_FINANCIAL_FRAUD "
            "survival stratum because the calibrated bundle groups financial cyber fraud "
            "under CYBERCRIME."
        )
        return "CYBERCRIME", "CYBERCRIME_WORKSPACE", "CYBER_FINANCIAL_FRAUD", "CYBERCRIME", note

    if dom == "WOMEN_SAFETY":
        if "HARASS" in sub or "ONLINE" in sub:
            cat = "RESTRICTED_WOMEN_HARASSMENT_ONLINE"
        elif "OBSCENE" in sub:
            cat = "RESTRICTED_SEXUALLY_OBSCENE"
        else:
            cat = "RESTRICTED_SEXUALLY_EXPLICIT"
        note = (
            "WOMEN_SAFETY is excluded from automated ML resolution-duration forecasting "
            "under safeguarding policy; statutory reference timelines and NCRB pendency "
            "benchmarks are displayed instead."
        )
        return "WOMEN_SAFETY", "WOMEN_SAFETY", cat, "WOMEN_SAFETY", note

    if dom == "CHILD_SAFETY":
        cat = "RESTRICTED_CSAM" if ("CSAM" in sub or "EXPLOIT" in sub or "TRAFFICK" in sub) else "RESTRICTED_ONLINE_SEXUAL_ABUSE"
        note = (
            "CHILD_SAFETY maps to CHILD_PROTECTION safeguarding scope and is excluded "
            "from automated ML resolution-duration forecasting; statutory POCSO/JJ Act "
            "reference timelines are displayed instead."
        )
        return "CHILD_PROTECTION", "CHILD_PROTECTION", cat, "CHILD_PROTECTION", note

    return None, None, None, None, "Domain is outside the v2_1 calibrated resolution-prediction taxonomy."


def _build_statutory_benchmark(
    benchmark_key: str | None,
    resolved_state: str | None,
    jurisdiction_tier: str,
) -> tuple[StatutoryBenchmarkOut | None, float | None, float | None, str]:
    if not benchmark_key:
        return None, None, None, "MISSING"
    domains = _get_benchmarks()
    cfg = domains.get(benchmark_key)
    if not isinstance(cfg, dict):
        return None, None, None, "MISSING"

    priors = cfg.get("ncrb_priors") or {}
    state_map = priors.get("state_pendency_priors") or {}
    all_india = priors.get("ncrb_police_pendency_pct_all_india")
    metros = priors.get("ncrb_police_pendency_pct_metros")
    court_pct = priors.get("ncrb_court_pendency_pct_all_india") or priors.get("ncrb_court_pendency_pct_metros")
    recovery_pct = priors.get("ncrb_recovery_rate_pct") or priors.get("ncrb_recovery_rate_pct_all_india")

    state_pct = None
    matched_state = None
    if resolved_state and resolved_state in state_map:
        state_pct = float(state_map[resolved_state])
        matched_state = resolved_state

    prior_pol: float | None = None
    basis = "MISSING"
    if state_pct is not None:
        prior_pol = state_pct
        basis = "EXACT_STATE"
    elif jurisdiction_tier == "METRO_CITY" and metros is not None:
        prior_pol = float(metros)
        basis = "TIER_AGGREGATE_FALLBACK"
    elif all_india is not None:
        prior_pol = float(all_india)
        basis = "TIER_AGGREGATE_FALLBACK"
    elif metros is not None:
        prior_pol = float(metros)
        basis = "TIER_AGGREGATE_FALLBACK"

    prior_rec = float(recovery_pct) if recovery_pct is not None else None
    out = StatutoryBenchmarkOut(
        domain_key=benchmark_key,
        police_pendency_all_india_pct=float(all_india) if all_india is not None else None,
        police_pendency_metro_pct=float(metros) if metros is not None else None,
        state_police_pendency_pct=state_pct,
        matched_state=matched_state,
        court_pendency_pct=float(court_pct) if court_pct is not None else None,
        recovery_rate_pct=prior_rec,
        statutory_references=cfg.get("statutory_slas") or {},
    )
    return out, prior_pol, prior_rec, basis


def _interpolate_quantile(points: list[tuple[float, float]], target_prob: float) -> float | None:
    """Estimate hours at target cumulative probability via monotone linear interpolation in log(t)."""
    if not points:
        return None
    pts = sorted((t, p) for t, p in points if t > 0 and p is not None and math.isfinite(p))
    if not pts:
        return None
    # Anchor at (0, 0) using a small positive floor for log safety when target lies below first point
    if target_prob <= pts[0][1]:
        t0, p0 = pts[0]
        if p0 <= 0:
            return None
        return round(t0 * (target_prob / p0), 1)
    for (t1, p1), (t2, p2) in zip(pts, pts[1:]):
        if p1 <= target_prob <= p2:
            if p2 <= p1:
                return round(t1, 1)
            frac = (target_prob - p1) / (p2 - p1)
            log_t = math.log(t1) + frac * (math.log(t2) - math.log(t1))
            return round(math.exp(log_t), 1)
    return None


def _build_milestones(
    *,
    created_at: datetime,
    now_utc: datetime,
    elapsed_hours: float,
    is_terminal: bool,
    resolved_at: datetime | None,
    domain_key: str | None,
    derived_p25: float | None,
    derived_p50: float | None,
    derived_p75: float | None,
    max_supported: float | None,
    statutory_refs: dict[str, Any],
    status_events_count: int,
) -> list[PredictedMilestoneOut]:
    ms: list[PredictedMilestoneOut] = [
        PredictedMilestoneOut(
            key="intake",
            label="Intake & Registration",
            source="ACTUAL",
            target_hours=0.0,
            timestamp_utc=created_at,
            status="COMPLETED",
            note="Recorded in public.grievances",
        )
    ]

    if is_terminal and resolved_at is not None:
        actual_h = max(0.0, (resolved_at - created_at).total_seconds() / 3600.0)
        ms.append(
            PredictedMilestoneOut(
                key="resolved",
                label="Case Resolved / Closed",
                source="ACTUAL",
                target_hours=round(actual_h, 1),
                timestamp_utc=resolved_at,
                status="COMPLETED",
                note=f"Actual elapsed duration: {actual_h:.1f}h ({actual_h / 24.0:.1f}d)",
            )
        )
        return ms

    def _status_for(target_h: float) -> Literal["COMPLETED", "CURRENT", "PROJECTED", "EXCEEDED_ESTIMATE"]:
        if elapsed_hours >= target_h:
            return "EXCEEDED_ESTIMATE"
        return "PROJECTED"

    # Domain statutory reference anchors (explicitly marked STATUTORY_REFERENCE)
    if domain_key == "CYBERCRIME":
        if "golden_hour_freeze_hours" in statutory_refs:
            gh = float(statutory_refs["golden_hour_freeze_hours"])
            ms.append(
                PredictedMilestoneOut(
                    key="golden_hour",
                    label="Golden Hour Freeze Reference (24h)",
                    source="STATUTORY_REFERENCE",
                    target_hours=gh,
                    timestamp_utc=created_at + timedelta(hours=gh),
                    status="COMPLETED" if status_events_count >= 2 and elapsed_hours <= gh else _status_for(gh),
                    note="Reference benchmark from domain_sla_benchmarks.json (not an active dept SLA)",
                )
            )
        if "efir_registration_hours" in statutory_refs:
            ef = float(statutory_refs["efir_registration_hours"])
            ms.append(
                PredictedMilestoneOut(
                    key="efir_ref",
                    label="e-FIR / Preliminary Action Reference (72h)",
                    source="STATUTORY_REFERENCE",
                    target_hours=ef,
                    timestamp_utc=created_at + timedelta(hours=ef),
                    status=_status_for(ef),
                    note="Statutory reference (3 days / RBI zero-liability reporting window)",
                )
            )
    elif domain_key == "WOMEN_SAFETY":
        if "meity_ncii_takedown_hours" in statutory_refs:
            th = float(statutory_refs["meity_ncii_takedown_hours"])
            ms.append(
                PredictedMilestoneOut(
                    key="ncii_takedown",
                    label="MeitY NCII Takedown Reference (24h)",
                    source="STATUTORY_REFERENCE",
                    target_hours=th,
                    timestamp_utc=created_at + timedelta(hours=th),
                    status="REFERENCE",
                    note=str(statutory_refs.get("confidentiality_statute") or "BNS Sec. 72"),
                )
            )
        if "bnss_investigation_target_hours" in statutory_refs:
            inv = float(statutory_refs["bnss_investigation_target_hours"])
            ms.append(
                PredictedMilestoneOut(
                    key="bnss_inv",
                    label="BNSS Investigation Target (60 Days)",
                    source="STATUTORY_REFERENCE",
                    target_hours=inv,
                    timestamp_utc=created_at + timedelta(hours=inv),
                    status="REFERENCE",
                    note="Statutory safeguarding investigation benchmark (1,440h)",
                )
            )
    elif domain_key == "CHILD_PROTECTION":
        if "cwc_production_hours" in statutory_refs:
            cwc = float(statutory_refs["cwc_production_hours"])
            ms.append(
                PredictedMilestoneOut(
                    key="cwc_prod",
                    label="CWC Production Reference (24h)",
                    source="STATUTORY_REFERENCE",
                    target_hours=cwc,
                    timestamp_utc=created_at + timedelta(hours=cwc),
                    status="REFERENCE",
                    note=str(statutory_refs.get("cwc_statute") or "POCSO Sec. 19(6) / JJ Act Sec. 31"),
                )
            )
        if "bnss_investigation_hours" in statutory_refs:
            inv = float(statutory_refs["bnss_investigation_hours"])
            ms.append(
                PredictedMilestoneOut(
                    key="bnss_inv",
                    label="BNSS Investigation Target (60 Days)",
                    source="STATUTORY_REFERENCE",
                    target_hours=inv,
                    timestamp_utc=created_at + timedelta(hours=inv),
                    status="REFERENCE",
                    note=str(statutory_refs.get("bnss_statute") or "BNSS Sec. 193(3)(i)"),
                )
            )

    # Model-derived estimates
    if derived_p25 is not None:
        ms.append(
            PredictedMilestoneOut(
                key="p25",
                label="Early Resolution Window (P25)",
                source="MODEL_DERIVED",
                target_hours=derived_p25,
                timestamp_utc=created_at + timedelta(hours=derived_p25),
                status=_status_for(derived_p25),
                note="25% estimated cumulative closure probability (v2_1 research curve)",
            )
        )
    if derived_p50 is not None:
        ms.append(
            PredictedMilestoneOut(
                key="p50",
                label="Expected Median Resolution (P50)",
                source="MODEL_DERIVED",
                target_hours=derived_p50,
                timestamp_utc=created_at + timedelta(hours=derived_p50),
                status=_status_for(derived_p50),
                note="50% estimated cumulative closure probability — estimate, not SLA promise",
            )
        )
    if derived_p75 is not None:
        ms.append(
            PredictedMilestoneOut(
                key="p75",
                label="Upper Quartile Estimate (P75)",
                source="MODEL_DERIVED",
                target_hours=derived_p75,
                timestamp_utc=created_at + timedelta(hours=derived_p75),
                status=_status_for(derived_p75),
                note="75% estimated cumulative closure probability (v2_1 research curve)",
            )
        )
    if max_supported is not None:
        ms.append(
            PredictedMilestoneOut(
                key="horizon_cap",
                label=f"Model Supported Horizon ({int(max_supported)}h / {int(round(max_supported / 24))}d)",
                source="SUPPORTED_HORIZON",
                target_hours=max_supported,
                timestamp_utc=created_at + timedelta(hours=max_supported),
                status=_status_for(max_supported),
                note="v2_1 Cybercrime survival horizon cap; no extrapolation beyond this point",
            )
        )

    ms.sort(key=lambda m: (m.target_hours if m.target_hours is not None else 9e9, m.key))
    return ms


def evaluate_resolution_timeline(
    *,
    grievance_id: str,
    primary_domain: str | None,
    subcategory_code: str | None,
    category_label: str | None,
    case_status: str,
    created_at: datetime,
    resolved_at: datetime | None,
    originating_channel: str | None,
    location: str | None,
    severity: str | None,
    urgency: str | None,
    is_emergency: bool,
    evidence_count: int,
    status_events_count: int,
    now_utc: datetime | None = None,
) -> ResolutionTimelinePredictionOut:
    now = now_utc or datetime.now(timezone.utc)
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    if resolved_at is not None and resolved_at.tzinfo is None:
        resolved_at = resolved_at.replace(tzinfo=timezone.utc)

    status_low = (case_status or "").strip().lower()
    is_terminal = status_low in TERMINAL_STATUSES
    elapsed_hours = max(0.0, (now - created_at).total_seconds() / 3600.0)
    actual_res_hours = (
        max(0.0, (resolved_at - created_at).total_seconds() / 3600.0)
        if is_terminal and resolved_at is not None
        else None
    )

    mode: Literal["intake", "checkpoint"] = (
        "checkpoint" if (status_events_count >= 2 or elapsed_hours >= 1.0) else "intake"
    )
    resolved_state, jur_tier = _resolve_state_from_location(location)
    model_dom, model_ws, model_cat, bm_key, mapping_note = _map_domain_and_category(
        primary_domain, subcategory_code, category_label
    )
    stat_bm, prior_pol, prior_rec, prior_basis = _build_statutory_benchmark(
        bm_key, resolved_state, jur_tier
    )
    stat_refs = stat_bm.statutory_references if stat_bm else {}

    disclosures: list[str] = [
        "Predictions from v2_1 HybridResolutionEngine are research-preview calibrated estimates (SYNTHETIC_CALIBRATED_V2) and NOT operational SLA promises.",
        "Active department SLA configs are currently unconfigured in public.cipher_departments / predictive_sla_configs.",
    ]
    if mapping_note:
        disclosures.append(mapping_note)

    if is_terminal:
        if actual_res_hours is not None:
            disclosures.append(
                f"Case is in terminal state '{case_status}'; actual resolution elapsed time is {actual_res_hours:.1f} hours ({actual_res_hours / 24.0:.1f} days)."
            )
        else:
            disclosures.append(
                f"Case is in terminal state '{case_status}'; no terminal status_event timestamp was recorded, showing elapsed time since submission."
            )
        return ResolutionTimelinePredictionOut(
            availability="COMPLETED_TERMINAL",
            mode=mode,
            model_version=_get_manifest_model_version(),
            operational_status="NOT_APPLICABLE",
            operational_reason="TERMINAL_CASE_NO_REMAINING_DURATION",
            applicability_reasons=["TERMINAL_CASE_NO_REMAINING_DURATION"],
            is_terminal=True,
            domain_mapping_note=mapping_note,
            elapsed_hours=round(elapsed_hours, 2),
            actual_resolution_hours=round(actual_res_hours, 2) if actual_res_hours is not None else None,
            resolved_at_utc=resolved_at,
            progress_pct=100.0,
            predicted_milestones=_build_milestones(
                created_at=created_at,
                now_utc=now,
                elapsed_hours=elapsed_hours,
                is_terminal=True,
                resolved_at=resolved_at,
                domain_key=bm_key,
                derived_p25=None,
                derived_p50=None,
                derived_p75=None,
                max_supported=None,
                statutory_refs=stat_refs,
                status_events_count=status_events_count,
            ),
            statutory_benchmarks=stat_bm,
            disclosures=disclosures,
        )

    engine, err = _get_engine()
    if engine is None:
        disclosures.append(f"ML runtime bundle unavailable: {err}")
        return ResolutionTimelinePredictionOut(
            availability="ENGINE_UNAVAILABLE",
            mode=mode,
            operational_status="UNAVAILABLE",
            operational_reason=err,
            domain_mapping_note=mapping_note,
            elapsed_hours=round(elapsed_hours, 2),
            predicted_milestones=_build_milestones(
                created_at=created_at,
                now_utc=now,
                elapsed_hours=elapsed_hours,
                is_terminal=False,
                resolved_at=None,
                domain_key=bm_key,
                derived_p25=None,
                derived_p50=None,
                derived_p75=None,
                max_supported=None,
                statutory_refs=stat_refs,
                status_events_count=status_events_count,
            ),
            statutory_benchmarks=stat_bm,
            disclosures=disclosures,
        )

    if model_dom is None:
        return ResolutionTimelinePredictionOut(
            availability="OUT_OF_SCOPE",
            mode=mode,
            model_version=getattr(engine, "bundle_runtime_version", None),
            operational_status="UNAVAILABLE",
            operational_reason="OUT_OF_SCOPE_DOMAIN",
            applicability_reasons=["OUT_OF_SCOPE_DOMAIN"],
            domain_mapping_note=mapping_note,
            elapsed_hours=round(elapsed_hours, 2),
            predicted_milestones=_build_milestones(
                created_at=created_at,
                now_utc=now,
                elapsed_hours=elapsed_hours,
                is_terminal=False,
                resolved_at=None,
                domain_key=None,
                derived_p25=None,
                derived_p50=None,
                derived_p75=None,
                max_supported=None,
                statutory_refs={},
                status_events_count=status_events_count,
            ),
            statutory_benchmarks=None,
            disclosures=disclosures,
        )

    from ml.resolution_prediction.applicability import ApplicabilityInput
    from ml.resolution_prediction.runtime_engine import mint_server_research_authorization

    inp = ApplicabilityInput(
        grievance_id=grievance_id,
        mode=mode,
        domain_id=model_dom,
        workspace_id=model_ws,
        category_id=model_cat,
        sub_cohort_tag="STANDARD",
        severity_tier=_map_severity(severity, urgency, is_emergency),
        jurisdiction_tier=jur_tier,
        resolved_state=resolved_state or "__MISSING__",
        prior_resolution_basis=prior_basis,
        intake_channel=_map_channel(originating_channel),
        has_initial_evidence=evidence_count > 0,
        police_pendency_prior_pct=prior_pol,
        recovery_rate_prior_pct=prior_rec,
        elapsed_at_observation_hours=round(elapsed_hours, 2) if mode == "checkpoint" else None,
        stage_count_at_observation=max(1, status_events_count) if mode == "checkpoint" else None,
        evidence_supplemented_by_t0=evidence_count > 0 if mode == "checkpoint" else None,
        clarifications_requested_by_t0=0 if mode == "checkpoint" else None,
        case_status=status_low or "registered",
        is_terminal=False,
        record_provenance="SYNTHETIC_DEMO",
    )

    try:
        tok = mint_server_research_authorization(
            environment="dev",
            issued_by="cipher_admin_case_dashboard",
            grievance_id=grievance_id,
            ttl_seconds=60,
        )
        res = engine.predict_single(inp, include_research_diagnostics=True, research_authorization=tok)
    except Exception as exc:
        disclosures.append(f"Prediction execution failed: {type(exc).__name__}: {exc}")
        return ResolutionTimelinePredictionOut(
            availability="ENGINE_UNAVAILABLE",
            mode=mode,
            operational_status="UNAVAILABLE",
            operational_reason=str(exc),
            domain_mapping_note=mapping_note,
            elapsed_hours=round(elapsed_hours, 2),
            predicted_milestones=_build_milestones(
                created_at=created_at,
                now_utc=now,
                elapsed_hours=elapsed_hours,
                is_terminal=False,
                resolved_at=None,
                domain_key=bm_key,
                derived_p25=None,
                derived_p50=None,
                derived_p75=None,
                max_supported=None,
                statutory_refs=stat_refs,
                status_events_count=status_events_count,
            ),
            statutory_benchmarks=stat_bm,
            disclosures=disclosures,
        )

    dump = res.model_dump(mode="json")
    op = dump.get("operational_contract") or {}
    app_info = dump.get("applicability") or {}
    reason_codes = [str(r) for r in (app_info.get("reason_codes") or [])]
    rd = dump.get("research_diagnostics")

    # Safeguarding excluded domains (WOMEN_SAFETY / CHILD_PROTECTION)
    if any(r.startswith("SAFEGUARDING_DOMAIN_EXCLUDED") for r in reason_codes) or model_dom in {
        "WOMEN_SAFETY",
        "CHILD_PROTECTION",
    }:
        return ResolutionTimelinePredictionOut(
            availability="SAFEGUARDING_RESTRICTED",
            mode=mode,
            model_version=op.get("model_version"),
            operational_status=str(op.get("availability_status") or "UNAVAILABLE"),
            operational_reason=op.get("unavailable_reason"),
            applicability_reasons=reason_codes,
            domain_mapping_note=mapping_note,
            elapsed_hours=round(elapsed_hours, 2),
            predicted_milestones=_build_milestones(
                created_at=created_at,
                now_utc=now,
                elapsed_hours=elapsed_hours,
                is_terminal=False,
                resolved_at=None,
                domain_key=bm_key,
                derived_p25=None,
                derived_p50=None,
                derived_p75=None,
                max_supported=None,
                statutory_refs=stat_refs,
                status_events_count=status_events_count,
            ),
            statutory_benchmarks=stat_bm,
            disclosures=disclosures,
        )

    # Extract real horizon probabilities & competing-risk CIF curves
    horizons_out: list[HorizonEstimateOut] = []
    causes_out: list[CompetingCausePointOut] = []
    intervals_out: list[UncertaintyIntervalOut] = []
    curve_points: list[tuple[float, float]] = []
    max_supported: float | None = None
    prov_info = (rd or {}).get("provenance") or {}

    if isinstance(rd, dict):
        max_supported = float(rd["max_supported_horizon_hours"]) if rd.get("max_supported_horizon_hours") else None
        cs_surv = rd.get("cause_specific_survival_probs") or {}
        overall_surv = rd.get("competing_risk_overall_survival") or {}
        cif_by_cause = rd.get("competing_risk_cif_by_cause") or {}
        aj_sub = rd.get("empirical_aj_cif_substantive") or {}
        sub_cif = cif_by_cause.get("SUBSTANTIVE_VERIFIED_RESOLUTION") or aj_sub

        for h, label in [(24, "24 Hours (1d)"), (72, "72 Hours (3d)"), (168, "168 Hours (7d)"), (720, "720 Hours (30d)"), (2160, "2160 Hours (90d)")]:
            sk = str(h)
            sp = sub_cif.get(sk)
            osv = overall_surv.get(sk)
            css = cs_surv.get(sk)
            overall_close = (1.0 - float(osv)) if osv is not None else (float(sp) if sp is not None else None)
            supported = (sp is not None) or (osv is not None) or (css is not None)
            if supported and sp is not None:
                curve_points.append((float(h), float(sp)))
            horizons_out.append(
                HorizonEstimateOut(
                    horizon_hours=h,
                    label=label,
                    substantive_resolution_prob=round(float(sp), 4) if sp is not None else None,
                    overall_closure_prob=round(float(overall_close), 4) if overall_close is not None else None,
                    overall_survival_prob=round(float(osv), 4) if osv is not None else None,
                    cause_specific_survival_prob=round(float(css), 4) if css is not None else None,
                    supported=supported,
                )
            )

        cause_labels = {
            "SUBSTANTIVE_VERIFIED_RESOLUTION": "Substantive Resolution",
            "DUPLICATE_CLOSURE": "Duplicate Closure",
            "CITIZEN_WITHDRAWAL": "Citizen Withdrawal",
            "JURISDICTION_TRANSFER": "Jurisdiction Transfer",
        }
        for ckey, clabel in cause_labels.items():
            cmap = cif_by_cause.get(ckey) or {}
            if not cmap and ckey == "SUBSTANTIVE_VERIFIED_RESOLUTION" and aj_sub:
                cmap = aj_sub
            if cmap:
                causes_out.append(
                    CompetingCausePointOut(
                        cause=ckey,
                        label=clabel,
                        prob_24h=round(float(cmap["24"]), 4) if cmap.get("24") is not None else None,
                        prob_72h=round(float(cmap["72"]), 4) if cmap.get("72") is not None else None,
                        prob_168h=round(float(cmap["168"]), 4) if cmap.get("168") is not None else None,
                    )
                )

        ui_map = rd.get("uncertainty_intervals") or {}
        for _, iv in ui_map.items():
            if isinstance(iv, dict):
                intervals_out.append(
                    UncertaintyIntervalOut(
                        interval_label=str(iv.get("interval_label") or ""),
                        nominal_coverage=float(iv.get("nominal_coverage") or 0.0),
                        available=bool(iv.get("available")),
                        lower_hours=round(float(iv["lower_hours"]), 1) if iv.get("lower_hours") is not None else None,
                        median_hours=round(float(iv["median_hours"]), 1) if iv.get("median_hours") is not None else None,
                        upper_hours=round(float(iv["upper_hours"]), 1) if iv.get("upper_hours") is not None else None,
                        calibrator_method=iv.get("calibrator_method"),
                        unavailable_reason=iv.get("unavailable_reason"),
                    )
                )

    derived_p25 = _interpolate_quantile(curve_points, 0.25)
    derived_p50 = _interpolate_quantile(curve_points, 0.50)
    derived_p75 = _interpolate_quantile(curve_points, 0.75)
    derived_method = (
        "log_linear_interpolation_of_v2_1_substantive_cif"
        if any(v is not None for v in (derived_p25, derived_p50, derived_p75))
        else None
    )
    if derived_method:
        disclosures.append(
            "Milestone windows (P25/P50/P75) are log-linearly interpolated from the v2_1 substantive "
            "resolution CIF curve within its supported 168h horizon."
        )
    if max_supported is not None:
        disclosures.append(
            f"Horizons beyond {int(max_supported)}h ({int(round(max_supported / 24))} days) are withheld rather than extrapolated."
        )

    remaining_median = (
        round(max(0.0, derived_p50 - elapsed_hours), 1)
        if derived_p50 is not None
        else None
    )
    progress_pct = (
        round(min(100.0, (elapsed_hours / derived_p50) * 100.0), 1)
        if derived_p50 and derived_p50 > 0
        else None
    )

    return ResolutionTimelinePredictionOut(
        availability="RESEARCH_PREVIEW",
        mode=mode,
        model_version=op.get("model_version"),
        source_type=str(prov_info.get("source_type") or "SYNTHETIC_CALIBRATED_V2"),
        fallback_origin=prov_info.get("fallback_origin"),
        stratum_key=prov_info.get("stratum_key"),
        stratum_n_train=prov_info.get("stratum_n_train"),
        operational_status=str(op.get("availability_status") or "UNAVAILABLE"),
        operational_reason=op.get("unavailable_reason"),
        applicability_reasons=reason_codes,
        is_terminal=False,
        domain_mapping_note=mapping_note,
        elapsed_hours=round(elapsed_hours, 2),
        max_supported_horizon_hours=max_supported,
        derived_p25_hours=derived_p25,
        derived_p50_median_hours=derived_p50,
        derived_p75_hours=derived_p75,
        derived_quantile_method=derived_method,
        remaining_median_hours=remaining_median,
        progress_pct=progress_pct,
        horizon_estimates=horizons_out,
        competing_causes=causes_out,
        uncertainty_intervals=intervals_out,
        predicted_milestones=_build_milestones(
            created_at=created_at,
            now_utc=now,
            elapsed_hours=elapsed_hours,
            is_terminal=False,
            resolved_at=None,
            domain_key=bm_key,
            derived_p25=derived_p25,
            derived_p50=derived_p50,
            derived_p75=derived_p75,
            max_supported=max_supported,
            statutory_refs=stat_refs,
            status_events_count=status_events_count,
        ),
        statutory_benchmarks=stat_bm,
        disclosures=disclosures,
    )


def evaluate_case_completeness(
    *,
    primary_domain: str | None,
    subcategory_code: str | None,
    has_description: bool,
    location: str | None,
    evidence_count: int,
    has_policy_decision: bool,
    has_assigned_owner: bool,
    missing_fields: list[str],
    is_duplicate_checked: bool,
) -> CaseCompletenessOut:
    dom = (primary_domain or "").strip().upper()
    items = [
        CaseCompletenessItemOut(
            key="domain_classification",
            label="Domain & Subcategory Classification",
            passed=bool(dom and dom != "UNCLASSIFIED" and subcategory_code),
            status_label="Complete" if (dom and dom != "UNCLASSIFIED" and subcategory_code) else "Incomplete",
            detail=f"{dom or 'UNCLASSIFIED'} / {subcategory_code or 'Unmapped'}",
        ),
        CaseCompletenessItemOut(
            key="narrative",
            label="Complaint Narrative",
            passed=has_description,
            status_label="Present" if has_description else "Missing",
            detail="Structured narrative stored in grievance record." if has_description else "Citizen narrative missing or masked.",
        ),
        CaseCompletenessItemOut(
            key="location",
            label="Jurisdiction / Location",
            passed=bool(location and location.strip()),
            status_label="Recorded" if (location and location.strip()) else "Missing",
            detail=location.strip() if (location and location.strip()) else "Needed for jurisdiction routing and NCRB state prior.",
        ),
        CaseCompletenessItemOut(
            key="evidence",
            label="Supporting Evidence Attached",
            passed=evidence_count > 0,
            status_label=f"{evidence_count} file(s)" if evidence_count > 0 else "None",
            detail="Metadata verified; malware scan tracked per file." if evidence_count > 0 else "No evidence files uploaded yet.",
        ),
        CaseCompletenessItemOut(
            key="policy_eval",
            label="Policy & OPA Evaluation",
            passed=has_policy_decision,
            status_label="Evaluated" if has_policy_decision else "Pending",
            detail="Recorded in public.policy_decisions." if has_policy_decision else "Awaiting policy enforcement evaluation.",
        ),
        CaseCompletenessItemOut(
            key="duplicate_check",
            label="Duplicate & Root Incident Check",
            passed=is_duplicate_checked,
            status_label="Evaluated" if is_duplicate_checked else "Not Linked",
            detail="Evaluated against active root incidents." if is_duplicate_checked else "No match event or root incident link recorded yet.",
        ),
        CaseCompletenessItemOut(
            key="assigned_owner",
            label="Assigned Administrator / Officer",
            passed=has_assigned_owner,
            status_label="Assigned" if has_assigned_owner else "Unassigned",
            detail="Accountable handler set on grievance." if has_assigned_owner else "Use Assign Admin to route to a domain administrator.",
        ),
    ]
    passed = sum(1 for i in items if i.passed)
    total = len(items)
    score_pct = int(round((passed / total) * 100)) if total else 0

    if dom in {"CYBERCRIME", "ONLINE_FRAUD"}:
        ncrp_ok = bool(has_description and subcategory_code and not missing_fields and location)
        ncrp_status: Literal["READY_FOR_MANUAL_FILING", "MISSING_REQUIRED_FIELDS", "NOT_APPLICABLE"] = (
            "READY_FOR_MANUAL_FILING" if ncrp_ok else "MISSING_REQUIRED_FIELDS"
        )
    else:
        ncrp_status = "NOT_APPLICABLE"

    return CaseCompletenessOut(
        score_pct=score_pct,
        passed_count=passed,
        total_count=total,
        ncrp_readiness_status=ncrp_status,
        items=items,
    )
