"""Focused regression tests for deterministic timeline ordering and pagination.

Covers:
1. Multiple events with different timestamps.
2. Newest-first admin ordering (activity_feed, status_events, recent_audit, decision-trace).
3. Citizen timeline ordering (oldest-first ASC persisted lifecycle events, no fabricated events).
4. Identical timestamps with deterministic tie-breaking by immutable event ID (incl. au-101 vs au-99).
5. Time-zone offsets (+05:30, -04:00) normalized against UTC (Z / +00:00).
6. Missing (None) and invalid ("not-a-timestamp") timestamps explicitly placed at the end with
   timestamp=None and timestamp_status=("MISSING"|"INVALID"), never now().
7. Pagination across identical-timestamp boundaries (both Admin activity_cursor and Citizen cursor).
8. Refresh and live-update ordering (newer event appears at index 0 for Admin, tail for Citizen).
9. Duplicate delivery of the same immutable event ID deduplicated cleanly.
10. Distinct events sharing identical timestamp AND description both remain visible.
11. Resolved cases retain their complete historical timeline.
12. Citizen ownership (404) and cross-department admin access restrictions (404).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.admin_dashboard.authz import AdminScope
from app.admin_dashboard.service import AdminDashboardService, invalidate_dashboard_caches
from app.intake.portal_service import PortalIntakeService
from app.timeline_ordering import (
    deduplicate_by_event_id,
    paginate_citizen_history_asc,
    paginate_sorted_timeline,
    parse_event_timestamp,
    sort_timeline_items,
)

PG_APP_URL = "postgresql+asyncpg://postgres:cipher_local_pg16@127.0.0.1:55432/cipher_local_app"


class _FakeCitizen:
    def __init__(self, citizen_id: str) -> None:
        self.citizen_id = citizen_id


# ---------------------------------------------------------------------------
# Pure unit tests — ordering contract, tz, tie-breaking, missing/invalid, dedup
# ---------------------------------------------------------------------------


def test_parse_event_timestamp_utc_and_offsets() -> None:
    dt_z, st_z = parse_event_timestamp("2026-12-23T12:00:00Z")
    dt_ist, st_ist = parse_event_timestamp("2026-12-23T17:30:00+05:30")
    dt_est, st_est = parse_event_timestamp("2026-12-23T07:00:00-05:00")
    assert st_z == st_ist == st_est == "VALID"
    assert dt_z == dt_ist == dt_est == datetime(2026, 12, 23, 12, 0, 0, tzinfo=timezone.utc)


def test_parse_event_timestamp_missing_and_invalid_never_return_now() -> None:
    dt_none, st_none = parse_event_timestamp(None)
    dt_blank, st_blank = parse_event_timestamp("   ")
    dt_bad, st_bad = parse_event_timestamp("not-a-timestamp")
    assert dt_none is None and st_none == "MISSING"
    assert dt_blank is None and st_blank == "MISSING"
    assert dt_bad is None and st_bad == "INVALID"


def test_sort_timeline_desc_admin_and_asc_citizen_with_numeric_tie_breaking() -> None:
    events = [
        {"id": "au-99", "ts": "2026-12-23T12:00:00Z", "desc": "Same instant"},
        {"id": "au-101", "ts": "2026-12-23T17:30:00+05:30", "desc": "Same instant"},  # identical UTC
        {"id": "au-50", "ts": "2026-12-23T11:00:00Z", "desc": "Earlier"},
        {"id": "au-120", "ts": "2026-12-23T13:00:00Z", "desc": "Latest"},
        {"id": "au-bad", "ts": "garbage-date", "desc": "Malformed"},
        {"id": "au-none", "ts": None, "desc": "Missing"},
    ]

    desc = sort_timeline_items(events, get_timestamp=lambda e: e["ts"], get_id=lambda e: e["id"], order="desc")
    assert [e["id"] for e in desc] == ["au-120", "au-101", "au-99", "au-50", "au-bad", "au-none"]

    asc = sort_timeline_items(events, get_timestamp=lambda e: e["ts"], get_id=lambda e: e["id"], order="asc")
    assert [e["id"] for e in asc] == ["au-50", "au-99", "au-101", "au-120", "au-bad", "au-none"]


def test_duplicate_id_dedup_preserves_distinct_identical_events() -> None:
    events = [
        {"id": "au-1", "ts": "2026-12-23T12:00:00Z", "desc": "Same"},
        {"id": "au-1", "ts": "2026-12-23T12:00:00Z", "desc": "Same (duplicate delivery)"},
        {"id": "au-2", "ts": "2026-12-23T12:00:00Z", "desc": "Same"},
    ]
    deduped = deduplicate_by_event_id(events, get_id=lambda e: e["id"])
    assert [e["id"] for e in deduped] == ["au-1", "au-2"]
    assert deduped[0]["desc"] == "Same (duplicate delivery)"


def test_pagination_across_identical_timestamp_boundaries_zero_skips_or_dups() -> None:
    items = [
        {"id": f"au-{i}", "ts": "2026-12-23T12:00:00Z"}
        for i in range(1, 6)
    ] + [
        {"id": "au-6", "ts": "2026-12-23T13:00:00Z"},
        {"id": "au-0", "ts": "2026-12-23T11:00:00Z"},
    ]

    # Admin DESC keyset pagination
    desc_sorted = sort_timeline_items(items, get_timestamp=lambda e: e["ts"], get_id=lambda e: e["id"], order="desc")
    seen_admin: list[str] = []
    cursor: str | None = None
    for _ in range(10):
        page, cursor, has_more, total = paginate_sorted_timeline(
            desc_sorted,
            get_timestamp=lambda e: parse_event_timestamp(e["ts"]),
            get_id=lambda e: e["id"],
            limit=2,
            cursor=cursor,
            order="desc",
        )
        assert total == 7
        seen_admin.extend(p["id"] for p in page)
        if not has_more:
            break
    assert seen_admin == [e["id"] for e in desc_sorted]
    assert len(seen_admin) == len(set(seen_admin)) == 7

    # Citizen ASC prepend pagination
    asc_sorted = sort_timeline_items(items, get_timestamp=lambda e: e["ts"], get_id=lambda e: e["id"], order="asc")
    combined_citizen: list[str] = []
    c_cursor: str | None = None
    for _ in range(10):
        page, c_cursor, has_more, total = paginate_citizen_history_asc(
            asc_sorted,
            get_timestamp=lambda e: parse_event_timestamp(e["ts"]),
            get_id=lambda e: e["id"],
            limit=2,
            cursor=c_cursor,
        )
        assert total == 7
        combined_citizen = [p["id"] for p in page] + combined_citizen
        if not has_more:
            break
    assert combined_citizen == [e["id"] for e in asc_sorted]
    assert len(combined_citizen) == len(set(combined_citizen)) == 7


# ---------------------------------------------------------------------------
# Integration tests against isolated local PostgreSQL (cipher_local_app)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_pg_admin_citizen_timeline_ordering_pagination_refresh_and_rbac() -> None:
    invalidate_dashboard_caches()
    engine = create_async_engine(PG_APP_URL, pool_size=2, max_overflow=0)
    sf = async_sessionmaker(engine, expire_on_commit=False)

    tag = uuid.uuid4().hex[:8]
    cid = f"conv-tl-{tag}"
    gid = f"CIPHER-TL-{tag.upper()}"
    owner_id = f"lusr-tl-owner-{tag}"
    other_id = f"lusr-tl-other-{tag}"

    admin_fraud = AdminScope(
        subject=f"admin-tl-{tag}",
        email=f"admin-tl-{tag}@cipher.local",
        display_name="Timeline Fraud Admin",
        role="online_fraud_admin",
        allowed_domains=("ONLINE_FRAUD",),
        sensitive_clearance=False,
        can_view_restricted_content=False,
        can_view_cross_domain_aggregates=False,
        can_mutate=True,
        is_read_only=False,
        department_code="DEPT_ONLINE_FRAUD",
        jurisdiction_scope="ALL",
        workspace_slug="online_fraud",
        profile_label="Online Fraud Admin",
        auth_source="local_test",
    )
    admin_cyber = AdminScope(
        subject=f"admin-cy-{tag}",
        email=f"admin-cy-{tag}@cipher.local",
        display_name="Timeline Cyber Admin",
        role="cybercrime_admin",
        allowed_domains=("CYBERCRIME",),
        sensitive_clearance=False,
        can_view_restricted_content=False,
        can_view_cross_domain_aggregates=False,
        can_mutate=True,
        is_read_only=False,
        department_code="DEPT_CYBERCRIME",
        jurisdiction_scope="ALL",
        workspace_slug="cybercrime",
        profile_label="Cybercrime Admin",
        auth_source="local_test",
    )
    admin_svc = AdminDashboardService()
    portal_svc = object.__new__(PortalIntakeService)

    try:
        async with engine.connect() as conn:
            tx = await conn.begin()
            s = AsyncSession(bind=conn, expire_on_commit=False)
            try:
                await s.execute(
                    text(
                        "INSERT INTO public.conversations "
                        "(conversation_id, channel, external_chat_id, external_user_id, preferred_language, "
                        " preferred_language_code, email_verification_status, state, state_version, draft_status, "
                        " voice_response_enabled, created_at, updated_at) "
                        "VALUES (:cid, 'web_portal', :cid, :uid, 'English', 'en', 'verified', 'COMPLETED', "
                        " 1, 'SUBMITTED', false, :ts, :ts)"
                    ),
                    {
                        "cid": cid,
                        "uid": owner_id,
                        "ts": datetime(2026, 12, 23, 10, 0, 0, tzinfo=timezone.utc),
                    },
                )
                await s.execute(
                    text(
                        "INSERT INTO public.grievances "
                        "(grievance_id, conversation_id, draft_id, domain_id, subgroup_id, category, "
                        " description, original_text, normalized_text, location, language, status, "
                        " originating_channel, sensitivity_flag, human_review_required, created_at) "
                        "VALUES (:gid, :cid, :did, 'ONLINE_FRAUD', 'UPI_FRAUD', 'Online Fraud', "
                        " 'Synthetic timeline ordering test grievance', 'Synthetic timeline ordering test grievance', "
                        " 'Synthetic timeline ordering test grievance', 'Bengaluru', 'English', 'resolved', "
                        " 'web_portal', false, false, :ts)"
                    ),
                    {
                        "gid": gid,
                        "cid": cid,
                        "did": f"draft-tl-{tag}",
                        "ts": datetime(2026, 12, 23, 10, 0, 0, tzinfo=timezone.utc),
                    },
                )

                # Insert out-of-order timestamps + identical-timestamp distinct events
                audit_rows = [
                    ("portal_grievance_registered", datetime(2026, 12, 23, 10, 0, 0, tzinfo=timezone.utc), '{"reason": "Registered"}'),
                    ("POLICY_EVALUATION", datetime(2026, 12, 23, 10, 5, 0, tzinfo=timezone.utc), '{"reason": "Policy checked"}'),
                    # Two distinct events at the exact same timestamp with identical reason
                    ("admin_review_acknowledged", datetime(2026, 12, 23, 10, 10, 0, tzinfo=timezone.utc), '{"reason": "Same desc"}'),
                    ("admin_review_acknowledged", datetime(2026, 12, 23, 10, 10, 0, tzinfo=timezone.utc), '{"reason": "Same desc"}'),
                    # Older timestamp inserted later to prove ordering is by timestamp, NOT insertion order
                    ("grievance_classified", datetime(2026, 12, 23, 10, 2, 0, tzinfo=timezone.utc), '{"reason": "Classified late insert"}'),
                    ("hitl_human_decision_recorded", datetime(2026, 12, 23, 10, 15, 0, tzinfo=timezone.utc), '{"reason": "HITL recorded"}'),
                    ("work_order_created", datetime(2026, 12, 23, 10, 20, 0, tzinfo=timezone.utc), '{"reason": "WO created"}'),
                    ("resolution_proposal_reviewed", datetime(2026, 12, 23, 10, 25, 0, tzinfo=timezone.utc), '{"approval_status": "APPROVED"}'),
                    ("admin_status_updated", datetime(2026, 12, 23, 10, 30, 0, tzinfo=timezone.utc), '{"new_status": "resolved", "reason": "Resolved"}'),
                ]
                for ev_type, ts, djson in audit_rows:
                    await s.execute(
                        text(
                            "INSERT INTO public.audit_events "
                            "(event_type, conversation_id, grievance_id, actor_ref, details_json, created_at) "
                            "VALUES (:et, :cid, :gid, 'admin-tl', :dj, :ts)"
                        ),
                        {"et": ev_type, "cid": cid, "gid": gid, "dj": djson, "ts": ts},
                    )

                # Out-of-order status events
                for frm, to_st, ts, rsn in [
                    ("assigned", "resolved", datetime(2026, 12, 23, 10, 30, 0, tzinfo=timezone.utc), "Final resolution"),
                    ("registered", "assigned", datetime(2026, 12, 23, 10, 12, 0, tzinfo=timezone.utc), "Assigned early ts inserted late"),
                ]:
                    await s.execute(
                        text(
                            "INSERT INTO public.grievance_status_events "
                            "(conversation_id, grievance_id, from_state, to_state, reason, created_at) "
                            "VALUES (:cid, :gid, :frm, :to_st, :rsn, :ts)"
                        ),
                        {"cid": cid, "gid": gid, "frm": frm, "to_st": to_st, "rsn": rsn, "ts": ts},
                    )
                await s.flush()

                # 1. Verify Admin dashboard newest-first & identical-timestamp pagination
                dash = await admin_svc.get_case_dashboard(s, None, admin_fraud, gid, activity_limit=4)
                assert dash.activity_pagination is not None
                assert dash.activity_pagination.has_more is True
                assert [e.to_state for e in dash.detail.status_events] == ["resolved", "assigned"]
                au_ts = [a.created_at for a in dash.detail.recent_audit]
                assert au_ts == sorted(au_ts, reverse=True)
                all_ids: list[str] = [a.id for a in dash.activity_feed]
                all_titles: list[str] = [a.title for a in dash.activity_feed]
                cursor = dash.activity_pagination.next_cursor
                while cursor:
                    nxt = await admin_svc.get_case_dashboard(
                        s, None, admin_fraud, gid, activity_limit=4, activity_cursor=cursor
                    )
                    all_ids.extend(a.id for a in nxt.activity_feed)
                    all_titles.extend(a.title for a in nxt.activity_feed)
                    cursor = nxt.activity_pagination.next_cursor if (nxt.activity_pagination and nxt.activity_pagination.has_more) else None
                assert len(all_ids) == len(set(all_ids))
                assert all_titles.count("Admin Review Acknowledged") == 2

                # Decision trace must also be newest-first
                trace = await admin_svc.get_case_decision_trace(s, admin_fraud, gid)
                assert [e.to_state for e in trace.status_events] == ["resolved", "assigned"]
                assert [a.created_at for a in trace.recent_audit] == sorted([a.created_at for a in trace.recent_audit], reverse=True)

                # Cross-department admin denied (404)
                with pytest.raises(HTTPException) as exc_admin:
                    await admin_svc.get_case_dashboard(s, None, admin_cyber, gid)
                assert exc_admin.value.status_code == 404

                # 2. Verify Citizen events endpoint oldest-first ASC & prepend pagination
                owner_page1 = await portal_svc.get_citizen_grievance_events(
                    s, citizen=_FakeCitizen(owner_id), grievance_id=gid, limit=4  # type: ignore[arg-type]
                )
                assert owner_page1["has_more"] is True
                combined = list(owner_page1["events"])
                c_cursor = owner_page1["next_cursor"]
                while c_cursor:
                    prev = await portal_svc.get_citizen_grievance_events(
                        s, citizen=_FakeCitizen(owner_id), grievance_id=gid, limit=4, cursor=c_cursor  # type: ignore[arg-type]
                    )
                    combined = list(prev["events"]) + combined
                    c_cursor = prev["next_cursor"] if prev["has_more"] else None
                assert len(combined) == len({e["eventId"] for e in combined})
                parsed_ts = [parse_event_timestamp(e["timestamp"])[0] for e in combined]
                assert parsed_ts == sorted(parsed_ts)
                assert combined[0]["title"] == "Grievance Registered"
                assert any("Resolved" in e["title"] or "Status Updated" in e["title"] for e in combined[-2:])
                assert sum(1 for e in combined if e["title"] == "Grievance Acknowledged by Department") == 2

                # Other citizen denied (404)
                with pytest.raises(HTTPException) as exc_cit:
                    await portal_svc.get_citizen_grievance_events(
                        s, citizen=_FakeCitizen(other_id), grievance_id=gid  # type: ignore[arg-type]
                    )
                assert exc_cit.value.status_code == 404

                # 3. Live-update / refresh: insert a newer event, clear cache, verify index 0 (Admin) & tail (Citizen)
                newer_ts = datetime(2026, 12, 23, 10, 45, 0, tzinfo=timezone.utc)
                await s.execute(
                    text(
                        "INSERT INTO public.audit_events "
                        "(event_type, conversation_id, grievance_id, actor_ref, details_json, created_at) "
                        "VALUES ('admin_communication_sent', :cid, :gid, 'admin-tl', '{\"reason\": \"Follow-up\"}', :ts)"
                    ),
                    {"cid": cid, "gid": gid, "ts": newer_ts},
                )
                await s.flush()
                invalidate_dashboard_caches()
                dash_refreshed = await admin_svc.get_case_dashboard(s, None, admin_fraud, gid, activity_limit=5)
                assert dash_refreshed.activity_feed[0].title == "Admin Communication Sent"
                cit_refreshed = await portal_svc.get_citizen_grievance_events(
                    s, citizen=_FakeCitizen(owner_id), grievance_id=gid, limit=50  # type: ignore[arg-type]
                )
                assert cit_refreshed["events"][-1]["title"] == "Official Communication Sent"
            finally:
                await s.close()
                await tx.rollback()
    finally:
        invalidate_dashboard_caches()
        await engine.dispose()


@pytest.mark.asyncio
async def test_existing_resolved_grievance_3d8983_retains_complete_ordered_timeline() -> None:
    """Read-only check against preserved resolved grievance CIPHER-20261223-3D8983."""
    invalidate_dashboard_caches()
    engine = create_async_engine(PG_APP_URL, pool_size=2, max_overflow=0)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    gid = "CIPHER-20261223-3D8983"
    admin_fraud = AdminScope(
        subject="readonly-verify",
        email="readonly-verify@cipher.local",
        display_name="Readonly Fraud Verifier",
        role="online_fraud_admin",
        allowed_domains=("ONLINE_FRAUD",),
        sensitive_clearance=False,
        can_view_restricted_content=False,
        can_view_cross_domain_aggregates=False,
        can_mutate=False,
        is_read_only=True,
        department_code="DEPT_ONLINE_FRAUD",
        jurisdiction_scope="ALL",
        workspace_slug="online_fraud",
        profile_label="Online Fraud Admin",
        auth_source="local_test",
    )
    try:
        async with sf() as s:
            owner_row = (
                await s.execute(
                    text(
                        "SELECT c.external_user_id FROM public.grievances g "
                        "JOIN public.conversations c ON c.conversation_id = g.conversation_id "
                        "WHERE g.grievance_id = :gid"
                    ),
                    {"gid": gid},
                )
            ).first()
            assert owner_row is not None
            owner_id = str(owner_row[0])

            dash = await AdminDashboardService().get_case_dashboard(s, None, admin_fraud, gid)
            # Admin activity_feed newest-first monotonic check
            act_ts = [a.timestamp for a in dash.activity_feed]
            assert all(t is not None for t in act_ts)
            assert act_ts == sorted(act_ts, reverse=True)
            assert len(dash.detail.recent_audit) == 10
            assert dash.detail.status_events[0].to_state == "resolved"

            # Citizen events oldest-first monotonic check
            cit_ev = await object.__new__(PortalIntakeService).get_citizen_grievance_events(
                s, citizen=_FakeCitizen(owner_id), grievance_id=gid, limit=50  # type: ignore[arg-type]
            )
            cit_ts = [parse_event_timestamp(e["timestamp"])[0] for e in cit_ev["events"]]
            assert all(t is not None for t in cit_ts)
            assert cit_ts == sorted(cit_ts)
            assert cit_ev["events"][0]["title"] == "Grievance Registered"
            assert cit_ev["events"][-1]["statusAfter"] == "resolved"
    finally:
        invalidate_dashboard_caches()
        await engine.dispose()
