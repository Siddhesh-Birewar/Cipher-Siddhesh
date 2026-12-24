"""Tests for execution-scoped graph mapping, genuine parallel-overlap detection,
privacy redaction, and Central Operations Review authorization boundaries.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.developer_observatory.central_review import CENTRAL_ADMIN_ROLES
from app.developer_observatory.graph_mapper import (
    build_execution_graph_snapshot,
    detect_parallel_overlaps,
    normalize_node_status,
    resolve_graph_node_id,
)


def test_event_to_node_mapping_covers_live_and_langgraph_names() -> None:
    assert resolve_graph_node_id("citizen_intake", "PortalIntakeService", "session_started") == "citizen_intake"
    assert resolve_graph_node_id("multilingual_normalization", "LanguageDetectionService", "language_detection_completed") == "language_processing"
    assert resolve_graph_node_id("classification", "FourCategoryClassifier", "classification_completed") == "classification"
    assert resolve_graph_node_id("llm_extraction", "DualAIProviderRouter", "llm_inference_completed") == "master"
    assert resolve_graph_node_id("master_orchestration", "MASTER", "master_decision_completed") == "master"
    assert resolve_graph_node_id("hitl_review", "ADMIN_HITL", "hitl_human_decision_recorded") == "hitl_gate"
    assert resolve_graph_node_id("case_memory", "MASTER", "case_memory_retrieved") == "case_memory"
    assert resolve_graph_node_id("duplicate_detection", "MASTER", "duplicate_check_completed") == "duplicate_detection"
    assert resolve_graph_node_id("policy", "OPA", "policy_evaluated") == "policy_opa"
    assert resolve_graph_node_id("routing", "MASTER", "department_routed") == "department_routing"
    assert resolve_graph_node_id("assignment", "MASTER", "officer_assigned") == "officer_assignment"
    assert resolve_graph_node_id("notifications", "MASTER", "notification_queued") == "notification_dispatch"


def test_normalize_node_status_distinct_states() -> None:
    assert normalize_node_status("QUEUED") == "PENDING"
    assert normalize_node_status("RUNNING") == "RUNNING"
    assert normalize_node_status("COMPLETED") == "COMPLETED"
    assert normalize_node_status("AWAITING_HUMAN") == "AWAITING_HUMAN"
    assert normalize_node_status("CLARIFICATION_REQUIRED") == "AWAITING_CITIZEN"
    assert normalize_node_status("FAILED") == "FAILED"
    assert normalize_node_status("SKIPPED") == "SKIPPED"
    assert normalize_node_status(None) == "NOT_INVOKED"


def test_detect_parallel_overlaps_only_when_timestamps_genuinely_overlap() -> None:
    # Sequential events: no overlap
    seq_events = [
        {
            "event_id": "e1",
            "stage": "case_memory",
            "agent_name": "MASTER",
            "event_type": "case_memory_retrieved",
            "created_at": "2026-12-22T10:00:01.000+00:00",
            "duration_ms": 500,
            "metadata": {},
        },
        {
            "event_id": "e2",
            "stage": "duplicate_detection",
            "agent_name": "MASTER",
            "event_type": "duplicate_check_completed",
            "created_at": "2026-12-22T10:00:02.000+00:00",
            "duration_ms": 500,
            "metadata": {},
        },
    ]
    assert detect_parallel_overlaps(seq_events) == []

    # Overlapping events: 300ms genuine overlap
    par_events = [
        {
            "event_id": "e1",
            "stage": "case_memory",
            "agent_name": "MASTER",
            "event_type": "case_memory_retrieved",
            "created_at": "2026-12-22T10:00:01.500+00:00",
            "duration_ms": 500,
            "metadata": {"tool_call_id": "tc-1"},
        },
        {
            "event_id": "e2",
            "stage": "duplicate_detection",
            "agent_name": "MASTER",
            "event_type": "duplicate_check_completed",
            "created_at": "2026-12-22T10:00:01.700+00:00",
            "duration_ms": 500,
            "metadata": {"tool_call_id": "tc-2"},
        },
    ]
    overlaps = detect_parallel_overlaps(par_events)
    assert len(overlaps) == 1
    assert overlaps[0]["left_node_id"] == "case_memory"
    assert overlaps[0]["right_node_id"] == "duplicate_detection"
    assert overlaps[0]["overlap_ms"] == 300


def test_build_execution_graph_snapshot_isolates_execution_and_redacts_pii() -> None:
    now = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)
    raw = [
        {
            "event_id": "ev-match",
            "execution_id": "exec-A",
            "grievance_id": "CIPHER-A",
            "sequence_no": 1,
            "created_at": now,
            "stage": "classification",
            "agent_name": "FourCategoryClassifier",
            "event_type": "classification_completed",
            "status": "COMPLETED",
            "duration_ms": 120,
            "sanitized_input_json": '{"email":"citizen@example.com","password":"secret"}',
            "sanitized_output_json": '{"domain":"ONLINE_FRAUD","confidence":0.92}',
            "metadata_json": "{}",
            "error_detail": None,
        },
        {
            "event_id": "ev-other-exec",
            "execution_id": "exec-B",
            "grievance_id": "CIPHER-B",
            "sequence_no": 2,
            "created_at": now,
            "stage": "routing",
            "agent_name": "MASTER",
            "event_type": "department_routed",
            "status": "COMPLETED",
            "duration_ms": 50,
            "sanitized_input_json": None,
            "sanitized_output_json": None,
            "metadata_json": "{}",
            "error_detail": None,
        },
    ]
    snap = build_execution_graph_snapshot(
        execution_id="exec-A",
        grievance_id="CIPHER-A",
        run_status="AWAITING_HUMAN",
        primary_domain="ONLINE_FRAUD",
        model_name="qwen3:8b",
        provider_name="ollama",
        raw_events=raw,
    )
    assert snap["total_events"] == 1
    assert snap["nodes"]["classification"]["status"] == "COMPLETED"
    assert snap["nodes"]["department_routing"]["status"] == "NOT_INVOKED"
    assert snap["nodes"]["hitl_gate"]["status"] == "AWAITING_HUMAN"
    # Verify PII/secrets redacted
    inp = snap["nodes"]["classification"]["sanitized_input"]
    assert "citizen@example.com" not in str(inp)
    assert "secret" not in str(inp)


def test_developer_observer_cannot_hold_central_admin_role() -> None:
    assert "developer_observer_readonly" not in CENTRAL_ADMIN_ROLES
    assert "developer" not in CENTRAL_ADMIN_ROLES
    assert "cross_department_admin" in CENTRAL_ADMIN_ROLES
