"""Live integration & RBAC/ABAC tests for the CIPHER Administrator Queue Dashboard API."""

from __future__ import annotations

import pytest
from fastapi import HTTPException
from sqlalchemy import text

from app.admin_dashboard.authz import resolve_admin_scope_from_user
from app.admin_dashboard.schemas import AdminTriageActionRequest
from app.admin_dashboard.service import AdminDashboardService
from app.config import get_settings
from app.db.database import create_engine_and_sessionmaker


def _make_user(
    *,
    sub: str,
    email: str,
    role: str,
    domains: list[str] | None = None,
    clearance: bool | None = None,
    verified: bool = True,
) -> dict:
    app_meta: dict = {"cipher_role": role}
    if domains is not None:
        app_meta["cipher_domains"] = domains
    if clearance is not None:
        app_meta["cipher_sensitive_clearance"] = clearance
    return {
        "id": sub,
        "email": email,
        "email_confirmed_at": "2026-01-01T00:00:00Z" if verified else None,
        "app_metadata": app_meta,
        "user_metadata": {"full_name": f"Test {role}"},
    }


def test_role_and_domain_scope_resolution():
    cyber = resolve_admin_scope_from_user(
        _make_user(sub="u1", email="cyber@cipher.test", role="supervisor", domains=["CYBERCRIME"])
    )
    assert cyber.allowed_domains == ("CYBERCRIME",)
    assert not cyber.sensitive_clearance
    assert cyber.can_access_domain("CYBERCRIME")
    assert not cyber.can_access_domain("ONLINE_FRAUD")
    assert not cyber.can_access_domain("WOMEN_SAFETY")
    assert not cyber.can_access_domain("CHILD_SAFETY")

    fraud = resolve_admin_scope_from_user(
        _make_user(sub="u2", email="fraud@cipher.test", role="supervisor", domains=["ONLINE_FRAUD"])
    )
    assert fraud.allowed_domains == ("ONLINE_FRAUD",)
    assert not fraud.can_access_grievance_row("WOMEN_SAFETY", True)

    ws = resolve_admin_scope_from_user(
        _make_user(
            sub="u3",
            email="ws@cipher.test",
            role="restricted_specialist",
            domains=["WOMEN_SAFETY"],
            clearance=True,
        )
    )
    assert ws.can_access_grievance_row("WOMEN_SAFETY", True)
    assert not ws.can_access_grievance_row("CHILD_SAFETY", True)
    assert not ws.can_access_grievance_row("CYBERCRIME", False)

    cs = resolve_admin_scope_from_user(
        _make_user(
            sub="u4",
            email="cs@cipher.test",
            role="restricted_specialist",
            domains=["CHILD_SAFETY"],
            clearance=True,
        )
    )
    assert cs.can_access_grievance_row("CHILD_SAFETY", True)
    assert not cs.can_access_grievance_row("WOMEN_SAFETY", True)

    auditor = resolve_admin_scope_from_user(
        _make_user(sub="u5", email="aud@cipher.test", role="auditor")
    )
    assert auditor.is_read_only
    assert not auditor.can_mutate

    dist_admin = resolve_admin_scope_from_user(
        _make_user(sub="u6", email="admin@cipher.test", role="admin", clearance=False)
    )
    assert dist_admin.can_view_cross_domain_aggregates
    assert not dist_admin.sensitive_clearance
    assert not dist_admin.can_access_grievance_row("WOMEN_SAFETY", False)

    # Unverified email rejected
    with pytest.raises(HTTPException) as exc:
        resolve_admin_scope_from_user(
            _make_user(sub="u7", email="bad@cipher.test", role="admin", verified=False)
        )
    assert exc.value.status_code == 403

    # Supervisor requesting restricted domain without clearance has it stripped
    stripped = resolve_admin_scope_from_user(
        _make_user(
            sub="u8",
            email="strip@cipher.test",
            role="supervisor",
            domains=["CYBERCRIME", "WOMEN_SAFETY"],
            clearance=False,
        )
    )
    assert stripped.allowed_domains == ("CYBERCRIME",)


@pytest.mark.asyncio
async def test_live_supabase_kpis_queue_and_rbac_isolation():
    cfg = get_settings()
    engine, sf = create_engine_and_sessionmaker(cfg.database_url)
    svc = AdminDashboardService()

    try:
        async with sf() as session:
            # Ground-truth counts directly from live DB
            total_db = (await session.execute(text("SELECT COUNT(*) FROM public.grievances"))).scalar() or 0
            cyber_db = (
                await session.execute(text("SELECT COUNT(*) FROM public.grievances WHERE domain_id='CYBERCRIME'"))
            ).scalar() or 0
            fraud_db = (
                await session.execute(text("SELECT COUNT(*) FROM public.grievances WHERE domain_id='ONLINE_FRAUD'"))
            ).scalar() or 0
            ws_db = (
                await session.execute(text("SELECT COUNT(*) FROM public.grievances WHERE domain_id='WOMEN_SAFETY'"))
            ).scalar() or 0

            # 1. Cybercrime supervisor sees ONLY cybercrime grievances
            cyber_scope = resolve_admin_scope_from_user(
                _make_user(sub="t-cyber", email="c@test.local", role="supervisor", domains=["CYBERCRIME"])
            )
            kpis_cyber = await svc.get_kpis(session, cyber_scope)
            assert kpis_cyber.total_accessible_grievances == cyber_db
            assert kpis_cyber.sla_provenance_status == "UNCONFIGURED"
            assert kpis_cyber.sla_breached == 0
            assert kpis_cyber.sla_at_risk == 0

            q_cyber = await svc.get_queue(session, cyber_scope, page_size=50)
            assert q_cyber.total == cyber_db
            for item in q_cyber.items:
                assert item.primary_domain == "CYBERCRIME"
                assert not item.grievance_id.startswith("CIP-DEMO-")

            # Cross-domain tampering blocked with 403
            with pytest.raises(HTTPException) as exc_403:
                await svc.get_queue(session, cyber_scope, domain="ONLINE_FRAUD")
            assert exc_403.value.status_code == 403

            with pytest.raises(HTTPException) as exc_ws:
                await svc.get_queue(session, cyber_scope, domain="WOMEN_SAFETY")
            assert exc_ws.value.status_code == 403

            # 2. Online fraud supervisor sees ONLY online fraud grievances
            fraud_scope = resolve_admin_scope_from_user(
                _make_user(sub="t-fraud", email="f@test.local", role="supervisor", domains=["ONLINE_FRAUD"])
            )
            q_fraud = await svc.get_queue(session, fraud_scope, page_size=50)
            assert q_fraud.total == fraud_db
            for item in q_fraud.items:
                assert item.primary_domain == "ONLINE_FRAUD"

            # 3. Women Safety specialist with clearance sees ONLY women safety
            ws_scope = resolve_admin_scope_from_user(
                _make_user(
                    sub="t-ws",
                    email="w@test.local",
                    role="restricted_specialist",
                    domains=["WOMEN_SAFETY"],
                    clearance=True,
                )
            )
            q_ws = await svc.get_queue(session, ws_scope, page_size=50)
            assert q_ws.total == ws_db
            if q_ws.items:
                ws_gid = q_ws.items[0].grievance_id
                # Cybercrime admin attempting direct fetch of Women Safety record gets 404 masking
                with pytest.raises(HTTPException) as exc_mask:
                    await svc.get_case_detail(session, cyber_scope, ws_gid)
                assert exc_mask.value.status_code == 404

            # 4. District admin WITH clearance sees all persisted records matching DB count
            admin_scope = resolve_admin_scope_from_user(
                _make_user(sub="t-admin", email="a@test.local", role="admin", clearance=True)
            )
            kpis_all = await svc.get_kpis(session, admin_scope)
            assert kpis_all.total_accessible_grievances == total_db

            analytics = await svc.get_analytics(session, admin_scope)
            assert analytics.total_grievances == total_db
            assert analytics.sla_unconfigured_subcategories == 59

            # Filter options populated from live cipher_category_master (59 subcategories)
            opts = await svc.get_filter_options(session, admin_scope)
            assert len(opts.subcategories) == 59
            assert opts.department_configuration_status == "UNCONFIGURED"
            assert opts.sla_configuration_status == "UNCONFIGURED"

            # Pagination check (no duplicate IDs across pages)
            p1 = await svc.get_queue(session, admin_scope, page=1, page_size=10)
            p2 = await svc.get_queue(session, admin_scope, page=2, page_size=10)
            ids1 = {i.grievance_id for i in p1.items}
            ids2 = {i.grievance_id for i in p2.items}
            assert ids1.isdisjoint(ids2)
    finally:
        await engine.dispose()
