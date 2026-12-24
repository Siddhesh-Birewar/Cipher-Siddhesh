"""Durable LangGraph PostgreSQL checkpointing kept strictly separate from authoritative grievance records."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver

logger = logging.getLogger(__name__)

THREAD_PREFIX = "cipher-lg:"


def build_thread_id(execution_id: str) -> str:
    """Return a deterministic, namespaced LangGraph thread identifier."""
    clean = str(execution_id or "").strip()
    if not clean:
        raise ValueError("execution_id is required to construct a LangGraph thread_id")
    if clean.startswith(THREAD_PREFIX):
        return clean
    return f"{THREAD_PREFIX}{clean}"


def build_thread_config(execution_id: str, *, checkpoint_id: str | None = None) -> dict[str, Any]:
    """Construct a LangGraph RunnableConfig bound to a durable thread identifier."""
    configurable: dict[str, Any] = {"thread_id": build_thread_id(execution_id), "checkpoint_ns": ""}
    if checkpoint_id:
        configurable["checkpoint_id"] = checkpoint_id
    return {"configurable": configurable}


class _AsyncPostgresSaverAdapter(BaseCheckpointSaver):
    """Wrap synchronous PostgresSaver for async LangGraph calls on Windows ProactorEventLoop."""

    def __init__(self, sync_saver: Any) -> None:
        super().__init__(serde=getattr(sync_saver, "serde", None))
        self._sync = sync_saver

    async def aget_tuple(self, config: Any) -> Any:
        return await asyncio.to_thread(self._sync.get_tuple, config)

    async def aput(self, config: Any, checkpoint: Any, metadata: Any, new_versions: Any) -> Any:
        return await asyncio.to_thread(self._sync.put, config, checkpoint, metadata, new_versions)

    async def aput_writes(self, config: Any, writes: Any, task_id: str, task_path: str = "") -> None:
        await asyncio.to_thread(self._sync.put_writes, config, writes, task_id, task_path)

    async def alist(self, config: Any, *, filter: Any = None, before: Any = None, limit: int | None = None) -> Any:
        items = await asyncio.to_thread(
            lambda: list(self._sync.list(config, filter=filter, before=before, limit=limit))
        )
        for item in items:
            yield item


@asynccontextmanager
async def open_langgraph_checkpointer(
    checkpoint_database_url: str | None,
    *,
    run_setup: bool = False,
) -> AsyncIterator[BaseCheckpointSaver]:
    """Open a PostgreSQL LangGraph checkpointer when configured, else MemorySaver for tests.

    Never touches CIPHER's authoritative grievance, audit, or work-order tables.
    """
    dsn = (checkpoint_database_url or "").strip()
    if not dsn:
        yield MemorySaver()
        return

    import asyncio
    import sys

    if sys.platform == "win32" and isinstance(asyncio.get_running_loop(), asyncio.ProactorEventLoop):
        from langgraph.checkpoint.postgres import PostgresSaver

        with PostgresSaver.from_conn_string(dsn) as sync_saver:
            if run_setup:
                sync_saver.setup()
            yield _AsyncPostgresSaverAdapter(sync_saver)
        return

    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

    async with AsyncPostgresSaver.from_conn_string(dsn) as saver:
        if run_setup:
            await saver.setup()
        yield saver


async def inspect_checkpoint_state(
    saver: BaseCheckpointSaver,
    execution_id: str,
) -> dict[str, Any]:
    """Return sanitized checkpoint metadata without exposing raw citizen narrative."""
    cfg = build_thread_config(execution_id)
    tup = await saver.aget_tuple(cfg)
    if tup is None:
        return {
            "thread_id": cfg["configurable"]["thread_id"],
            "exists": False,
            "checkpoint_id": None,
            "has_pending_writes": False,
            "next_status": None,
        }
    cp = tup.checkpoint or {}
    ch_vals = cp.get("channel_values") if isinstance(cp, dict) else {}
    return {
        "thread_id": cfg["configurable"]["thread_id"],
        "exists": True,
        "checkpoint_id": cp.get("id") if isinstance(cp, dict) else None,
        "parent_checkpoint_id": (tup.parent_config or {}).get("configurable", {}).get("checkpoint_id")
        if tup.parent_config
        else None,
        "has_pending_writes": bool(tup.pending_writes),
        "pending_writes_count": len(tup.pending_writes or []),
        "status": ch_vals.get("status") if isinstance(ch_vals, dict) else None,
        "domain": ch_vals.get("primary_domain") if isinstance(ch_vals, dict) else None,
    }


async def sync_hitl_decision_to_checkpoint(
    checkpoint_database_url: str | None,
    *,
    execution_id: str,
    decision_key: str,
    new_status: str,
    human_review_required: bool,
    department_code: str | None = None,
    assigned_officer_id: str | None = None,
    primary_domain: str | None = None,
    decided_by: str | None = None,
    rationale: str | None = None,
) -> dict[str, Any]:
    """Persist an authorized HITL decision directly into the LangGraph thread checkpoint.

    Creates a new child checkpoint preserving the original thread history.
    Idempotent: if the latest checkpoint already records the same ``new_status`` and
    ``human_decision``, returns ``synced=True, idempotent_replay=True`` without writing.
    """
    from copy import deepcopy
    from datetime import datetime, timezone
    from uuid import uuid4

    dsn = (checkpoint_database_url or "").strip()
    if not dsn:
        return {"synced": False, "reason": "CHECKPOINT_DSN_UNCONFIGURED"}

    async with open_langgraph_checkpointer(dsn, run_setup=False) as saver:
        cfg = build_thread_config(execution_id)
        tup = await saver.aget_tuple(cfg)
        if tup is None or not isinstance(tup.checkpoint, dict):
            return {
                "synced": False,
                "thread_id": cfg["configurable"]["thread_id"],
                "reason": "CHECKPOINT_NOT_FOUND",
            }

        cp = deepcopy(tup.checkpoint)
        ch_vals = cp.setdefault("channel_values", {})
        if not isinstance(ch_vals, dict):
            ch_vals = {}
            cp["channel_values"] = ch_vals

        existing_status = str(ch_vals.get("status") or "").strip().upper()
        existing_decision = str(ch_vals.get("human_decision") or "").strip().upper()
        if existing_status == new_status.upper() and existing_decision == decision_key.upper():
            return {
                "synced": True,
                "idempotent_replay": True,
                "thread_id": cfg["configurable"]["thread_id"],
                "checkpoint_id": cp.get("id"),
                "status": existing_status,
                "human_decision": existing_decision,
            }

        prev_cp_id = cp.get("id")
        now_iso = datetime.now(timezone.utc).isoformat()
        ch_vals["status"] = new_status
        ch_vals["human_decision"] = decision_key
        ch_vals["human_review_required"] = bool(human_review_required)
        if department_code is not None:
            ch_vals["recommended_department"] = department_code
        if assigned_officer_id is not None:
            ch_vals["recommended_officer_id"] = assigned_officer_id
        if primary_domain:
            ch_vals["primary_domain"] = primary_domain
        if decided_by:
            ch_vals["human_decided_by"] = decided_by
        if rationale is not None:
            ch_vals["human_rationale"] = rationale
        ch_vals["human_decided_at"] = now_iso

        # Increment channel versions for every updated key so LangGraph tracks the update cleanly.
        ch_versions = cp.setdefault("channel_versions", {})
        if not isinstance(ch_versions, dict):
            ch_versions = {}
            cp["channel_versions"] = ch_versions
        new_versions: dict[str, Any] = {}
        for k in (
            "status",
            "human_decision",
            "human_review_required",
            "recommended_department",
            "recommended_officer_id",
            "primary_domain",
            "human_decided_by",
            "human_rationale",
            "human_decided_at",
        ):
            if k in ch_vals:
                prev_v = ch_versions.get(k)
                if isinstance(prev_v, str) and "." in prev_v:
                    try:
                        num = int(prev_v.split(".", 1)[0]) + 1
                    except ValueError:
                        num = 1
                    nv = f"{num:032d}.{prev_v.split('.', 1)[1]}"
                elif isinstance(prev_v, int):
                    nv = prev_v + 1
                else:
                    nv = f"{1:032d}.{uuid4().hex[:16]}"
                ch_versions[k] = nv
                new_versions[k] = nv

        # Clear stale interrupt marker if decision resolves the pause
        if not human_review_required:
            ch_vals.pop("branch:to:hitl_interrupt", None)

        new_cp_id = f"hitl-{uuid4().hex}"
        cp["id"] = new_cp_id
        cp["ts"] = now_iso

        base_meta = dict(tup.metadata) if isinstance(tup.metadata, dict) else {}
        prev_step = base_meta.get("step")
        next_step = (int(prev_step) + 1) if isinstance(prev_step, int) else 0
        meta = {
            **base_meta,
            "source": "update",
            "step": next_step,
            "hitl_sync": True,
            "hitl_decision": decision_key,
            "parent_checkpoint_id": prev_cp_id,
        }
        put_cfg = build_thread_config(execution_id, checkpoint_id=prev_cp_id)
        await saver.aput(put_cfg, cp, meta, new_versions)
        return {
            "synced": True,
            "idempotent_replay": False,
            "thread_id": cfg["configurable"]["thread_id"],
            "previous_checkpoint_id": prev_cp_id,
            "checkpoint_id": new_cp_id,
            "status": new_status,
            "human_decision": decision_key,
        }
