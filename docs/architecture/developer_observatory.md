# CIPHER Developer Observatory

The **CIPHER Developer Observatory** is a dedicated, strictly **read-only** observability and live-trace layer allowing authenticated developers and hackathon judges to inspect actual multi-agent grievance execution from initial citizen input through post-registration processing.

## Architecture

- **Authoritative Backend & Persistence:** `D:\CIPHER - Agentic AI`
  - `app/developer_observatory/auth.py` — Independent developer auth (Argon2id + HMAC-SHA256 signed `HttpOnly` session cookie + double-submit CSRF protection + sliding-window login rate limiting + DB-backed session revocation).
  - `app/developer_observatory/redaction.py` — Server-side redaction masking PII, secrets, API keys, JWTs, `<think>` chain-of-thought blocks, binary blobs, and restricted-domain (`WOMEN_SAFETY` / `CHILD_SAFETY`) narratives.
  - `app/developer_observatory/emitter.py` — Failure-isolated `ExecutionEventEmitter` committing append-only events via an independent short-lived DB session so live SSE streams observe progress in real time without blocking or rolling back grievance transactions.
  - `app/developer_observatory/service.py` — Query, filter, artifact tab extraction, decision explanations, real infrastructure health checks, and PostgreSQL-backed SSE streaming (`Last-Event-ID` replay + heartbeats).
  - `app/developer_observatory/router.py` — Endpoints under `/api/v1/developer/*`.
- **Database Schema (Alembic `0024_developer_observatory`):**
  - `public.developer_execution_runs` — Execution headers linking `execution_id`, `conversation_id`, `trace_id`, and `grievance_id`.
  - `public.developer_execution_events` — Append-only event stream protected by a PostgreSQL `BEFORE UPDATE OR DELETE` immutability trigger.
  - `public.developer_revoked_sessions` — Revoked session JTIs for logout invalidation across workers/restarts.
- **Flagship UI:** `D:\CIPHER - Frontend\src\developer\` (`#/developer/login`, `#/developer/observatory`, `#/developer/observatory/:executionId`), built with CIPHER's warm-ivory, deep-navy, and brass visual identity.

## Local Credential Setup (No Default Passwords)

Developer Observatory fails closed (`503 DEVELOPER_OBSERVATORY_UNCONFIGURED`) unless all three server environment variables are configured. Generate an Argon2id hash and session secret locally:

```powershell
& "D:\CIPHER - Agentic AI\.venv\Scripts\python.exe" scripts/generate_developer_password_hash.py --generate-session-secret
```

Add the printed values to your local `.env` (never commit plaintext passwords or real hashes):

```env
CIPHER_DEVELOPER_USERNAME=<your-developer-username>
CIPHER_DEVELOPER_PASSWORD_HASH='$argon2id$...'
CIPHER_DEVELOPER_SESSION_SECRET=<generated-secret>
CIPHER_DEVELOPER_SESSION_TTL_SECONDS=3600
```

## Security & Permission Boundaries

1. Completely independent of Supabase Auth (citizen & admin logins).
2. Read-only role `developer_observer_readonly` cannot mutate grievances, assign officers, approve policies, or call `/api/v1/admin/*`.
3. Session token is stored strictly in an `HttpOnly`, `SameSite=Lax`, `Secure`-when-HTTPS cookie scoped to `/api/v1/developer` — never in `localStorage`, `sessionStorage`, URL parameters, or JavaScript-readable state.
4. `POST /api/v1/developer/auth/logout` enforces same-origin validation and double-submit `X-CSRF-Token`, then records the session `jti` in `developer_revoked_sessions`.

## API Surface

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/api/v1/developer/auth/login` | Public (rate-limited) | Verify Argon2id credentials & issue HttpOnly session cookie |
| `GET` | `/api/v1/developer/auth/me` | Developer cookie | Inspect active read-only session |
| `POST` | `/api/v1/developer/auth/logout` | Developer cookie + CSRF | Revoke session `jti` & clear cookies |
| `GET` | `/api/v1/developer/health` | Developer cookie | Live DB, Ollama, Sarvam config, OPA, master counts |
| `GET` | `/api/v1/developer/executions` | Developer cookie | Paginated, filtered execution list + aggregate stats |
| `GET` | `/api/v1/developer/executions/{lookup_id}` | Developer cookie | Full run detail, pipeline stages, explanations, trace IDs |
| `GET` | `/api/v1/developer/executions/{execution_id}/events` | Developer cookie | Ordered append-only events (`after_sequence` replay) |
| `GET` | `/api/v1/developer/executions/{execution_id}/artifacts` | Developer cookie | Sanitized JSON inspector tabs (only existing artifacts) |
| `GET` | `/api/v1/developer/executions/{execution_id}/stream` | Developer cookie | DB-backed SSE stream supporting `Last-Event-ID` & heartbeats |

## Honesty & Redaction Guarantees

- **No silent fallbacks or fabricated metrics:** Unconfigured SLAs report `SLA_UNCONFIGURED`, empty `cipher_departments` reports `UNCONFIGURED`, empty `cipher_officers` reports `AWAITING_HUMAN`, and `CHILD_SAFETY` Case Memory reports `NO_CORPUS_AVAILABLE`.
- **LLM failure transparency:** Failed or malformed model outputs record `llm_inference_failed` with `fallback_used: false`, redacted raw response text, and exact parse/validation error details.
- **Restricted domains:** `WOMEN_SAFETY` and `CHILD_SAFETY` complaint narratives, transcripts, and evidence excerpts are replaced with `[REDACTED_RESTRICTED_DOMAIN]` while preserving JSON structure and policy/routing decisions.
