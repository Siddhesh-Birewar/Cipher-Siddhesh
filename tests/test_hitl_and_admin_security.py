"""Regression tests for strict Administrator HITL-only authorization boundaries."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.admin_dashboard.authz import AdminScope, require_admin_mutation, require_admin_scope
from app.admin_dashboard.router import router as admin_router


def _fake_admin_scope() -> AdminScope:
    return AdminScope(
        subject="admin-test-1",
        email="admin@example.test",
        display_name="Test Admin",
        role="cybercrime_admin",
        allowed_domains=("CYBERCRIME",),
        sensitive_clearance=False,
        can_view_restricted_content=False,
        can_view_cross_domain_aggregates=False,
        can_mutate=True,
        is_read_only=False,
        department_code=None,
        jurisdiction_scope=None,
        workspace_slug="cybercrime",
        profile_label="Cybercrime Administrator",
    )


def _make_app() -> FastAPI:
    app = FastAPI()
    app.include_router(admin_router)
    app.dependency_overrides[require_admin_scope] = _fake_admin_scope
    app.dependency_overrides[require_admin_mutation] = _fake_admin_scope
    return app


def test_admin_role_denied_all_grievance_and_case_endpoints() -> None:
    client = TestClient(_make_app())

    r_queue = client.get("/api/v1/admin/queue")
    assert r_queue.status_code == 403
    assert r_queue.json()["detail"]["code"] == "ADMIN_HITL_ONLY_ACCESS_DENIED"

    r_case = client.get("/api/v1/admin/cases/GR-TEST-001")
    assert r_case.status_code == 403
    assert r_case.json()["detail"]["code"] == "ADMIN_HITL_ONLY_ACCESS_DENIED"

    r_triage = client.post(
        "/api/v1/admin/cases/GR-TEST-001/triage",
        json={"action": "acknowledge", "note": "test"},
    )
    assert r_triage.status_code == 403
    assert r_triage.json()["detail"]["code"] == "ADMIN_HITL_ONLY_ACCESS_DENIED"


def test_unauthenticated_denied_hitl_and_developer_endpoints() -> None:
    app = FastAPI()
    app.include_router(admin_router)
    client = TestClient(app)
    assert client.get("/api/v1/admin/hitl/tasks").status_code in (401, 403)
    assert client.get("/api/v1/admin/queue").status_code in (401, 403)


def test_admin_hitl_rejects_invalid_decision_value() -> None:
    client = TestClient(_make_app())
    r = client.post(
        "/api/v1/admin/hitl/tasks/exec-test-1/decision",
        json={"decision": "ARBITRARY_FORGED_DECISION", "rationale": "nope"},
    )
    assert r.status_code == 422
