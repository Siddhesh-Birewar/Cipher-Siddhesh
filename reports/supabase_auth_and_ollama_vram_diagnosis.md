# CIPHER — Supabase Auth & Ollama VRAM Diagnosis Report

**Branch:** `contrib/contrib-20261221-setup-validation` (base commit `e74cf04`; `main` untouched at `42fd2f3`)
**Live Database Revision:** `0024_developer_observatory` (migrations `0025` & `0026` **NOT applied**)
**Local Case Memory:** `local_data/case_memory_local.sqlite3` (`69,793` documents / `69,793` BGE-M3 embeddings intact)

---

## 1. Supabase Authentication Failure Diagnosis (Redacted)

| Check | Result |
|---|---|
| **`.env` present / OS `DATABASE_URL` override** | `DOTENV_PRESENT: True`, `OS_ENV_DATABASE_URL_SET: False` |
| **Scheme / Host / Port / DB** | `postgresql+asyncpg` / `aws-1-ap-southeast-1.pooler.supabase.com` / `5432` / `postgres` |
| **Pooler Username Format** | `postgres.dzrbdwvvkeddxljbltzm` (valid Supavisor format) |
| **Password Parsing (redacted)** | `PW_LEN_URLPARSE: 18` (percent-encoded), `PW_LEN_MAKEURL: 16` == `PW_LEN_UNQUOTED: 16`, `HAS_AT_SIGN_COUNT: 1` → **NO URL parsing defect** |
| **TCP Reachability** | `TcpTestSucceeded: True` on port `5432` |
| **Supabase Auth Health (`GoTrue`)** | **`HTTP 200`** (`v2.200.0`) → Project `dzrbdwvvkeddxljbltzm` is **ACTIVE (not paused)** |
| **Direct `asyncpg.connect` (`ssl="require"`, `statement_cache_size=0`)** | **`InvalidPasswordError`**: `password authentication failed for user "postgres"` |

### Conclusion & Action Required
No application parsing, SSL, or pooler-username defect exists. Because credentials cannot be modified or invented automatically, FastAPI backend (`127.0.0.1:8012`) startup remains **`BLOCKED`** until the database password in `.env` (`DATABASE_URL`) is verified/updated against **Supabase Dashboard → Project `dzrbdwvvkeddxljbltzm` → Settings → Database**.

---

## 2. Ollama VRAM & Model Swapping Diagnosis

- **GPU:** `NVIDIA GeForce RTX 4050 Laptop GPU` — **`6,141 MiB` total VRAM** (`5,897 MiB` used, **`24 MiB` free** while `qwen3:8b` is loaded).
- **Loaded Model Residency:** `qwen3:8b` (`4.87 GB` weights, **`7,390,143,446` bytes runtime** at `context_length: 4096`) exceeds physical 6 GB VRAM by ~1.25 GB.
- **Swapping Cause:** `OllamaEmbedClient.embed_batch` in `app/case_memory/pipeline.py` hardcoded `keep_alive: "15m"`, pinning `bge-m3:latest` (`1.08 GB`) in VRAM for 15 minutes and causing repeated eviction/reloading alongside `qwen3:8b`.
- **Minimal Fix Applied (`app/case_memory/pipeline.py`):** Added configurable `keep_alive` parameter defaulting to `OLLAMA_EMBED_KEEP_ALIVE` or `"1m"`, preserving embedding quality and leaving all 69,793 Case Memory records untouched.

---

## 3. Verification Status & Honest Blockers

- **Python regression suite (`9` files):** **`46 passed, 0 failed`** (`34.44s` / verified after `pipeline.py` edit — see commit summary).
- **OPA strict check & Rego tests:** `opa check --strict` exit `0`; `opa test -b app\policy\policies` → **`PASS: 36/36`**.
- **Case Memory SQLite (`local_data/case_memory_local.sqlite3`):** `69,793` documents / `69,793` embeddings **unchanged**.
- **Frontend:** No frontend code modified in this pass; prior `npx tsc --noEmit` + `npm run build` (`3,354` modules) and independent browser inspection remain valid.
- **Live 12-scenario end-to-end integrated backend run:** **`BLOCKED`** on Supabase DB password authentication (FastAPI `8012` cannot connect to PostgreSQL) and 6 GB VRAM laptop GPU contention between `qwen3:8b` (`7.39 GB`) and `bge-m3` (`1.08 GB`).
- **Migrations `0025` & `0026`:** **NOT applied** (live DB target remains `0024_developer_observatory`).
