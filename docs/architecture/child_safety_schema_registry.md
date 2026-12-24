# CIPHER Child Safety Subcategory Schema Registry (`CIPHER-CHILD-SAFETY-V1.0.0`)

## Authoritative Scope
Covers all **15 exact `CHILD_SAFETY` subcategories** from `app.policy.master.SUBCATEGORIES_BY_PRIMARY["CHILD_SAFETY"]` (`public.cipher_category_master`, `version='v1.0.0'`). No subcategory was invented, renamed, or replaced with HackFusion or NCRP categories.

| # | Subcategory Code | Display Name | Primary Official Route | NCRP Anonymous Eligible? |
| :-: | :--- | :--- | :--- | :-: |
| 1 | `CHILD_SEXUAL_ABUSE_CONCERNS` | Child sexual abuse concerns | `NCPCR_POCSO_EBOX` | Yes (specified CSAM/RGR/explicit categories only) |
| 2 | `ONLINE_GROOMING` | Online grooming | `NCRP_REPORT_AND_TRACK` | No |
| 3 | `ONLINE_EXPLOITATION` | Online exploitation | `NCRP_ANONYMOUS_ELIGIBLE_SPECIFIED_CATEGORIES` | Yes (specified CSAM/RGR/explicit categories only) |
| 4 | `CHILD_CYBERBULLYING` | Child cyberbullying | `NCRP_OTHER_CYBERCRIMES` | No |
| 5 | `ONLINE_BLACKMAIL_AND_THREATS` | Online blackmail and threats | `NCRP_REPORT_AND_TRACK` | No |
| 6 | `PHYSICAL_ABUSE` | Physical abuse | `SJPU_LOCAL_POLICE_PRIMARY` | No |
| 7 | `SCHOOL_RELATED_ABUSE` | School-related abuse | `SJPU_LOCAL_POLICE_PRIMARY` | No |
| 8 | `BULLYING_AND_INTIMIDATION` | Bullying and intimidation | `CHILD_HELPLINE_1098_ERSS_112` | No |
| 9 | `CORPORAL_PUNISHMENT` | Corporal punishment | `CHILD_HELPLINE_1098_ERSS_112` | No |
| 10 | `CHILD_TRAFFICKING` | Child trafficking | `SJPU_LOCAL_POLICE_PRIMARY` | No |
| 11 | `CHILD_LABOUR_AND_EXPLOITATION` | Child labour and exploitation | `CHILD_HELPLINE_1098_ERSS_112` | No |
| 12 | `NEGLECT_AND_ABANDONMENT` | Neglect and abandonment | `CHILD_HELPLINE_1098_ERSS_112` | No |
| 13 | `MISSING_OR_ENDANGERED_CHILDREN` | Missing or endangered children | `CHILD_HELPLINE_1098_ERSS_112` | No |
| 14 | `UNSAFE_SCHOOL_TRANSPORT` | Unsafe school transport | `CHILD_HELPLINE_1098_ERSS_112` | No |
| 15 | `OTHER_SUPPORTED_CHILD_SAFETY_AND_PROTECTION_CONCERNS` | Other supported child safety and protection concerns | `CHILD_HELPLINE_1098_ERSS_112` | No |

## Key Safety & Legal Boundaries
- **Official Assistance (Mission Vatsalya / MHA)**: Child Helpline **`1098`** (24-hour service integrated with ERSS **`112`**), NCRP `https://www.cybercrime.gov.in/`, and NCPCR POCSO e-Box `https://pocso.ncpcr.gov.in/`. CIPHER **never** promises police dispatch or automatic external submission (`NOT_SUBMITTED_MANUAL_ACTION_REQUIRED`).
- **POCSO Act 2012 (Sec 2, 19, 21, 23, 24–27) & JJ Act 2015 (Sec 74)**: Treated strictly as safeguarding and confidentiality references. **AI never determines criminal liability or establishes a POCSO offence** (`pocso_legal_determination_made_by_ai=False`).
- **CSAM / Prohibited Media Barrier (`classify_child_safety_evidence_barrier`)**: Zero OCR, zero LLM, zero vision model, zero transcription, zero embeddings, zero Case Memory ingestion, zero preview/thumbnail/download/forwarding. Suspected prohibited uploads enter `QUARANTINED_NO_AI_NO_PREVIEW`.
- **Identity Minimization**: Pseudonymous child reference (`CS-REF-*`), reporter identity separated from child identity, never auto-requests child full name, exact DOB, home address, school name, class, photos, or ID documents.
- **Safe Guardian Contact**: `auto_notify_guardian` is always `False`; neutral notification previews (`build_neutral_child_notification_preview`) block `UNSAFE_DO_NOT_CONTACT` and `none_in_person_only`.
- **Case Memory**: Strictly preserves `NO_CORPUS_AVAILABLE` for `CHILD_SAFETY`.
- **Developer Observatory**: `redact_child_safety_for_observatory` strips protected child identities, narratives, suspect identifiers, and raw URLs.

## API Endpoints (`/api/v1/intake/child-safety`)
- `GET /schemas`
- `GET /schemas/{subcategory_code}`
- `POST /evaluate`
- `POST /check-evidence-barrier`
- `POST /safe-notification-preview`
- `GET /emergency-advisory`
