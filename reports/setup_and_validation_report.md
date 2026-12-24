# CIPHER Independent Machine Setup & Validation Report

- **Date:** 2026-12-21
- **Workspace Location:** `C:\CIPHER-Contributor-Workspaces\contrib-20261221\CIPHER_Unofficial`
- **Drive Rationale:** `D:` had only `2.54 GB` free; `C:` had `134.22 GB` free. Created a new isolated workspace without modifying `C:\Users\verni\CSE AIML\CIPHER-Agentic` or `C:\Users\verni\CSE AIML\CIPHER-Integrated-Agentic-Final`.
- **Remote:** `https://github.com/Vernit185/CIPHER_Unofficial.git` (single-branch clone of `main` only)
- **Cloned `main` Commit SHA:** `42fd2f37d64e9582ebe1b2587217c1d6e3690ff6`
- **Baseline Ancestor Checks:** `3ed73f7` (`True`), `42fd2f3` (`True`)
- **Feature Branch Created:** `contrib/contrib-20261221-setup-validation` (branched cleanly from `main`, no commits pushed)
- **Outstanding `Frontend` Branch Commits:** `2684718`, `5dc6729`, `69d2de5` — intentionally **not** cherry-picked.

---

## 1. Installed Software & Tool Versions

| Tool | Version / Path | Status |
|---|---|---|
| Git | `2.54.0.windows.1` | Installed |
| Git LFS | `3.7.1` (`windows/amd64`) | Initialized; all 7 PDF assets downloaded |
| Python (backend `.venv`) | `3.11.2` (`py -3.11 -m venv .venv`) | Created & installed (`requirements.txt` + `pyarrow 26.0.1` + `altcha 2.6.0`) |
| Python (system) | `3.11`, `3.13.1`, `3.14.3` | Available |
| Node.js | `v24.12.0` | Installed |
| npm | `11.6.2` | Installed |
| Ollama | `0.40.25` | Running on `127.0.0.1:11434` |
| OPA | `1.4.2` (`app\policy\.bin\opa.exe`, `101,845,340` bytes, `windows/amd64`, Rego v1) | Verified |
| Tesseract | Not installed | Not found on `PATH`; `glm-ocr:latest` is available in Ollama |

---

## 2. Git LFS Assets Verified

All 7 tracked PDF files under `cipher-frontend-portal/PDFS/` are downloaded as actual binaries (not pointer files) via `git lfs ls-files -l`:

1. `CIPHER - Case Memory Engineering Specification - Illustrated Edition.pdf` (`446f0a44...`)
2. `CIPHER_Dataset_Directory.pdf` (`2376daf2...`)
3. `CIPHER_Intake_Agent_Complete_Technical_Architecture (1).pdf` (`05a952a7...`)
4. `CIPHER_Notification_Communication_Automation_Architecture_v1.pdf` (`bd2277e2...`)
5. `CIPHER_Policy_Enforcement_Specification.pdf` (`6e416c82...`)
6. `CIPHER_V1_Architecture.pdf` (`9714806a...`)
7. `F-W-T.pdf` (`82432ea0...`)

---

## 3. Ollama AI Models & BGE-M3 Digest Parity

| Model | Full Digest (`/api/tags`) | Size (bytes) | Role |
|---|---|---|---|
| `bge-m3:latest` | `7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab` | `1,157,672,605` | Canonical Case Memory embedding model (pulled) |
| `qwen3:8b` | `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41` | `5,225,388,164` | Offline grievance-processing LLM (already cached) |
| `glm-ocr:latest` | `89d735dd9c07791953756edd275e5501464df61288b1cd5486c5c50c8c058b32` | `2,655,025,740` | Document OCR model (already cached) |
| `nomic-embed-text:latest` | `0a109f422b47e3a30ba2b10eca18548e944e8a23073ee3f3e947efcf3c45e59f` | `274,302,450` | Pre-existing on machine; **NOT** used for Case Memory |

- **Embedding Parity Status:** `REQUIRES OWNER VERIFICATION` — the cloned repository contains no full canonical `bge-m3` SHA-256 digest (only the prefix `7907646426070047` matches our local digest `7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab`).
- **Sample Probe (`OllamaEmbedClient`):**
  - Dimension: `1024`
  - Raw L2 norm: `1.0`, Post-`l2_normalize`: `1.0`
  - `INGESTION_VERSION`: `"4.1.0"` confirmed in `app/case_memory/crosswalk.py`
  - `format_pgvector()`: 8-decimal formatting confirmed
  - **Code observation:** `OllamaEmbedClient.inspect_model()` in `app/case_memory/pipeline.py:99` checks `info["details"]["digest"]` from `/api/show`, which is absent in Ollama 0.40.25, causing fallback to `modified_at` (`2026-12-21T12:15:10.4259551+05:30`). Use `/api/tags` to retrieve the true SHA-256 digest.

---

## 4. Canonical Corpus Verification

- **Path:** `Data/Data/real_world/v1/case_memory/case_memory_corpus.parquet`
- **Size:** `22,460,560` bytes (exact match)
- **SHA-256:** `f28e3f682f7b34709c5cfecb7835ec7d19a2aafc99f040c404ef978bf6feb4d0` (exact match)
- **Total Rows:** `99,214` (exact match)
  - `cipher_phase01_cybercrime`: `89,574`
  - `safecity_multilabel`: `8,897`
  - `indian_cyber_scam_hinglish`: `743`
- **Alembic Migrations Present:** `0001_initial_cipher_schema.py` through `0024_developer_observatory.py` (all 24 verified)

---

## 5. Build & Test Results

### Frontend (`cipher-frontend-portal/`)
- `npm ci`: **PASS** (`127` packages added in 38s; note 1 critical vulnerability reported by npm audit)
- `npm run typecheck` (`tsc --noEmit`): **PASS** (exit `0`)
- `npm run build` (`vite build`): **PASS** (exit `0`, `3,347` modules transformed in `2.62s`)

### OPA Policy Engine (`app/policy/`)
- `opa.exe check app/policy/policies --strict`: **PASS** (exit `0`)
- `opa.exe test -b app/policy/policies -v`: **PASS: 20/20** (note: `-b` bundle flag is required so `data.json` is loaded for `data.cipher_config.revision`)

### Backend Pytest (Offline Subset)
- Initial run of 6 core suites (`phase4`, `phase42`, `phase5`, `phase6`, `phase7_10`, `developer_observatory`): **42 passed, 2 skipped, 9 failed**
- Re-run of `tests/test_developer_observatory.py` with `OLLAMA_NUM_PARALLEL=1`: **7 passed, 1 failed** (the sole failure is the missing `app.storage` package below)
- `tests/test_migrations_and_integrity.py`: Collection error (`ModuleNotFoundError: No module named 'app.storage'`)

---

## 6. Genuine Repository Defects & Blockers Discovered

1. **Missing `app/storage/` package in `main` (`.gitignore:30`):** Unanchored `storage/` rule excluded `app/storage/` from Git. A clean clone raises `ModuleNotFoundError: No module named 'app.storage'` when importing `app.main` (via `app/evidence/service.py:13`) and `app/intake/portal_service.py:44`. **Blocker for starting FastAPI backend and running `app.main`-based tests.**
2. **Missing entries in `requirements.txt`:** Both `pyarrow` (used by `app/case_memory/pipeline.py` and `prepare_case_memory_embeddings.py`) and `altcha` (used by `app/citizen/portal_auth.py:11`) are omitted from `requirements.txt`. Both were installed manually into `.venv` (`pyarrow 26.0.1`, `altcha 2.6.0`).
3. **Host env var conflict (`OLLAMA_NUM_PARALLEL=4`):** Host machine sets `OLLAMA_NUM_PARALLEL=4`, which fails `Settings` validation (`le=2`). Override with `OLLAMA_NUM_PARALLEL=1` in local `.env` / shell.
4. **Windows CRLF SHA-256 mismatch in `test_india_policy_reference_library_and_59_subcategory_matrix`:** `d75dc519...` vs expected `1fffff0f...` (likely line-ending normalization on Windows checkout).
5. **Legacy startup script:** `scripts/start_cipher_local.ps1` targets the legacy n8n-sole-backend (`127.0.0.1:5678`) and Next.js `frontend/` (`127.0.0.1:3000`) rather than FastAPI + `cipher-frontend-portal/` Vite. It was **not** executed.
6. **External credentials & isolated DB not provisioned (NOT fabricated or copied from owner):**
   - No `.env` created with owner secrets.
   - No isolated development Supabase project provisioned (`SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY`, `MASTER_DATABASE_URL`, `MASTER_DATABASE_URL_DIRECT`).
   - No authorized `SARVAM_LLM_API_KEY` or developer auth credentials configured.
   - Full Case Memory ingestion (69,793 production documents/embeddings), Alembic migrations (`0001`–`0024`), live provider checks (Sarvam `sarvam-105b-conversations`), and the 24-scenario E2E browser matrix **cannot run** until the isolated DB, credentials, and `app/storage/` blocker are resolved.
   - Full canonical `bge-m3:latest` digest parity remains **`REQUIRES OWNER VERIFICATION`**.
