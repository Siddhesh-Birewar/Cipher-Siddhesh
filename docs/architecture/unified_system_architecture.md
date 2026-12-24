# CIPHER — Unified System Architecture (Final Integration)

Authoritative production repository: `D:\CIPHER - Agentic AI` (Supabase PostgreSQL, Alembic head `0023_phase7_action_ops`, Next.js `16.5.0`, FastAPI, OPA v1, Ollama `bge-m3`).

## 1. Unified Application Route Map (`http://127.0.0.1:3000`)

| Route | Audience | Purpose |
|---|---|---|
| `/` | Public | Unified CIPHER Portal Hub linking Citizen Portal & 4 Administrator Domain Workspaces |
| `/citizen/intake` | Citizen | Conversational text/voice/document grievance intake with review & confirmation gate |
| `/citizen/dashboard` | Authenticated Citizen | Citizen-safe grievance tracking, status updates & Confirm/Dispute Resolution workflow |
| `/admin/login` | Administrator | Centralized Supabase Auth sign-in with 4 domain selector cards (`CYBERCRIME`, `ONLINE_FRAUD`, `WOMEN_SAFETY`, `CHILD_SAFETY`) + `District / Auditor` |
| `/dashboard/admin` | Authenticated Administrator | Live Supabase queue, KPIs, Quick Triage drawer, Department Analytics, Predictive Panel & Action Orchestrator Panel |

## 2. Centralized Authentication & Domain-Specific Role Matrix

All administrator identities derive strictly from server-controlled Supabase `app_metadata.cipher_role` claims via `app/admin_dashboard/authz.py`. Selecting a domain card on `/admin/login` sends `expected_domain` to `POST /api/v1/admin/auth/login`, which returns `403` if the verified account is not authorized for that domain.

| Role (`cipher_role`) | Allowed Domains | Default Workspace | Restricted Clearance | Cross-Domain Aggregates | Mutations |
|---|---|---|---|---|---|
| `cybercrime_admin` | `CYBERCRIME` | `?workspace=cybercrime` | No | No | Yes |
| `online_fraud_admin` | `ONLINE_FRAUD` | `?workspace=online-fraud` | No | No | Yes |
| `women_safety_admin` | `WOMEN_SAFETY` | `?workspace=women-safety` | Yes (default) | No | Yes |
| `child_safety_admin` | `CHILD_SAFETY` | `?workspace=child-safety` | Yes (default) | No | Yes |
| `district_admin` / `admin` | All 4 (or scoped) | `?workspace=district` | Explicit flag (default `false`) | Yes | Yes |
| `supervisor` / `intake_officer` | Assigned standard domains | Domain/district | Stripped unless explicit | No | Yes |
| `restricted_specialist` | Assigned restricted domains | Domain/restricted | Yes (default) | No | Yes |
| `auditor` | Assigned domains (default standard) | `?workspace=auditor` | Explicit flag (default `false`) | Yes | **No (`403`)** |

## 3. Canonical Multi-Channel Intake & Agent Pipeline

- **Channels preserved:** Web Portal (`/citizen/intake` & `/api/v1/intake/*`), Telegram (`Ir69KVHCOONTKtEQ`), Gmail (`SVFIJJkQJ2IaS8uV`), Evidence Processing (`LNndPkbd3utUplFJ`), Failure Management (`iaE1y8Rfa2KsGQxx`), Core Processor (`aqNyJOxIWRKWgdrs`).
- **Central Coordinator:** `MasterOrchestrator` (`app/orchestrator/master_graph.py`) with failure isolation and single correlated `trace_id`:
  1. Intake & Four-Category Classification (`app/intake/`, `app/classification/four_category.py`)
  2. Case Memory RAG (`app/case_memory/`, **`69,793`** BGE-M3 `1,024`-dim vectors; Child Safety keeps `NO_CORPUS_AVAILABLE`)
  3. Duplicate Detection & Incident Grouping (`app/duplicate_detection/`, `root_incidents`, `root_incident_members`, `grievance_match_events`)
  4. Policy Enforcement & OPA v1 (`app/policy/`, `app/policy/policies/`, **`20/20` Rego tests pass via `opa test -b`**)
  5. Predictive Intelligence (`app/predictive_intelligence/`, migration `0022_phase6_predictive`, bounded `POST /api/v1/predictive-intelligence/evaluate-batch`)
  6. Action Orchestrator & Ops Governance (`app/action_orchestrator/`, migration `0023_phase7_action_ops`, universal prohibitions, simulated redacted `delivery_outbox`, strict citizen ownership check on resolution review/dispute)

## 4. Honest Operational Configuration Status

- `public.cipher_category_master`: **59** subcategories (`sla_calendar_mode='UNCONFIGURED'`, `department_code='UNCONFIGURED'`).
- `public.cipher_policy_master`: **63** rows (`4` `APPROVED` primary baselines, `59` `PENDING_APPROVAL` subcategories).
- `public.cipher_departments`: **0** configured (fail-closed `NOT_CONFIGURED`).
- `public.cipher_officers`: **0** configured (fail-closed `NOT_CONFIGURED`).
- `public.predictive_sla_configs`: **0** approved targets (fail-closed `SLA_UNCONFIGURED`).
- `public.grievances`: **34** live persisted rows, **0** completed (`resolved`/`closed`) — resolution-time ML model stays honestly disabled (`INSUFFICIENT_DATA`).
- **External Notifications:** Disabled by default (`SIMULATED_LOCAL_OUTBOX` → `SIMULATED_SENT` in `public.delivery_outbox` with identity-hiding redaction).

## 5. Mounted API Summary (`24` Integrated Routes)

- **Admin & Centralized Auth (`/api/v1/admin` — 10 routes):** `POST /auth/login`, `POST /auth/refresh`, `POST /auth/provision`, `GET /me`, `GET /filter-options`, `GET /kpis`, `GET /queue`, `GET /analytics`, `GET /cases/{grievance_id}`, `POST /cases/{grievance_id}/triage`.
- **Predictive Intelligence (`/api/v1/predictive-intelligence` — 6 routes):** `GET /health`, `GET /summary`, `GET /grievances/{grievance_id}`, `GET /alerts`, `POST /alerts/{alert_id}/acknowledge`, `POST /evaluate-batch`.
- **Action Orchestrator (`/api/v1/actions` — 8 routes):** `GET /health`, `GET /ops-summary`, `POST /execute`, `POST /work-orders`, `POST /resolution-proposals`, `POST /citizen/resolution-review`, `POST /ops/departments`, `POST /ops/officers`.
