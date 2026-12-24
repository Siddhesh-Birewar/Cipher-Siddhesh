# CIPHER Persistent Production Deployment Guide (Phase 2.14)

## 1. Portable Linux VPS Architecture (`docker-compose.production.yml`)
- **`fastapi` (`cipher-fastapi`):** Non-root Python 3.11.9 container (`uid 10001`) with Tesseract OCR (`eng`, `hin`, `mar`), PyMuPDF, Pillow, and Faster Whisper Small Multilingual (CPU INT8, 4 threads). Connects to authoritative Supabase PostgreSQL (`db.dzrbdwvvkeddxljbltzm.supabase.co`) and private `cipher-evidence` Storage. Sole owner of `GmailPollingWorker` (`thecoresapiens@gmail.com`) and `TelegramPoller` (`@CIPHER_Intake_Bot`).
- **`n8n_postgres` (`cipher-n8n-postgres`):** Dedicated `postgres:16.6-alpine` instance isolated from CIPHER Supabase.
- **`n8n` (`cipher-n8n`):** `n8nio/n8n:2.50.7` bound exclusively to `127.0.0.1:5678` (SSH-tunnel admin access only), encrypted with `N8N_ENCRYPTION_KEY`, execution pruning enabled (`168h`), concurrency limit `5`. Promoted credential-free workflows in `docs/integrations/n8n/workflows/production/`: `00`, `01`, `04`, `06`.
- **`caddy` (`cipher-caddy`):** `caddy:2.8.4-alpine` automatic Let's Encrypt HTTPS reverse proxy on ports `80`/`443` with HSTS, `nosniff`, `DENY`, `no-referrer`, and `23MB` request body cap.

## 2. Persistent Volumes
- `whisper_models` (`/app/models/whisper`) — preserves Whisper Small INT8 weights across restarts.
- `cipher_logs` (`/app/logs`) — structured, secret-redacted logs.
- `n8n_postgres_data` (`/var/lib/postgresql/data`) & `n8n_data` (`/home/node/.n8n`) — persistent n8n state.
- `caddy_data` & `caddy_config` — TLS certificates and Caddy state.

## 3. VPS Resource Estimates *(Estimated — Not Benchmarked on Target Host)*
- **Minimum VPS:** 2 vCPU, 4 GB RAM, 25 GB SSD (Faster Whisper Small CPU INT8 + Tesseract + FastAPI + n8n + PostgreSQL).
- **Recommended VPS:** 4 vCPU, 8 GB RAM, 40 GB SSD (comfortable headroom for concurrent PDF OCR + single-job Whisper INT8 + n8n).

## 4. Missing User Inputs Required Before Live Deployment
1. Hosting provider / Linux VPS IP address (Ubuntu/Debian `x86_64` or `arm64`).
2. Controlled DNS domain & desired API hostname (`CIPHER_API_DOMAIN`, e.g., `api.<domain>`).
3. Local SSH key access configured for `scripts/deploy_production.ps1` (do **not** share private keys or passwords in chat).

## 5. Deployment & Health Commands
- Windows preflight: `.\scripts\deploy_production.ps1 -ValidateOnly`
- Windows sync to VPS: `.\scripts\deploy_production.ps1 -TargetHost <VPS_IP> -SshUser <USER>`
- Linux VPS deploy: `bash deploy/production/deploy_linux.sh`
- Linux VPS health: `bash deploy/production/healthcheck.sh`
