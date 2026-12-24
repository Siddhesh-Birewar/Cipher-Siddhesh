# CIPHER n8n Production Promotion & Verification Record

- **Date (UTC):** 2026-12-11
- **Runtime:** Windows Local n8n (`http://127.0.0.1:5678`, sole application backend) + Local Next.js Web Portal (`http://127.0.0.1:3000`) + Production Supabase PostgreSQL & Private Storage (`dzrbdwvvkeddxljbltzm.supabase.co`, Alembic head `0014_unified_intake_engine`)
- **Legacy Workflow Status:** `CIPHER - 00 - Core Grievance Processor` (`10piIwZq8QVlFxH7`) preserved untouched (`active = 1`).
- **Backups:**
  - `docs/integrations/n8n/workflows/backups/pre_unified_engine/`
  - `docs/integrations/n8n/workflows/backups/pre_promotion_20261211/`
- **Production Credential-Free Exports:** `docs/integrations/n8n/workflows/production/`

---

## 1. Live Promoted Workflow Inventory (`C:\Users\Shubham\.n8n\database.sqlite`)

| Workflow | ID | Active | Preserved Webhook / Reply `webhookId` | Notes |
| --- | --- | --- | --- | --- |
| `00 - CIPHER Core Grievance Processor` | `aqNyJOxIWRKWgdrs` | `1` (active) | N/A (`executeWorkflowTrigger`) | Authoritative shared conversation & draft engine |
| `01 - CIPHER Application API` | `c4f13sbrRlon2X95` | `1` (active) | `ac8bd182-b4ba-406c-8f26-3fcf4799fd7a` (`Portal API Webhook`) | Web Portal API + auth/session guard |
| `02 - CIPHER Telegram Intake` | `Ir69KVHCOONTKtEQ` | `1` (active) | `0af90982-a2db-4831-a779-33a9697f33c5` (`Send Localized Telegram Reply`) | Polls `@CIPHER_Intake_Bot` |
| `03 - CIPHER Gmail Intake` | `SVFIJJkQJ2IaS8uV` | `1` (active) | `f20ae179-3353-4753-8e7a-cb983781ab9e` (`Reply in Thread (gmail.modify)`) | Polls `thecoresapiens@gmail.com` |
| `04 - CIPHER Evidence Processing` | `LNndPkbd3utUplFJ` | `1` (active) | `131959e2-d18a-4aa2-8aca-e934356624c2` (`Officer Trigger Webhook`) | Mode-isolated Online Sarvam & Local CLI queues |
| `05 - CIPHER WhatsApp Intake` | `GNdoUYCiW0crgHOb` | `0` (**inactive**) | `9bbd5512-c818-4d71-9a42-ab33fa6235f7` (`WhatsApp Webhook Trigger`) | Kept deactivated pending Meta WABA asset permission |
| `06 - CIPHER Failure Management` | `iaE1y8Rfa2KsGQxx` | `1` (active) | N/A (`errorTrigger` + `scheduleTrigger`) | Sanitized error capture, retry & outbox claim |

- **Duplicate active workflow names:** `[]` (none)
- **Promotion Method:** `n8n import:workflow` followed by dependency-ordered `n8n publish:workflow` (`06` -> `00` -> `04` -> `01` -> `02` -> `03`; `05` kept deactivated).

---

## 2. Verified n8n Credentials (Names & IDs Only)

| Credential Name | ID | Type |
| --- | --- | --- |
| `CIPHER Gmail Official` | `ioG4tJRUZCFTfb5X` | `gmailOAuth2` |
| `CIPHER Internal Webhook Auth` | `9ER7g7LiAEX6ozip` | `httpHeaderAuth` |
| `CIPHER Meta WhatsApp Cloud API` | `BnnLdT5jgaqsTelY` | `httpHeaderAuth` |
| `CIPHER Sarvam API` | `YEfB2trM7dmZoUcN` | `httpHeaderAuth` |
| `CIPHER Sarvam Document` | `bxqpgY3yUqvpA3id` | `httpHeaderAuth` |
| `CIPHER Sarvam LLM` | `G3u5wko8RkfhvP65` | `httpHeaderAuth` |
| `CIPHER Sarvam Translation` | `u9LbijA74en8rJwe` | `httpHeaderAuth` |
| `CIPHER Sarvam Vision` | `FhTQVxWkyLjeQ6s7` | `httpHeaderAuth` |
| `CIPHER Sarvam Voice` | `Q88MskH7Hlbjo58T` | `httpHeaderAuth` |
| `CIPHER Supabase Postgres` | `vkiKkKTshVm1ZwK7` | `postgres` |
| `CIPHER Supabase Storage API` | `fu1AVuIVeQdI7U4b` | `httpHeaderAuth` |
| `CIPHER Telegram Official` | `Hp77hfQMzCwTQgUs` | `telegramApi` |

---

## 3. Schema, RPC & Runtime Fixes Applied During Promotion

1. **Supabase RPCs (`deploy/local/supabase_n8n_rpcs.sql`):**
   - `cipher_claim_due_failure`: fixed PK column reference from `id` to `failure_id` (`text`).
   - `cipher_register_grievance_atomic`: aligned `INSERT INTO public.grievances` with production schema columns and updated `conversations.session_state = 'SUBMITTED'`.
2. **Workflow SQL / FK / Node Fixes (`docs/integrations/n8n/workflows/production/`):**
   - Switched all `Switch v3.2` fallback settings to `parameters.options.fallbackOutput = "extra"`.
   - Added atomic CTE provisioning (`ensure_conv`, `ensure_draft`, `ensure_ev`) and partial unique index predicate on `intake_messages`.
   - Set `alwaysOutputData: true` on non-queue lookup/insert nodes (`n00-barrier`, `n00-persist-msg`, `n00-outbox-ins`, `n00-rev-save`, `n01-auth-pg`, `n01-art-pg`, `n02-ev-ins`, `n03-att-job`, `n05-dedup`).
   - Fixed `n03-pg` (`gmail_messages`), `n02-pg` (`telegram_updates`), `n06-rep` (`sanitized_diagnostic_message`), and `n06-classify` Telegram bot token redaction regex.
3. **Host Runtime Environment:**
   - Persistently configured Windows User environment variable `N8N_BLOCK_ENV_ACCESS_IN_NODE=false` alongside `NODES_EXCLUDE=["n8n-nodes-base.localFileTrigger"]` so `$env` expressions and local extraction CLI operate across restarts started via `scripts/start_cipher_local.ps1`.

---

## 4. Verification Classification

### A. Live Verified
- **Service Health:** `http://127.0.0.1:5678/healthz` -> `200 {"status":"ok"}`; Next.js Web Portal `/citizen/intake` -> `200`.
- **Portal API & Access Control (`01` `c4f13sbrRlon2X95`):**
  - `modes.status` -> `200` (`online.available: true`, `offline.available: true`)
  - `health.status` -> `200` (`db: "postgres"`)
  - `telemetry.status` without `Authorization` -> rejected (`500`, recorded by `06` as `AUTHORIZATION_FAILURE`)
  - `telemetry.status` with Bearer token -> `200`
- **Unified Core Processor Online (`01` + `00` `aqNyJOxIWRKWgdrs`):**
  - `message.online` via live Sarvam (`/v2/chat/completions`) -> `200` (executions `9209`/`9210`), `conversations` & `grievance_drafts` persisted, session lock released.
- **Unified Core Processor Local / Offline (`01` + `00`):**
  - `message.offline` via live local Ollama (`qwen3:8b`) -> `200` on identical workflow definitions (executions `9120`/`9121`, `domain_code: "water_supply"`, `processing_mode: "local"`, lock released).
  - Subsequent attempts (`9216` host CUDA `llama-server` initialization failure `0xc0000409`; `9238` `90000ms` timeout) failed closed without silent fallback to Sarvam and were captured by Workflow `06` (`9221`/`9222`, `9251`).
- **Review & Atomic Idempotent Registration (`01` + `00`):**
  - `grievance.review` -> `200` `AWAITING_CONFIRMATION` (executions `9223`/`9224`).
  - `grievance.confirm` #1 -> `200` (`CIPHER-20261211-7B5967`, `already_registered: false`, `delivery_outbox` + `grievances` rows created; executions `9225`/`9226`).
  - `grievance.confirm` #2 -> `200` (`already_registered: true`, identical `grievance_id`; executions `9227`/`9228`). Synthetic test rows cleaned afterward.
- **Scheduled Orchestrators:**
  - `02 - CIPHER Telegram Intake` (`Ir69KVHCOONTKtEQ`): live poll `9249` (`success`). (Note: intermittent `409 Conflict` when poll ticks/another poller overlap — e.g. `9217` — was captured cleanly by `06`.)
  - `04 - CIPHER Evidence Processing` (`LNndPkbd3utUplFJ`): live poll `9248` (`success`), plus local `app.evidence.cli --mode extract-by-id` synthetic verification (`EXTRACTED`, `tesseract v5.4.0.20240606`).
  - `06 - CIPHER Failure Management` (`iaE1y8Rfa2KsGQxx`): scheduled poll (`9103` `success`) and Error Trigger persistence (`9251` `success`).
- **Direct Live Endpoint Checks (Pre-Promotion):**
  - Sarvam LLM (`200`), Voice STT/TTS (`200`), Document AI `/doc-ai/v1/job/parse` (`201` -> `200 completed`), Vision `gemma4` (`200`), Translation `mayura:v1` (`200`), and Supabase private buckets (`cipher-evidence-originals`, `cipher-evidence-derived`, `cipher-grievance-exports`).

### B. Automated / Unit Verified
- `.\.venv\Scripts\python.exe -m pytest -v`: **`84 passed, 14 warnings in 261.52s`** (graph connectivity, contract integrity, migrations, idempotency, unified engine, WhatsApp proxy/webhook verification, confirmation/registration, evidence extraction, failure management).
- Secret hygiene scan across `docs/integrations/n8n/workflows/production/` and `docs/integrations/n8n/workflows/backups/`: **`[]` (0 secret matches)**.

### C. External / Blocked (Pending User/External Action)
- **WhatsApp (`05` `GNdoUYCiW0crgHOb`, `active=0`):** Meta WABA `1068086146303178` returns HTTP `400` (`GraphMethodException code 100, subcode 33`) because the Meta Business Suite asset is not yet assigned to the System User. Keep `05` deactivated until assigned.
- **Live External Citizen Messages (`02` Telegram & `03` Gmail):** Full end-to-end citizen inbound message + thread reply has not yet run on `03` (`latest_success: None` post-promotion because no new email arrived during the verification window) and on `02` beyond `getUpdates` polling; requires an external sender message to `@CIPHER_Intake_Bot` / `thecoresapiens@gmail.com`.
