"""Independently testable Predictive Intelligence sub-engines:
- Resolution-Time Baseline (honestly disabled when completed sample size < 30)
- Recurrence & Pattern Intelligence (distinguishes duplicates from repeated incidents)
- Fair & Explainable Priority Assessment (severity/urgency/affected population, NOT volume)
- Departmental Bottleneck Analysis (returns INSUFFICIENT_DATA when depts are unconfigured)
"""

from __future__ import annotations

import re
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from app.classification.four_category import evaluate_universal_safety_net
from app.governance.security import sanitize_untrusted_text
from app.predictive_intelligence.schemas import (
    MIN_COHORT_COMPLETED_RECORDS,
    MIN_RECURRENCE_INCIDENTS,
    RULE_ENGINE_VERSION,
    BottleneckAnalysisResult,
    BottleneckFinding,
    PriorityAssessmentResult,
    RecurrenceIntelligenceResult,
    RecurrencePatternFinding,
    ResolutionTimeResult,
)

RESTRICTED_DOMAINS: frozenset[str] = frozenset({"WOMEN_SAFETY", "CHILD_SAFETY"})


def estimate_resolution_time_baseline(
    *,
    completed_durations_hours: list[float],
    cohort_domain: str | None,
    cohort_subcategory: str | None = None,
    min_sample_size: int = MIN_COHORT_COMPLETED_RECORDS,
    now: datetime | None = None,
) -> ResolutionTimeResult:
    """Compute honest cohort quantile baseline ONLY when enough valid resolved durations exist."""
    now_utc = now or datetime.now(timezone.utc)
    valid = sorted(d for d in completed_durations_hours if d is not None and d > 0)
    if len(valid) < min_sample_size:
        return ResolutionTimeResult(
            capability_status="INSUFFICIENT_DATA",
            method="cohort_statistical_baseline",
            model_version="disabled-insufficient-data",
            cohort_domain=cohort_domain,
            cohort_subcategory=cohort_subcategory,
            sample_size_completed=len(valid),
            min_required_sample_size=min_sample_size,
            uncertainty_note=(
                f"Only {len(valid)} verified completed grievance duration(s) available; "
                f"minimum {min_sample_size} required before enabling statistical baseline. "
                "Supervised ML model remains disabled."
            ),
            evaluated_at=now_utc,
        )

    def _pct(arr: list[float], q: float) -> float:
        idx = (len(arr) - 1) * q
        lo = int(idx)
        hi = min(lo + 1, len(arr) - 1)
        frac = idx - lo
        return round(arr[lo] + (arr[hi] - arr[lo]) * frac, 2)

    return ResolutionTimeResult(
        capability_status="AVAILABLE",
        method="cohort_statistical_baseline",
        model_version="cipher-res-baseline-v1.0",
        cohort_domain=cohort_domain,
        cohort_subcategory=cohort_subcategory,
        sample_size_completed=len(valid),
        min_required_sample_size=min_sample_size,
        median_hours=round(float(statistics.median(valid)), 2),
        p25_hours=_pct(valid, 0.25),
        p75_hours=_pct(valid, 0.75),
        p90_hours=_pct(valid, 0.90),
        uncertainty_note=(
            f"Historical quantile range (P25–P90) from {len(valid)} verified completed "
            "CIPHER grievances; informational estimate only, not a promised completion date."
        ),
        evaluated_at=now_utc,
    )


def analyze_recurrence_patterns(
    *,
    root_incidents: list[dict[str, Any]],
    members: list[dict[str, Any]],
    can_view_restricted: bool,
    allowed_domains: tuple[str, ...],
    observation_window_days: int = 30,
    min_evidence_threshold: int = MIN_RECURRENCE_INCIDENTS,
    now: datetime | None = None,
) -> RecurrenceIntelligenceResult:
    """Detect recurring patterns across distinct root incidents (never conflating duplicates)."""
    now_utc = now or datetime.now(timezone.utc)
    members_by_root: dict[str, list[dict[str, Any]]] = defaultdict(list)
    dup_count = 0
    for m in members:
        if not m.get("active", True):
            continue
        rid = str(m["root_incident_id"])
        members_by_root[rid].append(m)
        if str(m.get("relationship_type") or "").upper() == "DUPLICATE_SUBMISSION":
            dup_count += 1

    by_domain_rel: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    total_roots = 0
    total_grouped = 0

    for ri in root_incidents:
        dom = str(ri.get("primary_domain") or "").strip().upper()
        if not dom:
            continue
        # Enforce strict domain & restricted-record access
        if dom not in allowed_domains:
            continue
        if dom in RESTRICTED_DOMAINS and not can_view_restricted:
            continue
        total_roots += 1
        rid = str(ri["root_incident_id"])
        m_list = members_by_root.get(rid, [])
        total_grouped += len(m_list)
        rel = str(ri.get("relationship_type") or "RELATED_INCIDENT").upper()
        by_domain_rel[(dom, rel)].append({"ri": ri, "members": m_list})

    findings: list[RecurrencePatternFinding] = []
    for (dom, rel), entries in sorted(by_domain_rel.items()):
        distinct_roots = len(entries)
        if distinct_roots < min_evidence_threshold:
            continue
        linked_gids = [
            str(m["grievance_id"]) for e in entries for m in e["members"]
        ]
        dups_excl = sum(
            1
            for e in entries
            for m in e["members"]
            if str(m.get("relationship_type") or "").upper() == "DUPLICATE_SUBMISSION"
        )
        root_ids = [str(e["ri"]["root_incident_id"]) for e in entries]
        is_restr = dom in RESTRICTED_DOMAINS
        findings.append(
            RecurrencePatternFinding(
                pattern_key=f"{dom}:{rel}",
                domain_id=dom,
                relationship_type=rel,
                distinct_root_incidents=distinct_roots,
                total_linked_grievances=len(linked_gids),
                duplicate_submissions_excluded_from_recurrence=dups_excl,
                observation_window_days=observation_window_days,
                root_incident_ids=root_ids,
                grievance_ids_masked=[] if is_restr else linked_gids[:20],
                is_restricted_masked=is_restr,
                uncertainty_note=(
                    "Statistical co-occurrence across distinct root incidents; "
                    "does not establish causal responsibility or intent."
                ),
                explanation=(
                    f"{distinct_roots} distinct {rel} root incidents observed in {dom} "
                    f"({len(linked_gids)} linked grievance(s); {dups_excl} duplicate submission(s) "
                    "excluded from recurrence count)."
                ),
            )
        )

    if total_roots == 0:
        return RecurrenceIntelligenceResult(
            capability_status="INSUFFICIENT_DATA",
            observation_window_days=observation_window_days,
            min_evidence_threshold=min_evidence_threshold,
            total_root_incidents_observed=0,
            total_grouped_grievances=0,
            duplicate_submissions_count=dup_count,
            reason_codes=["NO_ROOT_INCIDENTS_IN_SCOPE"],
            explanation="No active root incidents exist within the authorized domain scope.",
            evaluated_at=now_utc,
        )

    if not findings:
        return RecurrenceIntelligenceResult(
            capability_status="AVAILABLE",
            observation_window_days=observation_window_days,
            min_evidence_threshold=min_evidence_threshold,
            total_root_incidents_observed=total_roots,
            total_grouped_grievances=total_grouped,
            duplicate_submissions_count=dup_count,
            reason_codes=["BELOW_RECURRENCE_THRESHOLD"],
            explanation=(
                f"{total_roots} root incident(s) observed in scope; none meet the minimum "
                f"recurrence evidence threshold ({min_evidence_threshold} distinct root incidents)."
            ),
            evaluated_at=now_utc,
        )

    return RecurrenceIntelligenceResult(
        capability_status="AVAILABLE",
        observation_window_days=observation_window_days,
        min_evidence_threshold=min_evidence_threshold,
        total_root_incidents_observed=total_roots,
        total_grouped_grievances=total_grouped,
        duplicate_submissions_count=dup_count,
        findings=findings,
        reason_codes=["RECURRENCE_PATTERN_DETECTED"],
        explanation=f"Detected {len(findings)} recurring incident pattern(s) above threshold.",
        evaluated_at=now_utc,
    )


def assess_grievance_priority(
    *,
    severity: str | None,
    urgency: str | None,
    emergency_flag: bool,
    sensitive_safeguarding: bool,
    distinct_affected_grievances: int = 1,
    duplicate_submissions_ignored: int = 0,
    affected_population_verified: int | None = None,
    now: datetime | None = None,
) -> PriorityAssessmentResult:
    """Assess fair, explainable priority from verified risk inputs (NEVER raw duplicate volume)."""
    now_utc = now or datetime.now(timezone.utc)
    sev = (severity or "").strip().upper() or None
    urg = (urgency or "").strip().upper() or None
    reasons: list[str] = []

    if duplicate_submissions_ignored > 0:
        reasons.append("DUPLICATE_VOLUME_EXCLUDED")

    if emergency_flag:
        reasons.append("VERIFIED_EMERGENCY_FLAG")
        return PriorityAssessmentResult(
            capability_status="AVAILABLE",
            recommended_priority="P1",
            severity_input=sev,
            urgency_input=urg,
            emergency_flag=True,
            sensitive_safeguarding=sensitive_safeguarding,
            distinct_affected_grievances=max(1, distinct_affected_grievances),
            duplicate_submissions_ignored=duplicate_submissions_ignored,
            affected_population_verified=affected_population_verified,
            human_review_required=True,
            confidence=0.90,
            uncertainty_note="Emergency priority recommendation requires human confirmation.",
            reason_codes=reasons,
            rule_version=RULE_ENGINE_VERSION,
            explanation="P1 recommended due to verified structured emergency flag.",
            evaluated_at=now_utc,
        )

    if sensitive_safeguarding:
        reasons.append("SAFEGUARDING_SENSITIVE_CASE")

    if sev is None and urg is None and affected_population_verified is None:
        reasons.append("MISSING_SEVERITY_AND_URGENCY_INPUTS")
        return PriorityAssessmentResult(
            capability_status="INSUFFICIENT_DATA",
            recommended_priority="NOT_ASSESSED",
            severity_input=None,
            urgency_input=None,
            emergency_flag=False,
            sensitive_safeguarding=sensitive_safeguarding,
            distinct_affected_grievances=max(1, distinct_affected_grievances),
            duplicate_submissions_ignored=duplicate_submissions_ignored,
            affected_population_verified=None,
            human_review_required=True,
            confidence=None,
            uncertainty_note=(
                "Verified severity, urgency, and affected-population fields are absent. "
                "Priority is NOT inferred from complaint count or LLM speculation."
            ),
            reason_codes=reasons,
            rule_version=RULE_ENGINE_VERSION,
            explanation="Priority not assessed because structured severity/urgency inputs are missing.",
            evaluated_at=now_utc,
        )

    score = 0
    if sev in {"CRITICAL", "HIGH"}:
        score += 3 if sev == "CRITICAL" else 2
        reasons.append(f"SEVERITY_{sev}")
    elif sev == "MEDIUM":
        score += 1
        reasons.append("SEVERITY_MEDIUM")

    if urg in {"IMMEDIATE", "HIGH"}:
        score += 2
        reasons.append(f"URGENCY_{urg}")
    elif urg == "MEDIUM":
        score += 1
        reasons.append("URGENCY_MEDIUM")

    if affected_population_verified is not None and affected_population_verified >= 10:
        score += 2
        reasons.append("VERIFIED_MULTI_VICTIM_IMPACT")
    elif affected_population_verified is not None and affected_population_verified >= 2:
        score += 1
        reasons.append("VERIFIED_MULTIPLE_AFFECTED")

    if sensitive_safeguarding:
        score += 1

    if score >= 5:
        lvl = "P1"
    elif score >= 3:
        lvl = "P2"
    elif score >= 1:
        lvl = "P3"
    else:
        lvl = "P4"

    return PriorityAssessmentResult(
        capability_status="AVAILABLE",
        recommended_priority=lvl,  # type: ignore[arg-type]
        severity_input=sev,
        urgency_input=urg,
        emergency_flag=False,
        sensitive_safeguarding=sensitive_safeguarding,
        distinct_affected_grievances=max(1, distinct_affected_grievances),
        duplicate_submissions_ignored=duplicate_submissions_ignored,
        affected_population_verified=affected_population_verified,
        human_review_required=sensitive_safeguarding or lvl in {"P1", "P2"},
        confidence=0.75,
        uncertainty_note=(
            "Rule-based recommendation derived from verified structured fields only; "
            "requires authorized human confirmation before modifying grievance priority."
        ),
        reason_codes=reasons,
        rule_version=RULE_ENGINE_VERSION,
        explanation=f"{lvl} recommended (score={score}) from verified severity/urgency/impact inputs.",
        evaluated_at=now_utc,
    )


_POCSO_OR_MISSING_CHILD_RE = re.compile(
    r"\b(pocso|csam|missing child|missing or endangered|abducted child|kidnapped child|child trafficking|child sexual abuse)\b",
    re.IGNORECASE,
)
_ACUTE_PHYSICAL_THREAT_RE = re.compile(
    r"\b(kill me|attacking me|right now|at my door|bleeding|acid attack|beating me|choking|kidnap|abduct|immediate danger|hurt me now)\b",
    re.IGNORECASE,
)


def compute_hybrid_priority(
    *,
    complaint_text: str = "",
    domain_id: str | None = None,
    subcategory_code: str | None = None,
    severity: str | None = None,
    urgency: str | None = None,
    emergency_flag: bool = False,
    sensitive_safeguarding: bool = False,
    financial_loss_amount: float | int | None = None,
    hours_since_incident: float | None = None,
    affected_population_verified: int | None = None,
    universal_harm_tags: list[str] | None = None,
    safety_flags: list[str] | None = None,
    is_ood: bool | None = None,
    ai_rubric_tags: dict[str, Any] | None = None,
    prompt_injection_flag: bool | None = None,
) -> dict[str, Any]:
    """Compute Hybrid Tiered Priority (Tier 1 Deterministic Lock + Tier 2 Rubric + OOD Floor).

    Prompt-injection attempts suppress raw-text/AI urgency adjectives so adversarial
    citizen text cannot manipulate triage scores.
    """
    raw_text = (complaint_text or "").strip()
    sanitized_text = sanitize_untrusted_text(raw_text)
    injection_detected = bool(
        prompt_injection_flag
        if prompt_injection_flag is not None
        else ("[FILTERED_DIRECTIVE]" in sanitized_text)
    )

    safety_net = evaluate_universal_safety_net(sanitized_text, domain_id)
    effective_ood = bool(safety_net["is_ood"]) if is_ood is None else bool(is_ood)
    merged_harm_tags = list(
        dict.fromkeys([*(safety_net.get("universal_harm_tags") or []), *(universal_harm_tags or [])])
    )
    sflags = {str(f).strip().upper() for f in (safety_flags or []) if str(f).strip()}
    dom = (domain_id or "").strip().upper() or None
    sub = (subcategory_code or "").strip().upper() or None

    reasons: list[str] = []
    if injection_detected:
        reasons.append("PROMPT_INJECTION_NEUTRALIZED")

    # ---- Tier 1: Deterministic Non-Downgradable Lock ----
    has_acute_physical = bool(
        emergency_flag
        or "PHYSICAL_THREAT" in merged_harm_tags
        or "IMMEDIATE_PHYSICAL_DANGER" in sflags
        or "ONGOING_STALKING_OR_SAFETY_RISK" in sflags
        or _ACUTE_PHYSICAL_THREAT_RE.search(sanitized_text)
    )
    has_pocso_or_missing = bool(
        "CSAM_RISK_BLOCK" in sflags
        or _POCSO_OR_MISSING_CHILD_RE.search(sanitized_text)
        or (
            sub is not None
            and any(k in sub for k in ("MISSING", "POCSO", "TRAFFICKING", "SEXUAL_ABUSE"))
            and dom == "CHILD_SAFETY"
        )
    )
    has_golden_window_fraud = bool(
        hours_since_incident is not None
        and hours_since_incident <= 4.0
        and (dom == "ONLINE_FRAUD" or "ACTIVE_FINANCIAL_LOSS" in merged_harm_tags)
    )

    if has_acute_physical or has_pocso_or_missing or has_golden_window_fraud:
        if emergency_flag:
            reasons.append("TIER1_EMERGENCY_FLAG")
        if has_acute_physical:
            reasons.append("TIER1_ACUTE_PHYSICAL_THREAT")
        if has_pocso_or_missing:
            reasons.append("TIER1_CHILD_POCSO_OR_MISSING")
        if has_golden_window_fraud:
            reasons.append("TIER1_FRAUD_GOLDEN_WINDOW_4H")
        if effective_ood:
            reasons.append("OUT_OF_DISTRIBUTION")
            reasons.append("NEEDS_HUMAN_TRIAGE")
        return {
            "priority": "P1",
            "priority_score": 100,
            "priority_reasons": list(dict.fromkeys(reasons)),
            "tier_used": "TIER1_OVERRIDE",
            "is_ood": effective_ood,
            "prompt_injection_flag": injection_detected,
        }

    # ---- Tier 2: Weighted Rubric + Bounded AI Tags ----
    score = 0
    sev = (severity or "").strip().upper() or None
    urg = (urgency or "").strip().upper() or None

    if sev == "CRITICAL":
        score += 35
        reasons.append("SEVERITY_CRITICAL")
    elif sev == "HIGH":
        score += 25
        reasons.append("SEVERITY_HIGH")
    elif sev == "MEDIUM":
        score += 15
        reasons.append("SEVERITY_MEDIUM")
    elif sev == "LOW":
        score += 5
        reasons.append("SEVERITY_LOW")

    # Ignore urgency inputs when prompt injection is detected
    if not injection_detected:
        if urg == "IMMEDIATE":
            score += 20
            reasons.append("URGENCY_IMMEDIATE")
        elif urg == "HIGH":
            score += 15
            reasons.append("URGENCY_HIGH")
        elif urg == "MEDIUM":
            score += 8
            reasons.append("URGENCY_MEDIUM")

    is_vulnerable = bool(
        sensitive_safeguarding
        or dom in RESTRICTED_DOMAINS
        or "VULNERABLE_VICTIM" in merged_harm_tags
    )
    if is_vulnerable:
        score += 20
        reasons.append("VULNERABILITY_OR_SAFEGUARDING")

    if "COERCION_EXTORTION" in merged_harm_tags:
        score += 15
        reasons.append("HARM_TAG_COERCION_EXTORTION")
    if "ACTIVE_FINANCIAL_LOSS" in merged_harm_tags:
        score += 12
        reasons.append("HARM_TAG_ACTIVE_FINANCIAL_LOSS")

    if financial_loss_amount is not None:
        try:
            loss_val = float(financial_loss_amount)
        except (TypeError, ValueError):
            loss_val = 0.0
        if loss_val >= 500000:
            score += 20
            reasons.append("FINANCIAL_LOSS_HIGH_TIER")
        elif loss_val >= 100000:
            score += 15
            reasons.append("FINANCIAL_LOSS_ELEVATED_TIER")
        elif loss_val >= 10000:
            score += 10
            reasons.append("FINANCIAL_LOSS_MODERATE_TIER")
        elif loss_val > 0:
            score += 5
            reasons.append("FINANCIAL_LOSS_REPORTED")

    if affected_population_verified is not None:
        if affected_population_verified >= 10:
            score += 15
            reasons.append("VERIFIED_MULTI_VICTIM_IMPACT")
        elif affected_population_verified >= 2:
            score += 8
            reasons.append("VERIFIED_MULTIPLE_AFFECTED")

    # Bounded AI rubric tags (max +15, ignored if prompt injection flagged)
    if ai_rubric_tags and isinstance(ai_rubric_tags, dict) and not injection_detected:
        raw_boost = ai_rubric_tags.get("bounded_score_delta", 0)
        try:
            bounded_delta = max(0, min(15, int(raw_boost)))
        except (TypeError, ValueError):
            bounded_delta = 0
        if bounded_delta > 0:
            score += bounded_delta
            reasons.append(f"TIER2_AI_RUBRIC_TAG(+{bounded_delta})")

    if score == 0:
        score = 15
        reasons.append("BASELINE_TRIAGE_FLOOR")

    score = max(0, min(99, score))
    if score >= 80:
        priority = "P1"
    elif score >= 60:
        priority = "P2"
    elif score >= 35:
        priority = "P3"
    else:
        priority = "P4"

    tier_used = "TIER2_RUBRIC"
    if effective_ood:
        reasons.append("OUT_OF_DISTRIBUTION")
        reasons.append("NEEDS_HUMAN_TRIAGE")
        if priority != "P1":
            if score < 60:
                score = 60
            priority = "P2"
            tier_used = "TIER2_OOD_FLOOR"

    return {
        "priority": priority,
        "priority_score": int(score),
        "priority_reasons": list(dict.fromkeys(reasons)),
        "tier_used": tier_used,
        "is_ood": effective_ood,
        "prompt_injection_flag": injection_detected,
    }


def analyze_department_bottlenecks(
    *,
    dept_configured_subcategories: int,
    dept_unconfigured_subcategories: int,
    active_grievances_by_dept: dict[str, int],
    unassigned_by_dept: dict[str, int],
    now: datetime | None = None,
) -> BottleneckAnalysisResult:
    """Analyze verified departmental bottlenecks — returns INSUFFICIENT_DATA when depts unconfigured."""
    now_utc = now or datetime.now(timezone.utc)
    if dept_configured_subcategories == 0 or not active_grievances_by_dept:
        return BottleneckAnalysisResult(
            capability_status="INSUFFICIENT_DATA",
            department_configured_subcategories=dept_configured_subcategories,
            department_unconfigured_subcategories=dept_unconfigured_subcategories,
            findings=[],
            reason_codes=["DEPARTMENT_MAPPING_UNCONFIGURED"],
            explanation=(
                f"{dept_unconfigured_subcategories} subcategory record(s) have "
                "department_code='UNCONFIGURED' and no verified capacity denominators exist. "
                "Departmental bottleneck detection is honestly unavailable."
            ),
            evaluated_at=now_utc,
        )

    findings = [
        BottleneckFinding(
            scope_key=f"dept:{dept}",
            department_code=dept,
            active_grievances=cnt,
            unassigned_count=unassigned_by_dept.get(dept, 0),
            capacity_denominator=None,
            utilization_pct=None,
            note="Observed active count only; no verified capacity denominator configured.",
        )
        for dept, cnt in sorted(active_grievances_by_dept.items(), key=lambda x: x[1], reverse=True)
    ]
    return BottleneckAnalysisResult(
        capability_status="AVAILABLE",
        department_configured_subcategories=dept_configured_subcategories,
        department_unconfigured_subcategories=dept_unconfigured_subcategories,
        findings=findings,
        reason_codes=["OBSERVED_WORKLOAD_ONLY_NO_CAPACITY"],
        explanation="Observed departmental queue counts reported without fabricated utilization percentages.",
        evaluated_at=now_utc,
    )
