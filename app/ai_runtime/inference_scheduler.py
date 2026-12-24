"""Bounded serialized inference scheduler to protect 6 GB VRAM and 16 GB RAM."""

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")


class InferenceQueueFullError(RuntimeError):
    """Raised when the bounded inference queue is saturated."""


class InferenceScheduler:
    """Serializes heavy AI inference (1 active task at a time) with bounded queue."""

    def __init__(self, *, max_concurrent: int = 1, max_queue_size: int = 8) -> None:
        self._sem = asyncio.Semaphore(max(1, max_concurrent))
        self._max_queue_size = max(1, max_queue_size)
        self._waiting = 0
        self.last_duration_ms: float | None = None

    async def run(self, fn: Callable[[], Awaitable[T]]) -> T:
        if self._waiting >= self._max_queue_size:
            raise InferenceQueueFullError("AI inference queue is full; please retry shortly.")
        self._waiting += 1
        try:
            async with self._sem:
                start = time.perf_counter()
                try:
                    return await fn()
                finally:
                    self.last_duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
        finally:
            self._waiting -= 1
