"""Shared AI Runtime Manager coordinating Whisper Small and Ollama Qwen3 8B."""

from app.ai_runtime.health import collect_runtime_health
from app.ai_runtime.inference_scheduler import InferenceScheduler
from app.ai_runtime.ollama_client import OllamaQwenClient
from app.ai_runtime.schemas import RuntimeResourceSnapshot, StructuredGrievanceExtraction
from app.ai_runtime.whisper_service import WhisperSmallService
from app.config import Settings
from app.intake.voice import TranscriptionResult


class AIRuntimeManager:
    """Single shared manager preventing duplicate model loading and concurrent OOM."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.scheduler = InferenceScheduler(
            max_concurrent=settings.ollama_num_parallel,
            max_queue_size=8,
        )
        self.ollama = OllamaQwenClient(
            base_url=settings.ollama_base_url,
            model=settings.ollama_chat_model,
            num_ctx=settings.ollama_num_ctx,
            temperature=settings.ollama_temperature,
            keep_alive=settings.ollama_keep_alive,
            timeout_seconds=settings.ollama_timeout_seconds,
        )
        self.whisper = WhisperSmallService(
            model_name=settings.whisper_model,
            device=settings.whisper_device,
            compute_type=settings.whisper_compute_type,
            cpu_threads=settings.whisper_cpu_threads,
            vad_filter=settings.whisper_vad_filter,
            download_dir=settings.whisper_download_dir,
        )

    async def transcribe_serialized(
        self,
        audio_bytes: bytes,
        *,
        mime_type: str = "audio/ogg",
        language_hint: str = "English",
    ) -> TranscriptionResult:
        return await self.scheduler.run(
            lambda: self.whisper.transcribe(audio_bytes, mime_type=mime_type, language_hint=language_hint)
        )

    async def extract_serialized(
        self,
        *,
        complaint_text: str,
        compact_summary: str = "",
        response_language: str = "English",
    ) -> StructuredGrievanceExtraction:
        return await self.scheduler.run(
            lambda: self.ollama.extract_grievance_structure(
                complaint_text=complaint_text,
                compact_summary=compact_summary,
                response_language=response_language,
            )
        )

    async def embed_serialized(
        self,
        texts: str | list[str],
        *,
        model: str | None = None,
    ) -> list[list[float]]:
        target_model = model or self.settings.ollama_embed_model
        return await self.scheduler.run(
            lambda: self.ollama.embed(texts, model=target_model)
        )

    async def ocr_image_serialized(
        self,
        image_bytes: bytes,
        *,
        prompt: str = "Text Recognition:",
        model: str | None = None,
    ) -> str:
        target_model = model or self.settings.ollama_ocr_model
        return await self.scheduler.run(
            lambda: self.ollama.ocr_image(image_bytes, prompt=prompt, model=target_model)
        )

    async def health_snapshot(self) -> RuntimeResourceSnapshot:
        return await collect_runtime_health(
            self.ollama,
            self.whisper,
            self.settings.whisper_download_dir,
        )

    async def close(self) -> None:
        await self.ollama.close()
