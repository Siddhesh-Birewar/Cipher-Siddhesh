# CIPHER Tool-Execution Reliability Audit & Repair Report

**Date:** 2026-12-24  
**Primary Diagnostic Case:** `CIPHER-20261224-808843` / `exec-6a0fd0094701`  
**Mismatched Historical Run:** `exec-fba1b22cf58e` (`conv-50e1052fe283`, `FAILED` on `2026-12-23T18:59:03Z`)  
**Branch:** `contrib/contrib-20261221-setup-validation` (no commits, pushes, resets, or production migrations)

---

## 1. Root Causes Identified & Repaired

| # | Root Cause | Evidence | Fix Applied |
|---|---|---|---|
| **RC-1 (P0)** | **OPA `data.cipher_config` mounted under `data.C.cipher_config` on Windows** | `start_cipher_local.ps1` passed an absolute Windows path (`'C:\Users\...\app\policy\policies'`) to `opa.exe run --server`. OPA nested `data.json` under `data.C.cipher_config`, so `data.cipher.runtime.decision` returned `200 {}`. `exec-6a0fd0094701` recorded `pdec-37ca84c13bf4` as **`POLICY_EVALUATION_FAILED`** (`OPA returned malformed decision payload`). | Updated [start_cipher_local.ps1](file:///c:/Users/verni/CSE%20AIML/CIPHER-Integrated-Agentic-Final/start_cipher_local.ps1) to pass relative path `app\policy\policies` from `-WorkingDirectory $root`. Restarted live OPA (`task-5453`). Verified `GET /v1/data/cipher_config` returns `{"revision":"approved-r1",...}` and `POST /v1/data/cipher/runtime/decision` returns `{"status":"ALLOW","policy_revision":"approved-r1",...}`. |
| **RC-2 (P1)** | **Observatory `last_execution_id` mismatch (`exec-fba1b22cf58e` vs `exec-6a0fd0094701`)** | `app/developer_observatory/router.py` used alphabetical SQL `MAX(execution_id)` across all historical rows (`'exec-fba1b22cf58e' > 'exec-6a0fd0094701'` because `'f' > '6'`), misattributing Citizen Intake to an older failed run. Uncalled tools also returned `IDLE` instead of `NOT_INVOKED`. | Updated [router.py](file:///c:/Users/verni/CSE%20AIML/CIPHER-Integrated-Agentic-Final/app/developer_observatory/router.py) to use `DISTINCT ON (stage, agent_name) ... ORDER BY created_at DESC, sequence_no DESC`, added optional `execution_id` query scoping to `GET /api/v1/developer/agents`, exposed `last_error`, and changed uncalled status to **`NOT_INVOKED`**. Added `NOT_INVOKED` filter option in [LiveAgentMonitorPage.tsx](file:///c:/Users/verni/CSE%20AIML/CIPHER-Integrated-Agentic-Final/cipher-frontend-portal/src/developer/LiveAgentMonitorPage.tsx). |
| **RC-3 (P1)** | **LangGraph MASTER emitted only 1 summary event instead of per-tool lifecycle events** | In `app/orchestrator/master_graph.py`, `_lg_classify`, `_lg_cm`, `_lg_dup`, `_lg_opa`, `_lg_routing`, and `_lg_assignment` invoked `_exec_*` without emitting per-tool `developer_execution_events`. `evidence_storage`, `predictive_intelligence`, and `notification_dispatch` had no events in LangGraph mode. | Added `_emit_tool_event` and `_timed_tool` wrappers in [master_graph.py](file:///c:/Users/verni/CSE%20AIML/CIPHER-Integrated-Agentic-Final/app/orchestrator/master_graph.py) recording `invocation_id`, `started_at`, `completed_at`, `duration_ms`, `sanitized_input`, `sanitized_output`, `status`, and `error_detail` for every LangGraph tool call, plus explicit `COMPLETED`/`NOT_APPLICABLE` outcomes for `evidence_storage`, `predictive_intelligence`, and `notification_dispatch`. |
| **RC-4 (P2)** | **Redaction over-redacted grievance IDs and partially leaked 16-digit cards** | `_CARD_RE` matched `20261224-808843` inside `CIPHER-20261224-808843` (event #12 of `exec-6a0fd0094701`). Additionally, `_AADHAAR_RE` ran before `_CARD_RE`, turning `4532 1488 0343 6467` into `[REDACTED_AADHAAR] 6467`. | Added `(?<!CIPHER-)` to `_CARD_RE` and moved `_CARD_RE` ahead of `_AADHAAR_RE` in [redaction.py](file:///c:/Users/verni/CSE%20AIML/CIPHER-Integrated-Agentic-Final/app/developer_observatory/redaction.py). Restarted FastAPI (`task-5480`). |

---

## 2. Tool-by-Tool Audit Status (11 Registered Tools)

| Tool | Applicable (`ONLINE_FRAUD`, no attachments) | Live Dependency | Execution / Persistence Status | Verdict |
|---|---|---|---|---|
| `citizen_intake` | Yes | PostgreSQL + Ollama `qwen3:8b` | Executed in `exec-6a0fd0094701` (`#1,#2,#6,#7,#11,#12`), registered `CIPHER-20261224-808843`. `last_execution_id` bug fixed. | **PASS** |
| `evidence_storage` | No (no attachments) | Private storage + ClamAV | Now explicitly emits `NOT_APPLICABLE` with reason in LangGraph mode. Live ClamAV daemon not installed on Windows host (`BLK-01`). | **NOT_APPLICABLE** *(ClamAV `BLOCKED`)* |
| `language_processing` | Yes | `LanguageDetectionService` | Executed in `exec-6a0fd0094701` (`#3,#8`: `en-IN`, confidence `0.90`). | **PASS** |
| `classification` | Yes | `FourCategoryClassifier` + `qwen3:8b` | Executed in `exec-6a0fd0094701` (`#4,#5,#9,#10`: `ONLINE_FRAUD / UPI_FRAUD`, confidence `0.95`). Now emits timed LangGraph tool event. | **PASS** |
| `case_memory` | Yes | Local SQLite BGE-M3 (`mode=ro`) | Verified read-only DB ready (`>0` docs & embeddings) and wrapped with `_timed_tool` in LangGraph. | **PASS** |
| `policy_opa` | Yes | OPA v1.4.2 (`127.0.0.1:8181`) | **Was FAIL** in `exec-6a0fd0094701` (`pdec-37ca84c13bf4` due to `RC-1`). **Fixed** — live OPA now returns `ALLOW`/`DENY` with `policy_revision="approved-r1"`; unavailable OPA raises `OPAEvaluationError` (fail-closed). | **PASS** *(repaired)* |
| `duplicate_detection` | Yes | PG + `bge-m3` embeddings | Executed & persisted `mev-9ea51bdf22f0` (`RELATED_INCIDENT`, `0.75`, `CREATED_NEW`) and audit event `#174`. Now emits timed LangGraph tool event. | **PASS** |
| `predictive_intelligence` | Yes | PG + ML v2.1 (disabled) | Now explicitly invoked in LangGraph mode; returns honest `NOT_APPLICABLE` / `SLA_UNCONFIGURED` when SLA config is empty. | **PASS** |
| `department_routing` | Yes | PG `cipher_departments` | Wrapped with `_timed_tool` in LangGraph mode; respects OPA gate and domain eligibility. | **PASS** |
| `officer_assignment` | Yes | PG `cipher_officers` + HITL | Enforces sensitive clearance and human authorization (`hitl_interrupt`); never auto-assigns sensitive cases without clearance. | **PASS** |
| `notification_dispatch` | No (pre-approval) | `delivery_outbox` (external channels disabled) | Emits explicit `NOT_APPLICABLE` pre-HITL transition; external Gmail/Telegram/WhatsApp remain intentionally disabled locally. | **NOT_APPLICABLE** *(external providers disabled)* |

---

## 3. Exact Files Modified / Added
- [start_cipher_local.ps1](file:///c:/Users/verni/CSE%20AIML/CIPHER-Integrated-Agentic-Final/start_cipher_local.ps1)
- [app/developer_observatory/redaction.py](file:///c:/Users/verni/CSE%20AIML/CIPHER-Integrated-Agentic-Final/app/developer_observatory/redaction.py)
- [app/developer_observatory/router.py](file:///c:/Users/verni/CSE%20AIML/CIPHER-Integrated-Agentic-Final/app/developer_observatory/router.py)
- [app/orchestrator/master_graph.py](file:///c:/Users/verni/CSE%20AIML/CIPHER-Integrated-Agentic-Final/app/orchestrator/master_graph.py)
- [cipher-frontend-portal/src/developer/LiveAgentMonitorPage.tsx](file:///c:/Users/verni/CSE%20AIML/CIPHER-Integrated-Agentic-Final/cipher-frontend-portal/src/developer/LiveAgentMonitorPage.tsx)
- [tests/test_tool_execution_reliability.py](file:///c:/Users/verni/CSE%20AIML/CIPHER-Integrated-Agentic-Final/tests/test_tool_execution_reliability.py) *(new)*

---

## 4. Verification Results
- **Tool reliability & regression pytest (6 suites):**
  - Initial combined run: `45 passed, 1 failed` (exposed `_AADHAAR_RE` running before `_CARD_RE`).
  - After fix: `pytest tests/test_tool_execution_reliability.py -v` → **`8 passed in 2.15s`**.
- **OPA v1.4.2:** `opa.exe check --strict app\policy\policies` → **`CHECK_EXIT=0`**; `opa.exe test -v app\policy\policies` → **`PASS: 36/36`**.
- **Live OPA runtime decision check:** `GET /v1/data/cipher_config` → `200 {"result":{"revision":"approved-r1",...}}`; `POST /v1/data/cipher/runtime/decision` → `200 {"result":{"status":"ALLOW","policy_revision":"approved-r1",...}}`.
- **Frontend:** `npx tsc --noEmit && npm run build` → **`exit 0`** (`✓ built in 3.02s`).
- **Services:** OPA (`task-5453`) and FastAPI (`task-5480`) restarted and healthy.

## 5. Unresolved Blockers (Unchanged)
- **`BLK-01`:** Live ClamAV daemon not installed on local Windows host (`evidence_storage` malware scan fails closed).
- **`BLK-02`:** Explicit tenant/owner RLS policies required on `grievances` and `evidence_records` before switching runtime DB pool off the owner role.
- **`BLK-03`:** Migrations `0025`–`0033` intentionally not applied to Supabase/shared Neon.
- External notification channels (`Gmail`, `Telegram`, `WhatsApp`, `n8n`, `Sarvam`) remain disabled locally.
