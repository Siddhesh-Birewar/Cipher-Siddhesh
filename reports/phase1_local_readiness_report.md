# CIPHER — Phase 1 Local-Only Architecture & Readiness Report

- **Workspace:** `C:\CIPHER-Contributor-Workspaces\contrib-20261221\CIPHER_Unofficial`
- **Branch:** `contrib/contrib-20261221-setup-validation` (branched from `main` at `42fd2f37d64e9582ebe1b2587217c1d6e3690ff6`)
- **Mode:** 100% local-only (`STORAGE_BACKEND=local`, `CASE_MEMORY_BACKEND=local`, `AI_PROVIDER=ollama`, `AI_OFFLINE_ONLY=true`, `SARVAM_LLM_ENABLED=false`)
- **External APIs:** Zero Supabase calls/writes, zero Sarvam API calls/credits consumed.
- **Out-of-Scope Channels:** WhatsApp, Telegram, Gmail, and n8n workflow logic/configs **completely untouched**.

---

## 1. Environment & Resource Verification

| Check | Result |
|---|---|
| Disk free (`C:`) | `129.0 GB` free |
| RAM | `15.65 GB` total (`3.15 GB` free at check time) |
| Python backend `.venv` | `3.11.2` (`pip check`: `No broken requirements found.`) |
| Frontend (`cipher-frontend-portal/`) | `npm ci`, `npm run typecheck` (exit `0`), `npm run build` (exit `0`, `2.62s`) |
| Ollama (`127.0.0.1:11434`) | Healthy; `qwen3:8b`, `bge-m3:latest`, `glm-ocr:latest` verified |
| `bge-m3:latest` full `/api/tags` digest | `7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab` |
| Cross-machine BGE-M3 digest parity | `EXACT_CROSS_MACHINE_PARITY_REQUIRES_OWNER_VERIFICATION` |
| `OLLAMA_NUM_PARALLEL` host conflict | Host env sets `4`; local `.env` and process override set `1` (max allowed `2`) |
| OPA (`app/policy/.bin/opa.exe`) | `v1.4.2`, `opa check --strict` exit `0`, `opa test -b app/policy/policies` **`PASS: 20/20`** |

---

## 2. Portable Repairs Made (on `contrib/contrib-20261221-setup-validation`)

1. **`.gitignore`:** Anchored line 30 from `storage/` → `/storage/` so `app/storage/` is tracked by Git.
2. **`app/storage/` package reconstructed from actual call sites** (no files copied from other local repos):
   - `app/storage/__init__.py`
   - `app/storage/base.py` (`PrivateObjectStorage`)
   - `app/storage/local_private.py` (`LocalPrivateStorage` with path-traversal rejection, safe key sanitization, atomic writes, HMAC-SHA256 actor-bound signed URLs)
   - `app/storage/supabase_storage.py` (`SupabaseStorageAdapter`, `SupabaseStorageError` preserved for production; unused in local-only mode)
   - Verified clean import of `app.main`, `app.citizen.portal_auth`, and `app.evidence.service` (with `OLLAMA_NUM_PARALLEL=1`).
3. **Dependencies:**
   - Added `altcha>=2.6.0` to `requirements.txt`.
   - Added `requirements-case-memory.txt` (`pyarrow>=18.0.0`) as an optional Case Memory preparation dependency file.
4. **Windows Policy File Integrity (`.gitattributes`):**
   - Added LF rule for `docs/reference_policies/india/source_documents/*.html` and `binary` rule for `*.pdf`.
   - Diagnosed `CERTIn_Directions_70B.html`: Git blob matches `source_register.json` (`bfa0ca433e93a3bf`); failure was caused by Windows CRLF checkout.
   - Diagnosed `RBI_CustomerProtection_UnauthElectronicBanking_2017.html`: Git blob (`e0d210bddeb4b6dd`) itself differs from `source_register.json` (`1fffff0f5903d63f`). Expected checksum was **not** altered; requires owner verification of the original HTML bytes.
5. **Local Case Memory SQLite Retrieval Adapter:**
   - Added `app/case_memory/local_sqlite_retrieval.py` (`LocalSqliteCaseMemoryBackend`) backed by `local_data/case_memory_local.sqlite3`.
   - Added `case_memory_backend` (`"pgvector"` default, `"local"` for offline SQLite) and `case_memory_local_db_path` to `app/config.py` and `.env.example`.
   - Wired `CASE_MEMORY_BACKEND=local` into `CaseMemoryRetrievalService` while preserving the production PostgreSQL/pgvector code path unchanged.
   - Strictly enforces `collection_name`, `access_scope`, `is_negative_eval = 0`, `CHILD_SAFETY` → `NO_CORPUS_AVAILABLE`, `WOMEN_SAFETY` → `RESTRICTED_WOMEN_SAFETY` (`ACCESS_DENIED` for unauthorized roles), `citizen` → `ACCESS_DENIED`, and `has_documented_resolution = False`.
6. **Regression Tests (`tests/test_local_only_phase1.py`):**
   - Local storage upload/retrieve/delete/signed URL verification & path-traversal rejection.
   - Local SQLite Case Memory collection scoping, `is_negative_eval = 0`, and `RESTRICTED_WOMEN_SAFETY` enforcement.

---

## 3. Verified Local Case Memory Sample Retrieval (`bge-m3:latest`, 20-doc sample)

| Query Domain | Actor Role | Status | Matches | Top Sim | `has_documented_resolution` |
|---|---|---|---|---|---|
| `CHILD_SAFETY` | `admin` | `NO_CORPUS_AVAILABLE` | `0` | — | — |
| `WOMEN_SAFETY` | `citizen` | `ACCESS_DENIED` | `0` | — | — |
| `WOMEN_SAFETY` | `admin` | `OK` | `3` | `0.5957` | `False` |
| `ONLINE_FRAUD` | `investigator` | `OK` | `3` | `0.5791` | `False` |
| `CYBERCRIME` | `investigator` | `OK` | `2` | `0.5580` | `False` |

---

## 4. Full Canonical BGE-M3 Local Index Build

- **Corpus:** `Data/Data/real_world/v1/case_memory/case_memory_corpus.parquet` (`22,460,560` bytes, SHA-256 `f28e3f682f7b34709c5cfecb7835ec7d19a2aafc99f040c404ef978bf6feb4d0`, `99,214` rows)
- **Target unique eligible documents:** `69,793`
  - `cipher_cybercrime_memory`: `21,620`
  - `cipher_online_fraud_memory`: `38,586`
  - `cipher_women_safety_restricted_memory`: `8,844`
  - `cipher_hinglish_scam_positive_aux`: `633`
  - `cipher_hinglish_benign_negative_eval`: `110`
- **Duplicates collapsed:** `126` eligible (+ `2` in holdout = `128`)
- **Excluded from production retrieval:** `7,424` validation + `21,871` holdout rows
- **Build Status:** Full resumable build (`--batch-size 32`) **started in background** writing to `local_data/case_memory_local.sqlite3` (log: `local_data/full_build.log`). Previously verified 20-doc sample is reused automatically. Check `local_data/case_memory_local_manifest.json` and `local_data/full_build.log` for final counts upon completion.

---

## 5. Test Results

- **OPA:** `PASS: 20/20` (`opa test -b app/policy/policies`)
- **Core + Phase 1 Pytest (`8` files):** **`52 passed, 2 skipped, 4 failed`**
  - `tests/test_local_only_phase1.py`: **2/2 PASS**
  - `tests/test_developer_observatory.py`: **8/8 PASS**
  - **4 remaining failures (all honestly reported):**
    1. `test_india_policy_reference_library_and_59_subcategory_matrix` — `RBI_CustomerProtection_UnauthElectronicBanking_2017.html` SHA-256 mismatch at `HEAD`.
    2. `test_live_supabase_predictive_summary_and_isolation` — expects live PostgreSQL/Supabase `public.grievances` table.
    3. `test_live_supabase_ops_summary_case_memory_and_orchestrator` — expects live PostgreSQL/Supabase `public.cipher_departments` table.
    4. `test_alembic_single_head_and_fresh_upgrade_base_to_head` — hardcoded stale head `0014_unified_intake_engine`; actual single head is `0024_developer_observatory`.

---

## 6. Remaining Gaps Requiring Follow-Up / Owner Input

1. **Local SQLite vs PostgreSQL Operational DB:** The 24 Alembic migrations and raw `public.*` / pgvector SQL queries target PostgreSQL (no local `psql` or Docker is installed on this machine). Full live end-to-end persistence of grievances/admin mutations requires either a local PostgreSQL+pgvector installation or dedicated SQLite operational schema compatibility fixes.
2. **Local Citizen/Admin Auth Provider:** Citizen portal auth (`app/citizen/portal_auth.py`) still delegates identity verification to `fetch_supabase_user`. Developer Observatory auth works 100% locally via Argon2id. A local-only citizen/admin auth provider is needed for full Supabase-free browser login.
3. **Owner Verification Needed:**
   - Full canonical `bge-m3:latest` SHA-256 digest (for cross-machine embedding parity).
   - Original bytes of `RBI_CustomerProtection_UnauthElectronicBanking_2017.html` vs `source_register.json`.
