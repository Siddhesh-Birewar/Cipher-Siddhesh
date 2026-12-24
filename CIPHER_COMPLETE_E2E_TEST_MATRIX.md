# CIPHER — Complete Browser E2E Test Matrix

**Date:** 2026-12-24  
**Branch:** `contrib/contrib-20261221-setup-validation`  
**Primary E2E Case:** `CIPHER-20261223-3D8983` (`conv-815a2178e48f`, `exec-db1d8b00c95a`, `wo-ca76213018dc4e`)

| ID | Category | Test Scenario | Expected | Actual | Evidence | Status |
|---|---|---|---|---|---|---|
| B-01 | Environment | Local PG16, OPA, FastAPI, Vite, Ollama health | All 5 UP & HTTP `200` | `55432`, `8181`, `8012`, `5173`, `11434` all UP; Ollama `0.40.25` | Live socket & HTTP checks | **PASS** |
| B-02 | Citizen Auth | Register fresh local citizen through `#/portal/login` UI | `201 Created`, redirect to intake | `hydrogen-cit-e2e-20261224@cipher.local` registered & signed in | Hydrogen | **PASS** |
| B-03 | Intake UX | `Review draft` disabled while message is `Sending…` | Disabled during flight | `reviewDisabledWhileSending: true` | Hydrogen | **PASS** |
| B-04 | Citizen Submit | Real `ONLINE_FRAUD` UPI submission via Qwen3 (`qwen3:8b`) | HTTP `200`, valid draft, `CIPHER-...` ID | **`51.996 s`**, `ONLINE_FRAUD / UPI_FRAUD`, `CIPHER-20261223-3D8983` | Hydrogen (`final_step_141.png`) | **PASS** |
| B-05 | Citizen History | New case appears in **My grievances** & detail page | Matching narrative, location, status | Exact match on `#/portal/grievances/CIPHER-20261223-3D8983` | Hydrogen | **PASS** |
| B-06 | Outbox Dispatch | Durable outbox handoff to `MASTER` | `DISPATCHED` without hanging | `outbox-58365579031b` `DISPATCHED` in `16.3 s` | Postgres `orchestrator_outbox` | **PASS** |
| B-07 | MASTER Graph | Compiled LangGraph `StateGraph` execution | `LANGGRAPH_STATE_GRAPH`, checkpoints, 7 nodes | `13` PG checkpoints (`1f1ff071-56bb-6e74-8006-e794c0cfc01b`), **7/7 nodes**, `0` errors | `developer_execution_events` | **PASS** |
| B-08 | OPA Decision | Live OPA evaluation & policy coverage handling | `ALLOW` + pending coverage escalates to governance | `pdec-85809d6c5c27`: `opa=ALLOW`, `POLICY_COVERAGE_PENDING_APPROVAL` → `POLICY_GOVERNANCE` | Postgres `policy_decisions` | **PASS** |
| B-09 | Isolation (UI) | `CYBERCRIME` admin cannot see `ONLINE_FRAUD` case | `0` cases in queue, `404` direct URL | `0` queue items; direct URL → `404 Grievance not found.` | Hydrogen Stage A | **PASS** |
| B-10 | Isolation (API) | 3-dept matrix (`CYBERCRIME`, `ONLINE_FRAUD`, `WOMEN_SAFETY`) + query tamper | Own dept `200`, cross-dept `404`/`403` | All `ONLINE_FRAUD` `200`; all 14 cross-dept probes `404`/`403` | `verify_isolation_and_graph.py` | **PASS** |
| B-11 | Citizen Isolation | Other citizen accesses `CIPHER-20261223-3D8983` | `404` | **`404`** | `verify_isolation_and_graph.py` | **PASS** |
| B-12 | RBAC Separation | `app_admin` vs `dept_admin` vs `developer` | Cross-portal login/API denied | `403`/`401` on all cross-authority probes | Hydrogen + HTTP script | **PASS** |
| B-13 | Admin Dashboard | `ONLINE_FRAUD` sees case workspace & 6-card login | 6 cards; case visible with full trace | Verified 6 cards (`10_admin_login_6cards.png`) & case workspace | Hydrogen Stage B | **PASS** |
| B-14 | HITL Approval | Approve `exec-db1d8b00c95a` in `#/admin/hitl` | `APPROVED_BY_HUMAN`, work order created | `wo-ca76213018dc4e` (`DEPT_ONLINE_FRAUD` / `off-local-fraud-01`) | Hydrogen Stage C | **PASS** |
| B-15 | Dept Resolution | Transition `assigned` → `resolved` via UI (post-fix) | HTTP `200`, persisted `resolved` + timeline | **`HTTP 200`**, `resolved`, timeline persisted after reload | Hydrogen Stage D | **PASS** |
| B-16 | Citizen Resolution | Original citizen refreshes resolved case | Status **`resolved`**, no internal leaks | Badge **`resolved`**, clean citizen view (Resolution tab text = `BUG-P2-07`) | Hydrogen Stage E (`final_step_208.png`) | **PASS** |
| B-17 | Dev Observatory | Live graph reflects `exec-db1d8b00c95a` state | 8 nodes + `MASTER` `COMPLETED`, `HITL Gate` `0 pending` | Exact match; `Evidence`/`Predictive`/`Notifications` `NOT_INVOKED` | Hydrogen Stage F (`final_step_194.png`) | **PASS** |
| B-18 | PDF & Audits | Post-resolution A4 PDF & audit count | Valid `%PDF-`, complete audit trail | **`946,346` bytes**, `valid_pdf=True`, **`10` audit events** | `final_verify_and_cleanup.py` | **PASS** |
| B-19 | Notifications | Zero external messages sent | `delivery_outbox` = `0` | **`0`** external deliveries | `final_verify_and_cleanup.py` | **PASS** |
| B-20 | Regression Tests | 9 pytest suites | All passing | **`43 passed in 3.68s`** | pytest | **PASS** |
| B-21 | OPA CLI | `check --strict` & `test` | Exit `0`, all pass | `check=0`, **`PASS: 36/36`** | OPA v1.4.2 | **PASS** |
| B-22 | Frontend Build | `tsc --noEmit` & `vite build` | Exit `0` | `tsc=0`, `vite build=0` (`1.36s`) | Vite v8.4.0 | **PASS** |
| B-23 | ML Release | Pure JSON, zero `.pkl`/`.joblib`, disabled operational | `operational_predictions_enabled=false` | Verified exact bundle SHA-256; manifest format note `BUG-P3-10` | Python check | **PASS** |
| B-24 | Evidence AV | Live ClamAV daemon scan | Active scanner daemon | Not installed locally; fails closed | Local Windows env | **BLOCKED** |
| B-25 | DB RLS | Dedicated `NOBYPASSRLS` role verification | Verified under non-owner role | Local tests ran as `postgres` owner role | Staging required | **BLOCKED** |
| B-26 | Prod DB | Apply migrations `0025`–`0033` to Supabase/Neon | Out of scope locally | Intentionally not applied | Safety constraint | **BLOCKED** |