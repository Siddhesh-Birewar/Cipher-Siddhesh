# CIPHER — Developer Portal Integration & Live Agent Monitor Report

- **Date:** 2026-12-21
- **Workspace:** `C:\CIPHER-Contributor-Workspaces\contrib-20261221\CIPHER_Unofficial`
- **Branch:** `contrib/contrib-20261221-setup-validation`
- **Design Reference:** `cipher-frontend-portal/design.md` & `src/index.css` (warm ivory `#F8F7F3`, surface `#FFFFFF`, navy `#17283E`, brass `#B38B52`, warm hairline border `#E8E4DC`, deep teal `#287B69`, amber `#C58A25`, red `#B94B47`, `Manrope` / `Inter` / `IBM Plex Mono`).
- **Preserved Intact:** Citizen Portal UI/flows, Landing Page, Login pages, Supabase Session Pooler connection, local Case Memory SQLite (`69,793` vectors), OPA `v1.4.2`, Ollama (`SARVAM_LLM_ENABLED=false`), WhatsApp/Telegram/Gmail/n8n. Dynamic Dashboard left untouched.

---

## 1. What Was Built & Integrated

### Frontend (`cipher-frontend-portal/src/developer/`)
1. **Unified Developer Portal Shell (`DeveloperApp.tsx`):**
   - Collapsible sandstone/ivory left navigation rail (`border-r border-[#E8E4DC]`) with route search, expandable groups, active-route indicator, and mobile drawer.
   - Exposes all in-scope CIPHER routes directly (no cross-origin iframes):
     - **Observability & Control:** Live Agent Monitor (`#/developer/agents`), Execution Observatory (`#/developer/observatory`), HITL Escalation Queue (`#/developer/hitl`)
     - **Citizen Portal Routes:** Landing (`#`), Home (`#/portal`), Intake (`#/portal/intake`), Grievances (`#/portal/grievances`), Notifications (`#/portal/notifications`), Profile (`#/portal/profile`), Help (`#/portal/help`)
     - **Admin / Domain Workspaces:** Login (`#/admin/login`), Cybercrime (`#/admin?workspace=cybercrime`), Online Fraud (`#/admin?workspace=online-fraud`), Women Safety (`#/admin?workspace=women-safety`), Child Safety (`#/admin?workspace=child-safety`)
2. **Live Agent Monitor & HITL Queue (`LiveAgentMonitorPage.tsx`):**
   - Displays all 12 registered CIPHER agents backed by real telemetry (`GET /api/v1/developer/agents`) with 5s live polling, pause/resume, manual refresh, and disconnect banner displaying last successful update time.
   - Inline agent detail card with provider, model, last seen, status, and direct link into the Observatory JSON Inspector (`#/developer/observatory/<exec_id>`).
   - Search and status filter (`IDLE`, `RUNNING`, `COMPLETED`, `AWAITING_HUMAN`, `BLOCKED`, `FAILED`, `UNAVAILABLE`).
   - Read-only sanitized HITL Escalation Queue view (`#/developer/hitl`, `GET /api/v1/developer/hitl-queue`) with PII redaction indicator and trace link.

### Backend (`app/developer_observatory/router.py`)
- **`GET /api/v1/developer/agents`** (authenticated read-only): aggregates live `public.agent_execution_events` + `public.agent_execution_runs`, local Case Memory SQLite doc/embedding counts (`69,793`), and `sarvam_enabled: false`.
- **`GET /api/v1/developer/hitl-queue`** (authenticated read-only): returns sanitized `AWAITING_HUMAN` / `HUMAN_REVIEW` / `REVIEW_REQUIRED` / `ESCALATED` / `BLOCKED` tasks with zero citizen PII or raw complaint text.

---

## 2. Verification Results

| Check | Result |
|---|---|
| `npm run typecheck` | **PASS** (exit `0`) |
| `npm run build` | **PASS** (exit `0`, `3,348` modules in `1.20s`, `DeveloperApp` `72.54 kB`) |
| `opa test -b app/policy/policies` | **PASS: 20/20** |
| `pytest tests/test_developer_observatory.py tests/test_local_only_phase1.py` | **PASS: 10/10** (`8.38s`) |
| Live `POST /api/v1/developer/auth/login` | **`HTTP 200`** (`local-dev`, `developer_observer_readonly`) |
| Live `GET /api/v1/developer/agents` | **`HTTP 200`** (`count=12`, `cm_ready=True`, `cm_embs=69793`, `sarvam=False`) |
| Live `GET /api/v1/developer/hitl-queue` | **`HTTP 200`** (`total=0`) |

---

## 3. Running URLs
- **Frontend:** `http://127.0.0.1:5173/`
- **Developer Portal (Live Agent Monitor):** `http://127.0.0.1:5173/#/developer/agents`
- **Execution Observatory:** `http://127.0.0.1:5173/#/developer/observatory`
- **HITL Escalation Queue:** `http://127.0.0.1:5173/#/developer/hitl`
- **Backend API:** `http://127.0.0.1:8012`

---

## 4. Honestly Noted Remaining Scope Items
- Existing `app/admin_dashboard/` APIs still serve grievance queue records for authorized domain admins; fully stripping grievance/evidence endpoints from the Administrator Portal role in favor of a standalone HITL-only mutation API (resuming LangGraph executions) should be completed as a dedicated security-hardening PR with owner sign-off so existing admin workflows aren't broken silently.
- Multi-developer RBAC currently uses the configured `CIPHER_DEVELOPER_*` single-account Argon2id login in `app/developer_observatory/auth.py`; extending to multi-user developer identities requires a dedicated DB table / migration approved by the owner.
