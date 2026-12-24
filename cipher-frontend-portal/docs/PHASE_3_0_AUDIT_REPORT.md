# CIPHER — PHASE 3.0 AUDIT REPORT
## Repository Intelligence, Architectural Audit & Citizen Portal Reconstruction Planning

---

## Section 1 — Executive Summary

### Overall Repository Assessment (`VERIFIED`)
The CIPHER repository at `E:/Projects/Cipher` (`main` @ `8c6883d`) is a **standalone, client-only React 19 + TypeScript + Vite 8 + Tailwind CSS v4 frontend prototype**. There is **zero backend integration code** anywhere in `src/` — no `fetch()`, `axios`, `XMLHttpRequest`, `WebSocket`, `EventSource`, API client, environment variable (`import.meta.env`), or backend workflow definitions (`00`–`05` or operations like `modes.status`, `grievance.review`, `grievance.confirm`). All state lives exclusively in React component state inside [src/App.tsx](../src/App.tsx) and two browser `localStorage` keys (`cipher_portal_state_v1` and `cipher_prototype_data_service_v1`).

The repository contains three experiences coordinated via hash inspection in [src/App.tsx](../src/App.tsx#L197-L237):
1. **Protected Landing Page** (`src/landing/*`, 42 files + WebP plates): Mature, cinematic, scroll-choreographed 8-chapter experience with lazy-loaded Three.js/R3F 3D emblem and clean, narrow external dependencies.
2. **Citizen Portal** (`src/App.tsx` + `src/components/screens/*` + `Header.tsx` + `WorkflowBar.tsx`): Rapidly assembled monolith where **all application state, synthetic fixtures, simulated AI chat, simulated file uploads, and client-fabricated registration IDs** live directly inside a 990-line [src/App.tsx](../src/App.tsx) god-component.
3. **Officer Command Centre** (`src/components/officer/*` + `src/services/cipherDataService.ts` + `src/data/seedGrievances.ts`): Explicitly labeled `Demo Mode` prototype console sharing `cipherDataService` and `localStorage` with the Citizen Portal.

### Functional Authenticity Assessment (`VERIFIED`)
Every concern reported by the project owner is **verified present** in the Citizen Portal:
- **Zero live backend connectivity:** All intake, AI replies, extraction, evidence upload progress, registration IDs, case tracking, and notifications are simulated locally.
- **Pervasive synthetic runtime data:** A pre-populated mobile-theft grievance (`CIP-DRAFT-842`, 7 scripted chat turns, fake citizen identity `Aarav Kulkarni`, masked phone `+91 ••••• •4820`, email `aarav.k@example.in`, and a pre-seeded submitted case `CIP-2026-00125`) is injected by default into every fresh citizen session ([src/App.tsx](../src/App.tsx#L61-L195)).
- **Genuine local capabilities worth preserving:** Browser microphone capture (`getUserMedia` + `MediaRecorder`), real-time Web Audio `AnalyserNode` amplitude metering, Web Speech API live transcription (`SpeechRecognition`/`webkitSpeechRecognition`), real audio blob playback, file drag-and-drop/type/size validation, local media previews (with an object URL leak that must be fixed), and client-side `.txt` acknowledgement export.

### Major Reconstruction Risks
1. **God-component entanglement:** [src/App.tsx](../src/App.tsx) simultaneously serves as root router, Landing Page host, Officer Console host, Citizen Portal layout shell, and full Citizen state/simulation engine.
2. **Cross-portal coupling through `cipherDataService`:** The Officer Console depends directly on [src/services/cipherDataService.ts](../src/services/cipherDataService.ts) and [src/data/seedGrievances.ts](../src/data/seedGrievances.ts). Removing synthetic data for the Citizen Portal must **not** break or alter `cipherDataService` for the Officer Console.
3. **Complete absence of authoritative backend API contracts:** None of the referenced backend workflows (`00`–`05`) or operations (`modes.status`, `message.online`, `grievance.review`, `grievance.confirm`, etc.) exist in the repository (`BLOCKED`).

### Highest-Priority Findings
- **F-001 (`P0`):** Client-side fabrication of official-looking grievance reference IDs (`CIP-2026-00125`+) and false registration success screen without any backend API acknowledgement ([src/App.tsx](../src/App.tsx#L558-L630), [src/components/screens/ReviewReportScreen.tsx](../src/components/screens/ReviewReportScreen.tsx#L93-L104)).
- **F-002 (`P0`):** Zero authentication or authorization; hardcoded synthetic citizen identity (`Aarav Kulkarni`) and arbitrary unauthenticated switching to `#/officer` exposing all local grievances and officer actions ([src/App.tsx](../src/App.tsx#L848), [src/components/screens/PortalSecondaryViews.tsx](../src/components/screens/PortalSecondaryViews.tsx#L562-L569)).
- **F-003 (`P0`):** Fabricated external channel destinations (`1800-112-4400`, WhatsApp `+91 20 2612 0100`, `intake@cipher-portal.in`) presented as live multi-channel draft sync with local `draftId` codes ([src/components/screens/ChannelSelectionScreen.tsx](../src/components/screens/ChannelSelectionScreen.tsx#L220-L234)).
- **F-004 (`P0`):** Voice confirmation silently injects fabricated `"SIM card blocked immediately after incident"` into citizen-confirmed report ([src/App.tsx](../src/App.tsx#L363-L379)).
- **F-005 (`P0`):** False evidence preservation and encryption claims while files exist only in volatile browser RAM ([src/App.tsx](../src/App.tsx#L189), [src/components/screens/ConversationalIntakeScreen.tsx](../src/components/screens/ConversationalIntakeScreen.tsx#L405), [src/components/screens/ReviewReportScreen.tsx](../src/components/screens/ReviewReportScreen.tsx#L466)).
- **F-006 (`P1`):** Zero backend API layer or contract definitions in repository; backend workflows `00`–`05` and operations are completely absent (`BLOCKED`).

### Recommended Next Action
Proceed to **Phase 3.1 (Clean Frontend Architecture)** under **READY WITH CONDITIONS**: decouple the Citizen Portal out of [src/App.tsx](../src/App.tsx) into an isolated `src/citizen/` module, eliminate all synthetic citizen runtime data and simulated AI/upload/registration logic, implement the Honest Application State Model (`Initial`, `Loading`, `Available`, `Empty`, `Error`, `Unavailable`, `Unauthorized`, `Stale`, `Uncertain`), and concurrently issue the Section 25 Backend-Team Handoff to unblock Phases 3.4–3.10 live integration.

---

## Section 2 — Repository Integrity and Audit Boundaries

### Initial Repository State (`VERIFIED`)
Captured via `git --no-optional-locks` prior to audit:
- **Repository Root:** `E:/Projects/Cipher`
- **Current Working Directory:** `E:\Projects\Cipher`
- **Git Branch:** `main`
- **HEAD Commit:** `8c6883daebfeb26e8143958e1df43ed9f89c1c0c` (`feat(landing): update storytelling chapters, navigation, and chapter data`)
- **Staged Changes:** None
- **Modified Files:** None
- **Untracked Files:** None
- **Working Tree Status:** Clean
- **Ignored Paths Present:** `.env.local`, `.vercel/`, `dist/`, `graphify-out/.graphify_*`, `graphify-out/cache/`, `node_modules/`

### Audit Operations Performed
- Read-only file reads (`read_file`) on source, configuration, and documentation files.
- Non-mutating `git --no-optional-locks` (`rev-parse`, `status`, `log`, `show --stat`) and PowerShell read-only directory listings and regex scans (`Get-ChildItem`, `Select-String`, `Get-Content`).
- Redacted key-only inspection of `.env.local` (values never printed or reproduced).

### Prohibited Operations Avoided During Phase 3.0 Audit
Zero source files created, edited, deleted, renamed, or moved; zero packages installed/updated; zero build/test/format/dev-server commands executed; zero Git writes; zero browser/network/API/microphone calls.

### Final Repository State (`VERIFIED`)
- **During Phase 3.0 Investigation:** Re-checked after all audit operations completed — `main` @ `8c6883daebfeb26e8143958e1df43ed9f89c1c0c`, zero staged/modified/untracked files, zero repository modifications introduced.
- **Post-Audit Export:** This report file (`docs/PHASE_3_0_AUDIT_REPORT.md`) was written solely upon explicit subsequent project-owner authorization (`"give everything in a .md file"`), leaving all source, configuration, and lockfiles untouched.

### Audit Limitations
- **No runtime execution:** Build (`vite build`), TypeScript compilation (`tsc --noEmit`), visual rendering across target viewports, WCAG runtime contrast/screen-reader testing, and WebGL/audio runtime execution were deferred per Phase 3.0 read-only rules.
- **No backend repository access:** Backend services, n8n workflows (`00`–`05`), FastAPI/PostgreSQL APIs, and authentication providers are absent from this workspace (`BLOCKED`).
- **Binary PDF specs:** `PDFS/*.pdf` files were cataloged but not OCR/parsed (the companion markdown spec [PDFS/CIPHER_calude 2.md](../PDFS/CIPHER_calude%202.md) was inspected).

---

## Section 3 — Audit Coverage

### Inspected Directories
- Root (`/`)
- `src/` (entrypoint, root app, CSS, env types)
- `src/components/` (Header, WorkflowBar, BrandMark, ArchitecturalLattice)
- `src/components/screens/` (100% of files — all 8 files read in full)
- `src/components/officer/` (100% of files — all 8 files read in full)
- `src/services/` (100% — `cipherDataService.ts` read in full)
- `src/data/` (100% — `seedGrievances.ts`, `translations.ts` read in full)
- `src/types/` (100% — `cipher.ts`, `cipher-intelligence.ts` read in full)
- `src/landing/` (core orchestrator, nav, footer, primitives, cinematic helpers, choreography, 3D entrypoints, key chapters, and static import scan across all 42 files)
- `src/assets/landing/` (file inventory & `.gitattributes`)
- `docs/`, `graphify-out/` (`GRAPH_REPORT.md`), `.vercel/` (`project.json`), `dist/` (file listing & sizes only)

### Inspected Files (Direct Full/Targeted Reads)
- Config & Docs: [package.json](../package.json), [tsconfig.json](../tsconfig.json), [vite.config.ts](../vite.config.ts), [index.html](../index.html), [.gitignore](../.gitignore), [.gitattributes](../.gitattributes), [.mise.toml](../.mise.toml), [AGENTS.md](../AGENTS.md), [CLAUDE.md](../CLAUDE.md), [design.md](../design.md), [docs/PROTOTYPE_IMPLEMENTATION_PLAN.md](./PROTOTYPE_IMPLEMENTATION_PLAN.md), [graphify-out/GRAPH_REPORT.md](../graphify-out/GRAPH_REPORT.md), [PDFS/CIPHER_calude 2.md](../PDFS/CIPHER_calude%202.md) (L1–250), [.vercel/project.json](../.vercel/project.json), [src/assets/landing/.gitattributes](../src/assets/landing/.gitattributes), redacted key-scan of `.env.local`, resolved dependency scan of `pnpm-lock.yaml`, header check of `package-lock.json`.
- Core & Shared Source: [src/main.tsx](../src/main.tsx), [src/App.tsx](../src/App.tsx), [src/index.css](../src/index.css), [src/vite-env.d.ts](../src/vite-env.d.ts), [src/types/cipher.ts](../src/types/cipher.ts), [src/types/cipher-intelligence.ts](../src/types/cipher-intelligence.ts), [src/services/cipherDataService.ts](../src/services/cipherDataService.ts), [src/data/seedGrievances.ts](../src/data/seedGrievances.ts), [src/data/translations.ts](../src/data/translations.ts), [src/components/Header.tsx](../src/components/Header.tsx), [src/components/WorkflowBar.tsx](../src/components/WorkflowBar.tsx), [src/components/BrandMark.tsx](../src/components/BrandMark.tsx), [src/components/ArchitecturalLattice.tsx](../src/components/ArchitecturalLattice.tsx).
- Citizen Screens (All 8): [ChannelSelectionScreen.tsx](../src/components/screens/ChannelSelectionScreen.tsx), [ConversationalIntakeScreen.tsx](../src/components/screens/ConversationalIntakeScreen.tsx), [VoiceReportingScreen.tsx](../src/components/screens/VoiceReportingScreen.tsx), [EvidenceUploadScreen.tsx](../src/components/screens/EvidenceUploadScreen.tsx), [ReviewReportScreen.tsx](../src/components/screens/ReviewReportScreen.tsx), [SubmissionSuccessScreen.tsx](../src/components/screens/SubmissionSuccessScreen.tsx), [CaseWorkspaceView.tsx](../src/components/screens/CaseWorkspaceView.tsx), [PortalSecondaryViews.tsx](../src/components/screens/PortalSecondaryViews.tsx).
- Officer Console (All 8): [OfficerConsoleApp.tsx](../src/components/officer/OfficerConsoleApp.tsx), [OfficerDashboardView.tsx](../src/components/officer/OfficerDashboardView.tsx), [OfficerQueueView.tsx](../src/components/officer/OfficerQueueView.tsx), [OfficerIntelligenceWorkspace.tsx](../src/components/officer/OfficerIntelligenceWorkspace.tsx), [OfficerActivityLogView.tsx](../src/components/officer/OfficerActivityLogView.tsx), [OfficerSecondaryViews.tsx](../src/components/officer/OfficerSecondaryViews.tsx), [OfficerBadges.tsx](../src/components/officer/OfficerBadges.tsx), [ProvenanceBadge.tsx](../src/components/officer/ProvenanceBadge.tsx).
- Landing Page (Core & Boundaries): [LandingPage.tsx](../src/landing/LandingPage.tsx), [LandingNav.tsx](../src/landing/LandingNav.tsx), [LandingFooter.tsx](../src/landing/LandingFooter.tsx), [LandingCinematicScene.tsx](../src/landing/LandingCinematicScene.tsx), [primitives.tsx](../src/landing/primitives.tsx), [cinematic.tsx](../src/landing/cinematic.tsx), [choreography.ts](../src/landing/choreography.ts), [copy.ts](../src/landing/copy.ts), [HeroChapter.tsx](../src/landing/chapters/HeroChapter.tsx), [TrackingChapter.tsx](../src/landing/chapters/TrackingChapter.tsx), [OutcomeChapter.tsx](../src/landing/chapters/OutcomeChapter.tsx), [CinematicCanvas.tsx](../src/landing/three/CinematicCanvas.tsx), [lazy.ts](../src/landing/three/lazy.ts), plus complete import/regex scans across all remaining landing files.

### Relevant Exclusions & Reasons
- `node_modules/` — installed third-party packages (excluded from ordinary source inspection).
- `.git/` — Git object database (inspected only via `git --no-optional-locks`).
- `dist/` — compiled Vite output (inspected for asset sizes only, not source).
- `graphify-out/cache/` & `.graphify_*.json` — generated graphify AST cache.
- `.gravitas/sessions/*` — agent session metadata, not runtime application code.
- `PDFS/*.pdf` — binary architectural PDFs (7 files); not directly parsed during this frontend source audit.
- Internal landing chapter sub-visuals (`SilenceStage.tsx`, `BeyondWordsStage.tsx`, `OpticalClarityStage.tsx`, `passage/*`, `thread/*`, `three/fingerprint.tsx`, `three/common.tsx`) — scanned for imports/APIs/security patterns; full line-by-line reading skipped because they are protected landing-only visuals with zero citizen imports.

### Inaccessible Resources & Unverified Areas
- Live CIPHER backend services, API gateway, n8n workflow definitions (`00`–`05`), PostgreSQL/pgvector schemas, authentication/OIDC service, and external channel webhooks (Telegram, WhatsApp, Gmail) — **not present in workspace (`BLOCKED`)**.
- Live runtime performance (LCP/INP/CLS/FPS), rendered visual contrast, and multi-viewport browser behavior — **deferred (`UNVERIFIED`)**.

---

## Section 4 — Repository Architecture

### Annotated Directory Tree (`VERIFIED`)

```text
E:/Projects/Cipher/
├── index.html                        # Vite HTML shell (#root, title, /favicon.png) [SHARED/PROTECTED]
├── package.json                      # React 19, Vite 8, Tailwind v4, Motion, Three/R3F, Lucide [SHARED]
├── pnpm-lock.yaml                    # Primary lockfile (matches .mise.toml pnpm 10.34.3) [SHARED]
├── package-lock.json                 # Secondary npm lockfile — lockfile drift risk [SHARED/REDUNDANT]
├── tsconfig.json                     # TS strict mode, @/* -> ./src/* alias, noEmit [SHARED]
├── vite.config.ts                    # react(), tailwindcss(), @ alias, port 8443 [SHARED]
├── .mise.toml                        # node 22, pnpm 10.34.3 [TOOLING]
├── .env.local                        # Gitignored; contains VERCEL_OIDC_TOKEN only [LOCAL/IGNORED]
├── .vercel/                          # Vercel project link metadata [LOCAL/IGNORED]
├── dist/                             # Pre-existing Vite build output (ignored) [GENERATED]
├── docs/
│   └── PROTOTYPE_IMPLEMENTATION_PLAN.md  # Prototype architecture & officer plan [DOCS]
├── PDFS/                             # 7 architecture PDFs + CIPHER_calude 2.md spec [DOCS/REFERENCE]
├── graphify-out/                     # Knowledge graph output + cache [GENERATED]
├── .gravitas/                        # Prior agent session contracts/status [TOOLING]
├── public/
│   └── favicon.png                   # Site icon [SHARED/PROTECTED]
└── src/
    ├── main.tsx                      # ReactDOM.createRoot -> <StrictMode><App /></StrictMode> [ENTRY]
    ├── index.css                     # Google Fonts @import, Tailwind v4 @theme tokens, @layer base, keyframes [SHARED/PROTECTED]
    ├── vite-env.d.ts                 # vite/client triple-slash reference [SHARED]
    ├── App.tsx                       # 990-line monolith: hash router + Landing/Officer host + ALL Citizen Portal state/logic/shell [HIGH COUPLING]
    ├── assets/landing/               # 7 WebP plates (6 active in landing; hero-citizen.webp unused) [PROTECTED LANDING]
    ├── components/
    │   ├── ArchitecturalLattice.tsx  # Shared animated SVG-mask lattice ('landing'|'portal'|'officer') [SHARED/PROTECTED]
    │   ├── BrandMark.tsx             # CipherLogoMark (SHARED/PROTECTED), CipherAssistantMark, WhatsAppLineIcon, JaaliAccentMotif, SuccessEmblemIllustration
    │   ├── Header.tsx                # Citizen Portal sticky header (hardcoded 'AK' initials) [CITIZEN-ONLY -> REPLACE]
    │   ├── WorkflowBar.tsx           # Citizen intake 6-step bar & progress indicator [CITIZEN-ONLY -> REPLACE]
    │   ├── screens/                  # 8 files: ALL existing Citizen Portal screens [CITIZEN-ONLY -> REPLACE/REUSE LOGIC]
    │   └── officer/                  # 8 files: Officer Operations Console & 9-module Intelligence Workspace [PROTECTED OFFICER]
    ├── data/
    │   ├── translations.ts           # LANGUAGES (SHARED/PROTECTED with LandingNav) + UI_COPY (Citizen-only, contains voiceSampleTranscript) [MIXED]
    │   └── seedGrievances.ts         # 3 synthetic officer grievances + intelligence reports [OFFICER-ONLY/PROTECTED]
    ├── landing/                      # 42 files: 8 chapters + choreography + 3D R3F scene (lazy-loaded) [PROTECTED LANDING]
    ├── services/
    │   └── cipherDataService.ts      # 823-line localStorage prototype service [SHARED: OFFICER + CITIZEN]
    └── types/
        ├── cipher.ts                 # LanguageCode (SHARED/PROTECTED) + Citizen portal draft/chat/evidence/report types [MIXED]
        └── cipher-intelligence.ts    # Officer + shared workflow/intelligence/notification types [SHARED: OFFICER + CITIZEN]
```

### Technology Stack Audit (`VERIFIED`)

| Package | Declared | Resolved (`pnpm-lock.yaml`) | Actual Usage | Consumers | Shared? | Future Citizen Portal Role | Removal Risk |
|---|---|---|---|---|---|---|---|
| `react` | `^19.0.0` | `19.2.4` | Core UI runtime | All `.tsx` | Yes | Essential | Breaks entire app |
| `react-dom` | `^19.0.0` | `19.2.4` | `createRoot` mount | `src/main.tsx` | Yes | Essential | Breaks entire app |
| `lucide-react` | `^1.81.0` | `1.81.0` | UI icons | Landing, Citizen, Officer | Yes | Essential | Breaks all portals |
| `motion` | `^14.14.0` | `14.14.0` | `motion/react` animations, `useReducedMotion` | Landing + `ArchitecturalLattice` (NOT used in Citizen screens yet) | Yes | High value for Phases 3.2–3.11 procedural animations | Breaks Landing + Lattice |
| `three` | `^0.187.0` | `0.187.0` | 3D emblem geometry/shaders | `src/landing/three/*` (lazy-loaded) | No (Landing only) | Not needed for Citizen (prefer 2D SVG/Canvas/Motion) | Breaks Landing 3D |
| `@react-three/fiber` | `^9.8.2` | `9.8.2` | R3F Canvas | `src/landing/three/*` | No (Landing only) | Not needed for Citizen | Breaks Landing 3D |
| `@react-three/drei` | `^10.7.9` | `10.7.9` | R3F helpers | `src/landing/three/*` | No (Landing only) | Not needed for Citizen | Breaks Landing 3D |
| `tailwindcss` | `^4.0.0` | `4.2.2` | Utility styling + `@theme` | `src/index.css`, all JSX | Yes | Essential | Breaks all styling |
| `@tailwindcss/vite` | `^4.0.0` | `4.2.2` | Vite CSS plugin | `vite.config.ts` | Yes | Essential | Breaks Tailwind v4 |
| `vite` | `^8.1.7` | `8.1.7` | Dev/build bundler | `package.json`, `vite.config.ts` | Yes | Essential | Breaks build |
| `@vitejs/plugin-react` | `^6.0.0` | `6.0.1` | React Fast Refresh / JSX | `vite.config.ts` | Yes | Essential | Breaks React build |
| `typescript` | `^5.7.0` | `5.9.3` | Static type checking (`strict: true`) | Repo-wide | Yes | Essential (note: no `typecheck` script in `package.json`) | Breaks TS |
| `oxfmt` | `^0.76.0` | `0.76.0` | Formatter (`pnpm format`) | Dev tooling | Yes | Keep | None at runtime |

**Absent libraries (verified NOT installed):** No router (`react-router`, `@tanstack/router`), no data-fetching/query library (`@tanstack/react-query`, `swr`, `axios`), no schema validator (`zod`, `valibot`), no form library (`react-hook-form`), no state store (`zustand`, `redux`), no i18n library (`i18next`), no test runner (`vitest`, `playwright`, `jest`), no linter (`eslint`, `oxlint`).

### Application Bootstrap Audit (`VERIFIED`)
Traced from [index.html](../index.html) → [src/main.tsx](../src/main.tsx) → [src/App.tsx](../src/App.tsx):

```mermaid
flowchart TD
    HTML["index.html (#root)"] --> MAIN["src/main.tsx (StrictMode + index.css)"]
    MAIN --> APP["src/App.tsx (990-line Root + Citizen Monolith)"]
    APP --> LS1["Sync localStorage.getItem('cipher_portal_state_v1') on EVERY render!"]
    APP --> HASH{"window.location.hash"}
    HASH -->|"default / #"| LANDING["LandingPage (src/landing/*)"]
    LANDING --> LAZY3D["Lazy Suspense: CinematicCanvas (Three.js/R3F)"]
    HASH -->|"#/officer*"| OFFICER["OfficerConsoleApp (src/components/officer/*)"]
    OFFICER --> CDS["cipherDataService -> localStorage('cipher_prototype_data_service_v1')"]
    HASH -->|"#/portal*"| CITIZEN["Inline Citizen Shell in App.tsx (ArchitecturalLattice + Header + WorkflowBar + main + footer)"]
    CITIZEN --> SCREENS["8 Citizen Screens (state-switched via activeNav & reportStep)"]
    CITIZEN --> CDS
```

**Bootstrap issues complicating reconstruction (`VERIFIED`):**
1. **Synchronous `localStorage.getItem` + `JSON.parse` executed on EVERY render** inside [src/App.tsx](../src/App.tsx#L174-L181) (an IIFE outside `useState(() => ...)`), even when viewing the Landing Page or Officer Console!
2. **Eager imports of all three portals:** [src/App.tsx](../src/App.tsx#L16-L36) statically imports `LandingPage`, `OfficerConsoleApp`, `cipherDataService` (and transitively `SEED_GRIEVANCES`), and all 8 Citizen screens into the single main bundle (`dist/assets/index-qdeRrEyi.js` is **813 KB**).
3. **No root React ErrorBoundary:** Only `LandingCinematicScene` has a local `PersistentSceneBoundary` for WebGL ([src/landing/LandingCinematicScene.tsx](../src/landing/LandingCinematicScene.tsx#L21-L35)). Any runtime error in the Citizen Portal crashes the entire app.
4. **No global providers:** No AuthProvider, QueryClientProvider, RouterProvider, ToastProvider, or LanguageContext; `language` and callbacks are prop-drilled from `App`.

---

## Section 5 — Routing and Navigation

### Complete Route Inventory (`VERIFIED`)
The application does **NOT** use a URL router. It uses a 2-level hybrid:
- **Level 1 (Top-level portal):** Custom `window.location.hash` inspection + `history.pushState` + `popstate` listener in [src/App.tsx](../src/App.tsx#L197-L237) (`#` / pathname, `#/portal`, `#/officer`).
- **Level 2 (In-portal navigation):** Pure React `useState` (`activeNav: TopNavSection` and `reportStep: ReportStep` in `App.tsx`; `activeNav: OfficerNavSection` in `OfficerConsoleApp.tsx`). None of the sub-screens have URLs!

| Route / Nav Identifier | Definition File | Rendered Component | Direct URL Nav? | Refresh Safe? | Browser History? | Auth Required? | Current Data Source |
|---|---|---|---|---|---|---|---|
| `/` or `#` | [src/App.tsx](../src/App.tsx#L197-L201) | `LandingPage` | Yes | Yes | Top-level only | None | Static `src/landing/*Data.ts` |
| `#/officer` | [src/App.tsx](../src/App.tsx#L199) | `OfficerConsoleApp` | Yes | Yes (resets to `overview`) | Top-level only | **None** (unprotected) | `cipherDataService` + `SEED_GRIEVANCES` |
| `#/portal` (`activeNav='home'`) | [src/App.tsx](../src/App.tsx#L200) | `HomeView` | Yes (always defaults to `home`) | Resets `activeNav` to `home` | No sub-route history | None | `draft` + `INITIAL_SAMPLE_CASE` / `localStorage` |
| `activeNav='report'`, `reportStep='channel-selection'` | [src/App.tsx](../src/App.tsx#L759) | `ChannelSelectionScreen` | **No** | `reportStep` persisted, `activeNav` resets to `home` | **No** | None | `draft.selectedChannel`, `draft.draftId` |
| `activeNav='report'`, `reportStep='ai-chat'` | [src/App.tsx](../src/App.tsx#L769) | `ConversationalIntakeScreen` | **No** | Same as above | **No** | None | `messages`, `draft`, `evidenceItems` |
| `activeNav='report'`, `reportStep='voice-report'` | [src/App.tsx](../src/App.tsx#L784) | `VoiceReportingScreen` | **No** | Same as above | **No** | None | Local mic/Web Speech + `UI_COPY.voiceSampleTranscript` |
| `activeNav='report'`, `reportStep='evidence-upload'` | [src/App.tsx](../src/App.tsx#L793) | `EvidenceUploadScreen` | **No** | `evidenceItems` **NOT persisted** (lost on refresh) | **No** | None | In-memory `evidenceItems` |
| `activeNav='report'`, `reportStep='review-report'` | [src/App.tsx](../src/App.tsx#L807) | `ReviewReportScreen` | **No** | Same; `evidenceItems` lost | **No** | None | `draft`, `evidenceItems` |
| `activeNav='report'`, `reportStep='submission-success'` | [src/App.tsx](../src/App.tsx#L821) | `SubmissionSuccessScreen` | **No** | `activeNav` resets to `home` | **No** | None | `latestSubmitted` (falls back to `INITIAL_SAMPLE_CASE`) |
| `activeNav='grievances'` | [src/App.tsx](../src/App.tsx#L840) | `CaseWorkspaceView` | **No** | Resets to `home` | **No** | None | `submittedReports` + `cipherDataService.getCitizenSafeView` |
| `activeNav='notifications'` | [src/App.tsx](../src/App.tsx#L917) | `NotificationsView` | **No** | Resets to `home` | **No** | None | `notifications` + `cipherDataService.listNotifications` |
| `activeNav='help'` | [src/App.tsx](../src/App.tsx#L949) | `HelpView` | **No** | Resets to `home` | **No** | None | Static JSX FAQs |
| `activeNav='profile'` | [src/App.tsx](../src/App.tsx#L951) | `ProfileView` | **No** | Resets to `home` | **No** | None | `draft.contactPreference` + hardcoded `Aarav Kulkarni` |
| Authentication / Sign-In | — | **MISSING** | N/A | N/A | N/A | — | `onSignIn` on Landing bypasses auth straight to `HomeView` |
| Individual Case URL (`/grievances/:id`) | — | **MISSING** | N/A | N/A | N/A | — | Internal `selectedRef` state only |
| 404 / Fallback Route | — | **MISSING** | Any unknown hash renders `LandingPage` | — | — | — | Silent fallback to `landing` ([src/App.tsx](../src/App.tsx#L200)) |

### Navigation Behavior Audit (`VERIFIED` Static Findings)
1. **Broken/Ignored Landing Footer Target (`onOpenPortal('awareness')`):** [LandingFooter.tsx](../src/landing/LandingFooter.tsx#L29) passes `'awareness'` to `onOpenPortal`, and `AwarenessView` exists in [PortalSecondaryViews.tsx](../src/components/screens/PortalSecondaryViews.tsx#L313), yet [src/App.tsx](../src/App.tsx#L675-L678) ignores the argument and always sets `activeNav('help')` (`AwarenessView` is dead code).
2. **Unused Duplicate Tracking Component:** `TrackReportView` ([PortalSecondaryViews.tsx](../src/components/screens/PortalSecondaryViews.tsx#L152-L308)) is exported but never imported or rendered anywhere.
3. **Workflow Stepper Allows Bypassing Review/Confirmation:** In [WorkflowBar.tsx](../src/components/WorkflowBar.tsx#L131-L151), every step button — including `5. Acknowledgement` (`submission-success`) — is freely clickable at any time, allowing a citizen to jump directly to the "Your report has been submitted" screen without confirming or submitting, where it displays `INITIAL_SAMPLE_CASE` (`CIP-2026-00125`)!
4. **Missing `hashchange` listener:** [src/App.tsx](../src/App.tsx#L216-L228) listens only to `popstate`, not `hashchange`.
5. **Notification Deep-Link Drops Case Selection:** Clicking `Open {n.referenceId} in Case Workspace` in [NotificationsView](../src/components/screens/PortalSecondaryViews.tsx#L509-L517) calls `onOpenGrievance()` with **no referenceId argument** ([src/App.tsx](../src/App.tsx#L945)), always opening `reports[0]` instead of the clicked notification's grievance.
6. **Supplemental Evidence From Case Workspace Routes Into Draft Uploader:** Clicking `+ Stage Supplemental Evidence` in [CaseWorkspaceView.tsx](../src/components/screens/CaseWorkspaceView.tsx#L431-L437) navigates to `reportStep = 'evidence-upload'` ([src/App.tsx](../src/App.tsx#L912)), which attaches files to the *active intake draft* rather than the *submitted case*!
7. **State Loss on Refresh:** `evidenceItems` is never persisted to `localStorage`; refreshing on `evidence-upload` or `review-report` silently drops all staged files and resets `activeNav` to `'home'`.

### Route Compatibility Matrix (Future Preservation)

| Existing Entry / Hash | Callback / Trigger | Future Recommendation |
|---|---|---|
| `#` / `/` (Landing Page) | Default root, Citizen Header logo, Officer `Exit Demo` | **Preserve unchanged** |
| `#/officer` (Officer Console) | LandingNav `Officer (Demo)` | **Preserve unchanged** |
| `#/portal` (via `onSignIn` / `Citizen Portal`) | Landing `TrackingChapter`, `OutcomeChapter`, Officer `Citizen Portal` | **Preserve URL (`#/portal`), replace implementation** with new Citizen Home shell |
| Landing `onReport` (`Report an Incident`) | LandingNav, HeroChapter, OutcomeChapter | **Preserve callback contract**; map to `#/portal/intake` (or `#/portal/new`) in reconstructed router |
| Landing `onOpenPortal('help' \| 'awareness')` | `LandingFooter` | **Preserve callback contract**; route `'help'` and `'awareness'` honestly to `#/portal/help` / `#/portal/help#safety` |
| Officer `onOpenCitizenPortal` | `OfficerConsoleApp` | **Preserve callback contract**; route to `#/portal/grievances` |
| New Citizen Sub-Routes (`/intake`, `/workspace/:draftId`, `/evidence`, `/review`, `/receipt/:refId`, `/grievances`, `/grievances/:refId`, `/notifications`, `/profile`, `/help`) | New Citizen Portal router | **Introduce under `#/portal/...` hash-subroutes** (or coordinate with Vite/Vercel SPA rewrites if adopting History API) so back/forward/refresh/deep-linking work cleanly without affecting Landing `#chapter` anchor IDs! |

> **Architectural Warning:** Because the Landing Page uses `#home`, `#problem`, `#intake`, `#intelligence`, `#evidence`, `#routing`, `#tracking`, `#mission` element IDs for in-page anchor scrolling ([LandingNav.tsx](../src/landing/LandingNav.tsx#L18-L23)), any hash-based routing for the Citizen Portal **must** remain strictly namespaced under `#/portal/...` (with leading slash) to avoid colliding with Landing anchor IDs.

---

## Section 6 — Citizen Screen Inventory

All 8 files in `src/components/screens/` plus `Header.tsx` and `WorkflowBar.tsx` were audited in full (`VERIFIED`):

| # | Screen Name | File & Component | Entry Mechanism | Primary / Secondary Actions | State & Data Dependencies | Synthetic Dependencies | Accessibility / Responsive Concerns | Reconstruction Action |
|---|---|---|---|---|---|---|---|---|
| 1 | **Citizen Home** | [PortalSecondaryViews.tsx](../src/components/screens/PortalSecondaryViews.tsx#L36-L141) (`HomeView`) | `activeNav='home'`, Landing `onSignIn` | Report Grievance, My Grievances, View latest case, Resume AI Conversation | `language`, `draft` (unused prop!), `submittedReport` | Always shows `View CIP-2026-00125` and `Resume AI Conversation` for fake draft | Hardcoded English body/cards (only H1 & 2 buttons translated); generic 3-card layout | **REPLACE** |
| 2 | **Channel Selection** | [ChannelSelectionScreen.tsx](../src/components/screens/ChannelSelectionScreen.tsx#L37-L332) (`ChannelSelectionScreen`) | `reportStep='channel-selection'`, Landing `onReport` | Select 6 channels; copy draft code; Dial 112 | `language`, `selectedChannel`, `draftId` | Hardcoded fake helpline `1800-112-4400`, WhatsApp `+91 20 2612 0100`, email `intake@cipher-portal.in`; fake `CIP-DRAFT-842` | Uses `<div role="button">` instead of `<button>`; `role="dialog"` has no focus management or Escape close; channel card titles/descriptions hardcoded English | **REPLACE** |
| 3 | **AI Chat + Live Draft Split** | [ConversationalIntakeScreen.tsx](../src/components/screens/ConversationalIntakeScreen.tsx#L63-L773) (`ConversationalIntakeScreen`) | `reportStep='ai-chat'` | Send chat, quick reply chips, inline voice (fake), quick attach (fake), inline field edit/confirm, open Evidence, Review Report | `messages`, `isAssistantTyping`, `draft`, `evidenceItems`, `language` | `INITIAL_MESSAGES` (7 fake turns), `INITIAL_DRAFT` (fake theft), fake `setTimeout` replies, fake inline voice transcription, fake quick-attach PDF, hardcoded theft quick-reply chips | Fixed `min-h-[640px] max-h-[780px]` container risks cramped/nested scrolling on 320×640 & 375×812; mobile bottom sheet lacks `role="dialog"` / Escape key; single-line `<input type="text">` instead of multiline `<textarea>` | **REPLACE** |
| 4 | **Voice Reporting Studio** | [VoiceReportingScreen.tsx](../src/components/screens/VoiceReportingScreen.tsx#L35-L745) (`VoiceReportingScreen`) | `reportStep='voice-report'` | Start/Pause/Resume/Stop mic recording, live Web Speech transcript, playback, edit transcript, Use Transcript, Retake, Try Offline Demo Sample | Local media refs (`MediaRecorder`, `AudioContext`, `SpeechRecognition`), `language` | `Try Offline Demo Sample` injects `UI_COPY.voiceSampleTranscript` + fake playback timer; `App.tsx` `handleApplyVoiceTranscript` hardcodes `"SIM card blocked immediately..."` into `additionalInfo`! | Real Web Audio & `MediaRecorder` logic is solid! Bug: `useEffect` cleanup depends on `[audioUrl]`, which stops media resources prematurely when `audioUrl` changes; `any` types on SpeechRecognition; mostly English chrome | **REUSE LOGIC** (mic/analyser hook), **REPLACE UI** & remove demo sample/fake SIM text |
| 5 | **Evidence Upload** | [EvidenceUploadScreen.tsx](../src/components/screens/EvidenceUploadScreen.tsx#L37-L453) (`EvidenceUploadScreen`) | `reportStep='evidence-upload'` | Drag-and-drop / Choose Files, Replace, Remove, Retry, edit citizen description, Back/Review | `evidenceItems`, `language` | `App.tsx` simulates upload via `setInterval` (+22%/550ms) and injects fake `aiSuggestedSummary`; `onSimulateUploadState` prop is passed but unused in screen (still called via `handleQuickAttachFromChat`) | **Memory leak:** `URL.createObjectURL(file)` in `App.tsx:445` is **never revoked** on remove/replace/unmount; `video` lacks captions; `replace` and `remove` buttons are 36×36px (`w-9 h-9`, under 44px touch target); hardcoded English | **REUSE LOGIC** (validation), **REPLACE UI** |
| 6 | **Review & Confirm Report** | [ReviewReportScreen.tsx](../src/components/screens/ReviewReportScreen.tsx#L39-L569) (`ReviewReportScreen`) | `reportStep='review-report'` | Inline edit Section 1 & Notes, toggle SMS/WhatsApp/Email prefs, check confirmation, Confirm & Submit | `draft`, `evidenceItems`, `language` | Hardcoded routing text `(Pune Station / Shivajinagar jurisdiction)`; fake `setTimeout(1150ms)` before `onConfirmSubmit`; local edit buffers (`locBuf` etc.) never resync if `draft` prop updates | Form inputs in Section 1 edit mode have `<label>` without `htmlFor`/`id` association; `Confirm & Submit` is not disabled when unchecked (uses `aria-disabled`), sticky mobile bar overlaps content if `pb-28` insufficient | **REPLACE** |
| 7 | **Submission Acknowledgement** | [SubmissionSuccessScreen.tsx](../src/components/screens/SubmissionSuccessScreen.tsx#L24-L265) (`SubmissionSuccessScreen`) | `reportStep='submission-success'` (also directly reachable from `WorkflowBar`!) | Copy Reference ID, Download `.txt` Acknowledgement, Track My Report, Start New Report | `submittedReport`, `language` | Displays client-generated `CIP-2026-00125`+ ID as official registration; `Start New Report` resets draft back to `INITIAL_DRAFT` (synthetic theft case!) with `Math.random` draftId | Legitimate `.txt` Blob download properly revokes URL; static SVG emblem; English-only next steps | **REPLACE** |
| 8 | **My Grievances & Case Workspace** | [CaseWorkspaceView.tsx](../src/components/screens/CaseWorkspaceView.tsx#L60-L643) (`CaseWorkspaceView`) | `activeNav='grievances'` | Lookup by ref ID, switch cases, 6 tabs (Overview, Timeline, Evidence, Companion, Communication, Actions), send reply, submit action | `reports`, `cipherDataService.getCitizenSafeView()` | Pre-loaded with `INITIAL_SAMPLE_CASE`; hardcoded 3-step `milestones`; hardcoded 3-Q&A `companionQA`; hardcoded `'Aarav Kulkarni (Citizen)'` author in `App.tsx`; lookup for nonexistent ID silently falls back to `reports[0]`! | Tabs lack `aria-controls` / `role="tabpanel"` / Arrow-key navigation; if `reports` were empty `activeCase.referenceId` at line 88 would throw TypeError (crash); English-only | **REPLACE** |
| 9 | **Notifications** | [PortalSecondaryViews.tsx](../src/components/screens/PortalSecondaryViews.tsx#L443-L524) (`NotificationsView`) | `activeNav='notifications'` | Filter (all/official/draft), Mark all read, Open case | `notifications` + `cipherDataService.listNotifications` | Initial local draft notif + `· Simulated Delivery` officer-triggered notifs; `Mark all as read` does **not** mark `cipherDataService` notifications read (they stay unread forever!) | English-only; `onOpenGrievance` ignores `n.referenceId` | **REPLACE** |
| 10 | **Help & Support** | [PortalSecondaryViews.tsx](../src/components/screens/PortalSecondaryViews.tsx#L379-L438) (`HelpView`) | `activeNav='help'`, Landing Footer | Read emergency 112 notice & 4 static FAQs | None | Example ID `CIP-2026-00125` in FAQ copy (illustrative) | English-only; `112` not wrapped in `tel:112` link here | **REPLACE** (preserve accurate procedural FAQ copy) |
| 11 | **Citizen Profile** | [PortalSecondaryViews.tsx](../src/components/screens/PortalSecondaryViews.tsx#L526-L635) (`ProfileView`) | `activeNav='profile'` | Edit phone/email, switch language, Save Preferences | `language`, `draft.contactPreference` | Hardcoded avatar `AK`, name `Aarav Kulkarni`, location `Pune, Maharashtra`; saves only into `draft.contactPreference` in `localStorage` | Local `phone`/`email` state does not sync if `draft` changes externally; English-only labels | **REPLACE** |
| 12 | **Dead Screens (`TrackReportView`, `AwarenessView`)** | [PortalSecondaryViews.tsx](../src/components/screens/PortalSecondaryViews.tsx#L152-L377) | **Unreachable** (not imported by `App.tsx`) | N/A | N/A | `TrackReportView` hardcodes `CIP-2026-00125`, `18 Apr 2026`, `Pune Station bus stop`; accepts ANY searched ID and displays the same fake status! | Dead code | **REMOVE CANDIDATE** |

---

## Section 7 — Citizen Capability Matrix

| Capability | Classification | Verified Evidence |
|---|---|---|
| Citizen authentication | **Absent** | No login screen, token flow, or auth guard; Landing `onSignIn` routes straight to `HomeView` ([src/App.tsx](../src/App.tsx#L671-L674)). |
| Citizen profile retrieval | **Synthetic / Simulated** | Hardcoded `Aarav Kulkarni`, `AK`, `Pune, Maharashtra`, `+91 ••••• •4820`, `aarav.k@example.in` ([PortalSecondaryViews.tsx](../src/components/screens/PortalSecondaryViews.tsx#L561-L569), [src/App.tsx](../src/App.tsx#L93-L95)). |
| Language selection | **Local functionality only** (partial coverage) | Works across EN/HI/MR in `LandingPage`, `Header`, `VoiceReportingScreen`, `ProfileView`, persisted in `localStorage`; however ~75%+ of Citizen Portal strings remain hardcoded English. |
| Text reporting | **Synthetic / Simulated** | Input works locally, but `handleSendChatMessage` simulates AI replies via `setTimeout(800ms)` and naive `includes('samsung'\|'iphone'\|'फोन')` string checks ([src/App.tsx](../src/App.tsx#L307-L361)). |
| Voice reporting — inline chat mic | **Synthetic / Simulated** | `ConversationalIntakeScreen` never opens mic; clicking Stop/Transcribe pastes a hardcoded Galaxy S23 string ([ConversationalIntakeScreen.tsx](../src/components/screens/ConversationalIntakeScreen.tsx#L108-L116)). |
| Voice reporting — full studio audio recording | **Local functionality only** | Real `navigator.mediaDevices.getUserMedia({ audio: true })` + `MediaRecorder` + `AudioContext`/`AnalyserNode` ([VoiceReportingScreen.tsx](../src/components/screens/VoiceReportingScreen.tsx#L210-L249)). Audio blob is never uploaded to any backend. |
| Audio playback | **Local functionality only** + **Synthetic fallback** | Plays real recorded `Blob` via `<audio>` when recorded; falls back to fake `setInterval` progress bar for `isDemoPreview` ([VoiceReportingScreen.tsx](../src/components/screens/VoiceReportingScreen.tsx#L101-L134)). |
| Transcription | **Local functionality only** (browser Web Speech) + **Synthetic fallback** | Uses browser `SpeechRecognition`/`webkitSpeechRecognition` (`en-IN`/`hi-IN`/`mr-IN`) — no backend STT API. Also provides `Try Offline Demo Sample` button injecting `UI_COPY.voiceSampleTranscript`. |
| Document / Image / Video upload | **Local functionality only** (selection/validation) + **Synthetic** (upload/processing) | Real `<input type="file">`, drag-drop, 50MB/MIME/extension validation ([src/App.tsx](../src/App.tsx#L411-L465)); actual upload is faked by `setInterval` incrementing progress +22%/550ms and injecting fake `aiSuggestedSummary` ([src/App.tsx](../src/App.tsx#L250-L275)). |
| Evidence preview | **Local functionality only** | Real `URL.createObjectURL(file)` for photo/video/audio ([EvidenceUploadScreen.tsx](../src/components/screens/EvidenceUploadScreen.tsx#L278-L296)); object URLs are never revoked. No PDF/DOC preview. |
| Location input | **Local functionality only** (free text) | Editable text input in draft/review; no geolocation, address autocomplete, or backend geocoding. |
| Conversation / Clarification / Missing-info | **Synthetic / Simulated** | Pre-seeded 7-message chat + hardcoded keyword reply + static 2-item `missingItems` check in `ReviewReportScreen` ([src/App.tsx](../src/App.tsx#L99-L145), [ReviewReportScreen.tsx](../src/components/screens/ReviewReportScreen.tsx#L66-L76)). |
| Draft creation & correction | **Local functionality only** (polluted by synthetic initial state) | Inline editing works in `ConversationalIntakeScreen` and `ReviewReportScreen`, persisted to `localStorage`; starts pre-filled with synthetic `INITIAL_DRAFT`. |
| Structured grievance review & confirmation | **UI only / Simulated** | Explicit checkbox exists, but submit runs `setTimeout(1150ms)` then creates local record without backend call ([ReviewReportScreen.tsx](../src/components/screens/ReviewReportScreen.tsx#L93-L104)). |
| Registration & Grievance reference retrieval | **Synthetic / Simulated** | Generates sequential client-side ID `CIP-2026-${125 + length}` locally ([src/App.tsx](../src/App.tsx#L570-L571)). |
| Grievance listing & individual retrieval | **Local functionality only** (polluted by synthetic seed) | Reads local `submittedReports` (seeded with `INITIAL_SAMPLE_CASE`) + enriches from local `cipherDataService`. |
| Grievance search & filtering | **UI only / Broken** | `CaseWorkspaceView` search only matches exact `referenceId` in local array and silently falls back to `reports[0]` on mismatch ([CaseWorkspaceView.tsx](../src/components/screens/CaseWorkspaceView.tsx#L84-L86)). No status/date/keyword filtering. |
| Status tracking & Lifecycle timeline | **Synthetic / Simulated** | Hardcoded 3-step `milestones` array mapped loosely to local `cipherDataService` `workflowStatus` ([CaseWorkspaceView.tsx](../src/components/screens/CaseWorkspaceView.tsx#L127-L154)). |
| Departmental information | **Synthetic / Simulated** | Hardcoded `'Pune City Grievance Cell — Shivajinagar / Railway Station Desk (Subject to verification)'` ([src/App.tsx](../src/App.tsx#L167), [L580](../src/App.tsx#L580)). |
| Additional info requests & Citizen responses | **Local functionality only** (cross-portal demo) | Officer can record `CITIZEN_VISIBLE` clarification in local `cipherDataService`; citizen reply/actions append to local `cipherDataService` and `submittedReports` with hardcoded author `Aarav Kulkarni (Citizen)`. No backend API. |
| Notifications | **Synthetic / Simulated** | Local array + `cipherDataService` `PORTAL_SIMULATED` items explicitly tagged `· Simulated Delivery` ([src/App.tsx](../src/App.tsx#L929)). |
| Communication history | **Local functionality only** | Merged in-memory from local `r.communications` + `cipherDataService` `HUMAN_OFFICER` events ([src/App.tsx](../src/App.tsx#L691-L704)). |
| Resolution retrieval & Feedback | **Absent** | No resolution document viewer, outcome acknowledgement, or citizen satisfaction feedback mechanism. |
| Reopening or escalation | **Local functionality only / Misleading** | `CaseWorkspaceView` Actions tab has `Request Reopening`, which calls `recordWorkflowAction` with `actionType: 'CITIZEN_DISPUTE_REOPEN'` **without `targetStatus`**, so status never changes and nothing reaches a backend ([src/App.tsx](../src/App.tsx#L881-L890)). |
| Telegram intake | **Absent** | Zero references to Telegram anywhere in the repository. |
| WhatsApp / Email / Phone intake | **Synthetic / UI only** | `ChannelSelectionScreen` displays fabricated phone (`1800-112-4400`), WhatsApp (`+91 20 2612 0100`), and email (`intake@cipher-portal.in`) with no links, verification, or backend sync ([ChannelSelectionScreen.tsx](../src/components/screens/ChannelSelectionScreen.tsx#L220-L234)). |
| Emergency assistance | **Legitimate static UI** | `tel:112` links and clear non-emergency disclaimers in `App.tsx`, `ChannelSelectionScreen`, `HelpView`, `LandingNav`, `LandingFooter`, `OutcomeChapter`. No false claims of automated emergency dispatch. |
| Session management | **Absent** | No sign-out, session expiration, token refresh, or clear-session button. |
| Accessibility preferences | **Absent** | Relies solely on OS `prefers-reduced-motion`; no user-configurable font-size, high-contrast, or screen-reader mode toggles. |

---

## Section 8 — Synthetic-Data Inventory

### Data Classification Summary (`VERIFIED`)
- **Category A (Legitimate static interface content):** `UI_COPY` labels (except `voiceSampleTranscript`), `LANGUAGES`, emergency `112` guidance, procedural FIR disclaimers, design tokens.
- **Category B (Genuine citizen input):** Text typed by citizen, files chosen by citizen, microphone audio/Web Speech text recorded by citizen, edits made by citizen.
- **Category C (Genuine backend-derived data):** **NONE currently exists in the repository.**
- **Category D (Legitimate client-generated metadata):** Local file sizes, MIME types, recording elapsed seconds, temporary local object preview URLs.
- **Category E (Prohibited synthetic application data):** Cataloged in full below (SYN-001 through SYN-017).
- **Category F (Development/Officer prototype data):** `src/data/seedGrievances.ts` (`SEED_GRIEVANCES`, `SEED_INTELLIGENCE_REPORTS`), `DEMO_OFFICERS`, `DEMO_DESKS` — explicitly labeled `Synthetic`/`Demo` for the protected Officer Console; must remain isolated from Citizen runtime.
- **Category G (Protected illustrative landing-page content):** `src/landing/*Data.ts` and `src/assets/landing/evidence-bus-stop.webp` — protected landing storytelling sequences; **do not modify**.

### Prohibited Citizen Runtime Synthetic-Data Inventory

| ID | File & Lines | Symbol / Component | Category | Sanitized Description | Runtime Consumer | Citizen-Facing Effect | Reaches Prod? | Masks Backend Failure? | Shared Deps | Severity | Future Replacement | Required Backend Capability | Target Phase |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **SYN-001** | [src/App.tsx](../src/App.tsx#L61-L97) | `INITIAL_DRAFT` | E | Pre-filled theft draft (`CIP-DRAFT-842`, Pune Station bus stop, Yesterday 7:30 PM, phone `+91 ••••• •4820`, email `aarav.k@example.in`) | `App` → `HomeView`, `ChannelSelection`, `ConversationalIntake`, `ReviewReport`, `ProfileView` | New citizen immediately sees someone else's theft complaint & contact details as their own draft | Yes | Yes | None | **P1** | Empty citizen draft initialized only on genuine citizen input/session | Optional draft create/resume API | 3.1 |
| **SYN-002** | [src/App.tsx](../src/App.tsx#L99-L145) | `INITIAL_MESSAGES` | E | 7 pre-written chat messages between assistant and citizen about stolen phone at Pune Station | `ConversationalIntakeScreen` | Citizen opens chat and sees a fabricated conversation already in progress | Yes | Yes | None | **P1** | Empty conversation or single legitimate static welcome prompt / backend session start | Intake conversation API | 3.1 / 3.4 |
| **SYN-003** | [src/App.tsx](../src/App.tsx#L151-L160) | `INITIAL_NOTIFICATIONS` | E | Hardcoded `notif-1` ("Draft saved locally in your browser") | `Header` badge, `NotificationsView` | Unread badge `1` shown on fresh visit before any user action | Yes | No (admits local) | None | **P2** | Genuine backend notifications or honest Empty/Unavailable state | Notifications API | 3.1 / 3.10 |
| **SYN-004** | [src/App.tsx](../src/App.tsx#L162-L171), [L684](../src/App.tsx#L684) | `INITIAL_SAMPLE_CASE` | E | Pre-seeded submitted case `CIP-2026-00125` (`18 Apr 2026`, Pune City Grievance Cell) | `HomeView`, `SubmissionSuccessScreen`, `CaseWorkspaceView` | Citizen sees an existing filed case they never submitted | Yes | Yes | None | **P0** | Genuine backend grievance list or honest Empty/Unavailable/Unauthorized state | Grievance list/get API | 3.1 / 3.8 |
| **SYN-005** | [src/App.tsx](../src/App.tsx#L570-L593) | `handleConfirmAndSubmitReport` | E | Client-invented ref ID `CIP-2026-00125+` and hardcoded department `Pune City Grievance Cell` | `SubmissionSuccessScreen`, `CaseWorkspaceView`, `cipherDataService` | Displays official-looking reference ID and receipt without server registration | Yes | **Yes (Critical)** | Calls `cipherDataService` | **P0** | Backend-issued reference ID on confirmed 2xx response; Honest Unavailable/Error otherwise | `grievance.confirm` / registration API | 3.1 / 3.7 |
| **SYN-006** | [src/App.tsx](../src/App.tsx#L264-L266), [L478-L527](../src/App.tsx#L478-L527) | `handleSimulateUploadState` & upload interval | E | Fake `Samsung_Galaxy_S23_Tax_Invoice_IMEI.pdf`, `Pune_Station_Bus_Bay_Photo.jpg`, `Bus_Stop_Clip_Raw.mov`, and hardcoded `aiSuggestedSummary` | `EvidenceUploadScreen`, `ConversationalIntakeScreen` (via paperclip icon!) | Clicking paperclip in chat silently injects a fake Galaxy S23 PDF; uploading any real file prints fake "device purchase details" AI summary | Yes | Yes | None | **P1** | Genuine file picker + genuine backend upload/extraction or honest "Extraction unavailable" | Evidence upload & processing API (`04`) | 3.1 / 3.6 |
| **SYN-007** | [src/App.tsx](../src/App.tsx#L372-L378) | `handleApplyVoiceTranscript` | E | Injects hardcoded `"SIM card blocked immediately after incident"` into `additionalInfo` regardless of what citizen spoke | `VoiceReportingScreen` → `ConversationalIntakeScreen` | Corrupts genuine citizen voice report with fabricated factual claim | Yes | No | None | **P0** | Use **only** citizen-reviewed transcript; never inject unstated facts | Intake / STT API | 3.1 / 3.4 |
| **SYN-008** | [src/App.tsx](../src/App.tsx#L848), [L863](../src/App.tsx#L863) | `onAddCommunication` | E | Hardcoded citizen name `'Aarav Kulkarni (Citizen)'` | `CaseWorkspaceView`, `cipherDataService` | Attributes citizen communications to a fictional identity | Yes | Yes | `cipherDataService` | **P1** | Authenticated citizen profile name or anonymous session label | Auth / Profile API | 3.1 / 3.10 |
| **SYN-009** | [src/components/Header.tsx](../src/components/Header.tsx#L32) | `citizenInitials = 'AK'` | E | Default prop `'AK'` for Aarav Kulkarni | `Header` | Displays fictional user avatar initials in global citizen header | Yes | Yes | None | **P2** | Derived from authenticated profile or generic user icon when unauthenticated | Auth / Profile API | 3.2 / 3.10 |
| **SYN-010** | [src/components/screens/PortalSecondaryViews.tsx](../src/components/screens/PortalSecondaryViews.tsx#L561-L569) | `ProfileView` | E | Hardcoded `AK`, `Aarav Kulkarni`, `Pune, Maharashtra` | `ProfileView` | Displays fake citizen identity as logged-in profile | Yes | Yes | None | **P1** | Genuine authenticated citizen profile or Unauthorized/Sign-in state | Auth / Profile API | 3.1 / 3.10 |
| **SYN-011** | [src/components/screens/ChannelSelectionScreen.tsx](../src/components/screens/ChannelSelectionScreen.tsx#L220-L234) | `assistedModalChannel` | E | Hardcoded helpline `1800-112-4400`, WhatsApp `+91 20 2612 0100`, email `intake@cipher-portal.in` | `ChannelSelectionScreen` | Directs citizens to unverified/invented phone/WhatsApp/email endpoints claiming draft sync | Yes | Yes | Note: `LandingFooter` also shows `1800-112-4400` & `support@cipher-portal.in` (protected) | **P0** | Verified backend channel status (`modes.status` or equivalent) + verified endpoints, or Honest Unavailable state | Channel availability & config API | 3.1 / 3.4 / 3.10 |
| **SYN-012** | [src/components/screens/ConversationalIntakeScreen.tsx](../src/components/screens/ConversationalIntakeScreen.tsx#L108-L116), [L147-L161](../src/components/screens/ConversationalIntakeScreen.tsx#L147-L161) | `handleFinishInlineVoice`, `quickSuggestions` | E | Fake inline voice returns hardcoded Galaxy S23 text (EN/HI/MR); quick-reply chips assume user had a Galaxy S23 stolen at Pune Station | `ConversationalIntakeScreen` | Clicking mic in chat fabricates a stolen Samsung statement without recording anything | Yes | Yes | None | **P1** | Genuine mic capture + backend STT (or redirect to real Voice Recorder); remove theft-specific chips | Voice / Intake API | 3.1 / 3.4 |
| **SYN-013** | [src/data/translations.ts](../src/data/translations.ts#L105-L106), [L153-L154](../src/data/translations.ts#L153-L154), [L201-L202](../src/data/translations.ts#L201-L202) | `UI_COPY.*.voiceSampleTranscript` | E | Hardcoded EN/HI/MR Galaxy S23 bus-stop theft transcripts | `VoiceReportingScreen` (`Try Offline Demo Sample`) | Allows injecting fabricated theft testimony into citizen's live draft | Yes | Yes | `translations.ts` also exports `LANGUAGES` (shared with `LandingNav`) | **P1** | Remove demo sample feature completely from Citizen Portal | None (remove) | 3.1 / 3.4 |
| **SYN-014** | [src/components/screens/ReviewReportScreen.tsx](../src/components/screens/ReviewReportScreen.tsx#L431) | Section 03 routing note | E | Hardcoded `(Pune Station / Shivajinagar jurisdiction)` in routing copy | `ReviewReportScreen` | Misleads any citizen outside Pune Station about where their report routes | Yes | Yes | None | **P1** | Render backend-proposed routing desk from `grievance.review`, or omit desk until backend confirms | Review / Routing API | 3.1 / 3.7 |
| **SYN-015** | [src/components/screens/CaseWorkspaceView.tsx](../src/components/screens/CaseWorkspaceView.tsx#L112-L154) | `companionQA`, `milestones` | E | Hardcoded 3-item timeline & 3-item "AI Case Companion" Q&A | `CaseWorkspaceView` | Presents static template text as dynamic AI companion & official timeline | Yes | Yes | None | **P1** | Genuine backend lifecycle events + genuine companion/help separation | Case detail / Timeline API | 3.1 / 3.8 |
| **SYN-016** | [src/components/screens/PortalSecondaryViews.tsx](../src/components/screens/PortalSecondaryViews.tsx#L152-L308) | `TrackReportView` | E (Dead code) | Hardcoded `CIP-2026-00125`, `18 Apr 2026`, `Pune Station bus stop`; renders fake status for ANY typed ID | Unused (exported) | None currently, but hazardous if re-wired | No (dead) | Yes | None | **P2** | Remove dead component during reconstruction | Case lookup API | 3.1 |
| **SYN-017** | [src/App.tsx](../src/App.tsx#L830) | `onStartNewReport` | E | Resets new report to `{ ...INITIAL_DRAFT, draftId: 'CIP-DRAFT-...' }` | `SubmissionSuccessScreen` | Starting a "new report" reloads the synthetic stolen-phone draft | Yes | Yes | None | **P1** | Clean empty draft state | Draft init API | 3.1 |

---

## Section 9 — Simulated Behavior Inventory

### A. Simulated Intelligence (`VERIFIED`)

| Behavior | File & Lines | Trigger | What It Consumes / Produces | Backend Request? | Disclosed as Simulated? | Citizen Risk | Replacement |
|---|---|---|---|---|---|---|---|
| **Scripted AI Chat & Keyword Extraction** | [src/App.tsx](../src/App.tsx#L307-L361) | Sending any chat message | Checks `.includes('samsung'\|'iphone'\|'फोन')` and `.includes('upload'\|'bill'\|'invoice')`; waits `setTimeout(800ms)`; appends text to `additionalInfo` and emits 1 of 2 hardcoded strings per language | **No** | **No** (UI shows `"CIPHER AI Assistant · Ready"` and `"CIPHER is updating your draft..."`) | Citizen believes AI understood their incident and structured their legal/grievance record | Genuine backend intake/conversation API (`message.online` or equivalent) |
| **Fake Inline Voice Dictation** | [ConversationalIntakeScreen.tsx](../src/components/screens/ConversationalIntakeScreen.tsx#L89-L116), [L580-L622](../src/components/screens/ConversationalIntakeScreen.tsx#L580-L622) | Clicking composer mic button | Runs 1s counter + CSS `.waveform-bar` decorative pulse; clicking "Transcribe" pastes hardcoded Galaxy S23 string | **No** | **No** (says `"Listening in English..."`) | Directly fabricates testimony in citizen's input box | Real mic capture hook + backend STT API |
| **Fake Voice SIM-Card Enrichment** | [src/App.tsx](../src/App.tsx#L363-L379) | Clicking `Use This Transcript` in `VoiceReportingScreen` | Silently sets `additionalInfo` to `"SIM card blocked immediately after incident (from citizen-reviewed voice statement)."` | **No** | **No** (even marks `origin: 'confirmed'`) | Falsifies citizen-confirmed statement! | Only apply actual citizen-approved transcript |
| **Simulated File Upload & Fake OCR/AI Extraction** | [src/App.tsx](../src/App.tsx#L250-L275), [L428-L447](../src/App.tsx#L428-L447) | Adding/replacing any file in `EvidenceUploadScreen` | `setInterval(550ms)` increments `progress += 22` from `28` to `100`, then sets `aiSuggestedSummary = 'Detected document text containing device purchase details and date stamp.'` for EVERY file (even a random photo or audio!) | **No** | Partially (`Staged (Unverified)` badge, but progress says `Uploading X%` and shows fake AI extraction!) | Citizen believes file was uploaded to server and analyzed by AI | Genuine multipart/presigned upload + backend Evidence Processing (`04`) |
| **Chat Paperclip Injects Fake Invoice** | [src/App.tsx](../src/App.tsx#L550-L556) | Clicking paperclip icon in chat composer | If `evidenceItems.length === 0`, calls `handleSimulateUploadState('complete')` injecting `Samsung_Galaxy_S23_Tax_Invoice_IMEI.pdf` | **No** | **No** | Unexpectedly attaches a fake PDF to the citizen's report | Open real file picker or navigate to Evidence Studio with 0 fake files |
| **Fake "AI Case Companion"** | [CaseWorkspaceView.tsx](../src/components/screens/CaseWorkspaceView.tsx#L112-L125), [L471-L514](../src/components/screens/CaseWorkspaceView.tsx#L471-L514) | Opening Companion tab | 3 hardcoded static Q&A strings interpolating `referenceId` and `department` | **No** | Labeled "AI Case Companion Explanation" (implies AI!) | Misrepresents static FAQ buttons as case-aware AI | Static Help/FAQ or genuine backend Case Companion API |

### B. False-Success and Silent-Fallback Inventory (`VERIFIED`)

| Pattern | File & Lines | Mechanism | Risk & Severity |
|---|---|---|---|
| **Fake Submission Latency + Local Registration Receipt** | [ReviewReportScreen.tsx](../src/components/screens/ReviewReportScreen.tsx#L99-L103), [src/App.tsx](../src/App.tsx#L558-L630) | `setTimeout(1150ms)` showing `"Registering Report Securely..."` → fabricates `CIP-2026-00125+` → displays `"Your report has been submitted. Your grievance has been successfully registered with CIPHER."` + downloadable receipt | **P0 Critical:** A citizen in distress could believe an official grievance was filed with authorities when zero network request occurred. (Only a small communication line mentions "Backend submission API is not connected".) |
| **Silent Case-Lookup Fallback** | [CaseWorkspaceView.tsx](../src/components/screens/CaseWorkspaceView.tsx#L84-L86) | `reports.find(...) \|\| reports[0]` — searching for any nonexistent or mistyped Reference ID silently displays `reports[0]` (`CIP-2026-00125`) with zero "Not Found" error! | **P1 High:** Masks missing case / lookup failure by silently showing another case. |
| **Silent `localStorage` Quota / Parse Swallowing** | [src/App.tsx](../src/App.tsx#L178-L180), [L210-L212](../src/App.tsx#L210-L212) | Empty `catch {}` blocks swallow `localStorage` read/write failures while UI continues displaying `Auto-saved` green badge. | **P2 Medium:** Citizen may lose draft work believing it is saved. |
| **False Evidence Preservation Claim** | [ConversationalIntakeScreen.tsx](../src/components/screens/ConversationalIntakeScreen.tsx#L405), [ReviewReportScreen.tsx](../src/components/screens/ReviewReportScreen.tsx#L466) | UI asserts `"Original files preserved"` and `"encrypted and shared exclusively with authorized grievance redressal personnel"` when files exist only in volatile browser RAM (`evidenceItems` is not even in `localStorage`) and are never uploaded or encrypted. | **P0 Critical:** Materially misleads citizens about evidence preservation and custody. |
| **Silent Un-Submitted Acknowledgement Access** | [WorkflowBar.tsx](../src/components/WorkflowBar.tsx#L131-L151) | Clicking step `5. Acknowledgement` directly navigates to `SubmissionSuccessScreen` showing `INITIAL_SAMPLE_CASE` as if newly submitted. | **P1 High:** False success screen reachable without submitting. |

---

## Section 10 — API and Backend Inventory

### Service Modules Discovered (`VERIFIED`)
There is **only one** service file in the entire repository:
- [src/services/cipherDataService.ts](../src/services/cipherDataService.ts) (823 lines) — a **100% synchronous, browser-`localStorage`-only** prototype store (`DEMO_STORE_KEY = 'cipher_prototype_data_service_v1'`). It contains **zero** HTTP calls, base URLs, auth headers, interceptors, retry logic, timeouts, or network abstractions.

### Verification of Referenced CIPHER Workflows & Operations (`VERIFIED` Absent / `BLOCKED`)

| Investigation Lead | Found in `src/`? | Found in Docs/Repo? | Verification Status | Contract Authority |
|---|---|---|---|---|
| `00 — CIPHER Core Grievance Processor` | No | No | **BLOCKED** (not in repo) | None |
| `01 — CIPHER Application API` | No | No | **BLOCKED** (not in repo) | None |
| `02 — CIPHER Telegram Intake` | No | No (Telegram not mentioned) | **BLOCKED** (not in repo) | None |
| `03 — CIPHER Gmail Intake` | No | No (only fabricated `intake@cipher-portal.in` string) | **BLOCKED** (not in repo) | None |
| `04 — CIPHER Evidence Processing` | No | No | **BLOCKED** (not in repo) | None |
| `05 — CIPHER WhatsApp Intake` | No | No (only fabricated `+91 20 2612 0100` string) | **BLOCKED** (not in repo) | None |
| `modes.status` | No | No | **BLOCKED** | Level 5 (Unverified assumption) |
| `health.status` | No | No | **BLOCKED** | Level 5 (Unverified assumption) |
| `telemetry.status` | No | No | **BLOCKED** | Level 5 (Unverified assumption) |
| `message.online` | No | No | **BLOCKED** | Level 5 (Unverified assumption) |
| `message.offline` | No | No | **BLOCKED** | Level 5 (Unverified assumption) |
| `grievance.review` | No | No | **BLOCKED** | Level 5 (Unverified assumption) |
| `grievance.confirm` | No | No | **BLOCKED** | Level 5 (Unverified assumption) |

### Existing Prototype Local Service Operations (`src/services/cipherDataService.ts`)

| Local Method | Consumers | Mutates Store? | Contract Authority | Notes |
|---|---|---|---|---|
| `syncCitizenSubmission(report)` | `App.tsx` (Citizen submit) | Yes (`localStorage`) | Level 3 (Frontend prototype only) | Bridges citizen local submission into officer demo queue; idempotent by `referenceId`. |
| `getCitizenSafeView(grievanceId)` | `App.tsx`, `CaseWorkspaceView.tsx` | No | Level 3 (Frontend prototype only) | Filters `workflowEvents` & `notifications` to `visibility === 'CITIZEN_VISIBLE'`. |
| `recordWorkflowAction(grievanceId, req)` | `App.tsx` (Citizen comm/actions), `OfficerConsoleApp` | Yes (`localStorage`) | Level 3 (Frontend prototype only) | Validates `ALLOWED_STATUS_TRANSITIONS`; citizen transitions restricted to `REOPENED`. |
| `listNotifications(filter)` | `App.tsx` (Citizen), `OfficerConsoleApp` | No | Level 3 (Frontend prototype only) | Returns `SIMULATED_LOCAL_ONLY` notifications. |
| `listGrievances`, `getGrievanceById`, `getIntelligenceReport`, `getEvidenceForGrievance`, `getWorkflowHistory`, `getDashboardMetrics`, `getAvailableWorkflowActions`, `listActivityLog`, `listDemoOfficers`, `listDemoDesks`, `recordIntelligenceReview`, `resetDemoState` | `OfficerConsoleApp` & officer views only | `recordIntelligenceReview`, `resetDemoState` mutate `localStorage` | Level 3 (Officer demo only) | **Protected for Officer Console.** Do not break. |

### Documentation-Level Conceptual Backend References (`Level 2` / `UNVERIFIED` as Live APIs)
- [docs/PROTOTYPE_IMPLEMENTATION_PLAN.md](./PROTOTYPE_IMPLEMENTATION_PLAN.md#L152-L166) and [design.md](../design.md#L117-L123) explicitly confirm that production FastAPI/PostgreSQL APIs, OIDC/RBAC, ML/LLM inference, evidence object storage, and messaging gateways are **not implemented in this repo**.
- [PDFS/CIPHER_calude 2.md](../PDFS/CIPHER_calude%202.md#L94-L173) describes internal backend ML/extraction/duplicate/grouping handoffs to a Master Orchestrator, not citizen-facing HTTP API contracts.

---

## Section 11 — Data-Flow Diagrams

### Current Reality vs. Required Backend Boundary (`VERIFIED`)

```mermaid
flowchart LR
    subgraph Current_Text_and_Voice["1. Text & Voice Intake (CURRENT)"]
        U1["Citizen Types / Speaks"] --> COMP["ConversationalIntake / VoiceReporting"]
        COMP -->|"Text: setTimeout 800ms\nVoice inline: fake string\nVoice studio: real Web Speech + fake SIM note"| APPSTATE["App.tsx React State\n(draft, messages)"]
        APPSTATE --> LS_C["localStorage: cipher_portal_state_v1"]
    end

    subgraph Current_Evidence["2. Evidence Upload (CURRENT)"]
        U2["Citizen Selects File"] --> VAL["validateFile() 50MB/MIME"]
        VAL --> OBJURL["URL.createObjectURL (LEAKED)"]
        OBJURL --> FAKEPROG["App.tsx setInterval +22%/550ms\n+ fake aiSuggestedSummary"]
        FAKEPROG --> RAM["In-Memory evidenceItems\n(LOST ON REFRESH, NEVER UPLOADED)"]
    end

    subgraph Current_Confirm_Track["3. Review, Confirmation & Tracking (CURRENT)"]
        REV["ReviewReportScreen\n(setTimeout 1150ms)"] --> FAKEID["Fabricate CIP-2026-00125+\nHardcode Pune Cell"]
        FAKEID --> RECEIPT["SubmissionSuccessScreen\n(False Official Receipt)"]
        FAKEID --> CDS["cipherDataService.syncCitizenSubmission\n-> localStorage: cipher_prototype_data_service_v1"]
        CDS -->|"getCitizenSafeView()"| TRACK["CaseWorkspaceView\n(3 hardcoded milestones + local comms)"]
        CDS --> OFFICER["OfficerConsoleApp\n(Demo Queue)"]
    end
```

### Target Backend-Driven Data Flow (Future Phases 3.1–3.9)

```mermaid
flowchart LR
    CIT["Citizen Input\n(Text / Real Mic Audio / Real Files)"] --> UI["src/citizen/ UI\n(Presentation Only)"]
    UI --> FEAT["Feature Hooks & State\n(Honest State Machine:\nInitial|Loading|Available|Empty|\nError|Unavailable|Unauthorized|Stale|Uncertain)"]
    FEAT --> SVC["Typed Citizen API Client\n(AbortController, Timeout, Idempotency Key,\nRuntime Schema Validation)"]
    SVC -->|"Verified Endpoints (BLOCKED pending handoff)"| API["CIPHER Application API (01)\n& Orchestrator (00) / Evidence (04)"]
    API -->|"Authoritative Response\n(Server Draft, Clarifications, Evidence Refs,\nConfirmed Ref ID, Real Case Events)"| SVC
    SVC -->|"No Silent Fallback to Synthetic Data"| FEAT
```

**Flow-by-Flow Gap Summary:**
- **Text Intake:** Missing API submission (`message.online`/equivalent), conversation session ID, error/retry UI, multiline input.
- **Voice Intake:** Real `MediaRecorder` + `AnalyserNode` verified; missing audio blob upload to backend STT, cleanup bug on `[audioUrl]` effect dependency.
- **Evidence:** Real client validation & preview verified; missing multipart/presigned upload, real XHR/fetch progress, cancellation, backend evidence IDs, real extraction results, and `URL.revokeObjectURL` cleanup.
- **Review & Confirmation:** Missing `grievance.review` fetch, missing idempotency key, missing server-issued reference ID, missing `Uncertain` timeout recovery state.
- **Tracking / Info Requests / Resolution:** Missing authenticated case list/detail APIs, dynamic event-driven timeline, structured info-request response flow, and resolution/feedback contracts.

---

## Section 12 — State Management

### State Ownership & Persistence Inventory (`VERIFIED`)

| State Object | Owner | Initialization Source | Persistence | Reset Behavior | Sensitive Data? | Depends on Synthetic Data? |
|---|---|---|---|---|---|---|
| `view` (`landing\|portal\|officer`) | [src/App.tsx](../src/App.tsx#L197) | `window.location.hash` | URL hash | `popstate` | No | No |
| `language` (`en\|hi\|mr`) | [src/App.tsx](../src/App.tsx#L183) | `cipher_portal_state_v1` or `'en'` | `localStorage` (`cipher_portal_state_v1`) | None | No | No |
| `activeNav` | [src/App.tsx](../src/App.tsx#L184) | Always `'home'` | Not persisted | Resets to `'home'` on refresh | No | No |
| `reportStep` | [src/App.tsx](../src/App.tsx#L185) | `cipher_portal_state_v1` or `'channel-selection'` | `localStorage` | On `Start New Report` | No | No |
| `draft` | [src/App.tsx](../src/App.tsx#L186) | `cipher_portal_state_v1` or `INITIAL_DRAFT` | `localStorage` (cleartext JSON) | Resets to `INITIAL_DRAFT` (!) | **Yes** (incident text, phone, email) | **Yes** (`INITIAL_DRAFT`) |
| `messages` | [src/App.tsx](../src/App.tsx#L187) | `cipher_portal_state_v1` or `INITIAL_MESSAGES` | `localStorage` (cleartext JSON) | **Never reset** even on "Start New Report"! | **Yes** (grievance chat) | **Yes** (`INITIAL_MESSAGES`) |
| `evidenceItems` | [src/App.tsx](../src/App.tsx#L189) | `[]` | **In-memory only** (not persisted) | Cleared on refresh & `Start New Report` | **Yes** (local file previews) | Yes (via `handleQuickAttachFromChat`) |
| `submittedReports` | [src/App.tsx](../src/App.tsx#L190) | `cipher_portal_state_v1` or `[INITIAL_SAMPLE_CASE]` | `localStorage` (cleartext JSON) | Never cleared | **Yes** (full snapshots) | **Yes** (`INITIAL_SAMPLE_CASE`) |
| `notifications` | [src/App.tsx](../src/App.tsx#L193) | `cipher_portal_state_v1` or `INITIAL_NOTIFICATIONS` | `localStorage` | Never cleared | Moderate | **Yes** |
| `cipherDataService` store | [cipherDataService.ts](../src/services/cipherDataService.ts#L65) | `cipher_prototype_data_service_v1` or `SEED_GRIEVANCES` | `localStorage` (cleartext JSON) | Officer `resetDemoState()` | **Yes** (shared cases + officer notes) | **Yes** (`SEED_GRIEVANCES`) |

### Conflicting Sources of Truth & Duplication (`VERIFIED`)
1. **Submitted Grievances Duplicated Across Two Stores:** Citizen submissions live in `App.tsx` (`cipher_portal_state_v1.submittedReports`) **and** in `cipherDataService` (`cipher_prototype_data_service_v1.grievances`). `App.tsx` manually stitches them together via `enrichCitizenReport()` ([src/App.tsx](../src/App.tsx#L687-L711)) triggered by a fragile `officerSyncTick` counter.
2. **Notifications Duplicated & Un-Syncable:** `NotificationsView` merges `App.tsx` `notifications` with `cipherDataService.listNotifications()`, but `onMarkAllRead` only updates `App.tsx`'s state ([src/App.tsx](../src/App.tsx#L942-L944)), leaving `cipherDataService` notifications permanently unread!
3. **Unread Count Mismatch:** `Header` computes `unreadCount = notifications.filter(n => !n.read).length` ([src/App.tsx](../src/App.tsx#L685)) ignoring `cipherDataService` notifications that appear inside `NotificationsView`.
4. **Stale Local Edit Buffers:** `ReviewReportScreen` (`locBuf`, `dateBuf`, `timeBuf`, `descBuf`, `addInfoBuf`) and `ProfileView` (`phone`, `email`) copy props into `useState` once without synchronizing on prop changes.
5. **Unreset Chat History on New Report:** Clicking `Start another incident report` resets `draft` and `evidenceItems` ([src/App.tsx](../src/App.tsx#L829-L834)), but **never resets `messages`**, so the new report inherits the prior case's entire conversation!

### Asynchronous Behavior Risks (`VERIFIED`)
- **Uncleaned `setTimeout`s** in `App.tsx:319` (`handleSendChatMessage`), `ReviewReportScreen.tsx:100`, `ChannelSelectionScreen.tsx:103`, `SubmissionSuccessScreen.tsx:37,78`, `PortalSecondaryViews.tsx:545` — can fire after unmount or rapid view transitions.
- **No double-submit guard in `App.tsx`:** `ReviewReportScreen` disables button during its fake `1150ms` timeout, but `handleConfirmAndSubmitReport` itself has no in-flight lock or server idempotency key.
- **No `AbortController` / timeout / cancellation** architecture exists yet because no HTTP client exists.
- **`VoiceReportingScreen` effect dependency bug:** [VoiceReportingScreen.tsx](../src/components/screens/VoiceReportingScreen.tsx#L84-L89) puts `[audioUrl]` in the unmount cleanup `useEffect`, causing `stopMediaResources()` to run whenever `audioUrl` transitions (e.g., clearing a prior recording or after `onstop`).

### Browser Storage Audit (`VERIFIED`)

| Mechanism | Key | Write Location | Read Location | Lifetime / Logout Cleanup | Sensitivity & Risk | Recommendation |
|---|---|---|---|---|---|---|
| `localStorage` | `cipher_portal_state_v1` | [src/App.tsx](../src/App.tsx#L206) | [src/App.tsx](../src/App.tsx#L176) | Persistent indefinitely; **zero logout/cleanup mechanism** | **High:** Stores plaintext citizen phone, email, incident descriptions, full chat transcripts, and submitted case snapshots across shared devices | Stop persisting submitted cases & PII in `localStorage` for production; keep only non-sensitive UI preferences (`language`) in `localStorage`, and make local draft persistence explicit/opt-in & cleared on logout/submission. |
| `localStorage` | `cipher_prototype_data_service_v1` | [cipherDataService.ts](../src/services/cipherDataService.ts#L97) | [cipherDataService.ts](../src/services/cipherDataService.ts#L67) | Persistent; resettable only from Officer Console | **High:** Stores officer-only audit notes, synthetic cases, and citizen-submitted narratives in browser storage readable by any JS on origin | Keep isolated to Officer Demo Mode; **never** read/write from reconstructed Citizen Portal once backend is connected. |
| `sessionStorage` / IndexedDB / Cookies / Cache / SW | None | None | None | N/A | N/A | Evaluate HTTP-only secure session cookies (backend-issued) for future auth rather than storing tokens in `localStorage`. |

---

## Section 13 — Authentication, Security and Privacy

### Authentication & Authorization (`VERIFIED` — `P0`)
- **Authentication is completely absent.** There is no sign-in flow, no token/session verification, no expiration handling, and no logout.
- **Citizen/Officer Isolation is UI-only:** Any visitor can navigate directly to `#/officer` (or click `Officer (Demo)` in `LandingNav`) and view/modify all records in `cipher_prototype_data_service_v1`, including citizen-submitted grievances and `OFFICER_ONLY` audit notes.
- **No citizen scoping:** `CaseWorkspaceView` queries `cipherDataService.getCitizenSafeView(refId)` solely by reference string with zero identity check. In `cipherDataService`, all records coexist in a single client-side array.

### Credential & Configuration Audit (`VERIFIED` — Redacted)
- **`.env.local` (Line 2):** Contains `VERCEL_OIDC_TOKEN` (`NON_EMPTY`, 1184 chars — **value redacted**).
  - **Exposure status:** File is properly listed in [.gitignore](../.gitignore#L5) (`.env*`) and is **untracked** in Git. It is **not** prefixed with `VITE_`, so Vite will not bundle it into client JS.
  - **Impact & Recommendation:** Low immediate exposure (local Vercel CLI OIDC token), but verify it is never committed or prefixed with `VITE_`.
- **Source code scan (`src/`):** **Zero** embedded API keys, passwords, bearer tokens, webhook URLs, or `console.log` statements leaking credentials.
- **Deployment metadata:** [.vercel/project.json](../.vercel/project.json) is gitignored (`.vercel`) and contains only non-secret Vercel project/org identifiers.

### Input & Rendering Security (`VERIFIED`)
- **XSS surface:** **Zero** occurrences of `dangerouslySetInnerHTML`, `innerHTML`, `eval()`, `new Function()`, or dynamic `<iframe>` in `src/`. React JSX auto-escaping protects text nodes.
- **SVG upload risk (`P2`):** [EvidenceUploadScreen.tsx](../src/components/screens/EvidenceUploadScreen.tsx#L159) uses `accept="image/*,..."` and `validateFile()` in [src/App.tsx](../src/App.tsx#L416) permits `file.type.startsWith('image/')`, which allows `image/svg+xml` uploads even though `ALLOWED_EXT` excludes `.svg` and UI copy lists only `JPG, PNG`. While `<img src="blob:...">` blocks inline script execution, opening an SVG object URL directly or serving unsanitized SVGs from a backend is a classic stored-XSS vector. Restrict MIME allowlist explicitly (`image/jpeg`, `image/png`, `image/webp`, `image/gif`) aligned with backend policy.
- **Object URL lifecycle leak (`P2`):** `URL.createObjectURL(file)` in [src/App.tsx](../src/App.tsx#L445) is never passed to `URL.revokeObjectURL(...)` on item removal, replacement, or unmount — retaining raw user evidence files in memory until page unload.

### Sensitive Grievance Information Privacy (`VERIFIED`)
- **Plaintext persistence on shared/public devices (`P1`):** Full incident narratives, chat transcripts, phone numbers, and email addresses are persisted indefinitely in `localStorage` (`cipher_portal_state_v1`) with no session expiry or "Clear local data / Sign out" control. Citizens reporting from cybercafes, shared family phones, or public kiosks risk exposing sensitive grievances to subsequent users.
- **Third-party font request:** [src/index.css](../src/index.css#L1) loads Google Fonts (`fonts.googleapis.com`) on every page load (standard, but note external network request if strict air-gapped/government privacy posture is later required).
- **No query-parameter PII exposure or analytics scripts** detected (`VERIFIED`).

---

## Section 14 — Multimodal Intake and Evidence

### Text Intake (`VERIFIED`)
- Implemented in [ConversationalIntakeScreen.tsx](../src/components/screens/ConversationalIntakeScreen.tsx#L648-L695).
- Uses a single-line `<input type="text">` (no multiline support for long narratives, no character limit, no Shift+Enter newline).
- Trims empty input and disables Send button when blank.
- **No backend call:** Sends only to simulated `handleSendChatMessage` in `App.tsx`.

### Voice Intake (`VERIFIED`)
Two conflicting implementations exist:
1. **Inline Composer Mic (`ConversationalIntakeScreen.tsx:580-622`):** **100% fake.** Never calls `getUserMedia`; renders CSS `.waveform-bar` decorative animation and injects hardcoded Galaxy S23 text. **Must be eliminated.**
2. **Full Voice Studio (`VoiceReportingScreen.tsx`):** **Genuine local capture + partial simulation:**
   - **Genuine:** `navigator.mediaDevices.getUserMedia({ audio: true })`, `MediaRecorder` (`250ms` timeslice, `Blob` creation), `AudioContext` + `AnalyserNode` (`fftSize: 64`, 22 real-time frequency bars via `requestAnimationFrame`), permission-denied and unsupported-browser error banners, pause/resume/stop/retake controls, genuine `<audio>` playback, track stopping and `AudioContext.close()` cleanup.
   - **Browser-only (unreliable cross-browser):** Transcription relies exclusively on `window.SpeechRecognition || webkitSpeechRecognition` (`en-IN`, `hi-IN`, `mr-IN`), which fails in Firefox/Safari/privacy browsers and does not use CIPHER's backend STT.
   - **Prohibited / Buggy:** Includes `Try Offline Demo Sample` button; `App.tsx` `handleApplyVoiceTranscript` fabricates `"SIM card blocked..."`; recorded audio `Blob` is discarded when transitioning to chat (never attached as evidence or uploaded); `useEffect` cleanup has `[audioUrl]` dependency bug.

### Evidence Handling (`VERIFIED`)
- **Genuine local pieces:** Multi-file `<input type="file">`, drag-and-drop, per-file `50 MB` limit, basic MIME/extension check, replace/remove UI, citizen description input, inline `<img>`/`<video>`/`<audio>` preview.
- **Simulated / Missing pieces:** Zero actual HTTP upload (`setInterval` fakes 28%→100% progress); no file-count limit; no upload cancellation; no `fileSha256` computation despite `EvidenceItem.fileSha256?: string` existing in [src/types/cipher.ts](../src/types/cipher.ts#L80); no backend evidence ID; fake `aiSuggestedSummary` hardcoded for every uploaded file; evidence lost on page refresh; `URL.createObjectURL` never revoked; UI falsely claims `"Original files preserved"` and `"encrypted"`.

### External Intake Channels (`VERIFIED`)
- **Telegram:** **Absent** (0 mentions in repo).
- **WhatsApp, Email, Phone Assistance:** Present in [ChannelSelectionScreen.tsx](../src/components/screens/ChannelSelectionScreen.tsx#L71-L89) and [L207-L281](../src/components/screens/ChannelSelectionScreen.tsx#L207-L281).
  - Configured destinations (`1800-112-4400`, `+91 20 2612 0100`, `intake@cipher-portal.in`) are hardcoded inline strings with **no `tel:`/`mailto:`/`https://wa.me/` links**, no dynamic health/availability check, and no backend workflow integration (`02`/`03`/`05`).
  - Claims cross-channel draft sync using the local `CIP-DRAFT-842` code — **impossible** since drafts exist only in browser `localStorage`.

### Emergency Handling (`VERIFIED`)
- `tel:112` links exist in [src/App.tsx](../src/App.tsx#L979), [ChannelSelectionScreen.tsx](../src/components/screens/ChannelSelectionScreen.tsx#L312), [LandingNav.tsx](../src/landing/LandingNav.tsx#L261), [LandingFooter.tsx](../src/landing/LandingFooter.tsx#L41), and [OutcomeChapter.tsx](../src/landing/chapters/OutcomeChapter.tsx#L196).
- **Positive finding:** The UI does **not** falsely promise automated emergency dispatch; it directs citizens in immediate danger to dial 112. (Minor gap: `HelpView` mentions 112 in text without a clickable `tel:112` button.)

---

## Section 15 — Grievance Lifecycle

- **Draft & Review:** Uses `FieldOrigin = 'proposed' | 'confirmed' | 'pending'` in [src/types/cipher.ts](../src/types/cipher.ts#L27) — a **good conceptual model** worth preserving in the reconstructed domain types. However, currently populated by synthetic defaults and naive local rules rather than backend `grievance.review`.
- **Confirmation & Registration (`P0`):** Explicit citizen checkbox is enforced in UI, but confirmation triggers a `1150ms` fake spinner and fabricates a local `CIP-2026-00125+` reference ID with zero backend acknowledgement, zero idempotency key, and zero handling of network timeouts (`Uncertain` outcome).
- **Case Retrieval & Tracking:** Reads local `submittedReports` enriched by `cipherDataService.getCitizenSafeView()`. Timeline is hardcoded into 3 static milestones (`Registered` → `Preliminary Screening` → `Officer Review`) rather than rendering dynamic case-specific lifecycle events.
- **Information Requests & Continuous Assistance:** No structured backend information-request entity (request ID, due date, required response/evidence type). Citizen replies are free-text strings appended locally with hardcoded author `Aarav Kulkarni (Citizen)`.
- **Resolution & Follow-Up:** **Absent.** No resolution statement view, resolution document download, citizen feedback, or genuine reopen workflow (the `Request Reopening` action fails to pass `targetStatus: 'REOPENED'` and stays local-only).

---

## Section 16 — Design System

### Design Token Inventory (`VERIFIED` from [src/index.css](../src/index.css#L1-L65))

| Token | Value | Scope | Protected? | Actually Used via Token in Citizen Portal? |
|---|---|---|---|---|
| `--color-ivory` | `#F8F7F3` | Global `@theme` | Yes (Landing + Officer) | **No** (89 hardcoded `#F8F7F3`) |
| `--color-surface` | `#FFFFFF` | Global `@theme` | Yes | **No** (`bg-white` / `#FFFFFF`) |
| `--color-navy` | `#17283E` | Global `@theme` | Yes | **No** (270 hardcoded `#17283E`) |
| `--color-navy-hover` | `#1F3552` | Global `@theme` | Yes | **No** (13 hardcoded `#1F3552`) |
| `--color-slate-muted` | `#697586` | Global `@theme` | Yes | **No** (160 hardcoded `#697586`) |
| `--color-brass` | `#B38B52` | Global `@theme` | Yes | **No** (89 hardcoded `#B38B52`) |
| `--color-brass-soft` | `#F6F1E7` | Global `@theme` | Yes | **No** (21 hardcoded `#F6F1E7`) |
| `--color-stone-warm` | `#EAE6DE` | Global `@theme` | Yes | **No** (38 hardcoded `#EAE6DE`) |
| `--color-teal-deep` | `#287B69` | Global `@theme` | Yes | **No** (60 hardcoded `#287B69`) |
| `--color-teal-soft` | `#EDF6F4` | Global `@theme` | Yes | **No** (25 hardcoded `#EDF6F4`) |
| `--color-amber-muted` | `#C58A25` | Global `@theme` | Yes | **No** (6 hardcoded `#C58A25`) |
| `--color-amber-soft` | `#FBF5EA` | Global `@theme` | Yes | **No** (3 hardcoded `#FBF5EA`) |
| `--color-red-signal` | `#B94B47` | Global `@theme` | Yes | **No** (31 hardcoded `#B94B47`) |
| `--color-red-soft` | `#FCF3F2` | Global `@theme` | Yes | **No** (11 hardcoded `#FCF3F2`) |
| `--color-border-warm` | `#E8E4DC` | Global `@theme` | Yes | **No** (174 hardcoded `#E8E4DC`) |
| `--font-heading` / `--font-sans` / `--font-devanagari` / `--font-mono` | `Manrope`, `Inter`, `Noto Sans Devanagari`, `IBM Plex Mono` | Global `@theme` & `@layer base` | Yes | Used via `font-heading`, `font-brand`, `font-mono`, `.devanagari-safe` |

**Off-token hardcoded hex colors bypassing `@theme` in Citizen Portal (`VERIFIED`):**
- `#8A6836` (11× — darker brass text for contrast)
- `#293D53` (7× — secondary navy hover, conflicts with `--color-navy-hover` `#1F3552`)
- `#946615` (3× — darker amber text for contrast)
- `#D8BD91` (3× — light brass accent)
- `#9E7842` (1× — hover brass)

> **Insight:** `#8A6836` and `#946615` exist because `--color-brass` (`#B38B52`) and `--color-amber-muted` (`#C58A25`) have insufficient WCAG AA text contrast on white/ivory. Phase 3.2 should define semantic text-safe brass/amber citizen tokens rather than scattering arbitrary hex literals, without altering existing `@theme` tokens used by the Landing Page.

### Existing Citizen Portal Visual Assessment (Code-Based — No Rendered Screenshots Inspected)
- **Zero component primitive layer:** No shared `<Button>`, `<Card>`, `<Badge>`, `<Input>`, `<Modal>`, `<Alert>`, or `<EmptyState>` primitives exist — every screen duplicates long inline Tailwind class strings.
- **Disconnection from Landing Page:** While the Landing Page uses `motion/react` spring/ease choreography (`[0.22, 1, 0.36, 1]`), editorial pacing, `MetallicSilkPath` brass geometry, and calm negative space, the Citizen Portal uses **zero** `motion/react` transitions, dense boxed cards, inconsistent `rounded-xl`/`rounded-2xl`/`rounded-3xl` radii, and generic dashboard tabs (`CaseWorkspaceView`).
- **Missing state designs:** No skeleton/loading components, no structured error banners with retry semantics, no `Unavailable` or `Unauthorized` views.

### Shared Component Inventory

| Component | File | Consumers | Classification |
|---|---|---|---|
| `CipherLogoMark` | [src/components/BrandMark.tsx](../src/components/BrandMark.tsx#L13) | `LandingNav`, `LandingFooter`, `OutcomeChapter`, `Header`, `App`, `OfficerConsoleApp` | **SHARED & PROTECTED** — Reuse unchanged |
| `ArchitecturalLattice` | [src/components/ArchitecturalLattice.tsx](../src/components/ArchitecturalLattice.tsx#L66) | `LandingCinematicScene`, `App` (portal), `OfficerConsoleApp` | **SHARED & PROTECTED** — Reuse unchanged (`variant="portal"`) |
| `CipherAssistantMark` | [src/components/BrandMark.tsx](../src/components/BrandMark.tsx#L66) | `ConversationalIntakeScreen`, `CaseWorkspaceView` | **REUSE / WRAP** (Citizen-only) |
| `WhatsAppLineIcon`, `JaaliAccentMotif`, `SuccessEmblemIllustration` | [src/components/BrandMark.tsx](../src/components/BrandMark.tsx#L89-L143) | Citizen screens only | **REPLACE / EVOLVE** inside `src/citizen/` (keep exports in `BrandMark.tsx` until migration completes) |
| `Header`, `WorkflowBar` | [Header.tsx](../src/components/Header.tsx), [WorkflowBar.tsx](../src/components/WorkflowBar.tsx) | `App.tsx` (Citizen only) | **REPLACE** |
| `EASE`, `fingerprintPaths`, `MetallicSilkPath` | [src/landing/primitives.tsx](../src/landing/primitives.tsx), [src/landing/cinematic.tsx](../src/landing/cinematic.tsx) | Landing only | **PROTECTED** — Do not import directly from `src/landing/` into `src/citizen/`; mirror lightweight math/easing in `src/citizen/animations/` to keep strict portal isolation |

---

## Section 17 — Animation System

### Existing Animation Inventory (`VERIFIED`)

| Animation / Mechanism | File & Symbol | Tech | Trigger | Reduced Motion? | Cleanup? | Shared w/ Landing? | Authenticity |
|---|---|---|---|---|---|---|---|
| Living Lattice Shimmer + Cursor Glow | [ArchitecturalLattice.tsx](../src/components/ArchitecturalLattice.tsx) + [index.css](../src/index.css#L74-L91) | CSS keyframes + `requestAnimationFrame` pointer lerp + SVG mask | Continuous + pointer move (desktop only, paused when tab hidden) | **Yes** (`useReducedMotion()` + CSS media query) | **Yes** (listeners + `cancelAnimationFrame`) | **Yes (PROTECTED)** | Procedural brand ambiance — **Reuse** |
| Typing Indicator Dots | [ConversationalIntakeScreen.tsx](../src/components/screens/ConversationalIntakeScreen.tsx#L548-L550) | Tailwind `animate-bounce` | `isAssistantTyping` | Global CSS `0.01ms` override | N/A | No | Currently triggered by fake `setTimeout`; valid only for genuine pending API request |
| Inline Voice Decorative Bars | [ConversationalIntakeScreen.tsx](../src/components/screens/ConversationalIntakeScreen.tsx#L589-L598) + [index.css](../src/index.css#L119-L122) | CSS `.waveform-bar` (`cipherPulse`) | Fake `inlineVoiceActive` | Global CSS override | N/A | No | **Simulated / Decorative** — replace with genuine analyser waveform |
| Voice Studio Live Frequency Bars | [VoiceReportingScreen.tsx](../src/components/screens/VoiceReportingScreen.tsx#L227-L246), [L520-L538](../src/components/screens/VoiceReportingScreen.tsx#L520-L538) | Web Audio `AnalyserNode` + `rAF` + React `setLiveLevels` (60fps React re-renders!) | Active microphone recording | No explicit check | Yes (except `[audioUrl]` bug) | No | **Genuine audio-reactive**, but **performance anti-pattern** (calling `setState` every `rAF` re-renders 745-line component 60×/sec!). Move to `<canvas>` or direct SVG ref updates. |
| Upload Progress & `animate-ping` | [EvidenceUploadScreen.tsx](../src/components/screens/EvidenceUploadScreen.tsx#L241), [L300-L305](../src/components/screens/EvidenceUploadScreen.tsx#L300-L305) | CSS width transition + `animate-ping` | Fake `setInterval` in `App.tsx` | Global CSS override | Interval cleared | No | **Simulated processing** — must bind to genuine upload progress |
| Unused `.cipher-stage-reveal` | [src/index.css](../src/index.css#L93-L106) | CSS keyframe | Unused | Global CSS override | N/A | Unused | Keep CSS intact (zero risk); do not edit `index.css` unnecessarily |
| Persistent 3D Emblem & Scroll Choreography | `src/landing/three/*`, `src/landing/choreography.ts` | Three.js / R3F / `motion/react` | Scroll & WebGL | Yes | Yes (context loss + tab hide) | **Landing ONLY (PROTECTED)** | Do **not** mount WebGL in Citizen Portal |

### Signature Interaction Feasibility Assessment (Future Phases 3.4–3.11)

| Signature Concept | Feasibility & Stack | Required Frontend State | Required Backend Data | Key Risks & Phase |
|---|---|---|---|---|
| **The Living Voice** (amplitude-responsive procedural waveform) | **High** — `AudioContext` + `AnalyserNode` already proven in `VoiceReportingScreen.tsx`; render via 2D `<canvas>` or ref-mutated SVG path (no 60fps React `setState`!) | Mic stream, analyser RMS/FFT buffer, recording state, `prefers-reduced-motion` | None for waveform; backend STT API for transcript | Avoid React re-renders per frame; stop tracks cleanly on unmount. **Phase 3.4 / 3.11** |
| **The Living Document** (progressive field formation) | **High** — `motion/react` (`LayoutGroup`, `AnimatePresence`, `EASE`) already installed | Map of fields with explicit provenance (`citizen` \| `backend-proposed` \| `confirmed` \| `missing`) | Structured extracted fields + provenance from backend intake/review API | Never animate fabricated fields; animate only real diffs arriving from citizen or backend. **Phase 3.5 / 3.11** |
| **Evidence Convergence** (animated connections between evidence & fields) | **Medium (Backend-Dependent)** — Procedural SVG cubic Bezier paths (inspired by `MetallicSilkPath`) + `ResizeObserver` anchor coordinates | Uploaded evidence items + field anchors | **Requires backend evidence-to-field association/reference IDs** (`04`) | Must gracefully degrade to clean non-linked cards when no genuine associations exist or on narrow mobile viewports. **Phase 3.6 / 3.11** |
| **The Registration Seal** (procedural CIPHER emblem animation) | **High** — Concentric SVG fingerprint arcs (`pathLength` animation in `motion/react`, zero WebGL needed) | Confirmed submission state (`status === 'available'` with server `referenceId`) | **Authoritative 2xx response + server-issued `referenceId`** from `grievance.confirm` | **Strict guard:** Must NEVER trigger on client-generated IDs or uncertain timeouts. **Phase 3.7 / 3.11** |
| **The Golden Journey** (evolving lifecycle timeline) | **High** — SVG brass line (`pathLength`) + dynamic milestone nodes from actual event array | Ordered case events array + active state | Authoritative case lifecycle events & timestamps from tracking API | Must support non-linear / case-specific events (e.g., clarification loops, reopens, transfers), not hardcoded 3-step template. **Phase 3.8 / 3.11** |

---

## Section 18 — Responsive Design, Accessibility and Localization

### Responsive Design Static Audit (`VERIFIED` — Runtime Viewport Tests Deferred)
Target validation viewports for future phases: `320×640`, `375×812`, `390×844`, `430×932`, `768×1024`, `1280×800`, `1440×900`, `1920×1080`.
- **Nested scroll & fixed height risk:** [ConversationalIntakeScreen.tsx](../src/components/screens/ConversationalIntakeScreen.tsx#L449) sets `min-h-[640px] max-h-[780px]` on the chat container — on `320×640` and `375×812` viewports (especially with mobile virtual keyboard open and sticky `Header` + `WorkflowBar` + fixed bottom draft sheet), this creates severe nested scrolling and composer clipping.
- **No `dvh`/`svh` or safe-area-inset handling** (`env(safe-area-inset-bottom)`) on fixed mobile bars in `ConversationalIntakeScreen.tsx:723` and `ReviewReportScreen.tsx:531`.
- **Touch targets under 44×44px:** `WorkflowBar` step buttons (`min-h-[38px]`), `Save & Exit` (`min-h-[36px]`), `EvidenceUploadScreen` Replace/Remove icons (`w-9 h-9` = 36px), `ConversationalIntakeScreen` Edit/Confirm buttons (`py-0.5`/`py-1`), `CaseWorkspaceView` case pills (`py-1.5`).
- **Mobile composer missing language switcher:** Hidden via `hidden sm:flex` ([ConversationalIntakeScreen.tsx](../src/components/screens/ConversationalIntakeScreen.tsx#L630)) — acceptable since `Header` has it, though `Header` at `320px` width crowds logo + language dropdown + bell + hamburger.

### Accessibility Static Audit (WCAG 2.2 AA Objectives — Runtime Tests Deferred)
- **Positive foundations (`VERIFIED`):** Global `:focus-visible` 2px navy outline ([index.css](../src/index.css#L56-L59)), `document.documentElement.lang` synced to `language` ([App.tsx](../src/App.tsx#L246)), `role="log" aria-live="polite"` on chat stream, `role="alert"` on several error banners, `prefers-reduced-motion` CSS + JS hook in `ArchitecturalLattice`.
- **Structural defects (`VERIFIED`):**
  1. **No "Skip to main content" link** in Citizen Portal (Landing Page has one at [LandingPage.tsx](../src/landing/LandingPage.tsx#L75-L80), Citizen Portal does not).
  2. **Non-semantic interactive divs:** `ChannelSelectionScreen` uses `<div role="button" tabIndex={0}>` instead of native `<button>` ([ChannelSelectionScreen.tsx](../src/components/screens/ChannelSelectionScreen.tsx#L135-L146)).
  3. **Unassociated form labels:** `ReviewReportScreen` Section 1 edit `<label>`s lack `htmlFor`/`id` ([ReviewReportScreen.tsx](../src/components/screens/ReviewReportScreen.tsx#L168-L210)).
  4. **Incomplete ARIA tablist pattern:** `CaseWorkspaceView` tabs have `role="tab"` and `aria-selected` but lack `aria-controls`, `role="tabpanel"`, `aria-labelledby`, and Arrow-key keyboard navigation ([CaseWorkspaceView.tsx](../src/components/screens/CaseWorkspaceView.tsx#L299-L323)).
  5. **Dialogs/sheets without focus trap or Escape key:** `ChannelSelectionScreen` assisted drawer (`role="dialog"`), `Header` mobile menu/language listbox, and `ConversationalIntakeScreen` mobile draft sheet lack Escape handling and focus restoration.
  6. **Color contrast risks (static — verify at runtime):** `--color-slate-muted` (`#697586`) on `#EAE6DE` or `#F8F7F3` and `--color-brass` (`#B38B52`) on `#FFFFFF`/`#F8F7F3` for small `10.5px`–`12px` text/badges may fall below WCAG AA 4.5:1.
  7. **No screen-reader announcements for dynamic draft updates or step changes.**

### Localization Audit (`VERIFIED`)
- **Supported languages:** English (`en`), Hindi (`hi`), Marathi (`mr`) via `LanguageCode` ([src/types/cipher.ts](../src/types/cipher.ts#L1)) and `LANGUAGES` ([src/data/translations.ts](../src/data/translations.ts#L10-L14)).
- **Shared with Landing Page:** `LandingNav` imports `LANGUAGES` from `src/data/translations.ts`, and `App.tsx` passes `language` and `handleLanguageChange` to `LandingPage` — **this shared state works and must remain intact**.
- **Severe Citizen Portal translation gap (`P2`):** `UI_COPY` contains only **33 keys**, while the vast majority of Citizen Portal UI (all channel card titles/descriptions, all `WorkflowBar` labels, all `CaseWorkspaceView` tabs/headings/forms, all `HomeView` body/cards, all `NotificationsView`/`HelpView`/`ProfileView` copy, all `EvidenceUploadScreen` labels/errors, all `ReviewReportScreen` sections, and `SubmissionSuccessScreen` body/receipt) is **hardcoded in English**.
- **Devanagari typography:** `Noto Sans Devanagari` + `.devanagari-safe` (`line-height: 1.72; letter-spacing: 0`) is well-defined in [src/index.css](../src/index.css#L49-L54), though inconsistently applied to citizen text elements.
- **Locale formatting hardcoded to `'en-IN'`:** `formatLocalTimestamp` and `getFormattedNowTime` in [src/App.tsx](../src/App.tsx#L40-L58) hardcode `'en-IN'` regardless of `hi`/`mr` selection.

---

## Section 19 — Performance and Engineering Quality

### Static Performance Risks (`VERIFIED` + Existing `dist/` Evidence)
- **Existing bundle sizes (`dist/assets/`, pre-existing build artifact, not regenerated):**
  - `dist/assets/index-qdeRrEyi.js`: **813,138 bytes** (~813 KB uncompressed) — eager-bundles Landing Page + Citizen Portal + Officer Console + `SEED_GRIEVANCES` + `motion` together!
  - `dist/assets/CinematicCanvas-DdC1TXlA.js`: **999,628 bytes** (~1.0 MB uncompressed) — properly code-split via `lazy()` in `src/landing/three/lazy.ts`, so Three.js only loads on the Landing Page.
  - `dist/assets/index-BCz61_KX.css`: **82,171 bytes**.
- **Code-splitting opportunity:** Lazy-loading Citizen Portal (`src/citizen/`) and Officer Console (`OfficerConsoleApp`) from `App.tsx` will significantly cut initial bundle parse cost for every route without touching `LandingPage`.
- **Render-path `localStorage.getItem` + `JSON.parse`** on every `App` render ([src/App.tsx](../src/App.tsx#L174-L181)).
- **60fps React state thrashing in `VoiceReportingScreen`** (`setLiveLevels(bars)` inside `requestAnimationFrame` at [VoiceReportingScreen.tsx](../src/components/screens/VoiceReportingScreen.tsx#L237-L246)).
- **Object URL memory leak** (`URL.createObjectURL` never revoked in `App.tsx:445`).
- **Unused asset in repo:** `src/assets/landing/hero-citizen.webp` (118 KB) is unreferenced anywhere in `src/` (do not delete during landing-protected phase without owner approval).

### Code Quality & Technical Debt (`VERIFIED`)
- **Oversized god-files:** `src/App.tsx` (990 lines), `OfficerIntelligenceWorkspace.tsx` (981 lines, protected), `cipherDataService.ts` (823 lines, protected), `ConversationalIntakeScreen.tsx` (773 lines), `VoiceReportingScreen.tsx` (745 lines), `CaseWorkspaceView.tsx` (643 lines), `PortalSecondaryViews.tsx` (635 lines, packs 5 unrelated screens into one file!).
- **Dual lockfiles:** Both `pnpm-lock.yaml` and `package-lock.json` exist in root (`.mise.toml` specifies `pnpm 10.34.3`).
- **`any` usage:** 6 occurrences in [VoiceReportingScreen.tsx](../src/components/screens/VoiceReportingScreen.tsx#L56-L255) (Web Speech & AudioContext vendor prefixes, catch error). Zero `any` in other citizen files.
- **Dead / unused exports:** `TrackReportView` and `AwarenessView` (`PortalSecondaryViews.tsx`), `onSimulateUploadState` prop inside `EvidenceUploadScreen.tsx` (passed from `App.tsx` but unused inside component), `HumanReviewBadge` (`OfficerBadges.tsx`), `.jaali-subtle` and `.cipher-stage-reveal` (`index.css`), `JaaliPattern`, `DrawnFingerprint`, `StickyChapter`, `TrustNote` (`src/landing/primitives.tsx` — leave untouched as part of protected `src/landing/`).
- **Circular dependencies:** None detected (also confirmed by [graphify-out/GRAPH_REPORT.md](../graphify-out/GRAPH_REPORT.md#L52-L53)).

### Build & Testing Inventory (`VERIFIED`)
- **Scripts in [package.json](../package.json#L6-L11):**
  - `dev`: `vite` (starts server — do not run in Phase 3.0)
  - `build`: `vite build` (writes `dist/` — deferred)
  - `preview`: `vite preview` (starts server — deferred)
  - `format`: `oxfmt` (**mutates files** — prohibited in Phase 3.0)
- **Missing scripts:** **No `typecheck` script** (`tsc --noEmit`), **no `lint` script**, **no `test` script**.
- **Test coverage:** **0% — Zero unit, integration, or E2E test files, and zero CI workflows (`.github/`) exist anywhere in the repository.**

---

## Section 20 — Figma-Related Dependencies (`VERIFIED`)

Comprehensive repository-wide scan (`figma`, `figma:asset`, `figma-export`, `figma-generated`, `make`, `design-export`) confirms:
- **Active runtime Figma dependencies:** **NONE.**
- **Build-time / package Figma dependencies:** **NONE** (`package.json` and `vite.config.ts` are 100% clean).
- **Git history verification:** Commit `e96c15a` (`chore: update package metadata, gitattributes, and remove unused figma scaffolding`) already deleted the legacy `.figma/` directory (`.figma/README.md`, `.figma/make/*`).
- **Remaining references:** Only the policy prohibition inside [AGENTS.md](../AGENTS.md#L11-L17) (documentation rule only).
- **Conclusion:** Repository is **100% free of Figma scaffolding, imports, assets, and runtime dependencies**.

---

## Section 21 — Protected Landing-Page and Officer Dependencies

### Protected Landing-Page Inventory (`VERIFIED` — DO NOT MODIFY)
- **Directory:** Entire `src/landing/` (42 files) and `src/assets/landing/` (7 WebP plates + `.gitattributes`).
- **Exact external imports consumed by `src/landing/` (only 4 modules outside `src/landing/`):**
  1. [src/types/cipher.ts](../src/types/cipher.ts#L1) — **`LanguageCode` type ONLY** (imported by 24 landing files).
  2. [src/data/translations.ts](../src/data/translations.ts#L10-L14) — **`LANGUAGES` constant ONLY** (imported by [LandingNav.tsx](../src/landing/LandingNav.tsx#L6)).
  3. [src/components/BrandMark.tsx](../src/components/BrandMark.tsx#L13) — **`CipherLogoMark` component ONLY** (imported by `LandingNav`, `LandingFooter`, `OutcomeChapter`).
  4. [src/components/ArchitecturalLattice.tsx](../src/components/ArchitecturalLattice.tsx#L66) — **`ArchitecturalLattice` component (`variant="landing"`)** (imported by `LandingCinematicScene`).
- **Global protected infrastructure:** [index.html](../index.html), [src/main.tsx](../src/main.tsx), [src/index.css](../src/index.css) (all `@theme` tokens, `@layer base`, `.devanagari-safe`, `.cipher-lattice-shimmer`), `public/favicon.png`, and the `LandingPage` prop contract in [src/App.tsx](../src/App.tsx#L661-L682) (`language`, `onChangeLanguage`, `onReport`, `onSignIn`, `onOpenPortal`, `onOpenOfficer`).

### Protected Officer Portal Inventory (`VERIFIED` — DO NOT MODIFY)
- **Directory:** Entire `src/components/officer/` (8 files).
- **Direct dependencies consumed by Officer Console:**
  1. [src/services/cipherDataService.ts](../src/services/cipherDataService.ts) (all officer methods + `DEMO_STORE_KEY` `localStorage`).
  2. [src/data/seedGrievances.ts](../src/data/seedGrievances.ts) (via `cipherDataService`).
  3. [src/types/cipher-intelligence.ts](../src/types/cipher-intelligence.ts) (which imports `ChannelId`, `EvidenceCategory`, `LanguageCode` from [src/types/cipher.ts](../src/types/cipher.ts)).
  4. `CipherLogoMark` ([BrandMark.tsx](../src/components/BrandMark.tsx)) and `ArchitecturalLattice` (`variant="officer"`, [ArchitecturalLattice.tsx](../src/components/ArchitecturalLattice.tsx)).
  5. `OfficerConsoleApp` callback contract in [src/App.tsx](../src/App.tsx#L648-L659) (`onOpenCitizenPortal`, `onOpenLanding`, `onDataMutated`).

### Cross-Portal Coupling Map (`VERIFIED`)

```mermaid
flowchart TB
    APP["src/App.tsx\n[HIGH-RISK COUPLING HUB]"]
    CSS["src/index.css\n[FROZEN SHARED TOKENS]"]
    TYPES_C["src/types/cipher.ts\n[LanguageCode=FROZEN | CitizenTypes=REPLACEABLE]"]
    TYPES_I["src/types/cipher-intelligence.ts\n[OFFICER PROTECTED]"]
    TRANS["src/data/translations.ts\n[LANGUAGES=FROZEN | UI_COPY=CITIZEN]"]
    BRAND["src/components/BrandMark.tsx\n[CipherLogoMark=FROZEN]"]
    LATTICE["src/components/ArchitecturalLattice.tsx\n[FROZEN SHARED]"]
    CDS["src/services/cipherDataService.ts\n[OFFICER PROTECTED — DECOUPLE CITIZEN]"]
    SEED["src/data/seedGrievances.ts\n[OFFICER PROTECTED]"]

    LANDING["src/landing/*\n[PROTECTED]"]
    OFFICER["src/components/officer/*\n[PROTECTED]"]
    CITIZEN["src/components/screens/* + Header + WorkflowBar\n[RECONSTRUCTION TARGET]"]

    APP --> LANDING
    APP --> OFFICER
    APP --> CITIZEN
    APP -. "HIGH-RISK COUPLING\n(syncCitizenSubmission / getCitizenSafeView)" .-> CDS

    LANDING --> TYPES_C
    LANDING --> TRANS
    LANDING --> BRAND
    LANDING --> LATTICE

    OFFICER --> CDS
    OFFICER --> TYPES_I
    OFFICER --> BRAND
    OFFICER --> LATTICE
    CDS --> SEED
    CDS --> TYPES_I
    CDS --> TYPES_C
    TYPES_I --> TYPES_C

    CITIZEN --> TYPES_C
    CITIZEN --> TRANS
    CITIZEN --> BRAND
    CITIZEN -. "DIRECT COUPLING\n(CaseWorkspaceView)" .-> CDS
```

**Critical Boundary Decision:**
- **DO NOT** delete or modify `src/services/cipherDataService.ts`, `src/data/seedGrievances.ts`, `src/types/cipher-intelligence.ts`, `LANGUAGES` in `src/data/translations.ts`, `LanguageCode`/`ChannelId`/`EvidenceCategory`/`SubmittedReport` in `src/types/cipher.ts`, `CipherLogoMark` in `BrandMark.tsx`, or `ArchitecturalLattice.tsx` — all are actively required by Protected Landing or Protected Officer portals!
- Instead, **cut all imports from `src/citizen/` to `cipherDataService`** and build a clean citizen-only service boundary inside `src/citizen/services/`.

---

## Section 22 — Preserve, Reuse, Adapt, Replace and Remove Matrix

| Module / File | Current Responsibility | Consumers | Classification | Reason & Target Phase |
|---|---|---|---|---|
| `src/landing/*`, `src/assets/landing/*` | 8-chapter cinematic landing page & 3D emblem | `App.tsx` | **PROTECTED** | Stable, validated public landing page. Zero changes. |
| `src/components/officer/*` | Officer Command Centre & 9-module Intelligence Workspace | `App.tsx` | **PROTECTED** | Explicitly out of scope for citizen reconstruction. Zero changes. |
| `src/services/cipherDataService.ts`, `src/data/seedGrievances.ts`, `src/types/cipher-intelligence.ts` | Local prototype store & synthetic seed data | Officer Console (+ current Citizen) | **PROTECTED** | Required by Officer Console; sever Citizen Portal dependency in **Phase 3.1** without altering these files. |
| `src/index.css`, `index.html`, `src/main.tsx`, `vite.config.ts`, `tsconfig.json` | Global Tailwind v4 theme, fonts, bootstrap, build config | All portals | **PROTECTED / PRESERVE** | Keep untouched; citizen-specific styles/tokens can live in a scoped `src/citizen/styles/citizen.css` imported by `CitizenPortalApp` (or additive non-conflicting rules only with approval). **Phase 3.1 / 3.2** |
| `src/components/ArchitecturalLattice.tsx` | Animated diamond lattice background | Landing, Citizen, Officer | **PROTECTED / PRESERVE** | Reuse unchanged with `variant="portal"`. **Phase 3.2** |
| `src/components/BrandMark.tsx` | `CipherLogoMark` (shared) + citizen marks | Landing, Citizen, Officer | **PROTECTED** (`CipherLogoMark`), **ADAPT** others | Preserve `CipherLogoMark` untouched; build procedural citizen seals/emblems in `src/citizen/animations/`. **Phase 3.2 / 3.7** |
| `src/types/cipher.ts` | `LanguageCode` (shared w/ Landing & Officer) + legacy citizen types | Landing, Officer, Citizen | **PROTECTED / PRESERVE** | Keep existing exported types intact so Landing/Officer never break; define new clean citizen domain types in `src/citizen/types/`. **Phase 3.1** |
| `src/data/translations.ts` | `LANGUAGES` (shared w/ Landing) + legacy `UI_COPY` | `LandingNav` (`LANGUAGES`), Citizen (`UI_COPY`) | **PROTECTED** (`LANGUAGES`), **REPLACE** (`UI_COPY` for citizen) | Keep `LANGUAGES` exported unchanged; build full EN/HI/MR citizen localization dictionary in `src/citizen/i18n/` with zero `voiceSampleTranscript`. **Phase 3.1 / 3.2** |
| `src/App.tsx` | Root router + Landing/Officer host + 990-line Citizen monolith | `main.tsx` | **ADAPT (Slim down)** | Extract all Citizen Portal state, logic, and JSX into lazy-loaded `src/citizen/CitizenPortalApp.tsx`; reduce `App.tsx` to a thin ~90-line portal coordinator preserving Landing & Officer props identically. **Phase 3.1** |
| `src/components/Header.tsx`, `src/components/WorkflowBar.tsx` | Citizen portal chrome & stepper | `App.tsx` | **REPLACE** (then **REMOVE CANDIDATE** once cut over) | Hardcoded `AK`, missing sub-routing, unrestricted stepper clicks, partial i18n. **Phase 3.2** |
| `src/components/screens/VoiceReportingScreen.tsx` | Voice capture, analyser, Web Speech, demo preview | `App.tsx` | **REUSE LOGIC**, **REPLACE UI** | Extract genuine `getUserMedia`/`MediaRecorder`/`AnalyserNode` into clean `src/citizen/hooks/useAudioRecorder.ts` (fixing `[audioUrl]` cleanup & 60fps re-render bug); strip demo sample & fake SIM text. **Phase 3.4** |
| `src/components/screens/EvidenceUploadScreen.tsx` | File dropzone, validation, local preview | `App.tsx` | **REUSE LOGIC**, **REPLACE UI** | Extract MIME/size validation (tightened against SVG) into `src/citizen/utils/fileValidation.ts` + proper `URL.revokeObjectURL` management; remove simulated progress/AI summary. **Phase 3.6** |
| `ChannelSelectionScreen.tsx`, `ConversationalIntakeScreen.tsx`, `ReviewReportScreen.tsx`, `SubmissionSuccessScreen.tsx`, `CaseWorkspaceView.tsx`, `PortalSecondaryViews.tsx` | Legacy citizen screens | `App.tsx` | **REPLACE** (then **REMOVE CANDIDATE** after verified cutover) | Pervasive synthetic data, simulated AI, false receipts, English-only copy, generic UI. **Phases 3.1–3.10** |
| `TrackReportView`, `AwarenessView` (in `PortalSecondaryViews.tsx`) | Dead unused screens | None | **REMOVE CANDIDATE** | Unreachable; `TrackReportView` contains hardcoded fake status lookup. **Phase 3.1 / 3.12** |
| `package-lock.json` | Secondary npm lockfile | None (`.mise.toml` uses pnpm) | **REMOVE CANDIDATE** | Clarify package manager standardization with owner before removing. |

---

## Section 23 — Proposed Citizen Portal Architecture

Tailored strictly to the existing Vite + React 19 + TypeScript + Tailwind v4 + Motion stack (zero unnecessary framework churn):

```text
src/
├── App.tsx                          # Slimmed ~90-line root coordinator:
│                                    #   #          -> <LandingPage /> (unchanged)
│                                    #   #/officer* -> lazy <OfficerConsoleApp /> (unchanged)
│                                    #   #/portal*  -> lazy <CitizenPortalApp /> (new)
└── citizen/
    ├── CitizenPortalApp.tsx         # Citizen root: ErrorBoundary + CitizenProviders + CitizenRouter
    ├── routes.ts                    # Typed hash sub-router under #/portal/* (back/forward/refresh safe)
    ├── layouts/
    │   └── CitizenShell.tsx         # Protected ArchitecturalLattice(portal) + CipherLogoMark + Header + Skip-Link + Emergency 112 + Footer
    ├── i18n/
    │   ├── index.ts                 # Re-exports LANGUAGES from @/data/translations + typed t() hook
    │   ├── en.ts / hi.ts / mr.ts    # 100% localized EN/HI/MR citizen copy (zero synthetic samples)
    ├── components/                  # Citizen-scoped accessible UI primitives (Button, Surface, StatusPill, HonestStateView, Dialog, FieldOriginBadge, LiveRegion)
    ├── animations/                  # Procedural 2D SVG/Canvas/Motion modules (LivingVoiceCanvas, RegistrationSealSvg, GoldenJourneyPath, EvidenceLinkOverlay, ease.ts)
    ├── state/
    │   ├── CitizenSessionContext.tsx # Auth/session state (honest Unauthenticated/Unavailable until backend auth exists)
    │   ├── DraftContext.tsx         # Clean in-memory + explicit opt-in session draft (zero synthetic initial records!)
    │   └── stateModel.ts            # Discriminated AsyncResource<T> implementing all 9 Honest Application States
    ├── services/
    │   ├── apiClient.ts             # Typed fetch wrapper (AbortController, timeouts, idempotency header, normalized ApiError, env base URL, NEVER silent mock fallback)
    │   ├── capabilitiesService.ts   # Backend availability/channel discovery (returns Unavailable if unconfigured)
    │   ├── intakeService.ts         # Text, voice/STT, conversation, draft review contracts (provisional until handoff)
    │   ├── evidenceService.ts       # Multipart/presigned upload + progress + cancellation + processing status
    │   ├── registrationService.ts   # Explicit confirmation + idempotency + Uncertain timeout handling
    │   └── casesService.ts          # Authenticated case list, detail, timeline, info requests, notifications, resolution
    ├── types/
    │   ├── domain.ts                # Provisional UI-domain types explicitly separated from backend wire DTOs
    │   └── states.ts                # HonestState discriminated unions (Initial..Uncertain)
    ├── hooks/
    │   ├── useAudioRecorder.ts      # Extracted genuine MediaRecorder + AnalyserNode (Canvas/ref driven, clean teardown)
    │   ├── useObjectUrls.ts         # Leak-proof URL.createObjectURL / revokeObjectURL lifecycle manager
    │   └── useHashSubRoute.ts       # #/portal/* navigation with browser history & deep-link support
    ├── utils/
    │   ├── fileValidation.ts        # Strict MIME + extension + size + count validation (blocks SVG XSS)
    │   └── formatters.ts            # Locale-aware date/time formatting honoring en/hi/mr
    └── features/
        ├── home/                    # Phase 3.3: Citizen Home & Portal Entry
        ├── intake/                  # Phase 3.4: Unified Multimodal Intake (Text + Living Voice + Channels)
        ├── workspace/               # Phase 3.5: Living Document & Conversation Workspace
        ├── evidence/                # Phase 3.6: Evidence Studio & Convergence
        ├── review/                  # Phase 3.7: Review, Explicit Confirmation & Registration Seal
        ├── grievances/              # Phase 3.8: My Grievances & Living Case Workspace (Golden Journey)
        ├── resolution/              # Phase 3.9: Continuous Assistance, Info Requests & Resolution
        └── support/                 # Phase 3.10: Notifications, Profile, Auth, Help, Emergency 112
```

### Honest Application State Model (`src/citizen/types/states.ts`)
Every backend-dependent feature must use an explicit discriminated union (replacing all synthetic fallbacks):

| State | Exact Meaning | Citizen UI Rendering Rule |
|---|---|---|
| `initial` | No operation started yet | Calm prompt ready for citizen input |
| `loading` | Real HTTP request in flight | Accessible `aria-busy` skeleton/indicator + cancel where appropriate |
| `available` | Authoritative backend data received | Render verified backend payload with provenance labels |
| `empty` | Authoritative 200 response with 0 items | Honest empty state (e.g., "You have not filed any grievances yet") — **never** shown when backend is unreachable |
| `error` | Request failed (4xx/5xx/network) | Clear localized error + preserve all citizen input + explicit retry |
| `unavailable` | Endpoint not configured / 503 / backend unintegrated | Honest institutional notice: service currently unavailable, with Emergency `112` and available fallback guidance |
| `unauthorized` | 401/403 or no active session | Sign-in prompt or access-denied view; never render cached/other-user data |
| `stale` | Cached/previous data while refresh failed or pending | Visible "Last updated at … · Refreshing / unable to verify latest status" indicator |
| `uncertain` | Confirmation/registration request timed out or connection dropped mid-flight | **Critical:** Never claim success OR safe-to-resubmit blindly; show "Submission status uncertain — check My Grievances before retrying" with correlation/idempotency tracking |

### Safe Migration Strategy
1. **Single clean cutover per phase (no permanent dual portals):** In Phase 3.1, build `src/citizen/` architecture and switch `App.tsx` `#/portal` to render `CitizenPortalApp` (with honest `Unavailable`/clean empty states for unintegrated backend features).
2. **Quarantine legacy screens briefly only if reference needed, then delete** once all functional capabilities are verified in `src/citizen/` (no lingering dead code by Phase 3.12).
3. **Zero modifications to `src/landing/` and `src/components/officer/`** verified via `git diff --stat` at every phase gate.

---

## Section 24 — Backend Dependency and Readiness Matrix

| Future Citizen Experience | Dependency Classification | Notes / Honest State Until Backend Ready |
|---|---|---|
| Application Shell, Routing, Theme, i18n (`en`/`hi`/`mr`), Accessibility | **Frontend-independent** | Can be 100% completed in Phases 3.1–3.2. |
| Citizen Home & Portal Entry | **Frontend can be prepared; case summary requires backend** | Show clean portal entry + `Unavailable`/`Unauthorized` card where active cases/drafts would appear. |
| Emergency Assistance (`112`) & Help/Procedural Transparency | **Frontend-independent** | Static verified public-service guidance + `tel:112`. |
| Text Composer & Local Draft Editing | **Frontend can be prepared; AI conversation requires backend** | Citizen can type & structure text locally; sending to AI assistant shows honest `Unavailable` until `message.online`/intake API is verified. |
| Voice Recorder & Living Voice Waveform | **Frontend-independent (local capture); Transcription requires backend** | Real `MediaRecorder` + `AnalyserNode` waveform works locally; clearly label browser Web Speech (if optionally offered) vs. backend STT (`Unavailable`). |
| Evidence Studio (Selection, Validation, Local Preview) | **Frontend can be prepared; Upload/Processing/Integrity requires backend** | Real local staging + preview; upload/extraction/chain-of-custody shows honest `Unavailable` until Workflow `04` API is verified. |
| Authentication & Session Management | **Backend functionality not found / Requires coordination** | Render honest `Unavailable` / placeholder auth gate until OIDC/OTP/session contract is delivered. |
| Conversation, Clarification & Living Document Extraction | **Backend functionality not found / Contract requires verification** | Blocked on Workflow `00`/`01` (`message.online`, `message.offline`) contracts. |
| Grievance Review (`grievance.review`) | **Backend functionality not found / Contract requires verification** | Can display citizen-entered draft locally; backend review/routing suggestions marked `Unavailable`. |
| Confirmation, Registration & Receipt (`grievance.confirm`) | **Cannot be functionally completed without backend** | **Never** fabricate a Reference ID; show honest `Unavailable` when backend endpoint is absent. |
| My Grievances, Living Case Workspace & Golden Journey | **Cannot be functionally completed without backend** | Show honest `Unavailable` / `Unauthorized` (never `Empty` and never synthetic cases). |
| Additional Info Requests, Notifications, Resolution, Feedback, Reopening | **Backend functionality not found / Requires coordination** | Blocked on backend case-lifecycle, notification, and resolution contracts. |
| External Channels (Telegram, WhatsApp, Email, Voice Helpline) | **Contract requires verification / Backend inaccessible** | Do not display unverified phone/WhatsApp/email numbers; query `modes.status` or mark `Unavailable`. |

---

## Section 25 — Backend-Team Handoff Requirements

Prioritized contract questions for the CIPHER backend team (all conceptual — **no schemas invented**):

| Priority | Citizen Experience | Missing Contract Information | Required Semantics (Auth, Errors, Lifecycle, Idempotency) | Blocks Frontend Build or Only Integration? | Target Phase |
|---|---|---|---|---|---|
| **1 (Critical)** | **Base API Gateway, CORS, Auth & Session** (`01 — Application API`) | Base URL env var name (e.g., `VITE_CIPHER_API_BASE_URL`), auth mechanism (HTTP-only cookie vs. OIDC/OTP/bearer), citizen identity endpoint, CORS origins, standard error envelope | How citizen identity is verified; 401/403/429/503 payload shape; session expiration & logout endpoint; tenant/jurisdiction headers | Blocks live integration & Phase 3.10 auth UI | 3.1 / 3.10 |
| **2 (Critical)** | **Health & Channel Availability** (`health.status`, `modes.status`, `telemetry.status`) | Exact HTTP methods, paths, response fields for service readiness and active external channels (Telegram bot handle, verified WhatsApp number, official intake email, helpline) | Public/unauthenticated read allowed?; degraded-mode indicators; cache/polling cadence | Blocks dynamic channel cards in Phase 3.4 | 3.1 / 3.4 |
| **3 (Critical)** | **Conversational Intake & Extraction** (`message.online`, `message.offline`) | Exact endpoints, session/conversation ID lifecycle, streaming vs. request-response, language handling (`en`/`hi`/`mr`), returned assistant replies, clarification prompts, and extracted field provenance (`proposed` vs `citizen`) | Rate limits, payload size limits, partial extraction failures, offline/async handoff semantics, prompt-injection error handling | Blocks live intake in Phases 3.4–3.5 | 3.4 / 3.5 |
| **4 (Critical)** | **Voice Upload & Transcription (STT)** | Accepted audio codecs/containers (`audio/webm`, `audio/mp4`, `audio/ogg`), max duration/size, sync vs. async job polling, returned transcript + confidence + detected language | Consent metadata field; whether raw audio is preserved as evidence or discarded after STT | Blocks backend transcription in Phase 3.4 | 3.4 |
| **5 (Critical)** | **Evidence Upload & Processing** (`04 — Evidence Processing`) | Direct multipart vs. presigned upload URL, exact allowed MIME types (confirm SVG rejection), max file size & count, upload-to-draft/case linking, server evidence ID, processing states, extracted metadata, and evidence-to-field associations | Antivirus/malware rejection errors, integrity hash calculation (server-side SHA-256), deletion/replacement rules before vs. after submission | Blocks Phase 3.6 upload & Evidence Convergence | 3.6 |
| **6 (Critical)** | **Grievance Review & Confirmed Registration** (`grievance.review`, `grievance.confirm`) | Review payload vs. citizen-edited overrides, explicit confirmation attestation field, **idempotency key header/field** (`Idempotency-Key`), timeout/reconciliation lookup endpoint, official server-issued Reference ID, receipt payload (including downloadable PDF/structured receipt?) | Strict idempotency guarantee (preventing duplicate grievances on network retry); exact difference between `409 Conflict` / `200 OK` / `504 Timeout` | Blocks Phase 3.7 live submission & Registration Seal | 3.7 |
| **7 (High)** | **Case Listing, Detail & Lifecycle Timeline** | Paginated list endpoint (search, status filter, sort), single-case detail endpoint, dynamic event-log schema (non-linear stages, assigned desk, last-updated timestamp) | Strict citizen authorization (owner-only; confirm `OFFICER_ONLY` notes & Case Memory are filtered server-side!) | Blocks Phase 3.8 My Grievances & Golden Journey | 3.8 |
| **8 (High)** | **Information Requests, Resolution, Feedback & Reopening** | Schema for officer-issued info requests (ID, prompt, due date, attachment support), citizen response endpoint, resolution summary/documents schema, citizen feedback & reopen/escalation policy rules | Authorized state transitions for citizens (e.g., when is reopen permitted?); attachment linking to info requests | Blocks Phase 3.9 | 3.9 |
| **9 (Medium)** | **Notifications & Preferences** | Notification list/polling/SSE endpoint, mark-read/mark-all-read endpoints, contact preference persistence (SMS/WhatsApp/Email/language) | Delivery channel verification (OTP verification for phone/email?); unread count accuracy | Blocks Phase 3.10 | 3.10 |

---

## Section 26 — Phase-by-Phase Reconstruction Implications (Phases 3.1–3.12)

- **Phase 3.1 — Clean Frontend Architecture:** Create `src/citizen/` scaffold, `AsyncResource`/Honest State Model, `apiClient.ts` (zero mock fallbacks), `#/portal/*` hash sub-router, clean `DraftContext` (empty initial state), and slim `src/App.tsx` to lazy-load `CitizenPortalApp` and `OfficerConsoleApp` while leaving `LandingPage` and `cipherDataService` untouched. Eliminate all Citizen Portal imports of `cipherDataService` and `INITIAL_*` synthetic fixtures.
- **Phase 3.2 — Design System & Application Shell:** Build `CitizenShell` inheriting `ArchitecturalLattice variant="portal"`, `CipherLogoMark`, and `@theme` tokens via semantic citizen CSS classes/primitives (`Button`, `Surface`, `StatusBadge`, `HonestStateView`, `Dialog`, `LiveRegion`); add contrast-safe brass/amber text tokens (`#8A6836`/`#946615`); establish full `en`/`hi`/`mr` i18n under `src/citizen/i18n/` (re-exporting protected `LANGUAGES`); add skip-to-main link and 44×44px touch targets.
- **Phase 3.3 — Citizen Home & Portal Entry:** Replace `HomeView` with an editorial, calm public-service portal home matching Landing Page craft; preserve `#/portal` and `onReport`/`onSignIn` entry contracts; render honest `Unauthorized`/`Unavailable`/`Empty` states for active drafts & grievances instead of `CIP-2026-00125`.
- **Phase 3.4 — Unified Multimodal Intake:** Unify text, genuine voice (`useAudioRecorder` extracted from `VoiceReportingScreen` with Canvas/ref waveform & clean teardown), and verified channel availability (`modes.status` or honest `Unavailable`); remove fake inline voice, remove `voiceSampleTranscript`, remove hardcoded unverified phone/WhatsApp/email numbers; add multiline text composer.
- **Phase 3.5 — Living Document Workspace:** Reconstruct split conversation + structured draft workspace with genuine field provenance (`Citizen Provided` vs `Backend Proposed` vs `Citizen Confirmed`); drive animations solely from actual state diffs; replace fixed `max-h-[780px]` container with responsive `dvh`/safe-area mobile sheet with proper dialog semantics.
- **Phase 3.6 — Evidence Studio:** Extract strict file validation (blocking `image/svg+xml`) and leak-free `useObjectUrls` hook; wire genuine upload progress/cancellation/retry once Workflow `04` contract arrives; remove fake `setInterval` progress and hardcoded `aiSuggestedSummary`; implement Evidence Convergence only on genuine backend associations.
- **Phase 3.7 — Review, Confirmation & Registration:** Implement `grievance.review` + explicit citizen attestation + idempotent `grievance.confirm` with `Uncertain` timeout state; trigger **The Registration Seal** procedural SVG animation *only* on authoritative backend 2xx confirmation with server-issued Reference ID; preserve `.txt`/receipt export.
- **Phase 3.8 — My Grievances & Living Case Workspace:** Build authenticated list with real search/filter/pagination and non-linear **Golden Journey** timeline driven by genuine backend events; eliminate `reports[0]` fallback bug; surface honest `Not Found` / `Unauthorized` / `Unavailable` states.
- **Phase 3.9 — Resolution & Continuous Assistance:** Implement structured backend info-request cards, citizen response/attachment composer, resolution viewer, and authorized feedback/reopen flows strictly respecting citizen visibility boundaries (never exposing officer Case Memory or internal notes).
- **Phase 3.10 — Supporting Experiences:** Implement backend-connected Notifications (with synchronized unread counts), Profile/Preferences, Auth/Session expiration & clean sign-out (wiping any local draft data), Help & Safety (with clickable `tel:112`), and accessibility preferences.
- **Phase 3.11 — Cinematic Refinement:** Polish procedural 2D SVG/Canvas/`motion/react` interactions (`Living Voice`, `Living Document`, `Evidence Convergence`, `Registration Seal`, `Golden Journey`), audit `prefers-reduced-motion`, verify zero WebGL overhead in Citizen Portal, and verify zero impact on `src/landing/`.
- **Phase 3.12 — Integration & Design Freeze:**
  - *Frontend-independent checks:* `tsc --noEmit`, `vite build`, zero runtime console errors, `#/portal/*` routing/refresh/history, responsive sweep across all 8 target viewports (`320×640` through `1920×1080`), WCAG 2.2 AA audit (keyboard, focus, contrast, screen reader), EN/HI/MR Devanagari check, synthetic-data grep audit, Landing Page & Officer Console regression tests, bundle size inspection.
  - *Backend-dependent checks (require authorized backend env):* Auth/RBAC isolation, real text/voice/evidence intake, `grievance.review`, idempotent `grievance.confirm` + timeout recovery, live tracking/timeline, notifications, resolution, and external channel health verification.

---

## Section 27 — Prioritized Findings Register

### P0 — Critical

```text
Finding ID: F-001
Title: Client-side fabrication of official grievance Reference IDs and false registration confirmation
Severity: P0 — Critical (citizen in distress may believe a formal grievance was registered when zero server transmission occurred)
Evidence classification: VERIFIED
File: src/App.tsx; src/components/screens/ReviewReportScreen.tsx; src/components/screens/SubmissionSuccessScreen.tsx
Lines: App.tsx:558-630; ReviewReportScreen.tsx:93-104; SubmissionSuccessScreen.tsx:91-112
Symbol: handleConfirmAndSubmitReport, handleTriggerSubmit, SubmissionSuccessScreen
Observed behavior: After a 1150ms setTimeout spinner ("Registering Report Securely..."), App.tsx fabricates a sequential ID (`CIP-2026-00125`+), assigns a hardcoded Pune department, saves to localStorage, and displays "Your grievance has been successfully registered with CIPHER" with a downloadable receipt.
Root cause or likely cause: Rapid prototype simulation built before backend registration API existed.
Affected functionality: Grievance confirmation, registration receipt, citizen trust.
Impact: High-severity false confirmation and potential real-world harm if deployed without backend integration.
Confidence: High (100% verified in source)
Recommended future action: Remove client-side ID fabrication and fake spinner; gate registration strictly on authoritative backend 2xx response with idempotency key and Honest Unavailable/Uncertain states.
Target phase: Phase 3.1 (removal of fake flow) & Phase 3.7 (genuine backend registration)
Dependencies: Backend `grievance.confirm` contract (Handoff #6)
Verification still required: End-to-end confirmation & timeout-reconciliation tests against live backend.
```

```text
Finding ID: F-002
Title: Complete absence of authentication, citizen isolation, and Officer Console access control
Severity: P0 — Critical (any user can open #/officer and access/modify all local cases and officer-only notes; citizen identity is hardcoded)
Evidence classification: VERIFIED
File: src/App.tsx; src/components/screens/PortalSecondaryViews.tsx; src/components/officer/OfficerConsoleApp.tsx
Lines: App.tsx:197-201, 648-682, 848; PortalSecondaryViews.tsx:561-569
Symbol: App, ProfileView, OfficerConsoleApp
Observed behavior: Landing "Sign In" routes directly to Citizen Home without authentication; Profile displays hardcoded "Aarav Kulkarni"; navigating to #/officer loads the Officer Console with zero authentication or RBAC check.
Root cause or likely cause: Prototype explicitly deferred authentication/RBAC per docs/PROTOTYPE_IMPLEMENTATION_PLAN.md.
Affected functionality: Authentication, authorization, profile, case privacy, cross-portal security.
Impact: Unauthorized access to officer interface and lack of citizen identity isolation.
Confidence: High
Recommended future action: Introduce CitizenSessionContext with honest Unauthorized/Unavailable auth states in Phase 3.1; integrate backend OIDC/session auth and server-enforced RBAC in Phase 3.10.
Target phase: Phase 3.1 & Phase 3.10
Dependencies: Backend Auth/Session contract (Handoff #1)
Verification still required: Server-side authorization & 401/403 handling verification.
```

```text
Finding ID: F-003
Title: Fabricated external intake destinations and false multi-channel draft sync claims
Severity: P0 — Critical (misleads citizens into sending sensitive grievance details to unverified phone/WhatsApp/email endpoints)
Evidence classification: VERIFIED
File: src/components/screens/ChannelSelectionScreen.tsx
Lines: 220-234
Symbol: ChannelSelectionScreen (assistedModalChannel drawer)
Observed behavior: Displays hardcoded phone `1800-112-4400`, WhatsApp `+91 20 2612 0100`, and email `intake@cipher-portal.in` instructing citizens to quote their local `draftId` for automatic portal sync.
Root cause or likely cause: Static prototype copy written without live channel integrations.
Affected functionality: External intake channels (Phone, WhatsApp, Email).
Impact: Citizens may transmit sensitive personal/incident data to non-existent or unmonitored addresses expecting portal continuity.
Confidence: High
Recommended future action: Remove hardcoded unverified channel destinations from Citizen Portal; render channel availability dynamically from verified backend config (`modes.status`) or show Honest Unavailable state.
Target phase: Phase 3.1 & Phase 3.4
Dependencies: Backend channel availability contract (Handoff #2)
Verification still required: Backend team confirmation of official verified endpoints.
```

```text
Finding ID: F-004
Title: Voice confirmation silently injects fabricated factual statement into citizen-confirmed report
Severity: P0 — Critical (corrupts citizen testimony with unstated facts marked as citizen-confirmed)
Evidence classification: VERIFIED
File: src/App.tsx
Lines: 363-379
Symbol: handleApplyVoiceTranscript
Observed behavior: When a citizen confirms a voice transcript, App.tsx unconditionally sets `additionalInfo` to `"SIM card blocked immediately after incident (from citizen-reviewed voice statement)."` with `origin: 'confirmed'` if `additionalInfo` was pending—even if the citizen reported an unrelated crime!
Root cause or likely cause: Hardcoded single-scenario demo handler for mobile theft.
Affected functionality: Voice reporting, draft integrity, legal accuracy of grievance statement.
Impact: Introduces fabricated facts into citizen-confirmed grievances.
Confidence: High
Recommended future action: Eliminate hardcoded `additionalInfo` injection immediately; persist only the exact citizen-reviewed transcript.
Target phase: Phase 3.1 & Phase 3.4
Dependencies: None
Verification still required: Unit test verifying voice transcript application mutates only transcript/description without injecting extra claims.
```

```text
Finding ID: F-005
Title: False evidence preservation and encryption claims while files exist only in volatile browser memory
Severity: P0 — Critical (misleads citizens into believing evidence is uploaded, encrypted, and preserved when refreshing loses all files)
Evidence classification: VERIFIED
File: src/App.tsx; src/components/screens/ConversationalIntakeScreen.tsx; src/components/screens/ReviewReportScreen.tsx
Lines: App.tsx:189, 206-209, 250-275; ConversationalIntakeScreen.tsx:405; ReviewReportScreen.tsx:466
Symbol: evidenceItems, EvidenceUploadScreen, ReviewReportScreen
Observed behavior: Selected files are never transmitted over the network and never persisted to localStorage, yet UI animates upload to 100%, badges them "Original files preserved", and claims they are "encrypted and shared exclusively with authorized grievance redressal personnel".
Root cause or likely cause: Simulated upload interval masking missing Evidence Processing backend (`04`).
Affected functionality: Evidence handling, chain-of-custody honesty.
Impact: Citizens may delete original photos/documents from their device believing CIPHER securely preserved them.
Confidence: High
Recommended future action: Remove fake upload progress interval; clearly distinguish local-only staging vs. backend-confirmed upload; show Honest Unavailable until Evidence API (`04`) is integrated.
Target phase: Phase 3.1 & Phase 3.6
Dependencies: Backend Evidence Processing contract (Handoff #5)
Verification still required: End-to-end upload, refresh persistence, and server acknowledgement verification.
```

### P1 — High

```text
Finding ID: F-006
Title: Complete absence of backend API layer and unverified workflow contracts (00–05)
Severity: P1 — High (blocks all live end-to-end citizen functionality)
Evidence classification: BLOCKED / VERIFIED
File: src/services/cipherDataService.ts (sole service file in repo)
Lines: 1-823
Symbol: cipherDataService
Observed behavior: Zero HTTP clients, base URLs, env vars, or API definitions exist in src/. None of workflows 00–05 or operations (`modes.status`, `message.online`, `grievance.review`, `grievance.confirm`, etc.) appear anywhere in the repository.
Root cause or likely cause: Repository was developed as a frontend-only prototype while backend services are developed separately.
Affected functionality: All live citizen workflows.
Impact: Full functional integration cannot be completed until backend contracts are supplied and verified.
Confidence: High
Recommended future action: Build clean typed `src/citizen/services/apiClient.ts` with honest Unavailable defaults in Phase 3.1; deliver Section 25 handoff to backend team.
Target phase: Phase 3.1 (architecture) & Phases 3.4–3.10 (integration)
Dependencies: Backend team handoff (Section 25)
Verification still required: Contract sign-off and integration testing against live staging API.
```

```text
Finding ID: F-007
Title: Pervasive synthetic default state injected into every fresh Citizen Portal session
Severity: P1 — High (violates zero-synthetic-data mandate and confuses citizens with a pre-filled stolen-phone case)
Evidence classification: VERIFIED
File: src/App.tsx; src/data/translations.ts
Lines: App.tsx:61-195, 830; translations.ts:105-106, 153-154, 201-202
Symbol: INITIAL_DRAFT, INITIAL_MESSAGES, INITIAL_NOTIFICATIONS, INITIAL_SAMPLE_CASE, voiceSampleTranscript
Observed behavior: Every fresh Citizen session starts with a pre-filled theft draft (`CIP-DRAFT-842`), 7 scripted chat messages, 1 notification, and a pre-submitted case (`CIP-2026-00125`). Clicking "Start another incident report" reloads `INITIAL_DRAFT` and leaves prior `messages` intact.
Root cause or likely cause: Hardcoded demo defaults embedded in App.tsx.
Affected functionality: Home, Channel Selection, AI Chat, Voice, Review, My Grievances, Notifications.
Impact: Contaminates genuine citizen workflows with synthetic records.
Confidence: High
Recommended future action: Eliminate all `INITIAL_*` synthetic records and `voiceSampleTranscript` from Citizen Portal runtime in Phase 3.1.
Target phase: Phase 3.1
Dependencies: None
Verification still required: Clean-browser launch test verifying zero pre-filled cases, drafts, messages, or identities.
```

```text
Finding ID: F-008
Title: Simulated AI chat, fake inline voice transcription, fake quick-attach PDF, and fake AI extraction summaries
Severity: P1 — High (impersonates CIPHER backend agents in frontend code)
Evidence classification: VERIFIED
File: src/App.tsx; src/components/screens/ConversationalIntakeScreen.tsx; src/components/screens/CaseWorkspaceView.tsx
Lines: App.tsx:264-266, 307-361, 478-527, 550-556; ConversationalIntakeScreen.tsx:108-116, 147-161; CaseWorkspaceView.tsx:112-125
Symbol: handleSendChatMessage, handleSimulateUploadState, handleQuickAttachFromChat, handleFinishInlineVoice, companionQA
Observed behavior: Chat replies use 800ms setTimeout + keyword `includes`; inline chat mic fabricates Galaxy S23 text without recording; chat paperclip injects a fake S23 tax invoice PDF; all uploaded files receive hardcoded "device purchase details" AI summary; "AI Case Companion" is 3 static strings.
Root cause or likely cause: Rapid prototype simulation.
Affected functionality: Conversational intake, voice intake, evidence extraction, case companion.
Impact: Deceives citizens into thinking AI is analyzing their actual words and files.
Confidence: High
Recommended future action: Delete all simulated intelligence handlers; wire genuine backend APIs or display Honest Unavailable states.
Target phase: Phase 3.1, 3.4, 3.5, 3.6, 3.8
Dependencies: Backend Intake & Evidence contracts (Handoffs #3, #5)
Verification still required: Static audit confirming zero scripted AI reply handlers remain.
```

```text
Finding ID: F-009
Title: Monolithic App.tsx (990 lines) tightly couples Citizen Portal, Landing Page, Officer Console, and cipherDataService
Severity: P1 — High (creates high regression risk for protected portals during reconstruction)
Evidence classification: VERIFIED
File: src/App.tsx; src/components/screens/CaseWorkspaceView.tsx
Lines: App.tsx:1-990; CaseWorkspaceView.tsx:24, 88
Symbol: App, enrichCitizenReport, CaseWorkspaceView
Observed behavior: App.tsx mixes root routing, Landing/Officer mounting, full Citizen state/storage, and direct `cipherDataService` mutations/reads. CaseWorkspaceView also imports `cipherDataService` directly.
Root cause or likely cause: Incremental prototype growth without portal module isolation.
Affected functionality: Overall maintainability, Landing/Officer stability, bundle size (813 KB main chunk).
Impact: Edits to citizen logic risk regressing protected portals and prevent clean code splitting.
Confidence: High
Recommended future action: Extract Citizen Portal into lazy-loaded `src/citizen/CitizenPortalApp.tsx`, sever all citizen imports of `cipherDataService`, and reduce `App.tsx` to a thin coordinator.
Target phase: Phase 3.1
Dependencies: Preserve exact prop contracts for `LandingPage` and `OfficerConsoleApp`.
Verification still required: Landing and Officer regression checklist after slimming `App.tsx`.
```

```text
Finding ID: F-010
Title: State-only citizen sub-navigation with no URLs, unrestricted stepper bypass, and broken deep links
Severity: P1 — High (breaks browser back/forward/refresh and allows jumping straight to fake success screen)
Evidence classification: VERIFIED
File: src/App.tsx; src/components/WorkflowBar.tsx; src/components/screens/CaseWorkspaceView.tsx; src/components/screens/PortalSecondaryViews.tsx
Lines: App.tsx:184-185, 675-678, 912, 945; WorkflowBar.tsx:131-151; CaseWorkspaceView.tsx:84-86, 433; PortalSecondaryViews.tsx:512
Symbol: App, WorkflowBar, CaseWorkspaceView, NotificationsView
Observed behavior: (1) All citizen screens live behind `activeNav`/`reportStep` state with no URLs; refresh always resets to `home`. (2) `WorkflowBar` lets users click `5. Acknowledgement` directly without submitting. (3) Case search for nonexistent ID silently falls back to `reports[0]`. (4) `LandingFooter` `onOpenPortal('awareness')` is ignored (routes to `help`). (5) Notification click ignores `referenceId`. (6) Case Workspace "+ Stage Supplemental Evidence" routes to intake draft uploader instead of submitted case.
Root cause or likely cause: Ad-hoc state navigation without a structured router or route guards.
Affected functionality: Navigation, deep linking, tracking, intake confirmation integrity.
Impact: Broken UX on refresh/back button and misleading screen states.
Confidence: High
Recommended future action: Implement typed `#/portal/*` hash sub-router with explicit step guards, genuine "Not Found" lookup handling, and proper case-scoped deep links.
Target phase: Phase 3.1 & Phase 3.2
Dependencies: Must namespace under `#/portal/...` to avoid Landing `#chapter` anchor collisions.
Verification still required: Browser back/forward/refresh/deep-link testing in Phase 3.12.
```

```text
Finding ID: F-011
Title: Plaintext sensitive grievance narratives and contact PII persisted indefinitely in localStorage
Severity: P1 — High (privacy exposure on shared devices; zero cleanup or logout)
Evidence classification: VERIFIED
File: src/App.tsx
Lines: 147, 174-181, 204-213
Symbol: STORAGE_KEY ('cipher_portal_state_v1')
Observed behavior: Drafts, full chat transcripts, phone numbers, email addresses, and submitted case snapshots are serialized as plaintext JSON to `localStorage` indefinitely and parsed synchronously on every render.
Root cause or likely cause: Local-only prototype persistence with no backend storage or session lifecycle.
Affected functionality: Citizen privacy, performance.
Impact: Subsequent users on shared devices can read prior citizens' sensitive criminal grievances.
Confidence: High
Recommended future action: Stop storing submitted cases or PII in `localStorage`; persist only non-sensitive UI preferences (`language`); ensure any optional local draft uses explicit consent/cleanup on submit or logout.
Target phase: Phase 3.1 & Phase 3.10
Dependencies: Backend session & server-side draft storage (Handoffs #1, #3)
Verification still required: Storage inspection confirming zero sensitive PII in `localStorage` after submission/logout.
```

### P2 — Medium

```text
Finding ID: F-012
Title: Severe localization gap (~75%+ hardcoded English) and hardcoded 'en-IN' timestamp formatting
Severity: P2 — Medium
Evidence classification: VERIFIED
File: src/data/translations.ts; src/App.tsx; src/components/WorkflowBar.tsx; src/components/screens/*
Lines: translations.ts:16-204; App.tsx:40, 54
Symbol: UI_COPY, formatLocalTimestamp, getFormattedNowTime
Observed behavior: Only 33 strings are translated into HI/MR; most Citizen screens, errors, tabs, and WorkflowBar labels remain hardcoded English. Date/time formatters hardcode 'en-IN'.
Root cause or likely cause: Partial i18n pass during rapid prototyping.
Affected functionality: Multilingual accessibility (Hindi & Marathi citizens).
Impact: Non-English citizens face mostly English UI despite selecting Hindi or Marathi.
Confidence: High
Recommended future action: Create complete, typed `en`/`hi`/`mr` dictionaries in `src/citizen/i18n/` and locale-aware date/number formatters.
Target phase: Phase 3.2 (and enforced across Phases 3.3–3.10)
Dependencies: Keep `LANGUAGES` export in `src/data/translations.ts` intact for `LandingNav`.
Verification still required: Full EN/HI/MR visual & Devanagari line-height check in Phase 3.12.
```

```text
Finding ID: F-013
Title: Design system token bypass (zero CSS var/theme token usage) and 6 off-token hex literals
Severity: P2 — Medium
Evidence classification: VERIFIED
File: src/components/Header.tsx; src/components/WorkflowBar.tsx; src/components/screens/*; src/App.tsx
Lines: Repo-wide citizen components (1,000+ raw hex occurrences)
Symbol: Citizen portal Tailwind arbitrary hex classes
Observed behavior: Zero citizen components reference `@theme` utilities (`bg-ivory`, `text-navy`, etc.) or `var(--color-*)`; 6 undocumented hex values (`#8A6836`, `#293D53`, `#946615`, `#D8BD91`, `#9E7842`) are scattered inline.
Root cause or likely cause: Direct copy-paste hex literals instead of semantic token primitives.
Affected functionality: Visual consistency, maintainability, WCAG contrast governance.
Impact: High visual drift and duplicated inline styling across screens.
Confidence: High
Recommended future action: Adopt semantic Tailwind v4 theme utilities and documented citizen text-safe brass/amber tokens via reusable UI primitives in `src/citizen/components/`.
Target phase: Phase 3.2
Dependencies: Keep `src/index.css` `@theme` tokens intact for Landing & Officer portals.
Verification still required: Automated contrast check across all token pairs.
```

```text
Finding ID: F-014
Title: Object URL memory leak and SVG MIME type acceptance in evidence staging
Severity: P2 — Medium
Evidence classification: VERIFIED
File: src/App.tsx; src/components/screens/EvidenceUploadScreen.tsx
Lines: App.tsx:415-425, 445, 467-476, 539-542; EvidenceUploadScreen.tsx:159
Symbol: validateFile, buildEvidenceItem, handleReplaceEvidenceItem, handleRemoveEvidenceItem
Observed behavior: `URL.createObjectURL(file)` is never revoked on remove/replace/unmount; `file.type.startsWith('image/')` permits `image/svg+xml` uploads despite UI copy restricting images to JPG/PNG.
Root cause or likely cause: Missing cleanup lifecycle and overly broad MIME prefix check.
Affected functionality: Evidence preview memory usage and XSS hygiene.
Impact: Memory leaks on large videos/images and potential SVG XSS surface if later served unsanitized.
Confidence: High
Recommended future action: Implement `useObjectUrls` hook with deterministic `URL.revokeObjectURL` cleanup and explicit MIME allowlist excluding SVG.
Target phase: Phase 3.6
Dependencies: Confirm final MIME allowlist with Backend Evidence contract (Handoff #5).
Verification still required: Unit tests for file validation and URL revocation.
```

```text
Finding ID: F-015
Title: VoiceReportingScreen 60fps React re-render loop, cleanup dependency bug, and `any` types
Severity: P2 — Medium
Evidence classification: VERIFIED
File: src/components/screens/VoiceReportingScreen.tsx
Lines: 56, 84-89, 144, 160, 170, 228, 237-246, 255
Symbol: VoiceReportingScreen, stopMediaResources, tick
Observed behavior: `requestAnimationFrame` calls `setLiveLevels(bars)` 60 times/sec re-rendering the entire 745-line component; unmount cleanup `useEffect` depends on `[audioUrl]` causing premature `stopMediaResources()` on URL updates; 6 `any` usages bypass TS strictness.
Root cause or likely cause: Imperative media/audio loop coupled directly to React component state.
Affected functionality: Voice recording performance, recording stability, type safety.
Impact: Main-thread jank on mobile devices during voice recording and fragile media teardown.
Confidence: High
Recommended future action: Extract `useAudioRecorder` hook + Canvas/ref-driven `LivingVoiceCanvas` with proper unmount-only media cleanup and typed SpeechRecognition declarations.
Target phase: Phase 3.4
Dependencies: None
Verification still required: Mobile browser recording & memory/FPS check in Phase 3.12.
```

```text
Finding ID: F-016
Title: Accessibility and responsive layout defects across citizen screens
Severity: P2 — Medium
Evidence classification: VERIFIED
File: src/components/screens/ChannelSelectionScreen.tsx; ConversationalIntakeScreen.tsx; ReviewReportScreen.tsx; CaseWorkspaceView.tsx; WorkflowBar.tsx; EvidenceUploadScreen.tsx
Lines: ChannelSelectionScreen.tsx:135-146, 209; ConversationalIntakeScreen.tsx:449, 723; ReviewReportScreen.tsx:168-210; CaseWorkspaceView.tsx:299-323; WorkflowBar.tsx:112, 166; EvidenceUploadScreen.tsx:260, 270
Symbol: Multiple citizen components
Observed behavior: Missing skip-to-main link; `<div role="button">` cards; unassociated `<label>`s in Review edit mode; incomplete ARIA tablist/tabpanel pattern; dialogs/sheets lacking Escape & focus management; fixed `min-h-[640px] max-h-[780px]` chat box causing mobile nested scroll; multiple controls under 44×44px; no safe-area insets.
Root cause or likely cause: Rapid UI assembly without shared accessible primitives.
Affected functionality: Mobile usability (320px–430px) and assistive technology access.
Impact: Barriers for citizens on low-end smartphones or using keyboard/screen readers.
Confidence: High
Recommended future action: Build WCAG 2.2 AA-aligned primitives (Dialog, Tabs, FormField, Button >=44px) and `dvh`/safe-area responsive layouts in Phase 3.2–3.10.
Target phase: Phase 3.2–3.10
Dependencies: None
Verification still required: Keyboard, screen-reader, contrast, and 8-viewport responsive testing in Phase 3.12.
```

```text
Finding ID: F-017
Title: Notification read-state desynchronization and unread badge mismatch
Severity: P2 — Medium
Evidence classification: VERIFIED
File: src/App.tsx
Lines: 685, 918-946
Symbol: unreadCount, NotificationsView wiring
Observed behavior: `Header` counts only local `notifications`, omitting `cipherDataService` notifications rendered in `NotificationsView`; clicking "Mark all as read" never marks `cipherDataService` notifications as read.
Root cause or likely cause: Split notification state across two independent stores.
Affected functionality: Citizen notifications.
Impact: Confusing unread counts and stuck unread badges.
Confidence: High
Recommended future action: Unify citizen notifications behind single backend-backed `notificationsService` and state store.
Target phase: Phase 3.1 & Phase 3.10
Dependencies: Backend notifications contract (Handoff #9)
Verification still required: Notification read/unread state tests.
```

```text
Finding ID: F-018
Title: Zero automated tests, zero CI workflows, and missing typecheck/lint scripts
Severity: P2 — Medium
Evidence classification: VERIFIED
File: package.json
Lines: 6-11
Symbol: scripts
Observed behavior: No test runner, no test files, no `.github/workflows`, no `typecheck` (`tsc --noEmit`) script, and no linter configured.
Root cause or likely cause: Prototype-stage tooling setup.
Affected functionality: Regression protection for Landing Page, Officer Console, and reconstructed Citizen Portal.
Impact: High risk of silent regressions during Phases 3.1–3.12.
Confidence: High
Recommended future action: Add non-invasive `typecheck` script and unit/component test plan for new `src/citizen/` modules in Phase 3.1/3.12 (with owner approval for any new devDependency like `vitest`).
Target phase: Phase 3.1 & Phase 3.12
Dependencies: Owner approval if adding a test runner.
Verification still required: Execution of `tsc --noEmit` and build in future implementation phases.
```

### P3 — Low

```text
Finding ID: F-019
Title: Dead citizen components (`TrackReportView`, `AwarenessView`), unused prop (`onSimulateUploadState`), dual lockfiles, and unreferenced landing asset
Severity: P3 — Low
Evidence classification: VERIFIED
File: src/components/screens/PortalSecondaryViews.tsx; src/components/screens/EvidenceUploadScreen.tsx; package-lock.json; src/assets/landing/hero-citizen.webp
Lines: PortalSecondaryViews.tsx:152-377; EvidenceUploadScreen.tsx:30, 42
Symbol: TrackReportView, AwarenessView, onSimulateUploadState
Observed behavior: `TrackReportView` and `AwarenessView` are exported but never imported; `onSimulateUploadState` is passed to `EvidenceUploadScreen` but unused inside; both `pnpm-lock.yaml` and `package-lock.json` exist; `hero-citizen.webp` (118 KB) is unreferenced.
Root cause or likely cause: Leftover refactoring artifacts.
Affected functionality: Code hygiene and dependency determinism.
Impact: Minor confusion and lockfile drift risk.
Confidence: High
Recommended future action: Remove dead citizen components when replacing `PortalSecondaryViews.tsx`; ask project owner before removing `package-lock.json` or `hero-citizen.webp` (do not touch `src/assets/landing/` without explicit authorization).
Target phase: Phase 3.1 / Phase 3.12
Dependencies: Owner confirmation for lockfile/asset cleanup.
Verification still required: Dependency graph re-check after cleanup.
```

```text
Finding ID: F-020
Title: Local edit buffers in ReviewReportScreen and ProfileView do not resync when draft prop changes; no root ErrorBoundary
Severity: P3 — Low
Evidence classification: VERIFIED
File: src/components/screens/ReviewReportScreen.tsx; src/components/screens/PortalSecondaryViews.tsx; src/App.tsx
Lines: ReviewReportScreen.tsx:56-62; PortalSecondaryViews.tsx:532-533; App.tsx:173
Symbol: ReviewReportScreen, ProfileView, App
Observed behavior: Form buffers initialize from props once and never update if external state changes; uncaught render errors in Citizen Portal crash the entire app (no ErrorBoundary).
Root cause or likely cause: Missing controlled/keyed form design and missing boundary component.
Affected functionality: Form consistency and fault tolerance.
Impact: Stale form inputs and white-screen crashes on unexpected errors.
Confidence: High
Recommended future action: Add `CitizenErrorBoundary` inside `CitizenPortalApp` and key/control edit forms properly during reconstruction.
Target phase: Phase 3.1 & Phase 3.7
Dependencies: None
Verification still required: ErrorBoundary fallback verification.
```

---

## Section 28 — Phase 3.1 Implementation Preparation

### Recommended Phase 3.1 Scope (Clean Frontend Architecture)
1. **Extract & isolate Citizen Portal out of `src/App.tsx`:**
   - Slim [src/App.tsx](../src/App.tsx) to a thin root coordinator (~80–110 lines) managing `view` (`landing` | `portal` | `officer`), `language` (persisted cleanly in a minimal preference key `cipher_ui_language_v1` rather than a monolithic PII blob), and lazy-loading `CitizenPortalApp` and `OfficerConsoleApp`.
   - Preserve the exact prop contracts passed to `LandingPage` (`language`, `onChangeLanguage`, `onReport`, `onSignIn`, `onOpenPortal`, `onOpenOfficer`) and `OfficerConsoleApp` (`onOpenCitizenPortal`, `onOpenLanding`, `onDataMutated`).
2. **Create `src/citizen/` architectural foundation (proposed new paths):**
   - `src/citizen/CitizenPortalApp.tsx` (with `CitizenErrorBoundary` + providers + sub-router)
   - `src/citizen/routes.ts` & `src/citizen/hooks/useHashSubRoute.ts` (`#/portal`, `#/portal/intake`, `#/portal/workspace`, `#/portal/evidence`, `#/portal/review`, `#/portal/receipt/:refId`, `#/portal/grievances`, `#/portal/grievances/:refId`, `#/portal/notifications`, `#/portal/profile`, `#/portal/help`, plus fallback)
   - `src/citizen/types/states.ts` (9-state Honest Application State Model: `initial`, `loading`, `available`, `empty`, `error`, `unavailable`, `unauthorized`, `stale`, `uncertain`)
   - `src/citizen/types/domain.ts` (provisional citizen UI-domain types cleanly labeled as provisional where backend DTOs are pending)
   - `src/citizen/services/apiClient.ts` (typed `fetch` client reading `VITE_CIPHER_API_BASE_URL`, AbortController, timeouts, idempotency key header, normalized error handling, returning explicit `unavailable` when unconfigured — **zero mock fallbacks**)
   - `src/citizen/services/{capabilitiesService,intakeService,evidenceService,registrationService,casesService}.ts`
   - `src/citizen/state/{CitizenSessionContext,DraftContext}.tsx` (clean empty initial draft; zero synthetic data; zero `cipherDataService` calls)
   - `src/citizen/i18n/{index,en,hi,mr}.ts` (re-exporting protected `LANGUAGES` from `src/data/translations.ts`, zero `voiceSampleTranscript`)
   - `src/citizen/hooks/useObjectUrls.ts` & `src/citizen/utils/fileValidation.ts` (strict MIME allowlist blocking SVG, deterministic `URL.revokeObjectURL`)
3. **Eliminate all synthetic Citizen Portal runtime data & simulated behaviors:**
   - Remove `INITIAL_DRAFT`, `INITIAL_MESSAGES`, `INITIAL_NOTIFICATIONS`, `INITIAL_SAMPLE_CASE`, `handleSendChatMessage` fake timeout, `handleSimulateUploadState`, `handleQuickAttachFromChat`, `handleConfirmAndSubmitReport` fake ID generator, fake `SIM card blocked` injection, and all Citizen imports of `cipherDataService` from `App.tsx`.
   - Wire clean placeholder/structural Phase 3.1 views in `CitizenPortalApp` using the Honest State Model until visual reconstruction in Phases 3.2–3.10.

### Explicitly Excluded from Phase 3.1
- Visual redesign / final cinematic UI polish (Phases 3.2–3.11).
- Any edits to `src/landing/*`, `src/assets/landing/*`, `src/components/officer/*`, `src/services/cipherDataService.ts`, `src/data/seedGrievances.ts`, `src/types/cipher-intelligence.ts`, `src/index.css`, `BrandMark.tsx`, `ArchitecturalLattice.tsx`.
- Inventing backend API schemas or adding mock production responses.
- Adding new third-party dependencies unless explicitly approved by the project owner.

### Existing Files Classification for Phase 3.1
- **Preserve unchanged (Protected):** `src/landing/*`, `src/assets/landing/*`, `src/components/officer/*`, `src/services/cipherDataService.ts`, `src/data/seedGrievances.ts`, `src/types/cipher-intelligence.ts`, `src/components/BrandMark.tsx`, `src/components/ArchitecturalLattice.tsx`, `src/types/cipher.ts`, `src/data/translations.ts`, `src/index.css`, `index.html`, `src/main.tsx`, `vite.config.ts`.
- **Modify (Minimal & surgical):** [src/App.tsx](../src/App.tsx) (slim to root coordinator + lazy-loaded portals).
- **Replace / Retire (after Phase 3.1 cutover verified):** `src/components/Header.tsx`, `src/components/WorkflowBar.tsx`, `src/components/screens/*` (keep `VoiceReportingScreen.tsx` logic referenced until `useAudioRecorder` is extracted in Phase 3.4, or extract in 3.1/3.4 cleanly).

### Acceptance Criteria & Validation Steps for Phase 3.1
- `npx tsc --noEmit` exits 0 with zero errors.
- `pnpm run build` exits 0; `CitizenPortalApp` and `OfficerConsoleApp` emit as separate lazy chunks alongside `CinematicCanvas`.
- `git diff --name-only` confirms **zero** changes in `src/landing/`, `src/assets/landing/`, `src/components/officer/`, `src/services/cipherDataService.ts`, `src/data/seedGrievances.ts`, and `src/index.css`.
- Static grep inside `src/citizen/` and `src/App.tsx` confirms zero synthetic names (`Aarav`, `CIP-2026-00125`, `CIP-DRAFT-842`, `Galaxy S23`, `1800-112-4400`, `intake@cipher-portal.in`), zero `setTimeout`-simulated AI/submissions, and zero imports of `cipherDataService`.
- Browser verification: Landing Page renders & navigates to `#/portal` and `#/officer` identically; Officer Console still loads its 3 synthetic demo cases and `resetDemoState` works; Citizen Portal boots cleanly with zero pre-filled cases and honest `Unavailable` states for unconnected APIs.
- **Rollback readiness:** Because `src/citizen/` is strictly additive and only `src/App.tsx` switches the `#/portal` branch, rollback is a single-file revert of `src/App.tsx`.

---

## Section 29 — Unresolved Questions and Decisions

Decisions requiring **Project Owner** or **Backend Team** input before relevant phases:

1. **Routing mode (Project Owner — before Phase 3.1):** Confirm keeping hash-namespaced sub-routing (`#/portal/...`, `#/officer`) vs. History API (`/portal/...`). *Recommendation:* Stay on `#/portal/...` in Phase 3.1 so `LandingPage` `#chapter` anchors and Vercel static hosting require zero rewrite changes.
2. **Legacy `src/components/screens/*` removal timing (Project Owner — Phase 3.1):** Delete legacy citizen screen files immediately upon Phase 3.1 cutover (after extracting voice/file validation helpers) vs. retain until Phase 3.10? *Recommendation:* Remove dead `TrackReportView`/`AwarenessView` immediately and retire each legacy screen as its replacement lands (or cleanly in Phase 3.1 once voice/file utilities are extracted).
3. **Test runner & typecheck script (Project Owner — Phase 3.1):** Approve adding `"typecheck": "tsc --noEmit"` to `package.json` and whether `vitest` + `@testing-library/react` should be added for automated unit/contract testing in `src/citizen/`.
4. **Lockfile standardization & unused asset (Project Owner — Phase 3.1/3.12):** Confirm removing redundant `package-lock.json` (standardizing on `pnpm-lock.yaml` per `.mise.toml`), and confirm whether `src/assets/landing/hero-citizen.webp` should stay untouched under landing freeze.
5. **Citizen Auth & Anonymous Intake Policy (Project Owner + Backend Team — before Phase 3.4/3.10):** Can citizens draft or submit grievances anonymously/unauthenticated, or is OTP/OIDC authentication required before intake, confirmation, or tracking?
6. **Backend API Contracts (Backend Team — Section 25, Handoffs #1–#9):** Provide authoritative OpenAPI/JSON specs for Application API (`01`), Core Processor (`00`), Evidence Processing (`04`), external channels (`02`/`03`/`05`), and exact operational status of `modes.status`, `health.status`, `telemetry.status`, `message.online`, `message.offline`, `grievance.review`, `grievance.confirm`.
7. **Browser Web Speech API vs. Backend STT (Project Owner + Backend Team — before Phase 3.4):** Should browser `SpeechRecognition` remain as a clearly labeled optional live-preview assist while audio uploads to backend STT, or should transcription be strictly backend-driven only?

---

## Section 30 — Final Integrity Verification and Readiness Verdict

### Final Integrity Verification (`VERIFIED`)
- **Audit Phase Snapshot:** `E:/Projects/Cipher`, branch `main`, HEAD `8c6883daebfeb26e8143958e1df43ed9f89c1c0c`, clean working tree (0 staged, 0 modified, 0 untracked during Phase 3.0 investigation).
- **Requested Deliverable Export:** Upon explicit project-owner instruction (`"give everything in a .md file"`), this report was written to `docs/PHASE_3_0_AUDIT_REPORT.md` with zero modifications to any existing repository file.

### Phase 3.0 Completion Status
All Phase 3.0 architectural discovery, synthetic-data, simulated-behavior, state-ownership, security, multimodal, design-system, animation, accessibility, Figma, and cross-portal protection audit objectives are **COMPLETE** within the read-only boundary, with backend contracts and runtime/visual testing explicitly documented as `BLOCKED` / deferred.

### Final Readiness Verdict

## **READY WITH CONDITIONS**

Phase 3.1 (Clean Frontend Architecture) can begin safely and immediately **subject to the following conditions**:

1. **Strict Portal Protection Boundary:** Zero modifications to `src/landing/*`, `src/assets/landing/*`, `src/components/officer/*`, `src/services/cipherDataService.ts`, `src/data/seedGrievances.ts`, `src/types/cipher-intelligence.ts`, `src/index.css`, `CipherLogoMark`, `ArchitecturalLattice`, `LanguageCode`, and `LANGUAGES`.
2. **Routing Namespace Confirmation:** Confirm `#/portal/*` hash sub-routing to guarantee zero conflict with Landing Page `#chapter` anchors and Vercel deployment configuration.
3. **Honest Unavailable Defaults for Unconnected Backend:** Because **zero** live backend APIs or workflow contracts (`00`–`05`) exist in this repository, Phases 3.1–3.3 and local UI/capture foundations in 3.4–3.6 can proceed independently using the Honest Application State Model (`Unavailable`/`Unauthorized`), while **live end-to-end integration for Phases 3.4–3.10 remains blocked** until the Backend Team delivers the authoritative contracts listed in **Section 25**.
4. **Zero Synthetic Data Mandate:** Every pre-seeded draft, fake chat turn, fake invoice, fake `CIP-2026-00125` case, fake identity (`Aarav Kulkarni`), fake channel number, and client-side Reference ID generator identified in **Sections 8 & 9** must be eliminated in Phase 3.1 with zero silent fallbacks.
