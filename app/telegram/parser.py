"""Parser for incoming Telegram Update payloads (messages and callback queries)."""

from dataclasses import dataclass
from typing import Any, Literal


@dataclass(slots=True)
class ParsedMedia:
    media_type: Literal["photo", "document", "voice", "audio", "video"]
    file_id: str
    file_unique_id: str | None
    mime_type: str | None
    file_name: str | None
    file_size: int | None


@dataclass(slots=True)
class ParsedTelegramUpdate:
    update_id: int
    telegram_user_id: int | None
    telegram_chat_id: int
    message_id: int | None
    message_type: Literal[
        "text", "command", "callback_query", "photo", "document", "voice", "audio", "video", "unknown"
    ]
    text: str
    command: str | None
    command_args: str | None
    callback_query_id: str | None = None
    callback_data: str | None = None
    media: ParsedMedia | None = None


def _extract_command(text: str) -> tuple[str | None, str | None]:
    stripped = text.strip()
    if not stripped.startswith("/"):
        return None, None
    parts = stripped.split(maxsplit=1)
    cmd_token = parts[0].lower()
    if "@" in cmd_token:
        cmd_token = cmd_token.split("@", 1)[0]
    args = parts[1].strip() if len(parts) > 1 else None
    return cmd_token, args


def parse_telegram_update(raw: dict[str, Any]) -> ParsedTelegramUpdate | None:
    """Parse a raw Telegram Update dict into a structured ParsedTelegramUpdate."""
    update_id = raw.get("update_id")
    if not isinstance(update_id, int):
        return None

    # Handle inline keyboard button clicks
    cq = raw.get("callback_query")
    if isinstance(cq, dict):
        cq_id = cq.get("id")
        cq_data = cq.get("data")
        cq_from = cq.get("from")
        cq_msg = cq.get("message")
        if (
            isinstance(cq_id, str)
            and isinstance(cq_data, str)
            and isinstance(cq_msg, dict)
            and isinstance(cq_msg.get("chat"), dict)
            and isinstance(cq_msg["chat"].get("id"), int)
        ):
            user_id = (
                cq_from.get("id")
                if isinstance(cq_from, dict) and isinstance(cq_from.get("id"), int)
                else None
            )
            return ParsedTelegramUpdate(
                update_id=update_id,
                telegram_user_id=user_id,
                telegram_chat_id=cq_msg["chat"]["id"],
                message_id=cq_msg.get("message_id") if isinstance(cq_msg.get("message_id"), int) else None,
                message_type="callback_query",
                text=cq_data,
                command=None,
                command_args=None,
                callback_query_id=cq_id,
                callback_data=cq_data,
                media=None,
            )

    message = raw.get("message") or raw.get("edited_message")
    if not isinstance(message, dict):
        return None

    chat = message.get("chat")
    if not isinstance(chat, dict) or not isinstance(chat.get("id"), int):
        return None

    from_user = message.get("from")
    user_id = from_user.get("id") if isinstance(from_user, dict) and isinstance(from_user.get("id"), int) else None
    chat_id = chat["id"]
    message_id = message.get("message_id") if isinstance(message.get("message_id"), int) else None

    raw_text = message.get("text") or message.get("caption") or ""
    if not isinstance(raw_text, str):
        raw_text = ""

    command, command_args = _extract_command(raw_text) if message.get("text") else (None, None)

    media: ParsedMedia | None = None
    message_type: Literal[
        "text", "command", "callback_query", "photo", "document", "voice", "audio", "video", "unknown"
    ] = "unknown"

    if command:
        message_type = "command"
    elif isinstance(message.get("photo"), list) and message["photo"]:
        largest = message["photo"][-1]
        if isinstance(largest, dict) and isinstance(largest.get("file_id"), str):
            message_type = "photo"
            media = ParsedMedia(
                media_type="photo",
                file_id=largest["file_id"],
                file_unique_id=largest.get("file_unique_id"),
                mime_type="image/jpeg",
                file_name=f"{largest.get('file_unique_id') or 'photo'}.jpg",
                file_size=largest.get("file_size"),
            )
    elif isinstance(message.get("document"), dict):
        doc = message["document"]
        if isinstance(doc.get("file_id"), str):
            message_type = "document"
            media = ParsedMedia(
                media_type="document",
                file_id=doc["file_id"],
                file_unique_id=doc.get("file_unique_id"),
                mime_type=doc.get("mime_type"),
                file_name=doc.get("file_name") or "document.pdf",
                file_size=doc.get("file_size"),
            )
    elif isinstance(message.get("voice"), dict):
        voice = message["voice"]
        if isinstance(voice.get("file_id"), str):
            message_type = "voice"
            media = ParsedMedia(
                media_type="voice",
                file_id=voice["file_id"],
                file_unique_id=voice.get("file_unique_id"),
                mime_type=voice.get("mime_type") or "audio/ogg",
                file_name=f"{voice.get('file_unique_id') or 'voice'}.ogg",
                file_size=voice.get("file_size"),
            )
    elif isinstance(message.get("audio"), dict):
        audio = message["audio"]
        if isinstance(audio.get("file_id"), str):
            message_type = "audio"
            media = ParsedMedia(
                media_type="audio",
                file_id=audio["file_id"],
                file_unique_id=audio.get("file_unique_id"),
                mime_type=audio.get("mime_type") or "audio/mpeg",
                file_name=audio.get("file_name") or f"{audio.get('file_unique_id') or 'audio'}.mp3",
                file_size=audio.get("file_size"),
            )
    elif isinstance(message.get("video"), dict):
        video = message["video"]
        if isinstance(video.get("file_id"), str):
            message_type = "video"
            media = ParsedMedia(
                media_type="video",
                file_id=video["file_id"],
                file_unique_id=video.get("file_unique_id"),
                mime_type=video.get("mime_type") or "video/mp4",
                file_name=video.get("file_name") or f"{video.get('file_unique_id') or 'video'}.mp4",
                file_size=video.get("file_size"),
            )
    elif raw_text.strip():
        message_type = "text"

    return ParsedTelegramUpdate(
        update_id=update_id,
        telegram_user_id=user_id,
        telegram_chat_id=chat_id,
        message_id=message_id,
        message_type=message_type,
        text=raw_text.strip(),
        command=command,
        command_args=command_args,
        media=media,
    )
