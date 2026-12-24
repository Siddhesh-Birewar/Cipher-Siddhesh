# CIPHER — Gmail Intake Staging Setup & Verification (Phase 2.6C)

## 1. Dedicated Staging Mailbox & OAuth Configuration
- **Staging Mailbox:** `shubham392007@gmail.com` (strictly isolated from production `thecoresapiens@gmail.com`, which remains owned by FastAPI's `GmailPollingWorker`).
- **Google Cloud Project:** `CIPHER Gmail Intake` (Gmail API enabled; External / Testing mode; `shubham392007@gmail.com` added as Test user).
- **n8n Credential (by name only):** `CIPHER Gmail Staging` (ID: `YG2GGu1CHQQ37xS6`, type `gmailOAuth2`, **Account connected**).
- **Redirect URI:** `http://localhost:5678/rest/oauth2-credential/callback`.
- **Minimum Scopes:** `Custom Scopes = ON`, `https://www.googleapis.com/auth/gmail.modify` only (`https://mail.google.com/` is NOT requested).
- **7-Day Testing-Mode Limitation:** Because the Google OAuth app is in External / Testing mode, issued refresh tokens expire after **7 days**. To reauthorize, open `CIPHER Gmail Staging` (`YG2GGu1CHQQ37xS6`) in n8n and click **Sign in with Google** as `shubham392007@gmail.com`.

## 2. Workflow & Trigger Details
- **Workflow Name:** `03 - CIPHER Gmail Intake - Staging`
- **Workflow ID:** `ykIoeaNA3XgVi0Ei` (Published & active)
- **Export Path (no credentials):** [03_gmail_intake_staging.json](file:///D:/CIPHER%20-%20Agentic%20AI/docs/integrations/n8n/workflows/03_gmail_intake_staging.json)
- **Gmail Trigger (`v1.4`):** Polls every `1 minute` (`maxResults: 10`), `includeSpamTrash: false`, `includeDrafts: false`, `readStatus: "unread"`, query `in:inbox -from:me -label:CIPHER_STAGING_PROCESSED -label:CIPHER_STAGING_FAILED -label:CIPHER_STAGING_IGNORED newer_than:1d`.
- **Gmail Staging Labels:**
  - `CIPHER_STAGING_PROCESSED` (`Label_1`)
  - `CIPHER_STAGING_FAILED` (`Label_2`)
  - `CIPHER_STAGING_IGNORED` (`Label_3`)

## 3. Architecture Summary (26 Nodes)
1. `01 - Gmail Trigger` -> `02 - Get Full Gmail Message` (`format=full`) -> `03 - Decode MIME and Normalize Event` (base64url UTF-8, `multipart/alternative` & `multipart/mixed`, prefers `text/plain`, sanitized `text/html` fallback, preserves headers & Unicode, detects `Auto-Submitted`/self-sent).
2. `04 - Is Automated or Self-Sent?` & `05 - Validate Sender and Content` -> invalid/automated mail labeled `CIPHER_STAGING_IGNORED` (`Label_3`) with zero drafts created.
3. `06 - Prepare Original CIPHER Payload` -> `07 - FastAPI - Persist Original Email` (`POST /api/v1/n8n/intake/ingest` with HMAC) -> `08 - IF Duplicate Message?` (short-circuits duplicates).
4. `09 - Has Attachments?` -> `10a..10c` downloads each attachment via Gmail API and uploads bytes via exact multipart HMAC to `POST /api/v1/n8n/evidence`.
5. Attachment-only emails (`11` false) receive `16b - Reply Attachment Acknowledgment` without invoking Sarvam; text/caption emails proceed through `12..14` (`context` -> `7DpqDH9ickxCQH5I` -> `ai-result`) -> `16 - Gmail - Reply to Original Thread` -> `17 - Apply Processed Label` (`Label_1`, removes `UNREAD`).
6. Errors route to `18 - Handle Controlled Failure` (`POST /api/v1/n8n/intake/ai-failure`) -> `19 - Apply Failed Label` (`Label_2`).

## 4. Shutdown Procedure
Unpublish `ykIoeaNA3XgVi0Ei` in n8n when staging is idle, and stop FastAPI staging (`.\scripts\stop_n8n_staging.ps1`). Production `.env` remains `N8N_ENABLED=false` and FastAPI's `GmailPollingWorker` remains untouched.
