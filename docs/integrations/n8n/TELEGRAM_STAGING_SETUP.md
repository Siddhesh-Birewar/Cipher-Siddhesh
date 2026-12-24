# CIPHER — Telegram Intake Staging Setup & Verification (Phase 2.6B)

## 1. Staging Identity & Credentials
- **Workflow Name:** `02 - CIPHER Telegram Intake - Staging`
- **Workflow ID:** `VApGk8iFkV9XiF5M` (Published & active in staging n8n)
- **Staging Bot:** `@CIPHER_Staging_Intake_Bot` (Numeric Bot ID: `9020046829`)
- **n8n Credential (by name only):** `CIPHER Telegram Staging` (ID: `Z0WtrgYTNcHeClcp`, type `telegramApi`)
- **Shared Workflows Reused:**
  - `01 - CIPHER API Integration - Staging` (`F9QVs0Wek4nlXhSr`) via `POST http://127.0.0.1:5678/webhook/cipher-staging-intake`
  - `00 - Core Grievance Processor - Staging Callable` (`7DpqDH9ickxCQH5I`) using `CIPHER Sarvam API`

## 2. Webhook Security & Reverse Proxy
- **Webhook-Only Reverse Proxy:** [scripts/n8n_webhook_proxy.py](file:///D:/CIPHER%20-%20Agentic%20AI/scripts/n8n_webhook_proxy.py) listens on `127.0.0.1:5680` -> `127.0.0.1:5678`.
  - Allows `/webhook/*` only (`/webhook-test/*` disabled by default).
  - Blocks `/`, `/rest/*`, `/api/*`, `/assets/*`, `/credentials`, `/signin`, traversal (`..`, `%2e`), and oversized payloads (`>22 MiB`, HTTP `413`).
- **Cloudflare Quick Tunnel:** `cloudflared tunnel --url http://127.0.0.1:5680` (temporary HTTPS hostname; changes on restart).
- **n8n Startup Env:** `N8N_WEBHOOK_URL=https://<tunnel-host>/`, `N8N_PROXY_HOPS=1`, `N8N_EDITOR_BASE_URL=http://localhost:5678/`.
- **Telegram Trigger v1.5 Security:** Internally generates `secret_token`, registers it via `setWebhook` (`drop_pending_updates: true`), and validates `x-telegram-bot-api-secret-token` via `crypto.timingSafeEqual` (HTTP `403` on mismatch).

## 3. Node Architecture (25 Nodes)
1. `01 - Telegram Trigger` (`telegramTrigger` v1.5, `updates: ["message"]`)
2. `02 - Normalize Telegram Update` (extracts `update_id`, `chat.id`, `from.id`, `language_code`, exact `text`/`caption`, attachment metadata; scopes `external_account_id="9020046829"`)
3. `03 - Is Private Chat?` -> `04 - Ignore Bot Messages` (groups/channels/bots stop silently)
4. `05 - Detect Telegram Command` -> `06 - Handle Start` / `07 - Handle Help` (no draft or Sarvam call)
5. `08 - Is Attachment Present?`
   - **Text-only:** `09 - Process Text Through CIPHER` (`http://127.0.0.1:5678/webhook/cipher-staging-intake`) -> `10 - Is Validated Response Available?` -> `16 - Send Telegram Response`
   - **Attachment:** `11 - Prepare Media Ingest Payload` -> `12 - Persist Media Message` -> `12b - IF Duplicate Media Update?` -> `13 - Download Telegram File` -> `14 - Upload Evidence to FastAPI` (exact multipart HMAC to `POST /api/v1/n8n/evidence`) -> `15 - Has Text Caption?`:
     - **Media-only:** `17 - Media-Only Acknowledgment` (no Sarvam call; OCR/transcription not yet implemented)
     - **Caption + Media:** `15b..15g` (context -> `7DpqDH9ickxCQH5I` -> `ai-result` -> `16 - Send Telegram Response`)
6. `18 - Handle Controlled Failure` (neutral error message; bounded retries `maxTries: 3` on Telegram send nodes).

## 4. Verification Summary
- **Live Telegram Executions (`VApGk8iFkV9XiF5M`, `chat.id: 6682960763`):** `#73` (`/start`), `#74` (English UPI grievance), `#77` (`/help`), `#89` (`/start`), `#90` & `#93` (multi-turn UPI grievance + reference ID), `#96` (`/start`), `#97` (post-tunnel-restart English grievance + reference ID).
- **Controlled Staging Tests:** 3-turn continuity (`conv-1a6d1273e9a5`), Hindi & Marathi text, concurrent same-chat locking (`convs=1, drafts=1, msgs=2`), photo/PDF/voice multipart HMAC evidence upload (`STORED_PENDING_EXTRACTION`), confirmation safeguards (`400`/`409`), and `0` official grievances registered.

## 5. Shutdown Procedure
Stop FastAPI staging (`.\scripts\stop_n8n_staging.ps1`), stop the webhook proxy (`127.0.0.1:5680`), stop `cloudflared`, and unpublish `VApGk8iFkV9XiF5M` if staging is idle. Production `.env` remains `N8N_ENABLED=false`.
