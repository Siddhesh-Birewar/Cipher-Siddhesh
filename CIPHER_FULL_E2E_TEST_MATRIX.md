# CIPHER Full End-to-End Test Matrix

**Date:** 2026-12-24  
**Branch:** `contrib/contrib-20261221-setup-validation` (`12d6e63` + local uncommitted Dynamic Dashboard integration)

| ID | Category | Test Case | Expected Result | Actual Result | Evidence | Status |
|---|---|---|---|---|---|---|
| E2E-01 | Environment | Local PG16, OPA, FastAPI, Vite, Ollama ports | All 5 ports reachable | `55432`, `8181`, `8012`, `5173`, `11434` all `True`; HTTP `200` on FastAPI, OPA, Ollama | Live health checks | **PASS** |
| E2E-02 | MASTER Tools | Real LangGraph execution invokes required tools | All 6 tool nodes execute & persist checkpoint | `exec-e2e-tool-c199e561`: 6 tools invoked, `COMPLETED`, `auto_approved=True`, CP `1f1ff010-bd10-68a6-8007-e54ddebc21f2` | Live PG16 + OPA + SQLite | **PASS** |
| E2E-03 | Parallelism | `case_memory` + `duplicate_detection` execute concurrently | Positive overlap `> 0 ms` | **`109.0 ms`** overlap (also `203.0 ms` in prior run) | `verify_e2e_full.py` | **PASS** |
| E2E-04 | Case Memory | Read-only local SQLite access | Zero writes, returns real count | **`69,793`** documents via `mode=ro` | `verify_e2e_full.py` | **PASS** |
| E2E-05 | OPA | Live policy decision evaluation | Returns authoritative `ALLOW` | `opa_raw_status: "ALLOW"` from `127.0.0.1:8181` | `verify_e2e_full.py` | **PASS** |
| E2E-06 | OPA Tests | `opa check --strict` & `opa test` | Exit `0`, all Rego tests pass | `check=0`, **`PASS: 36/36`** | OPA v1.4.2 CLI | **PASS** |
| E2E-07 | Isolation | `CYBERCRIME` admin queue | Only `CYBERCRIME` records | `total=1`, `["CYBERCRIME"]`, `0` leaked | `CIPHER-E2E-CYB-82714` | **PASS** |
| E2E-08 | Isolation | `ONLINE_FRAUD` admin queue | Only `ONLINE_FRAUD` records | `total=16`, `["ONLINE_FRAUD"]`, `0` leaked | `CIPHER-E2E-FRD-A8C0C` | **PASS** |
| E2E-09 | Isolation | `WOMEN_SAFETY` admin queue | Only `WOMEN_SAFETY` records | `total=3`, `["WOMEN_SAFETY"]`, `0` leaked | `CIPHER-E2E-WMN-45A2E` | **PASS** |
| E2E-10 | Cross-Dept | Direct ID access across all 6 dept pairs (detail, dashboard, trace, PDF) | `404` masked / `403` | **`404`** on all 24 probes | `verify_e2e_full.py` | **PASS** |
| E2E-11 | Tamper | `?domain=<other_dept>` query param tamper (all 6 pairs) | `403 Forbidden` | **`403`** on all 6 probes | `verify_e2e_full.py` | **PASS** |
| E2E-12 | RBAC | Invalid bearer token → `/api/v1/admin/queue` | `401 Unauthorized` | **`401`** | `verify_e2e_full.py` | **PASS** |
| E2E-13 | RBAC | Dept admin → `/api/v1/app-admin/escalations` | Denied (`401`/`403`) | **`401`** for all 3 domains | `verify_e2e_full.py` | **PASS** |
| E2E-14 | RBAC | `app_admin` → `/api/v1/admin/auth/login` | Denied (`403`) | **`403 Forbidden`** | `verify_e2e_full.py` | **PASS** |
| E2E-15 | RBAC | `app_admin` → `/api/v1/app-admin/auth/login` | Allowed (`200`) | **`200 OK`** | `verify_e2e_full.py` | **PASS** |
| E2E-16 | Safeguarding | Secondary restricted domain blocks non-cleared admin | Denied | `can_access_grievance_row(..., ["CHILD_SAFETY"]) == False` | `test_dynamic_dashboard_integration.py` | **PASS** |
| E2E-17 | Safeguarding | `CHILD_SAFETY` grooming regression | `VULNERABLE_VICTIM`, floor `P1` | `VULNERABLE_VICTIM` in tags, `P1` | `test_dynamic_dashboard_integration.py` | **PASS** |
| E2E-18 | ML Release | Pure JSON only, zero `.joblib`/`.pkl`, operational disabled | `allow_pickle_or_joblib=False`, `UNAVAILABLE` | Verified + SHA-256 exact match on bundle | `trusted_release_v2_1_t13.json` | **PASS** |
| E2E-19 | APIs & PDF | Dynamic Dashboard endpoints & A4 PDF summary | HTTP `200`, valid `%PDF-` | `10/10` HTTP `200`; PDF `720,997` bytes | `live_dd_smoke.py` | **PASS** |
| E2E-20 | Regression | 7 focused pytest suites | All passing | **`37 passed in 6.12s`** | pytest | **PASS** |
| E2E-21 | Evidence AV | Live ClamAV daemon scan | Active scanner daemon | Not installed/running locally; fails closed | Local Windows env | **BLOCKED** |
| E2E-22 | DB RLS | Live `NOBYPASSRLS` role verification | Verified under non-owner role | Local tests ran as `postgres` owner role | Staging required | **BLOCKED** |
| E2E-23 | Prod DB | Apply migrations `0025`–`0033` to Supabase/Neon | Explicitly out of scope locally | Intentionally not applied | Safety constraint | **BLOCKED** |
