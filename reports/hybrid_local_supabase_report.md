# CIPHER — Hybrid Local PC Runtime, Supabase Integration & Case Memory Isolation Report

- **Date:** 2026-12-21
- **Workspace:** `C:\CIPHER-Contributor-Workspaces\contrib-20261221\CIPHER_Unofficial`
- **Branch:** `contrib/contrib-20261221-setup-validation` (branched from `main` at `42fd2f3`)
- **Status:** **BLOCKED ON IPv4 DATABASE POOLER URI** (everything else verified operational & ready)
- **Out-of-Scope Channels:** WhatsApp, Telegram, Gmail, and n8n **completely untouched**.
- **Sarvam API:** **`SARVAM_LLM_ENABLED=false`**; zero Sarvam API keys copied, zero Sarvam credits consumed.

---

## 1. Architecture & Verified Component Status

| Component | Target | Observed Status |
|---|---|---|
| Frontend (`cipher-frontend-portal/`) | Local Vite (`127.0.0.1:5173`) | `npm run typecheck` exit `0`, `vite build` exit `0` (`3,347` modules) |
| Backend (FastAPI) | Local Uvicorn (`127.0.0.1:8010`) | Imports cleanly (`app.main`, `app.citizen.portal_auth`, `app.evidence.service`) with `OLLAMA_NUM_PARALLEL=1` |
| Supabase Auth | `https://dzrbdwvvkeddxljbltzm.supabase.co` | **`HTTP 200 OK`** (`GoTrue v2.200.0`) |
| Supabase Storage | `STORAGE_BACKEND=supabase` | **`HTTP 200 OK`** — 4 private buckets confirmed: `cipher-evidence`, `cipher-evidence-originals`, `cipher-evidence-derived`, `cipher-grievance-exports` |
| Supabase PostgreSQL (Direct Host) | `db.dzrbdwvvkeddxljbltzm.supabase.co:5432` | **BLOCKED:** `socket.gaierror [Errno 11001] getaddrinfo failed` (direct host is IPv6-only; this PC requires the **IPv4 Pooler URI** `aws-0-<region>.pooler.supabase.com:5432` or `:6543`) |
| Supabase PostgREST | `/rest/v1/*` | `HTTP 403 (code 42501)` — expected under `0009_harden_default_acls` RLS/ACL hardening |
| Local Case Memory | `local_data/case_memory_local.sqlite3` (`371.7 MB`) | **VERIFIED:** `69,793` unique docs & `69,793` `bge-m3:latest` embeddings (`0` failed) |
| Embedding Write Guard | `app/case_memory/pipeline.py` | **VERIFIED:** `CASE_MEMORY_BACKEND=local` raises `RuntimeError`, blocking any remote Supabase embedding writes |
| Ollama (`127.0.0.1:11434`) | `qwen3:8b`, `bge-m3:latest`, `glm-ocr:latest` | Healthy; `bge-m3:latest` digest `7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab` |
| OPA (`app/policy/.bin/opa.exe`) | `v1.4.2` (`windows/amd64`) | `opa check --strict` exit `0`, **`opa test -b app/policy/policies` `PASS: 20/20`** |

---

## 2. Local Case Memory Isolation & Exact Counts

- **DB Path:** `C:\CIPHER-Contributor-Workspaces\contrib-20261221\CIPHER_Unofficial\local_data\case_memory_local.sqlite3` (`371.7 MB`, git-excluded)
- **Canonical Corpus:** `Data/Data/real_world/v1/case_memory/case_memory_corpus.parquet` (`99,214` rows, SHA-256 `f28e3f682f7b34709c5cfecb7835ec7d19a2aafc99f040c404ef978bf6feb4d0`)
- **Total Unique Indexed:** **`69,793`** (`69,773` generated + `20` reused, `0` failed)
  - `cipher_cybercrime_memory`: **`21,620`**
  - `cipher_online_fraud_memory`: **`38,586`**
  - `cipher_women_safety_restricted_memory`: **`8,844`**
  - `cipher_hinglish_scam_positive_aux`: **`633`**
  - `cipher_hinglish_benign_negative_eval`: **`110`**
- **Excluded / Reconciled:** `126` eligible duplicates (+ `2` holdout = `128`), `7,424` validation, `21,871` holdout
- **Vector Specs:** `1,024` dims, L2 norm `0.9999999999999991`–`1.0000000000000009`, digest `7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab`
- **Cross-Machine Parity:** `EXACT_CROSS_MACHINE_PARITY_REQUIRES_OWNER_VERIFICATION`
- **Idempotency Re-run:** `Target docs: 69793 | Already embedded (reused): 69793 | Pending: 0`

### Full-Corpus Retrieval Benchmark (`CaseMemoryRetrievalService`, `backend="local"`)

| Domain | Role | Status | Matches | Latency | Top Sim | Collection | `has_documented_resolution` |
|---|---|---|---|---|---|---|---|
| `CHILD_SAFETY` | `admin` | `NO_CORPUS_AVAILABLE` | `0` | `0.1 ms` | — | — | — |
| `WOMEN_SAFETY` | `citizen` | `ACCESS_DENIED` | `0` | `0.0 ms` | — | — | — |
| `WOMEN_SAFETY` | `admin` | `OK` | `5` | `11,721.2 ms` (cold load) | `0.6695` | `cipher_women_safety_restricted_memory` | `False` |
| `ONLINE_FRAUD` | `investigator` | `OK` | `5` | `3,128.2 ms` | `0.7325` | `cipher_online_fraud_memory` | `False` |
| `CYBERCRIME` | `investigator` | `OK` | `5` | `2,327.4 ms` | `0.7224` | `cipher_cybercrime_memory` | `False` |

---

## 3. Startup & Shutdown Scripts

- **Start:** `.\scripts\start_cipher_hybrid.ps1` (verifies Ollama, OPA, local SQLite DB, checks port conflicts, enforces `OLLAMA_NUM_PARALLEL=1`, `SARVAM_LLM_ENABLED=false`, `CASE_MEMORY_BACKEND=local`, starts FastAPI on `http://127.0.0.1:8010` and Vite on `http://127.0.0.1:5173`, writes PIDs to `local_data\pids.json`, logs to `local_data\logs\`).
- **Stop:** `.\scripts\stop_cipher_hybrid.ps1` (stops only the recorded PIDs).

---

## 4. Exact Single Action Needed to Reach `READY FOR LOCAL DEVELOPMENT`

Replace `DATABASE_URL` in the untracked local `.env` with the **Supabase IPv4 Session/Transaction Pooler URI** (from Supabase Dashboard → **Connect** → *Session pooler*, format `postgresql+asyncpg://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres`). Because `db.dzrbdwvvkeddxljbltzm.supabase.co` is IPv6-only, it fails DNS resolution on this IPv4 host.

Once updated:
1. Verify live `alembic_version` against repo head `0024_developer_observatory`.
2. Run `.\scripts\start_cipher_hybrid.ps1`.
3. Execute the live Supabase citizen-to-admin & Developer Observatory browser tests and the 2 live Supabase pytest suites (`test_live_supabase_predictive_summary_and_isolation`, `test_live_supabase_ops_summary_case_memory_and_orchestrator`).

---

## 5. Additional Honest Findings

- **Alembic repo head:** `0024_developer_observatory (head)` verified. Updated `tests/test_migrations_and_integrity.py:36`; line 62 still fails because the test itself runs an older SQLite subset up to `0014_unified_intake_engine` rather than `head`.
- **Policy HTML checksum:** `CERTIn_Directions_70B.html` matches Git blob (`bfa0ca433e93a3bf`, protected by `.gitattributes`). `RBI_CustomerProtection_UnauthElectronicBanking_2017.html` differs even at `HEAD` (`e0d210bddeb4b6dd` vs expected `1fffff0f5903d63f`).
- **Secrets:** Zero secrets, service-role keys, passwords, or connection strings were printed or committed.
