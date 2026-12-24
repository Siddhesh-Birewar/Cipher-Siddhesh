# CIPHER Local n8n Security & Backup Guide (Phase 2.15)

## 1. Local Loopback & Credential Security
- n8n binds strictly to `127.0.0.1:5678` (`N8N_HOST=127.0.0.1`, `N8N_LISTEN_ADDRESS=127.0.0.1`). No public reverse proxy, Cloudflare Quick Tunnel, or Docker VPS is used.
- `Execute Command` is enabled (`NODES_EXCLUDE=[]`) solely for fixed local Python CLI invocation (`app/evidence/cli.py`), which enforces strict `evidence_id` regex validation and storage-root path confinement.
- Supabase PostgreSQL RPCs (`cipher_claim_pending_evidence_job`, `cipher_claim_due_failure`, `cipher_register_grievance_atomic`) are `SECURITY DEFINER` with `SET search_path = public, pg_temp` and `REVOKE ALL ... FROM PUBLIC; GRANT EXECUTE ... TO service_role;`.
- `shubham392007@gmail.com` and `@CIPHER_Staging_Intake_Bot` remain permanently excluded.

## 2. Backup & Recovery
- Run `.\scripts\backup_cipher_local.ps1` to archive `~/.n8n/database.sqlite`, `~/.n8n/config` (containing `encryptionKey`), `.env`, and `docs/integrations/n8n/workflows/production/` into `%USERPROFILE%\.cipher_backups\local_daily\`.
- Never rotate or delete `N8N_ENCRYPTION_KEY` in `~/.n8n/config` after saving credentials.
