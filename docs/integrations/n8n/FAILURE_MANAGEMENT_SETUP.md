# CIPHER Phase 2.9 — Centralized Failure Management & Recovery Setup

## 1. Architecture & Ownership Matrix

FastAPI remains the **sole authoritative owner** of failure records (`processing_failures`), classification, bounded retry scheduling, atomic claims, and database mutations. n8n (`06 - CIPHER Failure Management - Staging`) acts strictly as the orchestration layer.

| Operation Type | Authoritative Domain Owner | Recovery Adapter Behavior | Competing Queue Prevented |
| :--- | :--- | :--- | :--- |
| `telegram_intake` | FastAPI `N8nIntegrationService` + Workflow 02 | Replays immutable `IntakeMessageRecord` via Workflow 00 (`7DpqDH9ickxCQH5I`) | Never replays raw Telegram webhook; never duplicates `IntakeMessageRecord` |
| `gmail_intake` | FastAPI `N8nIntegrationService` + Workflow 03 | Replays immutable `IntakeMessageRecord` via Workflow 00 (`7DpqDH9ickxCQH5I`) | Never replays raw Gmail trigger; preserves `thecoresapiens@gmail.com` isolation |
| `sarvam_processing` | Workflow 00 Callable (`7DpqDH9ickxCQH5I`) | Invokes existing Workflow 00 callable with stored `conversation_id`, `draft_id`, `message_id` | No second Sarvam implementation in Workflow 06 |
| `evidence_extraction` | `EvidenceExtractionService` + Workflow 04 (`0TSXJzjWFwPaXwIX`) | Delegates to `EvidenceExtractionService.enqueue_extraction()` only if eligible | Preserves `evidence_extractions` table; no second extraction queue |
| `outbound_delivery` | `DownstreamNotificationDispatcher` / `TelegramNotificationRecord` | Checks `DELIVERED` state; blocks resend on `OUTBOUND_AMBIGUOUS` | Never sends duplicate citizen replies |
| `n8n_execution` | Workflow 06 (`Error Trigger`) + FastAPI | Deduplicates by `idempotency_key` and `(workflow_id, execution_id)` | Explicit error branch + Error Trigger never create duplicate records |

---

## 2. Failure Lifecycle States & Transitions

- `OPEN`: Initial state if unscheduled.
- `RETRY_SCHEDULED`: Retryable failure waiting for `next_retry_at`.
- `RETRYING`: Atomically claimed by a worker (`worker_id` set). Concurrent claims return `409 Conflict`.
- `RESOLVED` (Terminal): Recovery succeeded, idempotent duplicate no-op, or operator resolved.
- `EXHAUSTED`: Automatic retry budget (`failure_max_retry_attempts = 3`) reached; requires operator action.
- `NEEDS_OPERATOR`: Non-retryable (`AUTH_CONFIG`, `VALIDATION`, `EVIDENCE_PERMANENT`, `OUTBOUND_AMBIGUOUS`); requires operator action.
- `CANCELLED` (Terminal): Cancelled by operator; cannot be claimed, retried, or resolved.

---

## 3. Centralized Classification & Bounded Retry Schedule

Implemented in `app/failures/classifier.py`:
- **Transient (`TRANSIENT`):** Network/DNS/timeouts, HTTP 5xx/408 -> `RETRY_SCHEDULED`
- **Rate Limit (`RATE_LIMIT`):** HTTP 429 -> `RETRY_SCHEDULED`, respects `Retry-After` clamped to `[1, 1800]`s
- **Auth/Config (`AUTH_CONFIG`):** HTTP 401/403, revoked OAuth, missing config -> `NEEDS_OPERATOR` (no auto-retry)
- **Validation (`VALIDATION`):** Permanent HTTP 4xx, malformed payload -> `NEEDS_OPERATOR` (no auto-retry)
- **Evidence (`EVIDENCE_PERMANENT` / `EVIDENCE_TRANSIENT`):** Corrupt/encrypted PDF, missing tessdata, unsupported media -> `NEEDS_OPERATOR`; storage/timeout -> `RETRY_SCHEDULED` (owned by Workflow 04)
- **Duplicate (`DUPLICATE_NOOP`):** Verified duplicate -> `RESOLVED` immediately
- **Outbound Ambiguity (`OUTBOUND_AMBIGUOUS`):** Ack lost / delivery uncertain -> `NEEDS_OPERATOR` (automatic & operator retry blocked to prevent duplicate citizen replies)

**Default Schedule (`app/config.py`):**
- `FAILURE_MAX_RETRY_ATTEMPTS=3`
- `FAILURE_RETRY_DELAYS_SECONDS=30,120,600` (30s, 2m, 10m)
- `FAILURE_MAX_RETRY_DELAY_SECONDS=1800` (30m cap)

---

## 4. Authenticated FastAPI Endpoints & Operator Auth Boundaries

### Machine-to-Machine (`require_n8n_service_auth`)
All n8n endpoints under `/api/v1/n8n/failures*` require `N8N_ENABLED=true`, `X-N8N-Service-Token`, `X-N8N-Timestamp`, `X-N8N-Signature` (HMAC-SHA256) + durable `n8n_replay_nonces` replay protection:
- `POST /api/v1/n8n/failures/report` — Idempotent failure recording & classification
- `GET /api/v1/n8n/failures` — Filter by `channel`, `operation_type`, `failure_category`, `state`, `from_time`, `to_time`, `limit`
- `GET /api/v1/n8n/failures/due` — Bounded list of eligible due retries
- `GET /api/v1/n8n/failures/summary` — Aggregate counts across all 7 states
- `POST /api/v1/n8n/failures/{failure_id}/claim` — Atomic claim (`409` on concurrent/ineligible)
- `POST /api/v1/n8n/failures/{failure_id}/retry-result` — Persist retry outcome & advance state
- `POST /api/v1/n8n/failures/{failure_id}/recover` — Domain-specific recovery plan/delegation

### Human Operator Authentication (`app/failures/auth.py`)
Human operator visibility and mutations (`/api/v1/failures/operator*` and `/api/v1/n8n/failures/{failure_id}/resolve|cancel|operator-action`) are **strictly separated** from n8n machine authentication:
- **Identity Provider:** `Authorization: Bearer <supabase_access_token>` verified server-side via Supabase Auth `/auth/v1/user` (`fetch_supabase_user`).
- **Role Source:** Derived strictly from server-controlled `app_metadata.cipher_role` (or `app_metadata.role`) with verified email (`email_confirmed_at`). Custom `X-CIPHER-Role` / `X-CIPHER-Operator-Id` headers and `user_metadata` are **never trusted** and are ignored/rejected.
- **Fail-Closed:** If `SUPABASE_URL` or `SUPABASE_PUBLISHABLE_KEY` is unconfigured, operator mutations fail closed with `503 Service Unavailable`.
- **Role Matrix:**
  - Read (`GET /api/v1/failures/operator`, `/summary`, `/{failure_id}`, `action="inspect"`): `intake_officer`, `supervisor`, `admin`
  - Mutations (`retry`, `resolve`, `cancel`): `supervisor`, `admin` only (`403` for `intake_officer` and `citizen`)
  - Machine `X-N8N-Service-Token` cannot impersonate a human operator (`401`).

---

## 5. n8n Workflow 06 (`06 - CIPHER Failure Management - Staging`, ID: `Xc7o10qlwTiVvMGt`)

Canonical export: `docs/integrations/n8n/workflows/06_failure_management_staging.json`

1. **Error Trigger Branch (`01 -> 02 -> 03`):** Captures execution failures from staging workflows (`01`, `02`, `03`, `04`), strips credentials/tokens/emails/phones, and calls `POST /api/v1/n8n/failures/report` with `idempotency_key = exec:<workflow_id>:<execution_id>` (verified in execution **`#275`**).
2. **Schedule Trigger Branch (`10 -> ... -> 23`):** Polls `GET /api/v1/n8n/failures/due`, atomically claims each failure (`16`), calls `POST /recover` (`18`), routes `sarvam_processing` / `telegram_intake` / `gmail_intake` through `00 - Core Grievance Processor - Staging Callable` (`7DpqDH9ickxCQH5I`, node `20`), persists the AI result via `POST /api/v1/n8n/intake/ai-result` (`20b` -> `20c`), and records `RESOLVED` via `POST /retry-result` (`21` -> `23`) — verified end-to-end in execution **`#413`** (sub-execution **`#414`**).

---

## 6. Citizen Safety, Supabase Classification & Production Isolation

- Retrying or resolving a failure **never** registers an official grievance or triggers LangGraph.
- Original `IntakeMessageRecord` and `EvidenceRecord` bytes/hashes remain immutable.
- Production `.env` keeps `N8N_ENABLED=false`; `thecoresapiens@gmail.com` and the production Telegram bot remain untouched.
- **Supabase Project Classification (`db.dzrbdwvvkeddxljbltzm.supabase.co`):** **`UNRESOLVED`** via provider-side MCP (`supabase-mcp-server` `get_project` returned an access-control error and `list_projects` does not expose `dzrbdwvvkeddxljbltzm`; `scripts/start_n8n_staging.ps1` refuses `supabase.co` as production). Read-only ledger check confirmed `alembic_version = ['0010_evidence_extractions']`, `evidence_extractions` exists, and **`0011_processing_failures` is NOT applied**.

---

## 7. Reproducible Verification Commands
```powershell
.\.venv\Scripts\python.exe -m pytest -v tests/test_failure_management.py tests/test_migrations_and_integrity.py
.\.venv\Scripts\python.exe -m pytest -v
```
