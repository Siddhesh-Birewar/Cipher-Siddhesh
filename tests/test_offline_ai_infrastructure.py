"""Tests for CIPHER Offline AI Infrastructure (Qwen3 8B, Nomic Embed, GLM-OCR, Whisper, Health)."""

import io
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from PIL import Image

from app.ai_runtime.embeddings import retrieve_category_guidance
from app.ai_runtime.model_manager import AIRuntimeManager
from app.ai_runtime.ollama_client import OllamaQwenClient, OllamaUnavailableError
from app.config import Settings


@pytest.mark.asyncio
async def test_ollama_chat_json_strips_think_and_rejects_malformed() -> None:
    mock_http = MagicMock()
    good_resp = MagicMock()
    good_resp.status_code = 200
    good_resp.json.return_value = {
        "message": {"content": '<think>internal</think>{"citizen_response": "Recorded.", "extracted_fields": {}}'}
    }
    mock_http.post = AsyncMock(return_value=good_resp)

    client = OllamaQwenClient(http_client=mock_http)
    out = await client.chat_json(system_prompt="sys", user_prompt="usr")
    assert out["citizen_response"] == "Recorded."

    bad_resp = MagicMock()
    bad_resp.status_code = 200
    bad_resp.json.return_value = {"message": {"content": "not json at all"}}
    mock_http.post = AsyncMock(return_value=bad_resp)
    with pytest.raises(OllamaUnavailableError):
        await client.chat_json(system_prompt="sys", user_prompt="usr")


@pytest.mark.asyncio
async def test_nomic_embed_and_guidance_retrieval(tmp_path: Path) -> None:
    settings = Settings(app_env="test", database_url=f"sqlite+aiosqlite:///{(tmp_path / 't.db').as_posix()}")
    mgr = AIRuntimeManager(settings)
    # Query matches first doc strongly
    mgr.ollama.embed = AsyncMock(
        return_value=[
            [1.0, 0.0, 0.0],  # query
            [0.98, 0.02, 0.0],  # sanitation
            [0.1, 0.9, 0.0],  # streetlights
            [0.1, 0.1, 0.9],  # water
            [0.0, 0.1, 0.9],  # cyber
            [0.0, 0.0, 1.0],  # women
            [0.2, 0.2, 0.2],  # roads
        ]
    )
    results = await retrieve_category_guidance("garbage dumping in Kothrud", mgr, top_k=2)
    assert len(results) == 2
    assert results[0]["id"] == "sanitation_waste"


@pytest.mark.asyncio
async def test_glm_ocr_cleans_trailing_fences() -> None:
    mock_http = MagicMock()
    ok_resp = MagicMock()
    ok_resp.status_code = 200
    ok_resp.json.return_value = {"message": {"content": "Receipt #1042\n```\n```\n```"}}
    mock_http.post = AsyncMock(return_value=ok_resp)

    client = OllamaQwenClient(http_client=mock_http)
    img = Image.new("RGB", (50, 50), "white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    txt = await client.ocr_image(buf.getvalue())
    assert txt == "Receipt #1042"
