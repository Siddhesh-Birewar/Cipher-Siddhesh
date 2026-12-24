"""Attachment validation, signature inspection, and private Supabase storage ingestion."""

import hashlib
import os
import re

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.models import GmailAttachmentRecord, GmailMessageRecord
from app.evidence.service import EvidenceQuarantineError, EvidenceService
from app.gmail.client import GmailAPIClient
from app.gmail.exceptions import GmailAttachmentRejectedError
from app.gmail.parser import ParsedAttachmentMeta, decode_base64url_bytes

_EXECUTABLE_PREFIXES = (
    b"MZ",        # Windows PE/EXE/DLL
    b"\x7fELF",   # Linux ELF
    b"\xfe\xed\xfa",  # Mach-O
    b"\xcf\xfa\xed\xfe",  # Mach-O 64
    b"#!",        # Shebang script
)

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_attachment_filename(filename: str) -> str:
    base = os.path.basename(filename.strip()) or "attachment.bin"
    cleaned = _SAFE_FILENAME_RE.sub("_", base)
    return cleaned[:180] or "attachment.bin"


def validate_attachment_bytes(data: bytes, mime_type: str, max_bytes: int) -> str:
    """Validate size and file signature; return normalized evidence_type."""
    if not data:
        raise GmailAttachmentRejectedError("Attachment is empty.")
    if len(data) > max_bytes:
        raise GmailAttachmentRejectedError(
            f"Attachment exceeds maximum allowed size ({len(data)} > {max_bytes} bytes)."
        )
    for prefix in _EXECUTABLE_PREFIXES:
        if data.startswith(prefix):
            raise GmailAttachmentRejectedError("Executable or script attachment rejected.")

    normalized_mime = (mime_type or "application/octet-stream").lower()

    if data.startswith(b"%PDF-"):
        return "document"
    if data.startswith(b"\x89PNG\r\n\x1a\n") or data.startswith(b"\xff\xd8\xff") or data.startswith(b"GIF8"):
        return "image"
    if data.startswith(b"RIFF") and b"WEBP" in data[:16]:
        return "image"
    if data.startswith(b"PK\x03\x04"):
        return "document"
    if data.startswith(b"ID3") or data[:2] in (b"\xff\xfb", b"\xff\xf3") or data.startswith(b"OggS") or data.startswith(b"RIFF"):
        return "audio"
    if b"ftyp" in data[4:12]:
        return "video" if normalized_mime.startswith("video/") else "audio"

    if normalized_mime.startswith("text/") or normalized_mime in {"application/json", "application/csv"}:
        if b"\x00" in data:
            raise GmailAttachmentRejectedError("Binary NUL bytes found in text attachment.")
        return "document"

    if normalized_mime.startswith("image/"):
        return "image"
    if normalized_mime.startswith("audio/"):
        return "audio"
    if normalized_mime.startswith("video/"):
        return "video"
    if normalized_mime in {"application/pdf", "application/msword"} or "officedocument" in normalized_mime:
        return "document"

    raise GmailAttachmentRejectedError(f"Unsupported or unrecognized attachment signature ({normalized_mime}).")


async def ingest_gmail_attachments(
    session: AsyncSession,
    *,
    settings: Settings,
    gmail_client: GmailAPIClient,
    evidence_service: EvidenceService,
    gmail_message: GmailMessageRecord,
    parsed_attachments: list[ParsedAttachmentMeta],
    conversation_id: str,
    draft_id: str,
    access_token: str | None,
) -> list[GmailAttachmentRecord]:
    """Download, validate, and store Gmail attachments into private CIPHER evidence storage."""
    records: list[GmailAttachmentRecord] = []
    for meta in parsed_attachments:
        safe_name = sanitize_attachment_filename(meta.filename)
        att_record = GmailAttachmentRecord(
            gmail_message_id_fk=gmail_message.id,
            gmail_attachment_id=meta.attachment_id or safe_name,
            filename=safe_name,
            mime_type=meta.mime_type,
            size_bytes=meta.size_bytes,
            storage_status="PENDING",
        )
        session.add(att_record)
        await session.flush()

        try:
            if meta.inline_data_b64:
                raw_bytes = decode_base64url_bytes(meta.inline_data_b64)
            elif meta.attachment_id and access_token:
                raw_bytes = await gmail_client.get_attachment(
                    access_token=access_token,
                    message_id=gmail_message.gmail_message_id,
                    attachment_id=meta.attachment_id,
                )
            else:
                raise GmailAttachmentRejectedError("Missing attachment payload or OAuth access token.")

            att_record.size_bytes = len(raw_bytes)
            att_record.sha256 = hashlib.sha256(raw_bytes).hexdigest()

            evidence_type = validate_attachment_bytes(
                raw_bytes,
                mime_type=meta.mime_type,
                max_bytes=settings.gmail_max_attachment_bytes,
            )

            ev_record = await evidence_service.ingest_evidence(
                session,
                conversation_id=conversation_id,
                draft_id=draft_id,
                evidence_type=evidence_type,
                original_filename=safe_name,
                mime_type=meta.mime_type,
                data=raw_bytes,
                uploaded_by_ref=gmail_message.sender_email or "gmail_unverified_sender",
                access_scope="intake_officer",
            )
            att_record.evidence_id = ev_record.evidence_id
            att_record.storage_object_key = ev_record.storage_object_key
            att_record.storage_status = "STORED"
        except (GmailAttachmentRejectedError, EvidenceQuarantineError) as exc:
            att_record.storage_status = "REJECTED"
            att_record.error_details = str(exc)
        except Exception as exc:
            att_record.storage_status = "FAILED"
            att_record.error_details = str(exc)

        await session.flush()
        records.append(att_record)

    return records
