# CIPHER Production Channel Ownership & Retired Staging Audit (Phase 2.13)

## 1. Authoritative Production Channel Ownership
| Channel | Official Production Identity | Sole Polling / Ingress Owner | Status |
| :--- | :--- | :--- | :--- |
| **Telegram** | `@CIPHER_Intake_Bot` (Bot ID `9198862030`) | Local n8n Workflow `02 - CIPHER Telegram Intake` | `IMPLEMENTED` / `BLOCKED` (awaiting `CIPHER Telegram Official` credential in n8n UI) |
| **Gmail** | `thecoresapiens@gmail.com` | Local n8n Workflow `03 - CIPHER Gmail Intake` | `IMPLEMENTED` / `BLOCKED` (awaiting `CIPHER Gmail Official` OAuth consent in n8n UI) |
| **Web Portal** | Local Next.js Portal (`127.0.0.1:3000`) + Supabase Auth | Local n8n Workflow `01 - CIPHER Application API` (`127.0.0.1:5678/webhook`) | `IMPLEMENTED` |
| **WhatsApp** | *Permanently Excluded* | None | `EXCLUDED` |

## 2. Retired Staging Accounts, Files & Workflows (2026-12-09)
- **Personal Gmail Removed:** `shubham392007@gmail.com` (`CIPHER Gmail Staging`, credential ID `YG2GGu1CHQQ37xS6`) removed from n8n `credentials_entity` and scrubbed from workflow nodes.
- **Staging Telegram Bot Removed:** `@CIPHER_Staging_Intake_Bot` (`CIPHER Telegram Staging`, credential ID `Z0WtrgYTNcHeClcp`) removed from n8n `credentials_entity` and scrubbed from workflow nodes.
- **Obsolete Staging Files Archived & Removed:**
  - `.env.n8n.staging` (archived to `~/.cipher_backups/phase_2_13/.env.n8n.staging.bak`)
  - `.env.n8n.staging.example` (archived to `~/.cipher_backups/phase_2_13/.env.n8n.staging.example.bak`)
  - `cipher_n8n_staging.db` (archived to `~/.cipher_backups/phase_2_13/cipher_n8n_staging.db.bak`)
- **Retired n8n Workflows (Deactivated `active=0`, credential-free exports in `docs/integrations/n8n/workflows/archive_staging/`):**
  - `7DpqDH9ickxCQH5I` — `00 - Core Grievance Processor - Staging Callable`
  - `F9QVs0Wek4nlXhSr` — `01 - CIPHER API Integration - Staging`
  - `VApGk8iFkV9XiF5M` — `02 - CIPHER Telegram Intake - Staging`
  - `ykIoeaNA3XgVi0Ei` — `03 - CIPHER Gmail Intake - Staging`
  - `0TSXJzjWFwPaXwIX` — `04 - CIPHER Evidence Processing - Staging`
  - `XlFHK3KqRw8kRflg` — `05 - CIPHER WhatsApp Intake - Staging`
  - `Xc7o10qlwTiVvMGt` — `06 - CIPHER Failure Management - Staging`
  - `10piIwZq8QVlFxH7` — `CIPHER - 00 - Core Grievance Processor` (inactive)

## 3. Production n8n Runtime Status
- Local workstation n8n (`http://localhost:5678`) is stopped and does **not** constitute a persistent production runtime.
- `N8N_ENABLED=false` remains enforced in `.env` until a persistent, HTTPS-backed production n8n server is provisioned for scheduled evidence (`04`) and failure (`06`) orchestration.
