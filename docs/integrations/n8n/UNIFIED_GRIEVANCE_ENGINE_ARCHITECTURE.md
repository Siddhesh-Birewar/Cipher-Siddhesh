# CIPHER Unified Multi-Channel Grievance Engine Architecture

## 1. Authoritative Workflow Inventory (Local n8n `127.0.0.1:5678`)
Pre-change backups of all 7 workflows are stored in [backups/pre_unified_engine/](file:///D:/CIPHER%20-%20Agentic%20AI/docs/integrations/n8n/workflows/backups/pre_unified_engine/).
Revised credential-free importable exports are stored in [workflows/production/](file:///D:/CIPHER%20-%20Agentic%20AI/docs/integrations/n8n/workflows/production/).

| Workflow Name | Workflow ID | Role |
|---|---|---|
| `00 - CIPHER Core Grievance Processor` | `aqNyJOxIWRKWgdrs` | Single authoritative AI conversation, domain schema, evidence-barrier & review engine |
| `01 - CIPHER Application API` | `c4f13sbrRlon2X95` | Authenticated Web Portal webhook API (`Online` vs `Local` AI mode without silent fallback) |
| `02 - CIPHER Telegram Intake` | `Ir69KVHCOONTKtEQ` | `@CIPHER_Intake_Bot` polling (`FREEFORM` / `GUIDED`), online Sarvam only |
| `03 - CIPHER Gmail Intake` | `SVFIJJkQJ2IaS8uV` | `thecoresapiens@gmail.com` thread-persistent intake, quote-stripping, online Sarvam only |
| `04 - CIPHER Evidence Processing` | `LNndPkbd3utUplFJ` | Dual isolated queues: Online (Sarvam Voice/Doc/Vision/Translate) vs Local (Windows CLI/Tesseract/Whisper/Ollama) |
| `05 - CIPHER WhatsApp Intake` | `GNdoUYCiW0crgHOb` | Meta Cloud API `v27.0` intake via HMAC-verified proxy (`127.0.0.1:5680`), online Sarvam only |
| `06 - CIPHER Failure Management` | `iaE1y8Rfa2KsGQxx` | Categorized sanitized failures, bounded exponential backoff, and `delivery_outbox` retries |

---

## 2. Shared Session State Machine & Registration Protocol
Implemented in [unified_engine.py](file:///D:/CIPHER%20-%20Agentic%20AI/app/intake/unified_engine.py) and persisted via Alembic migration [0014_unified_intake_engine.py](file:///D:/CIPHER%20-%20Agentic%20AI/alembic/versions/0014_unified_intake_engine.py):
- **11 States:** `NEW`, `COLLECTING`, `PROCESSING_ARTIFACTS`, `AWAITING_DETAILS`, `AWAITING_MORE_EVIDENCE`, `AWAITING_REVIEW`, `AWAITING_CONFIRMATION`, `SUBMITTED`, `NEEDS_HUMAN_REVIEW`, `FAILED_RETRYABLE`, `CANCELLED`.
- **Mandatory Sequence:** `COLLECTING -> PROCESSING_ARTIFACTS -> AWAITING_DETAILS -> AWAITING_MORE_EVIDENCE -> AWAITING_REVIEW -> AWAITING_CONFIRMATION -> SUBMITTED`.
- **Evidence Barrier & Contradictions:** Blocks draft finalization/registration while any artifact is `PENDING` or `PROCESSING`; flags conflicting citizen/artifact values as `CONFLICTING` while preserving both original values in provenance; invalidates review when new attachments or corrections arrive.
- **Session Concurrency:** Atomic Postgres lock RPCs (`cipher_acquire_session_lock`, `cipher_release_session_lock`) in [supabase_n8n_rpcs.sql](file:///D:/CIPHER%20-%20Agentic%20AI/deploy/local/supabase_n8n_rpcs.sql).

---

## 3. Supabase Schema (`0014`) & Private Storage Buckets
- **Tables Extended:** `conversations` (`intake_mode`, `session_state`, `processing_mode`, `domain_code`, `session_lock_token`, `session_lock_expires_at`, `provider_reply_context_json`, `last_execution_id`), `evidence_extractions` (`processing_mode`, `provider_name`, `model_id`, `artifact_status`, `lease_expires_at`, `visual_analysis_json`, `translated_text`).
- **Tables Added:** `grievance_field_values`, `grievance_status_events`, `delivery_outbox`.
- **Private Storage Buckets (`public: false`):** `cipher-evidence-originals`, `cipher-evidence-derived`, `cipher-grievance-exports` (alongside existing `cipher-evidence`).
- **PII-Free Object Key Convention:** `{channel}/{YYYY-MM}/{session_id}/{random_artifact_id}.{ext}`.

---

## 4. Publishing Revised Exports Safely
1. Existing live n8n workflows were **not** overwritten prematurely during credential setup.
2. When ready to promote a revised workflow export into active execution, import the target JSON from `docs/integrations/n8n/workflows/production/` into the matching workflow ID in `http://localhost:5678`, verify credential bindings (`CIPHER Sarvam LLM`, `CIPHER Sarvam Voice`, `CIPHER Sarvam Document`, `CIPHER Sarvam Vision`, `CIPHER Sarvam Translation`, `CIPHER Supabase Storage API`), run one synthetic smoke execution, and republish.
