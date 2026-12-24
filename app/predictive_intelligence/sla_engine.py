"""Deterministic, timezone-aware SLA Policy Resolution & Proactive Risk Engine.

Key guarantees:
1. Precedence: Approved subcategory config -> Approved primary baseline -> SLA_UNCONFIGURED.
   Never inherits an SLA from a primary policy that lacks an approved config.
2. Never invents SLA hours, deadlines, or breach risk for unconfigured subcategories.
3. Explicitly distinguishes actual BREACHED deadlines from predicted AT_RISK / BREACH_IMMINENT risks.
4. Supports valid pauses, approved extensions, reopened cases, and stage-level deadlines.
5. Thresholds (default 0.75 AT_RISK, 0.90 BREACH_IMMINENT) are documented CIPHER engineering
   parameters — NOT statutory or government-mandated thresholds.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.predictive_intelligence.schemas import (
    RULE_ENGINE_VERSION,
    SlaConfigSpec,
    SlaRiskResult,
)

TERMINAL_STATUSES: frozenset[str] = frozenset({"resolved", "closed"})


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def resolve_effective_sla_config(
    configs: list[SlaConfigSpec],
    *,
    category_code: str | None,
    subcategory_code: str | None,
    stage_name: str = "RESOLUTION",
    as_of: datetime,
) -> SlaConfigSpec | None:
    """Resolve approved effective SLA config using strict precedence rules."""
    if not category_code:
        return None
    as_of_utc = _ensure_utc(as_of)
    assert as_of_utc is not None
    cat_norm = category_code.strip().upper()
    sub_norm = subcategory_code.strip().upper() if subcategory_code else None
    stg_norm = stage_name.strip().upper()

    def _is_effective(cfg: SlaConfigSpec) -> bool:
        if cfg.approval_status.upper() != "APPROVED":
            return False
        if cfg.category_code.upper() != cat_norm:
            return False
        if cfg.stage_name.upper() != stg_norm:
            return False
        eff_from = _ensure_utc(cfg.effective_from)
        eff_to = _ensure_utc(cfg.effective_to)
        if eff_from and as_of_utc < eff_from:
            return False
        if eff_to and as_of_utc > eff_to:
            return False
        return True

    # 1. Approved subcategory-specific config
    if sub_norm:
        sub_matches = [
            c for c in configs if _is_effective(c) and (c.subcategory_code or "").upper() == sub_norm
        ]
        if sub_matches:
            return sorted(sub_matches, key=lambda c: _ensure_utc(c.effective_from) or as_of_utc, reverse=True)[0]

    # 2. Approved primary-domain baseline (subcategory_code IS NULL)
    primary_matches = [
        c for c in configs if _is_effective(c) and not c.subcategory_code
    ]
    if primary_matches:
        return sorted(primary_matches, key=lambda c: _ensure_utc(c.effective_from) or as_of_utc, reverse=True)[0]

    # 3. No approved applicable SLA exists
    return None


def evaluate_sla_risk(
    *,
    category_code: str | None,
    subcategory_code: str | None,
    status: str,
    started_at: datetime | None,
    now: datetime,
    configs: list[SlaConfigSpec],
    stage_name: str = "RESOLUTION",
    is_paused: bool = False,
    paused_hours: float = 0.0,
    approved_extension_hours: float = 0.0,
    is_reopened: bool = False,
    overdue_tasks_count: int = 0,
    has_unresolved_blocker: bool = False,
    assigned_officer: str | None = None,
) -> SlaRiskResult:
    """Compute deterministic SLA deadline and proactive breach-risk assessment."""
    now_utc = _ensure_utc(now) or datetime.now(timezone.utc)
    start_utc = _ensure_utc(started_at)

    if status.strip().lower() in TERMINAL_STATUSES:
        return SlaRiskResult(
            capability_status="NOT_APPLICABLE",
            risk_state="ON_TRACK",
            is_actual_breach=False,
            is_predicted_risk=False,
            stage_name=stage_name,
            reason_codes=["TERMINAL_STATUS"],
            explanation=f"Grievance is in terminal status '{status}'; active SLA clock stopped.",
            evaluated_at=now_utc,
        )

    if start_utc is None:
        return SlaRiskResult(
            capability_status="INSUFFICIENT_DATA",
            risk_state="INSUFFICIENT_DATA",
            stage_name=stage_name,
            reason_codes=["MISSING_START_TIMESTAMP"],
            explanation="Submission or stage-start timestamp is missing; cannot compute SLA deadline.",
            evaluated_at=now_utc,
        )

    if start_utc > now_utc:
        return SlaRiskResult(
            capability_status="INSUFFICIENT_DATA",
            risk_state="INSUFFICIENT_DATA",
            stage_name=stage_name,
            reason_codes=["INVALID_FUTURE_TIMESTAMP"],
            explanation="Submission timestamp is in the future relative to evaluation time.",
            evaluated_at=now_utc,
        )

    cfg = resolve_effective_sla_config(
        configs,
        category_code=category_code,
        subcategory_code=subcategory_code,
        stage_name=stage_name,
        as_of=now_utc,
    )
    if cfg is None:
        return SlaRiskResult(
            capability_status="SLA_UNCONFIGURED",
            risk_state="SLA_UNCONFIGURED",
            stage_name=stage_name,
            reason_codes=["NO_APPROVED_SLA_CONFIG"],
            contributing_features={
                "category_code": category_code,
                "subcategory_code": subcategory_code,
                "stage_name": stage_name,
            },
            explanation=(
                f"No approved SLA configuration exists for domain '{category_code or 'UNCLASSIFIED'}'"
                f"{f' / {subcategory_code}' if subcategory_code else ''} ({stage_name}). "
                "Deadline and risk prediction are intentionally disabled."
            ),
            evaluated_at=now_utc,
        )

    safe_ext = max(0.0, min(float(approved_extension_hours), float(cfg.max_extension_hours)))
    safe_paused = max(0.0, float(paused_hours)) if cfg.pause_allowed else 0.0
    effective_target_hours = float(cfg.target_hours) + safe_ext

    deadline = start_utc + timedelta(hours=effective_target_hours + safe_paused)
    elapsed_hours = round((now_utc - start_utc).total_seconds() / 3600.0, 2)
    active_hours = round(max(0.0, elapsed_hours - safe_paused), 2)
    remaining_hours = round((deadline - now_utc).total_seconds() / 3600.0, 2)
    consumed_pct = round(active_hours / effective_target_hours, 4) if effective_target_hours > 0 else 1.0

    reason_codes: list[str] = []
    if is_reopened:
        reason_codes.append("REOPENED_CASE_RESUMED_CLOCK")
    if safe_ext > 0:
        reason_codes.append("APPROVED_EXTENSION_APPLIED")
    if safe_paused > 0:
        reason_codes.append("VALID_PAUSE_TIME_EXCLUDED")
    if overdue_tasks_count > 0:
        reason_codes.append("OVERDUE_WORKFLOW_TASKS")
    if has_unresolved_blocker:
        reason_codes.append("UNRESOLVED_BLOCKER")
    if not assigned_officer:
        reason_codes.append("UNASSIGNED_RISK_FACTOR")

    features = {
        "target_hours": cfg.target_hours,
        "approved_extension_hours": safe_ext,
        "paused_hours": safe_paused,
        "elapsed_hours": elapsed_hours,
        "active_working_hours": active_hours,
        "remaining_hours": remaining_hours,
        "time_consumed_pct": consumed_pct,
        "at_risk_threshold_pct": cfg.at_risk_threshold_pct,
        "imminent_threshold_pct": cfg.imminent_threshold_pct,
        "overdue_tasks_count": overdue_tasks_count,
        "has_unresolved_blocker": has_unresolved_blocker,
        "assigned_officer_present": bool(assigned_officer),
        "calendar_mode": cfg.calendar_mode,
        "is_reopened": is_reopened,
    }

    if is_paused and cfg.pause_allowed:
        reason_codes.append("SLA_CLOCK_PAUSED")
        return SlaRiskResult(
            capability_status="AVAILABLE",
            risk_state="PAUSED",
            is_actual_breach=False,
            is_predicted_risk=False,
            stage_name=stage_name,
            sla_config_id=cfg.sla_config_id,
            sla_config_version=cfg.config_version,
            target_hours=cfg.target_hours,
            approved_extension_hours=safe_ext,
            elapsed_hours=elapsed_hours,
            active_working_hours=active_hours,
            paused_hours=safe_paused,
            remaining_hours=remaining_hours,
            deadline_at=deadline,
            time_consumed_pct=consumed_pct,
            rule_version=RULE_ENGINE_VERSION,
            reason_codes=reason_codes,
            contributing_features=features,
            explanation=f"SLA clock is validly paused ({safe_paused:.2f}h excluded).",
            evaluated_at=now_utc,
        )

    # Actual breach check (distinct from predicted risk)
    if remaining_hours < 0:
        reason_codes.append("DEADLINE_PASSED")
        return SlaRiskResult(
            capability_status="AVAILABLE",
            risk_state="BREACHED",
            is_actual_breach=True,
            is_predicted_risk=False,
            stage_name=stage_name,
            sla_config_id=cfg.sla_config_id,
            sla_config_version=cfg.config_version,
            target_hours=cfg.target_hours,
            approved_extension_hours=safe_ext,
            elapsed_hours=elapsed_hours,
            active_working_hours=active_hours,
            paused_hours=safe_paused,
            remaining_hours=remaining_hours,
            deadline_at=deadline,
            time_consumed_pct=consumed_pct,
            rule_version=RULE_ENGINE_VERSION,
            reason_codes=reason_codes,
            contributing_features=features,
            explanation=(
                f"Actual SLA breach: {abs(remaining_hours):.2f}h overdue past "
                f"{deadline.isoformat()} (config {cfg.sla_config_id} v{cfg.config_version})."
            ),
            evaluated_at=now_utc,
        )

    # Proactive risk detection (unbreached, approaching deadline or blocked)
    risk_boost = 0.0
    if overdue_tasks_count > 0:
        risk_boost += 0.08
    if has_unresolved_blocker:
        risk_boost += 0.10
    if not assigned_officer and consumed_pct >= 0.40:
        risk_boost += 0.05

    effective_score = consumed_pct + risk_boost

    if effective_score >= cfg.imminent_threshold_pct:
        reason_codes.append("IMMINENT_THRESHOLD_EXCEEDED")
        risk_state = "BREACH_IMMINENT"
        is_pred = True
        explanation = (
            f"Predicted breach imminent: {remaining_hours:.2f}h remaining "
            f"({consumed_pct * 100:.1f}% consumed, effective risk score {effective_score * 100:.1f}% "
            f">= {cfg.imminent_threshold_pct * 100:.0f}% threshold)."
        )
    elif effective_score >= cfg.at_risk_threshold_pct:
        reason_codes.append("AT_RISK_THRESHOLD_EXCEEDED")
        risk_state = "AT_RISK"
        is_pred = True
        explanation = (
            f"Predicted SLA risk: {remaining_hours:.2f}h remaining "
            f"({consumed_pct * 100:.1f}% consumed, effective risk score {effective_score * 100:.1f}% "
            f">= {cfg.at_risk_threshold_pct * 100:.0f}% threshold)."
        )
    else:
        reason_codes.append("WITHIN_SLA_WINDOW")
        risk_state = "ON_TRACK"
        is_pred = False
        explanation = (
            f"Within SLA window: {remaining_hours:.2f}h remaining "
            f"({consumed_pct * 100:.1f}% active time consumed)."
        )

    return SlaRiskResult(
        capability_status="AVAILABLE",
        risk_state=risk_state,  # type: ignore[arg-type]
        is_actual_breach=False,
        is_predicted_risk=is_pred,
        stage_name=stage_name,
        sla_config_id=cfg.sla_config_id,
        sla_config_version=cfg.config_version,
        target_hours=cfg.target_hours,
        approved_extension_hours=safe_ext,
        elapsed_hours=elapsed_hours,
        active_working_hours=active_hours,
        paused_hours=safe_paused,
        remaining_hours=remaining_hours,
        deadline_at=deadline,
        time_consumed_pct=consumed_pct,
        rule_version=RULE_ENGINE_VERSION,
        reason_codes=reason_codes,
        contributing_features=features,
        explanation=explanation,
        evaluated_at=now_utc,
    )
