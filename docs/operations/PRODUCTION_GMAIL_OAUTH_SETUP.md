# CIPHER Production Gmail OAuth Setup & Reauthorization Guide

## 1. Authorized Mailbox & Configuration
- **Official Mailbox:** `thecoresapiens@gmail.com` (sole citizen grievance-receiving Gmail address).
- **Channel Owner:** FastAPI `GmailPollingWorker` (`GMAIL_ENABLED=true`, `N8N_ENABLED=false`).
- **OAuth Client ID Prefix:** `743981169709-4jf...` (Web application client).
- **Configured Redirect URI (Local Setup):** `http://localhost:8010/api/v1/gmail/oauth/callback`.
- **Granted Scope:** `https://www.googleapis.com/auth/gmail.modify` (minimum scope supporting message reading, label modification, and reply sending without permanent deletion).
- **Token Persistence:** Encrypted refresh token stored in `gmail_accounts` on Supabase project `dzrbdwvvkeddxljbltzm` using `Fernet` (`GMAIL_TOKEN_ENCRYPTION_KEY` / derived fallback) and audited in `audit_events` (`gmail_oauth_connected`).
- **Personal Account Isolation:** `shubham392007@gmail.com` is not connected to `gmail_accounts` or n8n.

## 2. Google Cloud & Production Verification Blockers
- **Google Cloud Console & Scope Status:** User updated Google Auth Platform → Data Access in `cipher-gmail-intake` to `https://www.googleapis.com/auth/gmail.modify`. IAM project members, OAuth test-user list, Branding (homepage, privacy policy, terms, authorized domains), and Verification Center publishing status (`Testing` vs `In production`) remain subject to domain/verification readiness.
- **7-Day Testing Token Risk:** `gmail.modify` is a Google **restricted** scope. While an External OAuth app remains in Testing mode, refresh tokens expire after **7 days** and require reauthorization.
- **Google OAuth Production Verification & Security Assessment:** Publishing an External app requesting `gmail.modify` requires Google OAuth verification (brand/domain ownership, privacy policy, scope justification) and may require a Google-approved CASA security assessment for restricted Gmail scopes.
- **Persistent Hosting & FastAPI Reply/Test-Marker Status (`BLOCKED` / `NOT TESTED`):** No persistent FastAPI production host or HTTPS domain is configured in the repository (`http://localhost:8010/api/v1/gmail/oauth/callback` is local-only). `GmailAPIClient` now implements `send_reply` and `modify_labels`, `GmailSyncService` records `AUTH_EXPIRED` on token refresh failures, and `GmailIngestionService` isolates `[CIPHER SYSTEM TEST]` messages as `SYSTEM_TEST_VERIFIED` without creating grievances; live external-sender smoke testing awaits persistent hosting.

## 3. Safe Reauthorization Procedure (OAuth-Setup-Only Mode)
1. Start FastAPI with background pollers disabled:
   ```powershell
   $env:GMAIL_OAUTH_SETUP_ONLY="true"
   .\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8010
   ```
2. Open `http://localhost:8010/api/v1/gmail/oauth/start?redirect=true` in a browser signed into **`thecoresapiens@gmail.com`**.
3. Grant `https://www.googleapis.com/auth/gmail.modify` consent and confirm `/api/v1/gmail/oauth/callback` returns `{"status": "connected", "mailbox_address": "thecoresapiens@gmail.com", ...}`.
4. Stop the temporary setup server before starting the production worker.
