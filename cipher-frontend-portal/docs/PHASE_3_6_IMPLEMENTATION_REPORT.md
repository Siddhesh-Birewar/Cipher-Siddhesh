# CIPHER — Phase 3.6 Implementation Report (`Evidence Convergence`)

## 1. Executive Summary
Phase 3.6 (`3.6A`–`3.6E`) unifies evidence management across the CIPHER Citizen Portal (`src/citizen/**`) around a single authoritative resource model in `CitizenDraftContext`, transforms the contextual evidence panel into a refined **Evidence Studio** with safe format-appropriate local previews, statement/grievance associations, identity-based replacement lineage, and optional bounded Web Crypto SHA-256 inspection, connects composer/message/document/review entry points, extends **The Brass Thread** procedural animation for **Evidence Convergence**, and fixes Phase 3.5 narrative-vs-review provenance copy while keeping Track B backend integrations cleanly separated and honestly unavailable.

---

## 2. Repository Baseline
- **Active Branch:** `Frontend`
- **Starting Commit:** `de13f8a56f0e6be6b8d3586357ee41ca337495c2` (`docs(citizen): record Phase 3.5 commit hash`, following `3c4f517bd86de22ee40225bdc96c58d3e82adafd` `feat(citizen): implement Phase 3.5 living document workspace`)
- **Preexisting Working Tree:** Clean
- **Protected Scope Maintained:** Zero changes to `src/landing/**`, `src/assets/landing/**`, `src/App.tsx`, `src/index.css`, `src/components/BrandMark.tsx`, `src/components/ArchitecturalLattice.tsx`, `package.json`, `pnpm-lock.yaml`, removed officer modules, or `createUnavailableLiveServices()`.

---

## 3. Phase 3.6A Implementation — Unified Evidence Architecture
- **Separated State Dimensions (`src/citizen/domain/types.ts`):** Added `EvidenceTransferState` (`local_only`, `upload_requested`, `uploading`, `upload_acknowledged`, `upload_failed`, `upload_uncertain`), `EvidenceProcessingState` (`unavailable`..`processing_uncertain`), `fileLastModified`, multi-statement `linkedStatementIds: string[]`, `associatedWithGrievance: boolean`, and `EvidenceReplacementRecord[]`.
- **Single-Source Ownership & Resource Cleanup (`CitizenDraftContext.tsx`):** Maintains real `File` references strictly inside `fileMapRef` in tab memory (cleared on remove, replace, `discardDraft`, and provider unmount), sharing `previewUrl` object URLs cleanly via `useObjectUrls` without duplicating URLs or retaining superseded file bytes.
- **Atomic Operations & Selectors (`evidenceSelectors.ts`):** Extracted `getUncommittedComposerAttachments`, `getAttachmentsForStatement`, `isSafePlainTextAttachment`, and `getStatementNumbersForAttachment`; association toggles, descriptions, replacements, and removals update both attachments and statement references atomically with `reviewRevision` bumps.

---

## 4. Phase 3.6B Implementation — Contextual Evidence Studio
- **Unified Contextual Entry (`ContextualSurfaceContext.tsx`, `ContextualSurfaceHost.tsx`, `EvidenceSurface.tsx`):** Added `selectedAttachmentId` coordination so clicking any composer chip, citizen message pill, Living Document evidence row, or Review row opens the same studio pre-selected to that attachment (`max-w-[720px]` desktop / `MobileBottomSheet` mobile, no nested dialogs).
- **Safe Previews (`EvidencePreviewPane.tsx`):**
  - Photos: fit + `100%`–`250%` zoom controls + decode-error fallback.
  - Audio & Video: native HTML media controls (`preload="metadata"`, zero autoplay) + error fallback.
  - PDFs: `<object type="application/pdf">` with metadata-only fallback.
  - Plain text (`.txt` / `text/plain`): bounded `32 KiB` async slice (`readAttachmentTextPreview`) rendered via safe `<pre>` with truncation notice.
  - Other accepted documents (`.doc`/`.docx`): honest `"An inline preview is not available for this file type."` metadata view.
- **Metadata, Description & Associations:** Explicitly distinguishes draft `selectedAt` from browser `fileLastModified`, uses buffered description Save/Cancel (trimmed comparisons preventing no-op revision bumps), supports grievance-level & multi-statement checkboxes, and guards linked/confirmed removals via `ConfirmDialog`.

---

## 5. Phase 3.6C Implementation — Evidence Convergence Motion
- **Brass Thread Extension (`BrassThreadOverlay.tsx`, `LivingDocumentContext.tsx`):** Extended `DraftDocumentUpdateEvent` and `BrassThreadTrigger` with optional `attachmentId`. On genuine evidence additions, links, or replacements, `BrassThreadOverlay` resolves `[data-evidence-anchor]` (falling back to `#citizen-unified-composer` or `[data-citizen-statement-id]`) -> `[data-document-evidence-row]` (falling back to `[data-document-section="evidence"]`).
- **Safety & Reduced Motion:** Single `getBoundingClientRect()` measurement per event ID, strict offscreen/collapsed/overlay omission without scrolling the user away, `lastProcessedEventIdRef` anti-replay protection, and automatic omission under `prefers-reduced-motion`.

---

## 6. Phase 3.6D Implementation — Provenance & Integrity
- **Corrected Statement Inclusion Labels (`citizenCopy.ts`):** Separated narrative incorporation from review confirmation (`document.incorporatedBadge`: `"Included in narrative"` across `en`/`hi`/`mr`; `review.includedReviewedBadge`: `"Included in summary"`).
- **Identity-Based Replacement Lineage:** `replaceEvidenceFile` validates the replacement before touching state, records `EvidenceReplacementRecord` (`previousAttachmentId`, `previousFileName`, `previousSizeBytes`, `replacedAt`, `successorAttachmentId`, `previousSha256`), resets stale descriptions cleanly by default, and renders collapsible `"Local replacement history"`.
- **Optional Bounded SHA-256 (`computeAttachmentSha256`):** Native Web Crypto calculation invoked strictly on explicit citizen request (`<= 25 MiB` guard to avoid full-buffer OOM on large media), guarded by `draftGenerationRef`, does not invalidate `reviewRevision`, and states clearly that checksums identify file bytes rather than authenticity or origin.
- **Draft Export (`validation.ts`):** `buildUnregisteredDraftExportText` includes actual byte size, MIME type, statement associations (`Statement #N`), citizen notes, and `NOT UPLOADED` status without internal object URLs or raw file bytes.

---

## 7. Phase 3.6E Implementation — Backend Intelligence Readiness
- Preserves `createUnavailableLiveServices()` with zero invented URLs, mock responses, fake upload progress, or client OCR.
- `transferState` and `processingState` provide typed frontend state dimensions prepared for future verified contract mapping (`PHASE_3_6_EVIDENCE_INTEGRATION_MATRIX.md` + `E1`–`E5` in `CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md`).

---

## 8. Privacy & Resource Ownership
- Sensitive `File` blobs, `previewUrl`s, SHA-256 digests, descriptions, and text slices remain strictly in React/tab memory (zero `localStorage`, `sessionStorage`, `IndexedDB`, cookie, URL, or remote processing). Replaced and discarded resources revoke object URLs and delete `fileMapRef` references immediately.

---

## 9. Localization & Accessibility
- Added complete `en`, `hi`, and `mr` translations in `src/citizen/i18n/citizenCopy.ts` for all Evidence Studio headings, zoom/preview fallbacks, metadata labels, SHA-256 disclosures, description controls, association checkboxes, replacement history, and removal confirmation.
- Maintained accessible sibling `<button>` interaction targets (`ConversationAttachment`, `CitizenMessage`, `EvidenceSurface`, `LivingDocumentPanel`, `ReviewSurface`), focus restoration via `ContextualSurfaceContext`, native media controls, and `ConfirmDialog` alerts.

---

## 10. Changed-File Summary
- **Created:**
  - `src/citizen/evidence/evidenceSelectors.ts` — Pure statement/attachment/text selectors
  - `src/citizen/evidence/EvidencePreviewPane.tsx` — Lazy safe multi-format local previewer
  - `docs/PHASE_3_6_EVIDENCE_INTEGRATION_MATRIX.md` — Track B capability & blocker matrix
  - `docs/PHASE_3_6_IMPLEMENTATION_REPORT.md` — Implementation report
- **Modified:**
  - `src/citizen/domain/types.ts` — `EvidenceTransferState`, `EvidenceProcessingState`, `EvidenceReplacementRecord`, extended `LocalEvidenceAttachment` & `DraftDocumentUpdateEvent`
  - `src/citizen/domain/validation.ts` — Enriched local draft export evidence metadata
  - `src/citizen/state/CitizenDraftContext.tsx` — `fileMapRef`, atomic association mutations, identity replacement lineage, bounded `readAttachmentTextPreview` & `computeAttachmentSha256`
  - `src/citizen/contextual/ContextualSurfaceContext.tsx` — `selectedAttachmentId` routing
  - `src/citizen/contextual/ContextualSurfaceHost.tsx` — `max-w-[720px]` studio width
  - `src/citizen/contextual/EvidenceSurface.tsx` — Unified Contextual Evidence Studio
  - `src/citizen/contextual/ReviewSurface.tsx` — Interactive Section `03` evidence rows
  - `src/citizen/conversation/ConversationAttachment.tsx`, `ConversationComposer.tsx`, `CitizenMessage.tsx`, `ConversationViewport.tsx` — Interactive studio entry points & `[data-evidence-anchor]` convergence tags
  - `src/citizen/document/documentTypes.ts`, `documentSelectors.ts`, `LivingDocumentContext.tsx`, `BrassThreadOverlay.tsx`, `LivingDocumentPanel.tsx` — `[data-document-evidence-row]` inspection & Brass Thread convergence
  - `src/citizen/i18n/citizenCopy.ts` — Fixed inclusion labels & added full `en`/`hi`/`mr` Evidence Studio copy
  - `docs/CIPHER_CITIZEN_DESIGN_SYSTEM.md` (Section 14) & `docs/CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md` (`E1`–`E5`)

---

## 11. Protected Scope
- Zero modifications outside `src/citizen/**` and `docs/**`. Landing page (`src/landing/**`), WebGL canvas bundle (`CinematicCanvas` `269.93 kB` gz), `BrandMark.tsx`, root styling, package manifests, and deleted officer paths remain untouched.

---

## 12. Build Status
- `npm run typecheck` (`tsc --noEmit`): Exit `0` (`0` errors)
- `npm run build` (`vite build` v8.4.0): Exit `0` (`2.24s`)
  - `dist/assets/CitizenApp-Oil1OyBw.js`: `283.98 kB` (`64.69 kB` gzip)
  - `dist/assets/CitizenApp-j_5wILC5.css`: `7.77 kB` (`1.90 kB` gzip)
  - `dist/assets/index-JqWCw4Df.js`: `544.59 kB` (`162.88 kB` gzip)
  - `dist/assets/CinematicCanvas-BMq3zyu7.js`: `999.63 kB` (`269.93 kB` gzip — isolated)

---

## 13. Deferred Verification
Comprehensive runtime browser/device verification is intentionally deferred under implementation-first policy:
- Live Chromium interactions across photo zoom, video/audio playback, `<object>` PDF preview, `32 KiB` `.txt` slicing, `.docx` metadata fallback, Web Crypto SHA-256 checks (`<= 25 MiB` vs `> 25 MiB`), statement association toggles, buffered description Save/Cancel, identity replacement lineage, removal confirmation, Brass Thread evidence convergence animation, reduced-motion toggles, and mobile sheet layouts.
- Connected backend upload, malware scan, OCR/extraction, and reconciliation verification.

---

## 14. Remaining Limitations
- All server evidence operations remain disconnected (`unavailableServices.ts`) awaiting verified backend schemas (`E1`–`E5`).
- Client SHA-256 intentionally caps computation at `25 MiB` because native `SubtleCrypto.digest` requires buffering input bytes in memory.
- Superseded file bytes are not retained post-replacement (only identity/name/size/optional-SHA-256 history records).

---

## 15. Implementation Checkpoint
- **Implementation Commit:** `42afa8db0c13b044252f32e19eef3bd251c13bbd` on branch `Frontend` (`feat(citizen): implement Phase 3.6 evidence convergence`, 23 files changed; no remote push).
- **Documentation Hash Follow-up:** Recorded verbatim in the immediate follow-up commit on `Frontend`.

---

## 16. Readiness Verdict
- **Track A Verdict:** **`IMPLEMENTATION READY`**
- **Track B Verdict:** **`READY FOR VERIFIED CONTRACTS`**
- **Overall Phase Verdict:** **`Phase 3.6 — Implementation ready for Phase 3.7.`**
  - Frontend-independent Evidence Convergence architecture, Contextual Evidence Studio, convergence animation, provenance fixes, `en`/`hi`/`mr` localization, `tsc --noEmit`, and `vite build` are complete. Runtime regression testing and live backend integration remain deferred.
