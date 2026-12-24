# CIPHER Phase 5 — Duplicate Detection & Incident Grouping Agent

## 1. Architecture & Selective Reuse
- **Production Package:** `app/duplicate_detection/` (`config.py`, `geo.py`, `extraction.py`, `matcher.py`, `service.py`, `router.py`).
- **Selective Reuse from `D:\CIPHER - sharwal-pardeshi` (`cipher_grouping` v3.2, commit `afe40ca`):**
  - **Adapted:** `geo.py` (`haversine_m`, `locality_key`, `GazetteerGeocoder`), `extraction.py` (`parse_incident_time`, `parse_place`, `detect_prompt_injection`), `matcher.py` (multi-factor pair comparison, contradiction guards, sparse-metadata review routing).
  - **Rejected:** `SQLiteRepository`, `FINAL_TAXONOMY.json`, standalone canonical classifier, demo datasets, fine-tuning pipeline.
- **CIPHER Authoritative Infrastructure Reused:**
  - Ollama `bge-m3` (`1,024`-dim) via `OllamaEmbedClient`.
  - PostgreSQL/Supabase `pgvector` tables (logically separate from the `69,793`-doc Case Memory corpus):
    - `public.live_grievance_embeddings` (`ix_lge_domain_scope`)
    - `public.root_incidents` (persistent `root_incident_id` created on the first grievance)
    - `public.root_incident_members` (`uq_rim_incident_grievance` prevents duplicate attachments)
    - `public.grievance_match_events` (append-only audit trigger `trg_grievance_match_events_append_only`)
  - Authoritative taxonomy via `CategoryPolicyMasterService` (`4` primary domains, `59` subcategories).

## 2. Relationship Outcomes & Decision Rules
- `DUPLICATE_SUBMISSION`: same **verified** authenticated complainant + exact text hash / strong match + compatible details.
- `SAME_INCIDENT`: different complainants + high semantic similarity + compatible incident time AND location (or shared evidence) + no contradictions + non-sensitive.
- `RELATED_INCIDENT`: shared pattern without same-occurrence evidence (including same-city `ONLINE_FRAUD` / `CYBERCRIME` complaints without shared evidence).
- `NEW_INCIDENT`: no sufficiently supported existing incident match; creates a new persistent `root_incident_id`.
- `REVIEW_REQUIRED`: sparse metadata, borderline scores, prompt injection, sensitive/`WOMEN_SAFETY`/`CHILD_SAFETY`, identity-hiding, or unvalidated category.

## 3. Authenticated API & Orchestrator Integration
- `GET /api/v1/duplicate-detection/health`
- `POST /api/v1/duplicate-detection/analyze` (derives `actor_id`/`actor_role` strictly from `OperatorPrincipal`; excludes `actor_role`/`actor_id` from request body)
- `MasterOrchestrator.detect_duplicates_and_group(...)` in `app/orchestrator/master_graph.py`.
- **Zero Silent Drops:** original grievance records are always preserved (`grievance_preserved=True`), even on `ACCESS_DENIED`, `REVIEW_REQUIRED`, or `DEGRADED_UNAVAILABLE` (Ollama outage).
- **Read-Only on Grievance Lifecycle:** never modifies grievance status, assignments, closures, or evidence.

## 4. Verification Summary
- **Migrations:** `alembic/versions/0020_phase5_dup_detection.py` and `alembic/versions/0021_phase51_canonical_membership.py` (`uq_rim_one_active_root_per_grievance` enforcing one canonical active root membership per grievance) applied cleanly.
- **Concurrency & Idempotency:** Domain-scoped `pg_advisory_xact_lock` + active membership pre-check prevents competing root incidents and duplicate attachments across retries.
- **Location Normalization:** Deduplicated `parse_place()` fixes `Pune, Pune` -> `Pune, Maharashtra` while preserving `Hardikar Hospital, Shivajinagar, Pune, Maharashtra`.
- **Submission Lifecycle Integration:** Non-blocking bounded call (`timeout=15.0`) added to `app/intake/gateway.py` after `session.flush()`; failures preserve the original grievance (`grievance_preserved=True`).
- **OPA Rego Tests:** `20/20 PASS`.
- **Python Tests (`test_phase4_case_memory.py`, `test_phase42_policy_and_combined.py`, `test_phase5_duplicate_detection.py`):** `38/38 PASS`.
