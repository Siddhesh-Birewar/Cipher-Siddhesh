# CIPHER — Citizen Portal Design System
## Visual & Interaction Architecture Reference (Phases 3.2–3.12)

> **Scope:** Strictly scoped under `.cipher-citizen` (`src/citizen/styles/`). Never modify global `src/index.css` or Landing Page (`src/landing/`) styles to serve Citizen Portal components.

---

## 1. Creative Direction — "CIPHER: The Living Grievance"

The Citizen Portal extends the institutional dignity and visual precision of the CIPHER landing page into a working public-service application built around three cohesive modes under one unified token system:

1. **Editorial** (`CitizenHomePage`, `HelpPage`, `ProfilePage`): Asymmetric civic balance, `EditorialArrival` typography, restrained `ArchitecturalMarks`, comfortable `720px` reading measure.
2. **Immersive** (`IntakeMethodPage`, `ConversationalIntakePage`, `VoiceIntakePage`, `EvidencePage`, `ReviewAndRegisterPage`): Focused reporting canvas (`max-w-[1400px]`), contextual workflow rail, distraction-free inputs, minimal footer.
3. **Operational** (`GrievancesPage`, `NotificationsPage`, future Case Workspaces): Wide structured alignment (`max-w-[1480px]`), clear state panels, scannable record rows without SaaS dashboard clutter.

---

## 2. Semantic Color Tokens (`src/citizen/styles/citizen-tokens.css`)

| Role | Token | Value | Usage & Contrast Guidance |
|---|---|---|---|
| Canvas (Level 0) | `--citizen-canvas` | `#F8F7F3` | Primary warm ivory background |
| Surface (Level 1) | `--citizen-surface` | `#FDFCF9` | Information panels, cards, workflow rail |
| Surface White (Level 2) | `--citizen-surface-pure` | `#FFFFFF` | Focused inputs, dialogs, active controls |
| Surface Muted | `--citizen-surface-muted` | `#F0EDE6` | Subtle hover fills and secondary chips |
| Stone | `--citizen-stone` | `#EAE6DE` | Citizen chat bubbles, active drawer highlight |
| Navy Primary | `--citizen-navy` | `#17283E` | Primary actions, headings, focus outlines |
| Navy Hover / Deep | `--citizen-navy-hover` / `--citizen-navy-deep` | `#1F3552` / `#101D2C` | Interactive states and modal backdrop |
| Text Secondary | `--citizen-text-secondary` | `#536170` | Body descriptions (~6.3:1 on ivory) |
| Text Muted | `--citizen-text-muted` | `#5C6778` | Timestamps & metadata (~5.4:1 on ivory/white) |
| Brand Brass (Decorative) | `--citizen-brass` | `#B38B52` | Active nav thread, stage border, fine hairlines (**never small text**) |
| Brass Text (AA) | `--citizen-brass-text` | `#7D5D2E` | Eyebrow labels & icons requiring >= 4.5:1 contrast |
| Brass Subtle / Hairline | `--citizen-brass-subtle` / `--citizen-brass-hairline` | `#F4EDE1` / `#D8BD91` | Session draft notice fill & dividers |
| Border / Strong | `--citizen-border` / `--citizen-border-strong` | `#E2DDD3` / `#B5AFA4` | Structural borders and input boundaries |
| Unavailable (Neutral) | `--citizen-unavailable-bg` / `-text` / `-border` | `#F3F0E9` / `#4B5868` / `#D4CEC3` | Disconnected services (calm neutral, **not** red error) |
| Success | `--citizen-success-bg` / `-text` / `-border` | `#EDF6F4` / `#1E6354` / `rgba(40,123,105,.30)` | Verified confirmations and confirmed fields only |
| Warning / Uncertain | `--citizen-warning-bg` / `-text` / `-border` | `#FBF5EA` / `#7D5212` / `rgba(197,138,37,.38)` | Unconfirmed items, review prompts, uncertain outcomes |
| Error / Destructive | `--citizen-error-bg` / `-text` / `-border` | `#FCF3F2` / `#9E3633` / `rgba(185,75,71,.36)` | Validation errors, discard actions, `112` ERSS callout |
| Info / Local | `--citizen-info-bg` / `-text` / `-border` | `#EFF3F7` / `#1F3552` / `rgba(23,40,62,.18)` | Local browser staging indicators |

---

## 3. Typography & Script Support (`src/citizen/styles/citizen-base.css`)

Reuses root fonts from `src/index.css` (`Manrope`, `Inter`, `IBM Plex Mono`, `Noto Sans Devanagari`):
- **Scale Tokens:** `--citizen-type-display` (`clamp(2.15rem, 3.6vw, 3.5rem)`), `--citizen-type-page` (`clamp(1.75rem, 2.5vw, 2.5rem)`), `--citizen-type-section` (`clamp(1.375rem, 1.8vw, 1.75rem)`), `--citizen-type-workspace` (`clamp(1.2rem, 1.4vw, 1.45rem)`), `--citizen-type-body` (`0.96875rem`), `--citizen-type-support` (`0.875rem`), `--citizen-type-meta` (`0.78125rem`), `--citizen-type-eyebrow` (`0.71875rem`).
- **Reading Width:** `.citizen-reading-measure` caps prose at `720px` (`--citizen-max-reading`).
- **Devanagari Rules (`:lang(hi)`, `:lang(mr)`, `.devanagari-safe`):** Resets negative tracking to `0`, expands line-height to `1.65` (`1.32` for large headings), and disables uppercase/wide tracking on `.citizen-eyebrow`.

---

## 4. Spacing, Surfaces & Containers

- **Spacing Scale:** `4px` (`--citizen-space-1`) to `96px` (`--citizen-space-24`).
- **Gutters (`.citizen-gutter`):** `16px` (`<640px`), `24px` (`>=640px`), `36px` (`>=1024px`), `52px` (`>=1440px`).
- **Surface Levels (`Surface` component):**
  - Level `0`: Flat `#F8F7F3` canvas.
  - Level `1`: `#FDFCF9` + `1px` `--citizen-border`, `12px` radius (`--citizen-radius-lg`).
  - Level `2`: `#FFFFFF` + `1px` `--citizen-border` + `--citizen-shadow-soft` (`0 2px 8px rgba(16, 29, 44, 0.04)`).
- **Overlays:** `--citizen-shadow-overlay` (`0 12px 40px rgba(16, 29, 44, 0.12)`).

---

## 5. Foundational Component Inventory (`src/citizen/components/`)

- **Actions:** `ui/Button.tsx` (`primary`, `secondary`, `tertiary`, `destructive`; sizes `sm` `38px`, `md` `44px`, `lg` `52px`), `ui/IconButton.tsx` (`44×44px` minimum, mandatory `aria-label`). **Always wrap responsive visibility toggles in parent wrappers rather than passing `hidden` alongside `inline-flex` classes.**
- **Inputs (`ui/FormFields.tsx`):** `TextField`, `TextArea`, `SelectField`, `Checkbox` — persistent `<label htmlFor>`, `text-base sm:text-sm` mobile anti-zoom, `aria-invalid`, `aria-describedby`, `role="alert"` error messaging.
- **Hierarchy & Notices (`ui/Surface.tsx`, `ui/LocalDraftNotice.tsx`):** `Surface`, `Divider` (`withAccent`), `SectionHeading`, `InlineNotice`, `LocalDraftNotice`.
- **States (`ui/StatusIndicator.tsx`, `OperationalStatePanel.tsx`):** `idle`, `loading`, `success`, `empty`, `unavailable`, `error`, `unauthenticated`, `forbidden`, `uncertain`, `info`, plus provenance tags (`citizen_provided`, `citizen_confirmed`, `unconfirmed`, `review_needed`, `local_only`).
- **Overlays (`ConfirmDialog.tsx`):** `role="alertdialog"`, `aria-modal="true"`, Escape close, Tab/Shift+Tab focus containment, initial focus on Cancel, trigger focus restoration.
- **Brand (`brand/ArchitecturalMarks.tsx`):** `ArchitecturalMarks` (Editorial corners only, `hidden lg:block`), `CitizenFingerprintAccent` (pure SVG open-arc `fingerprintPaths` reveal, zero WebGL).

---

## 6. Adaptive Shell & Layout Assignment (`src/citizen/layouts/`)

| Route | Layout Mode | Wrapper Max Width | Footer Type |
|---|---|---|---|
| `#/portal` | `editorial` | `1280px` | Full citizen footer |
| `#/portal/help`, `#/portal/profile` | `editorial` | `1280px` | Full citizen footer |
| `#/portal/intake*` | `immersive` | `1400px` | Minimal footer |
| `#/portal/grievances`, `#/portal/notifications` | `operational` | `1480px` | Full citizen footer |
| Unmatched `#/portal/*` | `error` | `720px` | Minimal footer |

- **Header (`CitizenHeader.tsx`):** Desktop `>=1024px` renders brand, 3 primary links (`Home`, `My Grievances`, `Help & Support`) with `layoutId="citizen-nav-brass-thread"`, language switcher, notification icon (`Notifications (live count unavailable)` — never `0` when unknown), profile icon, and primary CTA omitted during active intake. Below `640px`, Profile and CTA collapse cleanly into the mobile drawer so `<header>` stays within `0..289px` even at `320×568`.
- **Workflow Rail (`CitizenWorkflowNav.tsx`):** Shows `01 Method`, `02 Narrative`, `02B Voice`, `03 Evidence`, `04 Review` without artificial percentage bars or false completion states; collapses into an expandable section switcher below `640px`.

---

## 7. Procedural Motion & Accessibility Rules

- **Durations:** `80ms` (`instant`), `140ms` (`fast`), `220ms` (`standard`), `360ms` (`deliberate`), `560ms` (`editorial`), easing `cubic-bezier(0.22, 1, 0.36, 1)`.
- **Primitives (`components/motion/`):** `BrassThread` (one-shot scale reveal + diamond), `EditorialArrival` (`<560ms` intro), `RouteTransition` (CSS opacity + `6px` Y without provider remount).
- **Reduced Motion:** Both `@media (prefers-reduced-motion: reduce)` (`citizen-motion.css`) and `useCitizenReducedMotion()` disable translations, path reveals, and layout sliding while keeping content immediately visible (`opacity: 1`).
- **Voice Waveform:** Genuine Web Audio `AnalyserNode` `<canvas>` rendering in `VoiceIntakePage.tsx` stays independent of decorative motion.

---

## 8. Prohibited Patterns & Guidance for Phases 3.3–3.12 (Historical Phase 3.2 Notes)

- Never import WebGL/Three.js, `ArchitecturalLattice`, or landing-only copy into `src/citizen/`.
- Never fabricate notification counts, registration receipts, AI extractions, timelines, or demo fallbacks.
- Never mount providers inside `RouteTransition` (`key={activeRoute}`) so active drafts, audio cleanup refs, and object URLs remain stable across navigation.
- Always test narrow mobile screens down to `320×568` and all 3 supported scripts (`en`, `hi`, `mr`) after modifying any shell or page composition.

---

## 9. Phase 3.3 Amendment — "The Conversational Institution" (Supersedes Section 6 Horizontal Shell & Multi-Screen Intake)

> **Status:** Active Citizen Portal specification implemented in Phase 3.3. Replaces the Phase 3.2 horizontal top-bar shell (`CitizenHeader`), 5-step intake rail (`CitizenWorkflowNav`), multi-page intake screens (`CitizenHomePage`, `IntakeMethodPage`, `ConversationalIntakePage`, `VoiceIntakePage`, `EvidencePage`, `ReviewAndRegisterPage`), and multi-mode editorial wrapper (`CitizenLayout`, `RouteLayouts`).

### 9.1 Token & Surface Additions (`citizen-tokens.css` & `citizen-motion.css`)
- **Sidebar Surface:** `--citizen-sidebar: #F0EDE7` (`256px` expanded desktop / `68px` collapsed rail).
- **Accessible Interactive Boundary (WCAG 2.2 AA `>= 3:1`):** `--citizen-border-interactive: #8A857B` (`~3.38:1` on `#F8F7F3`, `~3.52:1` on `#FDFCF9` / `#FFFFFF`), applied to focused/editable composer & voice statement controls so interactive borders meet non-text UI contrast targets without reverting `#E2DDD3` structural dividers.
- **Radius Differentiation:** `--citizen-radius-composer: 22px`, `--citizen-radius-message: 18px`, `--citizen-radius-panel: 18px`, `--citizen-radius-sheet: 24px`.
- **Elevation:** `--citizen-composer-shadow: 0 8px 30px rgba(23, 40, 62, 0.07)` and `--citizen-panel-shadow: 0 18px 48px rgba(16, 29, 44, 0.14)` (all primary canvases & sidebars remain flat).
- **Scoped Motion Classes (`citizen-motion.css`):** `.citizen-popover-enter`, `.citizen-panel-enter`, `.citizen-sheet-enter`, `.citizen-message-enter` (`cubic-bezier(0.22, 1, 0.36, 1)`), disabled cleanly under `@media (prefers-reduced-motion: reduce)`.

### 9.2 Conversational Application Shell (`src/citizen/layouts/ConversationalShell.tsx`)
- **Viewport Frame:** `h-[100dvh] flex overflow-hidden` root shell with skip-to-main anchor and polite `aria-live` status region.
- **Persistent Collapsible Sidebar (`CitizenSidebar.tsx`):** Left-rail navigation with `CIPHER` identity return action (protected by unsaved-draft `ConfirmDialog`), collapse/expand toggle (`256px` <-> `68px`), primary `New report` button, concise links (`Home`, `My grievances`, `Updates` with no fabricated numeric badge when backend count is unavailable, `Help & support`, `Account`), quiet unavailable `Conversations` placeholder, and `tel:112` ERSS emergency guidance.
- **Mobile Navigation Drawer (`CitizenNavigationDrawer.tsx`):** Modal slide-out drawer below `1024px` (`role="dialog"`, `aria-modal="true"`, Tab/Shift+Tab trap, `Escape` close, and trigger focus restoration).
- **Minimal Utility Header (`CitizenUtilityHeader.tsx`):** `56px` top bar displaying mobile drawer toggle, contextual workspace title, `"Review draft"` trigger when local citizen input exists, and persistent `en` / `hi` / `mr` language selector.

### 9.3 Unified Home & Welcome-to-Conversation Transform (`src/citizen/conversation/`)
- **Fingerprint Arrival (`motion/FingerprintArrival.tsx`):** 10-path open-arc ridge SVG imported strictly from `src/citizen/motion/fingerprintGeometry.ts` (zero `src/landing/` imports, zero WebGL). Staggered `stroke-dashoffset` draw (`80ms–780ms`), one-shot with no ambient pulsing, static full opacity when `prefers-reduced-motion: reduce`.
- **Welcome Composition (`ConversationWelcome.tsx`):** Optical-center welcome (`78px`/`96px`/`114px` ridge mark, `"Every voice matters."`, `"Tell us what happened, in your own words."`, honest offline notice, single `#citizen-unified-composer`, 3 subtle links, `"You review your report before submitting it."`) fitting inside `1440×900` without fold clipping.
- **Unified Composer (`ConversationComposer.tsx`):** Shared single `<textarea id="citizen-unified-composer">` autosized cleanly up to `200px`, IME `isComposing` guard, Enter-to-submit on desktop (`Shift+Enter` newline) without stray trailing newlines, `(hover: none) and (pointer: coarse)` mobile newline support, inline attachment chips, `+` attachment trigger, `Mic` trigger, and `ArrowUp` send control.
- **Seamless Layout Transform (`ConversationWorkspace.tsx`):** Wrapped in Motion `LayoutGroup` (`motion.div layout="position" layoutId="citizen-unified-composer-shell"`, `0.52s`, `0s` reduced motion) so transitioning from Welcome to `ConversationViewport` preserves draft state and textarea continuity while smoothly anchoring the composer at the bottom of the `780px` reading column.

### 9.4 Contextual Surface Architecture (`src/citizen/contextual/`)
- **Single Active Surface Rule (`ContextualSurfaceContext.tsx` + `ContextualSurfaceHost.tsx`):** Enforces at most one contextual tool open (`attachment-menu` | `voice` | `evidence` | `review`) and automatically closes surfaces on non-conversation hash navigation.
- **Anchored Popover (`AttachmentMenu.tsx`):** Composer-anchored menu (`Add files`, `Add images`, `Record voice`) with `ArrowUp`/`ArrowDown`/`Escape` navigation.
- **Responsive Panel / Sheet (`FloatingSurface.tsx` + `MobileBottomSheet.tsx`):** Renders non-modal floating tool panels (`max-h-[70dvh]`) or centered Review modals on `>= 768px`, adapting seamlessly into `24px` top-radius `MobileBottomSheet` dialogs below `768px`.
- **Embedded Tools:** `VoiceSurface.tsx` (genuine MediaRecorder + `AnalyserNode`, `#voice-transcript-confirm` checkbox + `#voice-transcript-submit` button, mic cleanup on unmount), `EvidenceSurface.tsx` (local MIME/extension validation, preview URLs, replace/remove), and `ReviewSurface.tsx` (chronological citizen statements, local `.txt` export, disabled `"Submission Unavailable (No Backend)"`, discard guard).

---

## 10. Phase 3.3.1 Refinement — "The Quiet Intelligence" (Active Specification)

> **Status:** Active visual refinement layer built directly on the Phase 3.3 conversational architecture. Retires the temporary standalone fingerprint centerpiece and replaces it with the authoritative 6-path `CipherLogoMark` architectural emblem (`viewBox="0 0 44 44"`), subtle workspace lighting, persistent DOM-slot composer identity, amplitude-driven voice concentric rings, and divider-based editorial supporting pages.

### 10.1 Architectural Canvas & Surface Refinement (`citizen-tokens.css` & `citizen-base.css`)
- **Sidebar Surface (`--citizen-sidebar`):** `#EDE9E0` architectural stone paired with `#E2DDD3` vertical hairline divider.
- **Architectural Lighting (`.cipher-citizen-canvas`):** Radial ivory highlight `--citizen-canvas-lighting` (`ellipse 85% 65% at 50% 18%`, `rgba(255,254,250,0.72)` to transparent) layered smoothly over `#F8F7F3` canvas without patterns, particles, or colorful gradients.
- **Composer Focus Elevation:** `--citizen-composer-focus-shadow: 0 12px 36px rgba(23, 40, 62, 0.10)` paired with `#17283E` border and subtle brass focus ring (`rgba(179,139,82,0.35)`), `--citizen-radius-composer: 24px`.

### 10.2 Authentic Original CIPHER Emblem System (`src/citizen/brand/CipherEmblem.tsx`)
- **Preserved Authoritative Geometry:** Reproduces the exact 6 SVG paths (`CIPHER_SHIELD_PATH`, `CIPHER_JAALI_INNER_PATH`, `CIPHER_ARCH_OUTER_PATH`, `CIPHER_ARCH_MIDDLE_PATH`, `CIPHER_ARCH_INNER_PATH`, `CIPHER_CROWN_DIAMOND_PATH`, `viewBox="0 0 44 44"`) from `src/components/BrandMark.tsx` (`CipherLogoMark`).
- **Four Controlled Applications:**
  1. `CipherEmblemArrival` on Welcome (`62px` mobile / `90px` short desktop / `104–126px` tall desktop) with one-shot **Architectural Assembly** (`80ms–900ms`, zero loop, immediate under reduced motion).
  2. `CipherEmblemWatermark` background outline (`340–600px`, `aria-hidden="true"`, `pointer-events-none`) at `0.045` opacity on Welcome, dimming calmly to `0.016` (`quiet={true}`) during active conversation.
  3. Sidebar Brand (`CitizenSidebar.tsx`): Expanded `CipherLogoMark` (`30px`) + `CIPHER` / `Citizen Portal` caption, and collapsed `68px` rail retaining `CipherLogoMark` (`24px`) + `tel:112` emergency access. Active navigation renders a sliding `2px` brass indicator (`layoutId="citizen-sidebar-brass-indicator"`).
  4. Genuine Backend Assistant Identity (`AssistantMessage.tsx`): `CipherLogoMark` (`26px`) rendered only beside authentic backend replies.

### 10.3 Persistent DOM-Slot Composer & Contextual Refinement
- **Single Invariant Fiber (`ConversationWorkspace.tsx`):** `ConversationComposer` occupies one constant JSX tree slot (`key="persistent-composer-slot"`) across Welcome and Active modes so `<textarea id="citizen-unified-composer">` never unmounts across the Welcome-to-Conversation transition, while mobile/short-screen Welcome uses `mt-auto` + compact `62px` emblem sizing so `320×568` and `1366×768` remain unclipped with clear spacing above the composer.
- **Voice Instrument (`VoiceSurface.tsx` — `"Speak freely."`):** Concentric rings surrounding the central mic control animate strictly from genuine Web Audio `AnalyserNode` RMS energy (`1.00–1.085` scale cap during `recording`, static when `idle`/`paused`/`review` or reduced motion) alongside rounded real-time waveform bars.
- **Editorial Supporting Pages (`HelpPage.tsx`, `ProfilePage.tsx`, `GrievancesPage.tsx`, `NotificationsPage.tsx`):** Shared `EditorialArrival` display headers, accessible accordion FAQ disclosures (`HelpPage`), and horizontal `#E2DDD3` dividers replacing stacked generic boxes.

---

## 11. Phase 3.3.2 Amendment — "Architectural Precision" (Visual Freeze Specification)

> **Status:** Active frozen design specification built atop Sections 9 and 10. All historical Phase 3.2 horizontal headers, workflow rails, separate intake-method screens, and Phase 3.3 standalone fingerprint centerpieces remain superseded.

### 11.1 Welcome Scale, Typography & Optical Hierarchy (`CipherEmblem.tsx`, `ConversationWelcome.tsx`)
- **Emblem Scale (`CipherEmblemArrival`, verbatim 6-path `CipherLogoMark`):** `62px` mobile (`<640px`), `88px` very short viewports (`max-height: 700px`), `112px` tablet / short desktop (`max-height: 800px`), `136px` standard desktop (`>=1024px`), `152px` large desktop (`>=1536px`).
- **Display Typography:** `26px` mobile (`<640px`), `46px` tablet/short desktop, `52px` standard desktop, `58px` large desktop (`font-semibold`, `leading-[1.12]`, `-0.024em` tracking on English, `.devanagari-safe` zero tracking on `hi`/`mr`). English eyebrow tracking `0.18em`.
- **Availability Disclosure:** Placed cleanly below the Welcome composer inside `ConversationWelcomeFooter` (`Local drafting available · Submission unavailable`) so the Emblem -> Eyebrow -> Headline -> Subtitle -> Composer visual flow remains uninterrupted.

### 11.2 Atmospheric Depth & Unified Focus Boundary (`citizen-tokens.css`, `citizen-base.css`, `ConversationComposer.tsx`)
- **Canvas Lighting:** `--citizen-canvas-lighting` refined to `radial-gradient(ellipse 82% 62% at 50% 16%, rgba(255,254,249,0.84) 0%, rgba(248,247,243,0.28) 58%, rgba(238,234,224,0.32) 100%)`.
- **Watermark (`CipherEmblemWatermark`):** `0.064` opacity on Welcome receding to `0.014` (`quiet={true}`) in Active Conversation (`320–700px`, `aria-hidden="true"`, `pointer-events-none`).
- **Single Coherent Composer Focus:** `#citizen-unified-composer` applies `.citizen-composer-input` (`outline: none` on focus/focus-visible) so the outer `<form>` container (`focus-within:border-[var(--citizen-navy)] focus-within:ring-[3px] focus-within:ring-[var(--citizen-brass)]/40`) renders one crisp architectural focus boundary while `+`, `Mic`, and `Send` preserve native `:focus-visible` outlines.
- **Width Alignment:** Composer and `ConversationViewport` align cleanly at `max-w-[840px] 2xl:max-w-[880px]`; Welcome composer resting textarea `min-h-[74px]` (`52px` active/mobile).

### 11.3 Sidebar, Notice & Document-Oriented Review (`CitizenSidebar.tsx`, `ConversationNotice.tsx`, `ReviewSurface.tsx`)
- **Sidebar (`256px` / `68px` rail):** `68px` brand strip with `34px` expanded (`26px` collapsed) `CipherLogoMark`, `17px` `CIPHER` wordmark + `Citizen Portal` caption, `46px` `New report` CTA, localized `Workspace` section label, and a compact hairline-separated single-line unavailable `Conversations` note.
- **Operational Notice:** `ConversationNotice.tsx` uses `#FDFCF9` (`--citizen-surface`) + `1px` `--citizen-border`, clearly distinct from AI agent responses.
- **Document Review (`ReviewSurface.tsx` inside `max-w-[820px]` dialog):** Readable `680px` internal measure structured into 4 hairline-divided sections (`01 · YOUR GRIEVANCE`, `02 · YOUR ORIGINAL STATEMENTS`, `03 · SUPPORTING INFORMATION`, `04 · REVIEW AND CONFIRMATION`) preserving every statement, warning, `.txt` export, and offline submission safeguard.

---

## 12. Phase 3.4 Conversational Intelligence Refinements (`Track A`)

Phase 3.4 extends behavior strictly inside the frozen Phase 3.3.2 visual design without altering layout proportions, typography, or color tokens:

1. **Citizen Message Operation Status & Linked Attachments (`CitizenMessage.tsx`, `ConversationComposer.tsx`):**
   - Each `CitizenMessage` renders its honest `operationStatus` pill (`Local draft` offline; `sending` / `acknowledged` / `processing` / `completed` / `failed` / `uncertain` / `cancelled_locally` strictly from verified transport events, never simulated).
   - Uncommitted files staged in the composer (`!att.linkedStatementId`) render inside `ConversationComposer.tsx` and move onto the associated `CitizenMessage` as compact non-interactive linked attachment chips upon statement dispatch.
2. **Verified Assistant Action Hints (`AssistantMessage.tsx`, `transport.ts`):**
   - `AssistantMessage` optionally renders validated citizen-triggered action hint pills filtered through `validateContextualActionHints` (`open_voice`, `open_evidence`, `open_review`, `focus_composer`), stripping unknown or markup-bearing hints.
3. **Progressive State-Driven Voice Instrument (`VoiceSurface.tsx`, `useAudioRecorder.ts`):**
   - Transitions cleanly across `idle` -> `requesting` -> `recording` / `paused` -> `finalizing` -> `review` (`recorder.onstop`-gated after non-empty `Blob`).
   - Setup controls (language selector, disclosures, opt-in browser speech option) hide once recording begins; `Pause`/`Resume` controls appear only when `MediaRecorder.prototype.pause` + `.resume` are genuinely supported by the browser.
   - Editing `#voice-transcript-editor` after checking `#voice-transcript-confirm` automatically invalidates confirmation and surfaces localized `voiceEditInvalidatedNote` guidance before re-enabling submission.
4. **Accurate Storage Disclosures & Aligned Limits (`citizenCopy.ts`, `EvidenceSurface.tsx`, `ReviewSurface.tsx`):**
   - Replaced `"browser session"` phrasing across `en`, `hi`, and `mr` with `"tab memory"` (`"Kept in tab memory only"` / `"Draft kept in memory in this tab..."`) and aligned `+` menu and `EvidenceSurface` file-limit labels to `50 MiB`.

---

## 13. Phase 3.5 — The Living Document Workspace

Phase 3.5 extends the Citizen Portal conversation with a contextual **Living Document** projection without adding a separate workflow form or replacing the unified composer:

1. **Three Presentation States (`DocumentAccessControl.tsx`, `LivingDocumentContext.tsx`, `ConversationalShell.tsx`):**
   - **Dormant:** When no genuine draft statements, narrative, attachments, or contact preferences exist, the welcome composition stays untouched and the Document toggle stays hidden.
   - **Available, Collapsed:** Once genuine content enters the draft, a compact `Document` toggle (`>= 44 × 44` CSS px hit target) appears beside `Review draft` with an unobtrusive static brass dot on unseen updates (`hasUnseenUpdate`), never auto-forcing open a side panel.
   - **Expanded (Workspace-Width Adaptive):** Measured via `ResizeObserver` on `<main>`: when workspace width `>= 1060px` (`canDockSplit`), renders an integrated non-modal `<aside>` (`380px` / `440px` at `xl` / `500px` at `2xl`) alongside the invariant conversation column (`ConversationWorkspace` + `ConversationComposer` never remount). Below `1060px`, opens inside `FloatingSurface` (`variant="modal"`, near-full mobile sheet below `768px`, single-surface coordinated).
2. **Editorial Surface Hierarchy (`LivingDocumentPanel.tsx`):**
   - Built strictly on existing palette tokens (`--citizen-surface` `#FDFCF9`, `--citizen-brass-hairline`, `--citizen-navy`, `Manrope`/`Inter`/`IBM Plex Mono`/`Noto Sans Devanagari`) across four hairline-divided sections (`01 — GRIEVANCE NARRATIVE`, `02 — ORIGINAL STATEMENTS`, `03 — SUPPORTING EVIDENCE`, `04 — REVIEW REQUIREMENTS`).
   - Displays honest draft statuses (`Local draft`, `Changes require review`, `Reviewed locally`) and concise not-submitted disclosure (`Held in tab memory`), never invented completeness percentages or registration seals.
3. **Citizen Control & Provenance:**
   - Inline narrative editing keeps an in-memory buffer, detects external narrative updates (`narrativeConflictDetected`) without silent overwrite, and preserves chronological original statements separately with source-to-conversation navigation (`navigateToStatement`).
4. **The Brass Thread & Reduced Motion (`BrassThreadOverlay.tsx`):**
   - Draws a lightweight one-shot `pointer-events-none` SVG Bezier path (`#B38B52`, `1.5px`) + diamond endpoint between visible message/composer sources and updated document sections when docked; omits path geometry under `prefers-reduced-motion`, collapsed views, or offscreen sources.

---

## 14. Phase 3.6 — Contextual Evidence Studio & Evidence Convergence

Phase 3.6 unifies evidence handling across the composer, conversation messages, Living Document, and Review surface inside a single examination surface:

1. **Unified Evidence Studio (`EvidenceSurface.tsx` inside `max-w-[720px]` `FloatingSurface` / `MobileBottomSheet`):**
   - Renders an examination-desk hierarchy with selectable multi-file collection chips (clean sibling controls, zero nested buttons), dominant safe preview pane (`EvidencePreviewPane.tsx`), explicit metadata grid distinguishing draft selection timestamp (`selectedAt`) from browser `fileLastModified`, buffered citizen description editor, multi-statement/grievance association controls, and collapsible `"Local replacement history"`.
2. **Safe Lazy Previews (`EvidencePreviewPane.tsx`):**
   - Photos support fit and zoom (`100%`–`250%`); video/audio use native controls without autoplay; plain text reads a bounded `32 KiB` escaped slice; PDFs and unsupported document formats render honestly via `"An inline preview is not available for this file type."` metadata fallback without unisolated object embeds.
3. **Evidence Convergence Motion (`BrassThreadOverlay.tsx`):**
   - Extends the Brass Thread SVG overlay to connect `[data-evidence-anchor]` elements (composer chips or linked message attachment buttons) to `[data-document-evidence-row]` destinations when docked, falling back cleanly when collapsed, offscreen, or under `prefers-reduced-motion`.
4. **Honest Provenance & Checksums (`citizenCopy.ts`, `CitizenDraftContext.tsx`):**
   - Separates narrative inclusion labels (`"Included in narrative"` / `"Included in summary"`) from document-level review confirmation, and labels optional Web Crypto SHA-256 digests (`<= 25 MiB`) strictly as byte identifiers rather than authenticity guarantees.

---

## 15. Phase 3.7 — Formal Review, Institutional Seal & Authoritative Receipt (`The Moment of Record`)

Phase 3.7 structures formal pre-submission inspection and the post-registration authority boundary cleanly inside the frozen contextual dialog/sheet frame:

1. **Formal Review (`ReviewSurface.tsx` inside `max-w-[820px]` modal / `MobileBottomSheet`, `680px` reading measure):**
   - **Header:** Compact `CipherLogoMark` (`26px`), `FORMAL REVIEW` eyebrow, `"Review your grievance"`, localized status pill (`Reviewed locally` / `Changes require review` / `Local draft` + `Official submission unavailable`), and `Local Draft ID` (never displaying an official registration seal before confirmation).
   - **6 Hairline-Divided Sections:** `01` Narrative (buffered inline editing + external conflict guard), `02` Chronological Statements (`"Included in summary"` vs `"Additional"`, evidence tags, `"View in conversation"`), `03` Supporting Evidence (`"Local file — not uploaded"`, clicking opens Evidence Studio with `returnSurface: 'review'`), `04` Contact Preferences (honest unverified disclosure), `05` Grouped Prerequisites & Disclosures (Local / Backend-dependent / Informational), `06` Explicit Confirmation Checkbox (`reviewRevision` bound) + stable action footer (`Export draft (.txt)`, separated `Discard Draft`, disabled official submission CTA while offline).
2. **Contextual Surface Restoration (`ContextualSurfaceContext.tsx`):**
   - Opening Evidence Studio from Formal Review sets `returnSurface: 'review'`; closing the studio seamlessly restores Formal Review without nesting competing modals.
3. **Signature Institutional Seal (`InstitutionalSeal.tsx`):**
   - Uses verbatim `CIPHER_EMBLEM_PATHS` inside a restrained dashed/hairline brass seal boundary (~`980ms`, `one-shot` per `attemptId`), strictly gated to validated `confirmed` registration responses and static under `prefers-reduced-motion`.
4. **Official Receipt (`RegistrationReceiptSurface.tsx`):**
   - Renders `REGISTRATION RECEIPT`, monospaced `officialReferenceId` with genuine `navigator.clipboard.writeText` Copy + honest failure feedback, locale-formatted `registeredAt`, `initialStatus`, `assignedDepartment`, non-FIR / authority disclosures, local copy export, `Start a new report`, and `Close`.

---

## 16. Phase 3.8 — The Living Case Workspace & The Golden Journey

Phase 3.8 establishes the authenticated post-registration case tracking architecture without altering the frozen welcome/conversation design, landing page, or Phase 3.7 seal rules:

1. **The Grievance Library (`#/portal/grievances` -> `GrievanceLibrary.tsx`):**
   - Editorial `GRIEVANCE LIBRARY` header + `New report` action, supporting all 10 honest operational states (`idle`, `loading`, `available`, `empty`, `unavailable`, `unauthenticated`, `forbidden`, `error`, `refreshing`, `stale`).
   - Renders search/sort controls strictly when genuine backend records exist, explicitly scoping them to loaded records (`localFilterScopeNote`), and uses hairline-separated accessible full-row `<button>` targets (`>= 44px` hit height) leading to `#/portal/grievances/:reference`.
   - Retains the clearly isolated `Unregistered Local Draft (In Memory Only)` section below when an active local draft exists.
2. **Case Workspace Architecture (`#/portal/grievances/:reference` -> `CaseWorkspace.tsx`, lazy-loaded via `CaseWorkspacePage.tsx`):**
   - Safe route parsing (`parseCaseReferenceParam`) rejects malformed encodings, path traversal, and `LOCAL-*` / `CORR-*` IDs before any fetch.
   - Header displays `Back to My grievances`, `YOUR CASE` eyebrow, title, monospaced official reference with real clipboard Copy (`navigator.clipboard.writeText`), authoritative status badge, registration timestamp, and department (only if disclosed). Never displays the Phase 3.7 `InstitutionalSeal`.
   - Accessible 4-tab navigation (`role="tablist"` with Arrow/Home/End keyboard navigation): `Overview`, `Journey`, `Evidence`, `Communication` (explicitly excluding Phase 3.9 Resolution).
   - Desktop `Overview` uses a responsive two-column composition (`lg:grid-cols-[minmax(0,1fr)_minmax(300px,35%)]`, `>= 300px` Golden Journey rail) collapsing cleanly to single column on narrower screens.
3. **The Golden Journey (`GoldenJourney.tsx`):**
   - Procedural vertical brass SVG thread (`1.5px`, `--citizen-brass`) + rotated diamond markers driven strictly by backend-confirmed `CaseEvent[]` (`deduplicateCaseEvents`).
   - Initial load reveals smoothly once (~`850ms` line draw + subtle row entrance), genuine tail additions extend (~`450ms`), historical pagination inserts statically, `prefers-reduced-motion` renders statically, and disconnected backends leave the timeline dormant without predicted steps or fake ETAs.
4. **Registered Evidence & Case Correspondence (`RegisteredEvidenceSection.tsx`, `RegisteredEvidenceModal.tsx`, `CaseCommunicationSection.tsx`, `SupplementalResponseComposer.tsx`):**
   - Registered evidence is strictly read-only (zero local `Replace`/`Remove` buttons), omits unisolated `<object>`/`<iframe>` PDF embeds, and validates preview/download URLs (`isSafeAuthorizedMediaUrl`).
   - Departmental and system communications render plain text only without the CIPHER AI emblem, prioritize genuine open `InformationRequest` notices, and gate supplemental responses + staged local files in an isolated `useSupplementalResponse` hook authorized strictly by capability availability and server `allowedActions`.

---

## 17. Phase 3.9 — Resolution and Continuous Assistance (`CIPHER — Beyond Resolution`)

Phase 3.9 completes the five-section case workspace without creating a separate portal or altering the frozen welcome/landing design:

1. **Five-Section Case Navigation (`CaseWorkspace.tsx`):**
   - Extends `CaseSectionId` to `Overview · Journey · Evidence · Communication · Resolution` (`role="tablist"` with Arrow/Home/End keyboard navigation).
   - Never displays fake completion badges or auto-switches tabs when backend resolution information changes; displays a concise neutral Resolution card inside `Overview` only when genuine authorized resolution data is loaded.
2. **The Resolution Dossier (`ResolutionDossier.tsx`, `max-w-[840px]`):**
   - Neutral institutional hierarchy rendered using `--citizen-surface`, `--citizen-border`, `--citizen-brass-hairline`, and `--citizen-navy` (explicitly avoiding celebratory greens, confetti, checkmarks, or Phase 3.7 `InstitutionalSeal` reuse):
     1. `OFFICIAL OUTCOME` block (`outcomeTitle` or neutral `"Official decision"`, plain-text `decisionStatement`, issuing authority, issuance date, official reference, version badge, supersession notice).
     2. `Reasoning behind the decision` (or honest absence notice).
     3. `Recorded actions` editorial list.
     4. `Outstanding citizen obligations` prominent restrained surface with absolute due dates.
     5. `Official documents` read-only rows opening `ResolutionDocumentModal` inside `FloatingSurface` (metadata-only PDF policy; origin/expiry-validated authorized links).
     6. `Decision history` version switcher clearly distinguishing historical versions from the current authoritative decision while disabling current-decision actions during historical inspection.
     7. Prioritized `Your next steps` + Continued Assistance (`Help & support`).
   - Disconnected backends render an intentional restrained `OperationalStatePanel` (`"Official resolution information is currently unavailable."`).
3. **The Architectural Conclusion (`ArchitecturalConclusion.tsx`):**
   - Procedural Motion/SVG animation (~`950ms` total) connecting an optional brass horizontal connector (only when `relatedEventId` matches a genuinely retrieved lifecycle event), diamond resolution node, horizontal brass rule, and subtle editorial settle without hiding decision content.
   - Consumption is scoped per `${caseReference}:${resolutionId}:${version}` inside `CaseWorkspace` so switching tabs, changing languages, or same-version refreshes never replay motion, and `prefers-reduced-motion` renders statically immediately.
4. **Authorized Follow-Up Surfaces (`ResolutionActionHost.tsx`, `useResolutionAction.ts`):**
   - Single-active `FloatingSurface` host for `feedback`, `clarification`, `acknowledgement`, `appeal`, and `reopening` with isolated in-memory drafts, explicit administrative disclosures, immutable confirmation snapshots (`ResolutionActionSnapshot`) for appeals/reopenings, decision-version conflict invalidation, and `ConfirmDialog` guard against accidental loss of unsent drafts or unresolved operations when leaving the case.

---

## 18. Phase 3.10 — Notifications and Preferences (`CIPHER — The Living Connection`)

Phase 3.10 transforms Updates and Account Preferences into an editorial, citizen-controlled communication system without altering the persistent navigation shell, composer, or protected landing design:

1. **The Citizen Update Stream (`#/portal/updates` -> `NotificationStream.tsx`):**
   - Editorial correspondence register (`STAY INFORMED` / `"Your updates."`, `max-w-[860px]` outer column) using ivory surfaces (`--citizen-surface`, `--citizen-surface-pure`), navy typography, fine hairline dividers, explicit `Preferences` CTA, and manual `Refresh` (when enabled).
   - Separates category icon, category eyebrow, independent `Unread` / `Action required` / `Urgent` status pills, plain-text summary, monospaced case reference, and non-nested inspect / `Mark as read` / safe-mapped navigation buttons (`notificationNavigation.ts`).
   - Filter controls (`All updates`, `Action required`, `Unread`) operate strictly on supported authoritative metadata with explicit local-scope disclosure; disconnected adapters render an intentional `OperationalStatePanel` (`"Updates are currently unavailable"` vs authorized empty `"You're up to date."`).
2. **Notification Detail Surface (`NotificationDetailSurface.tsx`):**
   - Contextual inspection inside `FloatingSurface` (`max-w-[600px]` desktop / bottom sheet mobile) presenting full message text, authoritative timestamp, source authority, case reference, action-required disclosure, explicit read/unread controls, and safe section-targeted case jumps (`Overview`, `Journey`, `Evidence`, `Communication`, `Resolution`).
3. **The Brass Signal (`BrassSignal.tsx`, `NotificationContext.tsx`):**
   - Procedural Motion/SVG animation (`~720ms`) drawing a short brass rule (`#B38B52`), diamond node, and restrained `5px` settle solely when a notification ID arrives incrementally **after** an initial session baseline is established (`hasInitialBaselineRef`), never on initial hydration, pagination, filter switches, or language changes, and completely dormant/static under `prefers-reduced-motion` or disconnected services.
4. **Communication Preferences (`#/portal/profile` -> `CommunicationPreferences.tsx`, `useCommunicationPreferences.ts`):**
   - Calm settings composition separated cleanly from local Display Language preferences: represents `In-portal`, `Email`, `Telegram`, and `WhatsApp` channels independently with honest unavailable/association/verification statuses (zero fake linked accounts or invented bot links), displays mandatory vs optional categories only when returned by backend, isolates unsaved edits in an in-memory buffer with a restrained `Save changes` / `Discard changes` bar, and enforces version-conflict & consent disclosures.

---

## 19. Phase 3.11 — Final Cinematic Refinement (`CIPHER — The Art of Quiet Intelligence`)

Phase 3.11 elevates visual cohesion, procedural motion hygiene, interaction feedback, and route code-splitting across the completed Citizen Portal without altering protected assets, functional data integrity, or unavailable backend honesty:

1. **Architectural Visual & Typographic Polish (`citizen-base.css`, `OperationalStatePanel.tsx`, `CipherEmblem.tsx`):**
   - Scopes warm stone scrollbars strictly inside `.cipher-citizen` (`6px` WebKit / `thin` Firefox) so scrollable logs, dossiers, and contextual panels blend cleanly with `#F8F7F3` and `#EAE6DE`.
   - Applies `.devanagari-safe` consistently to `OperationalStatePanel` headings, descriptions, and action controls for clean Hindi and Marathi wrapping across disconnected, loading, empty, error, and uncertain states.
   - Positions `CipherEmblemWatermark` with `absolute inset-0` inside the workspace container so optical centering adapts automatically across expanded sidebar (`256px`), collapsed sidebar (`68px`), docked Living Document panels, and mobile displays.
2. **Motion Hierarchy & Cleanup (`motionTokens.ts`, `citizen-motion.css`, `BrassThreadOverlay.tsx`, `BrassSignal.tsx`, `ArchitecturalConclusion.tsx`):**
   - Formalizes `CITIZEN_MOTION_LEVELS` (`micro: 0.15s`, `spatial: 0.24s`, `signature: 0.72s`) and `CITIZEN_EASE_CONTROL` (`[0.4, 0, 0.2, 1]`).
   - Adds deterministic post-animation DOM cleanup in `BrassThreadOverlay` (`760ms` + passive `resize` cancellation) and `BrassSignal` (`780ms` decorative connector unmount), plus `strokeLinecap="round"` / `strokeLinejoin="round"` precision across procedural SVG paths while keeping immediate text legibility and reduced-motion compliance. See [`CIPHER_CITIZEN_MOTION_SPECIFICATION.md`](./CIPHER_CITIZEN_MOTION_SPECIFICATION.md).
3. **Tactile Control Microinteractions & Lazy Route Boundaries (`Button.tsx`, `IconButton.tsx`, `CitizenApp.tsx`, `GrievancesPage.tsx`, `HelpPage.tsx`):**
   - Refines `Button` and `IconButton` hover/press transitions (`150ms`, `--citizen-ease-out`, `active:translate-y-[0.5px]` suppressed under `prefers-reduced-motion`).
   - Code-splits `GrievancesPage` and `HelpPage` via `React.lazy` inside `CitizenApp.tsx` alongside `CaseWorkspacePage`, `NotificationsPage`, and `ProfilePage` while keeping all stateful providers stable above `<Suspense>`.







