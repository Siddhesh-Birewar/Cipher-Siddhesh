# CIPHER Security & Incident Response Guide (Phase 2.13)

## 1. Authentication & Authorization Architecture
- **Citizens:** Authenticated via Supabase Auth (`/api/v1/citizen/auth/session`) or HMAC-signed session tokens (`app/citizen/auth.py`, 8h TTL). Ownership (`citizen_id`) is enforced on all `/api/v1/portal/*`, `/api/v1/cross-channel/*`, and `/api/v1/registration/*` routes.
- **Human Operators:** Authenticated strictly via verified Supabase Auth Bearer JWTs (`app/failures/auth.py`). Roles (`admin`, `supervisor`, `intake_officer`, `restricted_specialist`) are derived exclusively from server-controlled `app_metadata.cipher_role`. Custom `X-CIPHER-Role` and `X-CIPHER-Operator-Id` headers are rejected (`401`).
- **n8n Machine-to-Machine:** Authenticated via `X-N8N-Service-Token` + `X-N8N-Timestamp` + `X-N8N-Signature` (HMAC-SHA256) + durable nonce replay protection (`n8n_replay_nonces`), with `22 MiB` body cap (`N8nBodyCacheMiddleware`).

## 2. Database & Storage Hardening
- Production Supabase project `dzrbdwvvkeddxljbltzm` enforces `0009_harden_default_acls` (`anon` and `authenticated` have 0 `public` table privileges) and private `cipher-evidence` bucket (`public=false`).
- Note: `evidence_extractions` (`0010`) has `rowsecurity=false` in PostgreSQL; since `anon`/`authenticated` have zero `public` table privileges, PostgREST access remains blocked, and enabling RLS on `evidence_extractions` + `0011`–`0013` tables can be included in a future ACL maintenance pass.

## 3. Operational Alerts & Operator Response
| Alert | Condition | Operator Response |
| :--- | :--- | :--- |
| **DB / Storage Unhealthy** | `/health/ready` returns `503` or `db_health_failures_total` / `storage_health_failures_total` spikes | Verify Supabase connectivity on `dzrbdwvvkeddxljbltzm` and credentials. |
| **Gmail OAuth Missing / Expired** | `gmail_accounts = 0` or `invalid_grant` on `thecoresapiens@gmail.com` | Complete OAuth consent via `/api/v1/gmail/oauth/start` and verify Google OAuth publishing status (External Testing expires every 7 days). |
| **Failure Exhaustion / Ambiguity** | Failures reach `EXHAUSTED` or `NEEDS_OPERATOR` | Inspect via authenticated `/api/v1/failures` operator API; reconcile before any manual resend. |
| **Rate-Limit Surge (`429`)** | `rate_limited_requests_total` spikes on `/metrics/operational` | Inspect traffic at reverse proxy; check for credential stuffing or webhook loops. |
