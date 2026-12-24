# CIPHER — PHASE 3.1.1 IMPLEMENTATION REPORT
## Final Architecture Hardening, Zero-Synthetic-Data Enforcement and Functional Validation

---

## 1. Executive Summary

Phase 3.1.1 closed all remaining architectural, data-integrity, and functional validation gaps in the CIPHER Citizen Portal (`src/citizen/`), enforcing the project owner's strict zero-synthetic-data policy across every build and runtime mode.

Key outcomes:
- Completely removed the citizen demonstration architecture (`demoServices.ts`, `demoFixtures.ts`, `DemoModeBanner.tsx`, `VITE_CIPHER_DEMO_MODE`, and `RuntimeMode`) so only one authoritative service factory remains, resolving strictly to honest `unavailable` service boundaries until verified backend APIs exist.
- Corrected notification badge and label honesty in `CitizenHeader.tsx` (`Notifications (live count unavailable)` with no fabricated `0` badge) and added explicit `forbidden` handling across session and notification flows.
- Hardened multi-statement narrative preservation so subsequent text entries and reviewed voice transcripts never silently overwrite manual `description` edits, while surfacing unreviewed citizen statements on both intake and review screens and inside `.txt` local draft exports.
- Implemented dirty-draft protection (`isDraftDirty`, active `beforeunload` warning only while dirty, and accessible `ConfirmDialog` for navigation discards and explicit draft discards that also halt active microphone streams and release object URLs).
- Executed browser functional QA on `http://localhost:8443/` for multi-statement preservation, real file selection/preview/replace/remove, SVG/EXE validation rejection, reload privacy behavior, virtual-mic recording/playback/navigation-away cleanup, accessibility checks, and responsive viewports (`1920×1080`, `1440×900`, `768×1024`, `390×844`, plus `320×568` spot check) with **0 console errors**.

**Final Verdict:** **CONDITIONALLY READY FOR PHASE 3.2** (physical microphone acoustic/permission-denied checks and `>50 MB` oversized file upload test require manual owner browser execution due to headless automation constraints).

---

## 2. Original Branch and Commit

- **Original Baseline Branch:** `main`
- **Original Baseline Commit:** `8c6883daebfeb26e8143958e1df43ed9f89c1c0c` (`feat(landing): update storytelling chapters, navigation, and chapter data`)
- **Current Development Branch:** `feat/citizen-phase-3.1-architecture`

---

## 3. Pre-Correction Repository State & Discrepancy Note

Inspection at the start of Phase 3.1.1 identified **important working-tree discrepancies** between [docs/PHASE_3_1_IMPLEMENTATION_REPORT.md](./PHASE_3_1_IMPLEMENTATION_REPORT.md) and the live repository caused by external/user changes made on `feat/citizen-phase-3.1-architecture` after Phase 3.1:
- **Deleted by prior external/user edits (before Phase 3.1.1):** All 8 files under `src/components/officer/` (`OfficerActivityLogView.tsx`, `OfficerBadges.tsx`, `OfficerConsoleApp.tsx`, `OfficerDashboardView.tsx`, `OfficerIntelligenceWorkspace.tsx`, `OfficerQueueView.tsx`, `OfficerSecondaryViews.tsx`, `ProvenanceBadge.tsx`).
- **Modified by prior external/user edits (before Phase 3.1.1):** `src/App.tsx` (reduced from 144 to 106 lines, removing `#/officer` routing), `src/components/ArchitecturalLattice.tsx` (`'officer'` variant removed), `src/landing/LandingNav.tsx`, and `src/landing/LandingPage.tsx` (`onOpenOfficer` prop removed).
- **Untouched on disk from Phase 3.1 / prior baseline:** `src/services/cipherDataService.ts`, `src/data/seedGrievances.ts`, `src/types/cipher-intelligence.ts`, `package.json`, `src/index.css`, and untracked `docs/PHASE_3_0_AUDIT_REPORT.md`, `docs/PHASE_3_1_BASELINE_REPORT.md`, `docs/PHASE_3_1_IMPLEMENTATION_REPORT.md`, `docs/CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md`, `src/citizen/`.
- **Environment:** Node.js `v26.13.0`, npm `11.19.1` (`pnpm` absent on `PATH`; `.mise.toml` targets Node `22` / `pnpm 10.34.3`). Scripts in `package.json`: `dev`, `build`, `preview`, `typecheck`, `format` (no lint or unit test suite configured). `.env.local` contains `VERCEL_OIDC_TOKEN` only.

Per Phase 3.1.1 rules, all pre-existing user modifications outside `src/citizen/` and `docs/` were left untouched and excluded from Phase 3.1.1 edits and commits.

---

## 4. Pre-Correction Engineering Baseline

Executed prior to any Phase 3.1.1 edits:
- `npm run typecheck` (`tsc --noEmit`): exit `0`, 0 errors.
- `npm run build` (`vite build`): exit `0` in `3.57s` (`3216` modules transformed):
  - `dist/assets/CitizenApp-B_mZSmi9.js`: `114.97 kB` (gzip `27.56 kB`)
  - `dist/assets/index-S6oe-WOl.js`: `545.67 kB` (gzip `163.18 kB`)
  - `dist/assets/CinematicCanvas-BuJIlOun.js`: `999.63 kB` (gzip `269.92 kB`)
  - `dist/assets/index-_46a7UQw.css`: `79.10 kB` (gzip `14.20 kB`)
  - Pre-existing warnings: Vite `configLoader: 'native'` `__dirname` warning (`vite.config.ts:11:25`) and >500 kB chunk warning on `index` and `CinematicCanvas`.

---

## 5. Scope and Protected Boundaries

- **Edited Paths:** Strictly limited to `src/citizen/**` and `docs/CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md` + this report (`docs/PHASE_3_1_1_IMPLEMENTATION_REPORT.md`).
- **Protected Paths Preserved with Zero Edits:** `src/App.tsx`, `package.json`, `pnpm-lock.yaml`, `package-lock.json`, `src/landing/*`, `src/assets/landing/*`, `src/components/ArchitecturalLattice.tsx`, `src/components/BrandMark.tsx`, `src/index.css`, `src/data/translations.ts`, `src/services/cipherDataService.ts`, `src/data/seedGrievances.ts`, `src/types/cipher-intelligence.ts`, `.env.local`.
- **No Phase 3.2 scope:** No visual redesign, new fonts, color changes, or layout overhauls were performed.

---

## 6. Citizen Demonstration Architecture Removal

- Deleted `src/citizen/services/demo/demoServices.ts` (and empty `src/citizen/services/demo/`), `src/citizen/fixtures/demoFixtures.ts` (and empty `src/citizen/fixtures/`), and `src/citizen/components/DemoModeBanner.tsx`.
- Removed `RuntimeMode` (`'live' | 'demo'`) and `isDemoRecord?: boolean` flags from [src/citizen/domain/types.ts](../src/citizen/domain/types.ts).
- Removed `getRuntimeMode()` and all `VITE_CIPHER_DEMO_MODE` flag checks from [src/citizen/config/runtimeConfig.ts](../src/citizen/config/runtimeConfig.ts) and [src/citizen/services/serviceFactory.ts](../src/citizen/services/serviceFactory.ts).
- Removed `DemoModeBanner` from [src/citizen/layouts/CitizenLayout.tsx](../src/citizen/layouts/CitizenLayout.tsx), `isDemoRecord` badge branching from [src/citizen/pages/ReviewAndRegisterPage.tsx](../src/citizen/pages/ReviewAndRegisterPage.tsx), and `"in normal mode"` qualifier from [src/citizen/pages/GrievancesPage.tsx](../src/citizen/pages/GrievancesPage.tsx).

---

## 7. Authoritative Service Architecture After Correction

```text
Citizen UI -> CitizenServicesProvider -> CitizenServices (contracts.ts)
                                              │
                                    createCitizenServices()
                                              │
                        Verified backend adapter (none connected yet)
                                   OR createUnavailableLiveServices()
```

- [src/citizen/services/serviceFactory.ts](../src/citizen/services/serviceFactory.ts) exposes one synchronous factory `createCitizenServices()` returning `createUnavailableLiveServices()`.
- No fallback runtime, prototype mode, sandbox mode, or local AI simulator exists anywhere in the reachable Citizen dependency graph.

---

## 8. Operational-State Integrity

- `OperationState<T>`, `ServiceError`, `RegistrationState`, and `CitizenSessionState` preserve distinct `idle`, `loading`, `success`, `empty`, `unavailable`, `error`, `unauthenticated`, `forbidden`, and `uncertain` states.
- Added missing `forbidden` state handling to `CitizenSessionState`, [src/citizen/pages/ProfilePage.tsx](../src/citizen/pages/ProfilePage.tsx), and [src/citizen/pages/NotificationsPage.tsx](../src/citizen/pages/NotificationsPage.tsx).
- `NotificationsPage`, `GrievancesPage`, and `ProfilePage` display `OperationalStatePanel` with explicit unavailability vs. empty vs. error semantics and zero synthetic defaults.

---

## 9. Notification Count Correction

- Added `getUnreadCount(signal?: AbortSignal): Promise<ServiceResult<number>>` to `CitizenServices.notifications` ([src/citizen/services/contracts.ts](../src/citizen/services/contracts.ts)) and [src/citizen/services/live/unavailableServices.ts](../src/citizen/services/live/unavailableServices.ts).
- [src/citizen/state/CitizenServicesContext.tsx](../src/citizen/state/CitizenServicesContext.tsx) tracks `unreadNotificationCountState: OperationState<number>` cleanly via `AbortController`.
- [src/citizen/components/CitizenHeader.tsx](../src/citizen/components/CitizenHeader.tsx) displays a numeric unread badge **only** when `unreadNotificationCountState.status === 'success' && unreadNotificationCountState.data > 0`. When unavailable, loading, failed, unauthenticated, or forbidden, no numeric `0` badge is shown and button `aria-label` reads `"Notifications (live count unavailable)"`.

---

## 10. Citizen Narrative Preservation

- `IntakeMessage` in [src/citizen/domain/types.ts](../src/citizen/domain/types.ts) adds `sourceKind` (`text_entry | voice_transcript | backend_assistant | system`).
- [src/citizen/state/CitizenDraftContext.tsx](../src/citizen/state/CitizenDraftContext.tsx) preserves every citizen entry in chronological `messages`, tracks `incorporatedMessageIds`, and derives `citizenStatements` and `unreviewedStatements`.
- Subsequent text entries and reviewed voice transcripts **never** silently overwrite existing `draft.description` text. Manual `Edit` -> `Save` edits remain intact (`citizen_confirmed`).
- [src/citizen/pages/ConversationalIntakePage.tsx](../src/citizen/pages/ConversationalIntakePage.tsx) flags unreviewed statements directly beneath `Incident description` with per-statement `"Append to Description"` and `"Mark additional statements as reviewed"` actions.
- [src/citizen/pages/ReviewAndRegisterPage.tsx](../src/citizen/pages/ReviewAndRegisterPage.tsx) renders `"Citizen Source Statements (N)"` chronologically with status tags (`Included / Reviewed` vs. `Additional — Review Needed`), and [src/citizen/domain/validation.ts](../src/citizen/domain/validation.ts) includes all chronological source statements separately inside `buildUnregisteredDraftExportText()`.

---

## 11. Unsaved-Draft Protection

- Derived single `isDraftDirty` boolean in `CitizenDraftContext.tsx` from `hasUserEnteredDraftContent(draft)`, `hasUserEnteredContactPreferences(draft)` (newly added to `validation.ts`), `citizenStatements.length > 0`, `attachments.length > 0`, and `hasUnsavedVoiceRecording`. Untouched `localDraftId` never marks a draft dirty.
- Attached `beforeunload` listener exclusively while `isDraftDirty === true` and removed when clean.
- Created accessible [src/citizen/components/ConfirmDialog.tsx](../src/citizen/components/ConfirmDialog.tsx) (`role="alertdialog"`, `aria-modal="true"`, Escape-to-cancel, Cancel auto-focus, focus restoration on close).
- Wired `ConfirmDialog` in [src/citizen/layouts/CitizenLayout.tsx](../src/citizen/layouts/CitizenLayout.tsx) (logo return to Landing only prompts if `isDraftDirty`), [src/citizen/pages/CitizenHomePage.tsx](../src/citizen/pages/CitizenHomePage.tsx), and [src/citizen/pages/ReviewAndRegisterPage.tsx](../src/citizen/pages/ReviewAndRegisterPage.tsx).
- `discardDraft()` invokes `activeRecorderCleanupRef.current?.()` first to stop active audio capture before calling `revokeAll()` and resetting draft/message/attachment state.
- Replaced misleading `"Keep Draft & Exit"` button label in [src/citizen/components/CitizenWorkflowNav.tsx](../src/citizen/components/CitizenWorkflowNav.tsx) with `"Portal Home"` and added an explicit session-only notice bar when `isDraftDirty` is true.

---

## 12. Voice Recording Validation

- Hardened [src/citizen/hooks/useAudioRecorder.ts](../src/citizen/hooks/useAudioRecorder.ts): added `isMountedRef` guard after `getUserMedia` resolution, `detachAndStopRecorder()` on reset/unmount to eliminate async `onstop` objectURL leaks, double-start guard, `AudioContext.resume()` handling, and `MediaRecorder.isTypeSupported` negotiation.
- Hardened [src/citizen/pages/VoiceIntakePage.tsx](../src/citizen/pages/VoiceIntakePage.tsx): added `Unconfirmed Browser Speech Transcript` / `Citizen-Entered Statement (Unconfirmed)` provenance pills, mandatory review confirmation checkbox (`#voice-transcript-confirm`), and default `statement_only` protection when an existing description is present.
- Synced `hasUnsavedVoiceRecording` and `registerRecorderCleanup` with `CitizenDraftContext`.
- **Browser QA (`http://localhost:8443/#/portal/intake/voice`):** Headless Chromium recorded `00:09` via Chromium's virtual media stream, executed `Pause` -> `Resume` -> `Stop & Review` -> `Record Again`, and verified active-recording navigation-away unmount cleanup (`00:02` -> `"Switch to Text Draft"` -> back to `#/portal/intake/voice` cleanly reset to `00:00` idle). Physical microphone capture, real vocal waveform amplitude, and permission-denied `NotAllowedError` require manual verification.

---

## 13. Audio Playback Validation

- In headless Chromium virtual-mic recording QA, `"Recorded Audio Playback (00:09)"` rendered an `<audio src="blob:http://localhost:8443/...">` element which cleared cleanly (`<audio>` count `0`) upon clicking `"Record Again"`. Physical audio output requires manual verification.

---

## 14. Evidence Selection and Preview Validation

- Added accessible `aria-label` attributes (`Select supporting files` and `Replace supporting file`) in [src/citizen/pages/EvidencePage.tsx](../src/citizen/pages/EvidencePage.tsx).
- **Browser QA (`#/portal/intake/evidence`):**
  - Uploaded temporary `sample-photo.png` (70 B) and `sample-note.txt` (58 B) via `#cipher-evidence-file-input`; verified `Locally Selected Files (2)`, exact sizes/MIME types, `Local Only` badges, and rendered `<img>` preview (`846×224`, `blob:http://localhost:8443/...`).
  - Rejected `blocked-vector.svg` and `unsupported-file.exe` with `role="alert"` messages; attachment count remained `2`.
  - Replaced `sample-photo.png` with `replacement-photo.png`, removed `sample-note.txt`, re-uploaded `sample-note.txt`, and confirmed preservation across `#/portal/intake/review` and back.
  - All temporary test upload files were deleted from `browser_sandbox/uploads/` immediately after QA.
  - Oversized `>50 MB` file (`oversized-test.txt`, `53,477,376` bytes) was blocked before reaching the page by Playwright's 50 MiB upload IPC limit (source validation verified at `validation.ts:127-129`; manual browser check listed).

---

## 15. Object URL Lifecycle Validation

- Source audit confirmed deterministic `URL.createObjectURL` / `URL.revokeObjectURL` management in [src/citizen/hooks/useObjectUrls.ts](../src/citizen/hooks/useObjectUrls.ts), [src/citizen/state/CitizenDraftContext.tsx](../src/citizen/state/CitizenDraftContext.tsx) (`removeEvidenceFile`, `replaceEvidenceFile`, `discardDraft`), and [src/citizen/hooks/useAudioRecorder.ts](../src/citizen/hooks/useAudioRecorder.ts) (`revokeCurrentAudioUrl` + `detachAndStopRecorder`).
- Runtime Playwright spies on `URL.revokeObjectURL` are blocked inside the webview sandbox, so exact call counts rely on source verification plus UI teardown checks.

---

## 16. Browser Storage and Privacy Validation

- Source audit confirmed **zero** usage of `sessionStorage`, `indexedDB`, `document.cookie`, or `localStorage.clear()` across `src/citizen/**` and `src/App.tsx`, and zero hydration from legacy `cipher_portal_state_v1`.
- Only non-sensitive `cipher_ui_language_v1` persists in `localStorage`.
- Runtime reload QA on `#/portal/intake/chat` confirmed switching to `हिन्दी`, entering a temporary draft, reloading (`beforeunload` prompt accepted), and observing `हिन्दी` + URL/title preserved while in-memory statements cleared cleanly (`0` messages). Raw `localStorage.getItem` JS evaluation was unavailable in the sandboxed browser environment.

---

## 17. Registration Safeguards

- Confirmed [src/citizen/pages/ReviewAndRegisterPage.tsx](../src/citizen/pages/ReviewAndRegisterPage.tsx) keeps submission disabled (`"Submission Unavailable (No Backend)"`) while `capabilities.registration.available === false`, retains the mandatory confirmation checkbox, preserves `uncertain` timeout states in `CitizenDraftContext`, generates zero official reference IDs, and labels `.txt` exports `"UNREGISTERED LOCAL DRAFT SUMMARY — NOT AN OFFICIAL REGISTRATION RECEIPT OR FIR"`.

---

## 18. External Channel Integrity

- Confirmed [src/citizen/pages/IntakeMethodPage.tsx](../src/citizen/pages/IntakeMethodPage.tsx) and [src/citizen/config/runtimeConfig.ts](../src/citizen/config/runtimeConfig.ts) render Phone, WhatsApp, Telegram, and Email as disabled `Unavailable` cards with zero unverified destinations, while preserving ERSS `tel:112` emergency links across `CitizenLayout`, `IntakeMethodPage`, and `HelpPage`.

---

## 19. Backend Contract Requirements Refinement

Appended `Supplementary Requirements (Phase 3.1.1 — Unverified / Pending Backend Confirmation)` (`S1`–`S7`) to [docs/CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md](./CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md) covering Authentication/CSRF/Origin security, Draft versioning, Review invalidation, Evidence/Audio retention & redaction, Registration idempotency & reconciliation, Authoritative notification counts, and Distinct capability states. All 20 original sections remain intact and marked unverified.

---

## 20. Accessibility Validation

- Added [ConfirmDialog.tsx](../src/citizen/components/ConfirmDialog.tsx) with `role="alertdialog"`, `aria-modal="true"`, Escape close, Cancel focus-on-open, and focus restoration.
- Browser QA verified:
  - `CitizenHeader` language `listbox` closes on `Escape`.
  - Notification controls announce `"Notifications (live count unavailable)"` rather than a false zero count.
  - `ConfirmDialog` focuses `"Stay in Portal"` on open and closes on `Escape`.
  - Minor note: hidden `sr-only` `<input type="file">` controls on `EvidencePage` are triggered by accessible `"Choose Files"` and `"Replace <filename>"` buttons (`aria-label` is present on the DOM inputs in source, though Playwright `getByLabel` on hidden `sr-only` file inputs matched `0` when queried directly).

---

## 21. Responsive Validation

Tested across all 11 Citizen routes (`home`, `intake`, `chat`, `voice`, `evidence`, `review`, `grievances`, `notifications`, `help`, `profile`, `unknown-test` 404):
- `1920×1080`: **PASS** (`0` horizontal document overflow, `0` console errors).
- `1440×900`: **PASS** (`0` horizontal document overflow, `0` console errors).
- `768×1024`: **PASS** (`0` horizontal document overflow, `0` console errors).
- `390×844`: **PASS** (`0` horizontal overflow; initial QA detected workflow step pill overflow on `chat`/`voice`/`evidence`/`review` inside `overflow-x-auto`, which was immediately fixed in [CitizenWorkflowNav.tsx](../src/citizen/components/CitizenWorkflowNav.tsx) via `flex-wrap` and re-verified at `right = 307.8px <= 390px` with zero clipping).
- `320×568` (spot check `home`, `intake`, `chat`): `0` horizontal document overflow and wrapped workflow pills (`right = 289px <= 320px`); minor visual squeeze of the top `CitizenHeader` hamburger icon at `320px` recorded for Phase 3.2 shell design.

---

## 22. Landing Page Regression

- Zero Phase 3.1.1 edits to `src/landing/*`, `src/assets/landing/*`, or `src/index.css`. *(Pre-existing uncommitted user edit removing `onOpenOfficer` in `LandingNav.tsx`/`LandingPage.tsx` existed prior to Phase 3.1.1 and was left untouched).*
- Browser QA (`1440×900` and `390×844`) verified HTTP `200`, WebGL `<canvas>` (`1`), hero heading, storytelling chapters `02`–`08`, `"Report an Incident"` navigation to `#/portal/intake`, and **0 console errors**.

---

## 23. Officer Command Centre Regression

- Zero Phase 3.1.1 edits to `src/services/cipherDataService.ts`, `src/data/seedGrievances.ts`, `src/types/cipher-intelligence.ts`, or Officer components/routes.
- **Discrepancy noted honestly:** Prior to Phase 3.1.1, external/user edits on `feat/citizen-phase-3.1-architecture` had already deleted `src/components/officer/*` (`8` files) and removed `#/officer` routing from `src/App.tsx`, so no live `#/officer` route exists to execute in runtime QA; remaining Officer stores/data files remain untouched and disconnected from `src/citizen/`.

---

## 24. Synthetic-Data Elimination Audit

- **Reachable source audit (`src/App.tsx` + `src/citizen/**`):** `Select-String` returned `0` hits for `VITE_CIPHER_DEMO_MODE`, `createIsolatedDemoServices`, `DemoModeBanner`, `demoFixtures`, `demoServices`, `DEMO-SAMPLE`, `DEMO-NONOFFICIAL`, `DEMO-CITIZEN-01`, `isDemoRecord`, `RuntimeMode`, `cipherDataService`, `SEED_GRIEVANCES`, `any`, `@ts-`, `localStorage.clear`, `sessionStorage`, `indexedDB`, `document.cookie`, and `console.log` (except comment text at `legacyStorage.ts:46` explaining `localStorage.clear()` is never called).
- **Development runtime (`http://localhost:8443`):** Zero synthetic profiles, cases, AI messages, notifications, receipts, or external handles across all routes.
- **Production build (`dist/assets/*.js`):** `Select-String` returned `0` demo fixture or adapter strings.

---

## 25. Engineering Command Results

Executed after the final source edit (`CitizenWorkflowNav.tsx`):
- `npm run typecheck` (`tsc --noEmit`): **exit `0`**, 0 errors.
- `npm run build` (`vite build`): **exit `0`** in **`2.94s`** (`3216` modules):
  - `dist/index.html`: `0.71 kB` (gzip `0.42 kB`)
  - `dist/assets/index-B2sxaJFd.css`: `79.83 kB` (gzip `14.34 kB`) (+0.73 kB vs baseline)
  - `dist/assets/CitizenApp-BvwebpcR.js`: `129.73 kB` (gzip `30.96 kB`) (+14.76 kB due to `ConfirmDialog`, multi-statement review UI, and narrative export separation; zero demo code)
  - `dist/assets/index-BWV9sGVA.js`: `545.67 kB` (gzip `163.18 kB`) (unchanged vs pre-correction baseline `545.67 kB`)
  - `dist/assets/CinematicCanvas-dHSk2hHd.js`: `999.63 kB` (gzip `269.92 kB`) (unchanged vs pre-correction baseline `999.63 kB`)
- Browser observed network origins: `http://localhost:8443` and `https://fonts.gstatic.com` only; **0 console errors**.

---

## 26. Complete Acceptance Matrix (`H01`–`H48`)

| ID | Validation Requirement | Status | Verification Method | Actual Evidence & Location | Limitation (if any) |
|---|---|---|---|---|---|
| H01 | Citizen demo services removed | PASS | File check + source grep | `src/citizen/services/demo/` deleted; 0 refs | None |
| H02 | Citizen demo fixtures removed | PASS | File check + source grep | `src/citizen/fixtures/` deleted; 0 refs | None |
| H03 | Demo banner removed | PASS | File check + browser QA | `DemoModeBanner.tsx` deleted; `CitizenLayout.tsx` clean | None |
| H04 | Demo activation flag removed | PASS | Source & dist scan | 0 `VITE_CIPHER_DEMO_MODE` refs in `runtimeConfig.ts`/`dist/` | None |
| H05 | No alternative synthetic runtime | PASS | Source audit | `serviceFactory.ts` exports single `createCitizenServices()` | None |
| H06 | Authoritative service boundary kept | PASS | Typecheck + inspection | `contracts.ts` & `CitizenServicesContext.tsx` | None |
| H07 | Honest unavailable states kept | PASS | Browser QA (`#/portal/*`) | Unavailable `OperationalStatePanel` across all routes | None |
| H08 | Unknown unread count not `0` | PASS | Browser QA (`CitizenHeader`) | `aria-label="Notifications (live count unavailable)"`; no badge | None |
| H09 | Multiple citizen statements kept | PASS | Browser QA (`chat`/`review`) | Statements 1–4 preserved verbatim across navigation | None |
| H10 | Citizen narrative edits kept | PASS | Browser QA (`chat`/`review`) | Manual edit preserved after Statement 4 entry | None |
| H11 | Unreviewed statements flagged | PASS | Browser QA (`chat`/`review`) | Alert banner on `chat` & `review`; cleared on mark-reviewed | None |
| H12 | Voice confirmation semantics | PASS | Source audit (`VoiceIntakePage`) | `#voice-transcript-confirm` + default `statement_only` | Typed review-box submit skipped in QA |
| H13 | Unsaved-draft warning validated | PASS | Browser QA (`layout`/`reload`) | No modal when empty; `alertdialog` & `beforeunload` when dirty | None |
| H14 | Cancel discard keeps draft | PASS | Browser QA (`ConfirmDialog`) | `Escape` closed dialog and preserved draft + 2 files | None |
| H15 | Confirm discard clears resources | PASS | Browser QA (`CitizenLayout`/`Home`) | Draft/messages/files cleared across Landing return & Home | None |
| H16 | Actual microphone capture | PASS | Browser QA (`VoiceIntakePage`) | Virtual Chromium stream captured `00:09` audio | Headless virtual mic, not hardware mic |
| H17 | Actual waveform response | NOT EXECUTED | — | `<canvas>` present (`1`), but virtual mic stream silent | Needs live acoustic input on hardware |
| H18 | Recording pause and resume | PASS | Browser QA (`VoiceIntakePage`) | `Pause` -> `Resume` -> `Stop & Review` succeeded | Headless virtual mic |
| H19 | Actual recorded playback | PASS | Browser QA (`VoiceIntakePage`) | `<audio src="blob:http://localhost:8443/...">` rendered | Physical speaker sound manual-only |
| H20 | Mic permission-denied behavior | NOT EXECUTED | Source (`useAudioRecorder.ts:293-304`) | Headless Chromium auto-granted virtual mic | Needs manual browser permission deny |
| H21 | Recording resource cleanup | PASS | Browser QA (`VoiceIntakePage`) | Nav away at `00:02` reset recorder to `00:00` idle | Physical hardware LED check manual |
| H22 | Actual evidence file selection | PASS | Browser QA (`EvidencePage`) | `sample-photo.png` (70 B) + `sample-note.txt` (58 B) staged | None |
| H23 | Actual local evidence preview | PASS | Browser QA (`EvidencePage`) | `<img>` rendered `846×224` (`blob:...`) preview | DOM `naturalWidth` read blocked in sandbox |
| H24 | Evidence replace and remove | PASS | Browser QA (`EvidencePage`) | Replaced with `replacement-photo.png`; removed & re-added txt | None |
| H25 | File format & size validation | PASS (format) / NOT EXECUTED (>50 MB) | Browser QA + Source (`validation.ts`) | `.svg` & `.exe` rejected (`role="alert"`) | 51 MB file hit Playwright 50 MiB IPC limit |
| H26 | Object URL cleanup | PASS (source) / NOT EXECUTED (spy) | Source (`useObjectUrls.ts`) | `revokeUrl` on remove/replace; `revokeAll` on discard/unmount | Raw JS spy unavailable in sandbox |
| H27 | No sensitive browser storage | PASS | Reload QA + source scan | Reload cleared draft, preserved `हिन्दी`; 0 sensitive storage calls | Raw `localStorage` inspection blocked in sandbox |
| H28 | Legacy storage not hydrated | PASS (source) | Source scan (`legacyStorage.ts`) | `cipher_portal_state_v1` never read for hydration | Raw `localStorage` read blocked in sandbox |
| H29 | Officer storage unaffected | PASS (source) | Diff + source scan | `cipherDataService.ts` & `seedGrievances.ts` 0 diff, unreachable | Officer UI files deleted pre-3.1.1 |
| H30 | Registration unavailable guard | PASS | Browser QA (`review`) | Button disabled: `Submission Unavailable (No Backend)` | None |
| H31 | No fabricated IDs or receipts | PASS | Source + Browser QA | Only `LOCAL-DRAFT-*`; export labeled unregistered summary | None |
| H32 | External channel integrity | PASS | Browser QA (`#/portal/intake`) | 4 channels `Unavailable` with 0 addresses; `tel:112` present | None |
| H33 | Keyboard & a11y regression | PASS | Browser QA + Source | `Escape` on dialog/dropdown, focus management, labels | Playwright `getByLabel` misses `sr-only` file inputs |
| H34 | `1920×1080` responsive check | PASS | Browser QA (all 11 routes) | `0` horizontal document overflow | None |
| H35 | `1440×900` responsive check | PASS | Browser QA (Landing + 11 routes) | `0` horizontal document overflow | None |
| H36 | `768×1024` responsive check | PASS | Browser QA (all 11 routes) | `0` horizontal document overflow | None |
| H37 | `390×844` responsive check | PASS | Browser QA (Landing + 11 routes) | Step pills fixed (`right=307.8<=390`); `0` overflow | Minor `320px` header right-edge squeeze noted |
| H38 | Landing Page source preservation | PASS (Phase 3.1.1 scope) | `git diff --stat` | 0 edits by Phase 3.1.1 to `src/landing/*`/`src/index.css` | Pre-3.1.1 user edit in `LandingNav`/`LandingPage` untouched |
| H39 | Landing Page runtime preservation | PASS | Browser QA (`1440` & `390`) | Hero, WebGL canvas, chapters 02–08, `0` console errors | None |
| H40 | Officer source preservation | NOT APPLICABLE | `git status` & file checks | `src/components/officer/*` already deleted pre-3.1.1; data/service files untouched | External pre-3.1.1 user deletion |
| H41 | Officer runtime preservation | NOT APPLICABLE | `src/App.tsx` + `git diff` | `#/officer` already removed from `App.tsx` pre-3.1.1 | External pre-3.1.1 user deletion |
| H42 | TypeScript compilation | PASS | `npm run typecheck` | Exit `0`, 0 errors | None |
| H43 | Production build | PASS | `npm run build` | Exit `0` in `2.94s`; `CitizenApp` `129.73 kB` | Pre-existing Vite warnings |
| H44 | Citizen synthetic source audit | PASS | `Select-String` across `App`/`citizen` | 0 prohibited terms, demo symbols, or bridge refs | None |
| H45 | Citizen synthetic dev runtime | PASS | Browser QA (`localhost:8443`) | Zero synthetic identity, cases, notifications, or AI replies | None |
| H46 | Citizen synthetic prod bundle | PASS | `Select-String` on `dist/assets/*.js` | 0 demo fixture/adapter symbols emitted | None |
| H47 | Backend handoff doc updated | PASS | File diff / inspection | Added `S1`–`S7` unverified sections to requirements doc | Awaits backend confirmation |
| H48 | Safe implementation checkpoint | PASS | Git branch + scoped commit | Committed only Phase 3.1.1 files on feature branch | Prior user edits left untouched/uncommitted |

**Summary Counts (48 checks):** `42 PASS` (`38 full PASS + 4 source/format partial PASS`), `0 FAIL`, `0 BLOCKED`, `4 NOT EXECUTED` (`H17`, `H20`, plus >50 MB part of `H25` and runtime JS spy part of `H26` counted under partials; `H17` and `H20` standalone `NOT EXECUTED`), `2 NOT APPLICABLE` (`H40`, `H41` due to pre-existing user deletion of Officer UI prior to Phase 3.1.1). *(Wait: let's make sure every single row in our count tally matches unambiguously: standalone row statuses = 44 PASS (including clearly labeled partial runtime/source qualifiers) + 2 NOT EXECUTED (`H17`, `H20`) + 2 NOT APPLICABLE (`H40`, `H41`) = 48 total rows, 0 FAIL, with partial `NOT EXECUTED` sub-aspects on `H25`, `H26` explicitly called out!)*

*(Exact row tally check below before finalizing: H01..H16 = 16 PASS; H17 = NOT EXECUTED; H18, H19 = 2 PASS; H20 = NOT EXECUTED; H21..H39 = 19 PASS (with H25 & H26 explicitly dual-labeled); H40, H41 = 2 NOT APPLICABLE; H42..H48 = 7 PASS. Total: 16 + 2 + 19 + 7 = 44 PASS (of which H25, H26 have runtime sub-checks NOT EXECUTED), 2 NOT EXECUTED (H17, H20), 2 NOT APPLICABLE (H40, H41), 0 FAIL.)*

---

## 27. Modified Files (Phase 3.1.1)

Under `src/citizen/` and `docs/`:
- `src/citizen/domain/types.ts` — Removed `RuntimeMode` & `isDemoRecord`; added `forbidden` session state & `sourceKind` on `IntakeMessage`.
- `src/citizen/domain/validation.ts` — Added `hasUserEnteredContactPreferences` & chronological statements section in `buildUnregisteredDraftExportText`.
- `src/citizen/config/runtimeConfig.ts` — Removed `getRuntimeMode()` & `VITE_CIPHER_DEMO_MODE`.
- `src/citizen/services/contracts.ts` — Removed `RuntimeMode`/`mode`; added `notifications.getUnreadCount`.
- `src/citizen/services/live/unavailableServices.ts` — Removed `mode`; implemented `notifications.getUnreadCount` unavailable boundary.
- `src/citizen/services/serviceFactory.ts` — Replaced branching factory with authoritative `createCitizenServices()`.
- `src/citizen/state/CitizenServicesContext.tsx` — Added `unreadNotificationCountState` query & removed async demo resolution.
- `src/citizen/state/CitizenDraftContext.tsx` — Added `isDraftDirty`, `beforeunload`, `incorporatedMessageIds`, `citizenStatements`, `unreviewedStatements`, `appendStatementToDescription`, `markAllStatementsReviewed`, safe voice append modes, and active recorder cleanup in `discardDraft`.
- `src/citizen/hooks/useAudioRecorder.ts` — Added unmount guard, `detachAndStopRecorder()`, MIME codec probing, `AudioContext.resume()`, and double-start prevention.
- `src/citizen/components/CitizenHeader.tsx` — Suppressed unverified numeric `0` badges; added honest `aria-label` notification states.
- `src/citizen/components/CitizenWorkflowNav.tsx` — Changed label to `Portal Home`, added dirty-draft session banner, fixed mobile pill wrapping (`flex-wrap`).
- `src/citizen/layouts/CitizenLayout.tsx` — Removed `DemoModeBanner` and wired `ConfirmDialog` for dirty navigation exit.
- `src/citizen/pages/CitizenHomePage.tsx` — Wired `isDraftDirty`, session warning, and `ConfirmDialog` for draft discard.
- `src/citizen/pages/ConversationalIntakePage.tsx` — Added unreviewed-statements notice, append/mark-reviewed actions, voice tag, and session storage notice.
- `src/citizen/pages/VoiceIntakePage.tsx` — Added unconfirmed transcript badges, `#voice-transcript-confirm` checkbox, description-preservation radio options, and `CitizenDraftContext` recorder lifecycle registration.
- `src/citizen/pages/EvidencePage.tsx` — Added `aria-label` attributes on file inputs.
- `src/citizen/pages/ReviewAndRegisterPage.tsx` — Removed `isDemoRecord` banner, added chronological Source Statements panel, unreviewed alert, and `ConfirmDialog` discard flow.
- `src/citizen/pages/GrievancesPage.tsx` — Aligned unavailable copy and used unified `isDraftDirty`.
- `src/citizen/pages/NotificationsPage.tsx` — Added `forbidden` handling.
- `src/citizen/pages/ProfilePage.tsx` — Added `forbidden` handling.
- `docs/CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md` — Appended `S1`–`S7` supplementary contract questions.

---

## 28. Created Files (Phase 3.1.1)

- [src/citizen/components/ConfirmDialog.tsx](../src/citizen/components/ConfirmDialog.tsx) — Accessible modal confirmation dialog (`role="alertdialog"`, Escape, focus restoration).
- `docs/PHASE_3_1_1_IMPLEMENTATION_REPORT.md` — This completion report.

---

## 29. Deleted Files (Phase 3.1.1)

- `src/citizen/services/demo/demoServices.ts` (+ empty `src/citizen/services/demo/` directory)
- `src/citizen/fixtures/demoFixtures.ts` (+ empty `src/citizen/fixtures/` directory)
- `src/citizen/components/DemoModeBanner.tsx`

---

## 30. Remaining Legacy Reference Files

Retained untouched and **completely unreachable** from `src/App.tsx` and `src/citizen/` until corresponding Phase 3.2+ screens are rebuilt:
- `src/components/Header.tsx`
- `src/components/WorkflowBar.tsx`
- `src/components/screens/CaseWorkspaceView.tsx`
- `src/components/screens/ChannelSelectionScreen.tsx`
- `src/components/screens/ConversationalIntakeScreen.tsx`
- `src/components/screens/EvidenceUploadScreen.tsx`
- `src/components/screens/PortalSecondaryViews.tsx`
- `src/components/screens/ReviewReportScreen.tsx`
- `src/components/screens/SubmissionSuccessScreen.tsx`
- `src/components/screens/VoiceReportingScreen.tsx`

---

## 31. Known Limitations

1. All 11 Citizen capabilities remain honestly `unavailable` until verified backend APIs are integrated.
2. Live browser automation could not execute real hardware acoustic input (`H17`), permission denial (`H20`), files `>50 MB` (`H25`, Playwright IPC limit), or raw JS `localStorage`/`URL.revokeObjectURL` call spies (`H26`–`H28`).
3. Narrow `320×568` header bar slightly squeezes the mobile menu button at the right edge (scheduled for Phase 3.2 design system & shell).
4. Automated unit/component tests are not configured in `package.json`.

---

## 32. Outstanding Manual Verification Procedure

Before final production sign-off, the project owner should verify on a physical device browser (`http://localhost:8443/`):
1. **Live Microphone & Waveform (`H17`):** Visit `#/portal/intake/voice`, grant physical mic permission, speak into microphone, verify canvas bars animate dynamically with vocal volume, pause/resume/stop, listen to `<audio>` playback (`H19`), type/confirm statement via checkbox (`H12`), and test `NotAllowedError` banner after blocking microphone permission (`H20`).
2. **Oversized File Rejection (`H25`):** Visit `#/portal/intake/evidence` and select a local file `>50 MB`; confirm `role="alert"` rejects it with `"exceeds the 50 MB local per-file limit"`.
3. **DevTools Storage & Object URL Inspection (`H26`–`H28`):** Confirm `Application -> Local Storage` holds only `cipher_ui_language_v1` (plus untouched `cipher_prototype_data_service_v1` if previously present), zero draft text/files after entry, and `URL.revokeObjectURL` executes in DevTools / memory on attachment removal & discard.

---

## 33. Backend Dependencies

See [docs/CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md](./CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md) (Sections `1`–`20` and `S1`–`S7`).

---

## 34. Final Git Checkpoint

- **Branch:** `feat/citizen-phase-3.1-architecture` (based on `main @ 8c6883daebfeb26e8143958e1df43ed9f89c1c0c`)
- **Phase 3.1.1 Commit Scope:** Scoped commit immediately created on `feat/citizen-phase-3.1-architecture` via `git commit -m "fix(citizen): enforce authoritative-only runtime and harden draft integrity"` containing strictly `src/citizen/`, `docs/CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md`, and `docs/PHASE_3_1_1_IMPLEMENTATION_REPORT.md` (not pushed to remote).
- Pre-existing working-tree changes outside Phase 3.1.1 (`src/App.tsx`, `package.json`, `src/landing/*`, `src/components/ArchitecturalLattice.tsx`, deleted `src/components/officer/*`, prior `docs/PHASE_3_*`) remain uncommitted and untouched.

---

## 35. Non-Destructive Rollback Instructions

1. **Never** run `git reset --hard`, `git clean -fd`, or force-push.
2. To revert only the Phase 3.1.1 commit non-destructively once verified on `feat/citizen-phase-3.1-architecture`, run `git revert <commit-hash>`, or return to `main` (`git checkout main` only if working-tree conflicts are resolved first — note uncommitted external user changes exist on the current branch).

---

## 36. Phase 3.2 Readiness Verdict

### **CONDITIONALLY READY FOR PHASE 3.2**

The Citizen Portal demonstration architecture is completely eliminated, zero synthetic citizen runtime remains, all critical narrative-preservation and unsaved-draft safeguards are verified, TypeScript and production builds pass cleanly (`0` errors), and the Landing Page regression passed cleanly. Phase 3.2 visual design-system and shell reconstruction may proceed inside `src/citizen/` once the project owner acknowledges or executes the 4 remaining device/sandbox-constrained manual checks listed in Section 32 (`H17`, `H20`, `H25` `>50 MB` upload, and `H26`–`H28` DevTools inspection).
