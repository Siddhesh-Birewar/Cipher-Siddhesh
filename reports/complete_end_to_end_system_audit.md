# CIPHER — Complete End-to-End System Audit Report

**Audit Date:** 2026-12-22
**Workspace:** `C:\Users\verni\CSE AIML\CIPHER-Integrated-Agentic-Final`
**Branch / Commit:** `contrib/contrib-20261221-setup-validation` @ **`109de4c`** (`main` untouched at `42fd2f3`)
**Audit Mode:** Strictly read-only, **zero source code patches applied during this audit**. Case Memory (`local_data/case_memory_local.sqlite3`) was inspected read-only (`mode=ro`) and never modified.

> [!NOTE]
> **Browser-tool note (Rule 17):** No separate Helium browser-automation driver was available to invoke directly without using the `browser` subagent (previously referred to as Hydrogen). All frontend facts below come strictly from **source inspection, direct HTTP/API measurements, and prior verified browser evidence already on record**. No new `browser` subagent call was made during this audit.

---

## 1. Complete Backend Architecture & Execution Flow

- **Runtime:** FastAPI (`127.0.0.1:8012`, `175` OpenAPI routes), OPA v1.4.2 (`127.0.0.1:8181`), Ollama (`127.0.0.1:11434`), Vite React (`127.0.0.1:5173`), Supabase PostgreSQL Session Pooler (`aws-1-ap-southeast-1.pooler.supabase.com:5432`, `pool_size=3, max_overflow=4, pool_timeout=20`), local SQLite Case Memory (`local_data/case_memory_local.sqlite3`).
- **Single-Agent Architecture:** **`MASTER`** (`app/orchestrator/autonomous_master.py`, `app/orchestrator/master_graph.py`) is the sole autonomous AI agent, powered by `qwen3:8b`. All 11 capabilities are governed tools/services.
- **Actual Citizen Grievance Lifecycle:**
  1. Citizen sends message → `POST /api/v1/intake/sessions/{conversation_id}/messages` → `DualAIProviderRouter` (`SARVAM_LLM_ENABLED=false` → local `OllamaQwenClient.chat_json`) → `FourCategoryClassifier` → updates `grievance_drafts` + emits `developer_execution_events`.
  2. Citizen confirms → `POST /api/v1/intake/sessions/{conversation_id}/register` → commits `grievances` + `orchestrator_outbox` (`PENDING`) → **synchronously** calls `MasterOrchestrator.run_post_registration_pipeline(...)` (`app/intake/portal_service.py:2088`).
  3. `MASTER` runs multi-turn tool-calling via `CipherToolRegistry` (two-wave dependency enforcement + mandatory live `OPAClient.evaluate_authority_decision` against `http://127.0.0.1:8181/v1/data/cipher/authority/decision`).
  4. Persists execution runs/events to `developer_execution_runs` / `developer_execution_events`, policy decisions to `policy_decisions`, matches to `grievance_match_events`, SLA assessments to `predictive_assessments`, and audit logs to `audit_events`.
  5. Marks `orchestrator_outbox.status = "DISPATCHED"` only after `run_post_registration_pipeline` completes without exception.
  6. **Background Worker:** `DurableContinuationWorker` polls `master_security_control_state` / `master_continuation_jobs` — **currently missing** in live DB `0025_rfc_core_governance`, so it backs off (`1.5s → 60s`) and fails closed safely.

---

## 2. Expected vs. Actual Behaviour of Every Agent / Tool

| Component | Expected Role | Actual Observed Status | Evidence / Gap |
| --- | --- | --- | --- |
| **MASTER** | Sole autonomous orchestrator; multi-turn tool selection, dependency enforcement, deterministic final-state guardrail | **WORKING (with latency caveat)** | In `exec-a61f36fd6a61`, `MASTER` correctly blocked `case_memory` & `duplicate_detection` before `classification` completed (`seq=13–14`), then ran `classification` (`seq=15–16`). |
| **Citizen Intake** | Conversational extraction, follow-ups, review & registration | **WORKING** | `conv-c79271ff7c36` classified `ONLINE_FRAUD`/`ONLINE_SHOPPING_FRAUD` (`0.95`), asked real follow-up, persisted `CIPHER-20261222-9989EC`. **Issue:** `POST .../register` runs `MASTER` synchronously, stalling the HTTP modal. |
| **Language Detection** | Detect English/Hindi/Marathi/script without hallucinating | **WORKING** | `detect_language` returns `str`; `_exec_language` bug fixed in `0be2d54`. |
| **Classification** | 4-category (`CYBERCRIME`, `ONLINE_FRAUD`, `WOMEN_SAFETY`, `CHILD_SAFETY`) + abstention on ambiguity | **PARTIALLY WORKING** | DB `cipher_category_master=59`, `cipher_policy_master=63`. File bundle `./configs/taxonomy` still reports `taxonomy_status: "unavailable"` (`4` missing files). |
| **Evidence Processing** | Private Supabase Storage upload, extraction & SHA-256 | **PARTIALLY WORKING** | `evidence_records=18`, storage health `OK` (`113.8ms`). `whisper_small_ready: false` (`./models/whisper` absent). |
| **Case Memory (Read-Only)** | Local BGE-M3 SQLite semantic precedent retrieval | **WORKING** | `389,754,880` bytes, `PRAGMA quick_check = ok`, **`69,793` docs / `69,793` embeddings** (remote `case_memory_documents=0`). `bge-m3` cosine verified (`0.8949` dup vs `0.4464` unrelated). |
| **Duplicate Detection** | Identify potential duplicates without auto-merging | **WORKING** | `grievance_match_events=25`, `root_incidents=23`, `root_incident_members=25`. |
| **OPA Policy** | Mandatory live Rego evaluation, fail-closed on outage | **WORKING** | `opa check --strict` exit `0`, `opa test` **`36/36 PASS`**. Live `exec-698fcb2a2a83` `seq=10` proved fail-closed when OPA was down (`ConnectError` → `HUMAN_REVIEW_REQUIRED`). `policy_decisions=109`. |
| **Department Routing** | Route to approved department or hold on mismatch | **CONFIGURED (UNTESTED LIVE)** | **`cipher_departments=4`** (`DEPT_CHILD_SAFETY`, `DEPT_CYBERCRIME`, `DEPT_ONLINE_FRAUD`, `DEPT_WOMEN_SAFETY`, all `APPROVED` / `DISTRICT`). |
| **Officer Assignment** | Recommend/assign eligible approved officer | **CONFIGURED (UNTESTED LIVE)** | **`cipher_officers=5`** (`APPROVED`, `is_active=True`; note `off-da6e10fc-30c1-4c` has `department_code=None`). |
| **Predictive Intelligence** | Deterministic SLA clock + risk indicators | **WORKING** | **`predictive_sla_configs=4`** (`24h` for `CHILD_SAFETY`/`ONLINE_FRAUD`/`WOMEN_SAFETY`, `72h` for `CYBERCRIME`), `predictive_assessments=138`, `sla_alerts=52`. |
| **Notifications & Delivery Outbox** | Template notifications, outbox retry | **PARTIALLY WORKING** | `delivery_outbox=12` (`SENT=12`). External Telegram/WhatsApp/Gmail/n8n are disabled in `.env`. |
| **HITL (Admin)** | Sanitized exception queue, approve/reject/escalate/reevaluate | **PARTIALLY WORKING** | `20` pending `AWAITING_HUMAN` tasks. **Durable `REQUEST_REEVALUATION` is blocked** (`master_continuation_jobs` missing in `0025_rfc_core_governance`). |

---

## 3. Ollama Infrastructure & Real Inference Verification

- **`/api/show` (`qwen3:8b`):** `capabilities = ['completion', 'tools', 'thinking']`, native `qwen3.context_length = 40960`.
- **Active `/api/ps` Residency (after `53e5e2f` auto-split fix):**
  - `qwen3:8b` (`8.2B Q4_K_M`, `context_length: 4096`): `size = 7,805,557,799` bytes, **`size_vram = 4,214,205,972` bytes (~4.02 GB GPU / ~3.59 GB RAM)**.
  - GPU (`RTX 4050 Laptop 6,141 MiB`): **`4,145 MiB` used / `1,776 MiB` free** (`0%` idle). *(Huge improvement from `5,875 MiB` used / `46 MiB` free before `53e5e2f`.)*
- **Real Warm Inference Test (`OllamaQwenClient.chat_json`):**
  - **`CHAT_JSON_AUDIT_S = 4.18s`** — valid JSON: `{'category': 'Phishing', 'location': 'Mumbai', 'urgency': 'High', 'missing_fields': []}` (**41× faster** than the `172s` observed before `53e5e2f`!).
- **Provider Mode:** `SARVAM_LLM_ENABLED='false'`, `SARVAM_API_KEY_SET=False` → intentionally offline Ollama `qwen3:8b`. No silent switching to Sarvam occurs.

---

## 4. Database & Execution Integrity Audit

- **Connection:** `DB_CONNECT_MS = 446ms`, `ALEMBIC = 0025_rfc_core_governance`.
- **Core Counts:**
  - `grievances = 76` (`registered=60`, `resolved=6`, `clarification_required=2`, `escalated=2`, `in_review=2`, `disputed=1`, `pending=1`, `reopened=1`, `under_investigation=1`)
  - `conversations = 128`, `grievance_drafts = 116`, `intake_messages = 658`
  - `developer_execution_runs = 28` (**`AWAITING_HUMAN=20`, `DEGRADED=5`, `FAILED=1`, `RUNNING=2`, `COMPLETED=0`**)
  - `developer_execution_events = 536` (**`DUP_SEQ_GROUPS = 0`** — zero duplicate sequences!)
  - `orchestrator_outbox = 44` (`DISPATCHED=24`, **`PENDING=20`**)
  - `delivery_outbox = 12` (`SENT=12`), `processing_failures = 1,378`, `audit_events = 585`
  - `GRIEVANCES_WITHOUT_RUN = 52` (historical pre-Observatory grievances)
- **Stuck / Pending Runs & Outbox Items:**
  1. **`exec-a61f36fd6a61`** (`CIPHER-20261222-9989EC`, `conv-c79271ff7c36`): **`RUNNING`** at `seq=16` (`classification` `COMPLETED`). `outbox-a41eff8c4e6d` is `PENDING` (`last_error=None`). Interrupted when FastAPI restarted to apply `8aa295d`.
  2. **`exec-5be46aa2a246`** (`grievance_id=None`, `conv-10269c92b4e2`): orphaned **`RUNNING`** intake session from `2026-12-21`.
  3. **19 historical `orchestrator_outbox` rows (`2026-12-17`):** `PENDING` with legacy error `"'MasterOrchestrator' object has no attribute 'run'"` (already resolved in code via `run()` alias at `master_graph.py:44`, but never drained).
- **Historical Traced Executions:**
  - `exec-91702a121aa5` (`CIPHER-20261221-6AFDAF`): `AWAITING_HUMAN`, `28` events (`seq=16` `hitl_human_decision_recorded`, `seq=25` `policy_opa` `COMPLETED`, `seq=27` `case_memory` `COMPLETED`).
  - `exec-698fcb2a2a83` (`CIPHER-20261221-7719A5`): `DEGRADED`, `14` events (`seq=10` `POLICY_EVALUATION_FAILED` due to OPA `ConnectError` when offline — fail-closed worked properly; historical JSON still shows legacy `[REDACTED_AADHAAR]A5` fixed going forward in `1c72d93`).

---

## 5. Performance Baseline (Explaining the 4–5s Grievance Load Time)

| Endpoint | HTTP | Samples (ms) | `p50` | `max/p95` |
| --- | --- | --- | --- | --- |
| `http://127.0.0.1:8012/health` | `200` | `[4.3, 2.5, 2.5, 2.8, 2.3]` | **`2.5ms`** | `4.3ms` |
| `http://127.0.0.1:8181/health` (OPA) | `200` | `[2.3, 0.9, 0.9, 1.3, 1.5]` | **`1.3ms`** | `2.3ms` |
| `http://127.0.0.1:8012/health/storage` | `200` | `[121.4, 90.3, 112.8, 113.8, 270.8]` | **`113.8ms`** | `270.8ms` |
| `http://127.0.0.1:8012/api/v1/intake/capabilities` | `200` | `[135.5, 130.7, 131.7, 155.0, 146.2]` | **`135.5ms`** | `155.0ms` |
| `http://127.0.0.1:8012/health/ai` | `200` | `[206.9, 167.9, 156.3, 154.0, 154.3]` | **`156.3ms`** | `206.9ms` |
| `http://127.0.0.1:8012/health/ready` | `200` | `[867.4, 828.3, 601.4, 624.9, 624.4]` | **`624.9ms`** | `867.4ms` |
| `http://127.0.0.1:8012/health/database` | `200` | `[604.8, 653.1, 701.5, 724.4, 510.7]` | **`653.1ms`** | `724.4ms` |

- **Root Cause of 4–5s Grievance Page Loading:** Every single remote SQL query to Supabase Singapore (`aws-1-ap-southeast-1`) incurs **`~510–724ms` network round-trip latency** (plus `446ms` TLS/pool connect). Any endpoint or view making **6–8 sequential SQL queries** (grievance + draft + messages + events + policy + evidence) automatically totals **`4–5 seconds`** purely from sequential RTTs — **not** AI inference.
- **Root Cause of `POST .../register` UI Stall:** `app/intake/portal_service.py:2088` calls `await self._orchestrator.run_post_registration_pipeline(...)` synchronously inside the HTTP request instead of returning `202` / dispatching after commit.

---

## 6. Prioritized Root-Cause Defect List (For Coordinated Fix Pass)

### Genuine Bugs (Implementation)
1. **P1 — Synchronous `MASTER` inside `POST .../register` (`portal_service.py:2088`):** Blocks HTTP response during multi-turn `qwen3:8b` processing and leaves `RUNNING` runs + `PENDING` outbox rows if the server restarts or browser navigates away.
2. **P1 — No outbox drainer / recovery for orphaned `RUNNING` runs:** `exec-a61f36fd6a61` (`outbox-a41eff8c4e6d`) and 19 legacy `2026-12-17` rows remain `PENDING` indefinitely with no automatic retry/recovery.
3. **P2 — Sequential Supabase SQL queries (~653ms RTT each):** Causes 4–5s page loads on detail views; batching/parallelizing independent reads will cut load time to ~1–1.5s.
4. **P2 — Developer Observatory hash-route trace switch bug:** Navigating `#/developer/observatory/<id1>` → `#/developer/observatory/<id2>` updates the URL without reloading the Trace Inspector until a manual refresh or `← All Executions` click.
5. **P2 — Trace Inspector Decision Explanation fallback keys:** `MASTER` `tool_invocation_completed` payloads omit nested `category`/`coverage`/`assessment` summary fields, causing the UI to display `unclassified` / `unknown` even when the run header shows `ONLINE_FRAUD`.
6. **P3 — Minor UI clipping:** Duration badges on 5-column pipeline cards at `1280×800` overflow right edges when both sidebars are open.

### Configuration / External Blockers (Not Code Bugs)
- **Alembic lineage divergence:** Live DB `0025_rfc_core_governance` vs local `0025_master_continuation_queue` / `0026_master_security_controls`. Blocks durable `REQUEST_REEVALUATION` (`master_continuation_jobs` missing).
- **Taxonomy file bundle:** `./configs/taxonomy` and `./reports/phase_0` missing 4 expected files (`taxonomy_status: "unavailable"`).
- **Offline Whisper model:** `./models/whisper` absent (`whisper_small_ready: false`).
- **Messaging providers:** Telegram, WhatsApp/Twilio, Gmail, and n8n disabled/unconfigured in `.env`.
- **Expected restrictions / non-bugs:** `exec-698fcb2a2a83` `DEGRADED` was correct fail-closed OPA behaviour; `20` `AWAITING_HUMAN` runs reflect intentional HITL safeguarding; `COMPLETED=0` reflects that no grievance has passed official human finalization yet.
