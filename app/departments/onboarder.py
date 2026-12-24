"""Plug-and-Play Department Onboarder with schema validation, SOP PDF extraction, and audit logging."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import DepartmentRegistryRecord
from app.governance.security import record_audit_event

ClearanceLevel = Literal[
    "STANDARD",
    "RESTRICTED_WOMEN_SAFETY",
    "RESTRICTED_CHILD_SAFETY",
    "RESTRICTED_HIGH_SENSITIVITY",
]

ALLOWED_CLEARANCE_LEVELS: tuple[ClearanceLevel, ...] = (
    "STANDARD",
    "RESTRICTED_WOMEN_SAFETY",
    "RESTRICTED_CHILD_SAFETY",
    "RESTRICTED_HIGH_SENSITIVITY",
)


class DepartmentConfigPayload(BaseModel):
    """Validated JSON configuration schema for modular department onboarding."""

    department_id: str = Field(min_length=2, max_length=64)
    display_name: str = Field(min_length=2, max_length=160)
    clearance_level: ClearanceLevel = "STANDARD"
    intake_fields: list[Any] = Field(default_factory=list)
    tier1_hard_overrides: list[Any] = Field(default_factory=list)
    default_sla_hours: int = Field(default=72, ge=1, le=8760)
    roles: list[str] = Field(default_factory=list)

    @field_validator("department_id", mode="before")
    @classmethod
    def _normalize_department_id(cls, value: Any) -> str:
        raw = str(value or "").strip().upper()
        norm = re.sub(r"[^A-Z0-9_]+", "_", raw).strip("_")
        if len(norm) < 2:
            raise ValueError("department_id must contain at least 2 alphanumeric/underscore characters.")
        return norm

    @field_validator("display_name", mode="before")
    @classmethod
    def _normalize_display_name(cls, value: Any) -> str:
        clean = str(value or "").strip()
        if len(clean) < 2:
            raise ValueError("display_name must be at least 2 characters.")
        return clean

    @field_validator("roles", mode="before")
    @classmethod
    def _normalize_roles(cls, value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(r).strip() for r in value if r is not None and str(r).strip()]


def _extract_pdf_text_best_effort(sop_bytes: bytes) -> tuple[str, str]:
    """Extract PDF text via PyMuPDF (fitz) when installed; fail gracefully otherwise."""
    try:
        import fitz  # type: ignore[import-untyped]
    except ImportError:
        return "", "pymupdf_unavailable_metadata_only"

    try:
        doc = fitz.open(stream=sop_bytes, filetype="pdf")
        try:
            text_parts = [page.get_text("text") or "" for page in doc]
        finally:
            doc.close()
        return "\n".join(text_parts).strip(), "pymupdf"
    except Exception:
        return "", "pdf_parse_fallback_metadata_only"


def _chunk_sop_text(text: str, *, chunk_size: int = 1000, overlap: int = 120) -> list[str]:
    clean = re.sub(r"\s+", " ", text or "").strip()
    if not clean:
        return []
    chunks: list[str] = []
    start = 0
    step = max(1, chunk_size - overlap)
    while start < len(clean):
        chunks.append(clean[start : start + chunk_size].strip())
        if start + chunk_size >= len(clean):
            break
        start += step
    return [c for c in chunks if c]


def _serialize_department_record(
    rec: DepartmentRegistryRecord,
    *,
    sop_chunk_count: int | None = None,
    evidence_sha256: str | None = None,
) -> dict[str, Any]:
    cfg = rec.config_json if isinstance(rec.config_json, dict) else {}
    sop_meta = cfg.get("sop_metadata") if isinstance(cfg.get("sop_metadata"), dict) else {}
    if sop_chunk_count is None:
        raw_chunks = cfg.get("sop_chunks")
        sop_chunk_count = len(raw_chunks) if isinstance(raw_chunks, list) else int(sop_meta.get("chunk_count") or 0)
    if evidence_sha256 is None:
        evidence_sha256 = sop_meta.get("evidence_sha256")
    return {
        "department_id": rec.department_id,
        "display_name": rec.display_name,
        "clearance_level": rec.clearance_level,
        "config_json": cfg,
        "sop_doc_ids": list(rec.sop_doc_ids) if isinstance(rec.sop_doc_ids, list) else [],
        "sop_chunk_count": int(sop_chunk_count or 0),
        "evidence_sha256": evidence_sha256,
        "is_active": bool(rec.is_active),
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
        "updated_at": rec.updated_at.isoformat() if rec.updated_at else None,
    }


async def list_departments(session: AsyncSession) -> list[dict[str, Any]]:
    """Return all modular onboarded departments ordered by department_id."""
    rows = (
        await session.execute(
            select(DepartmentRegistryRecord).order_by(DepartmentRegistryRecord.department_id.asc())
        )
    ).scalars().all()
    return [_serialize_department_record(r) for r in rows]


async def onboard_department(
    session: AsyncSession,
    config: DepartmentConfigPayload,
    *,
    sop_filename: str | None = None,
    sop_bytes: bytes | None = None,
    sop_files: list[tuple[str, bytes]] | None = None,
    actor_id: str = "admin",
) -> dict[str, Any]:
    """Upsert a department into departments_registry, index SOP metadata/chunks, and record audit event.

    Supports single (`sop_filename`/`sop_bytes`) or multiple (`sop_files`) SOP PDF uploads and
    preserves prior SOP chunks/documents on subsequent updates. SOP chunks and metadata stay strictly
    isolated inside `departments_registry` under the target `department_id` and never touch
    `CHILD_SAFETY` or `case_memory_*` tables.
    """
    now_utc = datetime.now(timezone.utc)
    dept_id = config.department_id

    files_to_process: list[tuple[str, bytes]] = []
    if sop_bytes is not None and len(sop_bytes) > 0:
        files_to_process.append((sop_filename or "sop.pdf", sop_bytes))
    for fname, fbytes in sop_files or []:
        if fbytes:
            files_to_process.append((fname or "sop.pdf", fbytes))

    new_doc_ids: list[str] = []
    new_chunks_meta: list[dict[str, Any]] = []
    new_file_records: list[dict[str, Any]] = []
    latest_sha256: str | None = None
    latest_filename: str | None = None
    latest_extraction_mode = "none"

    for fname, fbytes in files_to_process:
        sop_sha256 = hashlib.sha256(fbytes).hexdigest()
        latest_sha256 = sop_sha256
        latest_filename = fname
        extracted_text, extraction_mode = _extract_pdf_text_best_effort(fbytes)
        latest_extraction_mode = extraction_mode
        text_chunks = _chunk_sop_text(extracted_text)
        short_hash = sop_sha256[:12]

        file_chunk_count = 0
        if text_chunks:
            for idx, chunk in enumerate(text_chunks):
                doc_id = f"SOP-{dept_id}-{short_hash}-c{idx}"
                new_doc_ids.append(doc_id)
                new_chunks_meta.append(
                    {
                        "doc_id": doc_id,
                        "department_id": dept_id,
                        "filename": fname,
                        "chunk_index": idx,
                        "evidence_sha256": sop_sha256,
                        "char_count": len(chunk),
                        "text_preview": chunk[:240],
                    }
                )
                file_chunk_count += 1
        else:
            doc_id = f"SOP-{dept_id}-{short_hash}"
            new_doc_ids.append(doc_id)
            new_chunks_meta.append(
                {
                    "doc_id": doc_id,
                    "department_id": dept_id,
                    "filename": fname,
                    "chunk_index": 0,
                    "evidence_sha256": sop_sha256,
                    "char_count": 0,
                    "text_preview": "",
                    "extraction_mode": extraction_mode,
                }
            )
            file_chunk_count = 1

        new_file_records.append(
            {
                "filename": fname,
                "evidence_sha256": sop_sha256,
                "extraction_mode": extraction_mode,
                "chunk_count": file_chunk_count,
                "uploaded_at": now_utc.isoformat(),
            }
        )

    existing = await session.get(DepartmentRegistryRecord, dept_id)
    prev_doc_ids: list[str] = (
        list(existing.sop_doc_ids)
        if existing is not None and isinstance(existing.sop_doc_ids, list)
        else []
    )
    prev_cfg = existing.config_json if existing is not None and isinstance(existing.config_json, dict) else {}
    prev_chunks = prev_cfg.get("sop_chunks") if isinstance(prev_cfg.get("sop_chunks"), list) else []
    prev_files = prev_cfg.get("sop_files") if isinstance(prev_cfg.get("sop_files"), list) else []

    merged_doc_ids = list(dict.fromkeys([*prev_doc_ids, *new_doc_ids]))
    seen_chunk_ids = {str(c.get("doc_id")) for c in prev_chunks if isinstance(c, dict) and c.get("doc_id")}
    merged_chunks = [*prev_chunks, *[c for c in new_chunks_meta if c["doc_id"] not in seen_chunk_ids]]
    seen_file_hashes = {
        str(f.get("evidence_sha256")) for f in prev_files if isinstance(f, dict) and f.get("evidence_sha256")
    }
    merged_files = [*prev_files, *[f for f in new_file_records if f["evidence_sha256"] not in seen_file_hashes]]

    stored_config: dict[str, Any] = {
        "department_id": dept_id,
        "display_name": config.display_name,
        "clearance_level": config.clearance_level,
        "intake_fields": list(config.intake_fields),
        "tier1_hard_overrides": list(config.tier1_hard_overrides),
        "default_sla_hours": config.default_sla_hours,
        "roles": list(config.roles),
    }
    if latest_sha256 is not None:
        stored_config["sop_metadata"] = {
            "filename": latest_filename or "sop.pdf",
            "evidence_sha256": latest_sha256,
            "extraction_mode": latest_extraction_mode,
            "chunk_count": len(merged_chunks),
            "uploaded_at": now_utc.isoformat(),
        }
        stored_config["sop_chunks"] = merged_chunks
        stored_config["sop_files"] = merged_files
    else:
        if "sop_metadata" in prev_cfg:
            stored_config["sop_metadata"] = prev_cfg["sop_metadata"]
        if prev_chunks:
            stored_config["sop_chunks"] = prev_chunks
        if prev_files:
            stored_config["sop_files"] = prev_files

    if existing is None:
        rec = DepartmentRegistryRecord(
            department_id=dept_id,
            display_name=config.display_name,
            clearance_level=config.clearance_level,
            config_json=stored_config,
            sop_doc_ids=merged_doc_ids,
            is_active=True,
            created_at=now_utc,
            updated_at=now_utc,
        )
        session.add(rec)
    else:
        rec = existing
        rec.display_name = config.display_name
        rec.clearance_level = config.clearance_level
        rec.config_json = stored_config
        rec.sop_doc_ids = merged_doc_ids
        rec.is_active = True
        rec.updated_at = now_utc

    await session.flush()
    await record_audit_event(
        session,
        event_type="department_onboarded",
        actor_ref=actor_id,
        details={
            "department_id": dept_id,
            "display_name": config.display_name,
            "clearance_level": config.clearance_level,
            "default_sla_hours": config.default_sla_hours,
            "sop_filename": latest_filename,
            "sop_files_count": len(files_to_process),
            "evidence_sha256": latest_sha256,
            "sop_chunk_count": len(new_chunks_meta),
            "sop_doc_ids": new_doc_ids,
        },
    )
    await session.commit()
    await session.refresh(rec)
    return _serialize_department_record(
        rec,
        sop_chunk_count=len(merged_chunks) if files_to_process else None,
        evidence_sha256=latest_sha256,
    )
