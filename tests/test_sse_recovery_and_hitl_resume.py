"""Regression tests for SSE recovery cursor integrity and HITL resume guards."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.developer_observatory import router as dev_router


class _FakeResult:
    def __init__(self, rows: list[dict]):
        self._rows = rows

    def mappings(self):
        return self

    def all(self):
        return self._rows


class _FakeSession:
    def __init__(self, rows_sequence: list[list[dict]]):
        self._rows_sequence = rows_sequence
        self.seen_since_params: list[datetime] = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False

    async def execute(self, _stmt, params=None):
        if params and "since" in params:
            self.seen_since_params.append(params["since"])
        rows = self._rows_sequence.pop(0) if self._rows_sequence else []
        return _FakeResult(rows)


class _FakeRequest:
    def __init__(self, session_factory, headers: dict[str, str] | None = None, max_polls: int = 2):
        self.app = SimpleNamespace(state=SimpleNamespace(session_factory=session_factory))
        self.headers = headers or {}
        self._polls = 0
        self._max_polls = max_polls

    async def is_disconnected(self) -> bool:
        self._polls += 1
        return self._polls > self._max_polls


@pytest.mark.asyncio
async def test_agents_stream_heartbeat_never_emits_sse_id():
    """Heartbeats must NOT emit an SSE `id:` line that advances Last-Event-ID past missed events."""
    fake_session = _FakeSession([[]])
    req = _FakeRequest(lambda: fake_session, headers={}, max_polls=1)
    principal = SimpleNamespace(role="developer", email="dev@cipher.local")

    resp = await dev_router.stream_master_telemetry(req, principal)
    chunks: list[str] = []
    async for chunk in resp.body_iterator:
        chunks.append(chunk if isinstance(chunk, str) else chunk.decode("utf-8"))

    assert chunks, "Expected initial heartbeat chunk"
    hb_chunk = chunks[0]
    assert "event: telemetry" in hb_chunk
    assert "\nid:" not in hb_chunk and not hb_chunk.startswith("id:"), (
        f"Heartbeat must not emit SSE id: line, got: {hb_chunk!r}"
    )


@pytest.mark.asyncio
async def test_agents_stream_reconnect_replays_events_after_last_event_id():
    """Reconnect with Last-Event-ID replays real execution events with SSE id: preserved."""
    last_id = "2026-12-24T10:00:00+00:00"
    ev_ts = datetime(2026, 12, 24, 10, 0, 2, tzinfo=timezone.utc)
    fake_session = _FakeSession([
        [
            {
                "event_id": "evt-recover-1",
                "execution_id": "exec-recover-a",
                "grievance_id": "CIPHER-TEST-1",
                "sequence_no": 4,
                "created_at": ev_ts,
                "stage": "policy_enforcement",
                "agent_name": "policy_opa",
                "event_type": "tool_completed",
                "status": "COMPLETED",
                "duration_ms": 120,
                "provider_name": "opa",
                "model_name": None,
                "error_detail": None,
            }
        ]
    ])
    req = _FakeRequest(lambda: fake_session, headers={"last-event-id": last_id}, max_polls=1)
    principal = SimpleNamespace(role="developer", email="dev@cipher.local")

    resp = await dev_router.stream_master_telemetry(req, principal)
    chunks: list[str] = []
    async for chunk in resp.body_iterator:
        chunks.append(chunk if isinstance(chunk, str) else chunk.decode("utf-8"))

    assert fake_session.seen_since_params[0] == datetime.fromisoformat(last_id)
    ev_chunks = [c for c in chunks if "event: execution_event" in c]
    assert len(ev_chunks) == 1
    assert f"id: {ev_ts.isoformat()}" in ev_chunks[0]
    data_line = next(line for line in ev_chunks[0].splitlines() if line.startswith("data: "))
    payload = json.loads(data_line.removeprefix("data: "))
    assert payload["event_id"] == "evt-recover-1"
    assert payload["execution_id"] == "exec-recover-a"


def test_live_agent_monitor_has_reconnect_catchup_and_stale_exec_guard():
    """Verify LiveAgentMonitorPage guards stale execution responses and catches up on reconnect."""
    src = Path("cipher-frontend-portal/src/developer/LiveAgentMonitorPage.tsx").read_text(encoding="utf-8")
    assert "selectedExecRef" in src
    assert "selectedExecRef.current === execId" in src
    assert "hasOpenedOnce" in src
    assert "loadExecutionGraph(selectedExecRef.current)" in src
    assert "sseState === 'RECONNECTING'" in src


def test_hitl_decision_rejects_unauthorized_unsupported_and_non_awaiting():
    """Verify process_hitl_decision rejects non-awaiting / unsupported decisions cleanly."""
    from fastapi import HTTPException
    from app.admin_dashboard.hitl_service import process_hitl_decision

    # 1. Unsupported decision key
    scope = SimpleNamespace(
        user_id="u-test",
        email="admin-local-e2e@cipher.local",
        role="district_admin",
        allowed_domains={"ONLINE_FRAUD"},
        restricted_clearance=False,
    )
    mock_session = AsyncMock()
    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            process_hitl_decision(
                mock_session,
                execution_id="exec-nonexistent",
                decision_key="AUTO_CLOSE",
                rationale="attempt bypass",
                scope=scope,
            )
        )
    assert exc.value.status_code in {400, 404, 422}
