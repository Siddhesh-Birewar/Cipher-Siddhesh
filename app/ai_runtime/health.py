"""RAM, VRAM, Ollama qwen3:8b, and Whisper Small health & telemetry checks."""

import asyncio
import subprocess

import psutil

from app.ai_runtime.ollama_client import OllamaQwenClient
from app.ai_runtime.schemas import RuntimeResourceSnapshot
from app.ai_runtime.whisper_service import WhisperSmallService


def _read_nvidia_vram() -> tuple[float | None, float | None, float | None]:
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=memory.total,memory.used,memory.free",
                "--format=csv,noheader,nounits",
            ],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
        )
        first_line = out.strip().splitlines()[0]
        total, used, free = [float(x.strip()) for x in first_line.split(",")]
        return total, used, free
    except Exception:
        return None, None, None


async def collect_runtime_health(
    ollama: OllamaQwenClient,
    whisper: WhisperSmallService,
    whisper_dir: str,
) -> RuntimeResourceSnapshot:
    qwen_ok = await ollama.check_model_installed()
    vm = psutil.virtual_memory()
    v_total, v_used, v_free = await asyncio.to_thread(_read_nvidia_vram)
    return RuntimeResourceSnapshot(
        ollama_available=qwen_ok,
        qwen3_8b_installed=qwen_ok,
        qwen3_8b_tag=ollama.model_name,
        whisper_small_ready=whisper.is_cached_locally(),
        whisper_model_path=whisper_dir,
        ram_total_mb=round(vm.total / (1024 * 1024), 1),
        ram_used_mb=round(vm.used / (1024 * 1024), 1),
        vram_total_mb=v_total,
        vram_used_mb=v_used,
        vram_free_mb=v_free,
    )
