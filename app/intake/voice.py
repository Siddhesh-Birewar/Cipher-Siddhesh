"""Multimodal voice transcription & synthesis abstraction with graceful fallback."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(slots=True)
class TranscriptionResult:
    available: bool
    transcript: str = ""
    detected_language: str = "English"
    confidence: float = 0.0
    provider: str = "none"
    error: str | None = None


class STTProvider(Protocol):
    async def transcribe(self, audio_bytes: bytes, mime_type: str, language_hint: str) -> TranscriptionResult:
        ...


class VoiceService:
    """Routes audio bytes to configured STT/TTS providers without fabricating output."""

    def __init__(
        self,
        *,
        stt_provider_name: str = "none",
        stt_provider: STTProvider | None = None,
    ) -> None:
        self._stt_provider_name = (stt_provider_name or "none").lower()
        self._stt_provider = stt_provider

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        mime_type: str = "audio/ogg",
        language_hint: str = "English",
    ) -> TranscriptionResult:
        if self._stt_provider is not None:
            try:
                return await self._stt_provider.transcribe(audio_bytes, mime_type, language_hint)
            except Exception as exc:
                return TranscriptionResult(
                    available=False,
                    provider=self._stt_provider_name,
                    error=str(exc),
                )

        # No external STT provider configured in this environment
        return TranscriptionResult(
            available=False,
            provider=self._stt_provider_name,
            error="No speech-to-text provider is configured.",
        )
