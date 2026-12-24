# CIPHER — Universal Evidence Processing Engine Setup (Phase 2.7)

## 1. Architecture & Safety Boundaries
- **Authoritative Backend:** FastAPI (`app/evidence/extractors.py`, `app/evidence/extraction_service.py`) owns evidence access, extraction execution, SHA-256 verification, and database persistence.
- **Orchestrator:** n8n (`04 - CIPHER Evidence Processing - Staging`) polls pending jobs on a schedule, enqueues extraction sequentially, checks status, and records controlled failures via authenticated `/api/v1/n8n/evidence/*` endpoints.
- **Immutability & Untrusted Content:** Original evidence files in private storage (`cipher-evidence` / `./storage/n8n_staging_evidence`) and `sha256_hash` are never modified. Extracted text is stored separately in `evidence_extractions` (`extracted_text_untrusted=true`), never overwrites citizen messages, and is never fed into Sarvam as citizen-authored text.

---

## 2. Verified Engines, Paths, Versions & Limits
- **Tesseract OCR (`UB-Mannheim.TesseractOCR`):**
  - Executable: `C:\Program Files\Tesseract-OCR\tesseract.exe` (`tesseract v5.4.0.20240606`)
  - Tessdata Directory: `./storage/tessdata` (`TESSDATA_DIR=./storage/tessdata`, `TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe`)
  - Verified Language Packs: `eng`, `hin`, `mar` (`tesseract --tessdata-dir ".\storage\tessdata" --list-langs`)
- **Python Dependencies (`.venv`, recorded in `requirements.txt`):**
  - `pymupdf 2.2` (`pymupdf>=2.2.0`)
  - `pytesseract 0.3.13` (`pytesseract>=0.3.13`)
  - `pillow 13.0.0` (`pillow>=13.0.0`)
  - `faster-whisper 1.2.1` (`faster-whisper>=1.1.0`)
- **PDF (`application/pdf`):** `PyMuPDF` (`pymupdf 2.2`) native page-by-page extraction with `Tesseract OCR` fallback on pages with `<20` non-whitespace characters. Rejects encrypted/password-protected PDFs (`PASSWORD_PROTECTED_PDF`), corrupt PDFs (`CORRUPT_PDF`), and PDFs exceeding `EVIDENCE_MAX_PDF_PAGES` (`50`).
- **Images (`image/png`, `image/jpeg`, `image/webp`, `image/tiff`, `image/bmp`):** `Pillow` + `Tesseract OCR` (`eng+hin+mar`). Enforces `EVIDENCE_MAX_IMAGE_PIXELS` (`40,000,000`) and `EVIDENCE_MAX_IMAGE_DIMENSION` (`10,000`) to block decompression bombs (`DECOMPRESSION_BOMB` / `IMAGE_DIMENSIONS_EXCEEDED`).
- **Audio (`audio/ogg`, `audio/opus`, `audio/mpeg`, `audio/wav`, etc.):** Reuses `WhisperSmallService` (`faster-whisper` `small`, CPU `int8`, `cpu_threads=4`, `vad_filter=true`, cached in `./models/whisper`) with a dedicated `asyncio.Semaphore(1)` concurrency cap and `EVIDENCE_MAX_AUDIO_SECONDS` (`600s`). Preserves segments, timestamps, detected language, and `language_probability`.
- **Video / Other:** Marked `UNSUPPORTED` (`UNSUPPORTED_MEDIA_TYPE`).
- **Global Limits:** `22 MiB` max upload (`N8N_MAX_REQUEST_BYTES`), `120s` per-job timeout (`EVIDENCE_EXTRACTION_TIMEOUT_SECONDS`), `2` max concurrent extraction jobs (`EVIDENCE_MAX_CONCURRENT_JOBS`), `3` max retry attempts (`EVIDENCE_MAX_RETRY_ATTEMPTS`).

### Reproducible Verification Commands
```powershell
& "C:\Program Files\Tesseract-OCR\tesseract.exe" --tessdata-dir ".\storage\tessdata" --list-langs
.\.venv\Scripts\python.exe -m pytest -v tests/test_evidence_extraction.py
.\.venv\Scripts\python.exe -m pytest -v
```

---

## 3. Extraction States & Idempotency
- **States:** `PENDING`, `QUEUED`, `PROCESSING`, `EXTRACTED`, `NEEDS_REVIEW`, `FAILED`, `UNSUPPORTED`.
- **Idempotency Key:** `{evidence_id}:{source_sha256}:{pipeline_version}` in `evidence_extractions` (`0010_evidence_extractions`).
- **Restart Recovery:** On FastAPI startup, any interrupted `PROCESSING` jobs are reset to `QUEUED` (or `FAILED` if retry limit reached).

---

## 4. Authenticated n8n Endpoints (`/api/v1/n8n/*`)
All endpoints require `X-N8N-Service-Token` + canonical HMAC headers (`X-N8N-Timestamp`, `X-N8N-Signature`):
- `GET /api/v1/n8n/evidence/pending?limit=10`
- `POST /api/v1/n8n/evidence/{evidence_id}/extract` (`{"run_inline": true|false}`)
- `GET /api/v1/n8n/evidence/{evidence_id}/extraction`
- `POST /api/v1/n8n/evidence/{evidence_id}/extraction-failure`

---

## 5. n8n Workflow (`04 - CIPHER Evidence Processing - Staging`)
- Export: [04_evidence_processing_staging.json](file:///D:/CIPHER%20-%20Agentic%20AI/docs/integrations/n8n/workflows/04_evidence_processing_staging.json)
- Runs `01 - Schedule Trigger` (every 1 minute) → `03 - Fetch Pending Evidence` → `04 - Validate and Split Extraction Jobs` → `05 - Process Jobs Sequentially` → `07 - Enqueue Extraction` → `09 - Check Extraction Status` → `10 - Route Completed / Needs Review / Failed` → `11 - Record Processing Result` / `12 - Handle Controlled Failure`.
