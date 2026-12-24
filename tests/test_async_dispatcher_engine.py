"""Regression tests for AsyncEngine resolution and atomic outbox claiming in portal registration."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.db.database import Base
from app.db.models import GrievanceRecord, OrchestratorOutboxRecord


@pytest.mark.asyncio
async def test_async_engine_resolution_never_passes_sync_engine(tmp_path: Path) -> None:
    """Confirm background session creation resolves AsyncEngine cleanly from an AsyncSession."""
    db_path = tmp_path / "engine_check.sqlite3"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        async with factory() as session:
            raw_bind = getattr(session, "bind", None)
            if isinstance(raw_bind, AsyncEngine):
                async_engine = raw_bind
            else:
                sync_bind = session.get_bind()
                async_engine = sync_bind if isinstance(sync_bind, AsyncEngine) else AsyncEngine(sync_bind)

            assert isinstance(async_engine, AsyncEngine)
            bg_factory = async_sessionmaker(bind=async_engine, class_=AsyncSession, expire_on_commit=False)
            async with bg_factory() as bg_session:
                assert isinstance(bg_session, AsyncSession)
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_atomic_outbox_claim_allows_only_one_dispatcher(tmp_path: Path) -> None:
    """Only one concurrent dispatcher may transition a PENDING outbox row to DISPATCHING."""
    db_path = tmp_path / "outbox_claim.sqlite3"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        async with factory() as s:
            s.add(
                GrievanceRecord(
                    grievance_id="CIPHER-TEST-CLAIM1",
                    conversation_id="conv-claim-1",
                    status="registered",
                    citizen_name="Test Citizen",
                    location="Bengaluru, Karnataka",
                    category="CYBERCRIME",
                    description="Synthetic claim test",
                    language="English",
                    original_text="Synthetic claim test",
                    normalized_text="Synthetic claim test",
                )
            )
            await s.flush()
            s.add(
                OrchestratorOutboxRecord(
                    outbox_id="outbox-claim-1",
                    grievance_id="CIPHER-TEST-CLAIM1",
                    correlation_id="corr-claim-1",
                    payload_json="{}",
                    status="PENDING",
                    attempts=0,
                )
            )
            await s.commit()

        async def _try_claim() -> int:
            async with factory() as s:
                res = await s.execute(
                    update(OrchestratorOutboxRecord)
                    .where(
                        OrchestratorOutboxRecord.outbox_id == "outbox-claim-1",
                        OrchestratorOutboxRecord.status == "PENDING",
                    )
                    .values(
                        status="DISPATCHING",
                        attempts=OrchestratorOutboxRecord.attempts + 1,
                    )
                )
                await s.commit()
                return int(res.rowcount or 0)

        c1, c2 = await asyncio.gather(_try_claim(), _try_claim())
        assert sorted([c1, c2]) == [0, 1]

        async with factory() as s:
            row = await s.get(OrchestratorOutboxRecord, "outbox-claim-1")
            assert row is not None
            assert row.status == "DISPATCHING"
            assert row.attempts == 1
    finally:
        await engine.dispose()
