"""Tests for bounded async ContinuationManager and Case Memory LLM context compaction."""

from __future__ import annotations

import asyncio
import json

from app.orchestrator.autonomous_master import compact_tool_output_for_llm
from app.orchestrator.continuation import ContinuationManager


def test_compact_case_memory_preserves_provenance_and_truncates() -> None:
    raw = {
        "retrieval_status": "OK",
        "requested_domain": "ONLINE_FRAUD",
        "matched_collections": ["cipher_online_fraud_memory"],
        "matched_cases": [
            {
                "document_id": f"doc-{i}",
                "source_dataset": "cipher_phase01",
                "category": "ONLINE_FINANCIAL_FRAUD",
                "subcategory": "UPI_FRAUD",
                "dense_score": 0.5 + i * 0.05,
                "has_documented_resolution": False,
                "sanitized_excerpt": "X" * 500,
            }
            for i in range(5)
        ],
    }
    compacted = compact_tool_output_for_llm("case_memory", raw, max_matches=3, max_excerpt_chars=120)
    assert compacted["retrieval_status"] == "OK"
    assert compacted["total_matches"] == 5
    assert len(compacted["top_matches"]) == 3
    # Highest score first
    assert compacted["top_matches"][0]["document_id"] == "doc-4"
    assert compacted["top_matches"][0]["dense_score"] == 0.7
    assert compacted["top_matches"][0]["has_documented_resolution"] is False
    assert len(compacted["top_matches"][0]["excerpt"]) <= 120
    assert len(json.dumps(compacted)) < 1200


async def test_continuation_manager_single_active_per_execution() -> None:
    mgr = ContinuationManager(max_concurrency=2)
    gate = asyncio.Event()
    calls = 0

    async def _job(cont_id: str):
        nonlocal calls
        calls += 1
        await gate.wait()
        return {"orchestration_status": "AWAITING_HUMAN"}

    j1, created1 = mgr.schedule(execution_id="exec-a", grievance_id="G-A", decision="REQUEST_REEVALUATION", coro_factory=_job)
    j2, created2 = mgr.schedule(execution_id="exec-a", grievance_id="G-A", decision="REQUEST_REEVALUATION", coro_factory=_job)
    assert created1 is True
    assert created2 is False
    assert j1.continuation_id == j2.continuation_id
    assert mgr.is_active("exec-a") is True

    gate.set()
    await asyncio.sleep(0.05)
    assert calls == 1
    assert mgr.is_active("exec-a") is False
    status = mgr.get_for_execution("exec-a")
    assert status is not None and status["status"] == "COMPLETED"
    assert status["result_status"] == "AWAITING_HUMAN"


async def test_continuation_manager_bounded_parallel_different_executions() -> None:
    mgr = ContinuationManager(max_concurrency=2)
    running = 0
    peak = 0

    async def _worker(cont_id: str):
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0.08)
        running -= 1
        return {"orchestration_status": "COMPLETED"}

    mgr.schedule(execution_id="e1", grievance_id="G1", decision="REQUEST_REEVALUATION", coro_factory=_worker)
    mgr.schedule(execution_id="e2", grievance_id="G2", decision="REQUEST_REEVALUATION", coro_factory=_worker)
    mgr.schedule(execution_id="e3", grievance_id="G3", decision="REQUEST_REEVALUATION", coro_factory=_worker)
    await asyncio.sleep(0.3)
    assert peak == 2


async def test_continuation_manager_records_failure_without_leaving_active() -> None:
    mgr = ContinuationManager(max_concurrency=2)

    async def _boom(cont_id: str):
        raise RuntimeError("Ollama down")

    job, created = mgr.schedule(execution_id="e-fail", grievance_id="G-F", decision="REQUEST_REEVALUATION", coro_factory=_boom)
    assert created is True
    await asyncio.sleep(0.05)
    assert mgr.is_active("e-fail") is False
    st = mgr.get_for_execution("e-fail")
    assert st is not None and st["status"] == "FAILED"
    assert "Ollama down" in (st["error"] or "")
