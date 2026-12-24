# CIPHER — Web Portal Grievance Intake Implementation Report

## 1. Architecture Summary
- **Frontend:** `D:\CIPHER - Frontend` (Vite + React + TypeScript, running on `http://127.0.0.1:8443`, proxying `/api/*` to `http://127.0.0.1:8012`).
- **Authoritative Backend:** `D:\CIPHER - Agentic AI` (FastAPI `app/main.py`, running on `http://127.0.0.1:8012` alongside local n8n on `127.0.0.1:5678`).
- **Database, Auth & Storage:** Production Supabase Auth, Supabase PostgreSQL (`conversations`, `grievance_drafts`, `intake_messages`, `evidence_records`, `evidence_extractions`, `grievances`, `intake_question_ledger`, `orchestrator_outbox`, `delivery_outbox`, `citizen_portal_profiles`), and private Supabase Storage (`cipher-evidence`).
- **Channel Isolation:** Telegram (`02 - CIPHER Telegram Intake`, `Ir69KVHCOONTKtEQ`), Gmail (`03 - CIPHER Gmail Intake`, `SVFIJJkQJ2IaS8uV`), Core (`00`), and WhatsApp (`05`) were not modified.

## 2. Two Independent Citizen Choices
1. **Processing Engine (`processing_mode`):**
   - **Online (`online`):** Uses Sarvam AI cloud APIs (`sarvam-105b-conversations` LLM + Sarvam STT) with explicit citizen consent (`online_consent_given`).
   - **Offline (`offline`):** Uses local Ollama (`qwen3:8b`), local `faster-whisper` small STT, and local PyMuPDF + Tesseract (`eng`, `hin`, `mar`) + UTF-8 extraction. Zero silent fallback between engines; accurate disclosure shown in the UI (`Auth and database storage still require server connectivity`).
2. **Intake Method (`intake_mode`):**
   - **Explain My Grievance (`FREEFORM`):** Accepts complete multi-sentence descriptions and extracts structured fields in one pass.
   - **Guided Grievance Registration (`GUIDED`):** Prompts for missing details one question at a time via the persistent question ledger (`intake_question_ledger`).

## 3. Implemented Components
### Backend (`D:\CIPHER - Agentic AI`)
- `app/citizen/auth.py`: Verifies Supabase Auth JWTs and maps `CitizenPortalProfileRecord` into isolated `portal:<user_id>` citizen profiles without merging Telegram/Gmail identities.
- `app/intake/dual_ai.py`: Enforces strict `online` (Sarvam) vs `offline` (Ollama `qwen3:8b` / `faster-whisper`) isolation and `FREEFORM` vs `GUIDED` prompt orchestration.
- `app/intake/portal_schemas.py` & `app/intake/portal_routes.py`: Exposes `/api/v1/intake/capabilities`, `/sessions`, `/sessions/{id}/mode`, `/sessions/{id}/intake-method`, `/sessions/{id}/language`, `/sessions/{id}/messages`, `/sessions/{id}/voice/transcribe`, `/sessions/{id}/evidence`, `/sessions/{id}/evidence/{evidence_id}/status`, `/sessions/{id}/fields`, `/sessions/{id}/pause`, `/sessions/{id}/resume`, `/sessions/{id}/register`, `/grievances`, `/grievances/{id}`, and `/updates`.
- `app/intake/portal_service.py`: Persists drafts, messages, evidence + extractions (`EvidenceExtractionRecord`), field edits, pause/resume state, ownership checks, and atomic registration (`CIPHER-YYYYMMDD-XXXXXX` + `OrchestratorOutboxRecord`).

### Frontend (`D:\CIPHER - Frontend`)
- `src/citizen/services/live/portalApiClient.ts`: Authenticated fetch wrapper reading Supabase session JWTs and calling `/api/v1/intake/*` and `/api/v1/citizen/auth/me`.
- `src/citizen/services/live/livePortalServices.ts` & `src/citizen/services/serviceFactory.ts`: Live `CitizenServices` implementation replacing `createUnavailableLiveServices()`.
- `src/citizen/state/CitizenDraftContext.tsx`: Hydrates drafts, messages, attachments, and completeness from PostgreSQL; supports multi-draft list/pause/resume, voice blob transcription, immediate evidence upload, and field synchronization.
- `src/citizen/conversation/IntakeControlBar.tsx` & `ConversationWorkspace.tsx`: Renders the independent AI Engine and Intake Method selectors, truthful draft save status, and Saved Drafts switcher.
- `src/citizen/contextual/VoiceSurface.tsx`: Adds server-backed transcription (`Sarvam STT` in Online mode, `Local Whisper` in Offline mode) with editable transcript review.

## 4. Verification Results
- **Backend Automated Tests:** `pytest tests/test_web_portal_intake_e2e.py tests/test_portal_intake_rebuild.py tests/test_citizen_portal_auth.py tests/test_gmail_intake_flow.py tests/test_telegram_intake_flow.py -q` — **16 passed**.
- **Frontend Build:** `npm run typecheck` (`tsc --noEmit`) and `npm run build` (`vite build`) — **0 errors**.
- **Live Capabilities Endpoint:** `GET http://127.0.0.1:8443/api/v1/intake/capabilities` returned `200 OK` with `online.available = true` (`Sarvam (sarvam-105b-conversations)`) and `offline.available = true` (`qwen3:8b`, `ollama_reachable = true`, `stt_available = true`).
