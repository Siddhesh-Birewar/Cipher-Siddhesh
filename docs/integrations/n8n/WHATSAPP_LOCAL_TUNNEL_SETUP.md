# CIPHER Local WhatsApp Webhook Gateway & Cloudflare Quick Tunnel Setup

## 1. Architecture & Security Boundary

```text
Meta WhatsApp Cloud API
   ↓ HTTPS (GET verification / signed POST events)
Cloudflare Quick Tunnel (https://<generated-host>.trycloudflare.com)
   ↓ http://127.0.0.1:5679
Restricted Local Python Gateway (app/integrations/whatsapp_webhook_gateway.py)
   - Allows ONLY GET and POST on exact path /webhook/whatsapp
   - Rejects all other paths with HTTP 404 (/, /rest, /api, /webhook-test/*)
   - Rejects unsupported HTTP methods with HTTP 405
   - GET: validates hub.mode=subscribe and constant-time WHATSAPP_VERIFY_TOKEN
   - POST: validates X-Hub-Signature-256 against raw bytes using META_APP_SECRET
   - Strips hop-by-hop & untrusted headers; enforces bounded body size & timeouts
   ↓ http://127.0.0.1:5678/webhook/whatsapp (authenticated POST only)
Local n8n Workflow 05 (05 - CIPHER WhatsApp Intake, ID: GNdoUYCiW0crgHOb)
```

- **Local n8n port:** `127.0.0.1:5678` (never exposed directly to Cloudflare).
- **n8n task-runner broker port:** `127.0.0.1:5689` (`N8N_RUNNERS_BROKER_PORT=5689` in `scripts/start_cipher_local.ps1`) so `127.0.0.1:5679` remains dedicated to the WhatsApp gateway.
- **Restricted gateway address:** `127.0.0.1:5679`.

---

## 2. Environment Configuration (`.env` Only — Never Commit Secrets)

Required local `.env` variables (see `.env.example` for placeholders):

- `WHATSAPP_VERIFY_TOKEN`: Cryptographically random token generated locally (`secrets.token_urlsafe(48)`). Enter this exact value from `.env` into Meta Developer App → **Verify Token**.
- `META_APP_SECRET` (or `WHATSAPP_APP_SECRET`): Meta App Secret used for HMAC-SHA256 validation of `X-Hub-Signature-256`. Gateway fails closed (HTTP 401) for POST requests if missing.
- `WHATSAPP_PHONE_NUMBER_ID`: `1493579687178185`
- `WHATSAPP_PUBLIC_WEBHOOK_URL`: Current Quick Tunnel callback URL (`https://<hostname>.trycloudflare.com/webhook/whatsapp`).

Ensure `.env` remains excluded in `.gitignore` and never place tokens or secrets in workflow JSON, source code, docs, or terminal logs.

---

## 3. Startup & Shutdown

1. Ensure local n8n is running on `127.0.0.1:5678` (with broker on `5689`):
   ```powershell
   .\scripts\start_cipher_local.ps1
   ```
2. Start the restricted WhatsApp gateway (`127.0.0.1:5679`) and Cloudflare Quick Tunnel:
   ```powershell
   .\scripts\start_cipher_whatsapp_tunnel.ps1
   ```
3. Copy the printed **Public WhatsApp Callback URL** (`https://<hostname>.trycloudflare.com/webhook/whatsapp`) into Meta Developer App → **CIPHER** → **Connect on WhatsApp** → **Step 2. Production setup** → **Configure Webhooks**, along with `WHATSAPP_VERIFY_TOKEN` from `.env`. Keep client certificate disabled.
4. **Shutdown:** Press `Ctrl+C` in the `start_cipher_whatsapp_tunnel.ps1` terminal. This stops only the gateway and `cloudflared` processes started by that script and leaves the main n8n process on `127.0.0.1:5678` running.

---

## 4. Temporary Quick Tunnel Limitation & Token Rotation

- **Temporary hostname:** `cloudflared tunnel --url http://127.0.0.1:5679 --no-autoupdate` generates an ephemeral `*.trycloudflare.com` hostname for initial testing only. It changes whenever `cloudflared` restarts, and both `start_cipher_whatsapp_tunnel.ps1` and `n8n` must remain running to receive webhooks.
- **Token rotation:** To rotate `WHATSAPP_VERIFY_TOKEN`, generate a new `secrets.token_urlsafe(48)` value in `.env`, restart `start_cipher_whatsapp_tunnel.ps1`, and update the Verify Token in Meta Developer App.
