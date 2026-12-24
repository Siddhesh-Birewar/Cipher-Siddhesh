# CIPHER — Cybercrime Subcategory Grievance Schema Registry & Dynamic Batch Completion Engine

**Schema Version:** `CIPHER-CYBERCRIME-V1.0.0`  
**Primary Domain:** `CYBERCRIME` (exact 14 subcategories from live `public.cipher_category_master`, `v1.0.0`)

## Architecture Overview

Implemented under `app/intake/cybercrime/` as an extension of CIPHER's existing unified intake engine (no second engine, no competing taxonomy, no hardcoded question sentences):

- `app/intake/cybercrime/schema_types.py` — Pydantic v2 contracts (`FieldDefinition`, `ConditionRule`, `TransactionRecord`, `FieldProvenanceEntry`, `FieldConflict`, `SubcategoryBlueprint`, `CompletionReadiness`, `DynamicCompletionLLMOutput`, `NCRPReportingPackage`).
- `app/intake/cybercrime/common_fields.py` — 15 shared foundation fields (reusing authenticated profile rather than re-asking name/email; `NEVER_COLLECT_SECRET_KEYS` blocks OTP/PIN/CVV/password/recovery codes/seed phrases).
- `app/intake/cybercrime/registry.py` — All 14 independently designed `SubcategoryBlueprint` definitions matching the exact 14 database `subcategory_code` values (zero fixed question scripts).
- `app/intake/cybercrime/evaluator.py` — Deterministic conditional-dependency evaluation, financial `TransactionRecord` arithmetic & duplicate UTR detection, provenance merging with conflict detection, 6-dimension `CompletionReadiness`, batch field selection, and honest `NCRPReportingPackage` generation (`NOT_SUBMITTED_MANUAL_CITIZEN_ACTION_REQUIRED`).
- `app/intake/cybercrime/completion_engine.py` — Dynamic LLM-driven batch completion engine reusing existing Sarvam online / Ollama offline routing (`fallback=False`), strict JSON validation, retry on malformed output, unsafe secret-request filtering, and zero chain-of-thought exposure.
- `app/intake/cybercrime/router.py` — Shared canonical API under `/api/v1/intake/cybercrime/` (`GET /schemas`, `GET /schemas/{code}`, `POST /evaluate`, `POST /channel-turn` with idempotency keys, email quote stripping, and Telegram length guard).

## Exact 14 Subcategory Blueprints

1. `ACCOUNT_HACKING_AND_UNAUTHORIZED_ACCOUNT_ACCESS` (15 common + 7 specific = 22 fields; conditional financial & recovery)
2. `CRYPTOCURRENCY_RELATED_CYBERCRIME` (15 common + 7 specific = 22 fields; financial + TxID list)
3. `CYBERBULLYING` (15 common + 7 specific = 22 fields; minor-involved safeguarding check)
4. `CYBERSTALKING` (15 common + 7 specific = 22 fields; sensitive, identity-hiding, device/location tracking conditional)
5. `DATA_BREACHES_AND_UNAUTHORIZED_DISCLOSURE` (15 common + 7 specific = 22 fields)
6. `EMAIL_ACCOUNT_COMPROMISE` (15 common + 7 specific = 22 fields; forwarding-rules conditional, `.eml` headers)
7. `IDENTITY_THEFT` (15 common + 6 specific = 21 fields; document misuse conditional)
8. `ONLINE_BLACKMAIL` (15 common + 7 specific = 22 fields; sensitive, identity-hiding, conditional financial extortion)
9. `ONLINE_THREATS_AND_DIGITAL_HARASSMENT` (15 common + 6 specific = 21 fields; sensitive, caller-ID conditional)
10. `OTHER_SUPPORTED_NON_FINANCIAL_DIGITAL_OFFENCES` (15 common + 5 specific = 20 fields)
11. `PHISHING_AND_MALICIOUS_LINK_ATTACKS` (15 common + 7 specific = 22 fields; email header / APK conditional)
12. `RANSOMWARE_AND_DIGITAL_EXTORTION` (15 common + 7 specific = 22 fields; ransom demand & payment conditional)
13. `SOCIAL_MEDIA_IMPERSONATION` (15 common + 6 specific = 21 fields)
14. `WEBSITE_HACKING_AND_UNAUTHORIZED_ACCESS` (15 common + 7 specific = 22 fields; customer data impact conditional)

## Integration Status

- **Web Citizen Portal:** Integrated via `app/intake/dual_ai.py` (exact 14 canonical `subcategory_code`s injected in LLM prompt), `app/intake/portal_schemas.py` (additive `cybercrime_schema` snapshot on `PortalDraftSessionOut`), and `app/intake/portal_service.py` (`_build_cybercrime_schema_snapshot`).
- **n8n Workflow Backups:** Existing production workflows backed up before changes at `docs/integrations/n8n/workflows/backups/pre_cybercrime_schemas/` (`02_cipher_telegram_intake.json`, `03_cipher_gmail_intake.json`).
- **Live n8n / Telegram / Gmail Execution:** n8n (`127.0.0.1:5678`) is currently stopped and both workflows have `"active": false`; canonical `/api/v1/intake/cybercrime/channel-turn` endpoint is ready for live channel wiring once n8n and OAuth credentials are active.

## Test Verification

- `pytest tests/test_cybercrime_schema_registry.py -q` — **144 passed** (14 independent blueprints, 10 scenario fixtures per subcategory, financial arithmetic & duplicate UTR check, email quote stripping, secret filter, router contracts, and all **126** `14 × 3 × 3` subcategory × channel × language combinations).
