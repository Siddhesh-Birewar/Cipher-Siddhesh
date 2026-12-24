# CIPHER Phase 6 — Predictive Intelligence Agent Architecture

## 1. Scope & Non-Negotiable Boundaries
- **Implemented inside:** `D:\CIPHER - Agentic AI` (`app/predictive_intelligence/`).
- **Zero Action Orchestration / Dispatch:** This agent is strictly read-only with respect to grievances (`public.grievances`) and does **not** assign officers, close/reopen cases, send emails, WhatsApp messages, or webhooks. It persists only its own time-specific assessment snapshots (`public.predictive_assessments`) and idempotent alert events (`public.predictive_alert_events`) ready for the future Action Orchestrator.
- **Zero Fabricated Data:** Uses exclusively CIPHER-owned database records, `public.cipher_category_master`, `public.cipher_policy_master`, `public.root_incidents`, `public.root_incident_members`, and `public.grievance_match_events`.

## 2. Live Data Readiness Audit (2026-12-19)
| Source | Live Count | Readiness Finding |
|---|---:|---|
| `public.grievances` | `34` | `34` valid `created_at` timestamps; `24` with `domain_id`; `17` with `subgroup_id`; **`0` completed (`resolved`/`closed`)** |
| `public.grievance_status_events` | `0` | No resolution timestamps recorded yet |
| `public.cipher_category_master` | `59` | **`0/59` SLA configured** (`sla_calendar_mode='UNCONFIGURED'`); **`0/59` department configured** (`department_code='UNCONFIGURED'`) |
| `public.cipher_policy_master` | `63` | `4` `APPROVED` primary baselines, `59` `PENDING_APPROVAL` subcategories |
| `public.root_incidents` / `root_incident_members` / `grievance_match_events` | `2` / `4` / `4` | Available for recurrence pattern detection |
| `public.policy_decisions` | `67` | Available for sensitivity / policy context |
| `public.grievance_ai_analyses` | `0` | No persisted structured summaries yet |

## 3. Capability Status Matrix
| Capability | Module | Live Runtime Status | Reason |
|---|---|---|---|
| SLA Deadline & Risk Engine | `app/predictive_intelligence/sla_engine.py` | **Deterministic Engine Ready / `SLA_UNCONFIGURED` on live rows** | `0/59` subcategories have approved SLA targets in `predictive_sla_configs` |
| Resolution-Time Prediction | `app/predictive_intelligence/engines.py` | **`INSUFFICIENT_DATA` (ML Model Disabled)** | `0` verified completed grievances (`min_required_sample_size = 30` per cohort) |
| Recurrence & Pattern Intelligence | `app/predictive_intelligence/engines.py` | **`AVAILABLE`** | Reuses Duplicate Detection `root_incidents` & excludes `DUPLICATE_SUBMISSION` rows from recurrence counts |
| Fair & Explainable Priority Assessment | `app/predictive_intelligence/engines.py` | **`AVAILABLE` / `INSUFFICIENT_DATA` when fields missing** | Uses verified severity, urgency, emergency flag, and safeguarding; ignores raw duplicate submission volume |
| Departmental Bottleneck Analysis | `app/predictive_intelligence/engines.py` | **`INSUFFICIENT_DATA`** | `59/59` subcategories have `department_code='UNCONFIGURED'` and no verified capacity denominators |

## 4. Actual SLA Breach vs Predicted Future Risk
- **`BREACHED` (`is_actual_breach=True`, `is_predicted_risk=False`):** Active elapsed time exceeds the approved target deadline (`remaining_hours < 0`).
- **`AT_RISK` / `BREACH_IMMINENT` (`is_actual_breach=False`, `is_predicted_risk=True`):** Deadline has **not** yet passed, but effective risk score (active time consumed + optional overdue task / unresolved blocker / unassigned risk boosts) meets CIPHER engineering thresholds (`0.75` for `AT_RISK`, `0.90` for `BREACH_IMMINENT`). These thresholds are documented CIPHER engineering parameters, **not** statutory mandates.
- **`PAUSED`:** Valid pause window excluded from active working time when `pause_allowed=True`.
- **`SLA_UNCONFIGURED`:** No approved SLA configuration exists; deadline and risk score are intentionally `None` / omitted.

## 5. Persistence & Migration
Additive Alembic migration: **`0022_phase6_predictive`** (`alembic/versions/0022_phase6_predictive_intelligence.py`, revising `0021_phase51_canonical_rim`):
1. `public.predictive_sla_configs` — versioned SLA configuration table (starts **empty**).
2. `public.predictive_assessments` — immutable time-specific prediction snapshots (`audit_actor='AI_SYSTEM'`).
3. `public.predictive_alert_events` — idempotent alert events (`UNIQUE(idempotency_key)`, statuses: `GENERATED`, `ACKNOWLEDGED`, `SUPERSEDED`, `RESOLVED`, `DISMISSED`).

## 6. Authenticated API Endpoints (`/api/v1/predictive-intelligence`)
All protected endpoints reuse `app.admin_dashboard.authz.AdminScope` (Supabase Auth JWT `app_metadata`):
- `GET /api/v1/predictive-intelligence/health`
- `GET /api/v1/predictive-intelligence/summary`
- `GET /api/v1/predictive-intelligence/grievances/{grievance_id}` (`?persist=false|true`, 404-masked on unauthorized restricted cases)
- `GET /api/v1/predictive-intelligence/alerts`
- `POST /api/v1/predictive-intelligence/alerts/{alert_id}/acknowledge` (blocks read-only auditors)

## 7. Orchestrator & Admin Dashboard Integration
- **`MasterOrchestrator.evaluate_predictive_intelligence()`** added in `app/orchestrator/master_graph.py` without introducing a second orchestration framework.
- **`AdminPredictivePanel`** (`frontend/src/components/admin/AdminPredictivePanel.tsx`) integrated into `/dashboard/admin`.
- All AI outputs carry an explicit disclaimer and `audit_actor='AI_SYSTEM'`; human alert acknowledgements are recorded under the authenticated human actor.
