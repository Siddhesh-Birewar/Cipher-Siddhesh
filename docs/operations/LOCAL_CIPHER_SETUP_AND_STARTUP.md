# CIPHER Local Setup, Startup & Operations Guide (Phase 2.15)

## 1. Native Windows Lifecycle Commands
- **Start CIPHER (n8n + Web Portal on loopback only):**
  `.\scripts\start_cipher_local.ps1`
- **Check Runtime Status (n8n, Web Portal, Supabase, Tesseract, Whisper, FastAPI retired check):**
  `.\scripts\status_cipher_local.ps1`
- **Stop CIPHER Gracefully:**
  `.\scripts\stop_cipher_local.ps1`
- **Backup Local n8n DB, Config & Workflows:**
  `.\scripts\backup_cipher_local.ps1`

## 2. One-Time n8n Credential Setup (Encrypted in n8n UI)
Before activating Workflows `01`, `02`, `03`, `04`, and `06` in `http://127.0.0.1:5678`:
1. **`CIPHER Supabase Postgres` (`Postgres`):** Host `db.dzrbdwvvkeddxljbltzm.supabase.co`, port `5432`, SSL required (enter credentials directly in n8n UI).
2. **`CIPHER Telegram Official` (`Telegram API`):** Bot token for `@CIPHER_Intake_Bot` (bot ID `9198862030`).
3. **`CIPHER Gmail Official` (`Gmail OAuth2`):** OAuth Client `743981169709-4jf...`, scope `https://www.googleapis.com/auth/gmail.modify`, authorized exclusively as `thecoresapiens@gmail.com` via `http://localhost:5678/rest/oauth2-credential/callback`.
4. **`CIPHER Sarvam API` (`Header Auth`):** Existing Sarvam API key.
