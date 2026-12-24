# CIPHER WhatsApp Cloud API Intake Setup (Local n8n Backend)

## 1. Architecture Overview
- **Channel:** Official Meta WhatsApp Business Platform Cloud API (`whatsapp`)
- **Application Backend & Orchestrator:** Local `n8n` `2.50.7` (`127.0.0.1:5678`) — Workflow `05 - CIPHER WhatsApp Intake`
- **Public HTTPS Webhook Ingress:** Cloudflare Tunnel (`cloudflared`) -> `127.0.0.1:5680` (`scripts/n8n_webhook_proxy.py`) -> `127.0.0.1:5678/webhook/whatsapp`
- **Database & Storage:** Existing production Supabase PostgreSQL (`0013_confirmation_registration`) and private `cipher-evidence` bucket
- **Shared AI Engine:** `00 - CIPHER Core Grievance Processor` (Sarvam `sarvam-105b-conversations`, 11 languages, Quick/Guided modes, `UPI PIN`/OTP/CVV/password guard, Urdu translation bridge)
- **Failure Recovery:** `06 - CIPHER Failure Management`

> [!IMPORTANT]
> Local Windows availability: Because `n8n` and `n8n_webhook_proxy.py` run on the local Windows PC, WhatsApp webhook intake pauses if the PC sleeps, shuts down, or the tunnel/proxy stops. Quick Tunnel URLs (`*.trycloudflare.com`) are temporary and change on restart; configure a named Cloudflare Tunnel for a permanent callback URL.

---

## 2. Meta Asset & Graph API Verification
- **Meta App ID:** `1500717708641924` (`CIPHER`)
- **Phone Number ID:** `1493579687178185` (`+1 555-637-9096`, `verified_name`: `Test Number`, `status`: `CONNECTED`, `platform_type`: `CLOUD_API`) — **Meta test number**, not the official public CIPHER business number.
- **Configured WABA / Messaging Account ID:** `1068086146303178` (requires System User asset assignment in Meta Business Suite before `/{WABA_ID}/subscribed_apps` can be queried/subscribed).
- **Graph API Version:** Centrally configured via `WHATSAPP_GRAPH_API_VERSION=v27.0`.

---

## 3. Protected Environment Variables (`.env` / n8n Encrypted Credentials)
Never commit or expose secret values in workflow exports, frontend code, logs, or docs.
- `WHATSAPP_ENABLED=true`
- `WHATSAPP_GRAPH_API_VERSION=v27.0`
- `WHATSAPP_ACCESS_TOKEN` (System User non-expiring token; stored in `.env` and n8n encrypted `httpHeaderAuth` credential `CIPHER Meta WhatsApp Cloud API`)
- `WHATSAPP_PHONE_NUMBER_ID=1493579687178185`
- `WHATSAPP_BUSINESS_ACCOUNT_ID=1068086146303178`
- `WHATSAPP_APP_ID=1500717708641924`
- `WHATSAPP_APP_SECRET` (used by `scripts/n8n_webhook_proxy.py` for constant-time `X-Hub-Signature-256` HMAC-SHA256 verification)
- `WHATSAPP_WEBHOOK_VERIFY_TOKEN` (locally generated 32-byte random token for `GET /webhook/whatsapp` `hub.verify_token` verification)
- `WHATSAPP_WEBHOOK_PUBLIC_URL` (active HTTPS callback URL)

---

## 4. Security Controls
- **Webhook-Only Proxy (`127.0.0.1:5680`):** Blocks all `/rest/*`, `/api/*`, `/home/*`, `/signin`, traversal, and non-JSON POSTs; validates `X-Hub-Signature-256` against raw request bytes before forwarding to `127.0.0.1:5678/webhook/whatsapp`.
- **Idempotency:** Account-aware deduplication via `whatsapp:{phone_number_id}` + `wamid`.
- **Deferred Document AI:** Inbound `image`, `document`, `audio`, and `voice` attachments are persisted with `STORED_PENDING_REVIEW` and never auto-submitted to Sarvam Vision 1.5 without explicit officer action.
- **24-Hour Customer-Service Window & Confirmation:** Outbound free-form replies are restricted to the 24-hour inbound window; official grievance registration requires explicit citizen confirmation tied to the latest draft revision.
