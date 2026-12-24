# CIPHER — Administrator HITL Security & Developer Verification Report

- **Date:** 2026-12-21
- **Branch:** `contrib/contrib-20261221-setup-validation`
- **Previous Baseline:** `d046379` (Developer Portal + 5 pinned affectUI MIT components)

---

## 1. Backend Security Changes (`app/admin_dashboard/router.py`)

### Administrator Grievance/Case Access Denied at Backend Layer
- `GET /api/v1/admin/queue` → **`HTTP 403`** (`ADMIN_HITL_ONLY_ACCESS_DENIED`)
- `GET /api/v1/admin/cases/{grievance_id}` → **`HTTP 403`** (`ADMIN_HITL_ONLY_ACCESS_DENIED`)
- `POST /api/v1/admin/cases/{grievance_id}/triage` → **`HTTP 403`** (`ADMIN_HITL_ONLY_ACCESS_DENIED`, enforced before payload parsing)

### Dedicated Sanitized Administrator HITL Endpoints
- **`GET /api/v1/admin/hitl/tasks`** (`require_admin_scope`) — returns domain-scoped sanitized tasks from `public.agent_execution_runs` (`pii_redacted: true`, zero citizen/grievance content).
- **`GET /api/v1/admin/hitl/tasks/{execution_id}`** (`require_admin_scope`) — single sanitized task detail.
- **`POST /api/v1/admin/hitl/tasks/{execution_id}/decision`** (`require_admin_mutation`) — validates against `_PERMITTED_HITL_DECISIONS` (`APPROVE_PROPOSED_ACTION`, `REJECT_PROPOSED_ACTION`, `REQUEST_REEVALUATION`, `ESCALATE`), transitions `public.agent_execution_runs.status`, and records an append-only `audit_events` entry.

---

## 2. Verification Results

| Check | Result |
|---|---|
| `tests/test_hitl_and_admin_security.py` | **PASS: 3/3** (admin denied queue/case/triage, unauth denied, invalid decision rejected `422`) |
| `tests/test_developer_observatory.py` | **PASS: 8/8** |
| `tests/test_local_only_phase1.py` | **PASS: 2/2** |
| `opa test -b app/policy/policies` | **PASS: 20/20** |
| Frontend `typecheck` & `build` | **PASS** (exit `0`, `3,354` modules in `909ms`) |

---

## 3. Authorization Matrix

| Actor | `/api/v1/admin/queue`, `/cases/*`, `/triage` | `/api/v1/admin/hitl/*` | `/api/v1/developer/*` |
|---|---|---|---|
| Unauthenticated | `401`/`403` | `401`/`403` | `401` |
| Administrator (`*_admin`) | **`403 ADMIN_HITL_ONLY_ACCESS_DENIED`** | Allowed (domain-scoped, sanitized) | `401` (separate session) |
| Developer (`local-dev` Argon2id) | Separate session | Separate read-only mirror (`/developer/hitl-queue`) | Allowed (read-only observatory + live agents) |

---

## 4. Honestly Noted Remaining Items
- **Multi-developer `cipher_developer_access` DB table & Alembic migration:** Not applied to the shared Supabase project during this session because creating a new table requires explicit schema migration approval. Developer Observatory currently authenticates via the Argon2id `CIPHER_DEVELOPER_*` bootstrap identity.
- **Full Citizen-to-Agent-to-HITL-to-Decision live browser run:** Requires an authenticated citizen Supabase account and a live test grievance triggering an `AWAITING_HUMAN` state in `public.agent_execution_runs`.
