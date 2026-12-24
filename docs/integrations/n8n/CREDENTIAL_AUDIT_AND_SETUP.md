# CIPHER n8n Credential Audit & Setup

> [!CAUTION]
> Never store, log, screenshot, or commit API keys, secrets, OAuth tokens, or Postgres passwords into workflow exports, docs, or Git. All secrets live solely inside the local n8n encrypted credential store (`C:\Users\Shubham\.n8n\database.sqlite`) and protected `.env`.

## Complete n8n Credential Audit Table

| Credential Name | n8n Type (`id`) | Service / Header Purpose | Assigned Workflows | Verification / Status | Manual Setup / Notes |
|---|---|---|---|---|---|
| `CIPHER Gmail Official` | `gmailOAuth2` (`ioG4tJRUZCFTfb5X`) | Official intake mailbox `thecoresapiens@gmail.com` (`gmail.modify`) | Workflow 03 | **VERIFIED** (OAuth token stored, `active=true`) | None |
| `CIPHER Meta WhatsApp Cloud API` | `httpHeaderAuth` (`BnnLdT5jgaqsTelY`) | Outbound Graph API `v27.0` (`Authorization: Bearer <token>`, System User) | Workflow 05 | **VERIFIED** (`debug_token` `200`, `SYSTEM_USER`, `expires_at=0`; test number `+1 555-637-9096`) | Assign WABA `1068086146303178` asset to System User in Meta Business Suite for `/{WABA_ID}/subscribed_apps` |
| `CIPHER Supabase Postgres` | `postgres` (`vkiKkKTshVm1ZwK7`) | Authoritative PostgreSQL (`db.dzrbdwvvkeddxljbltzm.supabase.co`, `0014_unified_intake_engine`) | Workflows 00, 01, 02, 03, 04, 05, 06 | **VERIFIED** (`Connection tested successfully` in n8n UI) | Requires `NODE_OPTIONS=--dns-result-order=verbatim` on Windows |
| `CIPHER Telegram Official` | `telegramApi` (`Hp77hfQMzCwTQgUs`) | Official bot `@CIPHER_Intake_Bot` (`9198862030`) | Workflow 02 | **VERIFIED** (`getMe` `@CIPHER_Intake_Bot`) | None |
| `CIPHER Internal Webhook Auth` | `httpHeaderAuth` (`9ER7g7LiAEX6ozip`) | Internal service webhook header protection | Workflow 01 / internal | **PRESERVED** | None |
| `CIPHER Sarvam API` | `httpHeaderAuth` (`YEfB2trM7dmZoUcN`) | Existing compatibility Sarvam subscription key | Legacy / active Workflow 00 nodes | **PRESERVED** (keep until Workflow 00 v2 cutover verified) | Retire only after verifying zero workflow references |
| `CIPHER Sarvam LLM` | `httpHeaderAuth` (`G3u5wko8RkfhvP65`) | `api-subscription-key` -> `CIPHER-LLM` workspace key | Workflow 00, Web Portal Online | **VERIFIED** (`POST /v2/chat/completions` `200 OK`) | Created cleanly without modifying live workflows |
| `CIPHER Sarvam Voice` | `httpHeaderAuth` (`Q88MskH7Hlbjo58T`) | `api-subscription-key` -> `CIPHER-VOICE` STT (`saaras:v3`); TTS key in `.env` (`SARVAM_TTS_API_KEY`) | Workflow 04 (Online Queue), 02, 05 | **VERIFIED** (`POST /speech-to-text` `200 OK`; `POST /text-to-speech` `bulbul:v3` `200 OK`) | Workspaces share organization balance; separate orgs required for separate balances |
| `CIPHER Sarvam Document` | `httpHeaderAuth` (`bxqpgY3yUqvpA3id`) | `api-subscription-key` -> `CIPHER-DOCUMENT` Document AI | Workflow 04 (Online Queue, Officer-Triggered) | **VERIFIED** (`GET /doc-ai/v1/capabilities` `200 OK`) | Officer-triggered only |
| `CIPHER Sarvam Vision` | `httpHeaderAuth` (`FhTQVxWkyLjeQ6s7`) | `api-subscription-key` -> `CIPHER-VISION` image/multimodal analysis | Workflow 04 (Online Queue) | **VERIFIED** (`POST /v2/chat/completions` `200 OK`) | Validate multimodal payload format per image endpoint update |
| `CIPHER Sarvam Translation` | `httpHeaderAuth` (`u9LbijA74en8rJwe`) | `api-subscription-key` -> `/translate` (`mayura:v1`) | Workflow 00, Workflow 04 | **VERIFIED** (`POST /translate` `en-IN` -> `hi-IN` `200 OK`) | Shares `CIPHER LLM Key` currently; swap in dedicated `CIPHER-TRANSLATION` key if created |
| `CIPHER Supabase Storage API` | `httpHeaderAuth` (`fu1AVuIVeQdI7U4b`) | `apikey` -> Supabase `service_role` key for private buckets | Workflow 04, Workflow 05 | **VERIFIED** (`200 OK` with `apikey` + `Authorization: Bearer` on `cipher-evidence-originals`; upload/fetch/delete tested) | Legacy `service_role` JWT requires `Authorization: Bearer` alongside `apikey`; upgrade to `sb_secret_...` key when rotating |
