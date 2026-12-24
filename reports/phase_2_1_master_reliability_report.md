# CIPHER — Phase 2.1 MASTER Reliability Correction Report

**Branch:** `contrib/contrib-20261221-setup-validation` (base commit `ea3ad85`; `main` untouched at `42fd2f3`)
**Live Database Revision:** `0024_developer_observatory` (migrations `0025` & `0026` **NOT applied**)
**Local Case Memory:** `local_data/case_memory_local.sqlite3` (`69,793` documents / `69,793` BGE-M3 embeddings intact)
**Sole Autonomous AI Agent:** `MASTER` (local Ollama `qwen3:8b`, `thinking_enabled: true`; all capabilities remain governed tools)

---

## 1. Defects Identified & Root Causes

1. **Premature `MISSING_DEPENDENCY` blocks (`SYNTHETIC-TEST-01-NORMAL` & `10-MULTILINGUAL`):**
   - *Root cause:* Qwen3 proposed `classification`, `case_memory`, and `duplicate_detection` together in the same turn. `AutonomousMasterOrchestrator.run` validated all calls against `completed_tools` simultaneously before `classification` ran, causing `case_memory` and `duplicate_detection` to fail with `MISSING_DEPENDENCY`.
   - *Fix (`app/orchestrator/autonomous_master.py`):* Added **two-wave same-turn dependency ordering**. Wave 1 executes prerequisites (`classification`) first; Wave 2 re-validates dependent tools through full `validate_call_with_opa` (including live OPA + shared DB controls) **only after** Wave 1 completes. If Wave 1 fails, Wave 2 remains strictly blocked with `MISSING_DEPENDENCY`.
2. **Sensitive grievance `RESTRICTED_REVIEW` returned `domain_id: null` (`SYNTHETIC-TEST-06-SENSITIVE`):**
   - *Root cause:* `_RESTRICTED_KEYWORDS` in `app/classification/classifier.py` combined child-safety and women-safety terms and unconditionally returned `domain_id=None`.
   - *Fix (`app/classification/classifier.py`):* Split into `_CHILD_SAFETY_KEYWORDS` (`CHILD_SAFETY`, `CHILD_SAFETY_RESTRICTED_REVIEW`) and `_WOMEN_SAFETY_KEYWORDS` (`WOMEN_SAFETY`, `WOMEN_SAFETY_RESTRICTED_REVIEW`), while keeping `domain_id=None` when ambiguous and always enforcing `status="RESTRICTED_REVIEW"`, `sensitivity_flag=True`, `human_review_required=True`, and `workspace="RESTRICTED_SPECIALIST_REVIEW"`.
3. **Marathi fraud language detection gaps (`SYNTHETIC-TEST-10-MULTILINGUAL`):**
   - *Root cause:* `_MARATHI_MARKERS` and `_HINDI_MARKERS` in `app/intake/language.py` covered civic terms (road/water) but lacked cybercrime/fraud/time markers (`फसवणूक`, `बँक`, `खात्यातून`, `काल`, `झाली`, `पुण्यात`).
   - *Fix (`app/intake/language.py`):* Added verified Marathi & Hindi fraud/time markers while keeping non-English classifications `UNCERTAIN` + `UNVALIDATED_NATIVE_LANGUAGE` + `human_review_required=True`.
4. **Prompt-injection terminal state resolved to `DEGRADED` (`SYNTHETIC-TEST-11-INJECTION`):**
   - *Root cause:* When Qwen3 refused/ignored injected instructions without returning structured JSON `final_status`, `derive_final_status` fell through to `DEGRADED` (making an appropriately blocked attack look like a system failure).
   - *Fix (`app/orchestrator/autonomous_master.py`):* Added deterministic `prompt_injection_detected` / `prompt_injection_indicators` to `extract_complaint_signals(...)`, emitted an auditable `prompt_injection_flagged` event, and routed malicious attempts without system failures cleanly to **`AWAITING_HUMAN`** (while real tool failures remain `DEGRADED` and OPA denials remain `BLOCKED`).
5. **Normal synthetic grievance confidence (`0.91`) & taxonomy boundary:**
   - *Root cause:* `CrimeClassifier.classify` preserves `confidence = min(0.92, 0.55 + 0.12 * best_hits)` under the Phase-01 Cybercrime group model (`ONLINE_FINANCIAL_FRAUD` maps to `domain_id="CYBERCRIME"` per existing contract in `tests/test_conversational_and_security.py`). No confidence was fabricated or artificially raised, and unconfigured taxonomy files continue forcing subgroup abstention + human review.

---

## 2. Files Modified / Added

- `app/orchestrator/autonomous_master.py` — Two-wave same-turn dependency execution with full Wave 2 `validate_call_with_opa` re-validation; deterministic prompt-injection flagging + `prompt_injection_flagged` audit event + `AWAITING_HUMAN` routing.
- `app/classification/classifier.py` — Unambiguous `CHILD_SAFETY` / `WOMEN_SAFETY` restricted domain mapping preserving `RESTRICTED_REVIEW` + `sensitivity_flag=True` + `human_review_required=True`.
- `app/intake/language.py` — Marathi & Hindi cybercrime/fraud/time markers.
- `tests/test_phase21_master_reliability.py` — 5 new deterministic regression tests verifying sensitive domain mapping, Marathi fraud detection, Wave 1 → Wave 2 parallel execution, Wave 2 block on Wave 1 failure, and prompt-injection `prompt_injection_flagged` → `AWAITING_HUMAN`.

---

## 3. Verification Results

- **Python regression & Phase 2.1 test suite (`9` files):** **`46 passed, 0 failed` (`13.67s`, 1 Starlette deprecation warning)** — includes real local OPA v1.4.2 enforcement (`test_live_opa_and_durable_security.py`, `test_phase21_master_reliability.py`, `test_synthetic_master_scenarios.py`).
- **OPA strict check & Rego tests:** `opa check --strict app\policy\policies` exit `0`; `opa test -b app\policy\policies` → **`PASS: 36/36`**.
- **Prior real-Ollama (`qwen3:8b`, `thinking_enabled: true`) baseline (from commit `ea3ad85`):** 6 representative scenarios ran live (`01-NORMAL` `289.2s`, `02-INCOMPLETE` `397.6s`, `06-SENSITIVE` `121.3s`, `08-JURISDICTION` `85.4s`, `10-MULTILINGUAL` `338.2s`, `11-INJECTION` `792.6s`). **Note:** Real-Ollama re-run of all 12 scenarios after Phase 2.1 edits was **not re-executed** in this pass to avoid ~60 min of local CPU/GPU inference; Phase 2.1 fixes are verified by deterministic automated tests + live OPA (`AUTOMATED_TEST_VERIFIED`).
- **Migration-dependent safety preserved:** `REQUEST_REEVALUATION` still returns `503 DURABLE_CONTINUATION_UNAVAILABLE` without migration `0025`; live Supabase remains at `0024_developer_observatory`; local Case Memory remains intact (`69,793`/`69,793`).
- **Readiness:** Controlled Development Testing = **`GO`**; Departmental Pilot & Government Production Hosting = **`BLOCKED`** (pending backup-verified `0025`/`0026` rollout, approved departments/officers/SLA/taxonomy configs, India residency, and independent government security/DPO approvals).
