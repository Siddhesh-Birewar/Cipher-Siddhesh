# CIPHER Phase 2.10 — Unified Cross-Channel Conversation Management

## 1. Supported Channel Inventory
CIPHER's active citizen-facing channels are **exclusively**:
- **Telegram** (`telegram`) — FastAPI polling (production) / n8n Workflow 02 (`VApGk8iFkV9XiF5M`, staging)
- **Gmail** (`gmail`) — FastAPI `GmailPollingWorker` (`thecoresapiens@gmail.com` production) / n8n Workflow 03 (`ykIoeaNA3XgVi0Ei`, `shubham392007@gmail.com` staging)
- **Web Portal** (`web_portal`) — Direct authenticated citizen communication with FastAPI

*WhatsApp has been permanently excluded from this implementation scope.*

---

## 2. Canonical Citizen Identity & Channel Linking
- **Canonical Identity:** `CitizenProfileRecord` (`citizen_profiles.citizen_id`).
- **Channel Identity Mapping (`CitizenChannelIdentityRecord`, migration `0012_cross_channel_conversations`):**
  - Uniqueness enforced on `(channel, external_account_id, external_participant_id)`.
  - States: `PENDING_VERIFICATION`, `VERIFIED`, `REVOKED`, `NEEDS_REVIEW`.
  - **No Automatic Guessing:** Display names, email addresses, phone numbers, or message similarity **never** auto-link identities. Unlinked interactions remain independent.
- **Cryptographic Challenge-Response (`ChannelLinkChallengeRecord`):**
  - Authenticated Web Portal citizens request linking via `POST /api/v1/cross-channel/identities/link-request` (rate-limited).
  - Generates a cryptographically random, single-use code (stored only as SHA-256 hash, 10-minute TTL, max 5 attempts).
  - Requires proof-of-control: either delivered directly to the target channel (`TelegramClient`) or proven from the target channel via `POST /api/v1/n8n/cross-channel/verify-challenge`.
  - Atomic single-use consumption (`UPDATE ... WHERE status='PENDING'`) prevents replay and concurrent race conditions.
  - Revocation (`POST /api/v1/cross-channel/identities/{identity_id}/revoke`) immediately revokes cross-channel access.

---

## 3. Canonical Conversation Relationships, Shared Context & Timeline
- **Source Preservation:** Original `ConversationRecord`s, `IntakeMessageRecord`s, and `EvidenceRecord`s remain immutable per channel.
- **Explicit Grouping (`CanonicalConversationLinkRecord`):** Groups explicitly selected channel sessions under a `canonical_conversation_id` without merging or altering source records.
- **Ambiguity Gate:** If a citizen has multiple open conversations/grievances and does not specify `target_conversation_id` or `grievance_id`, `POST /api/v1/cross-channel/conversations/associate` returns `clarification_required=true` with candidate summaries instead of guessing.
- **Unified Chronological Timeline (`GET /api/v1/cross-channel/conversations/{conversation_id}/timeline`):** Paginated (`limit`, `offset`), preserving `source_channel`, `timestamp`, `is_ai_generated`, `is_system_generated`, and marking extracted evidence text `untrusted=true`.
- **Shared Context (`GET /api/v1/cross-channel/conversations/{conversation_id}/context` & `GET /api/v1/n8n/cross-channel/context`):** Returns bounded context separating verified citizen statements, AI-generated summaries, untrusted extracted evidence, and officer updates. `confirmation_required_for_registration` remains `true`.

---

## 4. Workflow Inventory & Database Migration Status
- **n8n Workflows:** `00` (`7DpqDH9ickxCQH5I`), `01` (`F9QVs0Wek4nlXhSr`), `02` (`VApGk8iFkV9XiF5M`), `03` (`ykIoeaNA3XgVi0Ei`), `04` (`0TSXJzjWFwPaXwIX`), `06` (`Xc7o10qlwTiVvMGt`).
- **Supabase Classification (`db.dzrbdwvvkeddxljbltzm.supabase.co`):** `UNRESOLVED` via provider-side MCP; `alembic_version = ['0010_evidence_extractions']`. Migrations `0011_processing_failures` and `0012_cross_channel_conversations` remain **unapplied** on Supabase and are verified on isolated local SQLite.
- **Gmail External-Sender Smoke Test:** Pending real external email arrival at `shubham392007@gmail.com`.
