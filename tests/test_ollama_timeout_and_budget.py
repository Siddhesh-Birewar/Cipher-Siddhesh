"""Regression tests for Ollama timeout bounds and Qwen3 structured JSON budget."""

from __future__ import annotations

import json
import httpx
import pytest

from app.ai_runtime.ollama_client import OllamaQwenClient, OllamaUnavailableError
from app.config import Settings


def test_default_ollama_timeout_is_bounded_not_infinite() -> None:
    s = Settings(_env_file=None, ollama_num_parallel=1)
    assert s.ollama_timeout_seconds > 0
    assert s.ollama_timeout_seconds <= 180.0


@pytest.mark.asyncio
async def test_chat_json_uses_think_false_and_bounded_num_predict() -> None:
    captured: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(
            200,
            json={"message": {"content": '{"ok": true}'}},
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        oc = OllamaQwenClient(http_client=client, num_ctx=2560)
        res = await oc.chat_json(system_prompt="sys", user_prompt="usr")

    assert res == {"ok": True}
    assert len(captured) == 1
    payload = captured[0]
    assert payload["think"] is False
    assert payload["format"] == "json"
    assert payload["options"]["num_predict"] == 1024
    assert payload["options"]["num_ctx"] == 2560


@pytest.mark.asyncio
async def test_chat_timeout_raises_ollama_unavailable_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        oc = OllamaQwenClient(http_client=client)
        with pytest.raises(OllamaUnavailableError, match="timed out"):
            await oc.chat_json(system_prompt="sys", user_prompt="usr")
