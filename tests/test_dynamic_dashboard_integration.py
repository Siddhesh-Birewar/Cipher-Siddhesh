"""Focused integration tests for the merged CIPHER Dynamic Dashboard, ML v2.1 safeguarding,
evidence fail-closed quarantine, and auth/RBAC enforcement."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.admin_dashboard.authz import AdminScope
from app.classification.four_category import evaluate_universal_safety_net
from app.main import app


def test_ml_v2_1_release_manifest_integrity_and_safeguards() -> None:
    rel_path = Path("ml/artifacts/resolution_prediction/v2_1/t13_release/trusted_release_v2_1_t13.json")
    bundle_path = Path("ml/artifacts/resolution_prediction/v2_1/t12_runtime_bundle/runtime_bundle_v2_1_t12.json")
    assert rel_path.is_file() and bundle_path.is_file()

    rel = json.loads(rel_path.read_text(encoding="utf-8"))
    assert rel["allow_pickle_or_joblib"] is False
    assert rel["operational_predictions_enabled"] is False
    assert rel["operational_status"] == "UNAVAILABLE"
    assert hashlib.sha256(bundle_path.read_bytes()).hexdigest() == rel["bundle_file_sha256"]

    # Confirm ZERO .joblib / .pkl artifacts copied into ml/
    bad_weights = list(Path("ml").rglob("*.joblib")) + list(Path("ml").rglob("*.pkl"))
    assert bad_weights == []


def test_universal_safety_net_child_safety_grooming_regression() -> None:
    res = evaluate_universal_safety_net("An unknown person groomed my 13 year old child online and threatened her.")
    assert "VULNERABLE_VICTIM" in res["universal_harm_tags"]
    assert res["recommended_floor"] == "P1"


def test_admin_scope_strictest_clearance_wins_on_secondary_domains() -> None:
    non_cleared = AdminScope(
        subject="u-1",
        email="ops@cipher.local",
        display_name="Ops Admin",
        role="district_admin",
        allowed_domains=("CYBERCRIME", "ONLINE_FRAUD", "WOMEN_SAFETY", "CHILD_SAFETY"),
        sensitive_clearance=False,
        can_view_restricted_content=False,
        can_view_cross_domain_aggregates=True,
        can_mutate=True,
        is_read_only=False,
        department_code=None,
        jurisdiction_scope=None,
    )
    assert non_cleared.can_access_grievance_row("ONLINE_FRAUD", False, []) is True
    # Secondary restricted domain MUST block non-cleared admin!
    assert non_cleared.can_access_grievance_row("ONLINE_FRAUD", False, ["CHILD_SAFETY"]) is False
    assert non_cleared.can_access_grievance_row("ONLINE_FRAUD", False, ["WOMEN_SAFETY"]) is False


def test_dynamic_dashboard_endpoints_require_authentication() -> None:
    client = TestClient(app, raise_server_exceptions=False)
    for path in (
        "/api/v1/admin/queue",
        "/api/v1/admin/cases/CIPHER-20261223-C877D1/dashboard",
        "/api/v1/admin/cases/CIPHER-20261223-C877D1/summary.pdf",
        "/api/v1/admin/cases/CIPHER-20261223-C877D1/decision-trace",
        "/api/v1/admin/governance/flags",
        "/api/v1/admin/departments",
        "/api/v1/admin/reports/operational",
        "/api/v1/admin/hitl/tasks",
    ):
        resp = client.get(path)
        assert resp.status_code == 401, f"Expected 401 for unauth {path}, got {resp.status_code}"
