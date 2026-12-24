# CIPHER Phase 4.2 — Consolidated Case Memory & Policy Enforcement Architecture

## 1. Authoritative Component Ownership (`D:\CIPHER - Agentic AI`)
- **Case Memory Agent (`app/case_memory/`):**
  - `CaseMemoryRetrievalService` (`app/case_memory/retrieval.py`): authoritative read-only retrieval over `public.case_memory_documents` and `public.case_memory_embeddings` (`69,793` `bge-m3` 1,024-dim vectors in Supabase `pgvector`, partial IVFFlat indexes `ix_cm_emb_ivfflat_online_fraud`, `ix_cm_emb_ivfflat_cybercrime`, `ix_cm_emb_ivfflat_women_safety`).
  - Returns `CaseMemoryResponse` (`retrieval_id`, `trace_id`, `retrieval_status`, `matched_cases`, `has_documented_resolution=False`, `synthesis_status="DISABLED"` by default).
- **Category & Policy Master (`app/policy/master.py`):**
  - `CategoryPolicyMasterService`: manages versioned `public.cipher_category_master` (4 primary domains: `CYBERCRIME`, `ONLINE_FRAUD`, `WOMEN_SAFETY`, `CHILD_SAFETY` + 59 verified subcategories) and `public.cipher_policy_master` (`APPROVED`, `PENDING_APPROVAL`, `UNCONFIGURED`, `DISABLED`, `REFERENCE_ONLY`).
- **Policy Enforcement Agent & OPA (`app/policy/agent.py`, `app/policy/opa_client.py`, `app/policy/policies/`):**
  - Deterministic Python + private OPA v1 (`http://127.0.0.1:8181/v1/data/cipher/runtime/decision`) evaluation.
  - Fail-closed on OPA outage, timeout, malformed payload, missing category, or unconfigured policy.
  - Universal prohibitions: `AI_REJECT`, `AI_DETERMINE_LIABILITY`, and `AUTO_CLOSE` on sensitive cases.
  - Persists every evaluation to `public.policy_decisions` and `public.audit_events`.
- **Combined Read-Only Investigation (`app/policy/investigation.py`, `app/policy/router.py`, `app/orchestrator/master_graph.py`):**
  - Runs Case Memory + Policy Enforcement concurrently with bounded independent DB sessions (`overall_status`: `COMPLETED | PARTIAL | REVIEW_REQUIRED | BLOCKED | UNSUPPORTED`).
  - Strictly read-only (`read_only=True`): never mutates grievance status, assignments, closures, or incident groups.
- **Reference Implementation (`D:\CIPHER - Vernit-Case-Memory`):**
  - Retained strictly as a non-production reference for OPA Rego rules and Lab R&D (`1,000`-row SQLite `multilingual-e5-base` + `12` `reference_evaluation` SOPs).

## 2. Authenticated API Contracts (`/api/v1`)
- `GET /api/v1/policy/health` — OPA reachability & Case Memory model readiness.
- `GET /api/v1/policy/categories` — Authenticated operator listing of `cipher_category_master`.
- `GET /api/v1/policy/audit` — Authenticated inventory of all `4` primary policies and `59` subcategory policies (`APPROVED` vs `PENDING_APPROVAL`).
- `POST /api/v1/policy/approve` — Admin-only controlled policy approval (`PENDING_APPROVAL -> APPROVED` + audit event).
- `POST /api/v1/case-memory/retrieve` — Authenticated read-only `CaseMemoryResponse`.
- `POST /api/v1/policy/evaluate` — Authenticated `PolicyDecisionResponse` with separated `coverage`, `assessment`, `action_authorization`, and `opa` sections (derives `actor_id` & `actor_role` strictly from `OperatorPrincipal`).
- `POST /api/v1/investigations/read-only` — Authenticated `CombinedInvestigationResponse`.

## 3. Phase 4.2.1 Alignment & Limitations
- **Separated Decision Contract (`app/policy/agent.py`):**
  - `coverage.status`: `APPROVED | PENDING_APPROVAL | UNCONFIGURED | DISABLED | REFERENCE_ONLY | UNSUPPORTED_CATEGORY`
  - `assessment.status`: `ASSESSED | HUMAN_REVIEW_REQUIRED | CLARIFICATION_REQUIRED | POLICY_CONFIGURATION_INCOMPLETE | POLICY_EVALUATION_FAILED`
  - `action_authorization.status`: `PERMITTED | DENIED | REQUIRES_HUMAN_APPROVAL | NOT_EVALUATED | UNCONFIGURED_POLICY | AUTHORIZATION_FAILED`
  - Read-only evaluations (`proposed_action=None` / `EVALUATE_ONLY`) set `action_authorization.status = "NOT_EVALUATED"` and query OPA with `READ_CASE` (`data.cipher_config.runtime_actions`).
- **Subcategory Inheritance (`app/policy/master.py`):**
  - `resolve_effective_policy(...)` merges primary baseline restrictions/obligations into subcategories. All `59` subcategory policies remain `PENDING_APPROVAL` and cannot inherit unapproved automatic execution (`AUTO_ASSIGN`, `AUTO_RESOLVE`, `AUTO_CLOSE`).
- **Retrieval Performance (`EXPLAIN (ANALYZE, BUFFERS)` + 20x Warm Benchmark):**
  - Local `bge-m3` query embedding: `432.78 ms` cold / `178.12 ms` warm.
  - Women Safety `EXPLAIN (ANALYZE, BUFFERS)` (`ivfflat.probes = 4`): `Index Scan using ix_cm_emb_ivfflat_women_safety`, `202.011 ms` DB execution time.
  - 20-run warm end-to-end benchmark (`0` failures across `60` runs):
    - `ONLINE_FRAUD`: P50 `2,524.80 ms`, P95 `3,138.29 ms`, Max `4,912.90 ms` (Supabase Micro dual-branch `UNION ALL` + remote pooler RTT).
    - `CYBERCRIME`: P50 `2,512.95 ms`, P95 `2,811.52 ms`, Max `2,969.29 ms`.
    - `WOMEN_SAFETY` (authorized specialist): P50 `2,354.48 ms`, P95 `2,721.66 ms`, Max `2,765.67 ms`.
- **Phase 4.2.2 Security, Privacy & Audit Hardening (`0019_phase422_sec_audit`):**
  - **Runtime DB Role (`cipher_runtime`):** Non-superuser, `NOLOGIN`, `NOBYPASSRLS` role activated transactionally via `SET LOCAL ROLE cipher_runtime` + `set_config('app.case_memory_role', :role, true)` in `retrieval.py` and `agent.py`; resets cleanly on commit/rollback.
  - **Audience Disclosure Boundary:** `citizen` receives `ACCESS_DENIED` (`disclosure_tier="DENIED"`, `0` matches); `grievance_officer` receives `OFFICER_REDACTED` (`CYBERCRIME`/`ONLINE_FRAUD` only, masked `source_record_ids`, multi-pass PII/financial scrubbing); `restricted_specialist`/`women_safety_officer`/`investigator`/`admin` receive `SPECIALIST_REDACTED`.
  - **Append-Only Audit Integrity:** `REVOKE UPDATE, DELETE, TRUNCATE` for `cipher_runtime` and `PUBLIC` + `BEFORE UPDATE OR DELETE` trigger (`cipher_reject_audit_mutation()`) on `public.policy_decisions` and `public.audit_events`. Note: Supabase `postgres` table owner/superuser administrative capabilities remain outside application-runtime scope.
  - **Assessment Correctness:** Non-sensitive, confident (`>= 0.75`), `APPROVED` read-only investigations return `assessment.status = "ASSESSED"` (`human_review_required = False`); low confidence returns `"CLARIFICATION_REQUIRED"`; sensitive/identity-hiding/pending cases return `"HUMAN_REVIEW_REQUIRED"`.
- **Pending Future Phases:** Classification, Duplicate Detection, Intelligence, Officer Assignment, Action Orchestrator, Work Order, and SLA Escalation agents are intentionally not implemented in Phase 4.2.1.

## 4. Indian Official Policy Reference Library (`docs/reference_policies/india/`)
- **Artifacts:**
  - `docs/reference_policies/india/source_register.json` — `19` registered Indian legal/regulatory sources (`7` downloaded & text-extracted with SHA-256 checksums, `12` blocked/pending manual portal acquisition).
  - `docs/reference_policies/india/source_documents/` & `extracted_text/` — `130` PDF pages + `2` HTML pages (`374,693` extracted characters).
  - `docs/reference_policies/india/subcategory_source_matrix.csv` — exact `59`-subcategory mapping (`SUPPORTED`: `24`, `PARTIALLY_SUPPORTED`: `35`, `NO_AUTHORITATIVE_SOURCE_FOUND`: `0`, `NOT_APPLICABLE`: `0`).
  - `docs/reference_policies/india/policy_extraction_notes/index.md` — timeline summary (`RB-IOS 2026` effective `2026-07-01`, `IT Rules Amendment 2026` effective `2026-02-20`, `DPDP Rules 2025` staged commencement `2025-11-13` / `2026-11-13` / `2027-05-13`).
- **Governance & Runtime Integration:**
  - `load_source_provenance(category_code, subcategory_code)` in `app/policy/master.py` exposes sanitized `source_refs` and `evidence_coverage` on `PolicyDecisionResponse.coverage` without downloading or parsing PDFs at runtime.
  - All `59` subcategory policies remain `PENDING_APPROVAL` with `department_code='UNCONFIGURED'` and `sla_calendar_mode='UNCONFIGURED'`.
  - Complete structured dossiers and matrix: `docs/reference_policies/india/policy_dossiers/subcategory_dossiers.json` and `docs/reference_policies/india/policy_dossiers/CIPHER_4_59_POLICY_MASTER_COMPLETION_MATRIX.md` (`4` `APPROVED` primary baseline policies + `59` `PENDING_APPROVAL` subcategory dossiers).

## 5. Final Phase 4.3 — HackFusion Alignment & CIPHER-Owned Data Boundary
- **Authoritative Data Policy:** CIPHER uses **exclusively** its own datasets (`69,793` `bge-m3` embeddings in Supabase `pgvector`, `0` orphans, `0` HackFusion records), its `4`-domain / `59`-subcategory `public.cipher_category_master`, and `docs/reference_policies/india/`. HackFusion's mock CSV datasets (`grievance_category_master.csv`, `mock_grievance_history.csv`, `department_directory-CyhHxWN9.csv`) were **NOT** imported, ingested, embedded, or used as runtime configuration or test data.
- **Confidence Gate:** `DEFAULT_POLICY_CONFIDENCE_THRESHOLD = 0.85` (configurable via `CIPHER_POLICY_CONFIDENCE_THRESHOLD`, documented as an engineering parameter rather than a statutory rule).
- **Architecture Flow:**
  `Intake Agent (Structured Grievance) -> Case Memory RAG (bge-m3 / pgvector, Read-Only Supporting Evidence) -> Policy Master + OPA v1 (cipher-rego-v1.0.0) -> ASSESSED / CLARIFICATION_REQUIRED / HUMAN_REVIEW_REQUIRED -> Existing Authorized Backend Action Path`
- **Audit Actor:** Automated policy evaluations persist `audit_actor="AI_SYSTEM"`, `model="opa-v1/cipher-rego-v1.0.0"`, `timestamp`, `trace_id`, `reason_codes`, `reasoning`, and `source_refs` in `public.audit_events`; human actions preserve their authenticated human actor identity.

| HackFusion Requirement | CIPHER Implementation | Verification |
|---|---|---|
| Category Master as Source of Truth | `app/policy/master.py` (`public.cipher_category_master` & `cipher_policy_master`) | `PASS` (`4` `APPROVED` primary, `59` `PENDING_APPROVAL`, `C001` rejected as `UNSUPPORTED_CATEGORY`) |
| Sensitive & Identity-Hiding Enforcement | `app/policy/agent.py` + `app/policy/policies/runtime.rego` | `PASS` (`20/20` OPA + `test_sensitive_099_confidence_never_auto_closes`) |
| Confidence Threshold Gating | `CIPHER_POLICY_CONFIDENCE_THRESHOLD` (`0.85` default) | `PASS` (unit + live: `0.80` -> `CLARIFICATION_REQUIRED`, `0.90` -> `ASSESSED`) |
| Dense Vector RAG Case Memory | `app/case_memory/retrieval.py` (`69,793` `bge-m3` vectors, partial IVFFlat) | `PASS` (live 10-language + `20x` warm benchmark, `0` orphans) |
| Supporting Evidence Only (No Override) | `has_documented_resolution=False`, `synthesis_status="DISABLED"` | `PASS` (`test_combined_investigation_orchestrator_partial_and_blocked`) |
| Privacy & Disclosure Controls | `disclosure_tier` (`DENIED`/`OFFICER_REDACTED`/`SPECIALIST_REDACTED`) + `cipher_runtime` RLS | `PASS` (`rls_ws_count_as_citizen=0` vs `11,962` specialist) |
| `AI_SYSTEM` Audit Actor Logging | `app/policy/agent.py` (`_persist_and_return`) | `PASS` (unit + live `audit_actor="AI_SYSTEM"`) |
| No AI Rejection / Legal Liability | Hard blocks on `AI_REJECT` & `AI_DETERMINE_LIABILITY` | `PASS` (`20/20` OPA + unit tests) |

## 3. Local Startup & Verification Commands
```powershell
# 1. Start OPA v1 (from app/policy)
cd "D:\CIPHER - Agentic AI\app\policy"
.\.bin\opa.exe run --server --addr 127.0.0.1:8181 policies

# 2. Run OPA Rego unit tests (20/20)
.\.bin\opa.exe test policies -v

# 3. Run Phase 4.1.1 & Phase 4.2 pytest suites
cd "D:\CIPHER - Agentic AI"
.\.venv\Scripts\python.exe -m pytest tests/test_phase4_case_memory.py tests/test_phase42_policy_and_combined.py -v
```
