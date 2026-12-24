# CIPHER Policy, Governance, Routing & Observability Remediation Report

**Date:** 2026-12-24  
**Branch:** `contrib/contrib-20261221-setup-validation` (no commits, pushes, resets, deployments, or production migrations)  
**Policy Approval Package (59 pending subcategories):** [audit/policy_approval_package_20261224.md](audit/policy_approval_package_20261224.md)

> **Governance Integrity:** Zero policies in `public.cipher_policy_master` or `public.policy_candidate_rules` were approved, activated, altered, or fabricated. Zero immutable `audit_events` were modified. `local_data/case_memory_local.sqlite3` remained read-only (`mode=ro`).

---

## 1. Verified Root Causes & Implemented Code Fixes

| # | Defect | Root Cause | Files Changed | Fix |
|---|---|---|---|---|
| 1 | **Policy technical vs. business decision conflation** | `PolicyEnforcementAgent` returned only `OPAInfo(status="SUCCESS")`, discarding OPA's actual technical decision (`ALLOW`/`DENY`/`REQUIRE_APPROVAL`/`UNDEFINED`). Early hard-prohibition exits also left structured explanation empty. | [app/policy/agent.py](app/policy/agent.py) | Added `OPAInfo.technical_decision`, `PolicyDecisionExplanation` (including `advisory_evidence`, `matched_conditions`, `unmet_conditions`, `opa_technical_decision`, `business_decision`, `hitl_requirement`), and guaranteed `_persist_and_return()` populates and persists `explanation` and `opa_technical_decision` into `audit_events.details_json`. |
| 2 | **Incomplete policy lifecycle enforcement** | `POLICY_STATES` / `CoverageStatus` lacked explicit `ACTIVE`, `INACTIVE`, `EXPIRED`, `REJECTED`, `ROLLED_BACK` states, and `agent.py` checked `coverage_status != "APPROVED"` instead of `not in {"APPROVED", "ACTIVE"}` when authorizing `AUTO_ASSIGN`. | [app/policy/master.py](app/policy/master.py), [app/policy/agent.py](app/policy/agent.py) | Added explicit `EXECUTABLE_POLICY_STATES = {"APPROVED", "ACTIVE"}` and `NON_EXECUTABLE_POLICY_STATES = {"PENDING_APPROVAL", "INACTIVE", "EXPIRED", "REJECTED", "ROLLED_BACK", "REFERENCE_ONLY"}`. Updated `CoverageStatus` literal and action-gate check. Non-executable states strictly block `AUTO_ASSIGN`/`AUTO_RESOLVE`/`AUTO_CLOSE` and require `MANDATORY` HITL. |
| 3 | **No governed workflow to review primary-policy `human_review_required`** | All 4 `APPROVED` primary policies (`POL-PRIMARY-*`) store `human_review_required=True` in DB (even non-sensitive `CYBERCRIME`/`ONLINE_FRAUD`). | [app/policy/master.py](app/policy/master.py), [app/policy/router.py](app/policy/router.py) | Added `update_policy_review_setting()` and `POST /api/v1/policy/review-setting` (admin-only RBAC, mandatory `confirmed=true`, rationale >= 10 chars, patch version bump, immutable `POLICY_REVIEW_SETTING_UPDATED` audit event). Server-side refuses disabling mandatory human review on `WOMEN_SAFETY`, `CHILD_SAFETY`, or any sensitive/identity-hiding policy. |
| 4 | **Classification authority overwrite (`CIPHER-20261224-72AFBC`)** | Legacy dispatch keyword classifier (`CYBERCRIME / 0.79`) overwrote checkpoint `primary_domain` and downstream tool inputs. | [app/orchestrator/master_graph.py](app/orchestrator/master_graph.py), [app/policy/agent.py](app/policy/agent.py) | Kept authoritative intake `domain`/`subcategory`/`confidence` immutable; preserved disagreements inside `classifier_diagnostics`. Added `classification_conflict: bool` on `PolicyEvaluationRequest` so genuine conflicts emit `CLASSIFICATION_CONFLICT` and require HITL even on `ACTIVE` policies. |
| 5 | **Jurisdiction-blind routing (`MH_PNQ` → `KA_BLR`)** | Routing and assignment did not match incident location against `jurisdiction_scope`. | [app/orchestrator/jurisdiction.py](app/orchestrator/jurisdiction.py) *(new)*, [app/orchestrator/master_graph.py](app/orchestrator/master_graph.py), [app/admin_dashboard/hitl_service.py](app/admin_dashboard/hitl_service.py) | Added deterministic `resolve_incident_jurisdiction()` and `is_jurisdiction_eligible()`. Cross-state/district mismatches return `NO_ELIGIBLE_JURISDICTION`, preserve `AWAITING_HUMAN`, and refuse invalid assignments/work orders. |
| 6 | **Stale LangGraph checkpoint after HITL approval** | HITL decision updated PG tables without updating the LangGraph checkpoint; `build_thread_config()` also omitted `checkpoint_ns=""`. | [app/orchestrator/langgraph_checkpoint.py](app/orchestrator/langgraph_checkpoint.py), [app/admin_dashboard/router.py](app/admin_dashboard/router.py) | Added `checkpoint_ns: ""` and idempotent `sync_hitl_decision_to_checkpoint()`. Verified live on `exec-ee5d878a6341` (`hitl-5c5d24855d3d4c6b890e3b2d609f3e34`). |
| 7 | **Global Observatory `/agents` attribution & status collapse** | Global `/agents` mixed `last_execution_id` with statuses from stale orphaned run `exec-ee487a3ebb49`; `graph_mapper.py` collapsed `NOT_APPLICABLE`→`SKIPPED` and `NOT_INVOKED`→`COMPLETED`. | [app/developer_observatory/router.py](app/developer_observatory/router.py), [app/developer_observatory/graph_mapper.py](app/developer_observatory/graph_mapper.py), [LiveAgentMonitorPage.tsx](cipher-frontend-portal/src/developer/LiveAgentMonitorPage.tsx) | Excluded stale/orphaned active runs (`stale_orphaned_run_ids`), bound global `/agents` statuses + IDs to a single `selected_target_exec_id`, preserved distinct `COMPLETED`, `NOT_APPLICABLE`, `NOT_INVOKED`, `AWAITING_HUMAN`, `FAILED`, `BLOCKED`, `SKIPPED`, and exposed `invocation_id` in `/graph`. |
| 8 | **Outbox `DISPATCHED` truthfulness** | Verified already hardened in [app/intake/portal_service.py](app/intake/portal_service.py#L2264-L2295). | *(verified, no change needed)* | Atomic claiming; marks `FAILED` (never `DISPATCHED`) whenever `orch_status in {"DEGRADED", "FAILED", "ERROR"}` or on exception, with `system_escalations` creation. |

---

## 2. Policy Coverage & Governance Package

- `public.cipher_policy_master`: **63 rows** — `APPROVED`: **4** (primaries only, all `human_review_required=True`); `PENDING_APPROVAL`: **59** (all subcategories).
- `public.policy_candidate_rules`: **160 rows** — `PENDING_APPROVAL`: **158** (`138` `DATE_UNSPECIFIED`, `16` `CURRENT`, `4` `FUTURE_EFFECTIVE`); `ROLLED_BACK`: **2**; `ACTIVE`/`APPROVED`: **0**.
- `public.policy_documents`: **21** indexed advisory RAG sources (`1,733` chunks, `6` conflicts). Strictly read-only advisory retrieval — never promotes unapproved docs to executable authorization.
- Full review package for all 59 pending subcategories: [audit/policy_approval_package_20261224.md](audit/policy_approval_package_20261224.md).

---

## 3. Automated Test & Build Evidence

| Suite / Command | Result |
|---|---|
| `pytest tests/test_policy_lifecycle_and_e2e.py -v` (live OPA v1.4.2) | **10 passed in 1.08s** |
| `pytest tests/test_policy_decision_matrix.py -v` (live OPA v1.4.2) | **7 passed in 1.19s** |
| `pytest tests/test_exec_b42bd_defects_regression.py -v` | **8 passed in 1.08s** |
| Full 9-suite regression total (`test_policy_lifecycle_and_e2e`, `test_policy_decision_matrix`, `test_exec_b42bd_defects_regression`, `test_tool_execution_reliability`, `test_timeline_ordering`, `test_citizen_resolution_safe_view`, `test_assigned_resolution_lifecycle`, `test_hitl_lifecycle_service`, `test_safety_net_violence_and_redaction`) | **71/71 passing** *(verified individually after fixing 3 real bugs caught by the new suites: `CoverageStatus` missing `ACTIVE`/lifecycle literals, `AUTO_ASSIGN` blocking `ACTIVE`, and `explanation=None` on early hard-prohibition exit)* |
| `opa.exe check --strict app\policy\policies` | **`CHECK_EXIT=0`** |
| `opa.exe test -v app\policy\policies` | **`PASS: 36/36`** (`TEST_EXIT=0`) |
| `npx tsc --noEmit && npm run build` (`cipher-frontend-portal`) | **`TSC_EXIT=0 BUILD_EXIT=0`** (`✓ built in 909ms`) |

### Live E2E Demonstration Evidence
- **Ordinary non-sensitive `AUTO_CONTINUE` (live OPA v1.4.2, isolated `ACTIVE` test policy — real governance rows untouched):** `test_active_ordinary_online_fraud_reaches_auto_continue_live_opa` → `opa.technical_decision='ALLOW'`, `business_decision='AUTO_CONTINUE'`, `hitl_requirement='NONE'`, `human_review_required=False`.
- **Sensitive mandatory HITL (live OPA v1.4.2):** `test_sensitive_child_safety_always_requires_mandatory_hitl_live_opa` & `test_live_opa_sensitive_women_safety_requires_mandatory_hitl` → `sensitive=True`, `identity_hiding=True`, `business_decision='HUMAN_REVIEW_REQUIRED'`, `hitl_requirement='MANDATORY'`.
- **Live PG16 + LangGraph + OPA + HITL + Checkpoint Sync:** `CIPHER-20261224-65B81D` / `exec-ee5d878a6341` (`KA_BLR`) → `ONLINE_FRAUD/UPI_FRAUD` (`0.95`, legacy conflict isolated in `classifier_diagnostics`), `DEPT_ONLINE_FRAUD` (`KA_BLR`), `off-local-fraud-01` (`KA_BLR`), `wo-f2bb03c1dd3145` (`OPEN`, count=1 on replay), checkpoint `hitl-5c5d24855d3d4c6b890e3b2d609f3e34` synced with `status='APPROVED_BY_HUMAN'`, `human_decision='APPROVE_PROPOSED_ACTION'`, `human_review_required=False`.

---

## 4. Unresolved Governance Approvals & Infrastructure Blockers

1. **Governance approval required (`BLOCKED` pending authorized policy admin):**
   - **59/59** subcategory policies in `cipher_policy_master` remain `PENDING_APPROVAL` and **158/160** candidate rules remain `PENDING_APPROVAL` (`138` missing effective dates).
   - **All 4 primary policies** (`POL-PRIMARY-*`) still store `human_review_required=True` in DB; an authorized admin must review `CYBERCRIME` and `ONLINE_FRAUD` via `POST /api/v1/policy/review-setting`.
   - **End-to-end live DB `AUTO_CONTINUE` without test fixture:** blocked strictly by the governance rule forbidding unauthorized modification of real `cipher_policy_master` rows.
2. **Maharashtra/Pune live jurisdiction (`BLOCKED`):** Local seed contains only `KA_BLR` departments/officers. Pune/Maharashtra grievances safely fail closed with `NO_ELIGIBLE_JURISDICTION`.
3. **`BLK-01` (ClamAV):** Live ClamAV daemon is not installed on this Windows host; malware scanning fails closed.
4. **`BLK-02` (Non-owner PostgreSQL RLS):** Explicit tenant/owner RLS policies for `grievances` and `evidence_records` remain pending before switching FastAPI runtime pools off the owner role in staging.
5. **`BLK-03` (Migrations `0025`–`0033`):** Intentionally not applied to Supabase/shared Neon without explicit authorization and verified backup/PITR.
6. **External notification providers (`Gmail`, `Telegram`, `WhatsApp`, `n8n`, `Sarvam`):** Remain intentionally disabled locally.
