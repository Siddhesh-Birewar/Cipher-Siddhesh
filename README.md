# Cipher-Siddhesh

> Full backup snapshot of CIPHER (including Dynamic Dashboard, ML v2.1, Case Memory, n8n 4-category routing, and AI Case Brief fixes).

---

# CIPHER — Unified Agentic Grievance Redressal Platform

Authoritative production repository for **CIPHER** (`CYBERCRIME`, `ONLINE_FRAUD`, `WOMEN_SAFETY`, `CHILD_SAFETY` — 4 primary domains, 59 subcategories).

## Architecture Overview
- **Frontend:** Next.js `16.5.0` (App Router, React `19.3.1`, Tailwind CSS v4) at `http://127.0.0.1:3000`
  - `/` — Unified CIPHER Portal Hub
  - `/citizen/intake` — Multilingual conversational text/voice/document intake
  - `/citizen/dashboard` — Citizen-safe grievance tracking & Confirm/Dispute Resolution workflow
  - `/admin/login` — Centralized Supabase Auth sign-in with 4 domain-specific profiles (`CYBERCRIME_ADMIN`, `ONLINE_FRAUD_ADMIN`, `WOMEN_SAFETY_ADMIN`, `CHILD_SAFETY_ADMIN`) + `DISTRICT_ADMIN` / `AUDITOR`
  - `/dashboard/admin` — Live Supabase queue, KPIs, Quick Triage drawer, Department Analytics, Predictive Intelligence & Action Orchestrator panels
- **Backend:** FastAPI + SQLAlchemy Async (`app/main.py`) at `http://127.0.0.1:8443`
- **Database:** Supabase PostgreSQL (Alembic head: `0024_developer_observatory`) with `pgvector` (`69,793` `bge-m3` `1,024`-dim Case Memory embeddings)
- **Developer Observatory:** Read-only live multi-agent execution trace at `#/developer/login` & `#/developer/observatory` (`D:\CIPHER - Frontend` on port `8443` -> `/api/v1/developer/*`). Requires `CIPHER_DEVELOPER_USERNAME`, `CIPHER_DEVELOPER_PASSWORD_HASH` (Argon2id via `scripts/generate_developer_password_hash.py`), and `CIPHER_DEVELOPER_SESSION_SECRET`. See [docs/architecture/developer_observatory.md](docs/architecture/developer_observatory.md).
- **Policy Engine:** OPA v1 (`app/policy/policies/`) + `public.cipher_policy_master` (`4` approved primary baselines, `59` pending subcategories)
- **Local AI:** Ollama (`qwen3:8b`, `bge-m3`) at `http://127.0.0.1:11434`
- **Automation / Channels:** n8n (`http://127.0.0.1:5678`) — Telegram (`Ir69KVHCOONTKtEQ`), Gmail (`SVFIJJkQJ2IaS8uV`), Evidence (`LNndPkbd3utUplFJ`), Failure Management (`iaE1y8Rfa2KsGQxx`)

See [docs/architecture/unified_system_architecture.md](docs/architecture/unified_system_architecture.md) for the complete architecture, role matrix, API surface, and honest operational configuration baseline.

## Required Environment Variables (Template — No Secrets)

Backend (`.env`):
- `DATABASE_URL` — PostgreSQL connection URI
- `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY` (server-side only; never expose to browser)
- `OLLAMA_BASE_URL` (default `http://127.0.0.1:11434`)
- `CORS_ALLOWED_ORIGINS` (default includes `http://localhost:3000,http://127.0.0.1:3000`)

Frontend (`frontend/.env.local`):
- `NEXT_PUBLIC_CIPHER_BACKEND_BASE=http://127.0.0.1:8443`
- `NEXT_PUBLIC_CIPHER_API_BASE=http://127.0.0.1:5678/webhook`

## Local Startup Order

1. **Apply database migrations (additive, non-destructive):**
   ```powershell
   & ".venv\Scripts\alembic.exe" upgrade head
   ```
2. **Start FastAPI backend (port `8443`):**
   ```powershell
   & ".venv\Scripts\uvicorn.exe" app.main:app --host 127.0.0.1 --port 8443
   ```
3. **Start Next.js frontend (port `3000`):**
   ```powershell
   Set-Location frontend
   npm run dev -- --port 3000
   ```

## Verification Commands

- **Backend Integration & E2E Tests (live Supabase PostgreSQL):**
  ```powershell
  & ".venv\Scripts\python.exe" -m pytest tests/test_final_integration_e2e.py tests/test_phase7_10_action_orchestrator.py tests/test_phase6_predictive_intelligence.py tests/test_admin_dashboard_api.py -q
  ```
- **Phase 4.2 & Phase 5 Regressions:**
  ```powershell
  & ".venv\Scripts\python.exe" -m pytest tests/test_phase42_policy_and_combined.py tests/test_phase5_duplicate_detection.py -q
  ```
- **OPA Rego Unit Tests (bundle mode `-b` loads `data.json`):**
  ```powershell
  opa test -b app/policy/policies -v
  ```
- **Frontend Production Build:**
  ```powershell
  Set-Location frontend
  npm run build
  ```
