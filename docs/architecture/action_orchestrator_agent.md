# CIPHER Phases 7–10 — Action Orchestrator & Multi-Agent Architecture

## 1. End-to-End Multi-Agent Architecture
All six HackFusion capabilities operate through the existing `MasterOrchestrator` (`app/orchestrator/master_graph.py`) with failure isolation and one correlated `trace_id`:
1. **Conversational Intake & Classification:** Existing `app/intake/` + `app/classification/` (4 domains, 59 subcategories).
2. **Case Memory RAG:** Existing `app/case_memory/` (`69,793` BGE-M3 `1,024`-dim vectors intact in Supabase pgvector).
3. **Safety & Policy Enforcement:** Existing `app/policy/` (`4` approved primary baselines, `59` pending subcategory policies, OPA v1 policies in `app/policy/policies/`).
4. **Duplicate Detection & Incident Grouping:** Existing `app/duplicate_detection/` (`root_incidents`, `root_incident_members`, `grievance_match_events`).
5. **Predictive Intelligence:** `app/predictive_intelligence/` (migration `0022_phase6_predictive`, deterministic SLA risk engine, honest `INSUFFICIENT_DATA` / `SLA_UNCONFIGURED` handling).
6. **Action Orchestrator & Ops Governance:** `app/action_orchestrator/` (migration `0023_phase7_action_ops`, policy-gated typed allowlist, human-in-the-loop approvals, idempotency, simulated redacted outbox).

## 2. Database Entities Added (Additive Migration `0023_phase7_action_ops`)
- `public.cipher_departments` (starts **empty** — zero fabricated departments)
- `public.cipher_officers` (starts **empty** — zero fictional personas)
- `public.cipher_work_orders` (independent per grievance even when grouped under a root incident)
- `public.cipher_resolution_proposals` (separate from permanent grievance closure)

Reused existing tables: `public.agent_action_executions`, `public.delivery_outbox`, `public.grievance_disputes`, `public.grievance_status_events`, `public.audit_events`, `public.grievances`.

## 3. Universal Unoverridable Prohibitions
Enforced in `app/action_orchestrator/lifecycle.py`:
- `AI_REJECT` — always `DENIED`.
- `AI_DETERMINE_LIABILITY` — always `DENIED`.
- `DELETE_GRIEVANCE` / `SILENT_DROP` — always `DENIED`.
- `AUTO_CLOSE` on sensitive / `WOMEN_SAFETY` / `CHILD_SAFETY` cases — always `DENIED`.
- `AUTO_CLOSE` when an open citizen dispute exists — always `DENIED`.
- `APPROVE_RESOLUTION` / `CLOSE_GRIEVANCE` / `HUMAN_CLOSE` by `AI_SYSTEM` — always `DENIED`.

## 4. External Delivery & Redaction
- External email/WhatsApp delivery is disabled by default.
- `app/action_orchestrator/notifications.py` records idempotent simulated events (`status='SIMULATED_SENT'`) in `public.delivery_outbox`.
- Sensitive and identity-hiding grievances automatically redact complaint narratives before payload persistence.

## 5. Mounted API Surface (`/api/v1/actions`)
- `GET /api/v1/actions/health`
- `GET /api/v1/actions/ops-summary`
- `POST /api/v1/actions/execute`
- `POST /api/v1/actions/work-orders`
- `POST /api/v1/actions/resolution-proposals`
- `POST /api/v1/actions/citizen/resolution-review`
- `POST /api/v1/actions/ops/departments`
- `POST /api/v1/actions/ops/officers`
