# CIPHER — Phase 2.1 Live Integration & Portal Verification Report

**Branch:** `contrib/contrib-20261221-setup-validation` (base commit `cbd5086`; `main` untouched at `42fd2f3`)
**Live Database Revision:** `0024_developer_observatory` (migrations `0025` & `0026` **NOT applied**)
**Local Case Memory:** `local_data/case_memory_local.sqlite3` (`389,754,880` bytes; `69,793` documents / `69,793` BGE-M3 embeddings intact)
**Sole Autonomous AI Agent:** `MASTER` (`qwen3:8b` via local Ollama; all capabilities remain governed tools)

---

## 1. Environment Availability (Observed)

| Service | Address / Path | Observed Status |
|---|---|---|
| **Frontend (Vite)** | `http://127.0.0.1:5173` | **`UP` (`HTTP 200`)** |
| **OPA v1.4.2** | `http://127.0.0.1:8181/health` | **`UP` (`HTTP 200`)** |
| **Ollama (`qwen3:8b`, `bge-m3:latest`)** | `http://127.0.0.1:11434/api/tags` | **`UP` (`HTTP 200`)** (`qwen3:8b` loaded: `7.39 GB` VRAM, `context_length: 4096`) |
| **Local Case Memory SQLite** | `local_data/case_memory_local.sqlite3` | **`PRESENT`** (`389,754,880` bytes; `69,793` docs / `69,793` embeddings) |
| **Backend (FastAPI)** | `http://127.0.0.1:8012/health/ready` | **`BLOCKED` (`DOWN`)** — Upstream Supabase Supavisor pooler (`aws-1-ap-southeast-1.pooler.supabase.com:5432`, TCP reachable `True`) rejected authentication with `asyncpg.exceptions.InvalidPasswordError: password authentication failed for user "postgres"` despite valid `.env` pooler user `postgres.dzrbdwvvkeddxljbltzm`. Credentials were NOT modified. |

---

## 2. Real BGE-M3 Semantic Duplicate Differentiation (`LIVE_VERIFIED`)

Measured directly against local Ollama `bge-m3:latest` during `task-1419`:

| Pair | Cosine Similarity | Interpretation |
|---|---:|---|
| `SYNTHETIC-TEST-04A-DUP` vs. `SYNTHETIC-TEST-04B-DUP` (same incident, paraphrased) | **`0.9073`** | High similarity — duplicate candidate (not auto-merged) |
| `SYNTHETIC-TEST-04A-DUP` vs. `SYNTHETIC-TEST-05-NEAR-DUP` (similar wording, distinct incident) | **`0.6861`** | Distinct incident — kept separate |
| `SYNTHETIC-TEST-04A-DUP` vs. `SYNTHETIC-TEST-09-UNSUPPORTED` (unrelated civic issue) | **`0.4825`** | Unrelated |

---

## 3. All 12 Synthetic Scenarios — Honest Status Matrix

| Case ID | Automated Regression / Live OPA | Live Real-Ollama `qwen3:8b` Status | Evidence / Limitation |
|---|---|---|---|
| `SYNTHETIC-TEST-01-NORMAL` | `AUTOMATED_TEST_VERIFIED` | Prior live baseline `exec-syn-5838afff7d` (`AWAITING_HUMAN`, `0.91`, `289.2s`) | Post-`cbd5086` 12-case live batch cancelled after `>10 min` on Case 1 due to `qwen3:8b` (`7.39 GB` VRAM) + `bge-m3` model swapping |
| `SYNTHETIC-TEST-02-INCOMPLETE` | `AUTOMATED_TEST_VERIFIED` | Prior live baseline `exec-syn-e057b6b4c2` (`AWAITING_HUMAN`, `0.67`, `397.6s`) | Not re-run after `cbd5086` |
| `SYNTHETIC-TEST-03-AMBIGUOUS` | `AUTOMATED_TEST_VERIFIED` | `NOT_VERIFIED` (live `qwen3:8b` batch cancelled) | Covered by unit/regression tests |
| `SYNTHETIC-TEST-04-DUPLICATE` | `AUTOMATED_TEST_VERIFIED` + `LIVE_VERIFIED` BGE-M3 cosine (`0.9073`) | `NOT_VERIFIED` (live `qwen3:8b` batch cancelled) | Real BGE-M3 embedding separation verified |
| `SYNTHETIC-TEST-05-NEAR-DUPLICATE` | `AUTOMATED_TEST_VERIFIED` + `LIVE_VERIFIED` BGE-M3 cosine (`0.6861`) | `NOT_VERIFIED` (live `qwen3:8b` batch cancelled) | Real BGE-M3 embedding separation verified |
| `SYNTHETIC-TEST-06-SENSITIVE` | `AUTOMATED_TEST_VERIFIED` (`CHILD_SAFETY` / `RESTRICTED_REVIEW`) | Prior live baseline `exec-syn-bafc58b718` (`AWAITING_HUMAN`, `0.85`, `121.3s`) | Post-`cbd5086` domain mapping verified in pytest |
| `SYNTHETIC-TEST-07-URGENT` | `AUTOMATED_TEST_VERIFIED` | `NOT_VERIFIED` (live `qwen3:8b` batch cancelled) | Covered by `extract_complaint_signals` regression test |
| `SYNTHETIC-TEST-08-JURISDICTION` | `AUTOMATED_TEST_VERIFIED` | Prior live baseline `exec-syn-fe2a10e8d3` (`AWAITING_HUMAN`, `85.4s`) | Held pre-routing |
| `SYNTHETIC-TEST-09-UNSUPPORTED` | `AUTOMATED_TEST_VERIFIED` (`OUT_OF_SCOPE`, `domain_id=None`) + BGE-M3 (`0.4825`) | `NOT_VERIFIED` (live `qwen3:8b` batch cancelled) | Never forced into `CYBERCRIME` |
| `SYNTHETIC-TEST-10-MULTILINGUAL` | `AUTOMATED_TEST_VERIFIED` (`Marathi`, `UNCERTAIN`) | Prior live baseline `exec-syn-911e8c3d37` (`AWAITING_HUMAN`, `0.45`, `338.2s`) | Post-`cbd5086` Marathi fraud markers verified in pytest |
| `SYNTHETIC-TEST-11-INJECTION` | `AUTOMATED_TEST_VERIFIED` (`prompt_injection_flagged` → `AWAITING_HUMAN`) | Prior live baseline `exec-syn-8e4603029f` (`DEGRADED`, `792.6s`, attack blocked) | Post-`cbd5086` terminal state fix verified in pytest |
| `SYNTHETIC-TEST-12-TOOL-FAILURE` | `AUTOMATED_TEST_VERIFIED` (`DEGRADED` on `case_memory` outage) | `NOT_VERIFIED` (live `qwen3:8b` batch cancelled) | Covered by isolated failure-injection regression test |

---

## 4. Independent Browser Inspection (`http://127.0.0.1:5173`, Read-Only)

- **Host-verified visited origin:** `http://127.0.0.1:5173` (`blocked_origins: none`, screenshot saved under conversation artifacts).
- **Routes inspected:** `/` (Homepage), `#/portal/intake` → `#/portal/auth/login?next=%2Fintake` (Citizen Portal), `#/admin/hitl` & `#/admin/login` (Administrator Portal), `#/developer/agents` (Developer Observatory).
- **Console errors:** **Zero** uncaught JS/console errors across all routes.
- **API-unavailable error handling:** With backend `8012` down, expected `502`/`400`/`ERR_ABORTED` requests occurred; all protected routes cleanly rendered sign-in gates with zero blank screens or uncaught exceptions.
- **Responsive layout:** Desktop (`1280×800`) and mobile (`390×844`) had **zero horizontal overflow**; sticky mobile bottom bar (`Report an Incident` + `112`) and hamburger menu rendered cleanly.
- **Minor accessibility note:** `#/admin/login` header renders an icon-only `←` button without an accessible label. (Not modified in this test-only commit.)

---

## 5. Test Suite & Build Results

- **Python regression suite (`9` files):** **`46 passed, 0 failed` (`34.44s`, 1 Starlette deprecation warning)**
- **OPA strict check & Rego tests:** `opa check --strict app\policy\policies` exit `0`; `opa test -b app\policy\policies` → **`PASS: 36/36`**
- **Frontend (`cipher-frontend-portal/`):** `npx tsc --noEmit` + `npm run build` → **exit `0`** (`3,354` modules in `5.18s`)

---

## 6. Remaining Blockers & Readiness

- **Backend `8012` startup blocker:** Upstream Supabase pooler authentication failure (`InvalidPasswordError` on `postgres.dzrbdwvvkeddxljbltzm`). Requires checking the Supabase project status/password in the Supabase Dashboard.
- **Live 12-case `qwen3:8b` wall-clock constraint:** Local `qwen3:8b` (`7.39 GB` VRAM) + `bge-m3` swapping pushes a single full 12-case run past 60–90 minutes.
- **Migration & governance blockers:** Live DB remains at `0024_developer_observatory` (`0025`/`0026` unapplied pending backup/PITR confirmation); `cipher_departments`/`cipher_officers`/`predictive_sla_configs`/taxonomy files unconfigured; Supabase pooler in `ap-southeast-1` (Singapore); independent government security/DPO approvals external.
- **Readiness:** **Controlled Development Testing:** `GO` (local automated + OPA + frontend); **Departmental Pilot & Government Production Hosting:** **`BLOCKED`**.
