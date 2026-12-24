# CIPHER — Complete Browser End-to-End Acceptance Report

**Date:** 2026-12-24  
**Repository:** `C:\Users\verni\CSE AIML\CIPHER-Integrated-Agentic-Final`  
**Branch:** `contrib/contrib-20261221-setup-validation`  
**Base Commit / Checkpoint Tag:** `12d6e63` (`pre-dynamic-dashboard-integration-20261224` — preserved untouched)  
**Browser Execution Agent:** **Hydrogen** (`browser` subagent `ab1b9949-d439-45b5-9e67-5c68754097f3`, per user override `"No, use hydrogen for browser verification."`)  
**Companion Deliverables:** `CIPHER_COMPLETE_BUG_REGISTER.md`, `CIPHER_COMPLETE_E2E_TEST_MATRIX.md`

---

## Acceptance Verdict: **PASS WITH BLOCKERS** *(Full citizen-to-resolution browser journey PASSED after fixing 4 real defects; staging/external infrastructure blockers remain explicitly documented below.)*

---

## 1. Verified Local Environment & Services
| Service | URL / Port | Status | Version / Details |
|---|---|---|---|
| PostgreSQL 16 | `127.0.0.1:55432` | **UP** | `cipher_local_app` (Alembic `0033_admin_perf_evidence_rls`), `cipher_local_checkpoints` |
| OPA | `http://127.0.0.1:8181` | **UP (`200`)** | v1.4.2; `check --strict` exit `0`; `36/36` Rego tests PASS |
| FastAPI Backend | `http://127.0.0.1:8012` | **UP (`200`)** | `AUTH_PROVIDER=local`, `MASTER_RUNTIME=langgraph`, `OLLAMA_NUM_CTX=4096`, `OLLAMA_TIMEOUT_SECONDS=120`, `OLLAMA_NUM_PARALLEL=1`, `SARVAM_LLM_ENABLED=false`, `CASE_MEMORY_BACKEND=local` |
| Vite Frontend | `http://127.0.0.1:5173` | **UP (`200`)** | Production build verified (`1.36s`, `tsc --noEmit` exit `0`) |
| Ollama Runtime | `http://127.0.0.1:11434` | **UP (`200`)** | `0.40.25` (`qwen3:8b`, `bge-m3:latest`); RTX 4050 6 GB laptop GPU |
| Local Case Memory | `local_data/case_memory_local.sqlite3` | **READ-ONLY** | `69,793` documents (`mode=ro`) |
| External Channels | Disabled | **SAFE** | Gmail/Telegram/WhatsApp/n8n off; `delivery_outbox` count for test case = `0` |

---

## 2. End-to-End Citizen-to-Resolution Walkthrough (`CIPHER-20261223-3D8983`)

### Correlated Identifiers
- **Citizen Account:** `Aarav Hydrogen E2E` (`hydrogen-cit-e2e-20261224@cipher.local`)
- **Grievance ID:** **`CIPHER-20261223-3D8983`**
- **Conversation ID:** **`conv-815a2178e48f`**
- **Local Draft ID:** `LOCAL-DRAFT-8657E916`
- **Execution ID:** **`exec-db1d8b00c95a`** (`trace_id: corr-0b4c0eee938d`)
- **Outbox ID:** `outbox-58365579031b` (`DISPATCHED` in `16.3 s`)
- **LangGraph Thread / Latest Checkpoint:** `cipher-lg:exec-db1d8b00c95a` / `1f1ff071-56bb-6e74-8006-e794c0cfc01b` (`13` checkpoints)
- **Policy Decision:** `pdec-85809d6c5c27` (`HUMAN_REVIEW_REQUIRED`, `POLICY_COVERAGE_PENDING_APPROVAL`, `opa=ALLOW`)
- **Work Order:** `wo-ca76213018dc4e` (`DEPT_ONLINE_FRAUD` / `off-local-fraud-01` → **`COMPLETED`**)
- **Resolution Proposal:** `prop-094f338018b64a` (`OFFICER · APPROVED`, `act-7b561565374b45f2`)
- **Final Status:** **`resolved`** (`10` audit events; valid `946,346`-byte A4 PDF)

### Stage-by-Stage Verified Results
1. **Citizen Registration & Submission (Hydrogen Browser):**
   - Registered fresh local citizen through `#/portal/login` → **Create a citizen account**.
   - Submitted realistic `ONLINE_FRAUD` UPI impersonation narrative (Koramangala, Bengaluru, Karnataka; `Rs 6,250`; ref `E2E-HYDROGEN-20261224-9206`).
   - `POST /api/v1/intake/sessions/conv-815a2178e48f/messages` returned **HTTP `200`** in **`51,996 ms` (~52.0 s)** (down from >200 s truncated failure before our fix!).
   - Draft Summary displayed `Online Fraud (UPI_FRAUD)`, `Koramangala, Bengaluru, Karnataka`, `23 December 2026 · 4:15 PM IST`, `6250`, ref `E2E-HYDROGEN-20261224-9206`.
   - Checked explicit confirmation checkbox, clicked **Confirm & Submit** once → registered **`CIPHER-20261223-3D8983`**.
   - Confirmed appearance in **My grievances** and `#/portal/grievances/CIPHER-20261223-3D8983`.
   - *Screenshot evidence:* `browser_evidence/ab1b9949-d439-45b5-9e67-5c68754097f3/final_step_141.png`.

2. **Backend Execution & Real Tool Consumption (`exec-db1d8b00c95a`):**
   - Sequence events `#1`–`#8`: `session_started`, `citizen_input_received`, `language_detection_completed`, `llm_inference_completed` (`51,235 ms`, real `qwen3:8b`), `classification_completed`, `validated_draft_updated`, `grievance_registered`, `master_decision_completed`.
   - `orchestration_mode`: **`LANGGRAPH_STATE_GRAPH`** (zero legacy fallback, zero errors, zero system escalations).
   - `invoked_nodes`: `["master_intake", "classification", "case_memory", "duplicate_detection", "policy_opa", "department_routing", "officer_assignment"]` (**7/7 nodes genuinely invoked**).
   - Policy decision `pdec-85809d6c5c27`: `opa=ALLOW`, `coverage=PENDING_APPROVAL`, `reason_codes=["POLICY_COVERAGE_PENDING_APPROVAL"]`, `escalation_target="POLICY_GOVERNANCE"` (**no** false `LOW_CLASSIFICATION_CONFIDENCE`).

3. **Cross-Department Isolation & RBAC Verification (Hydrogen + HTTP):**
   - `CYBERCRIME` admin (`e2e-acc-cyber@cipher.local`) in browser: `0` authorized cases; direct `#/admin/cases/CIPHER-20261223-3D8983` → **`HTTP 404` (`Grievance not found.`)**.
   - HTTP matrix across `CYBERCRIME`, `WOMEN_SAFETY`, `ONLINE_FRAUD`, `citizen_other`, `app_admin`, and `developer`:
     - `ONLINE_FRAUD`: `kpis`/`queue` (`contains=True`)/`dashboard`/`decision_trace`/`analytics`/`hitl_tasks` (`contains=True`)/`summary.pdf` (`720,220` bytes valid `%PDF-`) → all **`200`**.
     - `CYBERCRIME` & `WOMEN_SAFETY`: queue `contains=False`; `detail`/`dashboard`/`trace`/`pdf`/`triage` → **`404`**; `hitl_detail`/`?domain=ONLINE_FRAUD` → **`403`**.
     - `citizen_other` → `GET CIPHER-20261223-3D8983` → **`404`**.
     - `ONLINE_FRAUD` admin → `app-admin/escalations` → **`401`**; `app_admin` → `admin/queue` → **`401`**; `app_admin` → `#/admin/login` → **`403`**.

4. **Assigned Department Dashboard & HITL Approval (`ONLINE_FRAUD`):**
   - Signed into **Online Fraud Administration** card (`#/admin/login` verified with all **6** workspace cards including `HITL Administration`).
   - Verified `CIPHER-20261223-3D8983` at top of queue and inside `#/admin/cases/CIPHER-20261223-3D8983`.
   - Approved `exec-db1d8b00c95a` in `#/admin/hitl` → `AWAITING_HUMAN` → **`APPROVED_BY_HUMAN`**, grievance → `assigned`, work order **`wo-ca76213018dc4e`** created (`DEPT_ONLINE_FRAUD` / `off-local-fraud-01`).

5. **Official Departmental Resolution (After Fixing `BUG-P0-05`):**
   - *Initial attempt failed* with `HTTP 409 Conflict: Allowed transitions from 'assigned': none.` (`BUG-P0-05`).
   - After fixing `app/action_orchestrator/lifecycle.py` and `app/action_orchestrator/service.py`, `POST /api/v1/admin/cases/CIPHER-20261223-3D8983/triage` returned **HTTP `200`** (`"Status updated from 'assigned' to 'resolved'."`).
   - Reload verified banner `Resolved` and **Case Status Timeline (1)** showing the exact resolution statement and actor `domain_admin:lusr-e2e-8c4b42039b28`.
   - Post-resolution A4 PDF regenerated cleanly (**`946,346` bytes**, valid `%PDF-`).

6. **Original Citizen Sees Final Resolution (Hydrogen Browser):**
   - Reloaded `#/portal/grievances/CIPHER-20261223-3D8983` as `Aarav Hydrogen E2E`.
   - Verified status badge displays **`resolved`**, Department/Category `Online Fraud`, and zero internal-only notes/secrets/other citizens' data leaked.
   - *Screenshot evidence:* `browser_evidence/ab1b9949-d439-45b5-9e67-5c68754097f3/final_step_208.png`.
   - *UX note:* Citizen **Resolution** tab still shows placeholder text `"Official resolution information is currently unavailable"` (logged as `BUG-P2-07` in bug register).

7. **Developer Observatory Live Graph (Hydrogen Browser):**
   - Opened `#/developer/agents?execution_id=exec-db1d8b00c95a` as `e2e-acc-dev@cipher.local`.
   - Exact visible statuses: `Citizen Intake`, `Language`, `Classification`, `Case Memory`, `Duplicate Check`, `OPA Policy`, `Dept Routing`, `Officer Assign`, `MASTER` all **`COMPLETED`**; `HITL Gate` **`0 pending`**; `Evidence`, `Predictive`, `Notifications` **`NOT_INVOKED`**.
   - *Screenshot evidence:* `browser_evidence/ab1b9949-d439-45b5-9e67-5c68754097f3/final_step_194.png`.

---

## 3. Regression & Build Verification
- **Pytest (9 suites):** **`43 passed in 3.68s`**
- **OPA v1.4.2:** `opa.exe check --strict app\policy\policies` → **`exit 0`**; `opa.exe test` → **`PASS: 36/36`**
- **TypeScript:** `npx tsc --noEmit` → **`exit 0`**
- **Vite Production Build:** `npm run build` → **`built in 1.36s`**, **`exit 0`**

## 4. Temp Account Cleanup
- Deleted all **6** temporary local accounts (`e2e-acc-cyber`, `e2e-acc-fraud`, `e2e-acc-women`, `e2e-acc-appadmin`, `e2e-acc-dev`, `e2e-acc-citizen-other`) and removed the scratch credentials file.
- Preserved `CIPHER-20261223-3D8983`, `exec-db1d8b00c95a`, `wo-ca76213018dc4e`, `prop-094f338018b64a`, `10` audit events, `13` checkpoints, and `hydrogen-cit-e2e-20261224@cipher.local` as verifiable evidence.

## 5. Remaining Blockers & Honest Limitations
1. **Live ClamAV Daemon:** Not installed in local Windows environment (fails closed/quarantined).
2. **PostgreSQL `NOBYPASSRLS` Role Testing:** Local checks ran as `postgres` owner role; staging must verify dedicated `NOBYPASSRLS` login roles.
3. **Production DB Migrations:** `0025`–`0033` have **not** been applied to live Supabase or shared Neon.
4. **ML v2.1 Release Integrity Note:** `bundle_file_sha256` matches (`0308984babf3...`); `manifest_sha256` raw & LF hash (`6bf6b89e6828...`) differs from `trusted_release_v2_1_t13.json` (`feae86585065...`); `operational_predictions_enabled=false` (`UNAVAILABLE`), zero `.pkl`/`.joblib` files.
5. **Low-Severity Follow-Ups (logged in Bug Register):** Citizen **Resolution** tab text wiring (`BUG-P2-07`), duplicate React key `devevt-e4237fad7e484e` on Observatory (`BUG-P3-08`), and pre-existing test row `sysesc-202b925336e6` containing literal `secret=should_redact_token` (`BUG-P3-09`).