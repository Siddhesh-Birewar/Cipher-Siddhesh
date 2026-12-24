# CIPHER — Phase 3.4.1 Implementation Report (`Conversational Integrity`)

## 1. Starting Checkpoint & Scope
- **Branch:** `Frontend`
- **Starting Commit:** `76506920b73d31b5ec816a1419bd844451795a06` (`docs(citizen): record Phase 3.4 implementation commit hash`, following `f03c6d414b717ed57f33489373e78616201bab3b` `feat(citizen): implement Phase 3.4 conversational intelligence`)
- **Working Tree at Start:** Clean
- **Protected Scope Maintained:** Zero edits to `src/landing/**`, `src/assets/landing/**`, `src/App.tsx`, `src/index.css`, `src/components/BrandMark.tsx`, `src/components/ArchitecturalLattice.tsx`, `package.json`, `pnpm-lock.yaml`, removed officer modules, or `createUnavailableLiveServices()`.

---

## 2. Summary of Implemented Corrections (`3.4.1A`–`3.4.1E`)
Resolved remaining localization gaps, mobile touch-target sizing, attachment replacement/removal ownership invariants, deterministic review confirmation invalidation, voice late-permission and transcript-provenance tracking, uncertain vs failed outcome classification, `beforeunload` unsent-composer dirty state, and stale async registration protection strictly within `src/citizen/**`.

---

## 3. Localization Changes (`3.4.1A`)
- Extended `CitizenPortalCopy` (`src/citizen/i18n/citizenCopy.ts`) with full `en`, `hi`, and `mr` dictionaries for `review`, `evidence`, and `voice` sub-trees plus localized ARIA/history keys (`citizenStatementAria`, `conversationLogAria`, `removedAttachmentLabel`).
- Updated `src/citizen/contextual/ReviewSurface.tsx` to source all section headings (`01`–`04`), status panels, action buttons (`Export`, `Discard`, `Close`, `Save`, `Cancel`, `Append`), confirmation validation hints, and confirmation-invalidation notices from `CITIZEN_COPY[language].review` without translating user content, filenames, or draft/correlation IDs.
- Updated `src/citizen/contextual/EvidenceSurface.tsx` and `src/citizen/contextual/VoiceSurface.tsx` to consume `CITIZEN_COPY[language].evidence` and `CITIZEN_COPY[language].voice` consistently across `en`, `hi`, and `mr`.
- Localized `aria-label` attributes in `CitizenMessage.tsx` and `ConversationViewport.tsx`.
- **Language Continuity:** Confirmation state lives in `CitizenDraftContext` (`confirmedReviewRevision`), so toggling `en` <-> `hi` <-> `mr` preserves draft text, statements, files, voice transcripts, and confirmation state.

---

## 4. Interaction-Sizing Changes (`3.4.1A`)
- Updated `src/citizen/navigation/CitizenUtilityHeader.tsx`:
  - Enlarged mobile draft-review trigger to `min-w-[44px] min-h-[44px] justify-center` (resolving the `36 × 38` CSS px `320px` icon-only control).
  - Aligned mobile brand-home button and language selector button inside `h-14` (`56px`) header to `min-h-[44px]`.

---

## 5. Attachment Ownership Corrections (`3.4.1B`)
- **Replacement Identity & Association (`replaceEvidenceFile` in `CitizenDraftContext.tsx`):**
  - Validates the candidate `File` first via `validateEvidenceFile(file)`; invalid files return immediately without modifying `attachments`, `messages`, object URLs, or `reviewRevision`.
  - Generates a fresh `LocalAttachmentId`, allocates the new `blob:` preview URL before revoking the old `localAttachmentId`, preserves `linkedStatementId` / `citizenDescription`, and remaps `linkedAttachmentIds` on any owning `IntakeMessage` to the new identity.
- **Statement-Linked Removal (`removeEvidenceFile` in `CitizenDraftContext.tsx`, `types.ts`, `CitizenMessage.tsx`):**
  - Revokes object URLs and removes the attachment while keeping original citizen statement text, timestamp, language, and chronology untouched.
  - Records removed filenames on `IntakeMessage.removedAttachmentNames` (no retained `File` bytes) and renders a muted localized `removedAttachmentLabel` line on `CitizenMessage`.
- **Ownership Clarity (`EvidenceSurface.tsx`):** Displays `linkedToStatementBadge` vs `localOnlyBadge` for staged vs statement-linked local files.

---

## 6. Review Confirmation & Narrative Preservation (`3.4.1B`)
- Replaced local `useState(false)` confirmation state in `ReviewSurface.tsx` with `reviewRevision`, `isReviewConfirmed`, `wasConfirmationInvalidated`, and `setReviewConfirmed` inside `CitizenDraftContext.tsx`.
- Material changes (`updateDraftField` text change, `updateContactPreferences` diff, `sendIntakeMessage`, `appendStatementToDescription`, `applyReviewedVoiceTranscript`, `addEvidenceFiles`, validated `replaceEvidenceFile`, `removeEvidenceFile`, `updateAttachmentDescription` diff) increment `reviewRevision`, invalidate any prior `confirmedReviewRevision`, and surface `confirmationInvalidatedNotice` inside `ReviewSurface.tsx`.
- Non-material changes (UI language switches, failed file replacement, panel open/close, sidebar toggle, `markAllStatementsReviewed`) preserve existing confirmation. Manually edited incident summaries remain preserved when new statements are appended.

---

## 7. Voice Lifecycle & Transcript Provenance (`3.4.1C`)
- Added `attemptIdRef` generation guards inside `src/citizen/hooks/useAudioRecorder.ts` so late-resolving `navigator.mediaDevices.getUserMedia` calls or late `recorder.onstop` callbacks after unmount/reset immediately stop acquired `MediaStream` tracks without creating orphan recordings or mutating state.
- Exported `TranscriptOrigin = 'none' | 'browser_speech' | 'citizen_corrected' | 'manual'`: editing text initially populated by Web Speech sets `'citizen_corrected'` cleanly instead of misrepresenting edited text as untouched `'browser_speech'` or `'manual'`.
- Detached `recognitionRef.current.onresult` / `onerror` handlers prior to `stop()` during pause and cleanup.

---

## 8. Conversation-State & Resilience Corrections (`3.4.1D`)
- Updated `sendIntakeMessage` in `CitizenDraftContext.tsx` so `network`, `timeout`, `uncertain`, and `malformed_response` errors map to `'uncertain'` rather than `'failed'` (preventing false certainty that the server rejected a dispatched message).
- Added `draftGenerationRef` guard and normalized error classification (`timeout | network | malformed_response | uncertain` -> `submission_outcome_unknown` / `uncertain`) inside `submitConfirmedDraft`.

---

## 9. Privacy & Draft-Handling Corrections (`3.4.1D`)
- Synced `hasUnsentComposerText` from `ConversationalShell.tsx` into `CitizenDraftContext.tsx` so unsent composer text participates in `isDraftDirty` (`beforeunload` reload warning) and clears cleanly inside `discardDraft`.
- Zero `localStorage`, `sessionStorage`, IndexedDB, or cookie draft persistence added; tab-memory disclosures remain accurate across `en`, `hi`, and `mr`.

---

## 10. Exact Changed-File Inventory
- Modified:
  - `src/citizen/domain/types.ts`
  - `src/citizen/state/CitizenDraftContext.tsx`
  - `src/citizen/layouts/ConversationalShell.tsx`
  - `src/citizen/hooks/useAudioRecorder.ts`
  - `src/citizen/i18n/citizenCopy.ts`
  - `src/citizen/navigation/CitizenUtilityHeader.tsx`
  - `src/citizen/contextual/ReviewSurface.tsx`
  - `src/citizen/contextual/EvidenceSurface.tsx`
  - `src/citizen/contextual/VoiceSurface.tsx`
  - `src/citizen/conversation/CitizenMessage.tsx`
  - `src/citizen/conversation/ConversationViewport.tsx`
- Created:
  - `docs/PHASE_3_4_1_IMPLEMENTATION_REPORT.md`

*(Design-system and backend-contract documents required no changes because zero visual rules or backend interface contracts changed.)*

---

## 11. TypeScript Validation Result
- Command: `npm run typecheck` (`tsc --noEmit`)
- Exit Code: `0` (`0` errors)

---

## 12. Production Build Result
- Command: `npm run build` (`vite build` v8.4.0)
- Exit Code: `0` (`2.54s`)
- Key Outputs Observed:
  - `dist/assets/CitizenApp-DWkr6yHe.js`: `210.11 kB` (`48.52 kB` gzip)
  - `dist/assets/CitizenApp-j_5wILC5.css`: `7.77 kB` (`1.90 kB` gzip)
  - `dist/assets/index-CDZziIJX.js`: `544.59 kB` (`162.88 kB` gzip)
  - `dist/assets/CinematicCanvas-B7hlFls7.js`: `999.63 kB` (`269.93 kB` gzip — isolated)

---

## 13. Known Remaining Defects & Blockers
- **Track B Backend Blockers:** All server operations (`OP-01`–`OP-20` in `docs/PHASE_3_4_BACKEND_INTEGRATION_MATRIX.md`) remain intentionally unimplemented (`createUnavailableLiveServices()`) until backend endpoints and wire contracts are delivered.
- No critical unresolved frontend privacy, ownership, or review-integrity defects remain in code inspection.

---

## 14. Deferred Runtime Verification
Per Phase 3.4.1 implementation-first policy, runtime and hardware verification is deferred to stabilization/integration:
- Live Chrome verification of translated `ReviewSurface` / `EvidenceSurface` / `VoiceSurface` strings and `44 × 44` header hit targets.
- Interactive file upload, statement-linked file replacement/removal, and `50 MiB` boundary file testing (previously blocked by browser sandbox `UPLOAD_NEEDS_PERMISSION` & `10 MiB` virtual limit).
- Physical microphone permission denial, late-permission resolution race under slow OS prompt, audible `<audio>` playback, and Web Speech `'citizen_corrected'` DOM transitions.
- Native OS IME composition, physical mobile keyboards, raw `localStorage`/`sessionStorage` enumeration, reduced-motion dynamic toggle, and landing-page runtime regression checks.
- Connected backend roundtrip (`'sending'`, `'uncertain'`, `'failed'`, `'completed'`, authoritative submission).

---

## 15. Implementation Checkpoint
- **Implementation Commit:** `1c62cb33400468aa22c3e6021a526f395e11e836` on branch `Frontend` (`fix(citizen): resolve Phase 3.4 conversational integrity gaps`, 12 files changed; no remote push).
- **Documentation Hash Follow-up:** Recorded verbatim in the immediate follow-up commit on `Frontend`.

---

## 16. Readiness Verdict for Phase 3.5
- **Verdict:** **`IMPLEMENTATION READY FOR PHASE 3.5`**
  - All Phase 3.4.1 code corrections compile (`tsc --noEmit` exit `0`) and bundle (`vite build` exit `0`) cleanly with coherent attachment ownership, deterministic review invalidation, hardened voice/async lifecycle guards, complete `en`/`hi`/`mr` copy, and `>= 44 × 44` header controls. Runtime regression testing and backend connectivity checks remain deferred and honestly unavailable rather than claimed as live-verified.
