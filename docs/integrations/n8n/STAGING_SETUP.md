# CIPHER — Isolated n8n Staging Setup Guide (Phase 2.5 / 2.5.1)

## 1. Safety Guarantees
- Production `.env` remains **`N8N_ENABLED=false`**.
- Production Telegram, Gmail, and the independent Web Portal (`/citizen/intake`) remain unchanged.
- Original `CIPHER - 00 - Core Grievance Processor` (ID: `10piIwZq8QVlFxH7`, `active: false`, Webhook trigger) is preserved unchanged.
- Staging FastAPI runs on **`http://127.0.0.1:8011`** using an isolated SQLite database (`cipher_n8n_staging.db`) and private local evidence directory (`./storage/n8n_staging_evidence`), with **no** production Supabase or channel pollers.

---

## 2. Live n8n Workflow Inventory (Staging)
- **Original Workflow 00 (Unchanged):** `CIPHER - 00 - Core Grievance Processor` — ID: `10piIwZq8QVlFxH7` (`active: false`, Webhook Trigger). Backup export: `docs/integrations/n8n/workflows/00_core_grievance_processor_backup.json`.
- **Staging-Callable Sub-Workflow:** `00 - Core Grievance Processor - Staging Callable` — ID: `7DpqDH9ickxCQH5I` (`active: true`, `Execute Sub-workflow Trigger`, uses `CIPHER Sarvam API` credential `YEfB2trM7dmZoUcN`). Export: `docs/integrations/n8n/workflows/00_core_grievance_processor_staging_callable.json`.
- **Staging Integration Workflow:** `01 - CIPHER API Integration - Staging` — ID: `F9QVs0Wek4nlXhSr` (`active: true`, Webhook Trigger `POST /webhook/cipher-staging-intake`). Export: `docs/integrations/n8n/workflows/01_cipher_api_integration_staging.json`.

---

## 3. Configure & Start n8n with Staging Environment Variables
For a dedicated single-administrator local staging n8n instance (`http://localhost:5678`), Code nodes require both built-in `crypto` and environment-variable access to read staging tokens without hardcoding secrets in workflows:
- `NODE_FUNCTION_ALLOW_BUILTIN=crypto`
- `N8N_BLOCK_ENV_ACCESS_IN_NODE=false`
- `CIPHER_N8N_SERVICE_TOKEN` (loaded from `.env.n8n.staging`)
- `CIPHER_N8N_HMAC_SECRET` (loaded from `.env.n8n.staging`)

Use the helper script to start or restart n8n with these process-scoped variables:
```powershell
.\scripts\start_n8n_with_staging_env.ps1 -RestartRunning
```
*(Never commit `.env.n8n.staging` or write secret values into workflow JSON or documentation.)*

---

## 4. Start & Stop the Isolated FastAPI Staging Server
1. Ensure `.env.n8n.staging` exists (copied from `.env.n8n.staging.example` with fresh secrets).
2. Start staging:
   ```powershell
   .\scripts\start_n8n_staging.ps1
   ```
   Verify health:
   - `GET http://127.0.0.1:8011/health/database`
   - `GET http://127.0.0.1:8011/health/storage`
   - `GET http://127.0.0.1:8011/api/v1/n8n/status` (with `X-N8N-Service-Token` + HMAC headers)
3. Stop staging:
   ```powershell
   .\scripts\stop_n8n_staging.ps1
   ```

---

## 5. Import Procedure (Fresh Instance)
1. Open n8n at `http://localhost:5678`.
2. Import `docs/integrations/n8n/workflows/00_core_grievance_processor_staging_callable.json` as `00 - Core Grievance Processor - Staging Callable`, verify `CIPHER Sarvam API` is selected on node `04 - Sarvam LLM - Structure Grievance`, save, and publish it.
3. Import `docs/integrations/n8n/workflows/01_cipher_api_integration_staging.json` as `01 - CIPHER API Integration - Staging`.
4. Open node `06 - Execute Core Grievance Processor` and replace `REPLACE_WITH_WORKFLOW_00_ID` with the real ID of `00 - Core Grievance Processor - Staging Callable` (`7DpqDH9ickxCQH5I`).
5. Save and publish `01 - CIPHER API Integration - Staging` (exposes `POST http://localhost:5678/webhook/cipher-staging-intake`).

---

## 6. Synthetic Test & Execution Sequence
Send a `POST` to `http://localhost:5678/webhook/cipher-staging-intake`:
```json
{
  "event_id": "evt-staging-001",
  "channel": "telegram",
  "external_account_id": "staging-bot-chat-1",
  "external_message_id": "9001",
  "external_user_id": "staging-user-1",
  "external_chat_id": "chat-1",
  "citizen_language": "English",
  "citizen_message": "My bank account was debited by Rs. 15,000 via an unauthorized UPI transaction yesterday."
}
```
Execution sequence:
1. `01 - Receive Test Event` receives webhook payload.
2. `02 - Validate Test Event` validates required fields (invalid payloads route to `02b - Return Invalid Input 400` returning HTTP `400` without calling AI) and signs `POST /api/v1/n8n/intake/ingest` with `X-N8N-Timestamp` and `X-N8N-Signature`.
3. `03 - FastAPI - Persist Original Message` durably persists the raw citizen message before AI inference.
4. `03a - IF Duplicate Message?` evaluates strict boolean `={{ $json.duplicate === true }}`:
   - **TRUE (Duplicate Branch):** Routes to `03b - Handle Duplicate Message` -> `03c - Return Duplicate Response` (HTTP `200`). Handles `COMPLETED`, `RECEIVED`/`PROCESSING`, `FAILED`, and unknown states without invoking Sarvam, without creating assistant messages, and without calling `ai-failure` or incrementing retries.
   - **FALSE (New Message Branch):** Routes to `03b - Sign Context Request` -> `04 - FastAPI - Retrieve Context`.
5. `05 - Prepare AI Input` maps fields to Workflow 00's input contract (`event_id`, `conversation_id`, `input_channel`, `citizen_language`, `citizen_message`, `previous_messages`, `already_asked_fields`, `required_fields`, `evidence_metadata`, `submitted_at`).
6. `06 - Execute Core Grievance Processor` invokes `00 - Core Grievance Processor - Staging Callable` (`7DpqDH9ickxCQH5I`) and runs live Sarvam LLM (`sarvam-105b-conversations`).
7. `07 - Validate AI Result` flattens `structured_grievance`, maps `follow_up.question_text`, and signs `POST /api/v1/n8n/intake/ai-result`.
8. `08 - FastAPI - Persist AI Result` -> `09 - Return Validated Result` returns the FastAPI-validated response (`official_grievance_registered: false`).

### Concurrency Limitation
- `03a - IF Duplicate Message?` prevents sequential duplicate AI execution, and PostgreSQL/SQLite unique index `uq_intake_messages_channel_account_external` guarantees at most one `intake_messages` row per `(channel, external_account_id, external_message_id)`.
- However, if two identical webhook deliveries arrive nearly simultaneously before the first transaction commits `intake_messages`, both requests may pass initial `SELECT` checks; the second request blocks on the unique index, catches `IntegrityError`, and returns `duplicate: true` only after the first commits (and two concurrent requests for a brand-new conversation may briefly race in `_resolve_or_create_channel_conversation`).

### Phase 2.6A Verification Summary
- Verified on `F9QVs0Wek4nlXhSr` executions `#59` (first delivery -> Sarvam `#60`), `#61` (duplicate `COMPLETED` -> `03c`), `#62` (duplicate `FAILED` -> `03c`, `processing_attempts` unchanged at `1`), `#63` (new message -> Sarvam `#64`), `#65` (invalid input -> `02b` HTTP `400`).
- Workflow backups: `01_cipher_api_integration_staging_pre_duplicate_fix.json` and `01_cipher_api_integration_staging_post_duplicate_fix.json`.

## 7. Failure Handling
- Errors from `06 - Execute Core Grievance Processor` or `07 - Validate AI Result` route via `onError: "continueErrorOutput"` to `10a - Sign AI Failure` -> `10 - FastAPI - Report AI Failure` (`POST /api/v1/n8n/intake/ai-failure`) -> `11 - Return Controlled Error` (HTTP `502`).
- Original citizen text remains untouched in `intake_messages` and retry attempts are capped at `MAX_N8N_RETRY_ATTEMPTS = 5`.
