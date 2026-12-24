# CIPHER Local n8n Backend Architecture (Phase 2.15)

## 1. Authoritative Architecture
- **n8n (`127.0.0.1:5678`, v2.50.7):** Sole application backend, Webhook REST API (`01 - CIPHER Application API`), Telegram poller (`02`), Gmail poller (`03`), Sarvam AI processor (`00`), Evidence extraction orchestrator (`04`), and Failure manager (`06`).
- **Local Web Portal (`127.0.0.1:3000`):** Next.js frontend configured with `NEXT_PUBLIC_CIPHER_API_BASE=http://127.0.0.1:5678/webhook` (`frontend/.env.local`).
- **Local Evidence CLI (`app/evidence/cli.py`):** Invoked by Workflow 04 via n8n `Execute Command` (`NODES_EXCLUDE=[]`), running PyMuPDF, Tesseract (`eng`/`hin`/`mar`), Pillow, and Faster Whisper Small Multilingual CPU INT8.
- **Hosted Supabase (`db.dzrbdwvvkeddxljbltzm.supabase.co`):** Authoritative PostgreSQL database (Alembic `0013_confirmation_registration` + atomic `SECURITY DEFINER` RPCs `cipher_claim_pending_evidence_job`, `cipher_claim_due_failure`, `cipher_register_grievance_atomic`), Supabase Auth, and private `cipher-evidence` Storage bucket.
- **Legacy FastAPI (`app/`):** Preserved as source reference and regression test baseline only; never started as an application server or poller.

## 2. Availability & Power Management Limitation
- Inbound Gmail and Telegram polling runs **only while this local Windows PC is powered on, awake, connected to the internet, and n8n is running**.
- Recommended Windows power setting during operating hours: **Control Panel → Power Options → Put the computer to sleep: Never** (when plugged in).
