# CIPHER Telegram Grievance Intake Agent & Shared Sarvam Architecture

## 1. Production Bot & Ownership
- **Official Telegram Bot:** `@CIPHER_Intake_Bot` (Bot ID `9198862030`)
- **Sole Polling Owner:** Local n8n Workflow `02 - CIPHER Telegram Intake` (`Ir69KVHCOONTKtEQ`) using scheduled `getUpdates` polling with persisted `telegram_updates` offset in Supabase (never `drop_pending_updates=true`).
- **Retired Staging Bot:** `@CIPHER_Staging_Intake_Bot` (`VApGk8iFkV9XiF5M`) — unpublished and excluded.

## 2. 11 Supported Languages & Urdu Translation Bridge
Implemented in [telegram_sarvam_agent.py](file:///D:/CIPHER%20-%20Agentic%20AI/app/intake/telegram_sarvam_agent.py):
- `en-IN` (English), `hi-IN` (हिन्दी), `mr-IN` (मराठी), `ta-IN` (தமிழ்), `te-IN` (తెలుగు), `gu-IN` (ગુજરાતી), `ml-IN` (മലയാളം, `bulbul:v3` TTS), `bn-IN` (বাংলা), `ur-IN` (اردو), `pa-IN` (ਪੰਜਾਬੀ), `kn-IN` (ಕನ್ನಡ).
- Supports inline button callbacks (`lang:<code>`), English names, and native-script typed names.
- **Urdu Bridge:** Uses Saaras STT -> Sarvam Translate (`ur-IN` → `en-IN`) -> Sarvam-105B LLM -> Sarvam Translate (`en-IN` → `ur-IN`), storing source and derived translations separately and returning text-only responses where native Urdu TTS is unavailable.

## 3. Quick vs Guided Submission & Sensitive Credential Guard
- **Quick Submission (`Provide All Details at Once`):** Accepts full narrative + voice/documents, then runs targeted follow-ups for missing/conflicting fields.
- **Guided Submission (`Proceed Step by Step`):** Adaptive one-question-at-a-time interview skipping irrelevant financial questions.
- **Sensitive Guard:** `detect_and_redact_sensitive_input` & `normalize_payment_platform_answer` separate `payment_platform`, `financial_institution`, `payment_method`, `transaction_reference`, and `sensitive_credential_detected`. Inputs such as `UPI PIN`, `OTP`, `CVV`, or `password` are redacted before LLM/logs and never saved as `payment_platform`.

## 4. Deferred Officer-Triggered Sarvam Document AI
Implemented in [sarvam_doc_ai.py](file:///D:/CIPHER%20-%20Agentic%20AI/app/evidence/sarvam_doc_ai.py) and Workflow `04 - CIPHER Evidence Processing` (`LNndPkbd3utUplFJ`):
- Citizen uploads (PDF, scanned PDF, images, supporting documents) are stored immediately in private `cipher-evidence` with initial status `STORED_PENDING_REVIEW` (never auto-analyzed during intake).
- Voice-note answers in an active interview use immediate Saaras STT.
- Sarvam Vision 1.5 Document AI (`Digitise` / `Extract`) executes only on explicit authenticated officer request, tagging outputs `extracted_text_untrusted=true` with full audit logging.
