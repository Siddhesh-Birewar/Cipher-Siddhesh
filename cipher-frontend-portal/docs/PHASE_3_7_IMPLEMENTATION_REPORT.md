# CIPHER — Phase 3.7 Implementation Report (`Review and Registration — The Moment of Record`)

## 1. Executive Summary
Phase 3.7 (`3.7A`–`3.7E`) implements the complete frontend-independent **Formal Citizen Review**, **Registration Transaction Coordinator**, **Signature Institutional Seal**, and **Authoritative Receipt Boundary** inside `src/citizen/**`, alongside targeted Phase 3.6 integrity refinements (`PDF` metadata-only fallback, async `File` reference ownership verification, and `returnSurface` contextual restoration). All live backend registration operations remain honestly unavailable under `createUnavailableLiveServices()` with zero synthetic receipts, fake grievance IDs, or simulated delays.

---

## 2. Repository Baseline
- **Active Branch:** `Frontend`
- **Starting Commit:** `1268ef542eb354932d35baad54eb5a302db65995` (`docs(citizen): record Phase 3.6 commit hash`, following `42afa8db0c13b044252f32e19eef3bd251c13bbd` `feat(citizen): implement Phase 3.6 evidence convergence`)
- **Preexisting Working Tree:** Clean
- **Protected Scope Maintained:** Zero edits to `src/landing/**`, `src/assets/landing/**`, `src/App.tsx`, `src/index.css`, `src/components/BrandMark.tsx`, `src/components/ArchitecturalLattice.tsx`, `package.json`, `pnpm-lock.yaml`, deleted officer components, or backend workflows.

---

## 3. Phase 3.7A Implementation — Authoritative Review Architecture
- Created `src/citizen/registration/registrationTypes.ts` and `src/citizen/registration/reviewSnapshot.ts`:
  - `ConfirmedReviewSnapshot` captures an immutable primitive-only clone (`LocalSnapshotId`, `localDraftId`, `reviewRevision`, `createdAt`, narrative, chronological statements, metadata/associations-only evidence records, contact preferences) containing zero `File` handles, `blob:` URLs, or React refs.
  - `buildImmutableReviewSnapshot()` generates snapshots cleanly inside `CitizenDraftContext.setReviewConfirmed(true)`. Material changes (`bumpReviewRevision()`) clear `confirmedSnapshot` and flag `wasConfirmationInvalidated`.
  - `evaluateRegistrationEligibility()` enforces non-empty content, valid confirmation, matching `localDraftId`, matching `reviewRevision`, `capabilities.registration.available`, no in-flight dispatch, and no unresolved `uncertain` attempt.

---

## 4. Phase 3.7B Implementation — Formal Citizen Review Experience
- Refined `src/citizen/contextual/ReviewSurface.tsx` into the 6-section editorial document (`max-w-[680px]` internal measure):
  - **Institutional Header:** `CipherLogoMark` (`26px`), `FORMAL REVIEW`, localized draft status badge + `Official submission unavailable` pill + `Local Draft ID` (Institutional Seal strictly excluded).
  - **01 Narrative:** Inline temporary edit buffer with concurrent-modification conflict detection (`Keep my edits` / `Load latest`) and trimmed comparison preventing no-op revision bumps.
  - **02 Original Statements:** Chronological turns displaying `"Included in summary"` vs `"Additional"`, linked evidence filenames, `"View in conversation"`, `"Append"`, and `"Mark Statements Reviewed"`.
  - **03 Supporting Evidence:** Shared selector associations, `"Local file — not uploaded"` labeling, and clicking any item opens Evidence Studio with `{ selectedAttachmentId, returnSurface: 'review' }`.
  - **04 Contact Preferences:** Optional channels with explicit unverified disclosure.
  - **05 Prerequisites & Disclosures:** Separated **Local prerequisites**, **Backend-dependent prerequisites (unavailable)**, and **Informational notices** (tab memory, local review != submission, non-FIR clarification).
  - **06 Confirmation & Action Footer:** Non-preselected checkbox, invalidation banner, `UNREGISTERED GRIEVANCE DRAFT` `.txt` export with review status & transcript provenance, separated `Discard Draft` (`ConfirmDialog`), and disabled official submission CTA while offline.

---

## 5. Phase 3.7C Implementation — Registration Transaction & Integrity
- Extended `RegistrationState` (`src/citizen/domain/types.ts`), `contracts.ts` (`reconcileSubmission?`), `unavailableServices.ts`, and `transport.ts` (`validateRegistrationReceiptPayload`, rejecting `LOCAL-*` references, invalid dates, and embedded script strings).
- Updated `CitizenDraftContext.submitConfirmedDraft()` with synchronous `registrationInFlightRef` locking, per-snapshot `REG-ATTEMPT-*` + `CORR-*` reuse (`pendingAttemptRef`), `draftGenerationRef` stale-response isolation, `AbortController` unmount/discard cleanup, `'uncertain'` handling (no misleading retry button when network/timeout/malformed occurs; reconciliation unavailable state preserved), and `reconcileRegistrationAttempt()`.

---

## 6. Phase 3.7D Implementation — Signature Institutional Seal
- Exported verbatim `CIPHER_EMBLEM_PATHS` from `src/citizen/brand/CipherEmblem.tsx` and created `src/citizen/registration/InstitutionalSeal.tsx` (~`980ms` 5-stage procedural SVG ring + 6-path emblem + crown diamond choreography, one-shot via `sealConsumed` + `markSealAnimationConsumed`, immediate static state under `useCitizenReducedMotion()`).
- **Activation Status:** Strictly dormant during runtime (`0` genuine backend registration confirmations occurred because backend integration is disconnected). Runtime animation behavior was not triggered or visually verified with synthetic receipts.

---

## 7. Phase 3.7E Implementation — Official Receipt & Case Transition
- Created `src/citizen/registration/RegistrationReceiptSurface.tsx`, reachable exclusively from a validated `confirmed` registration state:
  - Renders `InstitutionalSeal`, `REGISTRATION RECEIPT`, monospaced `officialReferenceId` with genuine `navigator.clipboard.writeText` Copy + honest failure feedback, locale-formatted `registeredAt`, `initialStatus`, `assignedDepartment`, non-FIR & authority disclosures, local copy `.txt` export, `Start a new report`, and `Close`.
- **Receipt Status:** Zero official receipts were received in runtime execution (`unavailableServices.ts`). Case-detail routing (`My grievances`) remains unpopulated until backend contracts establish authenticated retrieval.

---

## 8. Targeted Phase 3.6 Integrity Corrections
- **PDF Preview Isolation Fix (Section 61):** Removed un-sandboxed `<object type="application/pdf">` from `EvidencePreviewPane.tsx` and excluded `pdf` from `createUrl` inside `CitizenDraftContext.tsx`; PDFs cleanly use the metadata-only fallback (`"An inline preview is not available for this file type."`).
- **Async Resource Ownership Guard (Section 62):** Updated `readAttachmentTextPreview` and `computeAttachmentSha256` inside `CitizenDraftContext.tsx` to verify `fileMapRef.current.get(localAttachmentId) === file` in addition to `draftGenerationRef` after every `await`, preventing stale checksums or text slices from attaching after same-draft replacement/removal.
- **Contextual Restoration (Section 64):** Added `returnSurface` tracking in `ContextualSurfaceContext.tsx` and wired `ContextualSurfaceHost.tsx` / `ReviewSurface.tsx` so opening Evidence Studio from Formal Review restores Formal Review cleanly upon close without nesting modals.

---

## 9. Privacy & Security
- Sensitive snapshots, descriptions, attachments, SHA-256 digests, and unresolved attempt contexts remain strictly in tab memory (`0` `localStorage`/`sessionStorage`/cookie/IndexedDB keys).
- All receipt fields undergo strict runtime type & HTML/script validation (`validateRegistrationReceiptPayload`) before transition to `confirmed`.

---

## 10. Localization & Accessibility
- Extended `review` copy inside `src/citizen/i18n/citizenCopy.ts` across `en`, `hi`, and `mr` for all 6 Formal Review sections, conflict prompts, submitting/reconciling/uncertain states, receipt UI, and clipboard disclosures.
- Preserved `>= 44px` minimum target heights on contact/footer controls, native `<button>` semantics, non-color-only `StatusIndicator` states, polite `role="status"` updates, and `motion-reduce` spinner/seal fallbacks.

---

## 11. Changed-File Summary
- **Created:**
  - `src/citizen/registration/registrationTypes.ts` — Snapshot, eligibility & transaction types
  - `src/citizen/registration/reviewSnapshot.ts` — Immutable snapshot builder & eligibility guard
  - `src/citizen/registration/InstitutionalSeal.tsx` — Procedural 6-path emblem seal animation
  - `src/citizen/registration/RegistrationReceiptSurface.tsx` — Validated official receipt view
  - `docs/PHASE_3_7_REGISTRATION_INTEGRATION_MATRIX.md` — 14-item backend contract matrix
  - `docs/PHASE_3_7_IMPLEMENTATION_REPORT.md` — Implementation report
- **Modified:**
  - `src/citizen/brand/CipherEmblem.tsx` — Exported shared `CIPHER_EMBLEM_PATHS`
  - `src/citizen/domain/types.ts` — Extended `RegistrationState` with `reconciling`/`attemptId`/`sealConsumed`
  - `src/citizen/domain/validation.ts` — Refined `UNREGISTERED GRIEVANCE DRAFT` `.txt` export
  - `src/citizen/services/transport.ts`, `contracts.ts`, `live/unavailableServices.ts` — Added `validateRegistrationReceiptPayload` & `reconcileSubmission` boundary
  - `src/citizen/state/CitizenDraftContext.tsx` — Immutable snapshot capture, eligibility enforcement, async `fileMapRef` guard, duplicate/stale/reconciliation coordination
  - `src/citizen/evidence/EvidencePreviewPane.tsx` — Removed inline PDF `<object>` preview
  - `src/citizen/contextual/ContextualSurfaceContext.tsx`, `ContextualSurfaceHost.tsx`, `ReviewSurface.tsx` — Formal 6-section review, `returnSurface` restoration & receipt wiring
  - `src/citizen/i18n/citizenCopy.ts` — Full `en`/`hi`/`mr` Formal Review & Receipt translations
  - `docs/CIPHER_CITIZEN_DESIGN_SYSTEM.md` (PDF fix + Section 15) & `docs/CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md` (`R1`–`R6`)

---

## 12. Build Results
- `npm run typecheck` (`tsc --noEmit`): Exit `0` (`0` errors)
- `npm run build` (`vite build` v8.4.0): Exit `0` (`1.99s`)
  - `dist/assets/CitizenApp-Bajv7dlB.js`: `318.51 kB` (`72.09 kB` gzip)
  - `dist/assets/CitizenApp-j_5wILC5.css`: `7.77 kB` (`1.90 kB` gzip)
  - `dist/assets/index-DzzXcMDO.js`: `544.59 kB` (`162.88 kB` gzip)
  - `dist/assets/CinematicCanvas-2h8WtnMq.js`: `999.63 kB` (`269.93 kB` gzip — isolated)

---

## 13. Backend Integration Blockers
All 14 capabilities documented in `docs/PHASE_3_7_REGISTRATION_INTEGRATION_MATRIX.md` (`R1`–`R6`) remain **UNVERIFIED / BLOCKED** pending authoritative backend endpoints, idempotency semantics, reconciliation lookups, and receipt schemas.

---

## 14. Deferred Verification
Under the implementation-first policy, runtime browser & integration checks remain deferred to Phase 3.12:
- Live Chromium rendering of all 6 Formal Review sections across `en`/`hi`/`mr` and mobile bottom sheet wrapping.
- `Review` -> `Evidence Studio` -> `Review` `returnSurface` restoration & focus checks.
- Live backend registration roundtrips (`submitting`, `'uncertain'` reconciliation, `'error'`, `InstitutionalSeal` choreography, `RegistrationReceiptSurface` clipboard copy).

---

## 15. Implementation Checkpoint
- **Implementation Commit:** `15e56741f9b7d8e5f78d9b972bf215e687e7f7e4` on branch `Frontend` (`feat(citizen): implement Phase 3.7 review and registration`, 20 files changed; no remote push).
- **Documentation Hash Follow-up:** Recorded verbatim in the immediate follow-up commit on `Frontend`.

---

## 16. Readiness Verdict
- **Track A (Frontend-Independent Implementation):** **`IMPLEMENTATION READY`**
- **Track B (Backend-Dependent Integration):** **`READY FOR VERIFIED CONTRACTS / UNAVAILABLE`**
- **Overall Phase 3.7 Verdict:** **`Phase 3.7 — Implementation ready for Phase 3.8` (not production-ready; runtime regression & live backend connectivity remain deferred/unavailable).**
