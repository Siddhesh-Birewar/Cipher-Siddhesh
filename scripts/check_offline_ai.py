"""Diagnostic script for CIPHER offline AI infrastructure (creates no grievance records)."""

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ai_runtime.model_manager import AIRuntimeManager
from app.config import get_settings


async def main() -> None:
    settings = get_settings()
    mgr = AIRuntimeManager(settings)
    try:
        snap = await mgr.health_snapshot()
        models = await mgr.ollama.list_installed_models()
        report = {
            "ollama_base_url": settings.ollama_base_url,
            "ollama_available": snap.ollama_available,
            "installed_models": models,
            "qwen3_8b_installed": snap.qwen3_8b_installed,
            "nomic_embed_installed": await mgr.ollama.check_model_installed(settings.ollama_embed_model),
            "glm_ocr_installed": await mgr.ollama.check_model_installed(settings.ollama_ocr_model),
            "glm_4_7_flash_enabled": settings.ollama_glm_enabled,
            "whisper_small_ready": snap.whisper_small_ready,
            "ram_total_mb": snap.ram_total_mb,
            "ram_used_mb": snap.ram_used_mb,
            "vram_total_mb": snap.vram_total_mb,
            "vram_free_mb": snap.vram_free_mb,
        }
        print(json.dumps(report, indent=2))
    finally:
        await mgr.close()


if __name__ == "__main__":
    asyncio.run(main())
