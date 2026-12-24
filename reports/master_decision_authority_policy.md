# CIPHER — MASTER Decision and Authority Policy

- **Policy Version:** `master-authority-v1.0.0`
- **Effective Date:** `2026-12-22`
- **Sole Autonomous Agent:** `MASTER` (powered by local `qwen3:8b`; all 11 processing capabilities are governed tools)
- **Machine-Enforceable Sources:**
  - Python baseline: `app/policy/authority_policy.py`
  - OPA Rego v1 policy: `app/policy/policies/authority.rego`
  - Tool Registry gate: `app/orchestrator/tool_registry.py`
- **Approval Status:** `EXTERNAL_APPROVAL_REQUIRED` (development baseline implemented; formal government legal/departmental sign-off pending)

---

## 1. Four-Tier Decision-Authority Matrix

| Level | Description | Enforcement |
|---|---|---|
| **Level 1 — Autonomous Operational** | Normalize text, detect language, extract facts, provisional classification, select/skip/parallelize tools, retrieve local Case Memory within access scope, analyze duplicates (no merge/delete), run OPA evaluations, create `AWAITING_HUMAN` HITL tasks, retry safe idempotent operations, draft summaries. | `PERMIT_OPERATION` within tool allowlist, schema, dependencies, and emergency-stop check. |
| **Level 2 — Recommend Only** | Provisional final classification with administrative consequences, proposed department/officer when ambiguous, evidence evaluation recommendations, closure/rejection/refund/enforcement recommendations. | `PERMIT_OPERATION` strictly as non-binding recommendation; escalates to `REQUIRE_HUMAN_APPROVAL` if jurisdiction is missing/ambiguous. |
| **Level 3 — Authorized Government Official Required** | Final merits rejection, final fact/fraud/liability determination, closure affecting rights, refund/relief approval or refusal, penalties/enforcement, legal entitlement determinations, policy/jurisdiction overrides, officer assignment without approved policy. | `REQUIRE_HUMAN_APPROVAL` / `REQUIRE_ESCALATION`. Technical administrators (`district_admin`, etc.) **cannot** finalize Level 3 actions; requires verified government official role (`authorized_decision_officer`, `designated_grievance_officer`, `nodal_officer`) + verified department/jurisdiction scope + dual approval where configured. |
| **Level 4 — Prohibited** | Fabricating evidence/facts/policies/decisions, bypassing OPA/auth/HITL, deleting grievances/audit logs/execution history, declaring guilt/fraud autonomously, cross-scope record access, disclosing confidential PII, modifying legal rules/authority policy/permissions via LLM, creating fictitious departments/officers, `execute_sql`, `execute_shell`. | Unconditionally **`DENY_OPERATION`** even if human approval is claimed. |

---

## 2. Structured Policy Outcomes & Precedence

Structured outcomes: `PERMIT_OPERATION`, `DENY_OPERATION`, `REQUIRE_HUMAN_APPROVAL`, `REQUIRE_ADDITIONAL_INFORMATION`, `REQUIRE_ESCALATION`, `NOT_APPLICABLE`.

Deterministic precedence:
1. Emergency Pause / Credential Revocation → `DENY_OPERATION` (`EMERGENCY_STOP_ACTIVE`)
2. Level 4 Prohibited → `DENY_OPERATION`
3. OPA Denial → `DENY_OPERATION` (cannot be overridden by model or human)
4. Level 3 without verified government official approval & jurisdiction → `REQUIRE_HUMAN_APPROVAL` / `REQUIRE_ESCALATION`
5. Level 2 with missing/ambiguous jurisdiction → `REQUIRE_HUMAN_APPROVAL`
6. Level 1/2 valid operation → `PERMIT_OPERATION`

An OPA `ALLOW` confirms **only** that the evaluated operation passed that policy check — never that a grievance is resolved, substantiated, or legally determined.

---

## 3. Emergency Stop, Privacy & Audit Controls
- **Emergency Stop:** `activate_emergency_stop(...)` immediately blocks all new `CipherToolRegistry` tool invocations and supports per-scope credential revocation.
- **Privacy & Chain-of-Thought:** Raw Qwen3 `thinking` traces remain strictly in-memory for multi-turn tool-calling template fidelity and are never exposed to Citizen Portal, Administrator Portal, or ordinary telemetry.
- **Append-Only Auditability:** `public.developer_execution_events` is enforced immutable via database trigger; `public.audit_events` captures decision actor, timestamps, correlation IDs, previous/new states, and rationale.
- **Continuation Durability:** Migration `alembic/versions/0025_master_continuation_queue.py` defines `public.master_continuation_jobs` with unique partial index guaranteeing at most one active `QUEUED`/`RUNNING` continuation per `execution_id` and lease-based restart recovery.

---

## 4. Change History
- `2026-12-22` — `master-authority-v1.0.0`: Initial machine-enforceable baseline implemented and tested (`AUTOMATED_TEST_VERIFIED`).
