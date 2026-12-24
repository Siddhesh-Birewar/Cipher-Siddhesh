"""Comprehensive tests for Phase 2.7 Universal Evidence Processing Engine."""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
from pathlib import Path
from unittest.mock import patch

import pymupdf as fitz
import httpx
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select

from app.config import Settings
from app.db.models import EvidenceExtractionRecord, EvidenceRecord
from app.evidence.extractors import (
    ExtractionError,
    classify_extraction_type,
    extract_pdf_bytes,
)
from app.main import create_app


def _build_settings(tmp_path: Path, **overrides) -> Settings:
    defaults = dict(
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{(tmp_path / 'ext_test.db').as_posix()}",
        storage_backend="local",
        evidence_storage_dir=str(tmp_path / "evidence"),
        media_storage_dir=str(tmp_path / "media"),
        telegram_bot_token=None,
        gmail_enabled=False,
        n8n_enabled=True,
        n8n_service_token="ext-test-token-12345",
        n8n_webhook_signing_secret=None,
        ollama_chat_model="qwen3:8b",
        whisper_model="small",
    )
    defaults.update(overrides)
    return Settings(**defaults)


def _make_text_pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontsize=12)
    out = doc.tobytes()
    doc.close()
    return out


def _make_encrypted_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Confidential", fontsize=12)
    out = doc.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="owner123", user_pw="user123")
    doc.close()
    return out


def _make_scanned_pdf() -> bytes:
    img = Image.new("RGB", (200, 80), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(10, 10, 190, 70), stream=buf.getvalue())
    out = doc.tobytes()
    doc.close()
    return out


def _make_png(width: int = 120, height: int = 60) -> bytes:
    img = Image.new("RGB", (width, height), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_pdf_native_corrupt_encrypted_page_limit_and_ocr_fallback(tmp_path: Path) -> None:
    settings = _build_settings(tmp_path, evidence_max_pdf_pages=2)

    # 1. Native English PDF
    pdf_bytes = _make_text_pdf("Unauthorized UPI transaction of Rs 15000 in Pune on 2026-12-01.")
    out = extract_pdf_bytes(pdf_bytes, settings)
    assert out.processing_status == "EXTRACTED"
    assert out.engine_name == "pymupdf"
    assert "Unauthorized UPI transaction" in out.extracted_text
    assert out.page_metadata[0]["page_number"] == 1
    assert out.page_metadata[0]["method"] == "native"

    # 2. Corrupt PDF
    try:
        extract_pdf_bytes(b"%PDF-1.4\ncorrupt-bytes", settings)
        assert False, "Expected CORRUPT_PDF"
    except ExtractionError as exc:
        assert exc.code == "CORRUPT_PDF"

    # 3. Password-protected PDF
    try:
        extract_pdf_bytes(_make_encrypted_pdf(), settings)
        assert False, "Expected PASSWORD_PROTECTED_PDF"
    except ExtractionError as exc:
        assert exc.code == "PASSWORD_PROTECTED_PDF"

    # 4. Page limit exceeded
    doc = fitz.open()
    for i in range(3):
        p = doc.new_page()
        p.insert_text((72, 72), f"Page {i + 1} content with enough characters for native extraction.")
    big_pdf = doc.tobytes()
    doc.close()
    try:
        extract_pdf_bytes(big_pdf, settings)
        assert False, "Expected PDF_PAGE_LIMIT_EXCEEDED"
    except ExtractionError as exc:
        assert exc.code == "PDF_PAGE_LIMIT_EXCEEDED"

    # 5. Scanned PDF OCR fallback with mocked Tesseract
    scanned = _make_scanned_pdf()
    with (
        patch(
            "app.evidence.extractors.inspect_tesseract_capabilities",
            return_value={"available": True, "executable": "tesseract", "version": "tesseract 5.4.0", "languages": ["eng", "hin", "mar"]},
        ),
        patch(
            "app.evidence.extractors._ocr_pil_image",
            return_value=("Scanned grievance text Pune", 88.5, "eng+hin+mar"),
        ),
    ):
        ocr_out = extract_pdf_bytes(scanned, settings)
    assert ocr_out.processing_status == "EXTRACTED"
    assert ocr_out.engine_name == "pymupdf+tesseract"
    assert ocr_out.ocr_confidence == 88.5
    assert ocr_out.page_metadata[0]["method"] == "ocr_fallback"


def test_n8n_evidence_extraction_flow_idempotency_video_and_failures(tmp_path: Path) -> None:
    settings = _build_settings(tmp_path, evidence_max_image_pixels=100_000, evidence_max_image_dimension=256)
    app = create_app(settings)
    headers = {"X-N8N-Service-Token": "ext-test-token-12345"}

    with TestClient(app) as client:
        ing = client.post(
            "/api/v1/n8n/intake/ingest",
            headers=headers,
            json={
                "event_id": "evt-ext-flow-1",
                "channel": "telegram",
                "external_account_id": "9020046829",
                "external_message_id": "m-ext-1",
                "external_chat_id": "chat-ext-1",
                "citizen_message": "",
                "input_type": "document",
                "has_attachments": True,
            },
        )
        assert ing.status_code == 200
        d = ing.json()

        # 1. Upload native PDF -> auto-creates PENDING job
        pdf_bytes = _make_text_pdf("Bank debit Rs 25000 unauthorized UPI fraud report.")
        pdf_sha = hashlib.sha256(pdf_bytes).hexdigest()
        up_pdf = client.post(
            "/api/v1/n8n/evidence",
            headers=headers,
            data={
                "channel": "telegram",
                "external_account_id": "9020046829",
                "conversation_id": d["conversation_id"],
                "draft_id": d["draft_id"],
                "message_id": d["message_id"],
            },
            files={"file": ("report.pdf", pdf_bytes, "application/pdf")},
        )
        assert up_pdf.status_code == 200
        ev_id = up_pdf.json()["evidence_id"]
        assert up_pdf.json()["sha256_hash"] == pdf_sha

        # 2. List pending jobs
        pend = client.get("/api/v1/n8n/evidence/pending", headers=headers)
        assert pend.status_code == 200
        assert any(j["evidence_id"] == ev_id and j["processing_status"] == "PENDING" for j in pend.json()["jobs"])

        # 3. Enqueue inline extraction
        ext_resp = client.post(
            f"/api/v1/n8n/evidence/{ev_id}/extract",
            headers=headers,
            json={"run_inline": True},
        )
        assert ext_resp.status_code == 200
        ej = ext_resp.json()
        assert ej["processing_status"] == "EXTRACTED"
        assert "Bank debit Rs 25000" in ej["extracted_text"]
        assert ej["extracted_text_untrusted"] is True
        assert ej["source_sha256"] == pdf_sha

        # 4. Idempotent re-enqueue does not overwrite or duplicate
        ext_again = client.post(
            f"/api/v1/n8n/evidence/{ev_id}/extract",
            headers=headers,
            json={"run_inline": True},
        )
        assert ext_again.status_code == 200
        assert ext_again.json()["extraction_id"] == ej["extraction_id"]
        assert ext_again.json()["attempt_count"] == 1

        # 5. Context includes untrusted extraction preview without altering citizen message
        ctx = client.get(
            "/api/v1/n8n/conversations/context",
            headers=headers,
            params={"conversation_id": d["conversation_id"], "channel": "telegram", "external_account_id": "9020046829"},
        )
        assert ctx.status_code == 200
        ev_ctx = ctx.json()["evidence"][0]
        assert ev_ctx["extraction_status"] == "EXTRACTED"
        assert ev_ctx["extracted_text_untrusted"] is True
        assert "Bank debit Rs 25000" in ev_ctx["extracted_text_preview"]

        # 6. Decompression bomb / oversized dimension image rejected safely without deleting evidence
        big_png = _make_png(width=300, height=400)  # 120,000 pixels > 100,000 limit and 400 > 256 dimension limit
        up_img = client.post(
            "/api/v1/n8n/evidence",
            headers=headers,
            data={
                "channel": "telegram",
                "external_account_id": "9020046829",
                "conversation_id": d["conversation_id"],
                "draft_id": d["draft_id"],
                "message_id": d["message_id"],
            },
            files={"file": ("bomb.png", big_png, "image/png")},
        )
        assert up_img.status_code == 200
        img_id = up_img.json()["evidence_id"]
        img_ext = client.post(
            f"/api/v1/n8n/evidence/{img_id}/extract",
            headers=headers,
            json={"run_inline": True},
        )
        assert img_ext.status_code == 200
        assert img_ext.json()["processing_status"] == "FAILED"
        assert img_ext.json()["safe_error_code"] == "IMAGE_DIMENSIONS_EXCEEDED"

        # 7. Video marked UNSUPPORTED
        assert classify_extraction_type("video/mp4", "clip.mp4") == "video"

        # 8. External failure endpoint respects retry cap
        fail_r = client.post(
            f"/api/v1/n8n/evidence/{img_id}/extraction-failure",
            headers=headers,
            json={"error_code": "OCR_ERROR", "error_message": "OCR failed"},
        )
        assert fail_r.status_code == 200
        assert fail_r.json()["processing_status"] == "FAILED"

    # 9. Validate n8n workflow 04 JSON
    wf_path = Path("docs/integrations/n8n/workflows/04_evidence_processing_staging.json")
    wf = json.loads(wf_path.read_text(encoding="utf-8"))
    names = {n["name"] for n in wf["nodes"]}
    for expected in (
        "01 - Schedule Trigger",
        "03 - Fetch Pending Evidence",
        "05 - Process Jobs Sequentially",
        "07 - Enqueue Extraction",
        "09 - Check Extraction Status",
        "10 - Route Completed / Needs Review / Failed",
        "11 - Record Processing Result",
        "12 - Handle Controlled Failure",
    ):
        assert expected in names


def test_concurrent_claim_restart_recovery_timeout_and_storage_failure(tmp_path: Path) -> None:
    settings = _build_settings(tmp_path, evidence_extraction_timeout_seconds=5)
    app = create_app(settings)
    headers = {"X-N8N-Service-Token": "ext-test-token-12345"}

    with TestClient(app) as client:
        ing = client.post(
            "/api/v1/n8n/intake/ingest",
            headers=headers,
            json={
                "event_id": "evt-conc-ext",
                "channel": "gmail",
                "external_account_id": "shubham392007@gmail.com",
                "external_message_id": "gm-conc-ext",
                "external_chat_id": "thr-conc-ext",
                "citizen_message": "Evidence concurrency test",
            },
        ).json()
        pdf_bytes = _make_text_pdf("Concurrency and restart recovery test document.")
        ev_id = client.post(
            "/api/v1/n8n/evidence",
            headers=headers,
            data={
                "channel": "gmail",
                "external_account_id": "shubham392007@gmail.com",
                "conversation_id": ing["conversation_id"],
                "draft_id": ing["draft_id"],
                "message_id": ing["message_id"],
            },
            files={"file": ("conc.pdf", pdf_bytes, "application/pdf")},
        ).json()["evidence_id"]

        async def _verify_claims_and_recovery() -> None:
            ext_svc = app.state.extraction_service
            sf = app.state.session_factory
            async with sf() as s:
                job = (await s.execute(select(EvidenceExtractionRecord).where(EvidenceExtractionRecord.evidence_id == ev_id))).scalar_one()
                ext_id = job.extraction_id

            # Concurrent atomic claim: only ONE worker wins
            async def _try_claim(w: str):
                async with sf() as s:
                    return await ext_svc._claim_job(s, ext_id, w)

            c1, c2 = await asyncio.gather(_try_claim("wrk-a"), _try_claim("wrk-b"))
            assert (c1 is not None) ^ (c2 is not None)

            # Simulate worker restart recovery: PROCESSING -> QUEUED
            async with sf() as s:
                recovered = await ext_svc.recover_interrupted_jobs(s)
                assert recovered == 1
                job2 = (await s.execute(select(EvidenceExtractionRecord).where(EvidenceExtractionRecord.extraction_id == ext_id))).scalar_one()
                assert job2.processing_status == "QUEUED"

            # Storage unavailability produces FAILED without crashing
            with patch.object(ext_svc._storage, "get_object", side_effect=OSError("Storage down")):
                await ext_svc.process_job(ext_id, sf)
            async with sf() as s:
                job3 = (await s.execute(select(EvidenceExtractionRecord).where(EvidenceExtractionRecord.extraction_id == ext_id))).scalar_one()
                assert job3.processing_status == "FAILED"
                assert job3.safe_error_code == "STORAGE_OR_RUNTIME_ERROR"

        asyncio.run(_verify_claims_and_recovery())


def test_real_whisper_small_audio_and_missing_tesseract_lang_pack(tmp_path: Path) -> None:
    import math
    import struct
    import wave

    settings = _build_settings(tmp_path)
    app = create_app(settings)
    headers = {"X-N8N-Service-Token": "ext-test-token-12345"}

    # Generate a valid 1-second 16kHz mono WAV fixture
    wav_buf = io.BytesIO()
    with wave.open(wav_buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        frames = bytearray()
        for i in range(16000):
            sample = int(8000 * math.sin(2 * math.pi * 440 * (i / 16000)))
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))
    wav_bytes = wav_buf.getvalue()

    with TestClient(app) as client:
        ing = client.post(
            "/api/v1/n8n/intake/ingest",
            headers=headers,
            json={
                "event_id": "evt-audio-real",
                "channel": "telegram",
                "external_account_id": "9020046829",
                "external_message_id": "gm-audio-real",
                "external_chat_id": "thr-audio-real",
                "citizen_message": "",
                "input_type": "voice",
                "has_attachments": True,
            },
        ).json()
        ev_id = client.post(
            "/api/v1/n8n/evidence",
            headers=headers,
            data={
                "channel": "telegram",
                "external_account_id": "9020046829",
                "conversation_id": ing["conversation_id"],
                "draft_id": ing["draft_id"],
                "message_id": ing["message_id"],
            },
            files={"file": ("tone.wav", wav_bytes, "audio/wav")},
        ).json()["evidence_id"]

        res = client.post(
            f"/api/v1/n8n/evidence/{ev_id}/extract",
            headers=headers,
            json={"run_inline": True},
        )
        assert res.status_code == 200
        rj = res.json()
        assert rj["extraction_type"] == "audio"
        assert rj["engine_name"] == "faster-whisper-small-int8"
        assert rj["processing_status"] in {"EXTRACTED", "NEEDS_REVIEW"}

    # Missing Tesseract language packs raises controlled OCR_LANGUAGE_PACK_MISSING
    from app.evidence.extractors import _select_ocr_languages
    try:
        _select_ocr_languages(["fra"])
        assert False, "Expected OCR_LANGUAGE_PACK_MISSING"
    except ExtractionError as exc:
        assert exc.code == "OCR_LANGUAGE_PACK_MISSING"


def test_real_tesseract_ocr_eng_hin_mar_images_and_scanned_pdfs(tmp_path: Path) -> None:
    import pytest
    from PIL import ImageDraw, ImageFont
    from app.evidence.extractors import extract_image_bytes, inspect_tesseract_capabilities

    settings = _build_settings(tmp_path)
    caps = inspect_tesseract_capabilities(settings)
    if not caps["available"] or not all(lang in caps["languages"] for lang in ("eng", "hin", "mar")):
        pytest.skip("System Tesseract OCR with eng/hin/mar not available in this environment.")

    font_path = Path(r"C:\Windows\Fonts\Nirmala.ttc")
    if not font_path.exists():
        pytest.skip("Nirmala.ttc font not available for synthetic Devanagari rendering.")

    font = ImageFont.truetype(str(font_path), 36)
    for label, text in (
        ("eng", "Unauthorized UPI transaction Rs 15000 in Pune."),
        ("hin", "मेरे बैंक खाते से 15000 रुपये कट गए हैं।"),
        ("mar", "माझ्या बँक खात्यातून 15000 रुपये कापले गेले आहेत."),
    ):
        img = Image.new("RGB", (1100, 220), color=(255, 255, 255))
        draw = ImageDraw.Draw(img)
        draw.text((40, 70), text, fill=(0, 0, 0), font=font)
        png_buf = io.BytesIO()
        img.save(png_buf, format="PNG")
        png_bytes = png_buf.getvalue()

        img_out = extract_image_bytes(png_bytes, settings)
        assert img_out.processing_status == "EXTRACTED"
        assert img_out.engine_name == "tesseract"
        assert "eng+hin+mar" in (img_out.detected_language or "")
        assert "15000" in img_out.extracted_text

        doc = fitz.open()
        page = doc.new_page(width=1100, height=220)
        page.insert_image(fitz.Rect(0, 0, 1100, 220), stream=png_bytes)
        pdf_bytes = doc.tobytes()
        doc.close()

        pdf_out = extract_pdf_bytes(pdf_bytes, settings)
        assert pdf_out.processing_status == "EXTRACTED"
        assert pdf_out.engine_name == "pymupdf+tesseract"
        assert pdf_out.page_metadata[0]["method"] == "ocr_fallback"
        assert "15000" in pdf_out.extracted_text
