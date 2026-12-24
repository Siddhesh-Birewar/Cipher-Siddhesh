# CIPHER — PHASE 3.1 IMPLEMENTATION REPORT
## Clean Frontend Architecture, Data Integrity and Integration Readiness

---

## 1. Executive Summary

Phase 3.1 transformed the CIPHER Citizen Portal from a tightly coupled, synthetic-data prototype embedded inside a 990-line `src/App.tsx` monolith into an isolated, modular, truthful, and backend-integration-ready frontend architecture under `src/citizen/`.

**Implemented:**
- Extracted all Citizen Portal responsibilities out of `src/App.tsx` (990 lines → 144 lines) into lazy-loaded `src/citizen/CitizenApp.tsx`.
- Established explicit domain boundaries (`src/citizen/domain/`), service contracts (`src/citizen/services/contracts.ts`), honest unavailable live adapters (`src/citizen/services/live/unavailableServices.ts`), centralized adapter selection (`serviceFactory.ts`), and dev-only isolated demo fixtures (`demoFixtures.ts`, verified excluded from production `dist/`).
- Removed all synthetic Citizen runtime data (`INITIAL_DRAFT`, `INITIAL_MESSAGES`, `INITIAL_NOTIFICATIONS`, `INITIAL_SAMPLE_CASE`, `Aarav Kulkarni`, fabricated phone/WhatsApp/email endpoints, scripted AI replies, fake upload progress, fake voice SIM injection, and client-generated official Reference IDs).
- Preserved genuine browser voice capture (`useAudioRecorder` with `<canvas>` waveform and fixed unmount cleanup) and genuine local file validation/preview (`useObjectUrls` with `URL.revokeObjectURL` lifecycle cleanup and SVG blocking).
- Preserved the protected Landing Page (`src/landing/*`) and Officer Command Centre (`src/components/officer/*`, `src/services/cipherDataService.ts`) completely unchanged.

**Pending (Backend-Blocked):**
- Live backend integration for authentication, conversational intake (`00`/`01`), backend STT, evidence upload/processing (`04`), `grievance.review`, `grievance.confirm`, case tracking, notifications, resolution, and external channels (`02`/`03`/`05`) remains pending authoritative contracts from the backend team (`docs/CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md`).
- Visual design system reconstruction belongs to Phase 3.2+.

---

## 2. Repository Baseline

- **Original Branch:** `main`
- **Original Commit:** `8c6883daebfeb26e8143958e1df43ed9f89c1c0c`
- **Development Branch:** `feat/citizen-phase-3.1-architecture`
- **Pre-Implementation Baseline Report:** [docs/PHASE_3_1_BASELINE_REPORT.md](./PHASE_3_1_BASELINE_REPORT.md)
- **Prior Audit Reference:** [docs/PHASE_3_0_AUDIT_REPORT.md](./PHASE_3_0_AUDIT_REPORT.md)

---

## 3. Architectural Changes

**Before Phase 3.1:**
- `src/App.tsx` (990 lines) combined hash routing, Landing Page mounting, Officer Console mounting, synchronous `localStorage` parsing on every render, `INITIAL_*` synthetic state, scripted AI chat, simulated file uploads, fake registration ID generation, and direct `cipherDataService` mutations/reads.
- `dist/assets/index-*.js` eagerly bundled all three portals (`813.13 kB`).

**After Phase 3.1:**
```text
src/App.tsx (144 lines — Root coordinator + lazy portal loading)
 ├── # (default)       -> LandingPage (protected, unchanged)
 ├── #/officer*        -> lazy OfficerConsoleApp (protected, unchanged)
 └── #/portal/*        -> lazy CitizenApp (src/citizen/)
       ├── CitizenErrorBoundary
       ├── CitizenServicesProvider (serviceFactory -> Live unavailable OR dev-only Demo)
       ├── CitizenDraftProvider (in-memory draft, messages, attachments + useObjectUrls)
       ├── CitizenLayout (ArchitecturalLattice portal, DemoModeBanner, CitizenHeader, CitizenWorkflowNav, Footer)
       └── Pages (CitizenHomePage, IntakeMethodPage, ConversationalIntakePage, VoiceIntakePage,
                  EvidencePage, ReviewAndRegisterPage, GrievancesPage, NotificationsPage,
                  HelpPage, ProfilePage, NotFoundPage)
```

---

## 4. File Inventory

### Modified Files (2)
1. [package.json](../package.json) — Added `"typecheck": "tsc --noEmit"` script only; zero dependency changes.
2. [src/App.tsx](../src/App.tsx) — Slimmed from 990 lines to 144 lines; unified `popstate`/`hashchange` listener, lazy-loaded `CitizenApp` and `OfficerConsoleApp`, persisted only `cipher_ui_language_v1`, severed all `cipherDataService` and synthetic citizen logic.

### Created Documentation Files (2 + Baseline)
1. [docs/PHASE_3_1_BASELINE_REPORT.md](./PHASE_3_1_BASELINE_REPORT.md) — Stage A safety checkpoint & runtime baseline.
2. [docs/CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md](./CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md) — Stage V 20-area backend handoff specification.
3. [docs/PHASE_3_1_IMPLEMENTATION_REPORT.md](./PHASE_3_1_IMPLEMENTATION_REPORT.md) — This Stage Y completion report.

### Created Citizen Application Files (29)
- Config & Routes: `src/citizen/config/runtimeConfig.ts`, `src/citizen/routes.ts`, `src/citizen/CitizenApp.tsx`
- Domain: `src/citizen/domain/types.ts`, `src/citizen/domain/validation.ts`
- Services & Fixtures: `src/citizen/services/contracts.ts`, `src/citizen/services/live/unavailableServices.ts`, `src/citizen/services/demo/demoServices.ts`, `src/citizen/services/serviceFactory.ts`, `src/citizen/fixtures/demoFixtures.ts`
- State & Hooks & Utils: `src/citizen/state/CitizenServicesContext.tsx`, `src/citizen/state/CitizenDraftContext.tsx`, `src/citizen/hooks/useAudioRecorder.ts`, `src/citizen/hooks/useObjectUrls.ts`, `src/citizen/utils/legacyStorage.ts`
- Layout & Shared Components: `src/citizen/layouts/CitizenLayout.tsx`, `src/citizen/components/CitizenErrorBoundary.tsx`, `src/citizen/components/CitizenHeader.tsx`, `src/citizen/components/CitizenWorkflowNav.tsx`, `src/citizen/components/DemoModeBanner.tsx`, `src/citizen/components/OperationalStatePanel.tsx`
- Pages: `CitizenHomePage.tsx`, `IntakeMethodPage.tsx`, `ConversationalIntakePage.tsx`, `VoiceIntakePage.tsx`, `EvidencePage.tsx`, `ReviewAndRegisterPage.tsx`, `GrievancesPage.tsx`, `NotificationsPage.tsx`, `HelpPage.tsx`, `ProfilePage.tsx`, `NotFoundPage.tsx`

### Removed Files (0)
- Zero files deleted.

### Retained Legacy Files (Disconnected Reference Only — Per Stage S1)
- `src/components/Header.tsx`, `src/components/WorkflowBar.tsx`, and `src/components/screens/*` (8 files) remain on disk untouched as temporary implementation references and are **completely unreachable** from `src/App.tsx` or `src/citizen/`.

---

## 5. Root Application Changes

- **Before:** [src/App.tsx](../src/App.tsx) was **990 lines** owning routing, synthetic fixtures, `localStorage` hydration on every render, AI chat simulation, evidence interval simulation, submission ID fabrication, notification merging, and `cipherDataService` bridging.
- **After:** [src/App.tsx](../src/App.tsx) is **144 lines** (`+110 / -956` diff lines) owning only:
  1. Unified hash parsing (`#`, `#/officer`, `#/portal/*`) and cleaned-up `popstate`/`hashchange` listeners.
  2. Non-sensitive language preference state (`cipher_ui_language_v1`) + `document.documentElement.lang` & `document.title` sync.
  3. Lazy `<Suspense>` composition of `OfficerConsoleApp` and `CitizenApp`, plus `LandingPage` with preserved callback contracts.

---

## 6. Citizen State Ownership

- **Service & Capability Availability:** Owned by `CitizenServicesProvider` (`src/citizen/state/CitizenServicesContext.tsx`).
- **Active Draft, Conversation Messages, Staged Local Evidence, Registration State:** Owned by `CitizenDraftProvider` (`src/citizen/state/CitizenDraftContext.tsx`) strictly in browser memory during the active session.
- **Voice Capture & Recording Resources:** Encapsulated locally inside `useAudioRecorder` (`src/citizen/hooks/useAudioRecorder.ts`).
- **Object URL Lifetimes:** Managed centrally by `useObjectUrls` (`src/citizen/hooks/useObjectUrls.ts`).
- **Page-Scoped Server Queries:** Local `useEffect` + `AbortController` inside `GrievancesPage`, `NotificationsPage`, and `ProfilePage`.

---

## 7. Officer Isolation

- Zero modifications to `src/components/officer/*`, `src/services/cipherDataService.ts`, `src/data/seedGrievances.ts`, or `src/types/cipher-intelligence.ts`.
- **Intentional disconnection documented:** Previously, `App.tsx` called `cipherDataService.syncCitizenSubmission()` and `cipherDataService.recordWorkflowAction()` to inject local Citizen Portal submissions and replies into the Officer Demo store (`cipher_prototype_data_service_v1`). That fabricated cross-portal bridge has been disconnected from `App.tsx` and `src/citizen/`.
- Verified via browser QA that Officer Console (`#/officer`) continues to display its 3 synthetic demo records (`CIP-2026-SYN-001`..`003`) untouched before and after Citizen Portal usage.

---

## 8. Landing Page Preservation

- **Source diff evidence:** `git diff --stat` confirms zero edits to any file under `src/landing/`, `src/assets/landing/`, `src/index.css`, `BrandMark.tsx`, `ArchitecturalLattice.tsx`, or `translations.ts`.
- **Runtime evidence:** Browser QA confirmed `LandingPage` renders at `1440×900` and `390×844` with WebGL 3D `<canvas>`, all 8 chapters (`01`–`08`), navigation (`Report an Incident`, `Officer (Demo)`), and zero console errors.

---

## 9. Domain Model

Defined in [src/citizen/domain/types.ts](../src/citizen/domain/types.ts) and [src/citizen/domain/validation.ts](../src/citizen/domain/validation.ts):
- **Provenance separation (`InformationProvenance`):** Distinguishes `citizen_provided`, `locally_transcribed`, `backend_extracted`, `suggested_unconfirmed`, `citizen_confirmed`, `backend_confirmed`, and `unknown`.
- **Identifier separation:** Branded/prefixed `LocalDraftId` (`LOCAL-DRAFT-...`), `LocalAttachmentId` (`LOCAL-FILE-...`), `CorrelationId` (`CORR-...`), and `OfficialGrievanceReferenceId` (only assignable by authoritative backend responses).
- **Lifecycle separation:** Local workflow stages (`LocalWorkflowStage`) kept separate from authoritative backend statuses.
- **Explicit error & operational states:** `ServiceError`, `OperationState<T>`, and `RegistrationState` (including `uncertain`).
- **Zero `any` or `@ts-ignore` suppressions.**

---

## 10. Service Architecture

- **Contracts:** `CitizenServices` in `src/citizen/services/contracts.ts` covering `capabilities`, `session`, `intake`, `evidence`, `registration`, `grievances`, and `notifications`.
- **Live Adapter:** `createUnavailableLiveServices()` (`src/citizen/services/live/unavailableServices.ts`) returns honest `{ ok: false, error: { kind: 'unavailable', ... } }` without guessing endpoints or calling unverified APIs.
- **Demo Adapter:** `createIsolatedDemoServices()` (`src/citizen/services/demo/demoServices.ts`) isolated behind `import.meta.env.DEV && import.meta.env.VITE_CIPHER_DEMO_MODE === 'true'` in `serviceFactory.ts`.

---

## 11. Backend Integration Status

- **Verified Live Integrations:** None (backend workflows `00`–`05` and application APIs do not exist in this repository).
- **Unavailable Integrations:** All 11 capability keys in `LIVE_CAPABILITY_AVAILABILITY` honestly report `available: false`.
- **Unresolved Contracts:** Documented across 20 capability areas in `docs/CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md`.

---

## 12. Synthetic-Data Removal Ledger

| Original Location | Original Synthetic / Misleading Behavior | Why Misleading | Replacement Behavior | Status | Validation Evidence |
|---|---|---|---|---|---|
| `src/App.tsx:61-97` (`INITIAL_DRAFT`) | Pre-filled mobile-theft draft (`CIP-DRAFT-842`, Pune Station, `+91 ••••• •4820`, `aarav.k@example.in`) | Presented someone else's theft report & PII as citizen's active draft | `createEmptyDraft()` with blank fields (`provenance: 'unknown'`) and `LOCAL-DRAFT-*` ID | Removed from active mode | Browser QA + static grep |
| `src/App.tsx:99-145` (`INITIAL_MESSAGES`) | 7 scripted chat messages about stolen phone | Presented fabricated conversation as active history | Empty `[]` conversation; only real citizen messages recorded | Removed | Browser QA (`#/portal/intake/chat`) |
| `src/App.tsx:151-160`, `918-941` | Hardcoded local notification & `· Simulated Delivery` officer alerts | Fabricated unread count (`1`) & alerts | `NotificationsPage` queries `services.notifications.list()`; honest `unavailable` panel & 0 unread badge | Removed | Browser QA (`#/portal/notifications`) |
| `src/App.tsx:162-171`, `684` (`INITIAL_SAMPLE_CASE`) | Pre-seeded submitted case `CIP-2026-00125` | Citizen shown a filed case they never submitted | `GrievancesPage` queries `services.grievances.list()`; honest `unavailable` panel | Removed | Browser QA (`#/portal/grievances`) |
| `src/App.tsx:307-361` | `setTimeout(800ms)` keyword-matched AI replies & fake field enrichment | Impersonated AI intelligence locally | Real `services.intake.sendMessage` call; honest `unavailable` notice preserves verbatim input | Removed | Browser QA (`#/portal/intake/chat`) |
| `src/App.tsx:363-379` | Voice confirmation injected `"SIM card blocked immediately..."` | Fabricated factual testimony marked citizen-confirmed | `applyReviewedVoiceTranscript` writes only citizen-reviewed text | Removed | Code audit (`CitizenDraftContext.tsx`) |
| `src/App.tsx:250-275`, `478-527`, `550-556` | Fake upload `setInterval`, hardcoded `aiSuggestedSummary`, quick-attach fake Galaxy S23 PDF | Fabricated upload progress and AI OCR results | Local-only file staging (`Local Only` badge) + honest unavailable upload notice | Removed | Browser QA (`#/portal/intake/evidence`) |
| `src/App.tsx:558-630`, `ReviewReportScreen.tsx:93-104` | `setTimeout(1150ms)` + fabricated `CIP-2026-00125+` ID + hardcoded Pune desk + official receipt | Citizen believed grievance was officially registered | Disabled submit (`Submission Unavailable (No Backend)`), `RegistrationState` with `unavailable`/`uncertain`, unregistered draft `.txt` export only | Removed | Browser QA (`#/portal/intake/review`) |
| `ChannelSelectionScreen.tsx:220-234` | Hardcoded `1800-112-4400`, `+91 20 2612 0100`, `intake@cipher-portal.in` | Directed citizens to unverified channels claiming draft sync | `UNVERIFIED_EXTERNAL_CHANNELS` (`null`); 4 channels shown disabled as `Unavailable` | Removed | Browser QA (`#/portal/intake`) |
| `ConversationalIntakeScreen.tsx:108-116`, `147-161` | Fake inline composer mic pasting Galaxy S23 text + theft quick-reply chips | Fabricated speech dictation without microphone | Replaced with direct link to real `VoiceIntakePage`; removed theft chips | Removed | Browser QA (`#/portal/intake/chat`) |
| `VoiceReportingScreen.tsx:553-565` & `translations.ts` `voiceSampleTranscript` | `Try Offline Demo Sample` button injecting theft transcript + fake playback timer | Allowed injecting fabricated testimony | Removed demo sample button; `translations.ts` left intact for `LANGUAGES` | Disconnected | Browser QA (`#/portal/intake/voice`) |
| `PortalSecondaryViews.tsx:561-569`, `Header.tsx:32` | Hardcoded `Aarav Kulkarni`, `AK`, `Pune, Maharashtra` | Fake logged-in citizen profile | Neutral `"Citizen Portal"`, `ProfilePage` shows honest unavailable session state | Removed | Browser QA (`#/portal/profile`) |

---

## 13. Session Integrity

- Removed all hardcoded citizen names, emails, phone numbers, and `AK` initials.
- `ProfilePage` queries `services.session.getProfile()` and renders `OperationalStatePanel` (`unavailable` in live mode; `unauthenticated` / `authenticated` supported).
- Neutral `"Citizen Portal"` labels used throughout `CitizenHeader` and `CitizenHomePage`.

---

## 14. Conversational Intake

- `ConversationalIntakePage` preserves citizen-entered text verbatim in `messages` and `draft.description` (when empty), calls `services.intake.sendMessage()`, and on `unavailable` displays a clear banner explaining that conversational assistance is unavailable while permitting local field editing.

---

## 15. Voice Capabilities

- Extracted genuine `getUserMedia`, `MediaRecorder`, `AudioContext`/`AnalyserNode`, pause/resume/stop, playback, and optional opt-in `SpeechRecognition` into `src/citizen/hooks/useAudioRecorder.ts`.
- Fixed the unmount cleanup dependency bug (`audioUrl` revocation decoupled from media teardown) and eliminated 60fps React re-renders by drawing waveform bars onto `<canvas>` in `VoiceIntakePage.tsx`.
- Added explicit disclosure before enabling browser `SpeechRecognition` (noting audio may go to browser vendor services, not CIPHER).
- **Limitation:** Live microphone capture was not triggered in headless browser QA (no physical/mock mic check executed — marked `NOT EXECUTED` in regression matrix).

---

## 16. Evidence Capabilities

- Extracted client-side MIME/extension/size validation (`validateEvidenceFile` blocking `image/svg+xml`) and `useObjectUrls` (`URL.revokeObjectURL` on remove, replace, and unmount).
- Separated local staging (`selected_locally` / `"Local Only"`) from server upload/processing (`OperationalStatePanel` `unavailable` notice).
- Removed fake progress bars, fake AI extraction summaries, and false encryption/preservation claims.

---

## 17. Registration Integrity

- Eliminated client-side official Reference ID generation and fake submission timers.
- `ReviewAndRegisterPage` displays citizen-entered fields, explicitly marks backend classification/routing as unavailable, preserves the mandatory confirmation checkbox, disables live submission while `capabilities.registration.available === false`, handles `uncertain` timeout states with `correlationId` in `CitizenDraftContext`, and labels optional `.txt` export explicitly as an **Unregistered Local Draft Summary**.

---

## 18. Grievance History

- `GrievancesPage` invokes `services.grievances.list(signal)` with `AbortController` cleanup, cleanly separating `loading`, `unavailable`, `unauthenticated`, `forbidden`, `error`, `empty`, and `success` states.
- Active in-memory drafts appear in a clearly separated `"Unregistered Local Draft (In Memory Only)"` card, never mixed with official records.

---

## 19. Notifications and External Channels

- `NotificationsPage` renders honest `unavailable` state (zero fake counts or alerts).
- `IntakeMethodPage` renders Phone, WhatsApp, Telegram, and Email as disabled `Unavailable` cards with zero unverified phone numbers or email addresses, while preserving verified `tel:112` emergency links (`CitizenLayout`, `IntakeMethodPage`, `HelpPage`).

---

## 20. Browser Storage

- **Stopped legacy hydration:** Reconstructed Citizen Portal never reads `cipher_portal_state_v1`.
- **New persistence policy:** Sensitive drafts, narratives, personal identifiers, evidence files, and audio stay strictly in memory. Only `language` (`en`/`hi`/`mr`) persists in `localStorage` under `cipher_ui_language_v1`.
- **Narrow cleanup:** `ProfilePage` detects `cipher_portal_state_v1` via `hasLegacyCitizenStorage()` and offers an explicit user-controlled button calling `clearLegacyCitizenStorage()` (using `localStorage.removeItem('cipher_portal_state_v1')`, never `localStorage.clear()`, never touching `cipher_prototype_data_service_v1`).

---

## 21. Demonstration Isolation

- Isolated fixtures in `src/citizen/fixtures/demoFixtures.ts` and `src/citizen/services/demo/demoServices.ts`.
- Activated ONLY when `import.meta.env.DEV && import.meta.env.VITE_CIPHER_DEMO_MODE === 'true'`.
- Cannot activate from missing config, backend errors, timeouts, or URL parameters.
- Verified via `Select-String` on `dist/assets/*.js` after `npm run build`: **0 occurrences** of `DEMO-SAMPLE`, `DEMO-NONOFFICIAL`, or `DEMO-CITIZEN-01` in production build artifacts.

---

## 22. Operational States

Consistent discriminated-union operational states (`OperationState<T>`, `CitizenSessionState`, `RegistrationState`) rendered via `OperationalStatePanel` across loading, empty, unavailable, unauthenticated, forbidden, error, and uncertain outcomes.

---

## 23. Accessibility

- Added `"Skip to main content"` link in `CitizenHeader`.
- Replaced clickable `<div role="button">` cards with native `<button>` elements (`IntakeMethodPage`).
- Associated `<label htmlFor>` with all form inputs (`ConversationalIntakePage`, `VoiceIntakePage`, `EvidencePage`, `ReviewAndRegisterPage`).
- Enforced `>= 44px` interactive control heights on header, workflow nav, and action buttons, Escape-key closing for header menus, and `role="alert"` / `role="status"` announcements on operational panels.

---

## 24. Validation Commands

| Check | Command | Exit Code | Result |
|---|---|---|---|
| TypeScript | `npm run typecheck` (`tsc --noEmit`) | `0` | Passed cleanly with zero errors. |
| Production Build | `npm run build` (`vite build`) | `0` | Built in `3.13s`; `CitizenApp` (`112.71 kB`) and `OfficerConsoleApp` (`111.54 kB`) cleanly split; `index` reduced from `813.13 kB` to `547.39 kB`. |
| Bundle Demo Exclusion | `Select-String` on `dist/assets/*.js` | `0` | Zero demo fixture strings in `dist/`. |
| Synthetic / Coupling Scan | `Select-String` on `src/App.tsx` + live `src/citizen/` | `0` | Zero prohibited strings, `cipherDataService` imports, `any`, or `@ts-` directives. |
| Linter / Unit Tests | N/A | N/A | None configured in repository. |

---

## 25. Browser Validation

Verified via `browser` subagent at `http://localhost:8443` (`visited_origins: http://localhost:8443`, `blocked_origins: none`, latest screenshot `final_step_35.png`):
- **Console errors:** `0` across all pages and viewports.
- **Network requests:** Only `http://localhost:8443` and `https://fonts.gstatic.com` (HTTP 200); zero unauthorized external requests.
- **Viewports checked:** `1440×900` (Landing, Officer, all Citizen routes), `768×1024` (all Citizen routes), `390×844` (Landing + all Citizen routes) — zero horizontal overflow (`body`/`main` width `<= viewport.width`), and Stage 2 right draft panel no longer clips at `1440×900`.
- **End-to-end local flow checked:** Recorded `"Test local draft observation"` in `#/portal/intake/chat`, verified in-memory preservation across `#/portal/intake/evidence` -> `#/portal/intake/review` -> `#/portal/grievances`, verified disabled unavailable submission, verified reload clears in-memory draft while preserving `#/portal/grievances` URL, `document.title`, and selected language (`हिन्दी`).

---

## 26. Regression Matrix

| Area | Check | Status | Notes |
|---|---|---|---|
| **W1** | Protected Landing Page (`1440×900`, `390×844`, 3D canvas, chapters, console) | **PASS** | Zero diff to `src/landing/*`; runtime parity confirmed. |
| **W2** | Protected Officer Command Centre (`#/officer`, 3 synthetic cases, untouched store) | **PASS** | Zero diff to `src/components/officer/*`; verified after Citizen QA. |
| **W3** | Citizen Navigation (entry, subroutes, back/forward, refresh, 404, return to landing) | **PASS** | `#/portal/unknown-test` -> `NotFoundPage`; reload preserves subroute & title. |
| **W4** | Synthetic-Data Isolation in normal mode | **PASS** | Zero synthetic IDs/identities/channels in UI or `dist/`. |
| **W5** | Live-Service Unavailability (no crash, honest panels, zero unauthorized network calls) | **PASS** | Verified across all citizen routes. |
| **W6** | Demonstration Isolation (`DEV` + `VITE_CIPHER_DEMO_MODE === 'true'`) | **PASS** (static/build) / **NOT EXECUTED** (dev demo runtime toggle) | Production bundle exclusion verified; live dev demo-flag browser run not separately launched. |
| **W7** | Voice Reporting UI & Disclosures | **PASS** (UI/teardown static check) / **NOT EXECUTED** (live mic capture) | Microphone recording not triggered in headless browser. |
| **W8** | Evidence Validation & Local Staging UI | **PASS** (UI & static validation) / **NOT EXECUTED** (interactive file picker upload) | `validateEvidenceFile` & `useObjectUrls` verified statically; OS file dialog not invoked in headless browser. |
| **W9** | Registration Safeguards (disabled unavailable submit, no fake ID/receipt) | **PASS** | Verified on `#/portal/intake/review`. |
| **W10** | Storage Privacy (no draft persistence across reload, language persisted, officer untouched) | **PASS** | Verified behaviorally via reload & Officer QA (raw `localStorage` JS eval blocked in browser sandbox, verified in source). |
| **W11** | Responsive Behavior (`1440×900`, `768×1024`, `390×844`) | **PASS** | Zero horizontal overflow across tested routes (`1920×1080` not separately captured). |
| **W12** | Engineering Validation (`npm run typecheck`, `npm run build`) | **PASS** | Both exited `0`. |

---

## 27. Known Limitations

1. All backend-dependent citizen features remain in honest `unavailable` state until backend APIs are supplied.
2. Live microphone permission/recording (`W7`), OS file selection (`W8`), and `VITE_CIPHER_DEMO_MODE=true` runtime toggle (`W6`) were verified statically/by code review rather than interactive device/env execution.
3. Legacy citizen files (`src/components/screens/*`, `Header.tsx`, `WorkflowBar.tsx`) remain on disk (unreachable) as temporary references per Stage S1 until Phase 3.2+ replacements are visually completed.
4. No automated unit/component test suite is installed in `package.json`.

---

## 28. Backend Dependencies

Refer to [docs/CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md](./CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md) for all 20 required capability specifications and blocking backend questions.

---

## 29. Rollback Instructions

1. Do **not** run destructive Git commands.
2. Switch back to the original baseline branch:
   ```powershell
   git checkout main
   ```
3. Optionally remove the Phase 3.1 branch only after confirming it is no longer needed (`git branch -D feat/citizen-phase-3.1-architecture`).

---

## 30. Phase 3.2 Readiness

**READY FOR PHASE 3.2 (Design System and Application Shell)**

Phase 3.1 architectural isolation, data integrity, zero-synthetic-data compliance, honest unavailable state handling, and protected-portal regression verification are complete. Phase 3.2 can now safely build the Citizen Portal design system and shell inside `src/citizen/` without risking `src/landing/`, `src/components/officer/`, or `src/App.tsx`.
