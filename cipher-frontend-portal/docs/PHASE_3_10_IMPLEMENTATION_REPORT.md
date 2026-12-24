# CIPHER Citizen Portal — Phase 3.10 Implementation Report
## Notifications and Preferences (`CIPHER — The Living Connection`)

**Branch:** `Frontend`
**Pre-Phase 3.10 Baseline Commit:** `6f41bd7bf4bf28e8c1abccb50922a45b9777653a`
**Implementation Commit:** `4343936ad6f05ac33818e8461822fc8dcee477b4` (`feat(citizen): implement Phase 3.10 notifications and communication preferences`)

---

## 1. Executive Summary
Phase 3.10 implements a canonical, zero-synthetic-data **Notification & Communication Preferences** architecture (`CIPHER — The Living Connection`), upgrading `#/portal/updates` into an editorial correspondence register (`NotificationStream`, `NotificationDetailSurface`), adding **The Brass Signal** procedural arrival motion, integrating a calm communication preference & channel/consent control workspace (`CommunicationPreferences`, `useCommunicationPreferences`) into `#/portal/profile`, centralizing unread counts in `NotificationContext` for the persistent sidebar/drawer, and supporting safe section-targeted cross-case navigation (`notificationNavigation.ts`). Under `createUnavailableLiveServices()`, all live notification, read-state, preference, channel-linking, and consent endpoints remain honestly unavailable and inactive.

## 2. Repository Baseline
- **Branch:** `Frontend`
- **Starting HEAD:** `6f41bd7bf4bf28e8c1abccb50922a45b9777653a` (`docs(citizen): record Phase 3.9 commit hash`, implementation commit `96cb65723fac2e4320f22bbc53d7ea322e4eec4f`)
- **Pre-existing working tree state:** Clean (`0` modified/untracked files)
- **Protected Scope Verified:** Zero edits to `src/landing/**`, landing assets, `src/index.css`, `src/App.tsx`, `src/components/BrandMark.tsx`, `src/components/ArchitecturalLattice.tsx`, `package.json`, `pnpm-lock.yaml`, or backend/officer infrastructure.

## 3. Subphase Summaries
- **3.10A — Authoritative Notification Architecture:** Added [notificationTypes.ts](file:///e:/Projects/Cipher/src/citizen/notifications/notificationTypes.ts), [notificationValidation.ts](file:///e:/Projects/Cipher/src/citizen/notifications/notificationValidation.ts), [notificationSelectors.ts](file:///e:/Projects/Cipher/src/citizen/notifications/notificationSelectors.ts), [NotificationContext.tsx](file:///e:/Projects/Cipher/src/citizen/notifications/NotificationContext.tsx), granular capabilities (`notificationReadMutation`, `notificationPreferences`, `channelAssociations`, `communicationConsent`) in [types.ts](file:///e:/Projects/Cipher/src/citizen/domain/types.ts) & [runtimeConfig.ts](file:///e:/Projects/Cipher/src/citizen/config/runtimeConfig.ts), and unavailable contracts in [contracts.ts](file:///e:/Projects/Cipher/src/citizen/services/contracts.ts) & [unavailableServices.ts](file:///e:/Projects/Cipher/src/citizen/services/live/unavailableServices.ts).
- **3.10B — The Citizen Update Stream:** Added [NotificationStream.tsx](file:///e:/Projects/Cipher/src/citizen/notifications/components/NotificationStream.tsx), [NotificationDetailSurface.tsx](file:///e:/Projects/Cipher/src/citizen/notifications/components/NotificationDetailSurface.tsx), and updated lazy [NotificationsPage.tsx](file:///e:/Projects/Cipher/src/citizen/pages/NotificationsPage.tsx) and [ConversationalShell.tsx](file:///e:/Projects/Cipher/src/citizen/layouts/ConversationalShell.tsx).
- **3.10C — The Brass Signal:** Added procedural [BrassSignal.tsx](file:///e:/Projects/Cipher/src/citizen/notifications/motion/BrassSignal.tsx) integrated with baseline-gated arrival tracking inside `NotificationContext`.
- **3.10D — Citizen Preferences & Communication Control:** Added [preferenceTypes.ts](file:///e:/Projects/Cipher/src/citizen/preferences/preferenceTypes.ts), [preferenceValidation.ts](file:///e:/Projects/Cipher/src/citizen/preferences/preferenceValidation.ts), [useCommunicationPreferences.ts](file:///e:/Projects/Cipher/src/citizen/preferences/useCommunicationPreferences.ts), and [CommunicationPreferences.tsx](file:///e:/Projects/Cipher/src/citizen/preferences/components/CommunicationPreferences.tsx) inside lazy [ProfilePage.tsx](file:///e:/Projects/Cipher/src/citizen/pages/ProfilePage.tsx).
- **3.10E — Notification Integrity & Cross-Case Continuity:** Added closed-allowlist route mapper [notificationNavigation.ts](file:///e:/Projects/Cipher/src/citizen/notifications/notificationNavigation.ts), wired `pendingCaseSection` routing from [CitizenApp.tsx](file:///e:/Projects/Cipher/src/citizen/CitizenApp.tsx) into [CaseWorkspacePage.tsx](file:///e:/Projects/Cipher/src/citizen/pages/CaseWorkspacePage.tsx) & [CaseWorkspace.tsx](file:///e:/Projects/Cipher/src/citizen/cases/workspace/CaseWorkspace.tsx), and localized all UI strings in [citizenCopy.ts](file:///e:/Projects/Cipher/src/citizen/i18n/citizenCopy.ts) (`en`, `hi`, `mr`).

## 4. Notification Architecture
- **Canonical Resource Ownership:** `NotificationProvider` mounted inside `CitizenApp.tsx` owns `unreadCountState`, `notificationsState`, pagination cursor, per-ID `readMutations`, and `consumedSignalIdsRef`. Duplicate unread fetching was removed from [CitizenServicesContext.tsx](file:///e:/Projects/Cipher/src/citizen/state/CitizenServicesContext.tsx) so the sidebar/drawer and Updates page share one source of truth.
- **Validation & Deduplication:** `validateNotificationPayload` and `validateUnreadCountPayload` validate IDs, timestamps, categories, read/urgency/action states, and references strictly before rendering; `mergeAndDeduplicateNotifications` deduplicates strictly by `notificationId`.
- **Read-State Semantics:** Read state (`read`/`unread`/`unknown`), `urgency`, and `actionRequired` remain independent; reading never executes case completion or decision acknowledgement; confirmed-state mutations require backend ack before updating UI state and route ambiguous failures to `'uncertain'`.

## 5. Preferences and Communication Channels
- **Saved vs Buffer Separation:** `useCommunicationPreferences` stores authoritative saved preferences separately from `editBuffer`, detects optimistic-concurrency version conflicts (`conflict`), handles `'uncertain'` saves cleanly, and isolates notification language from local UI display language (`LANGUAGES`).
- **Channel & Consent Boundaries:** `In-portal`, `Email`, `Telegram`, and `WhatsApp` each model `supported`, `availableToCitizen`, `status`, `maskedDestination`, and `canAssociate`/`canRemove` independently of grievance intake workflows, with explicit confirmation before removing an association and version-bound consent grant/withdrawal without default selections.

## 6. Brass Signal
- **Technique & Timing:** Procedural Motion + SVG (`pathLength` brass line draw + diamond reveal + `5px` settle, `~720ms` total) via `CITIZEN_EASE_OUT`.
- **Genuine Activation & Consumption:** Activates strictly when `hasInitialBaselineRef` is true and an incremental refresh yields a previously unseen `notificationId` not in `consumedSignalIdsRef`. Respects `useCitizenReducedMotion()`.
- **Runtime Activation Status:** **Dormant / Not activated against live data** because notification backend contracts remain disconnected (`unavailable`) and zero synthetic notifications exist.

## 7. Cross-Case Continuity and Integrity
- `resolveNotificationDestinations` maps only closed-allowlist navigation descriptors (`case_overview`, `case_journey`, `case_evidence`, `case_communication`, `case_resolution`, `preferences`, `help`, `notification_detail`) and validates every `caseReference` through `parseCaseReferenceParam`.
- Destination case opening reuses `CaseWorkspace` authorization enforcement; any `401`/`403` invalidates protected notification and preference slices immediately (`clearProtectedNotificationState`).

## 8. Backend Blockers
All 58 integration areas documented in [PHASE_3_10_NOTIFICATION_PREFERENCES_INTEGRATION_MATRIX.md](./PHASE_3_10_NOTIFICATION_PREFERENCES_INTEGRATION_MATRIX.md) and extended in [CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md](./CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md) (`N1`–`N2`) remain `UNAVAILABLE / BLOCKED` until verified backend APIs are connected.

## 9. Privacy and Security
- Zero `localStorage`, `sessionStorage`, IndexedDB, cookie, query-string, or browser Notification API storage/leaks introduced for notifications, destinations, consents, or preference buffers.
- Zero `dangerouslySetInnerHTML`, zero `<object>`/`<iframe>` embeds, zero client verification codes or bot credentials.

## 10. Changed Files
- **Created:** `src/citizen/notifications/notificationTypes.ts`, `notificationValidation.ts`, `notificationSelectors.ts`, `notificationNavigation.ts`, `NotificationContext.tsx`, `motion/BrassSignal.tsx`, `components/NotificationDetailSurface.tsx`, `components/NotificationStream.tsx`; `src/citizen/preferences/preferenceTypes.ts`, `preferenceValidation.ts`, `useCommunicationPreferences.ts`, `components/CommunicationPreferences.tsx`; `docs/PHASE_3_10_NOTIFICATION_PREFERENCES_INTEGRATION_MATRIX.md`, `docs/PHASE_3_10_IMPLEMENTATION_REPORT.md`
- **Modified:** `src/citizen/domain/types.ts`, `src/citizen/config/runtimeConfig.ts`, `src/citizen/services/contracts.ts`, `src/citizen/services/live/unavailableServices.ts`, `src/citizen/state/CitizenServicesContext.tsx`, `src/citizen/layouts/ConversationalShell.tsx`, `src/citizen/pages/NotificationsPage.tsx`, `src/citizen/pages/ProfilePage.tsx`, `src/citizen/pages/CaseWorkspacePage.tsx`, `src/citizen/cases/workspace/CaseWorkspace.tsx`, `src/citizen/CitizenApp.tsx`, `src/citizen/i18n/citizenCopy.ts`, `docs/CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md`, `docs/CIPHER_CITIZEN_DESIGN_SYSTEM.md`

## 11. Build Results & Bundle Impact
- **Static Hygiene Scan (`src/citizen/notifications/**`, `src/citizen/preferences/**`):** Passed (`0` TS `any`, `0` `dangerouslySetInnerHTML`, `0` `<object>`/`<iframe>` tags, `0` storage calls).
- **Typecheck (`npm run typecheck`):** Passed (`exit code 0`).
- **Production Build (`npm run build`, Vite v8.4.0, `2.54s`):** Passed (`exit code 0`):
  - `dist/assets/NotificationsPage-DmpVHJC_.js`: `17.02 kB` (`4.67 kB` gzip) — lazy-loaded Updates chunk
  - `dist/assets/ProfilePage-u3KGxboy.js`: `22.11 kB` (`5.43 kB` gzip) — lazy-loaded Account & Preferences chunk
  - `dist/assets/CaseWorkspacePage-CNhd0AJx.js`: `106.64 kB` (`21.50 kB` gzip)
  - `dist/assets/CitizenApp-D11ysDnq.js`: `436.79 kB` (`98.23 kB` gzip)
  - `dist/assets/CitizenApp-j_5wILC5.css`: `7.77 kB` (`1.90 kB` gzip)
  - `dist/assets/index-FMei8pit.js`: `544.62 kB` (`162.91 kB` gzip)
  - `dist/assets/CinematicCanvas-kYtOJ5j_.js`: `999.63 kB` (`269.93 kB` gzip — protected/unchanged)

## 12. Deferred Verification
Live authenticated notification listing, incremental Brass Signal activation, unread badge synchronization, individual read-state mutations, preference/consent/channel updates, and cross-case deep-link flows remain **deferred** until verified backend contracts exist and Phase 3.12 runs.

## 13. Readiness Verdict
**Implementation-ready for Phase 3.11 (Final Cinematic Refinement).** Not live-backend or production-ready while notification/preference backend contracts remain disconnected.
