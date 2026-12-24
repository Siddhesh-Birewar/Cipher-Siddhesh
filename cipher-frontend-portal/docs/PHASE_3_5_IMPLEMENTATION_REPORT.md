# CIPHER — Phase 3.5 Implementation Report (`The Living Document`)

## 1. Starting Checkpoint & Scope
- **Branch:** `Frontend`
- **Starting Commit:** `cdb0b78b15148b0924b4d988d6ea4409b997b784` (`docs(citizen): record Phase 3.4.1 commit hash`, following `1c62cb33400468aa22c3e6021a526f395e11e836` `fix(citizen): resolve Phase 3.4 conversational integrity gaps`)
- **Working Tree at Start:** Clean
- **Protected Boundaries Maintained:** Zero modifications to `src/landing/**`, `src/assets/landing/**`, `src/App.tsx`, `src/index.css`, `src/components/BrandMark.tsx`, `src/components/ArchitecturalLattice.tsx`, `package.json`, `pnpm-lock.yaml`, removed officer modules, or `createUnavailableLiveServices()`.

---

## 2. Summary of Implemented Subphases (`3.5A`–`3.5E`)
- **3.5A (`Living Document Architecture`):** Derived single-source-of-truth document projection (`documentSelectors.ts`, `documentTypes.ts`) anchored to `CitizenDraftContext`, monotonic `DraftDocumentUpdateEvent` stream, minimal evidence supersession lineage (`supersededAttachmentNames`), and updated `markAllStatementsReviewed` revision integrity.
- **3.5B (`Contextual Document Workspace`):** Workspace-width adaptive docked side panel (`>= 1060px` via `ResizeObserver`) inside an invariant conversation flex row + coordinated modal overlay (`< 1060px` via `FloatingSurface`), plus header `DocumentAccessControl` (`>= 44 × 44` CSS px) without remounting `ConversationComposer`.
- **3.5C (`Progressive Document Development`):** Event-driven section highlights and **The Brass Thread** procedural SVG overlay (`BrassThreadOverlay.tsx`) connecting visible conversation/composer anchors to updated Living Document sections, respecting `prefers-reduced-motion` and unseen-update gating when collapsed.
- **3.5D (`Citizen Editing and Provenance`):** Safe plain-text narrative editor with uncommitted dirty tracking (`hasUnsavedNarrativeEdit`), conflict detection/resolution (`conflictKeepMine` / `conflictLoadLatest`), chronological source statement inspection (`Expand`/`Collapse`, `View in conversation`, `Include in narrative`), unified evidence previews, and live review checklist integration.
- **3.5E (`Intelligence Integration Readiness`):** Conceptual `FutureBackendDocumentSuggestion` boundary without synthetic data, mock endpoints, completeness scores, or premature AI/submission simulation.

---

## 3. Living Document Architecture
- `src/citizen/document/documentTypes.ts` defines `LivingDocumentStatus` (`dormant`, `local_draft`, `changes_require_review`, `reviewed_locally`), `LivingDocumentProjection`, `DocumentStatementEntry`, `DocumentEvidenceEntry`, `DocumentReviewRequirement`, and the unpopulated Track B boundary `FutureBackendDocumentSuggestion`.
- `src/citizen/document/documentSelectors.ts` exports pure `deriveLivingDocumentProjection()`, projecting statements, attachments, review requirements, and provenance without duplicating `File` instances or generating synthetic fields.
- `src/citizen/document/LivingDocumentContext.tsx` manages strictly presentation state (`isOpen`, `canDockSplit`, `hasUnseenUpdate`, `activeSectionHighlight`, `brassThreadTrigger`, `highlightedStatementId`, live announcements, and temporary narrative edit buffer/baseline/conflict state).

---

## 4. Relationship with Existing Draft Ownership
- `CitizenDraftContext.tsx` remains the sole authoritative owner of accepted citizen statements, `draft.description`, staged/linked `attachments`, `reviewRevision`, `confirmedReviewRevision`, `wasConfirmationInvalidated`, and `discardDraft`.
- Changing `draft.localDraftId` (via `New report` or `Discard Draft`) automatically resets `LivingDocumentContext` presentation state, buffers, highlights, and unseen indicators.

---

## 5. Document Presentation Behavior
- **Dormant:** Hidden on empty welcome state; no empty side panel or placeholder box.
- **Available, Collapsed:** When `projection.hasContent` turns `true`, `DocumentAccessControl` appears in `CitizenUtilityHeader.tsx` (`aria-expanded={isOpen}`) without forcing the panel open or stealing composer focus. Unseen updates display a static brass indicator dot until opened.
- **Expanded:** Opens smoothly (`docked` desktop split or `overlay` intermediate/mobile) while preserving unsent composer text, scroll state, and active draft data.

---

## 6. Responsive Workspace Implementation
- `<main ref={setMainRef}>` in `ConversationalShell.tsx` measures actual available workspace width (accounting for expanded `256px` vs collapsed `68px` sidebar) using `ResizeObserver` (`>= 1060px` threshold -> `canDockSplit`).
- Desktop docked panel uses `w-[380px] xl:w-[440px] 2xl:w-[500px]` in sibling `<motion.aside>` beside `<div className="flex-1 min-w-0 min-h-0 flex flex-col">`, keeping `<textarea id="citizen-unified-composer">` mounted in one invariant React fiber slot at all times.
- Below `1060px`, `LivingDocumentPanel` renders inside existing `FloatingSurface` (`variant="modal"`, gated by `activeSurface === null`) so mobile (`< 768px`) adapts cleanly to `MobileBottomSheet` and transitions to `evidence` / `review` never stack conflicting modals.

---

## 7. Progressive Document-Update Behavior
- Genuine local updates (`sendIntakeMessage`, `applyReviewedVoiceTranscript`, `updateDraftField('description')`, `appendStatementToDescription`, `addEvidenceFiles`, validated `replaceEvidenceFile`, `removeEvidenceFile`, `updateAttachmentDescription`, `markAllStatementsReviewed`) emit monotonic `DraftDocumentUpdateEvent` records scoped by `draftId`.
- `LivingDocumentContext` keys processing on `lastDocumentUpdate.id` (`lastProcessedEventIdRef`) so rerenders, React Strict Mode, window resizes, or language toggles never replay animations.

---

## 8. Brass Thread Animation Implementation
- `src/citizen/document/BrassThreadOverlay.tsx` renders an ephemeral, `pointer-events-none`, `aria-hidden` SVG cubic Bezier stroke (`--citizen-brass`, `1.5px`) + diamond endpoint from the visible source statement `[data-citizen-statement-id]` (or `#citizen-unified-composer` for evidence) to `[data-document-section]`, accompanied by a settling section tint (`800ms`).
- Automatically omits SVG paths when reduced motion is preferred, when the panel is collapsed/overlay, or when source/destination nodes are scrolled offscreen.

---

## 9. Citizen Editing Behavior
- Narrative editing inside `LivingDocumentPanel` initializes buffer and baseline from `draft.description.value`, preserves paragraph breaks via safe JSX text rendering (zero `dangerouslySetInnerHTML`), syncs uncommitted changes into `hasUnsavedNarrativeEdit` (`beforeunload` + dirty-draft guard), detects external edits (`narrativeConflictDetected`) with explicit `Keep my edits` vs `Load latest` resolution, and only bumps `reviewRevision` on `Save` when trimmed text actually changed.

---

## 10. Source Provenance Behavior
- Statements preserve exact chronological order, timestamps, original text, original language, modality (`Written statement` vs `Confirmed voice statement`), incorporation status, active linked files, and removed attachment filenames.
- `View in conversation` scrolls to the matching `[data-citizen-statement-id]` entry (closing overlay document on mobile first and applying a temporary brass ring) and `Include in narrative` invokes existing `appendStatementToDescription`.

---

## 11. Review Revision Integration
- Uses existing `reviewRevision`, `isReviewConfirmed`, `wasConfirmationInvalidated`, and `setReviewConfirmed` inside `CitizenDraftContext`.
- Updated `markAllStatementsReviewed` to bump `reviewRevision` when unreviewed statements were actually pending (`unreviewedStatements.length > 0`) so acknowledging new material statements cannot retain an incompatible earlier confirmation.
- `Review & confirm` and `Export draft (.txt)` delegate strictly to `ReviewSurface` and `buildUnregisteredDraftExportText`.

---

## 12. Evidence Ownership Integration
- `LivingDocumentPanel` consumes existing `LocalEvidenceAttachment` entries and reuses `previewUrl` directly for photo/video/audio previews without duplicating `File` blobs or URLs, and delegates file management to `EvidenceSurface`.
- Added minimal `supersededAttachmentNames` filename lineage in `replaceEvidenceFile` without retaining replaced file bytes.

---

## 13. Localization Changes
- Added complete `document` translation sub-tree (`en`, `hi`, `mr`) in `src/citizen/i18n/citizenCopy.ts` covering access controls, headers, section headings, empty states, provenance tags, conflict notices, review requirements, and screen-reader announcements (`announce*`). Language switches preserve all document text, visibility, and editing state.

---

## 14. Frontend-Independent Functionality Completed (Track A)
- Complete Living Document projection, docked/overlay responsive workspace, persistent invariant composer, inline narrative editing & conflict handling, chronological source inspection & navigation, evidence association & supersession metadata, Brass Thread + reduced-motion fallback, localized `en`/`hi`/`mr` copy, and review/export integration.

---

## 15. Backend-Dependent Functionality Deferred (Track B)
- Authoritative document versioning (`serverDocumentVersion`), backend-extracted incident summaries/suggestions (`FutureBackendDocumentSuggestion`), server missing-information rules, automated evidence verification/OCR, cross-session hydration, and authoritative grievance registration remain **UNVERIFIED / BLOCKED** under `createUnavailableLiveServices()` and documented in `CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md` (`D1`–`D5`).

---

## 16. Exact Changed-File Inventory
- **Created (`src/citizen/document/`):**
  - `src/citizen/document/documentTypes.ts`
  - `src/citizen/document/documentSelectors.ts`
  - `src/citizen/document/LivingDocumentContext.tsx`
  - `src/citizen/document/DocumentAccessControl.tsx`
  - `src/citizen/document/BrassThreadOverlay.tsx`
  - `src/citizen/document/LivingDocumentPanel.tsx`
- **Modified (`src/citizen/`):**
  - `src/citizen/domain/types.ts`
  - `src/citizen/state/CitizenDraftContext.tsx`
  - `src/citizen/i18n/citizenCopy.ts`
  - `src/citizen/CitizenApp.tsx`
  - `src/citizen/layouts/ConversationalShell.tsx`
  - `src/citizen/navigation/CitizenUtilityHeader.tsx`
  - `src/citizen/conversation/CitizenMessage.tsx`
- **Documentation (`docs/`):**
  - `docs/CIPHER_CITIZEN_DESIGN_SYSTEM.md` (Section 13)
  - `docs/CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md` (`D1`–`D5`)
  - `docs/PHASE_3_5_IMPLEMENTATION_REPORT.md`

---

## 17. TypeScript Validation Result
- Command: `npm run typecheck` (`tsc --noEmit`)
- Exit Code: `0` (`0` errors)

---

## 18. Production Build Result
- Command: `npm run build` (`vite build` v8.4.0)
- Exit Code: `0` (`1.92s`)
- Chunks Observed:
  - `dist/assets/CitizenApp-B3jj0HpG.js`: `252.24 kB` (`57.43 kB` gzip)
  - `dist/assets/CitizenApp-j_5wILC5.css`: `7.77 kB` (`1.90 kB` gzip)
  - `dist/assets/index-BiDTfJDQ.js`: `544.59 kB` (`162.88 kB` gzip)
  - `dist/assets/CinematicCanvas-mlan955o.js`: `999.63 kB` (`269.93 kB` gzip — isolated)

---

## 19. Known Limitations & Unresolved Blockers
- **Track B Backend Blockers:** Operations `OP-01`–`OP-20` and Phase 3.5 document intelligence contracts (`D1`–`D5`) remain unavailable until verified backend schemas are delivered.
- **Replacement Provenance Scope:** `supersededAttachmentNames` preserves filenames locally on active replacement items without storing raw replaced file bytes or an external audit log.
- Zero critical unresolved frontend privacy, ownership, or review-integrity defects remain by inspection.

---

## 20. Deferred Runtime Verification
Per Phase 3.5 implementation-first policy, runtime and integration checks remain deferred to stabilization:
- Desktop split layout transitions across `1060px` workspace boundary with expanded vs collapsed sidebar.
- Intermediate/mobile modal document sheet (`MobileBottomSheet`) and nested `evidence`/`review` surface roundtrips.
- Persistent composer DOM identity, focus, cursor preservation, and IME behavior when toggling the Living Document.
- Interactive narrative editing conflict simulation, source-to-conversation scrolling (`View in conversation`), Brass Thread geometry timing, and `prefers-reduced-motion` runtime toggle.
- Evidence preview ownership under interactive upload/replace/remove, raw browser storage checks, connected backend flows, and landing-page runtime regression.

---

## 21. Implementation Checkpoint
- **Implementation Commit:** `3c4f517bd86de22ee40225bdc96c58d3e82adafd` on branch `Frontend` (`feat(citizen): implement Phase 3.5 living document workspace`, 16 files changed; no remote push).
- **Documentation Hash Follow-up:** Recorded verbatim in the immediate follow-up commit on `Frontend`.

---

## 22. Readiness Verdict for Phase 3.6
- **Verdict:** **`IMPLEMENTATION READY FOR PHASE 3.6`**
  - Phase 3.5 (`3.5A`–`3.5E`) is complete in implementation and verified by `tsc --noEmit` (exit `0`) and `vite build` (exit `0`) with unified single-draft ownership, invariant composer mounting, honest unavailable-backend disclosures, and complete `en`/`hi`/`mr` localization. Runtime regression verification and live backend connectivity remain deferred rather than claimed as runtime-verified.
