# CIPHER — Online Fraud Subcategory Grievance Schema Registry & Financial Accounting Engine

**Schema Version:** `CIPHER-ONLINE-FRAUD-V1.0.0`  
**Primary Domain:** `ONLINE_FRAUD` (exact 15 subcategories from live `public.cipher_category_master`, `v1.0.0`)

## Architecture (Extends Existing Cybercrime Schema Engine — Zero Duplicate Engines)

- `app/intake/online_fraud/models.py` — `FinancialTransactionRecord`, `FinancialCalculationSummary`, `ScamEventChronologyEntry`, `OnlineFraudReadiness` (7 independent readiness dimensions including NCRP 200-char narrative check).
- `app/intake/online_fraud/common_fields.py` — 14 shared foundation fields + conditional `PAYMENT_METHOD_MODULES` (`UPI`, `IMPS_NEFT_RTGS`, `AEPS`, `CARD`, `E_WALLET`, `INTERNET_MOBILE_BANKING`, `PAYMENT_GATEWAY`) + `ONLINE_FRAUD_FORBIDDEN_SECRETS`.
- `app/intake/online_fraud/registry.py` — All **15 independently designed** `SubcategoryBlueprint`s matching exact live DB `subcategory_code`s (zero hardcoded question scripts).
- `app/intake/online_fraud/financial_engine.py` — Evidence-safe duplicate transaction deduplication (requires matching raw UTR/RRN + direction + amount — never merges distinct similar payments), separated loss accounting (`gross_unauthorized_debits`, `induced_payments`, `attempted_not_completed`, `failed_amounts`, `refunds_total`, `reversals_total`, `documented_recoveries`, `unverified_claimed_recoveries`, `net_reported_loss`), citizen-stated-loss mismatch flagging, raw identifier preservation with separate NCRP format validation, and multilingual 1930/NCRP urgency advisories.
- `app/intake/online_fraud/evaluator.py` — Deterministic evaluator reusing `app/intake/cybercrime/evaluator.py` provenance/condition helpers.
- `app/intake/online_fraud/router.py` — Mounted under `/api/v1/intake/online-fraud/`: `GET /schemas`, `GET /schemas/{subcategory_code}`, `POST /evaluate`, `POST /reconcile-transactions`.

## Exact 15 Online Fraud Subcategories

1. `BUSINESS_EMAIL_COMPROMISE`
2. `CREDIT_CARD_FRAUD`
3. `CRYPTOCURRENCY_INVESTMENT_SCAMS`
4. `DEBIT_CARD_FRAUD`
5. `E_WALLET_FRAUD`
6. `FAKE_JOB_AND_EMPLOYMENT_SCAMS`
7. `FRAUD_CALLS_AND_VISHING`
8. `INTERNET_BANKING_FRAUD`
9. `INVESTMENT_AND_TRADING_SCAMS`
10. `MATRIMONIAL_AND_RELATIONSHIP_BASED_FINANCIAL_SCAMS`
11. `ONLINE_SHOPPING_FRAUD`
12. `OTHER_SUPPORTED_FINANCIAL_DECEPTION`
13. `PHISHING_BASED_FINANCIAL_FRAUD`
14. `SIM_SWAP_RELATED_FINANCIAL_FRAUD`
15. `UPI_FRAUD`

## NCRP Honesty Boundary
- External NCRP reporting readiness is strictly separated from CIPHER grievance registration readiness (including the currently displayed >=200-char narrative check).
- Every package explicitly reports `submission_status: "NOT_SUBMITTED_MANUAL_CITIZEN_ACTION_REQUIRED"` with official portal `https://cybercrime.gov.in/` and helpline `1930 / 112`.
