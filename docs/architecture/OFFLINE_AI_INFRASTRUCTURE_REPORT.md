# CIPHER — Offline AI Infrastructure Setup, Repair & Integration Report

## 1. Hardware Inventory & Compatibility Assessment
- **Operating System:** Microsoft Windows 11 Home Single Language (`10.0.26300`, Build `26300`)
- **CPU:** 13th Gen Intel Core i5-13450HX (10 cores, 16 logical processors)
- **System RAM:** 23.71 GB total (~8.17 GB free during audit)
- **GPU:** NVIDIA GeForce RTX 4050 Laptop GPU (`6141 MiB` / ~6 GB VRAM, Driver `581.86`)
- **Disk Space:** `C:` 14.16 GB free (`259.58 GB` used); `D:` 163.59 GB free; `E:` 115.53 GB free
- **Python Environment:** Python `3.11.9` in `D:\CIPHER - Agentic AI\.venv`
- **PDF / OCR Tools:** `PyMuPDF` (`fitz`) installed; `tesseract` CLI not in `PATH` (`tesseract_available: false`), so `glm-ocr:latest` serves as the primary local OCR engine for scanned PDFs and images.

### Hardware Policy & Concurrency Decisions
- With **6 GB VRAM** on the RTX 4050, large models (`qwen3:8b` at ~5.9 GB in memory and `glm-ocr:latest` at ~3.77 GB VRAM with `num_ctx: 4096`) **cannot remain loaded simultaneously**.
- `InferenceScheduler` serializes inference (`ollama_num_parallel: 1`), and `OllamaQwenClient.ocr_image()` explicitly unloads `qwen3:8b` (`keep_alive: 0`) before invoking `glm-ocr:latest` (`keep_alive: "30s"`, `num_ctx: 4096`, `num_predict: 1024`).
- **`glm-4.7-flash` Decision:** Disabled (`ollama_glm_enabled = False`). Its ~19 GB Q4_K_M footprint and ~23 GB VRAM requirement exceed the 6 GB RTX 4050 VRAM and the 14.16 GB free space on `C:`. `qwen3:8b` remains the primary offline conversational model.

## 2. Local Model Inventory & Live Verification
- **Ollama Version:** `0.40.22` running locally on `http://127.0.0.1:11434`
- **Installed Models (`ollama list`):**
  1. `qwen3:8b` (`8.2B`, `Q4_K_M`, `5.2 GB` on disk): Verified `POST /api/chat` with `think: false`, `format: json` -> `200 OK`, clean JSON extraction (`category`, `location`, `summary`) with no `<think>` leakage.
  2. `nomic-embed-text:v1.5` (`274 MB`): Pulled and verified `POST /api/embed` with English & Marathi inputs -> `200 OK`, **768-dimensional embeddings**.
  3. `glm-ocr:latest` (`1.1B`, `F16`, `2.2 GB` on disk): Verified `POST /api/chat` vision OCR on a test receipt image -> `200 OK`, extracted `CIPHER Receipt #1042`, `Amount Rs 8500`, `Location: Pune`.
  4. `faster-whisper` (`small`, CPU `int8`): Cached locally in `./models/whisper` (`whisper_small_ready: true`).

## 3. Backend Repairs & Root Causes
1. **HTTP 500 on `/api/v1/intake/sessions`, `/api/v1/intake/updates`, `/api/v1/citizen/auth/activate-complete`:**
   - **Root Cause 1:** `CitizenPortalProfileRecord.auth_user_id` in `app/db/models.py` was typed as `String(36)` instead of `Uuid(as_uuid=False)` while Supabase PostgreSQL uses `UUID`, causing `asyncpg.ProgrammingError: operator does not exist: uuid = character varying`. Fixed by switching to `Uuid(as_uuid=False)`.
   - **Root Cause 2:** `app/citizen/auth.py` passed `phone=resolved_phone` when creating/updating `CitizenProfileRecord`, which does not have a `phone` column (`TypeError: 'phone' is an invalid keyword argument for CitizenProfileRecord`). Fixed by removing the invalid `phone` assignment.
   - **Root Cause 3 (Live Offline LLM):** `OllamaQwenClient` in `app/ai_runtime/ollama_client.py` was missing `chat_json()`, which `app/intake/dual_ai.py` called in Offline mode. Implemented `chat_json()`, `embed()`, `ocr_image()`, `list_installed_models()`, and `unload_model()`.
2. **HTTP 404 on `GET /api/v1/citizen/auth/profile`:**
   - **Root Cause:** `get_portal_profile()` in `app/citizen/portal_auth.py` raised HTTP `404` when an authenticated Supabase user had not yet completed profile creation. Updated to return `200 OK` with `{"profile": null, "initialized": false, "email": ...}` without fabricating citizen data.

## 4. Files Created or Modified
- `app/db/models.py` (`Uuid(as_uuid=False)` on `CitizenPortalProfileRecord.auth_user_id`)
- `app/citizen/auth.py` (removed invalid `phone` field on `CitizenProfileRecord`)
- `app/citizen/portal_auth.py` (`GET /profile` returns uninitialized empty state instead of 404)
- `app/config.py` (added `ollama_embed_model`, `ollama_ocr_model`, `ollama_glm_model`, `ollama_glm_enabled`, `offline_ai_enabled`)
- `app/ai_runtime/ollama_client.py` (added `chat_json`, `embed`, `ocr_image`, `list_installed_models`, `unload_model`, `think: false`)
- `app/ai_runtime/model_manager.py` (added `embed_serialized`, `ocr_image_serialized`)
- `app/ai_runtime/embeddings.py` (added Nomic `nomic-embed-text:v1.5` category guidance retrieval)
- `app/intake/portal_service.py` (wired PyMuPDF + `glm-ocr:latest` in offline `upload_evidence` and component-level `get_capabilities()`)
- `app/intake/portal_routes.py` (added `GET /api/v1/intake/offline/health`)
- `scripts/check_offline_ai.py` (standalone diagnostic script)
- `tests/test_offline_ai_infrastructure.py` (unit tests for Qwen3 JSON, Nomic retrieval, GLM-OCR)
- `tests/test_citizen_portal_auth.py` (updated uninitialized profile assertion)

## 5. Verification Summary
- `scripts/check_offline_ai.py`: Passed (`ollama_available: true`, `qwen3_8b_installed: true`, `nomic_embed_installed: true`, `glm_ocr_installed: true`, `whisper_small_ready: true`, `glm_4_7_flash_enabled: false`).
- `GET http://127.0.0.1:8443/api/v1/intake/offline/health`: `200 OK` with all component statuses.
- Telegram (`02 - CIPHER Telegram Intake`) and Gmail (`03 - CIPHER Gmail Intake`) workflows remain unmodified and active.
