# CIPHER Citizen Portal — Procedural Motion Specification

This document describes the **actual implemented** procedural motion systems across `src/citizen/`, verified directly against the source modules.

**Shared Motion Tokens (`src/citizen/components/motion/motionTokens.ts` & `src/citizen/styles/citizen-tokens.css`):**
- **Primary Easing (`CITIZEN_EASE_OUT` / `--citizen-ease-out`):** `cubic-bezier(0.22, 1, 0.36, 1)`
- **Control Easing (`CITIZEN_EASE_CONTROL` / `--citizen-ease-standard`):** `cubic-bezier(0.4, 0, 0.2, 1)`
- **Hierarchy Levels (`CITIZEN_MOTION_LEVELS`):** Level 0 (Immediate `0ms`), Level 1 (`micro: 0.15s`), Level 2 (`spatial: 0.24s`), Level 3 (`signature: 0.72s+`)
- **Reduced Motion Hook:** `useCitizenReducedMotion()` (wraps Motion `useReducedMotion()`) and `@media (prefers-reduced-motion: reduce)` CSS rules.

---

### 1. Emblem Arrival (`CipherEmblemArrival` — `src/citizen/brand/CipherEmblem.tsx`)
- **Purpose:** Citizen entrance into the institutional Welcome workspace.
- **Technique:** Inline SVG + Motion `pathLength`, `fillOpacity`, `scale` over verbatim 6-path `CIPHER_EMBLEM_PATHS`.
- **Activation & Replay:** Plays once per empty session (`animate && !reduce`); `ConversationWorkspace` clears `shouldAnimateWelcome` after `1100ms` or first statement; language flips or sidebar collapse do not replay.
- **Duration & Easing:** Staggered `80ms–760ms` across shield outline (`0.42s`), jaali inner path (`0.38s`), three identity arches, ivory fill, and crown diamond (`0.28s`), easing `CITIZEN_EASE_OUT`.
- **Reduced Motion / Cleanup:** Renders complete static emblem (`initial={false}`); timeout cleared on unmount.
- **Live Activation:** Active on empty Welcome state (local UI entry; zero synthetic data).

### 2. Emblem Watermark (`CipherEmblemWatermark` — `src/citizen/brand/CipherEmblem.tsx`)
- **Purpose:** Restrained architectural depth behind Welcome and active conversation.
- **Technique:** Absolute workspace-centered inline SVG (`inset-0` inside workspace container so expanded/collapsed sidebar shifts remain centered) animated via Motion `opacity`.
- **Activation / Timing:** Fades `0 -> 0.064` (`0.65s`, `0.38s` delay) in Welcome; settles to `0.014` (`0.42s`) when `quiet={true}` in active conversation.
- **Reduced Motion:** Immediate static target opacity (`initial={false}`).
- **Live Activation:** Active inside Welcome/Conversation workspace.

### 3. Welcome-to-Active Composer Transition (`ConversationWorkspace.tsx` + `ConversationComposer.tsx`)
- **Purpose:** Smoothly relocates the unified textarea from Welcome framing to active conversation footer while preserving exact DOM node identity, focus, text, and IME composition.
- **Technique:** Single shared `motion.div layout="position"` inside `<LayoutGroup id="citizen-conversation-transform">`.
- **Timing & Easing:** `0.48s` (`CITIZEN_EASE_OUT`) when `!reduce`.
- **Reduced Motion / Constraints:** `duration: 0` when `reduce`; never creates a second `<textarea>` instance.
- **Live Activation:** Active on first genuine citizen statement dispatch.

### 4. Conversation Message Arrival (`CitizenMessage.tsx` + `citizen-motion.css`)
- **Purpose:** Quiet settling entry for genuinely accepted local/assistant conversation entries.
- **Technique:** Scoped CSS `.citizen-message-enter` (`translate3d(0, 5px, 0) -> 0`, `opacity: 0 -> 1`).
- **Timing & Easing:** `180ms`, `var(--citizen-ease-out)`.
- **Reduced Motion:** `animation: none; transform: none` via `@media (prefers-reduced-motion: reduce)`.
- **Live Activation:** Active on genuine citizen statement entry; assistant streaming remains unimplemented/dormant.

### 5. Voice Recording Visualization (`VoiceSurface.tsx` + `useAudioRecorder.ts`)
- **Purpose:** Real-time microphone energy feedback without fabricated waveforms.
- **Technique:** HTML5 `<canvas>` 24-bar equalizer + CSS `transform: scale(...)` concentric rings driven directly by Web Audio API `AnalyserNode.getByteFrequencyData()` inside `requestAnimationFrame`.
- **Activation & Cleanup:** Active solely when `status === 'recording'` and `analyserRef.current` is valid; `cancelAnimationFrame` runs immediately on pause, stop, error, or unmount; renders static rounded bars otherwise.
- **Reduced Motion / Constraints:** Static resting bars when idle/paused/review; zero fake peaks or timers.
- **Live Activation:** Active when citizen grants browser microphone permission.

### 6. Brass Thread (`BrassThreadOverlay.tsx` + `LivingDocumentContext.tsx`)
- **Purpose:** Connects updated conversation statements or staged evidence chips visually to the corresponding docked Living Document section.
- **Technique:** Overlay SVG cubic Bezier `<motion.path>` (`strokeWidth={1.5}`, `--citizen-brass`) + rotated diamond `<motion.rect>` measured once per `DraftDocumentUpdateEvent` via `getBoundingClientRect()`.
- **Activation & Replay:** Fires strictly on real `DraftDocumentUpdateEvent` when `isOpen && canDockSplit && !reduce` and both source and destination anchors are visible inside `<main>`.
- **Duration & Cleanup:** Path draws in `0.3s`, fades out cleanly at `0.72s`; `760ms` timer unmounts geometry (`setGeometry(null)`) and passive `resize` listener cancels stale paths immediately.
- **Reduced Motion / Offscreen:** Omitted cleanly (`setGeometry(null)`).
- **Live Activation:** Active in docked desktop view on local citizen draft additions.

### 7. Evidence Interaction Motion (`EvidenceSurface.tsx`, `CitizenDraftContext.tsx`)
- **Purpose:** Immediate feedback on local file staging, preview switching, and replacement history disclosure.
- **Technique:** CSS hover/border transitions and `.citizen-panel-enter` / `.citizen-popover-enter` within `FloatingSurface`; object URL cleanup never delayed by animations.
- **Reduced Motion:** Static transitions; zero simulated upload progress indicators.

### 8. Institutional Seal (`InstitutionalSeal.tsx`)
- **Purpose:** Dignified one-shot seal marking a validated official registration receipt.
- **Technique:** Inline SVG outer dashed/hairline brass rings + verbatim `CIPHER_EMBLEM_PATHS` animated via Motion `pathLength`, `fillOpacity`, `scale`.
- **Activation & Replay:** Strictly gated on `registrationState.status === 'confirmed'` with validated non-`LOCAL-*` receipt and `!sealConsumed`; calls `onSettled` after `1000ms` (or immediately under `reduce`).
- **Duration:** `~980ms` staged sequence (`CITIZEN_EASE_OUT`).
- **Live Activation:** **Dormant** while `registration` capability remains `unavailable`.

### 9. Golden Journey (`GoldenJourney.tsx`)
- **Purpose:** Vertical architectural thread visualizing genuine backend-confirmed `CaseEvent[]`.
- **Technique:** SVG `motion.line` (`vectorEffect="non-scaling-stroke"`, `--citizen-brass`) + CSS rotated diamond nodes + `motion.li` rows.
- **Activation & Replay:** Consumption keys (`revealedJourneyKeysRef`) live in parent `CaseWorkspace.tsx` so initial reveal (`~850ms`) never replays across Overview ↔ Journey tab switches; tail additions extend (`~450ms`), while historical pagination inserts statically.
- **Reduced Motion:** Static timeline (`initial={false}`, `duration: 0`).
- **Live Activation:** **Dormant** while `grievances` capability remains `unavailable`.

### 10. Architectural Conclusion (`ArchitecturalConclusion.tsx`)
- **Purpose:** Connects genuine lifecycle context visually to an official resolution decision without celebratory triumphalism.
- **Technique:** Inline SVG brass connector (rendered only when `relatedEventId` matches a loaded `CaseEvent`) + diamond marker + brass dossier rule + `4px` settle (`CITIZEN_EASE_OUT`).
- **Activation & Consumption:** Parent-owned `consumedResolutionMotionRef` keyed by `${caseReference}:${resolutionId}:${version}` inside `CaseWorkspace.tsx`; decision text stays immediately legible (`opacity: 0.96 -> 1`).
- **Duration:** `~950ms` max total (`~620ms` when no linked event).
- **Live Activation:** **Dormant** while `resolution` capability remains `unavailable`.

### 11. Brass Signal (`BrassSignal.tsx` + `NotificationContext.tsx`)
- **Purpose:** Announces genuinely new incremental updates arriving after initial inbox hydration.
- **Technique:** Inline SVG brass rule (`strokeLinecap="round"`) + diamond accent + `4px` editorial settle (`CITIZEN_EASE_OUT`).
- **Activation & Cleanup:** Triggered only when `hasInitialBaselineRef.current === true` and `refreshNotifications` receives unseen IDs not already in `consumedSignalIdsRef`; temporary connector unmounts after `780ms`.
- **Reduced Motion:** Renders children statically (`animateNow === false`).
- **Live Activation:** **Dormant** while `notifications` capability remains `unavailable`.

### 12. Route Transitions (`RouteTransition.tsx` + `citizen-motion.css`)
- **Purpose:** Subtle incoming continuity across main workspace routes without remounting shell providers.
- **Technique:** CSS `.citizen-route-enter` (`220ms`, `translate3d(0, 6px, 0) -> 0`, `--citizen-ease-out`).
- **Reduced Motion:** `animation: none; transform: none`.

### 13. Contextual Surface Transitions (`FloatingSurface.tsx`, `MobileBottomSheet.tsx`, `citizen-motion.css`)
- **Purpose:** Anchored entrance for contextual popovers (`160ms`), desktop dialogs (`240ms`), mobile bottom sheets (`260ms`), and editorial headings (`EditorialArrival.tsx`, `<560ms`).
- **Technique:** Transform + opacity CSS keyframes / Motion transitions; focus moves immediately on mount and restores cleanly on close.
- **Reduced Motion:** Disabled (`animation: none`, `duration: 0`).

### 14. Shared Control Microinteractions (`Button.tsx`, `IconButton.tsx`)
- **Purpose:** Responsive tactile precision on interactive controls without layout jitter.
- **Technique:** CSS transitions on `color`, `background-color`, `border-color`, `box-shadow`, `transform` (`150ms`, `--citizen-ease-out`) + `active:translate-y-[0.5px]` suppressed under `motion-reduce`.
