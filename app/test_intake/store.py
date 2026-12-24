"""Isolated in-memory & local-staging store for /citizen/intake test sessions."""

import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.test_intake.schemas import (
    TestAttachmentItem,
    TestDiagnosticsEvent,
    TestSessionState,
)

_ALLOWED_TEST_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".pdf", ".mp3", ".wav", ".ogg", ".webm", ".mp4", ".doc", ".docx",
}
_MAX_TEST_FILE_BYTES = 15 * 1024 * 1024


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class TestSessionStore:
    """Keeps sample test sessions completely isolated from production tables & buckets."""

    def __init__(self, staging_root: str = "./storage/test_sessions") -> None:
        self._sessions: dict[str, TestSessionState] = {}
        self._draft_counter = 0
        self._staging_root = Path(staging_root).resolve()

    def create(
        self,
        *,
        selected_language: str,
        selected_language_code: str,
        taxonomy_configured: bool,
    ) -> TestSessionState:
        sid = f"tsess-{uuid.uuid4().hex[:12]}"
        state = TestSessionState(
            session_id=sid,
            selected_language=selected_language,
            selected_language_code=selected_language_code,
            stage="describe",
            taxonomy_configured=taxonomy_configured,
            events=[
                TestDiagnosticsEvent(
                    label=f"Test session created ({selected_language})",
                    kind="session",
                )
            ],
        )
        self._sessions[sid] = state
        return state

    def get(self, session_id: str) -> TestSessionState | None:
        return self._sessions.get(session_id)

    def next_test_reference(self) -> str:
        self._draft_counter += 1
        return f"TEST-CIPHER-{self._draft_counter:05d}"

    def stage_attachment(
        self,
        session_id: str,
        *,
        filename: str,
        mime_type: str,
        data: bytes,
    ) -> TestAttachmentItem:
        if not data:
            raise ValueError("Uploaded file is empty.")
        if len(data) > _MAX_TEST_FILE_BYTES:
            raise ValueError("File exceeds the 15 MB test portal limit.")

        raw_name = Path(filename or "attachment.bin").name
        ext = Path(raw_name).suffix.lower()
        if ext not in _ALLOWED_TEST_EXTENSIONS:
            raise ValueError(f"Unsupported file type '{ext}'.")

        safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", raw_name).strip("._") or f"file{ext}"
        att_id = f"att-{uuid.uuid4().hex[:10]}"

        target_dir = (self._staging_root / session_id).resolve()
        target_dir.mkdir(parents=True, exist_ok=True)
        target_file = (target_dir / f"{att_id}_{safe_name}").resolve()
        if target_file.parent != target_dir:
            raise ValueError("Invalid attachment path.")
        target_file.write_bytes(data)

        return TestAttachmentItem(
            attachment_id=att_id,
            filename=safe_name,
            mime_type=mime_type or "application/octet-stream",
            size_bytes=len(data),
            status="locally_staged",
        )

    def delete(self, session_id: str) -> bool:
        return self._sessions.pop(session_id, None) is not None
