"""Regression tests for the assigned -> resolved grievance lifecycle transitions."""

from __future__ import annotations

from app.action_orchestrator.lifecycle import VALID_TRANSITIONS, is_transition_valid


def test_assigned_status_allows_valid_department_transitions() -> None:
    assert "assigned" in VALID_TRANSITIONS
    for target in ("triaged", "in_review", "under_investigation", "clarification_required", "escalated", "resolved"):
        assert is_transition_valid("assigned", target), f"assigned -> {target} must be valid"


def test_registered_and_triaged_can_transition_to_assigned() -> None:
    for src in ("registered", "pending", "triaged"):
        assert is_transition_valid(src, "assigned")


def test_closed_status_still_blocks_direct_resolved_shortcut() -> None:
    assert not is_transition_valid("closed", "resolved")
    assert is_transition_valid("closed", "reopened")
