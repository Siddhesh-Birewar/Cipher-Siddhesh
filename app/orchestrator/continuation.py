"""Bounded, per-execution-locked async continuation manager for MASTER HITL resumption.

Decouples `POST /api/v1/admin/hitl/tasks/{execution_id}/decision` from long-running
Qwen3 inference so the HTTP endpoint returns `202 Accepted` immediately while ensuring
at most one active continuation per execution ID and bounded global concurrency.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

logger = logging.getLogger(__name__)

ContinuationCoroutineFactory = Callable[[str], Awaitable[dict[str, Any]]]


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class ContinuationJob:
    """Observable state of a single MASTER execution continuation."""

    continuation_id: str
    execution_id: str
    grievance_id: str | None
    decision: str
    status: str = "QUEUED"  # QUEUED | RUNNING | COMPLETED | FAILED
    created_at: str = field(default_factory=_utc_iso)
    started_at: str | None = None
    finished_at: str | None = None
    result_status: str | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "continuation_id": self.continuation_id,
            "execution_id": self.execution_id,
            "grievance_id": self.grievance_id,
            "decision": self.decision,
            "status": self.status,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "result_status": self.result_status,
            "error": self.error,
        }


class ContinuationManager:
    """In-process bounded background continuation coordinator keyed by execution_id."""

    def __init__(self, *, max_concurrency: int = 2) -> None:
        self._semaphore = asyncio.Semaphore(max(1, int(max_concurrency)))
        self._active_by_exec: dict[str, ContinuationJob] = {}
        self._jobs: dict[str, ContinuationJob] = {}
        self._tasks: set[asyncio.Task[None]] = set()

    def is_active(self, execution_id: str) -> bool:
        job = self._active_by_exec.get(execution_id)
        return job is not None and job.status in {"QUEUED", "RUNNING"}

    def get_for_execution(self, execution_id: str) -> dict[str, Any] | None:
        active = self._active_by_exec.get(execution_id)
        if active is not None:
            return active.to_dict()
        # Return most recent completed/failed job for this execution
        matching = [j for j in self._jobs.values() if j.execution_id == execution_id]
        if not matching:
            return None
        matching.sort(key=lambda j: j.created_at, reverse=True)
        return matching[0].to_dict()

    def schedule(
        self,
        *,
        execution_id: str,
        grievance_id: str | None,
        decision: str,
        coro_factory: ContinuationCoroutineFactory,
    ) -> tuple[ContinuationJob, bool]:
        """Schedule a continuation job. Returns `(job, created_new)`.

        If an active continuation already exists for `execution_id`, returns the existing
        job with `created_new=False` so callers never start duplicate MASTER loops.
        """
        existing = self._active_by_exec.get(execution_id)
        if existing is not None and existing.status in {"QUEUED", "RUNNING"}:
            return existing, False

        job = ContinuationJob(
            continuation_id=f"cont-{uuid.uuid4().hex[:12]}",
            execution_id=execution_id,
            grievance_id=grievance_id,
            decision=decision,
            status="QUEUED",
        )
        self._active_by_exec[execution_id] = job
        self._jobs[job.continuation_id] = job

        async def _runner() -> None:
            async with self._semaphore:
                job.status = "RUNNING"
                job.started_at = _utc_iso()
                try:
                    out = await coro_factory(job.continuation_id)
                    job.status = "COMPLETED"
                    job.result_status = str(
                        (out or {}).get("orchestration_status") or "COMPLETED"
                    )
                except Exception as exc:
                    job.status = "FAILED"
                    job.error = f"{type(exc).__name__}: {str(exc)[:240]}"
                    logger.warning(
                        "Continuation %s failed for execution %s: %s",
                        job.continuation_id,
                        execution_id,
                        job.error,
                    )
                finally:
                    job.finished_at = _utc_iso()
                    if self._active_by_exec.get(execution_id) is job:
                        self._active_by_exec.pop(execution_id, None)

        task = asyncio.create_task(_runner(), name=f"master-cont-{job.continuation_id}")
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return job, True


_GLOBAL_CONTINUATION_MANAGER = ContinuationManager(max_concurrency=2)


def get_continuation_manager() -> ContinuationManager:
    """Return the process-wide bounded ContinuationManager singleton."""
    return _GLOBAL_CONTINUATION_MANAGER


# ---------------------------------------------------------------------------
# Database-backed durable continuation queue (migration 0026 schema)
# ---------------------------------------------------------------------------


def _is_postgres(session_or_engine: Any) -> bool:
    try:
        bind = session_or_engine.get_bind() if hasattr(session_or_engine, "get_bind") else session_or_engine
        return "postgres" in str(getattr(bind, "dialect", None) or getattr(bind, "url", "")).lower()
    except Exception:
        return False


def _backoff_seconds(attempts: int, base_backoff_seconds: float, max_backoff_seconds: float = 300.0) -> float:
    """Compute bounded exponential retry backoff after `attempts` failed tries."""
    if attempts <= 0:
        return 0.0
    return min(max_backoff_seconds, max(0.0, base_backoff_seconds) * (2 ** max(0, attempts - 1)))


class DurableContinuationWorker:
    """PostgreSQL/SQLite-backed continuation queue & recoverable lease worker.

    Uses the exact schema of migration `0026_master_continuation_queue`
    (`public.master_continuation_jobs`). Stores NO raw chain-of-thought.
    """

    def __init__(
        self,
        *,
        worker_id: str | None = None,
        max_concurrency: int = 2,
        poll_interval_seconds: float = 1.5,
        lease_seconds: int = 300,
        base_backoff_seconds: float = 5.0,
    ) -> None:
        self.worker_id = worker_id or f"cipher-worker-{uuid.uuid4().hex[:8]}"
        self._max_concurrency = max(1, int(max_concurrency))
        self._poll_interval = max(0.2, float(poll_interval_seconds))
        self._lease_seconds = max(30, int(lease_seconds))
        self._base_backoff_seconds = max(0.0, float(base_backoff_seconds))
        self._stop_event = asyncio.Event()
        self._loop_task: asyncio.Task[None] | None = None
        self._active_tasks: set[asyncio.Task[None]] = set()
        self._semaphore = asyncio.Semaphore(self._max_concurrency)

    @staticmethod
    async def enqueue_in_tx(
        session: Any,
        *,
        execution_id: str,
        grievance_id: str | None,
        decision: str,
        max_attempts: int = 3,
    ) -> tuple[str, bool]:
        """Insert a durable continuation job inside the caller's active DB transaction.

        Returns `(continuation_id, created_new)`. Reuses an existing active `QUEUED`/`RUNNING`
        job for the same `execution_id` without creating duplicates.
        """
        from sqlalchemy import text

        existing = (
            await session.execute(
                text(
                    "SELECT continuation_id FROM master_continuation_jobs "
                    "WHERE execution_id = :eid AND status IN ('QUEUED', 'RUNNING') "
                    "ORDER BY created_at DESC LIMIT 1"
                ),
                {"eid": execution_id},
            )
        ).scalar()
        if existing:
            return str(existing), False

        cont_id = f"cont-{uuid.uuid4().hex[:12]}"
        now = datetime.now(timezone.utc)
        await session.execute(
            text(
                """
                INSERT INTO master_continuation_jobs
                    (continuation_id, execution_id, grievance_id, decision, status, attempts, max_attempts, created_at, updated_at)
                VALUES (:cid, :eid, :gid, :dec, 'QUEUED', 0, :max_a, :ts, :ts)
                """
            ),
            {
                "cid": cont_id,
                "eid": execution_id,
                "gid": grievance_id,
                "dec": decision,
                "max_a": max(1, int(max_attempts)),
                "ts": now,
            },
        )
        return cont_id, True

    @staticmethod
    async def get_job(session_factory: Any, continuation_id: str) -> dict[str, Any] | None:
        """Fetch a single continuation job record for observability/status checks."""
        from sqlalchemy import text

        async with session_factory() as db:
            row = (
                await db.execute(
                    text(
                        """
                        SELECT continuation_id, execution_id, grievance_id, decision, status,
                               lease_owner, lease_expires_at, attempts, max_attempts,
                               result_status, last_error, created_at, updated_at, completed_at
                        FROM master_continuation_jobs
                        WHERE continuation_id = :cid
                        """
                    ),
                    {"cid": continuation_id},
                )
            ).mappings().first()
            return dict(row) if row is not None else None

    async def claim_next(self, session_factory: Any) -> dict[str, Any] | None:
        """Atomically claim one `QUEUED` (backoff-eligible) or expired-lease `RUNNING` continuation job."""
        from datetime import timedelta
        from sqlalchemy import text

        now = datetime.now(timezone.utc)
        lease_exp = now + timedelta(seconds=self._lease_seconds)

        async with session_factory() as db:
            pg = _is_postgres(db)
            skip_locked = "FOR UPDATE SKIP LOCKED" if pg else ""
            rows = (
                await db.execute(
                    text(
                        f"""
                        SELECT continuation_id, execution_id, grievance_id, decision,
                               status, attempts, max_attempts, updated_at
                        FROM master_continuation_jobs
                        WHERE attempts < max_attempts
                          AND (
                            status = 'QUEUED'
                            OR (status = 'RUNNING' AND (lease_expires_at IS NULL OR lease_expires_at < :now))
                          )
                        ORDER BY created_at ASC
                        LIMIT 10
                        {skip_locked}
                        """
                    ),
                    {"now": now},
                )
            ).mappings().all()
            if not rows:
                return None

            row = None
            for cand in rows:
                if cand["status"] == "QUEUED" and int(cand["attempts"]) > 0 and self._base_backoff_seconds > 0:
                    updated_at = cand["updated_at"]
                    if isinstance(updated_at, str):
                        try:
                            updated_at = datetime.fromisoformat(updated_at.replace("Z", "+00:00"))
                        except ValueError:
                            updated_at = None
                    if updated_at is not None:
                        if updated_at.tzinfo is None:
                            updated_at = updated_at.replace(tzinfo=timezone.utc)
                        wait_s = _backoff_seconds(int(cand["attempts"]), self._base_backoff_seconds)
                        if (now - updated_at).total_seconds() < wait_s:
                            continue
                row = cand
                break
            if row is None:
                return None

            cid = str(row["continuation_id"])
            upd = await db.execute(
                text(
                    """
                    UPDATE master_continuation_jobs
                    SET status = 'RUNNING',
                        lease_owner = :owner,
                        lease_expires_at = :exp,
                        attempts = attempts + 1,
                        updated_at = :now
                    WHERE continuation_id = :cid
                      AND (
                        status = 'QUEUED'
                        OR (status = 'RUNNING' AND (lease_expires_at IS NULL OR lease_expires_at < :now))
                      )
                    """
                ),
                {"owner": self.worker_id, "exp": lease_exp, "now": now, "cid": cid},
            )
            await db.commit()
            if getattr(upd, "rowcount", 0) != 1:
                return None

            return {
                "continuation_id": cid,
                "execution_id": str(row["execution_id"]),
                "grievance_id": str(row["grievance_id"]) if row["grievance_id"] else None,
                "decision": str(row["decision"]),
                "attempts": int(row["attempts"]) + 1,
                "max_attempts": int(row["max_attempts"]),
            }

    async def complete(self, session_factory: Any, *, continuation_id: str, result_status: str) -> None:
        from sqlalchemy import text

        now = datetime.now(timezone.utc)
        async with session_factory() as db:
            await db.execute(
                text(
                    """
                    UPDATE master_continuation_jobs
                    SET status = 'COMPLETED',
                        result_status = :rs,
                        lease_owner = NULL,
                        lease_expires_at = NULL,
                        completed_at = :now,
                        updated_at = :now
                    WHERE continuation_id = :cid
                    """
                ),
                {"rs": result_status, "now": now, "cid": continuation_id},
            )
            await db.commit()

    async def fail(
        self,
        session_factory: Any,
        *,
        continuation_id: str,
        error: str,
        attempts: int,
        max_attempts: int,
    ) -> None:
        from sqlalchemy import text

        now = datetime.now(timezone.utc)
        next_status = "QUEUED" if attempts < max_attempts else "FAILED"
        completed_at = now if next_status == "FAILED" else None
        async with session_factory() as db:
            await db.execute(
                text(
                    """
                    UPDATE master_continuation_jobs
                    SET status = :st,
                        last_error = :err,
                        lease_owner = NULL,
                        lease_expires_at = NULL,
                        completed_at = :cat,
                        updated_at = :now
                    WHERE continuation_id = :cid
                    """
                ),
                {
                    "st": next_status,
                    "err": str(error)[:500],
                    "cat": completed_at,
                    "now": now,
                    "cid": continuation_id,
                },
            )
            await db.commit()

    def start(
        self,
        session_factory: Any,
        runner: Callable[[dict[str, Any]], Awaitable[dict[str, Any]]],
    ) -> None:
        """Start background polling loop integrated into FastAPI lifespan."""
        if self._loop_task is not None and not self._loop_task.done():
            return
        self._stop_event.clear()

        async def _poll_loop() -> None:
            from app.policy.security_controls import check_security_controls

            backoff = self._poll_interval
            max_backoff = max(self._poll_interval, 60.0)
            while not self._stop_event.is_set():
                sleep_for = self._poll_interval
                try:
                    paused, paused_reason = await check_security_controls(session_factory)
                    if paused and str(paused_reason).startswith("SECURITY_STATE_DB_UNAVAILABLE"):
                        sleep_for = backoff
                        backoff = min(max_backoff, backoff * 2.0)
                    else:
                        backoff = self._poll_interval
                    if not paused and not self._semaphore.locked():
                        job = await self.claim_next(session_factory)
                        if job is not None:
                            task = asyncio.create_task(self._run_job(session_factory, runner, job))
                            self._active_tasks.add(task)
                            task.add_done_callback(self._active_tasks.discard)
                            continue
                except Exception as exc:
                    logger.warning("DurableContinuationWorker poll failed (%s): %s", type(exc).__name__, str(exc)[:200])
                    sleep_for = backoff
                    backoff = min(max_backoff, backoff * 2.0)
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=sleep_for)
                except asyncio.TimeoutError:
                    pass

        self._loop_task = asyncio.create_task(_poll_loop(), name=f"durable-cont-poll-{self.worker_id}")

    async def _run_job(
        self,
        session_factory: Any,
        runner: Callable[[dict[str, Any]], Awaitable[dict[str, Any]]],
        job: dict[str, Any],
    ) -> None:
        async with self._semaphore:
            try:
                out = await runner(job)
                await self.complete(
                    session_factory,
                    continuation_id=job["continuation_id"],
                    result_status=str((out or {}).get("orchestration_status") or "COMPLETED"),
                )
            except Exception as exc:
                await self.fail(
                    session_factory,
                    continuation_id=job["continuation_id"],
                    error=f"{type(exc).__name__}: {exc}",
                    attempts=job["attempts"],
                    max_attempts=job["max_attempts"],
                )

    async def stop(self) -> None:
        self._stop_event.set()
        if self._loop_task is not None:
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass
            self._loop_task = None
        if self._active_tasks:
            await asyncio.gather(*list(self._active_tasks), return_exceptions=True)
