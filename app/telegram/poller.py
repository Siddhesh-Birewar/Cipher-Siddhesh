"""Non-blocking Telegram Long Polling runner with bounded background dispatch."""

import asyncio
import logging
from typing import Any

from app.telegram.adapter import TelegramAdapter
from app.telegram.client import TelegramAPIError, TelegramClient

logger = logging.getLogger(__name__)


class TelegramPoller:
    """Manages the background Long Polling loop without blocking on LLM/Whisper."""

    def __init__(
        self,
        *,
        client: TelegramClient,
        adapter: TelegramAdapter,
        poll_timeout: int = 20,
        max_concurrent_updates: int = 4,
    ) -> None:
        self._client = client
        self._adapter = adapter
        self._poll_timeout = poll_timeout
        self._stop_event = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self._bg_sem = asyncio.Semaphore(max(1, max_concurrent_updates))
        self._bg_tasks: set[asyncio.Task[None]] = set()
        self.bot_id: int | None = None
        self.bot_username: str | None = None

    async def verify_and_start(self) -> None:
        """Verify bot credentials via getMe, clear webhook, and start polling."""
        me = await self._client.get_me()
        self.bot_id = me.get("id")
        self.bot_username = me.get("username")
        logger.info(
            "Telegram bot verified: username=@%s bot_id=%s",
            self.bot_username,
            self.bot_id,
        )
        await self._client.delete_webhook(drop_pending_updates=False)
        self._stop_event.clear()
        self._task = asyncio.create_task(self._poll_loop(), name="telegram-poller")

    async def stop(self) -> None:
        """Signal the polling loop to stop and wait for clean shutdown."""
        self._stop_event.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        for t in list(self._bg_tasks):
            t.cancel()
        if self._bg_tasks:
            await asyncio.gather(*self._bg_tasks, return_exceptions=True)

    async def _handle_update_bg(self, raw_update: dict[str, Any]) -> None:
        async with self._bg_sem:
            try:
                await self._adapter.process_update(raw_update)
            except Exception:
                logger.exception("Unhandled error in background update processor")

    async def _poll_loop(self) -> None:
        offset: int | None = None
        logger.info("Telegram Long Polling listener started (timeout=%ss)", self._poll_timeout)
        while not self._stop_event.is_set():
            try:
                updates = await self._client.get_updates(
                    offset=offset,
                    timeout=self._poll_timeout,
                )
                for raw_update in updates:
                    update_id = raw_update.get("update_id")
                    if isinstance(update_id, int):
                        offset = update_id + 1
                    task = asyncio.create_task(self._handle_update_bg(raw_update))
                    self._bg_tasks.add(task)
                    task.add_done_callback(self._bg_tasks.discard)
            except asyncio.CancelledError:
                break
            except TelegramAPIError as exc:
                logger.warning("Telegram polling error: %s; retrying in 3s", exc)
                await asyncio.sleep(3.0)
            except Exception:
                logger.exception("Unexpected error in Telegram polling loop; retrying in 5s")
                await asyncio.sleep(5.0)
        logger.info("Telegram Long Polling listener stopped.")
