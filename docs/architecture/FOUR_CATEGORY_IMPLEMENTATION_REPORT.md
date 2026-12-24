# CIPHER Four-Category Intelligent Grievance Intake — Implementation Report

## 1. Authoritative Scope & Architectural Boundary

CIPHER has been specialized into a **four-category grievance-intake platform** across the **Web Portal**, **Telegram** (`@CIPHER_Intake_Bot`, Workflow `02` / `Ir69KVHCOONTKtEQ`), and **Gmail** (`thecoresapiens@gmail.com` / Workflow `03` / `SVFIJJkQJ2IaS8uV`), while WhatsApp (`Workflow 05` / `GNdoUYCiW0crgHOb`) remains deferred.

Supported primary categories (`SUPPORTED_PRIMARY_CATEGORIES` in `app/classification/four_category.py`):
1. `CYBERCRIME` (14 subcategories, including account hacking/unauthorized access, social media impersonation, email compromise, phishing/malicious links, cyberstalking, cyberbullying, online threats, identity theft, ransomware/extortion, online blackmail)
2. `ONLINE_FRAUD` (15 subcategories, including UPI fraud, internet/card/e-wallet fraud, vishing/fraud calls, phishing-based financial fraud, SIM-swap fraud, investment/trading/crypto scams, online shopping fraud, fake job scams, business email compromise)
3. `WOMEN_SAFETY` (15 subcategories, including sexual harassment, stalking, voyeurism, sexual assault, domestic violence, dowry harassment, workplace sexual harassment, cyber harassment against women, image-based abuse, trafficking, acid attacks)
4. `CHILD_SAFETY` (15 subcategories, including child sexual abuse concerns, online grooming, online exploitation, child cyberbullying, physical abuse, school-related/bullying/corporal punishment, child trafficking, child labour, neglect, missing children, unsafe school transport)

### Core Enforcements
- **Zero Citizen Category Selection:** No citizen-facing category dropdowns, radio groups, or category buttons exist. Citizens describe incidents naturally via text, voice, email, or attachments; AI classification (`primary_category`, `subcategory`, `secondary_categories`) is read-only and server-derived.
- **Ambiguity & Clarification (`CLARIFICATION_REQUIRED` / `MULTIPLE_INCIDENTS`):** Vague prompts (e.g., `"Someone is troubling me online."`, `"I have lost something through an online transaction."`, `"My child is facing problems."`) or clearly multi-incident prompts trigger contextual incident clarification rather than asking `"Which category?"`.
- **Out-of-Scope Rejection (`OUT_OF_SCOPE`):** Municipal, infrastructure, utility, garbage, pothole, property/land dispute, and unrelated civic complaints are rejected politely in `en`, `hi`, `mr`, or `gu` via `get_out_of_scope_message()`, blocked from registration in both `PortalIntakeService.confirm_and_register()` and `unified_engine.check_registration_preconditions()`, and never offered `Review & Submit` on the Web Portal.
- **Safety-First Triage (`evaluate_safety_triage`):** Computes emergency guidance (`112`, `181` Women Helpline, `1098` Child Helpline, `1930` / `cybercrime.gov.in` Cyber Financial Fraud Helpline) and `CSAM_RISK_BLOCK`, while `is_csam_risk_attachment()` blocks suspected CSAM filenames/contexts before storage, OCR, or LLM processing. All advisories clarify that CIPHER records grievances for review and does not directly lodge an FIR, NCRP, NCW, or POCSO report.
- **Deterministic Precedence & Multi-Label Support:** `CHILD_SAFETY` → `WOMEN_SAFETY` → `ONLINE_FRAUD` → `CYBERCRIME` with `secondary_categories` preserved (while ensuring ordinary financial UPI scams affecting a woman remain `ONLINE_FRAUD` unless harassment/violence/stalking signals are present).

---

## 2. Modified & Added Components

### Shared Python Authority (`D:\CIPHER - Agentic AI`)
- [`app/classification/four_category.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/classification/four_category.py): Authoritative four-category taxonomy, precedence & multi-label classifier (`classify_four_category_deterministic`), safety triage (`evaluate_safety_triage`), CSAM attachment blocker (`is_csam_risk_attachment`), localized out-of-scope (`OUT_OF_SCOPE_MESSAGES`) & clarification (`CLARIFICATION_MESSAGES`) templates.
- [`app/intake/field_registry.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/field_registry.py): Category-specific mandatory/optional field definitions (`CATEGORY_FIELD_REGISTRY`), evidence recommendations (`EVIDENCE_RECOMMENDATIONS`), dependency rules (`validate_category_completeness`), and category detail object builders (`build_category_details_objects`) — including preventing `transaction_or_ref_id`/UTR prompts on non-financial cybercrime and avoiding forced physical address prompts for online-only child safety incidents.
- [`app/intake/portal_schemas.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/portal_schemas.py): Extended schema models (`ClassificationProposalOut`, `StructuredFieldsOut`, `PortalDraftSessionOut`, `DualAIExtractionOutput`) with `primary_category`, `subcategory`, `secondary_categories`, `is_supported`, `classification_confidence`, `classification_status`, `safety_flags`, `emergency_guidance`, `missing_clarification`, and detail sub-objects.
- [`app/intake/dual_ai.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/dual_ai.py): Updated portal system prompt for Online (Sarvam `sarvam-105b-conversations`) and Offline (Ollama `qwen3:8b`) inference under the strict 4-category contract with no silent cross-mode fallback.
- [`app/intake/portal_service.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/portal_service.py): Integrated `classify_four_category_deterministic`, `evaluate_safety_triage`, `validate_category_completeness`, `_is_actual_credential_disclosure` (allowing cybercrime narratives like `"changed my password"` while still blocking actual credential disclosures/card numbers/PINs), CSAM upload blocking in `upload_evidence()`, and `OUT_OF_SCOPE` registration rejection.
- [`app/intake/portal_routes.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/portal_routes.py): Added `POST /api/v1/intake/unified/classify-and-validate` exposing the shared Python classification, triage, and completeness engine over HTTP.
- [`app/intake/unified_engine.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/unified_engine.py): Updated Telegram/Gmail shared domain inference and `OUT_OF_SCOPE` / supported-category registration preconditions without modifying Telegram's working agent interface.

### n8n Orchestration & Frontend
- [`00_cipher_core_grievance_processor.json`](file:///d:/CIPHER%20-%20Agentic%20AI/docs/integrations/n8n/workflows/production/00_cipher_core_grievance_processor.json) (backup stored in [`docs/integrations/n8n/workflows/backups/pre_four_category/00_cipher_core_grievance_processor.json`](file:///d:/CIPHER%20-%20Agentic%20AI/docs/integrations/n8n/workflows/backups/pre_four_category/00_cipher_core_grievance_processor.json)): Updated Workflow `00` (`aqNyJOxIWRKWgdrs`) Sarvam prompt and validator (`n00-val`) with 4-category classification & `OUT_OF_SCOPE` gating while keeping existing workflow IDs and triggers intact.
- Frontend (`D:\CIPHER - Frontend`): Updated `src/citizen/services/live/portalApiClient.ts`, `src/citizen/state/CitizenDraftContext.tsx`, and `src/citizen/contextual/ReviewSurface.tsx` to render read-only AI classification (`primary_category`, `subcategory`, `secondary_categories`), display `emergency_guidance`, and hide `Review & Submit` on `OUT_OF_SCOPE` drafts (`npm run typecheck` and `npm run build` exited 0).

---

## 3. Channel Preservation & Processing Matrix

| Channel | AI Processing Mode | Intake Modes | Category Selection UI |
| :--- | :--- | :--- | :--- |
| Web Portal (`http://127.0.0.1:8443`) | Online (`Sarvam`) or Offline (`Ollama qwen3:8b`, `faster-whisper`) under `+` menu; no silent fallback | Natural conversation + contextual follow-up | None (AI-classified read-only) |
| Telegram (`@CIPHER_Intake_Bot`) | Online (`Sarvam`) | Preserved Quick & Guided modes, `/start`, `/help`, `/language` | None (AI-classified) |
| Gmail (`thecoresapiens@gmail.com`) | Online (`Sarvam`) | Preserved email thread intake | None (AI-classified) |
| WhatsApp (`Workflow 05`) | Deferred | Unchanged | N/A |
