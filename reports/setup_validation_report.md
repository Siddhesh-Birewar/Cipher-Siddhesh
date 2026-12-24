# CIPHER — Independent Setup & Validation Report

**Generated:** 2026-12-21  
**Workspace:** `e:\Projects\CIpher unofficial` (reused as requested — no re-clone performed)  
**Branch / Commit:** `main` at `42fd2f3` (contains `3ed73f7` and `42fd2f3`; clean working tree)  
**Remote:** `https://github.com/Vernit185/CIPHER_Unofficial.git`

> **Note:** Per contributor rules, the three outstanding `Frontend` branch commits (`2684718`, `5dc6729`, `69d2de5`) were **not** cherry-picked, and no commits or pushes were made to `main`.

---

## 1. Installed Software & Versions

| Component | Version / Status | Location / Notes |
|---|---|---|
| Python (`.venv`) | `3.12.16` (via `uv`) | `.venv\Scripts\python.exe` (102 packages from `requirements.txt` + `pyarrow==26.0.1`) |
| Node.js | `v26.15.0` | System |
| npm | `11.21.3` | Invoke via `npm.cmd` (PowerShell blocks `npm.ps1`) |
| Git LFS | `3.8.1` (`windows amd64`) | All **7/7** PDFs under `cipher-frontend-portal/PDFS/` verified as real PDFs (not pointers) |
| OPA | `1.4.2` (`windows/amd64`, Rego v1) | `app/policy/.bin/opa.exe` (`101,845,340` bytes) |
| Ollama | `0.40.24` | Running on `http://127.0.0.1:11434` |
| Tesseract OCR | **Not installed** | Optional unless OCR path is explicitly needed |
| n8n | **Not started** (kept optional) | `N8N_ENABLED=false` in `.env` |

---

## 2. Downloaded Ollama Models & Digests

| Model Tag | Size (Bytes) | Size (GB) | Full SHA-256 Digest |
|---|---:|---:|---|
| `qwen3:8b` | `5,225,388,164` | `4.87 GB` | `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41` |
| `bge-m3:latest` | `1,157,672,605` | `1.08 GB` | `7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab` |

- **Exact BGE-M3 Canonical Digest Parity:** `REQUIRES OWNER VERIFICATION` — `Data/Data/real_world/v1/case_memory/phase4_exports/ingestion_summary.json` records `"embedding_model": "bge-m3"` and `"embedding_dimension": 1024`, but omits the full 64-hex model digest. Our local digest matches the previously reported prefix `7907646426070047...`.
- **Live `/api/embed` Probe (`bge-m3:latest`):** `HTTP 200`, `DIM = 1024`, `L2_NORM = 1.00000007`.

---

## 3. Canonical Case Memory Corpus Verification

- **Source file:** `Data/Data/real_world/v1/case_memory/case_memory_corpus.parquet`
- **Byte size:** `22,460,560` bytes (exact match)
- **SHA-256:** `f28e3f682f7b34709c5cfecb7835ec7d19a2aafc99f040c404ef978bf6feb4d0` (exact match)
- **Ingestion version:** `INGESTION_VERSION = "4.1.0"` (verified in `app/case_memory/crosswalk.py`)
- **Total source rows:** `99,214` (verified via `pyarrow`)
  - `cipher_phase01_cybercrime`: `89,574`
  - `safecity_multilabel`: `8,897`
  - `indian_cyber_scam_hinglish`: `743`
- **Canonical manifest unique document counts (`manifest.json`):**
  - `unique_canonical_documents`: `99,086` (`128` duplicate source rows accounted for)
  - Production eligible (`69,793` total):
    - `cipher_cybercrime_memory`: `21,620`
    - `cipher_online_fraud_memory`: `38,586`
    - `cipher_women_safety_restricted_memory`: `8,844`
    - `cipher_hinglish_scam_positive_aux`: `633`
    - `cipher_hinglish_benign_negative_eval`: `110`
  - Isolated evaluation / holdout:
    - `cipher_case_memory_validation`: `7,424`
    - `cipher_case_memory_holdout`: `21,869`
  - `child_safety_count`: `0` (`NO_CORPUS_AVAILABLE`)
- **Code review verified:** `app/case_memory/pipeline.py` preserves `OllamaEmbedClient`, `/api/embed`, `l2_normalize()`, 8-decimal `format_pgvector()`, portable `CIPHER_CASE_MEMORY_PARQUET_PATH` & `CIPHER_CASE_MEMORY_EXPORT_DIR`, and `EMBED_ELIGIBLE_COLLECTIONS` (excludes validation, holdout, unmapped, and Child Safety).
- **Full DB ingestion:** **Not run** (see blocker #3 below — isolated development Supabase DB not yet provided).

---

## 4. Verification Results

| Check | Status | Details |
|---|---|---|
| OPA Rego unit tests (`opa test -b app/policy/policies -v`) | **PASS** | `20/20` passed |
| `cipher-frontend-portal` `npm audit fix` | **PASS** | Resolved `cross-spawn` critical advisory — **`0` vulnerabilities** |
| `cipher-frontend-portal` `npm run typecheck` | **PASS** | Zero TypeScript errors |
| `cipher-frontend-portal` `npm run build` | **PASS** | Built in `1.87s` (zero `__dirname` warnings; chunk > `500 kB` notice only) |
| `bge-m3:latest` `/api/embed` probe | **PASS** | `HTTP 200`, `1024` dims, `L2_NORM = 1.00000007` |
| Canonical `OllamaEmbedClient` probe | **PASS** | `DIM: 1024`, `L2_NORM: 1.0`, 8-decimal pgvector formatting |
| Backend import (`python -c "import app.main"`) | **PASS** | Restored `app/storage/` & installed `altcha==2.6.0` |
| Backend unit/integration suite (8 SQLite/local modules) | **PASS** | **`456 passed, 1 warning in 27.15s`** |
| Alembic migrations / Case Memory DB ingestion / E2E 24-scenario matrix | **BLOCKED (Safety Gate)** | `.env` targets `APP_ENV=production` with `STORAGE_BACKEND=supabase`, `GMAIL_ENABLED=true`, `WHATSAPP_ENABLED=true`, `TELEGRAM_MODE=polling` |

---

## 5. Fixes Applied on Branch `contrib/adwait-setup-validation`

- **[.gitignore](file:///e:/Projects/CIpher%20unofficial/.gitignore):** Anchored `/storage/`, `/models/`, and `/logs/` so `app/storage/` is properly tracked by Git.
- **`app/storage/`:** Restored `__init__.py`, `base.py` (`PrivateObjectStorage`), `local_private.py` (`LocalPrivateStorage` with path-traversal protection + HMAC signed URLs), and `supabase_storage.py` (`SupabaseStorageAdapter` & `SupabaseStorageError`).
- **[requirements.txt](file:///e:/Projects/CIpher%20unofficial/requirements.txt):** Added `altcha>=1.0.0` and `pyarrow>=18.0.0` (installed `altcha==2.6.0` and `pyarrow==26.0.1`).
- **[.env.example](file:///e:/Projects/CIpher%20unofficial/.env.example):** Deduplicated `OLLAMA_BASE_URL` and `SARVAM_LLM_API_KEY`; documented `PORTAL_BASE_URL`, `CORS_ALLOWED_ORIGINS`, and `ALTCHA_HMAC_KEY`.
- **[.env.production.example](file:///e:/Projects/CIpher%20unofficial/.env.production.example):** Fixed typo `thecoresapi@gmail.com` → `thecoresapiens@gmail.com`.
- **[cipher-frontend-portal/vite.config.ts](file:///e:/Projects/CIpher%20unofficial/cipher-frontend-portal/vite.config.ts):** Replaced `__dirname` with `import.meta.dirname`, moved default dev/preview port to `5173` (no collision with FastAPI `8443`), and pointed `/api` proxy to `process.env.CIPHER_BACKEND_ORIGIN || 'http://127.0.0.1:8443'`.
- **[cipher-frontend-portal/package-lock.json](file:///e:/Projects/CIpher%20unofficial/cipher-frontend-portal/package-lock.json):** Updated via `npm audit fix` (`0` vulnerabilities).

---

## 6. Remaining Owner-Only / External Blockers

1. **Isolated Development Database Required:** The uploaded `.env` is configured with `APP_ENV=production` and live Supabase/Gmail/WhatsApp/Telegram flags. Per safety rules, no migrations (`0001`–`0024`), embedding ingestion, synthetic grievance submissions, or admin mutations were executed against it. An isolated development Supabase project is required to run full backend/E2E verification.
2. **Missing Developer Observatory & Optional Keys in `.env`:** `CIPHER_DEVELOPER_USERNAME`, `CIPHER_DEVELOPER_PASSWORD_HASH`, `CIPHER_DEVELOPER_SESSION_SECRET`, `CIPHER_DEVELOPER_SESSION_TTL_SECONDS`, `SUPABASE_STORAGE_*_BUCKET`, `OLLAMA_MODEL`, `OLLAMA_VISION_MODEL`, `SARVAM_API_KEY`, and `LANGSMITH_*`.
3. **`REQUIRES OWNER VERIFICATION`:** Full canonical 64-hex SHA-256 digest of `bge-m3:latest` is not recorded in committed manifests (local digest matches reported prefix `7907646426070047...`).
4. **Optional / Deferred:** `glm-ocr:latest`, Tesseract OCR, and Whisper model download (only needed for OCR/voice flows); large-file/branch-cleanup decisions (`app/policy/.bin/opa.exe`, `Data/` corpus in plain Git, 5 orphan branch families, retiring legacy `frontend/` Next.js app).
