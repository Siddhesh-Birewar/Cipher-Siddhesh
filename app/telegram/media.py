"""Secure media validation and download helpers for Telegram attachments."""

import logging
import re
import uuid
from pathlib import Path

from app.telegram.client import TelegramClient
from app.telegram.parser import ParsedMedia

logger = logging.getLogger(__name__)

ALLOWED_MIME_TYPES: dict[str, set[str]] = {
    "photo": {"image/jpeg", "image/png", "image/webp"},
    "document": {"application/pdf", "image/jpeg", "image/png"},
    "voice": {"audio/ogg", "audio/mpeg", "audio/mp4", "audio/wav", "audio/x-wav"},
    "audio": {"audio/ogg", "audio/mpeg", "audio/mp4", "audio/wav", "audio/x-wav"},
    "video": {"video/mp4", "video/quicktime", "video/webm"},
}

ALLOWED_EXTENSIONS: dict[str, set[str]] = {
    "photo": {".jpg", ".jpeg", ".png", ".webp"},
    "document": {".pdf", ".jpg", ".jpeg", ".png"},
    "voice": {".ogg", ".oga", ".mp3", ".m4a", ".wav"},
    "audio": {".ogg", ".oga", ".mp3", ".m4a", ".wav"},
    "video": {".mp4", ".mov", ".webm"},
}


class MediaValidationError(ValueError):
    """Raised when an incoming media attachment fails security or size validation."""


def sanitize_filename(filename: str | None, fallback_ext: str = ".bin") -> str:
    raw_name = Path(filename or f"file{fallback_ext}").name
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", raw_name).strip("._")
    if not safe:
        safe = f"attachment{fallback_ext}"
    return safe[:120]


def validate_media_metadata(media: ParsedMedia, max_size_bytes: int) -> None:
    """Validate media size, MIME type, and file extension before downloading."""
    if media.file_size is not None and media.file_size > max_size_bytes:
        raise MediaValidationError(
            f"Attachment exceeds maximum allowed size ({max_size_bytes} bytes)."
        )

    allowed_mimes = ALLOWED_MIME_TYPES.get(media.media_type, set())
    if media.mime_type and media.mime_type.lower() not in allowed_mimes:
        raise MediaValidationError(
            f"Unsupported MIME type '{media.mime_type}' for {media.media_type}."
        )

    if media.file_name:
        ext = Path(media.file_name).suffix.lower()
        allowed_exts = ALLOWED_EXTENSIONS.get(media.media_type, set())
        if ext and ext not in allowed_exts:
            raise MediaValidationError(
                f"Unsupported file extension '{ext}' for {media.media_type}."
            )


async def download_media_bytes(
    *,
    client: TelegramClient,
    media: ParsedMedia,
    max_size_bytes: int,
) -> tuple[bytes, str, str]:
    """Validate and download Telegram media bytes without writing directly to public paths.

    Returns:
        (content_bytes, sanitized_filename, detected_mime_type)
    """
    validate_media_metadata(media, max_size_bytes)

    file_meta = await client.get_file(media.file_id)
    remote_size = file_meta.get("file_size")
    if isinstance(remote_size, int) and remote_size > max_size_bytes:
        raise MediaValidationError(
            f"Attachment exceeds maximum allowed size ({max_size_bytes} bytes)."
        )

    remote_path = str(file_meta["file_path"])
    content = await client.download_file(remote_path)
    if len(content) > max_size_bytes:
        raise MediaValidationError(
            f"Downloaded attachment exceeds maximum allowed size ({max_size_bytes} bytes)."
        )

    ext = Path(remote_path).suffix.lower() or ".bin"
    safe_name = sanitize_filename(media.file_name, ext)
    mime = media.mime_type or "application/octet-stream"
    return content, safe_name, mime


async def download_media_securely(
    *,
    client: TelegramClient,
    media: ParsedMedia,
    storage_dir: str,
    max_size_bytes: int,
) -> str:
    """Legacy local-path download helper preserved for backward compatibility."""
    content, safe_name, _ = await download_media_bytes(
        client=client,
        media=media,
        max_size_bytes=max_size_bytes,
    )
    unique_name = f"{uuid.uuid4().hex[:12]}_{safe_name}"
    base_dir = Path(storage_dir).resolve()
    base_dir.mkdir(parents=True, exist_ok=True)
    target_path = (base_dir / unique_name).resolve()
    if target_path.parent != base_dir:
        raise MediaValidationError("Invalid resolved media path.")
    target_path.write_bytes(content)
    return str(target_path)
