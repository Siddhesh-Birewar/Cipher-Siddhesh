# CIPHER — Government Production Readiness & Compliance Matrix

- **Assessment Date:** `2026-12-22`
- **Branch / Workspace:** `contrib/contrib-20261221-setup-validation` (`C:\Users\verni\CSE AIML\CIPHER-Integrated-Agentic-Final`)
- **Overall Release Decision:**
  - **Controlled Development Testing:** **`GO`**
  - **Departmental Pilot:** **`BLOCKED`** (requires approved departments, officers, SLA policy, legal basis approval, and data-residency plan)
  - **Government Production Hosting:** **`BLOCKED`** (requires Indian data residency, CERT-In/NIC/STQC independent security audit & safe-to-host clearance)

> **Important:** Software implementation and passing automated tests do **not** constitute legal compliance, departmental delegation, or government security certification.

---

## 1. Data Residency & Hosting Findings

| Component | Observed Location / Backend | Status | Notes |
|---|---|---|---|
| Operational PostgreSQL (Supabase Supavisor pooler) | **`ap-southeast-1` (Singapore)** | **`BLOCKED`** | Verified via hostname region pattern (no secrets logged). **Outside India** — requires migration to an approved Indian-region / NIC/MeghRaj sovereign database prior to government production hosting. |
| Historical Case Memory (69,793 vectors) | Local SQLite (`local_data/case_memory_local.sqlite3`) | **`LIVE_VERIFIED`** | 100% local; `public.case_memory_documents` = `0` in Supabase. |
| LLM & Embedding Inference | Local Ollama (`127.0.0.1:11434`, `qwen3:8b`, `bge-m3:latest`) | **`LIVE_VERIFIED`** | `AI_OFFLINE_ONLY=true`, `SARVAM_LLM_ENABLED=false`. |
| Policy Engine | Local OPA `v1.4.2` (`127.0.0.1:8181`) | **`LIVE_VERIFIED`** | `opa check --strict` exit `0`, `opa test` `20/20`. |
| External Messaging (WhatsApp, Telegram, Gmail, n8n) | Disabled in contributor runtime | **`LIVE_VERIFIED`** | Kept disabled/untouched. |

---

## 2. Official Compliance & Applicability Matrix (as of 22 Dec 2026)

| Source / Framework | Type | Key Applicable Provision | Current Evidence | Status |
|---|---|---|---|---|
| **DPDP Act, 2023** (`https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf`) | Statutory Act | Lawful basis / purpose limitation, data minimization, security safeguards, data principal rights | Data minimization & PII redaction implemented; formal lawful-basis & DPO approval pending | **`EXTERNAL_APPROVAL_REQUIRED`** |
| **DPDP Rules, 2025 & MeitY Timeline** (`https://www.meity.gov.in/static/uploads/2025/11/c56ceae6c383460ca69577428d36828b.pdf`, `https://www.meity.gov.in/documents/act-and-policies/enforcement-timeline-for-the-dpdp-act-2025-gDOxUjMtQWa`) | Delegated Rules / Commencement Notifications | Notice, retention, breach notification, phased commencement dates | Commencement applicability requires legal counsel sign-off against Gazette notifications | **`EXTERNAL_APPROVAL_REQUIRED`** |
| **India AI Governance Guidelines (5 Nov 2025)** (`https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc2025115685601.pdf`) | Government Guidelines (non-statutory) | Human oversight, transparency, risk mitigation, accountability | Single `MASTER` + HITL lifecycle + concise rationale + zero raw CoT exposure | **`AUTOMATED_TEST_VERIFIED`** |
| **CERT-In AI Security Auditing Guidelines v1.0 (4 Nov 2026)** (`https://www.cert-in.org.in/PDF/AI_Security_Auditing_Guidelines.pdf`) | Audit Framework | Risk-tiering, Agentic AI / LLM / RAG controls, prompt injection, excessive agency | Conservative High-Control posture adopted; tool allowlist, OPA gate, emergency stop, RAG compaction | **`EXTERNAL_APPROVAL_REQUIRED`** |
| **CERT-In Advisory CIAD-2026-0049 (15 Oct 2026)** (`https://www.cert-in.org.in/s2cMainServlet?VLCODE=CIAD-2026-0049&pageid=PUBVLNOTES02`) | Security Advisory | AI agents exceeding authorization / excessive agency | `master-authority-v1.0.0`, `authority.rego`, `CipherToolRegistry` allowlist, Level 3/4 enforcement | **`AUTOMATED_TEST_VERIFIED`** |
| **CERT-In Directions under Section 70B (28 Apr 2022)** (`https://www.cert-in.org.in/PDF/CERT-In_Directions_70B_28.04.2022.pdf`) | Binding Directions | ICT log retention (180 days) within Indian jurisdiction, 6-hour incident reporting, time sync | Operational DB/logs currently in `ap-southeast-1` (Singapore); incident POC & reporting SOP require departmental owner | **`BLOCKED`** |
| **GIGW 3.0 Security & Accessibility** (`https://guidelines.india.gov.in/security-guidelines-and-attributes/`, `https://guidelines.india.gov.in/`) | Government Guidelines | WCAG 2.1 AA, multilingual accessibility, **NIC / STQC / CERT-In-empanelled security audit & safe-to-host clearance** | Development UI builds cleanly; independent external security & accessibility audits **not performed** | **`EXTERNAL_APPROVAL_REQUIRED`** |

---

## 3. Risk-Tier Assessment (Conservative Higher-Control Posture)

| Dimension | Assessment | Control Implemented |
|---|---|---|
| Autonomy | **High** (multi-turn Qwen3 tool calling) | Single `MASTER` agent, 11-tool allowlist, bounded turns, `ContinuationManager` |
| Data Sensitivity | **High** (citizen grievances, Women/Child Safety domains) | PII redaction, restricted domain scopes, Admin HITL-only `403` isolation |
| Public-Service Impact | **High** (fraud, safety, rights-affecting outcomes) | Level 3 human official required; OPA fail-closed; zero autonomous closure/liability |
| Reversibility | **Medium-High** | Append-only audit/events, idempotent recovery, no silent duplicate merge/delete |
| External Exposure | **Controlled (dev)** | Local Ollama & OPA, messaging disabled; external hosting requires independent audit |

---

## 4. Open Departmental & Production Blockers

| Blocker | Current State | Required Approval Owner |
|---|---|---|
| `public.cipher_departments` | **`0` rows** (unconfigured) | Concerned State/Central Department Nodal Officer |
| `public.cipher_officers` | **`0` rows** (unconfigured) | Department HR / Competent Authority |
| `public.predictive_sla_configs` | **`0` rows** (unconfigured) | Department Policy / Citizen Charter Owner |
| Indian Data Residency & CERT-In 180-day log location | Supabase pooler in **`ap-southeast-1`** | Cloud/Infrastructure Owner & CISO |
| Lawful basis, retention schedule, DPDP notice | Pending legal review | Government Data Owner / Legal Counsel |
| Independent Safe-to-Host & AI Security Audit | Not performed (cannot be self-certified) | NIC / STQC / CERT-In-empanelled auditor |
| Durable queue migration `0025_master_continuation_queue` | Created & syntax-verified; not applied to live DB yet | Release Engineer / DB Owner |


---

## Verification Update (Post-`6eb7f10`)

- **Mandatory Live OPA Authority Enforcement (`LIVE_VERIFIED` against local OPA v1.4.2):** `CipherToolRegistry.validate_call_with_opa` calls `OPAClient.evaluate_authority_decision` (`cipher.authority.decision`) using strictly server-derived inputs and fails closed on timeout, malformed response, or omitted flags (`36/36` Rego tests pass, `30/30` Python tests pass).
- **Persistent Emergency Stop & Credential Revocation (`AUTOMATED_TEST_VERIFIED`, live DB rollout `BLOCKED`):** Migration `0026_master_security_controls.py` and `app/policy/security_controls.py` enforce shared DB state with `master_security:manage`, append-only audit events, and fail-closed DB-unavailability handling.
- **Durable Continuation Queue (`AUTOMATED_TEST_VERIFIED`, live DB rollout `BLOCKED`):** `DurableContinuationWorker` uses `public.master_continuation_jobs` (`0025_master_continuation_queue.py`) with atomic transactional enqueueing, `FOR UPDATE SKIP LOCKED` claiming, lease expiry recovery, and FastAPI lifespan integration.
- **Live Migration Status (`BLOCKED`):** Live Supabase (`dzrbdw...`, `aws-1-ap-southeast-1.pooler.supabase.com`) remains at `0024_developer_observatory` pending operator confirmation of a recoverable pre-migration backup/PITR point.
