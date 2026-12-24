"""Local faster-whisper Small Multilingual CPU INT8 speech-to-text service."""

import asyncio
import logging
import os
import tempfile
from pathlib import Path

from app.intake.voice import TranscriptionResult

logger = logging.getLogger(__name__)


class WhisperSmallService:
    """Offline multilingual STT using faster-whisper 'small' on CPU INT8."""

    def __init__(
        self,
        *,
        model_name: str = "small",
        device: str = "cpu",
        compute_type: str = "int8",
        cpu_threads: int = 4,
        vad_filter: bool = True,
        download_dir: str = "./models/whisper",
    ) -> None:
        if model_name.strip() != "small":
            raise ValueError("Only multilingual 'small' Whisper model is permitted.")
        self._model_name = "small"
        self._device = device
        self._compute_type = compute_type
        self._cpu_threads = cpu_threads
        self._vad_filter = vad_filter
        self._download_dir = str(Path(download_dir))
        self._model = None

    def is_cached_locally(self) -> bool:
        root = Path(self._download_dir)
        return root.exists() and any(root.rglob("model.bin"))

    def _get_or_load_model(self):
        if self._model is not None:
            return self._model
        from faster_whisper import WhisperModel

        Path(self._download_dir).mkdir(parents=True, exist_ok=True)
        local_only = self.is_cached_locally()
        self._model = WhisperModel(
            self._model_name,
            device=self._device,
            compute_type=self._compute_type,
            cpu_threads=self._cpu_threads,
            download_root=self._download_dir,
            local_files_only=local_only,
        )
        return self._model

    def _transcribe_sync(self, audio_bytes: bytes, suffix: str, language_hint: str) -> TranscriptionResult:
        model = self._get_or_load_model()
        tmp_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                tmp.write(audio_bytes)
                tmp.flush()
                tmp_path = tmp.name
            segments, info = model.transcribe(
                tmp_path,
                beam_size=1,
                vad_filter=self._vad_filter,
                without_timestamps=True,
                condition_on_previous_text=False,
            )
            text_parts = [seg.text.strip() for seg in segments if seg.text and seg.text.strip()]
            transcript = " ".join(text_parts).strip()
            lang = getattr(info, "language", None) or language_hint
            prob = float(getattr(info, "language_probability", 0.0) or 0.0)
            return TranscriptionResult(
                available=bool(transcript),
                transcript=transcript,
                detected_language=str(lang),
                confidence=round(prob, 3),
                provider="faster-whisper-small-int8",
                error=None if transcript else "No speech detected in audio.",
            )
        finally:
            if tmp_path:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    async def transcribe(
        self,
        audio_bytes: bytes,
        mime_type: str = "audio/ogg",
        language_hint: str = "English",
    ) -> TranscriptionResult:
        mime_lower = (mime_type or "").lower()
        if "webm" in mime_lower:
            suffix = ".webm"
        elif "ogg" in mime_lower:
            suffix = ".ogg"
        elif "wav" in mime_lower:
            suffix = ".wav"
        elif "mp4" in mime_lower or "m4a" in mime_lower:
            suffix = ".mp4"
        else:
            suffix = ".mp3"
        try:
            return await asyncio.to_thread(self._transcribe_sync, audio_bytes, suffix, language_hint)
        except Exception as exc:
            logger.warning("Whisper Small transcription failed: %s", exc)
            return TranscriptionResult(
                available=False,
                provider="faster-whisper-small-int8",
                error=str(exc),
            )
