# CIPHER Citizen Portal — Phase 3.8 Implementation Report
## The Living Case Workspace — The Golden Journey

**Branch:** `Frontend`
**Pre-Phase 3.8 Baseline Commit:** `217384afc6470700b510a53ed07452676f9d073f`
**Implementation Commit:** `920feb33b6dd7b47ff36509b688e78d63726a569` (`feat(citizen): implement Phase 3.8 living case workspace`)
**Execution Policy:** Implementation-first (`npm run typecheck` + `npm run build`); zero synthetic data; zero unauthorized backend/protected-scope edits.

---

## 1. Subphases Implemented (`3.8A`–`3.8E`)

### 3.8A — The Grievance Library
- Created [`GrievanceLibrary.tsx`](../src/citizen/cases/library/GrievanceLibrary.tsx) and wired it into [`GrievancesPage.tsx`](../src/citizen/pages/GrievancesPage.tsx).
- Implements all 10 explicit operational states (`idle`, `loading`, `available`, `empty`, `unavailable`, `unauthenticated`, `forbidden`, `error`, `refreshing`, `stale`) with `AbortController` and request generation guards.
- Provides search/sort controls (`filterAndSortLoadedSummaries` in [`caseSelectors.ts`](../src/citizen/cases/caseSelectors.ts)) enabled only when genuine backend records are loaded, with honest `localFilterScopeNote` distinguishing loaded-page filtering from unverified server search.
- Supports cursor/offset pagination readiness (`CaseLibraryPagination`), hairline-separated single-action `<button>` case rows, and retains the separate `Unregistered Local Draft (In Memory Only)` block below when `isDraftDirty` is true.

### 3.8B — The Living Case Architecture
- Extended [`routes.ts`](../src/citizen/routes.ts) to resolve `#/portal/grievances/:reference` (`case-detail`) using `parseCaseReferenceParam` (safe `decodeURIComponent`, `<= 96` char bound, traversal/control-char rejection, and explicit rejection of `LOCAL-*`/`CORR-*` IDs).
- Created [`useCaseWorkspace.ts`](../src/citizen/cases/useCaseWorkspace.ts), [`CaseWorkspace.tsx`](../src/citizen/cases/workspace/CaseWorkspace.tsx), and lazy-loaded [`CaseWorkspacePage.tsx`](../src/citizen/pages/CaseWorkspacePage.tsx) (`CitizenErrorBoundary`-isolated).
- Header displays `Back to My grievances`, `YOUR CASE`, title, monospaced official reference with real `navigator.clipboard.writeText` Copy + honest failure state, status, registration timestamp, and disclosed department (never rendering the Phase 3.7 `InstitutionalSeal`).
- Accessible 4-tab `tablist` (`Overview`, `Journey`, `Evidence`, `Communication` — no Phase 3.9 Resolution tab) with responsive desktop two-column `Overview` (`lg:grid-cols-[minmax(0,1fr)_minmax(300px,35%)]`) collapsing to single column on narrower screens.

### 3.8C — The Golden Journey
- Created [`GoldenJourney.tsx`](../src/citizen/cases/journey/GoldenJourney.tsx) using Motion + SVG/CSS vertical brass thread (`1.5px` stroke) and rotated diamond markers rendering strictly genuine `CaseEvent[]` (`deduplicateCaseEvents`).
- Initial load reveals smoothly once (~`850ms` thread draw); genuine tail additions extend (~`450ms`); historical/older event prepends insert statically; `useCitizenReducedMotion()` renders statically; and unavailable backends keep the timeline dormant without predicted steps or fake ETAs.

### 3.8D — Case Communication & Registered Evidence
- Created [`CaseCommunicationSection.tsx`](../src/citizen/cases/communication/CaseCommunicationSection.tsx), [`SupplementalResponseComposer.tsx`](../src/citizen/cases/communication/SupplementalResponseComposer.tsx), and [`useSupplementalResponse.ts`](../src/citizen/cases/communication/useSupplementalResponse.ts).
- Renders plain-text correspondence separating citizen, departmental (no CIPHER AI emblem), and system notices, prioritizes open `CitizenCaseInformationRequest` notices, and isolates supplemental text + local staged attachments from `CitizenDraftContext` with duplicate-submit lock, `CorrelationId`, and manual `'uncertain'` reconciliation.
- Created [`RegisteredEvidenceSection.tsx`](../src/citizen/cases/evidence/RegisteredEvidenceSection.tsx) and [`RegisteredEvidenceModal.tsx`](../src/citizen/cases/evidence/RegisteredEvidenceModal.tsx) with read-only registered metadata, no local `Replace`/`Remove` mutations, `isSafeAuthorizedMediaUrl` checks, zero `<object>`/`<iframe>` PDF embeds, and zero guessed storage URLs.

### 3.8E — Case Continuity, Resilience, Localization & Validation
- Wired optional `"View grievance"` CTA into [`RegistrationReceiptSurface.tsx`](../src/citizen/registration/RegistrationReceiptSurface.tsx), [`ReviewSurface.tsx`](../src/citizen/contextual/ReviewSurface.tsx), [`ContextualSurfaceHost.tsx`](../src/citizen/contextual/ContextualSurfaceHost.tsx), [`ConversationalShell.tsx`](../src/citizen/layouts/ConversationalShell.tsx), and [`CitizenApp.tsx`](../src/citizen/CitizenApp.tsx), enabled exclusively when `capabilities.grievances.available` is true and `officialReferenceId` passes `parseCaseReferenceParam`.
- Authorization invalidation (`unauthenticated` / `forbidden`) immediately wipes all protected case data slices (`clearProtectedCaseData`), preventing stale data behind error banners.
- Added complete English (`en`), Hindi (`hi`), and Marathi (`mr`) copy in [`citizenCopy.ts`](../src/citizen/i18n/citizenCopy.ts) with `.devanagari-safe` typography preservation.
- Extended [`contracts.ts`](../src/citizen/services/contracts.ts) and [`unavailableServices.ts`](../src/citizen/services/live/unavailableServices.ts) honestly without invented endpoints or synthetic records.

---

## 2. Verification Summary & Build Impact

- **Zero Synthetic Data:** Verified `createUnavailableLiveServices()` returns `{ ok: false, error: { kind: 'unavailable', ... } }` across all grievance and communication operations. While backend contracts remain disconnected, the Golden Journey and live case retrieval stay dormant in clean unavailable states.
- **Static Hygiene Scan:** Passed on `src/citizen/cases/**` and `src/citizen/pages/CaseWorkspacePage.tsx` (zero TypeScript `any`, zero `dangerouslySetInnerHTML`, zero `<object>`/`<iframe>` tags, zero `localStorage`/`sessionStorage` writes).
- **Typecheck (`npm run typecheck`):** Passed (`exit code 0`).
- **Production Build (`npm run build`):** Passed (`exit code 0`, `vite v8.4.0`, `2.30s`):
  - `dist/assets/CaseWorkspacePage-BIVLJdJE.js`: `51.89 kB` (`11.25 kB` gzip) — lazy-loaded case route chunk
  - `dist/assets/CitizenApp-Bm_v3swe.js`: `369.21 kB` (`84.09 kB` gzip)
  - `dist/assets/CitizenApp-j_5wILC5.css`: `7.77 kB` (`1.90 kB` gzip)
  - `dist/assets/index-Coaffxu0.js`: `544.61 kB` (`162.90 kB` gzip)
  - `dist/assets/CinematicCanvas-BZKGb3QW.js`: `999.63 kB` (`269.93 kB` gzip — unchanged/protected landing asset chunk)

### Honest Classification of Verification Status
- **Implemented & Build-Verified:** All Phase 3.8 UI components, route parser, runtime payload validators, state hooks, localization dictionaries (`en`/`hi`/`mr`), lazy chunk splitting, and documentation.
- **Blocked / Deferred by Unconnected Backend Contracts:** Live authenticated library listing, live case detail fetch, live Golden Journey animation against real server events, supplemental response submission, and signed evidence URL previews (all tracked in [`PHASE_3_8_CASE_INTEGRATION_MATRIX.md`](./PHASE_3_8_CASE_INTEGRATION_MATRIX.md)).
- **Deferred to Final Stabilization (Policy):** Interactive browser QA sweeps, viewport matrices, and runtime mock-harness acceptance testing.
