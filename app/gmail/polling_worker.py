"""Background polling worker for incremental Gmail intake synchronization."""

import asyncio
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.db.models import GmailAccountRecord
from app.gmail.sync_service import GmailSyncService

logger = logging.getLogger(__name__)


class GmailPollingWorker:
    """Periodic background worker polling the configured Gmail intake mailbox."""

    def __init__(
        self,
        settings: Settings,
        session_factory: async_sessionmaker[AsyncSession],
        sync_service: GmailSyncService,
    ) -> None:
        self._settings = settings
        self._session_factory = session_factory
        self._sync_service = sync_service
        self._stop_event = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        if self._task is not None and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._run_loop(), name="cipher-gmail-polling-worker")

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def run_once(self) -> None:
        mailbox = self._settings.gmail_intake_address.strip().lower()
        async with self._session_factory() as session:
            stmt = select(GmailAccountRecord).where(GmailAccountRecord.email_address == mailbox)
            account = (await session.execute(stmt)).scalar_one_or_none()
            if account is None or not account.encrypted_refresh_token:
                return
            result = await self._sync_service.sync_mailbox(session)
            await session.commit()
            if result.ingested_count or result.failed_count:
                logger.info(
                    "Gmail sync (%s): discovered=%d ingested=%d dup=%d failed=%d",
                    result.sync_mode,
                    result.discovered_count,
                    result.ingested_count,
                    result.duplicate_count,
                    result.failed_count,
                )

    async def _run_loop(self) -> None:
        interval = self._settings.gmail_poll_interval_seconds
        logger.info("Gmail polling worker started (interval=%ds)", interval)
        while not self._stop_event.is_set():
            try:
                await self.run_once()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("Gmail background polling cycle error: %s", exc)
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=interval)
            except asyncio.TimeoutError:
                continue
