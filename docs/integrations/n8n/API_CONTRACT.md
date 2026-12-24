# CIPHER — n8n Core Grievance Processor API Contract (Phase 2.4)

## 1. Architectural Boundaries
- **FastAPI** is the sole authoritative backend for Supabase PostgreSQL and private Supabase Storage (`cipher-evidence`).
- **n8n** orchestrates external channels (`telegram`, `gmail`, future `whatsapp`) and Sarvam AI inference, calling `/api/v1/n8n/*` over HTTPS/localhost.
- **Web Portal** (`/citizen/intake`) is completely independent of n8n.
- **Official Registration & LangGraph:** AI callbacks (`POST /api/v1/n8n/intake/ai-result`) **never** register official grievances or trigger LangGraph. Registration occurs only via explicit citizen confirmation (`POST /api/v1/n8n/intake/confirm`).

---

## 2. Authentication & HMAC Replay Protection
Every `/api/v1/n8n/*` endpoint requires `require_n8n_service_auth`:
- **Required Header:** `X-N8N-Service-Token: <N8N_SERVICE_TOKEN>` (or `Authorization: Bearer <N8N_SERVICE_TOKEN>`)
- **Optional Replay-Protected HMAC Signing** (enforced whenever `N8N_WEBHOOK_SIGNING_SECRET` is configured):
  - `X-N8N-Timestamp`: UNIX epoch seconds (must be within `±N8N_HMAC_MAX_SKEW_SECONDS`, default `300s`).
  - `X-N8N-Signature`: `sha256=<hex_hmac_sha256>` computed over `"{timestamp}.{METHOD}.{path}.{raw_body_bytes}"` (exact canonical byte string; for `GET` with empty body, ends with `.`).
  - Signed requests are tracked durably in PostgreSQL table `n8n_replay_nonces` (`nonce_hash = SHA-256("{timestamp}:{METHOD}:{path}:{sig_hex}")`); replaying the same signed request returns `401`, and database unavailability fails closed (`503`).
- **Error Codes:**
  - `403 Forbidden`: `N8N_ENABLED=false` or conversation/account ownership mismatch.
  - `401 Unauthorized`: Missing/invalid service token, citizen token, admin header, expired timestamp, invalid HMAC, or replayed request.

---

## 3. Recommended Interaction Sequence
1. Receive external event in n8n (Telegram / Gmail / WhatsApp).
2. `POST /api/v1/n8n/intake/ingest` — durably persist original citizen text **before** AI inference.
3. `GET /api/v1/n8n/conversations/context` — fetch conversation history, question ledger (`asked_fields`, `missing_fields`), and evidence metadata.
4. `POST /api/v1/n8n/evidence` — upload any attachments (`multipart/form-data`) into private `cipher-evidence` bucket.
5. Run Sarvam AI inside n8n (`00 - Core Grievance Processor`).
6. On success: `POST /api/v1/n8n/intake/ai-result` — FastAPI validates fields, runs `CrimeClassifier` (provisional), enforces `OneTimeQuestionEngine`, and returns `permitted_citizen_response`.
7. On failure: `POST /api/v1/n8n/intake/ai-failure` — preserves original message and tracks `processing_attempts` (max 5).
8. Deliver `permitted_citizen_response` back to the citizen via n8n's channel adapter.
9. On explicit citizen confirmation: `POST /api/v1/n8n/intake/confirm` with `expected_draft_version` and `confirmation_source_message_id`.

---

## 4. Endpoints Summary

### `GET /api/v1/n8n/status`
Returns non-sensitive readiness (`status`, `n8n_enabled`, `hmac_signing_enabled`, `database_configured`, `storage_backend`, `evidence_bucket`, `evidence_bucket_private`, `taxonomy_configured`).

### `POST /api/v1/n8n/intake/ingest`
**Request (JSON):**
```json
{
  "event_id": "evt-tg-9912",
  "channel": "telegram",
  "external_account_id": "telegram:bot1:chat100",
  "external_message_id": "42",
  "external_user_id": "user-100",
  "external_chat_id": "chat100",
  "citizen_language": "English",
  "citizen_message": "My bank account was debited by Rs. 15,000 via UPI yesterday.",
  "input_type": "text",
  "n8n_workflow_id": "00-core-grievance-processor",
  "n8n_execution_id": "exec-1001"
}
```
**Response (`200 OK`):**
```json
{
  "success": true,
  "message_id": "msg-abc123def456",
  "conversation_id": "conv-123456abcdef",
  "draft_id": "draft-789012fedcba",
  "duplicate": false,
  "processing_status": "RECEIVED"
}
```
**Idempotency:** Enforced at the DB level by partial unique index `uq_intake_messages_channel_account_external (channel, external_account_id, external_message_id)`. Re-delivering the same event returns `duplicate: true` with existing IDs without mutating `original_text` or question history.

### `GET /api/v1/n8n/conversations/context?conversation_id=...&channel=...&external_account_id=...`
Enforces strict ownership (`conv.channel == channel` and `conv.external_chat_id` scoped to `external_account_id`). Returns `403` on cross-account/cross-channel access, `404` if missing.

### `POST /api/v1/n8n/evidence`
`multipart/form-data`: `channel`, `external_account_id`, `conversation_id`, `draft_id`, `message_id`, `file`.
Validates magic-byte signature, runs `MalwareScanner`, computes SHA-256, uploads to private `cipher-evidence`, logs `EvidenceAccessLog`, and returns `evidence_id` & `sha256_hash` (never a public URL).

### `POST /api/v1/n8n/intake/ai-result`
Validates Sarvam structured JSON, recalculates authoritative missing fields, suppresses already-asked or identity follow-up questions via `OneTimeQuestionEngine`, persists assistant reply, and returns `permitted_citizen_response` + `official_grievance_registered: false`. Duplicate callbacks with the same `n8n_execution_id` return `duplicate_callback: true`.

### `POST /api/v1/n8n/intake/ai-failure`
Records `FAILED` status, increments `processing_attempts` (capped at `MAX_N8N_RETRY_ATTEMPTS = 5`), preserves `original_text`, and prevents duplicate failure callbacks from inflating attempt counters.

### `POST /api/v1/n8n/intake/confirm`
Delegates to `ConversationManager._register_grievance_idempotent` only when `explicit_confirmation=true`, `expected_draft_version` matches, and `confirmation_source_message_id` is a valid citizen message in the owned conversation.
