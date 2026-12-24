"""Controlled local CLI entry point for n8n Execute Command evidence extraction (Phase 2.15)."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

from app.config import Settings
from app.evidence.extractors import (
    classify_extraction_type,
    extract_audio_bytes,
    extract_image_bytes,
    extract_pdf_bytes,
)

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{3,64}$")
_WHISPER_LOCK_NAME = ".cipher_whisper_inference.lock"


def _resolve_safe_file_path(raw_path: str, allowed_roots: list[Path]) -> Path:
    """Resolve a file path strictly inside configured storage roots; reject traversal."""
    candidate = Path(raw_path).resolve()
    if not candidate.exists() or not candidate.is_file():
        raise FileNotFoundError(f"Evidence file not found: {candidate.name}")
    for root in allowed_roots:
        resolved_root = root.resolve()
        try:
            candidate.relative_to(resolved_root)
            return candidate
        except ValueError:
            continue
    raise PermissionError("Access denied: file path is outside authorized CIPHER storage directories.")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


async def _run_extract(args: argparse.Namespace) -> dict[str, Any]:
    if not _SAFE_ID_RE.match(args.evidence_id):
        raise ValueError("Invalid evidence_id format.")

    cfg = Settings()
    allowed_roots = [
        Path(cfg.evidence_storage_dir),
        Path(cfg.media_storage_dir),
    ]
    if args.allow_temp_dir:
        allowed_roots.append(Path(args.allow_temp_dir))

    file_path = _resolve_safe_file_path(args.file_path, allowed_roots)
    actual_sha = _sha256_file(file_path)
    if args.expected_sha256 and actual_sha.lower() != args.expected_sha256.strip().lower():
        return {
            "evidence_id": args.evidence_id,
            "status": "FAILED",
            "safe_error_code": "SHA256_MISMATCH",
            "extracted_text_untrusted": True,
        }

    raw_bytes = file_path.read_bytes()
    mime = (args.mime_type or "").strip().lower()
    kind = classify_extraction_type(mime, file_path.name)

    if kind == "pdf":
        res = await asyncio.to_thread(extract_pdf_bytes, raw_bytes, cfg)
    elif kind == "image":
        res = await asyncio.to_thread(extract_image_bytes, raw_bytes, cfg)
    elif kind == "audio":
        from app.ai_runtime.whisper_service import WhisperSmallService

        whisper = WhisperSmallService(cfg)
        res = await asyncio.to_thread(
            extract_audio_bytes,
            raw_bytes,
            mime,
            file_path.name,
            cfg,
            whisper,
        )
    elif kind == "video":
        return {
            "evidence_id": args.evidence_id,
            "sha256": actual_sha,
            "status": "UNSUPPORTED",
            "safe_error_code": "VIDEO_EXTRACTION_UNSUPPORTED",
            "extracted_text_untrusted": True,
        }
    else:
        return {
            "evidence_id": args.evidence_id,
            "sha256": actual_sha,
            "status": "UNSUPPORTED",
            "safe_error_code": "UNSUPPORTED_MEDIA_TYPE",
            "extracted_text_untrusted": True,
        }

    return {
        "evidence_id": args.evidence_id,
        "sha256": actual_sha,
        "status": res.processing_status,
        "extraction_type": res.extraction_type,
        "engine": res.engine_name,
        "engine_version": res.engine_version,
        "detected_language": res.detected_language,
        "extracted_text": res.extracted_text,
        "extracted_text_untrusted": True,
        "page_metadata": res.page_metadata,
        "audio_segments": res.audio_segments,
        "ocr_confidence": res.ocr_confidence,
        "safe_error_code": res.safe_error_code,
    }


async def _run_extract_by_id(args: argparse.Namespace) -> dict[str, Any]:
    """Retrieve trusted metadata server-side for a single evidence_id and enforce local-only isolation."""
    if not _SAFE_ID_RE.match(args.evidence_id):
        raise ValueError("Invalid evidence_id format.")

    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    cfg = Settings()
    engine = create_async_engine(cfg.database_url)
    try:
        async with engine.connect() as conn:
            row = (
                await conn.execute(
                    text(
                        """
                        SELECT er.storage_object_key, er.detected_mime_type, er.sha256_hash,
                               COALESCE(ee.processing_mode, 'online') AS processing_mode
                        FROM public.evidence_records er
                        LEFT JOIN public.evidence_extractions ee ON ee.evidence_id = er.evidence_id
                        WHERE er.evidence_id = :eid
                        ORDER BY ee.created_at DESC NULLS LAST
                        LIMIT 1
                        """
                    ),
                    {"eid": args.evidence_id},
                )
            ).fetchone()
    finally:
        await engine.dispose()

    if not row:
        raise FileNotFoundError(f"Evidence record not found: {args.evidence_id}")

    storage_key, mime_type, expected_sha, proc_mode = row
    if str(proc_mode or "online").strip().lower() != "local":
        raise PermissionError(
            f"Channel/mode isolation violation: evidence {args.evidence_id} is '{proc_mode}', not 'local'."
        )

    args.file_path = str(storage_key)
    args.mime_type = str(mime_type or "")
    args.expected_sha256 = str(expected_sha or "")
    # Resolve storage_key relative to configured storage dirs if needed
    raw_p = Path(args.file_path)
    if not raw_p.is_absolute():
        candidate_priv = Path(cfg.evidence_storage_dir) / raw_p
        candidate_media = Path(cfg.media_storage_dir) / raw_p
        if candidate_priv.exists():
            args.file_path = str(candidate_priv)
        elif candidate_media.exists():
            args.file_path = str(candidate_media)
    return await _run_extract(args)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CIPHER Local Evidence Extraction CLI for n8n")
    parser.add_argument("--mode", choices=["extract", "extract-by-id", "verify-integrity"], default="extract")
    parser.add_argument("--evidence-id", required=True)
    parser.add_argument("--file-path", default="")
    parser.add_argument("--mime-type", default="")
    parser.add_argument("--expected-sha256", default="")
    parser.add_argument("--allow-temp-dir", default="")
    args = parser.parse_args(argv)

    try:
        if args.mode in {"extract", "verify-integrity"} and not args.file_path:
            raise ValueError("--file-path is required for extract and verify-integrity modes.")

        if args.mode == "verify-integrity":
            cfg = Settings()
            roots = [Path(cfg.evidence_storage_dir), Path(cfg.media_storage_dir)]
            if args.allow_temp_dir:
                roots.append(Path(args.allow_temp_dir))
            fp = _resolve_safe_file_path(args.file_path, roots)
            actual = _sha256_file(fp)
            ok = (not args.expected_sha256) or (actual.lower() == args.expected_sha256.strip().lower())
            print(json.dumps({"evidence_id": args.evidence_id, "sha256": actual, "integrity_ok": ok}))
            return 0 if ok else 2

        if args.mode == "extract-by-id":
            output = asyncio.run(_run_extract_by_id(args))
            print(json.dumps(output, ensure_ascii=False))
            return 0

        output = asyncio.run(_run_extract(args))
        print(json.dumps(output, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(
            json.dumps(
                {
                    "evidence_id": args.evidence_id,
                    "status": "FAILED",
                    "safe_error_code": type(exc).__name__.upper(),
                    "detail": str(exc)[:300],
                    "extracted_text_untrusted": True,
                }
            )
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
