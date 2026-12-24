"""Unit & live Supabase integration tests for CIPHER Phase 6 Predictive Intelligence Agent."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException

from app.admin_dashboard.authz import resolve_admin_scope_from_user
from app.config import get_settings
from app.db.database import create_engine_and_sessionmaker
from app.predictive_intelligence.engines import (
    analyze_department_bottlenecks,
    analyze_recurrence_patterns,
    assess_grievance_priority,
    estimate_resolution_time_baseline,
)
from app.predictive_intelligence.schemas import SlaConfigSpec
from app.predictive_intelligence.service import PredictiveIntelligenceService
from app.predictive_intelligence.sla_engine import evaluate_sla_risk, resolve_effective_sla_config


def _approved_cfg(
    *,
    cfg_id: str = "sla-cyb-01",
    cat: str = "CYBERCRIME",
    sub: str | None = None,
    hours: int = 100,
    pause_allowed: bool = True,
    max_ext: int = 24,
    approval: str = "APPROVED",
) -> SlaConfigSpec:
    return SlaConfigSpec(
        sla_config_id=cfg_id,
        config_version="1.0",
        category_code=cat,
        subcategory_code=sub,
        target_hours=hours,
        at_risk_threshold_pct=0.75,
        imminent_threshold_pct=0.90,
        pause_allowed=pause_allowed,
        max_extension_hours=max_ext,
        approval_status=approval,
        effective_from=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )


def test_sla_precedence_and_risk_states():
    now = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
    primary = _approved_cfg(cfg_id="sla-primary", hours=100)
    sub = _approved_cfg(cfg_id="sla-sub", sub="CYB_PHISH", hours=50)
    pending = _approved_cfg(cfg_id="sla-pend", sub="CYB_HACK", hours=12, approval="PENDING_APPROVAL")

    # Approved subcategory beats primary
    eff = resolve_effective_sla_config(
        [primary, sub, pending],
        category_code="CYBERCRIME",
        subcategory_code="CYB_PHISH",
        as_of=now,
    )
    assert eff is not None and eff.sla_config_id == "sla-sub"

    # Unapproved subcategory falls back to approved primary (not pending)
    eff_pend = resolve_effective_sla_config(
        [primary, sub, pending],
        category_code="CYBERCRIME",
        subcategory_code="CYB_HACK",
        as_of=now,
    )
    assert eff_pend is not None and eff_pend.sla_config_id == "sla-primary"

    # Unconfigured when no approved config exists
    unconf = evaluate_sla_risk(
        category_code="ONLINE_FRAUD",
        subcategory_code=None,
        status="registered",
        started_at=now - timedelta(hours=200),
        now=now,
        configs=[primary],
    )
    assert unconf.risk_state == "SLA_UNCONFIGURED"
    assert unconf.capability_status == "SLA_UNCONFIGURED"
    assert unconf.deadline_at is None

    # ON_TRACK (20h / 100h)
    r_ok = evaluate_sla_risk(
        category_code="CYBERCRIME",
        subcategory_code=None,
        status="in_review",
        started_at=now - timedelta(hours=20),
        now=now,
        configs=[primary],
        assigned_officer="off-1",
    )
    assert r_ok.risk_state == "ON_TRACK"
    assert not r_ok.is_actual_breach
    assert not r_ok.is_predicted_risk

    # AT_RISK (80h / 100h)
    r_risk = evaluate_sla_risk(
        category_code="CYBERCRIME",
        subcategory_code=None,
        status="in_review",
        started_at=now - timedelta(hours=80),
        now=now,
        configs=[primary],
        assigned_officer="off-1",
    )
    assert r_risk.risk_state == "AT_RISK"
    assert r_risk.is_predicted_risk
    assert not r_risk.is_actual_breach

    # BREACH_IMMINENT (92h / 100h)
    r_imm = evaluate_sla_risk(
        category_code="CYBERCRIME",
        subcategory_code=None,
        status="in_review",
        started_at=now - timedelta(hours=92),
        now=now,
        configs=[primary],
        assigned_officer="off-1",
    )
    assert r_imm.risk_state == "BREACH_IMMINENT"
    assert r_imm.is_predicted_risk
    assert not r_imm.is_actual_breach

    # BREACHED (105h / 100h)
    r_br = evaluate_sla_risk(
        category_code="CYBERCRIME",
        subcategory_code=None,
        status="in_review",
        started_at=now - timedelta(hours=105),
        now=now,
        configs=[primary],
        assigned_officer="off-1",
    )
    assert r_br.risk_state == "BREACHED"
    assert r_br.is_actual_breach
    assert not r_br.is_predicted_risk

    # PAUSED with 20h paused time -> active=80h, deadline extended
    r_pause = evaluate_sla_risk(
        category_code="CYBERCRIME",
        subcategory_code=None,
        status="clarification_required",
        started_at=now - timedelta(hours=100),
        now=now,
        configs=[primary],
        is_paused=True,
        paused_hours=20.0,
    )
    assert r_pause.risk_state == "PAUSED"
    assert r_pause.paused_hours == 20.0

    # Approved extension prevents false breach (110h elapsed, 24h extension => 124h target)
    r_ext = evaluate_sla_risk(
        category_code="CYBERCRIME",
        subcategory_code=None,
        status="in_review",
        started_at=now - timedelta(hours=110),
        now=now,
        configs=[primary],
        approved_extension_hours=24.0,
        assigned_officer="off-1",
    )
    assert r_ext.risk_state == "AT_RISK"
    assert not r_ext.is_actual_breach

    # Invalid future timestamp
    r_fut = evaluate_sla_risk(
        category_code="CYBERCRIME",
        subcategory_code=None,
        status="registered",
        started_at=now + timedelta(hours=2),
        now=now,
        configs=[primary],
    )
    assert r_fut.risk_state == "INSUFFICIENT_DATA"


def test_resolution_time_baseline_honesty():
    # Insufficient data (< 30)
    ins = estimate_resolution_time_baseline(
        completed_durations_hours=[10.0, 20.0, 30.0],
        cohort_domain="CYBERCRIME",
    )
    assert ins.capability_status == "INSUFFICIENT_DATA"
    assert ins.median_hours is None

    # Sufficient data (>= 30)
    ok = estimate_resolution_time_baseline(
        completed_durations_hours=[float(i) for i in range(1, 31)],
        cohort_domain="CYBERCRIME",
    )
    assert ok.capability_status == "AVAILABLE"
    assert ok.median_hours == 15.5
    assert ok.p25_hours is not None and ok.p90_hours is not None


def test_recurrence_priority_and_bottleneck_engines():
    # Duplicate submissions do NOT count as recurrence or boost priority
    roots = [
        {"root_incident_id": "ri-1", "primary_domain": "ONLINE_FRAUD", "relationship_type": "SAME_INCIDENT"},
        {"root_incident_id": "ri-2", "primary_domain": "ONLINE_FRAUD", "relationship_type": "SAME_INCIDENT"},
        {"root_incident_id": "ri-ws", "primary_domain": "WOMEN_SAFETY", "relationship_type": "RELATED_INCIDENT"},
    ]
    members = [
        {"root_incident_id": "ri-1", "grievance_id": "g-1", "relationship_type": "SAME_INCIDENT", "active": True},
        {"root_incident_id": "ri-1", "grievance_id": "g-1-dup", "relationship_type": "DUPLICATE_SUBMISSION", "active": True},
        {"root_incident_id": "ri-2", "grievance_id": "g-2", "relationship_type": "SAME_INCIDENT", "active": True},
        {"root_incident_id": "ri-ws", "grievance_id": "g-ws", "relationship_type": "RELATED_INCIDENT", "active": True},
    ]
    rec = analyze_recurrence_patterns(
        root_incidents=roots,
        members=members,
        can_view_restricted=False,
        allowed_domains=("ONLINE_FRAUD",),
    )
    assert rec.capability_status == "AVAILABLE"
    assert len(rec.findings) == 1
    assert rec.findings[0].distinct_root_incidents == 2
    assert rec.findings[0].duplicate_submissions_excluded_from_recurrence == 1
    assert rec.total_root_incidents_observed == 2  # WOMEN_SAFETY excluded

    # Priority ignores duplicate volume when severity/urgency missing
    p_miss = assess_grievance_priority(
        severity=None,
        urgency=None,
        emergency_flag=False,
        sensitive_safeguarding=False,
        distinct_affected_grievances=1,
        duplicate_submissions_ignored=50,
    )
    assert p_miss.recommended_priority == "NOT_ASSESSED"
    assert "DUPLICATE_VOLUME_EXCLUDED" in p_miss.reason_codes

    # Verified critical + immediate -> P1
    p_high = assess_grievance_priority(
        severity="CRITICAL",
        urgency="IMMEDIATE",
        emergency_flag=False,
        sensitive_safeguarding=False,
    )
    assert p_high.recommended_priority == "P1"

    # Bottlenecks return INSUFFICIENT_DATA when depts unconfigured
    bn = analyze_department_bottlenecks(
        dept_configured_subcategories=0,
        dept_unconfigured_subcategories=59,
        active_grievances_by_dept={},
        unassigned_by_dept={},
    )
    assert bn.capability_status == "INSUFFICIENT_DATA"


@pytest.mark.asyncio
async def test_live_supabase_predictive_summary_and_isolation():
    cfg = get_settings()
    engine, sf = create_engine_and_sessionmaker(cfg.database_url)
    svc = PredictiveIntelligenceService()
    admin_scope = resolve_admin_scope_from_user(
        {
            "id": "p6-admin",
            "email": "p6admin@test.local",
            "email_confirmed_at": "2026-01-01T00:00:00Z",
            "app_metadata": {"cipher_role": "admin", "cipher_sensitive_clearance": True},
        }
    )
    cyber_scope = resolve_admin_scope_from_user(
        {
            "id": "p6-cyber",
            "email": "p6cyber@test.local",
            "email_confirmed_at": "2026-01-01T00:00:00Z",
            "app_metadata": {"cipher_role": "supervisor", "cipher_domains": ["CYBERCRIME"]},
        }
    )
    try:
        async with sf() as session:
            summary = await svc.get_summary(session, admin_scope)
            assert summary.total_authorized_grievances >= 1
            assert summary.completed_grievances_count >= 0
            assert summary.resolution_model_status == "INSUFFICIENT_DATA"
            # Conservation invariant holds whether predictive_sla_configs is empty or populated.
            assert sum(summary.sla_risk_counts.values()) == summary.total_authorized_grievances
            assert summary.actual_breached_count == summary.sla_risk_counts.get("BREACHED", 0)
            assert summary.sla_unconfigured_count == summary.sla_risk_counts.get("SLA_UNCONFIGURED", 0)
            assert summary.bottlenecks.capability_status in {"INSUFFICIENT_DATA", "CONFIGURED", "AVAILABLE", "LIMITED"}
            assert 0 <= summary.bottlenecks.department_unconfigured_subcategories <= 59

            # Cybercrime supervisor blocked from querying ONLINE_FRAUD summary
            with pytest.raises(HTTPException) as exc:
                await svc.get_summary(session, cyber_scope, domain="ONLINE_FRAUD")
            assert exc.value.status_code == 403
    finally:
        await engine.dispose()
