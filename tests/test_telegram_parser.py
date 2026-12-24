"""Unit tests for Telegram Update parser."""

from app.telegram.parser import parse_telegram_update


def test_parse_command_with_bot_mention() -> None:
    raw = {
        "update_id": 1001,
        "message": {
            "message_id": 10,
            "from": {"id": 555, "first_name": "Asha"},
            "chat": {"id": 555, "type": "private"},
            "text": "/start@CIPHER_Intake_Bot",
        },
    }
    parsed = parse_telegram_update(raw)
    assert parsed is not None
    assert parsed.update_id == 1001
    assert parsed.telegram_user_id == 555
    assert parsed.telegram_chat_id == 555
    assert parsed.message_type == "command"
    assert parsed.command == "/start"


def test_parse_photo_document_and_voice() -> None:
    photo_update = {
        "update_id": 1002,
        "message": {
            "message_id": 11,
            "from": {"id": 555},
            "chat": {"id": 555, "type": "private"},
            "caption": "Pothole near FC Road, Pune",
            "photo": [
                {"file_id": "small_id", "file_unique_id": "u_small", "file_size": 100},
                {"file_id": "large_id", "file_unique_id": "u_large", "file_size": 2048},
            ],
        },
    }
    p_photo = parse_telegram_update(photo_update)
    assert p_photo is not None
    assert p_photo.message_type == "photo"
    assert p_photo.media is not None
    assert p_photo.media.file_id == "large_id"
    assert p_photo.text == "Pothole near FC Road, Pune"

    doc_update = {
        "update_id": 1003,
        "message": {
            "message_id": 12,
            "from": {"id": 555},
            "chat": {"id": 555, "type": "private"},
            "document": {
                "file_id": "doc_id",
                "file_unique_id": "u_doc",
                "file_name": "complaint.pdf",
                "mime_type": "application/pdf",
                "file_size": 4096,
            },
        },
    }
    p_doc = parse_telegram_update(doc_update)
    assert p_doc is not None
    assert p_doc.message_type == "document"
    assert p_doc.media is not None
    assert p_doc.media.file_name == "complaint.pdf"
    assert p_doc.media.mime_type == "application/pdf"

    voice_update = {
        "update_id": 1004,
        "message": {
            "message_id": 13,
            "from": {"id": 555},
            "chat": {"id": 555, "type": "private"},
            "voice": {
                "file_id": "voice_id",
                "file_unique_id": "u_voice",
                "mime_type": "audio/ogg",
                "file_size": 3072,
            },
        },
    }
    p_voice = parse_telegram_update(voice_update)
    assert p_voice is not None
    assert p_voice.message_type == "voice"
    assert p_voice.media is not None
    assert p_voice.media.mime_type == "audio/ogg"
