"""Regression tests for GAP-05: citizen-safe official resolution endpoint."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.intake.portal_service import PortalIntakeService


def _make_svc_with_results(grievance_item: dict | None, query_rows: list[list[dict]]):
    svc = object.__new__(PortalIntakeService)
    svc.get_citizen_grievance = AsyncMock(
        side_effect=(
            HTTPException(status_code=404, detail="Grievance not found.")
            if grievance_item is None
            else (lambda *a, **kw: grievance_item)
        )
    )
    if grievance_item is not None:
        svc.get_citizen_grievance = AsyncMock(return_value=grievance_item)

    session = AsyncMock()
    results = []
    for rows in query_rows:
        res = MagicMock()
        mapping = MagicMock()
        mapping.first.return_value = rows[0] if rows else None
        mapping.all.return_value = rows
        res.mappings.return_value = mapping
        results.append(res)
    session.execute = AsyncMock(side_effect=results)
    citizen = SimpleNamespace(citizen_id="cit-1", email="cit@example.local")
    return svc, session, citizen


@pytest.mark.asyncio
async def test_unresolved_grievance_without_approved_proposal_returns_none() -> None:
    svc, session, citizen = _make_svc_with_results(
        {"grievance_id": "CIPHER-1", "status": "assigned", "category": "Online Fraud"},
        [[]],  # no APPROVED proposal
    )
    out = await svc.get_citizen_grievance_resolution(session, citizen=citizen, grievance_id="CIPHER-1")
    assert out is None


@pytest.mark.asyncio
async def test_approved_proposal_returns_citizen_safe_resolution_without_internal_fields() -> None:
    now = datetime(2026, 12, 24, 1, 0, tzinfo=timezone.utc)
    svc, session, citizen = _make_svc_with_results(
        {"grievance_id": "CIPHER-2", "status": "resolved", "category": "Online Fraud"},
        [
            [{"proposal_id": "prop-123", "outcome_summary": "Official outcome text (secret=top_secret_val).", "updated_at": now, "created_at": now}],
            [{"work_order_id": "wo-1", "title": "Beneficiary handle flagged", "department_code": "DEPT_ONLINE_FRAUD", "status": "COMPLETED", "updated_at": now}],
        ],
    )
    out = await svc.get_citizen_grievance_resolution(session, citizen=citizen, grievance_id="CIPHER-2")
    assert out is not None
    assert out["caseReference"] == "CIPHER-2"
    dec = out["currentDecision"]
    assert dec["outcomeTitle"] == "Grievance Resolved"
    assert dec["outcomeCode"] == "RESOLVED"
    assert dec["reasoning"] is None
    assert "top_secret_val" not in dec["decisionStatement"]
    assert dec["issuingAuthority"] == "Online Fraud Department"
    assert dec["policyReferences"] == []
    assert len(dec["recordedActions"]) == 1
    assert "assigned_officer_id" not in dec["recordedActions"][0]
    assert "actor_ref" not in dec


@pytest.mark.asyncio
async def test_resolved_via_triage_uses_audit_reason_fallback() -> None:
    now = datetime(2026, 12, 24, 1, 7, tzinfo=timezone.utc)
    svc, session, citizen = _make_svc_with_results(
        {"grievance_id": "CIPHER-3", "status": "resolved", "category": "Online Fraud"},
        [
            [],  # no approved proposal
            [{"event_type": "admin_triage_action", "details_json": {"new_status": "resolved", "reason": "Verified and closed cleanly."}, "created_at": now}],
            [],  # no completed work orders
        ],
    )
    out = await svc.get_citizen_grievance_resolution(session, citizen=citizen, grievance_id="CIPHER-3")
    assert out is not None
    assert out["currentDecision"]["decisionStatement"] == "Verified and closed cleanly."
    assert out["currentDecision"]["issuedAt"] == now.isoformat()


@pytest.mark.asyncio
async def test_cross_citizen_resolution_request_raises_404() -> None:
    svc, session, citizen = _make_svc_with_results(None, [])
    with pytest.raises(HTTPException) as exc:
        await svc.get_citizen_grievance_resolution(session, citizen=citizen, grievance_id="CIPHER-OTHER")
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_pg_resolved_3d8983_queries_cipher_resolution_proposals_without_500() -> None:
    """Real PG16 integration test ensuring BUG-P2-07 stays fixed."""
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    engine = create_async_engine(
        "postgresql+asyncpg://postgres:cipher_local_pg16@127.0.0.1:55432/cipher_local_app",
        pool_size=1,
        max_overflow=0,
    )
    sf = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with sf() as s:
            owner_id = (
                await s.execute(
                    text(
                        "SELECT c.external_user_id FROM public.grievances g "
                        "JOIN public.conversations c ON c.conversation_id = g.conversation_id "
                        "WHERE g.grievance_id = 'CIPHER-20261223-3D8983'"
                    )
                )
            ).scalar()
            assert owner_id is not None
            svc = object.__new__(PortalIntakeService)
            out = await svc.get_citizen_grievance_resolution(
                s,
                citizen=SimpleNamespace(citizen_id=str(owner_id)),  # type: ignore[arg-type]
                grievance_id="CIPHER-20261223-3D8983",
            )
            assert out is not None
            assert out["caseReference"] == "CIPHER-20261223-3D8983"
            dec = out["currentDecision"]
            assert dec["outcomeCode"] == "RESOLVED"
            assert dec["decisionStatement"]
            assert "actor_ref" not in dec
            assert dec["policyReferences"] == []
    finally:
        await engine.dispose()
