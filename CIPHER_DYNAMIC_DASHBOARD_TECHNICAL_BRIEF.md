# CIPHER Dynamic Dashboard — Complete Technical Brief & Verification Proof

**Date:** 2026-12-24  
**Workspace / Branch:** `CIPHER_main` (`main` @ `ef235e3`)  
**Total Scoped Dashboard & ML Codebase:** **29,460 lines** across `app/admin_dashboard/`, `app/predictive_intelligence/`, `app/duplicate_detection/`, `app/governance/`, `ml/resolution_prediction/`, and `cipher-frontend-portal/src/admin/`  
**Verification Basis:** Every library version, line number, algorithm, equation, SHA-256 hash, route count, and runtime finding in this document was directly inspected or executed in `CIPHER_main` on 2026-12-24.

> [!IMPORTANT]
> **Key Status Summary**
> - **Dynamic Dashboard UI & APIs:** Live and running (`252` total OpenAPI paths, **`32` `/api/v1/admin/*` endpoints**), backed by **29,460 LOC**.
> - **ML Resolution Prediction v2.1:** Pure-JSON, zero-pickle survival & competing-risks engine (`1.57 MB` bundle, loads in `28.83 ms` on macOS, `0` forbidden imports). **Operational predictions are intentionally gated `UNAVAILABLE`** (`operational_predictions_enabled: false`) pending real-world shadow validation.
> - **Critical Integration Bug Found:** `shared/configs/taxonomy/v1/CIPHER_V1_TAXONOMY.json` exists in `CIPHER_Unofficial` (`8,368` bytes) but is **missing from `CIPHER_main`**, causing `HybridResolutionEngine.predict_single()` to raise `FileNotFoundError` at `ml/resolution_prediction/taxonomy.py:147` and silently return `ENGINE_UNAVAILABLE` at `app/admin_dashboard/resolution_prediction.py:813`.

---

## 1. Complete Technology Stack & Proof Matrix

All versions below were verified directly from installed packages (`.venv`) and `cipher-frontend-portal/package-lock.json`.

### 1.1 Frontend Stack (`cipher-frontend-portal/`)

| Technology | Verified Version | Where Used | Direct Proof |
| :--- | :--- | :--- | :--- |
| **React** / **React DOM** | `19.3.1` | Entire Administrator Portal SPA, lazy-loaded via `React.lazy()` | `cipher-frontend-portal/src/App.tsx:12` (`const AdminApp = lazy(() => import('./admin/AdminApp'))`) |
| **TypeScript** | `5.9.3` | Strict UI typing, API contracts, DTOs | `cipher-frontend-portal/src/admin/adminTypes.ts` (931 lines) |
| **Vite** | `8.4.0` + `@vitejs/plugin-react` `6.3.0` | Dev server (`:5173`), `/api` proxy to `:8444`, vendor chunk splitting | `cipher-frontend-portal/vite.config.ts` |
| **Tailwind CSS** | `4.3.5` + `@tailwindcss/vite` `4.3.5` | Responsive institutional portal styling | `cipher-frontend-portal/package.json` |
| **`lucide-react`** | `1.82.0` | All icons across queue, case view, drawers, modals | Imported across `cipher-frontend-portal/src/admin/*.tsx` |
| **`@supabase/supabase-js`** | `2.120.1` | Production auth fallback & session hygiene (preventing stale Supabase session hijack) | `cipher-frontend-portal/src/admin/adminApi.ts:91`, `src/citizen/auth/supabaseClient.ts:3-4` |
| **Charts / Data Visualization** | **Zero third-party chart libraries** | All KPI strips, progress indicators, horizontal/vertical timelines, and workflow bars are pure HTML/CSS/React | Import audit of `src/admin/*.tsx` shows zero `recharts`, `chart.js`, `echarts`, or `d3` imports |
| **Real-time Updates** | **Controlled fetch + debounced search + manual refresh tick** | Queue/KPI/analytics refresh via `refreshTick`, `AbortSignal`, debounced search timer (`setTimeout`), zero `EventSource`/`WebSocket` in admin UI | `cipher-frontend-portal/src/admin/AdminDashboardPage.tsx:307-438` |

*(Portal-wide dependencies `three` `0.187.0`, `motion` `14.14.0`, and `altcha` `3.9.0` exist in `package-lock.json` for landing/3D/CAPTCHA flows, lazy-loaded outside the admin bundle.)*

### 1.2 Backend Stack (`app/`)

| Technology | Verified Version | Where Used | Direct Proof |
| :--- | :--- | :--- | :--- |
| **FastAPI** | `0.168.3` | REST API framework, OpenAPI schema, dependency injection (`Depends`) | `app/main.py`, `app/admin_dashboard/router.py` (1,226 lines, 32 routes) |
| **Uvicorn** | `0.58.0` | ASGI HTTP server (`127.0.0.1:8444` locally; Vite proxy default) | Running process verified via `/health` → `200 {"status":"ok"}` |
| **Pydantic** | `2.14.4` | Strict request/response schemas, ML `ApplicabilityInput` validation (`extra="forbid"`), LLM JSON brief schema | `app/admin_dashboard/schemas.py` (509 lines), `app/grievance_intelligence/summary_service.py:35-48`, `ml/resolution_prediction/runtime_engine.py:96-110` |
| **SQLAlchemy (Async)** | `2.1.10` | Async ORM + parameterized SQL (`text(...)`) snapshots & joins | `app/db/database.py`, `app/admin_dashboard/service.py` (3,309 lines) |
| **asyncpg** | `0.32.0` | PostgreSQL / Supabase pooler driver (`pool_size=3, max_overflow=4, statement_cache_size=0`) | `app/db/database.py:38-56` |
| **aiosqlite** | `0.22.1` | Isolated local dev/test SQLite backend (`AUTO_CREATE_TABLES=true`) | `app/db/database.py:68-93` |
| **Alembic** | `1.20.1` | Additive schema migrations up to `0033_admin_perf_evidence_rls` | `alembic/versions/0033_admin_perf_indexes_and_evidence_rls.py` |
| **PyMuPDF (`pymupdf`)** | `2.3` | Printable A4 HTML→PDF case summaries with SIL OFL `NotoSans` & `NotoSansDevanagari` fonts | `app/admin_dashboard/pdf_summary.py:16,186-205`, `app/assets/fonts/` (`OFL-1.1.txt`) |
| **HTTPX** | `0.29.0` | Async client for Supabase Auth/Admin APIs, OPA policy engine, Ollama, Sarvam, Resend | `app/admin_dashboard/router.py:148-153`, `app/policy/opa_client.py`, `app/admin_dashboard/communication.py:25` |
| **Argon2id (`argon2-cffi`)** | `25.1.0` | Password hashing & verification for dev-only local auth (`local_auth_users`) | `app/local_auth/`, `app/admin_dashboard/router.py:98,113` |
| **ALTCHA** | `2.6.0` | Proof-of-work bot protection for citizen/portal flows | `requirements.txt:25` |
| **LangGraph** / **LangSmith** | `1.3.5` / `0.18.0` | `MASTER` multi-agent StateGraph, checkpoint sync on HITL decisions, optional tracing | `app/admin_dashboard/router.py:645-666`, `app/orchestrator/master_graph.py` |
| **OPA (Rego)** | Bundle v1 | Deterministic policy evaluation (`data.cipher.runtime.decision`, `data.cipher.authority.decision`) | `app/policy/opa_client.py:29-79`, `app/policy/policies/` *(note: only Windows `opa.exe` is vendored in repo)* |

### 1.3 AI, ML & Vector Stack

| Technology | Verified Version | Role in Dynamic Dashboard | Proof |
| :--- | :--- | :--- | :--- |
| **NumPy** | `2.5.5` | **Sole numerical runtime** for ML v2.1 survival/competing-risk inference & local SQLite cosine vector search | `ml/resolution_prediction/runtime_engine.py:15`, `app/case_memory/local_sqlite_retrieval.py:14,53-102` |
| **Ollama (`qwen3:8b`)** | Local (`127.0.0.1:11434`) | Offline AI Case Brief structured JSON generation (`brief-v2.0`) | `app/grievance_intelligence/summary_service.py:252-322` |
| **Ollama (`bge-m3`)** | Local (1024-dim) | Semantic embeddings for Duplicate Detection & Case Memory RAG | `app/duplicate_detection/config.py:14-16`, `app/case_memory/retrieval.py:151` |
| **Sarvam AI** *(optional)* | Online REST (`v1`) | Optional online LLM mode for Case Brief generation (disabled in offline mode) | `app/grievance_intelligence/summary_service.py:182-250` |
| **SQLite + `pgvector`** | Dual backend | Read-only Case Memory retrieval (`CASE_MEMORY_BACKEND=local` or `pgvector`) | `app/case_memory/local_sqlite_retrieval.py:24-86`, `app/case_memory/retrieval.py:145-166` |
| **Training-time ML stack** *(recorded in bundle, NOT imported at runtime)* | `scikit-learn 1.7.2`, `scipy 1.18.1`, `xgboost 3.0.5`, `pyarrow 20.0.0` | Offline model fitting, benchmarking, and calibration (`T05`–`T10`) | `ml/artifacts/resolution_prediction/v2_1/t10_calibration/calibrator_v2_1_t10.json` (`dependencies` key) |

---

## 2. How the Dynamic Dashboard Works (End-to-End Architecture)

```mermaid
flowchart TD
    UI["Vite + React 19 Admin Portal<br/>(cipher-frontend-portal/src/admin/)"] -->|"Bearer JWT + /api proxy"| API["FastAPI Router<br/>/api/v1/admin/* (32 routes)"]
    API --> AUTH["AdminScope RBAC & Clearance Gate<br/>(app/admin_dashboard/authz.py)<br/>Strictest-Clearance-Wins"]
    AUTH --> SVC["AdminDashboardService<br/>(TTL Caches: 20s / 60s / 120s / 300s)"]
    AUTH --> HITL["HITL Decision Service<br/>(202 Accepted → DurableContinuationWorker)"]
    AUTH --> COMM["Audited Comms Service<br/>(Resend Email / WhatsApp / Telegram links)"]
    AUTH --> GOV["Governance Control Plane<br/>(agent_control_flags kill-switch)"]
    SVC --> DB[("PostgreSQL / Supabase or SQLite<br/>Indexes: 0033_admin_perf_evidence_rls")]
    SVC --> PRIO["IntelligentPrioritizationEngine<br/>(0–100 Rule-Based Scorer)"]
    SVC --> PI["Predictive Intelligence & SLA Engine<br/>(app/predictive_intelligence/)"]
    SVC --> ML["HybridResolutionEngine v2.1<br/>(Pure-JSON Survival + Competing Cox + CQR)"]
    SVC --> PDF["PyMuPDF A4 Renderer<br/>(NotoSans + Devanagari, scrubbed metadata)"]
    SVC --> BRIEF["GrievanceAISummaryService<br/>(Ollama qwen3:8b / Sarvam, PII minimized)"]
    SVC --> DUP["Duplicate Detection & Clusters<br/>(Haversine + bge-m3 + Time Windows)"]
    SVC --> CM["Case Memory RAG<br/>(SQLite + NumPy / pgvector)"]
```

### 2.1 Admin Portal UI Modules (`cipher-frontend-portal/src/admin/`)

| File | LOC | Responsibility |
| :--- | ---: | :--- |
| `AdminApp.tsx` | 726 | Session state (`sessionStorage` token + refresh rotation), workspace router, role-aware navigation |
| `AdminLoginPage.tsx` | 337 | Domain-scoped login (District / Cybercrime / Online Fraud / Women Safety / Child Safety) |
| `AdminDashboardPage.tsx` | 2,105 | Main dynamic queue, KPIs, multi-facet filters, debounced search, analytics, pagination, bulk triage |
| `AdminCaseDashboardPage.tsx` | 1,734 | Deep per-case dashboard: AI brief, ML timeline/horizons, statutory benchmarks, evidence, audit, next-case nav |
| `AdminQuickTriageDrawer.tsx` | 1,150 | Slide-over triage drawer with `/evaluate` domain schema readiness check & assignment controls |
| `AdminGovernancePanel.tsx` | 761 | Feature-flag / kill-switch console (`global_ai_nodes` & per-node flags) + modular department onboarding |
| `AdminOpsGovernancePanels.tsx` | 378 | `AdminPredictiveControls` & `AdminOpsControls` (priority recalc, operational reports, clusters) |
| `AdminCommunicateModal.tsx` | 519 | Audited multi-channel outreach modal (Email via Resend, WhatsApp/Telegram deep-links with copy) |
| `CaseOperationsPanel.tsx` | 523 | Officer/department assignment, status transitions, SLA monitoring |
| `CaseTimelineSection.tsx` | 465 | `HorizontalCaseTimeline` & `VerticalStatusTimeline` (actual vs projected vs statutory milestones) |
| `CaseAiBriefCard.tsx` | 333 | Renders structured AI Case Brief + triggers `/ai-brief/generate` (`auto`/`online`/`offline`) |
| `CaseWorkflowStrip.tsx` | 76 | Compact case lifecycle stage indicator |
| `AdminHitlInbox.tsx` | 79 | Strictly sanitized HITL review inbox (PII-redacted execution review tasks) |
| `adminApi.ts` | 981 | Typed `fetch` wrapper with `Bearer` auth, `AbortSignal`, PDF blob download, refresh handling |
| `adminTypes.ts` | 931 | Complete TypeScript interface mirroring of backend Pydantic schemas |

### 2.2 Complete API Surface (`/api/v1/admin/*`, 32 Endpoints Verified in Live OpenAPI)

| Group | Endpoints |
| :--- | :--- |
| **Auth & Identity** | `POST /auth/login`, `POST /auth/refresh`, `POST /auth/provision`, `GET /me` |
| **Queue & Analytics** | `GET /filter-options`, `GET /kpis`, `GET /queue`, `GET /analytics`, `POST /queue/bulk-triage`, `GET /assignable-admins`, `GET /reports/operational` |
| **Case Workspace** | `GET /cases/{id}`, `GET /cases/{id}/dashboard`, `GET /cases/{id}/decision-trace`, `GET /cases/{id}/evaluate`, `POST /cases/{id}/triage`, `GET /cases/{id}/summary.pdf` |
| **Communication** | `GET /cases/{id}/communication`, `POST /cases/{id}/communication/send` |
| **AI & Prioritization** | `POST /cases/{id}/ai-brief/generate`, `POST /ai-brief/backfill`, `POST /cases/{id}/reassess-priority`, `POST /prioritization/recalculate`, `GET /incident-clusters` |
| **HITL Administration** | `GET /hitl/tasks`, `GET /hitl/tasks/{execution_id}`, `POST /hitl/tasks/{execution_id}/decision` |
| **Governance & Depts** | `GET /governance/flags`, `PATCH /governance/flags/{node_name}`, `GET /departments`, `POST /departments/onboard`, `POST /departments/{id}/sops` |

### 2.3 Authorization, RBAC & Strictest-Clearance-Wins

Proven in `app/admin_dashboard/authz.py`:
- **Never trusts client headers** for role, domain, or clearance. Claims are derived strictly from verified Supabase `app_metadata` (production) or `local_auth_users` with Argon2id + JWT rotation (strictly restricted to `APP_ENV in {"development", "test"}` via `app/main.py:106-109`).
- **Role matrix:** `admin`, `district_admin`, `cybercrime_admin`, `online_fraud_admin`, `women_safety_admin`, `child_safety_admin`, `supervisor`, `intake_officer`, `restricted_specialist`, `auditor` (read-only).
- **Restricted domains:** `WOMEN_SAFETY`, `CHILD_SAFETY` (`authz.py:22`).
- **Strictest-Clearance-Wins (`authz.py:97-128`):** `AdminScope.can_access_grievance_row(..., secondary_domains=...)` denies access if `sensitivity_flag` is true OR if **any** primary or secondary domain is restricted and `sensitive_clearance` is false.
- **Unauthenticated access proof:** Verified live `GET http://127.0.0.1:8444/api/v1/admin/kpis` → `401 {"detail":"Administrator Bearer authentication required."}`.
- **Database-level RLS prep (`alembic/versions/0033_admin_perf_indexes_and_evidence_rls.py`):** Creates 4 composite indexes (`ix_grievances_domain_status_created`, `ix_grievances_created_at_desc`, `ix_sla_alerts_grievance_id`, `ix_root_incident_members_root_active`) and PostgreSQL `NOBYPASSRLS` roles (`cipher_runtime`, `n8n_service`) with `cipher_claim_role()`, `cipher_claim_actor_id()`, and `cipher_claim_sensitive()`.

### 2.4 Caching & Operational Performance

| Cache | TTL | File & Line | Invalidated On |
| :--- | ---: | :--- | :--- |
| `_REFS_CACHE` | `300s` | `app/admin_dashboard/service.py:225` | Reference reload |
| `_ADMINS_CACHE` | `120s` | `app/admin_dashboard/service.py:227` | `invalidate_admin_dashboard_cache()` |
| `_SNAPSHOT_CACHE` | `60s` | `app/admin_dashboard/service.py:226` | Triage, priority recalc, AI brief, dept onboard |
| `_REPORT_CACHE` | `60s` | `app/admin_dashboard/reporting.py:17` | `force_refresh=true` or TTL expiry |
| `_CASE_DASHBOARD_CACHE` | `20s` | `app/admin_dashboard/service.py:228` | Any case/dashboard mutation |

### 2.5 Key Operational Workflows

- **HITL Continuation (`app/admin_dashboard/router.py:538-670`):** Checks emergency-stop kill-switch (`check_security_controls`), records decision transactionally, enqueues `REQUEST_REEVALUATION` into `public.master_continuation_jobs`, returns **`202 Accepted`**, and executes asynchronously via `DurableContinuationWorker` (PostgreSQL only; `app/main.py:423-424`). Non-reevaluation decisions sync straight into the LangGraph thread checkpoint.
- **Audited Multi-Channel Communication (`app/admin_dashboard/communication.py`):** Discovers contact channels strictly from persisted DB fields, blocks live email sends to synthetic domains (`.invalid`, `.example`, `.test`, `.localhost`, `example.com`), masks PII (`_mask_email`, `_mask_phone`, `_mask_tg`), uses Resend API strictly server-side, and logs WhatsApp/Telegram launches honestly as `EXTERNAL_APP_OPENED` rather than falsely claiming delivery.
- **Institutional A4 PDF Export (`app/admin_dashboard/pdf_summary.py`, `router.py:795-826`):** Runs PyMuPDF rendering off the event loop via `asyncio.to_thread`, embeds SIL OFL `NotoSans` + `NotoSansDevanagari` (supporting Hindi/Marathi/English script), applies strict `html.escape`, scrubs PDF metadata, honors server-side redaction (`identity_hiding`), and returns `Cache-Control: no-store` + `X-Content-Type-Options: nosniff`.
- **Governance Control Plane (`app/governance/control_plane.py`):** DB-backed kill-switch table (`agent_control_flags`) supporting `global_ai_nodes` and per-node disablement with `fallback_mode="DETERMINISTIC"`. Every toggle writes an immutable record to `audit_events`.

---

## 3. How the ML & Intelligence Layer Works (Algorithms, Math & Proofs)

The Dynamic Dashboard combines **five distinct analytical/ML subsystems**, each strictly labeled so deterministic rules, synthetic research models, statutory benchmarks, and LLM summaries are never confused.

### 3.1 ML Resolution Prediction Engine v2.1 (`ml/resolution_prediction/`)

An **end-to-end survival analysis + competing-risks + conformal uncertainty framework** serialized as **100% portable JSON** (`runtime_bundle_v2_1_t12.json`, `1,568,679` bytes — **`5.76x` smaller** than `9,035,477` raw upstream bytes), loaded with **NumPy only** (`FORBIDDEN_RUNTIME_MODULES_DURING_LOAD` verified empty: `[]`).

#### Dual Prediction Modes (`runtime_bundle_v2_1_t12.json`)

| Mode | Raw Fields | Encoded Features | Train Rows | Partition | Primary Survival Model |
| :--- | ---: | ---: | ---: | :--- | :--- |
| **`intake`** (at registration) | 12 | **72** | 15,000 | `TRAIN` | **Log-Normal AFT** (`intercept=5.3064`, `sigma=0.8014`) |
| **`checkpoint`** (mid-lifecycle) | 16 | **77** | 10,197 | `TRAIN` | **Log-Logistic AFT** (`intercept=5.1116`, `sigma=0.6131`) |

- **Leakage Guard:** `intake` explicitly excludes 9 mid-lifecycle fields (e.g., `elapsed_at_observation_hours`, `clarifications_requested_by_t0`, `evidence_supplemented_by_t0`, `is_restricted`, `normalized_location_key`, `snapshot_index`).
- **Categorical Encoding:** One-hot encoding over 9 vocabularies with `top_state_cap = 12` and explicit `__UNKNOWN__` buckets.
- **Numeric Features:** `police_pendency_prior_pct`, `recovery_rate_prior_pct` (`intake`); adds `elapsed_log1p`, `stage_count`, `clarifications_count` (`checkpoint`).

#### Exact Algorithms & Implemented Equations

1. **Parametric Accelerated Failure Time (AFT) Survival Models** (`ml/resolution_prediction/runtime_engine.py:714-746`)  
   Linear predictor: $\eta = \beta_0 + x^\top \beta$, standardized log-time: $z = (\log(\max(t, 10^{-4})) - \eta) / \sigma$.
   - **Log-Normal AFT** (`intake` primary — 72 weights, $\beta_0 = 5.3063742592$, $\sigma = 0.8014307524$):
     $$S(t \mid x) = \Phi(-z), \qquad Q_q(x) = \exp(\eta + \sigma \Phi^{-1}(q))$$
   - **Log-Logistic AFT** (`checkpoint` conditional primary — 77 weights, $\beta_0 = 5.1116088816$, $\sigma = 0.6130572222$; also in `intake` — $\beta_0 = 5.3167431583$, $\sigma = 0.4608806196$):
     $$S(t \mid x) = \frac{1}{1 + e^{z}}, \qquad Q_q(x) = \exp\!\left(\eta + \sigma \ln\frac{q}{1-q}\right)$$
   - **Weibull AFT** (checkpoint comparator):
     $$S(t \mid x) = \exp(-e^{z}), \qquad Q_q(x) = \exp(\eta + \sigma \ln(-\ln(1-q)))$$

2. **Competing-Risks Cause-Specific Cox Proportional Hazards (`competing_cox`)** (`runtime_engine.py:749-781`)  
   Models **4 mutually exclusive resolution/exit causes**:
   - `SUBSTANTIVE_VERIFIED_RESOLUTION`
   - `JURISDICTION_TRANSFER`
   - `DUPLICATE_CLOSURE`
   - `CITIZEN_WITHDRAWAL`
   - Uses precomputed **Breslow baseline cumulative hazard increments** `dh0` across **`8,882` unique event times** (`intake`) and **`5,904`** (`checkpoint`):
     $$dH_k(t \mid x) = \exp(x^\top \beta_k)\, dH_{0,k}(t), \qquad S_{\text{overall}}(t \mid x) = \exp\!\left(-\sum_{s \le t}\sum_k dH_k(s \mid x)\right)$$
     $$\mathrm{CIF}_k(t \mid x) = \sum_{s \le t} \bigl(S(s^- \mid x) - S(s \mid x)\bigr) \cdot \frac{dH_k(s \mid x)}{\sum_j dH_j(s \mid x)}$$
   - Verified conservation tolerance: `max_competing_conservation_error = 2.220446049250313e-15` (`t12_benchmark_report.json:35`).

3. **Non-Parametric Empirical Fallback (`aalen_johansen`)**  
   Aalen-Johansen stratum curves computed on `TRAIN` split: **`12` intake strata** and **`59` checkpoint strata**, requiring `min_stratum_support = 50`.

4. **Uncertainty Calibration — IPCW-CQR (`ipcw_cqr_log_scale`)** (`runtime_engine.py:784-834`)  
   **Inverse Probability of Censoring Weighted Conformalized Quantile Regression** fitted on the `CAL` split (e.g., `checkpoint__loglogistic__p25_p75`: `fit_ess = 1039.01`, `fit_n_events = 1291`, `log_scale_margin = -0.03410124`; `p10_p90`: `log_scale_margin = -0.06059254`):
   $$w = \max(\ln(1+q_{\text{hi}}) - \ln(1+q_{\text{lo}}),\, 0.05)$$
   $$q'_{\text{lo}} = \max\!\bigl(0,\, \exp(\ln(1+q_{\text{lo}}) - m \cdot w) - 1\bigr), \quad q'_{\text{hi}} = \max\!\bigl(0,\, \exp(\ln(1+q_{\text{hi}}) + m \cdot w) - 1\bigr)$$
   *(Asymptotic IPCW-estimated coverage conditional on independent censoring and $\le 720\text{h}$; finite-sample guarantees are explicitly disclaimed as not established.)*

5. **Frozen Offline Comparators / Benchmarks** (`calibrator_v2_1_t10.json` → `frozen_candidate_architecture`):
   - Survival comparator: `cox_ph`
   - Point-regression benchmarks: `ridge`, `xgb` (`xgboost 3.0.5`)
   - Research-only interval comparator: `quantile_hgb` (explicitly disabled: `allow_research_only_quantile_hgb: false`)

#### Supported Horizons, Benchmarks & Honest Gating

- **Supported horizons:** `[24, 72, 168, 720]` hours (`1d`, `3d`, `7d`, `30d`). **Unsupported:** `[2160]` hours (`90d`), and `cybercrime_720h_unsupported: true`.
- **Safeguarding exclusions:** `CHILD_PROTECTION` and `WOMEN_SAFETY` are hard-excluded (`SAFEGUARDING_RESTRICTED`).
- **Provenance & Release Gate (`trusted_release_v2_1_t13.json`):**
  - `source_id: "CIPHER_SYNTHETIC_V2"` (`is_synthetic: true`, `is_training_eligible_operational: false`)
  - `allow_pickle_or_joblib: false` (verified **0** `.pkl`/`.joblib` files in `ml/`)
  - `operational_predictions_enabled: false`, `operational_status: "UNAVAILABLE"`
  - `test_remained_sealed: true` (`TEST` split untouched)
  - Prerequisites to enable live predictions (`applicability_policy`): pass T14 sealed `TEST` validation, complete shadow-mode evaluation on **≥500 real cases per domain**, confirm **ECE ≤ 0.05** and **Brier Skill Score ≥ 0.0**, plus independent safeguarding board sign-off.
- **Recorded T12 Latency Benchmarks (`t12_benchmark_report.json`):**
  - Cold load: `14.511 ms` (Windows T12 ref) / **`28.83 ms`** (live macOS probe)
  - Full synthetic inference `p50` / `p95`: `0.620 ms` / `0.817 ms` (`intake`), `0.628 ms` / `0.766 ms` (`checkpoint`)
  - Early abstention `p50`: `0.158 ms`
  - Concurrency (4 workers) exact match: `true`; single-vs-batch max abs diff: `2.22e-16`
- **Research Preview Auth:** Server-minted short-lived HMAC-SHA256 token (`mint_server_research_authorization`, `ttl_seconds=60`) refuses hardcoded dev fallback when `APP_ENV=production`.
- **Statutory Reference Priors (`data-and-lifecycle/configs/calibration/domain_sla_benchmarks.json`):** Real 2024 NCRB pendency & recovery benchmarks clearly tagged `STATUTORY_REFERENCE` (never confused with active dept SLAs) — e.g., `CYBERCRIME` All-India police pendency `61.6%`, Metros `60.0%`, recovery `14.4%`, Maharashtra `79.3%`.

### 3.2 Operational Prioritization Engine (`app/admin_dashboard/prioritization.py`)

Deterministic, explainable, bounded **0–100 additive scoring model** (`CRITICAL ≥ 80`, `HIGH ≥ 60`, `MEDIUM ≥ 35`, `LOW < 35`). Terminal cases (`resolved`/`closed`) score `0.0`.

| Signal | Weight | Notes |
| :--- | ---: | :--- |
| Emergency harm flag | `+35.0` | Active emergency flag |
| Severity (`CRITICAL` / `HIGH` / `MEDIUM` / `LOW`) | `+30 / +22 / +10 / +2` | Missing severity adds uncertainty reason |
| SLA (`BREACHED` / `BREACH_IMMINENT` / `AT_RISK`) | `+28 / +20 / +12` | Actual breach vs projected risk |
| Safeguarding (`WOMEN_SAFETY`, `CHILD_SAFETY`, sensitive) | `+22.0` | Forces `needs_human_review = True` |
| Urgency (`IMMEDIATE` / `HIGH`) | `+20 / +12` | — |
| Escalated status | `+15.0` | — |
| Unresolved age | `+1.5 / day` (cap `15.0`) | Applied when boost ≥ 3.0 |
| Incident cluster size | `+4.0 / extra case` (cap `16.0`) | Never merges or deletes case IDs |
| Human review pending | `+6.0` | — |

### 3.3 Predictive Intelligence & SLA Engine (`app/predictive_intelligence/`)

- **Resolution-Time Baseline (`engines.py:33-85`):** Pure statistical cohort quantiles (`P25`, `P50`, `P75`, `P90` with linear interpolation). Honestly returns `INSUFFICIENT_DATA` when completed sample count `< 30`.
- **Recurrence Intelligence (`engines.py:88-210`):** Counts distinct `root_incident_id` values per `(domain, relationship_type)` while explicitly excluding `DUPLICATE_SUBMISSION` rows so duplicate bursts never masquerade as recurring systemic incidents.
- **Fair Priority Assessment (`engines.py:213-250`):** Rule-based `P1`–`P4` assessment driven by verified harm/severity/urgency/safeguarding — explicitly flags `DUPLICATE_VOLUME_EXCLUDED` rather than prioritizing by raw duplicate count.
- **SLA Policy Resolution & Risk Engine (`sla_engine.py:34-250`):** Timezone-aware UTC precedence (`APPROVED` subcategory → `APPROVED` domain baseline → `SLA_UNCONFIGURED`). Supports valid pauses, capped approved extensions, and reopened clocks. Thresholds: `0.75` (`AT_RISK`), `0.90` (`BREACH_IMMINENT`), `remaining < 0` (`BREACHED`).

### 3.4 Duplicate Detection & Incident Grouping (`app/duplicate_detection/`)

Deterministic multi-factor matcher (`matcher.py`) combined with semantic similarity (`config.py`):
- **Embeddings:** `bge-m3` (1024-dim normalized cosine similarity via Ollama): `≥ 0.84` same-event threshold, `≥ 0.72` related, `≥ 0.65` review. Semantic similarity **alone** never merges two grievances.
- **Geospatial (`geo.py`):** Haversine distance with precision slack (`≤ 500 m` match, `≥ 5,000 m` contradict). For online domains (`CYBERCRIME`, `ONLINE_FRAUD`), city-level proximity is downgraded to `WEAK`.
- **Domain-aware time windows:** Match / contradict hours — `CYBERCRIME` (`72h` / `720h`), `ONLINE_FRAUD` (`48h` / `336h`), `WOMEN_SAFETY` & `CHILD_SAFETY` (`24h` / `168h`).
- **Hard contradiction guards:** Time or location contradictions block `SAME_INCIDENT`, downgrading high-similarity pairs to `RELATED_INCIDENT`.
- **Outputs:** `DUPLICATE_SUBMISSION`, `SAME_INCIDENT`, `RELATED_INCIDENT`, `NEW_INCIDENT`, `REVIEW_REQUIRED`.

### 3.5 AI Case Brief & Case Memory RAG

- **AI Case Brief (`app/grievance_intelligence/summary_service.py`):** Prompt version `brief-v2.0`. Applies `minimize_pii_for_llm`, strips `<think>...</think>` blocks from reasoning models (`qwen3:8b`), validates output strictly against `GrievanceAIBriefPayload` Pydantic schema, supports per-grievance `asyncio.Lock` deduplication, offline (`qwen3:8b` via Ollama) or online (Sarvam AI), and records audit events.
- **Case Memory (`app/case_memory/local_sqlite_retrieval.py`, `retrieval.py`):** Read-only `sqlite3` URI (`?mode=ro`) + NumPy `np.dot` cosine scoring over `float32` vectors (or PostgreSQL `pgvector`). Enforces `collection_name`, `access_scope`, `is_negative_eval = 0`, and `model_name` filtering **in SQL before scoring**.

---

## 4. Direct Verification Proofs & Integration Findings

### 4.1 Verified Artifact SHA-256 Digests (`ml/artifacts/resolution_prediction/v2_1/`)

| Artifact | Size (bytes) | Computed Raw-Byte SHA-256 | Manifest / Release Check |
| :--- | ---: | :--- | :--- |
| `runtime_bundle_v2_1_t12.json` | 1,568,679 | `0308984babf3edaa36b6ecf6476c64012696d422d9b60ea586e8901c22da3cdd` | **Exact match** with `bundle_file_sha256` |
| `t12_runtime_manifest.json` | 1,518 | `6bf6b89e682872c7b98002d05524a5ac280904832f9eeaa0c51f056ac1b1e63b` | Differs from canonical/LF `manifest_sha256` `feae86585065eb547372df3acad214a9d87d0dd92fc48b73a278322a7e070995` (known formatting diff) |
| `calibrator_v2_1_t10.json` | 4,764 | `1963460a1d47c453e36473f826e37e4ef77601690879eb12cfef49730e3f0435` | Internal `calibrator_sha256`: `b4289de67f0851e06cb403e432dcb23794421fb47ca6107ffda54d47d2d94298` |
| `trusted_release_v2_1_t13.json` | 565 | `5856c036ceabbeba70de8566c4dc955adfd9cc8e5fb667b9f9f707f1ca1f9ad2` | `allow_pickle_or_joblib: false`, `operational_status: "UNAVAILABLE"` |

### 4.2 Executed Verification Commands & Results (macOS, 2026-12-24)

1. **Integration pytest suite:** `pytest tests/test_dynamic_dashboard_integration.py -v` → **`4 passed in 1.75s`**
   - `test_ml_v2_1_release_manifest_integrity_and_safeguards` — PASSED
   - `test_universal_safety_net_child_safety_grooming_regression` — PASSED
   - `test_admin_scope_strictest_clearance_wins_on_secondary_domains` — PASSED
   - `test_dynamic_dashboard_endpoints_require_authentication` — PASSED
2. **ML Runtime Isolation Probe:** `HybridResolutionEngine.from_bundle_dir(...)` loaded in **`28.83 ms`**; `FORBIDDEN_RUNTIME_MODULES_DURING_LOAD` loaded = **`[]`**; `*.pkl` / `*.joblib` files in `ml/` = **`[]`**.
3. **Live HTTP Smoke Checks:**
   - `GET http://127.0.0.1:8444/health` → `200 {"status":"ok"}`
   - `GET http://127.0.0.1:5173/` → `200`
   - `GET http://127.0.0.1:5173/api/v1/local-auth/config` → `200 {"auth_provider":"local","local_auth_enabled":true,"app_env":"development"}`
   - `GET http://127.0.0.1:8444/api/v1/admin/kpis` → `401`
   - `GET http://127.0.0.1:8444/openapi.json` → `252` total paths (`32` `/api/v1/admin/*`, `19` policy, `20` `/developer/*`)

### 4.3 Critical Integration Gaps Identified in `CIPHER_main` (`ef235e3`)

| Severity | Finding | Exact Proof | Impact |
| :--- | :--- | :--- | :--- |
| **High** | **Missing `shared/configs/taxonomy/v1/CIPHER_V1_TAXONOMY.json`** | Missing in `CIPHER_main` (`find CIPHER_main/shared` → none); present in `CIPHER_Unofficial/shared/configs/taxonomy/v1/CIPHER_V1_TAXONOMY.json` (`8,368` B) | `HybridResolutionEngine.predict_single()` raises `FileNotFoundError` at `ml/resolution_prediction/taxonomy.py:147`; caught silently at `app/admin_dashboard/resolution_prediction.py:813`, forcing `ENGINE_UNAVAILABLE` on every case |
| **High** | **Supabase migration drift (`0025` vs `0033`)** | Live Supabase DB is at `0025_rfc_core_governance` (`83` grievances); `CIPHER_main` expects `0026`–`0033` (and `CIPHER_Unofficial` has divergent `0026`/`0027` names) | Cannot safely point `CIPHER_main` at live Supabase without coordinated migration review |
| **Medium** | **Missing taxonomy reference files on startup** | FastAPI startup warning: missing `Data/Data/real_world/v1/taxonomy/DASHBOARD_DATA_REQUIREMENTS.json` and `reports/phase_0/FINAL_CATEGORY_COUNTS.csv` | Runs in isolated fallback mode |
| **Medium** | **Platform-specific OPA binary** | `app/policy/.bin/` contains only Windows `opa.exe` (101.8 MB); no macOS `opa` binary installed | Local OPA Rego checks/server unavailable on macOS unless installed via Homebrew |
| **Low / Design** | **Hardcoded `record_provenance="SYNTHETIC_DEMO"` in adapter** | `app/admin_dashboard/resolution_prediction.py:802` | Intended for synthetic research preview while operational predictions remain disabled |
| **Low** | **Untracked files in `CIPHER_Unofficial` not in `main`** | Missing: `deploy/staging/`, `scripts/n8n_signing_proxy.py`, `tests/test_clamav_staging_probe.py`, `tests/test_e2e_evidence_security.py`, `tests/test_n8n_signing_proxy.py`, `tests/test_postgres_rls_staging_guard.py` | Staging security hardening scripts/tests not yet merged |

---

*Document generated directly from live inspection and verification of `/Users/siddheshbirewar/Downloads/CIPHER NEW/CIPHER_main` (`ef235e3`).*
