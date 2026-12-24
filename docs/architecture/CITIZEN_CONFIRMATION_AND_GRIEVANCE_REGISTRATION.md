# CIPHER Phase 2.11 — Citizen Confirmation & Official Grievance Registration

## 1. Draft Lifecycle & State Transitions
```
DRAFT / NEEDS_CLARIFICATION
   │ (citizen corrections/clarifications -> version++, invalidate prior challenges)
   ▼
READY_FOR_REVIEW
   │ (issue cryptographic challenge)
   ▼
AWAITING_CONFIRMATION ──(TTL expired)──▶ CONFIRMATION_EXPIRED
   │
   ├──(explicit confirmation)──▶ CONFIRMED ──▶ REGISTRATION_PENDING ──▶ REGISTERED
   │                                                    │
   │                                            (DB/tx failure)
   │                                                    ▼
   │                                            REGISTRATION_FAILED
   └──(citizen withdraws)──▶ CANCELLED
```

---

## 2. Review, Corrections & Snapshot Binding
- **Versioned Drafts:** Every citizen correction (`POST /api/v1/registration/drafts/{draft_id}/correct` or `/api/v1/n8n/registration/drafts/{draft_id}/correct`) increments `draft.draft_version`, records `GrievanceDraftRevisionRecord` (`old_value`, `new_value`, `change_source`, `actor_ref`), preserves `_ai_extracted` separately from `_citizen_corrected`, and **invalidates all pending confirmation challenges**.
- **Deterministic Snapshot Digest:** `ConfirmationRegistrationService.compute_snapshot_digest` computes a SHA-256 digest over `(draft_id, draft_version, structured_grievance, missing_fields, evidence_ids)`.
- **Taxonomy Respect:** When `configs/taxonomy/` files are absent, classification remains provisional (`UNCONFIGURED` / `PROVISIONAL`) without blocking citizen review.

---

## 3. Channel-Specific Confirmation & Challenge Security
- **Cryptographic Challenges (`GrievanceConfirmationChallengeRecord`, migration `0013_confirmation_registration`):**
  - Random code stored strictly as SHA-256 hash (`challenge_hash`), bound to `(draft_id, draft_version, citizen_id, channel, external_account_id, external_participant_id, snapshot_digest, expires_at, purpose="register_grievance")`.
  - Default TTL: `CONFIRMATION_CHALLENGE_TTL_SECONDS=900` (15 minutes), `CONFIRMATION_MAX_ATTEMPTS=5`, rate-limited, atomically consumed (`UPDATE ... WHERE status='PENDING'`).
- **Web Portal:** Authenticated citizen reviews summary (`GET /summary`) and submits `POST /confirm` with `expected_draft_version`, `snapshot_digest`, and `explicit_confirmation=true`.
- **Telegram & Gmail:** Require exact `CONFIRM <code>` from the verified channel sender (`POST /api/v1/n8n/registration/drafts/{draft_id}/confirm-challenge`). Ambiguous replies (`yes`, `okay`, `thanks`) are rejected (`400`).

---

## 4. Transactional Registration, Idempotency & Audit Trail
- Official grievance IDs (`CIPHER-YYYYMMDD-XXXXXX`) are generated **only** inside `ConversationManager._register_grievance_idempotent` after explicit confirmation.
- Database unique partial index `uq_grievances_draft_id` (`draft_id IS NOT NULL`) guarantees at most one `GrievanceRecord` per draft.
- Retrying confirmation on an already `REGISTERED` draft returns the existing `grievance_id` (`already_registered=true`).
- `AuditEventRecord` and `GrievanceDraftRevisionRecord` record immutable lifecycle events without raw challenge codes or secrets.

---

## 5. Migrations Required for Future Controlled Production Deployment
1. `0011_processing_failures` (Phase 2.9)
2. `0012_cross_channel_conversations` (Phase 2.10)
3. `0013_confirmation_registration` (Phase 2.11)

*Note: All three remain unapplied on `db.dzrbdwvvkeddxljbltzm.supabase.co` while its environment classification is `UNRESOLVED`.*
