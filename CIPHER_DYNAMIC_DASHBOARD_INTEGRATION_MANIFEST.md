# CIPHER Dynamic Dashboard — Source-to-Target Integration Manifest

**Generated:** 2026-12-24  
**Target Local Repository:** `C:\Users\verni\CSE AIML\CIPHER-Integrated-Agentic-Final`  
**Target Branch:** `contrib/contrib-20261221-setup-validation` (checkpoint tag: `pre-dynamic-dashboard-integration-20261224` at `12d6e63`)  
**Canonical Source Ref:** `origin/integration/cipher-selective-features-20261223` @ `f21dc16141d5ba58a17795382547b8ec4b322b4a`  
**Common Merge Base:** `42fd2f37d64e9582ebe1b2587217c1d6e3690ff6`  
**State:** Local & uncommitted (no commit, push, PR, or production DB migration executed)

---

## 1. Module & File Mapping

### A. Database, Models & Runtime Context
| Source (`f21dc16`) | Target Path | Decision | Notes |
|---|---|---|---|
| `app/db/models.py` (diff) | `app/db/models.py` | **Merged** | Added `priority_score`, `priority_reasons`, `is_ood`, `prompt_injection_flag`, `syndicate_cluster_id`, `evidence_sha256`, `secondary_domains` on `GrievanceRecord`; widened `IntakeMessageRecord.message_id`/`external_message_id` to `String(255)`; added `AgentControlFlagRecord` and `DepartmentRegistryRecord`. Preserved all existing local models. |
| `app/db/runtime_context.py` | `app/db/runtime_context.py` | **Added** | Transaction-scoped actor/role context helper for least-privilege Postgres sessions. |
| `app/db/database.py` (diff) | `app/db/database.py` | **Merged** | Added `get_runtime_session_iter(...)`; preserved local PG16 asyncpg settings (`statement_cache_size=0`, `pool_pre_ping=True`, `pool_size=3`). |
| `0026_admin_perf_indexes.py` + `0027_evidence_rls_hardening.py` | `alembic/versions/0033_admin_perf_indexes_and_evidence_rls.py` | **Consolidated Sequential Migration** | Renamed & chained to `down_revision = "0032_policy_batch_conflicts"` to avoid collision with local `0026_master_continuation_queue` and `0027_master_security_controls`. Applied locally to `127.0.0.1:55432/cipher_local_app` only. |

### B. Backend Domain Services, Hardened Evidence & Governance
| Source (`f21dc16`) | Target Path | Decision |
|---|---|---|
| `app/governance/control_plane.py` | `app/governance/control_plane.py` | **Added** (`AgentControlPlane` kill-switches) |
| `app/departments/__init__.py`, `onboarder.py` | `app/departments/` | **Added** (modular department registry & SOP onboarding) |
| `app/grievance_intelligence/summary_service.py` | `app/grievance_intelligence/summary_service.py` | **Added** (AI Case Brief generation service) |
| `app/action_orchestrator/{department_officer_service,router,schemas,service}.py` | `app/action_orchestrator/` | **Added/Updated** (ops-bundle, action-plan, auto-work-order) |
| `app/predictive_intelligence/{engines,router,schemas,service}.py` | `app/predictive_intelligence/` | **Updated** (SLA configs, batch evaluation, escalation check) |
| `app/ai_runtime/grounding.py` | `app/ai_runtime/grounding.py` | **Added** |
| `app/assets/fonts/*.ttf`, `OFL-1.1.txt` | `app/assets/fonts/` | **Added** (NotoSans & NotoSansDevanagari for Unicode A4 PDF) |
| `app/admin_dashboard/{communication,pdf_summary,prioritization,reporting,resolution_prediction,schemas,service}.py` | `app/admin_dashboard/` | **Added/Updated** (full Dynamic Dashboard backend) |
| `app/admin_dashboard/authz.py` | `app/admin_dashboard/authz.py` | **Merged** (Strictest-Clearance-Wins `secondary_domains` + local `AUTH_PROVIDER=local` preserved) |
| `app/admin_dashboard/router.py` | `app/admin_dashboard/router.py` | **Merged** (17 new Dynamic Dashboard endpoints + preserved `/hitl/tasks*` & local `/auth/*`) |
| `app/classification/four_category.py` | `app/classification/four_category.py` | **Merged** (`groom(ed|ing)?` regression fix + `evaluate_universal_safety_net`) |
| `app/evidence/{private_storage_provider,scanner,service,extraction_service}.py` | `app/evidence/` | **Added/Updated** (quarantine-before-scan, fail-closed AV) |
| `app/storage/{base,local_private,private_fs_adapter,supabase_storage}.py` | `app/storage/` | **Added/Updated** (atomic private promotion) |
| `app/intake/child_safety/*` | `app/intake/child_safety/` | **Added** (15-subcategory CSAM quarantine & POCSO boundary router) |
| `app/intake/cybercrime/schema_types.py` | `app/intake/cybercrime/schema_types.py` | **Merged** (`"CHILD_SAFETY"` added to `SubcategoryBlueprint.primary_domain`) |
| `app/main.py` | `app/main.py` | **Merged** (mounted `child_safety_schema_router`; preserved `app_admin_router` & all local routers) |

### C. ML v2.1 Resolution Prediction Artifacts (JSON-only; Zero Pickle/Joblib)
| Artifact | Checksum / Policy | Status |
|---|---|---|
| `ml/resolution_prediction/*.py` | Pure Python transforms & applicability gates | Added |
| `ml/artifacts/resolution_prediction/v2_1/t10_calibration/calibrator_v2_1_t10.json` | JSON calibrator | Added |
| `ml/artifacts/resolution_prediction/v2_1/t12_runtime_bundle/runtime_bundle_v2_1_t12.json` | SHA-256 `0308984babf3edaa36b6ecf6476c64012696d422d9b60ea586e8901c22da3cdd` (**exact match**) | Added |
| `ml/artifacts/resolution_prediction/v2_1/t12_runtime_bundle/{t12_benchmark_report,t12_runtime_manifest}.json` | JSON metadata | Added |
| `ml/artifacts/resolution_prediction/v2_1/t13_release/trusted_release_v2_1_t13.json` | `allow_pickle_or_joblib: false`, `operational_predictions_enabled: false`, `operational_status: "UNAVAILABLE"` | Added |
| `data-and-lifecycle/configs/calibration/domain_sla_benchmarks.json` | Statutory reference benchmarks (not active dept SLAs) | Added |

### D. Dynamic Dashboard Frontend (`cipher-frontend-portal/src/admin/`)
- **Added:** `AdminCaseDashboardPage.tsx`, `AdminCommunicateModal.tsx`, `AdminGovernancePanel.tsx`, `AdminOpsGovernancePanels.tsx`, `CaseAiBriefCard.tsx`, `CaseOperationsPanel.tsx`, `CaseTimelineSection.tsx`, `CaseWorkflowStrip.tsx`
- **Updated:** `adminTypes.ts`, `AdminDashboardPage.tsx`, `AdminQuickTriageDrawer.tsx`
- **Merged:** `adminApi.ts` (preserved `refreshAdminSession` + all HITL API helpers), `AdminApp.tsx` (separated `#/admin/dashboard`, `#/admin/cases/:id`, and `#/admin/hitl`)
- **Preserved Intact:** `AdminLoginPage.tsx` (6 cards incl. `HITL Administration`), `AdminHitlInbox.tsx`, `App.tsx` (`#/app-admin`), `src/app-admin/AppAdminApp.tsx`, `src/developer/*` (`CipherIntelligenceNetwork`), `src/citizen/auth/AuthContext.tsx`

### E. Live OpenAPI Verified `/api/v1/admin/*` Endpoints (32 routes; 248 total app paths)
`POST /auth/login`, `POST /auth/refresh`, `POST /auth/provision`, `GET /me`, `GET /filter-options`, `GET /kpis`, `GET /queue`, `POST /queue/bulk-triage`, `GET /analytics`, `GET /assignable-admins`, `GET /cases/{grievance_id}`, `GET /cases/{grievance_id}/dashboard`, `GET /cases/{grievance_id}/summary.pdf`, `GET /cases/{grievance_id}/evaluate`, `GET /cases/{grievance_id}/decision-trace`, `GET /cases/{grievance_id}/communication`, `POST /cases/{grievance_id}/communication/send`, `POST /cases/{grievance_id}/ai-brief/generate`, `POST /ai-brief/backfill`, `POST /cases/{grievance_id}/reassess-priority`, `POST /prioritization/recalculate`, `GET /incident-clusters`, `GET /reports/operational`, `GET /governance/flags`, `PATCH /governance/flags/{node_name}`, `GET /departments`, `POST /departments/onboard`, `POST /departments/{department_id}/sops`, `GET /hitl/tasks`, `GET /hitl/tasks/{execution_id}`, `POST /hitl/tasks/{execution_id}/decision`, `POST /cases/{grievance_id}/triage`.

### F. Intentionally Excluded Paths (Reason)
- `C:\Users\verni\CSE AIML\CIPHER-Agentic` (`master-agentic-integration`, `606e3ba`) — unrelated Git history; excluded to prevent schema/orchestrator corruption.
- Standalone remote `backend/app/`, `frontend/`, `backend/alembic/` — incompatible schema, demo seeding, fictional personas, mock repositories.
- Raw `f21dc16` filenames `0026_admin_perf_indexes.py` & `0027_evidence_rls_hardening.py` — replaced by consolidated sequential migration `0033_admin_perf_indexes_and_evidence_rls.py`.
- Any `*.joblib` / `*.pkl` model weights — prohibited by `trusted_release_v2_1_t13.json` (`allow_pickle_or_joblib: false`).
- Private `local_data/case_memory_local.sqlite3` database & embeddings — never copied or modified (`mode=ro` only).
- Local `app/orchestrator/{langgraph_master,langgraph_checkpoint,autonomous_master,continuation,tool_registry,master_graph}.py`, `app/policy/{intelligence,activation,authority_policy,security_controls}.py`, `app/app_admin/*`, `app/developer_observatory/*`, `app/local_auth/*` — preserved untouched.
