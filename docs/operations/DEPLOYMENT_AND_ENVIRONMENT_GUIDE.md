# CIPHER Deployment & Environment Guide (Phase 2.13)

## 1. Canonical Production Environment (`.env`)
- `APP_ENV=production`
- `TEST_INTAKE_MODE=false`
- `DATABASE_URL`: PostgreSQL on designated production Supabase project `db.dzrbdwvvkeddxljbltzm.supabase.co` (Alembic head `0013_confirmation_registration`, 25 `public` tables, `0009_harden_default_acls` enforced).
- `STORAGE_BACKEND=supabase`, `SUPABASE_STORAGE_BUCKET=cipher-evidence`, `SUPABASE_STORAGE_PRIVATE=true` (`public=false` verified).
- `GMAIL_ENABLED=true`, `GMAIL_INTAKE_ADDRESS=thecoresapiens@gmail.com` (sole FastAPI `GmailPollingWorker` owner).
- `TELEGRAM_MODE=polling`, `TELEGRAM_BOT_USERNAME=@CIPHER_Intake_Bot` (sole FastAPI `TelegramPoller` owner).
- `N8N_ENABLED=false` (kept disabled until a persistent, HTTPS-backed production n8n server is provisioned).

*All staging runtime environments (`.env.n8n.staging`, `.env.n8n.staging.example`, `cipher_n8n_staging.db`) have been retired and archived.*

## 2. Reverse Proxy, TLS & Network Exposure
- **Publicly routable paths only:** `/api/v1/citizen/*`, `/api/v1/portal/*`, `/api/v1/registration/*`, `/api/v1/cross-channel/*`, `/api/v1/telegram/webhook` (if webhook mode), `/health`, `/health/ready`.
- **Private / internal-only:** `/api/v1/n8n/*` (`X-N8N-Service-Token` + HMAC-SHA256 + `n8n_replay_nonces`), `/metrics/operational` (requires verified `OperatorPrincipal`), and Ollama (`127.0.0.1:11434`).
- Temporary Cloudflare Quick Tunnels (`trycloudflare.com`) must never be used for production traffic.

## 3. Production Startup & Health Verification
- Start FastAPI: `.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8010`
- Liveness: `GET http://127.0.0.1:8010/health`
- Readiness: `GET http://127.0.0.1:8010/health/ready`
