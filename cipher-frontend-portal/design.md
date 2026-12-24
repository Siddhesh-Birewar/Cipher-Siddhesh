# CIPHER — Design & Architecture Document

**Product:** CIPHER (*Criminal Intelligence, Processing, Handling & Evidence Response*)  
**Tagline:** *Justice begins with being heard.*  
**Scope:** Independently maintained React frontend covering the public storytelling landing page (`src/landing/`) and the reconstructed multilingual Citizen Portal (`src/citizen/`). *(Note: the earlier `#/officer` prototype console and synthetic `cipherDataService` layer were retired during the Phase 3 Citizen Portal reconstruction and are not part of the active codebase.)*

---

## 1. Product Philosophy & Core Invariants

CIPHER is designed for the Indian public-service ecosystem as a calm, restrained, high-trust **AI-assisted grievance intelligence and workflow platform**. The active Citizen Portal (`src/citizen/`) enforces these non-negotiable architectural invariants:

1. **Human Authority Over Consequential Decisions:** Backend processing, category suggestions, and officer screening remain separate from citizen drafting; the frontend never performs autonomous grievance rejection, closure, duplicate merging, FIR registration, or legal determination.
2. **Strict Information Provenance:** Citizen-provided statements (`citizen_provided`, `citizen_confirmed`), locally transcribed browser speech (`locally_transcribed`), and backend-confirmed records (`backend_confirmed`) are typed and visually separated; official grievance registration is distinct from local drafting and never implies a statutory FIR.
3. **Zero Synthetic Runtime Data:** When backend capabilities are disconnected, the Citizen Portal uses [createUnavailableLiveServices()](src/citizen/services/live/unavailableServices.ts) and surfaces honest capability-unavailable states via `OperationalStatePanel`—never fabricating reference IDs (`LOCAL-*` only for in-memory drafts), unread counts, timelines, or AI replies.
4. **Citizen Privacy & Access Boundaries:** Sensitive draft narratives, messages, audio blobs, and staged evidence files reside strictly in browser memory and are never written to `localStorage` or `sessionStorage`. Only UI language preference (`cipher_ui_language_v1`) persists in `localStorage`.
5. **Defensive Validation & Media Isolation:** All external/future backend payloads are validated through strict runtime guards (`transport.ts`, `caseValidation.ts`, `resolutionValidation.ts`, `notificationValidation.ts`, `preferenceValidation.ts`), origin/expiry-checked for media URLs, and never render un-sandboxed PDFs via `<object>` or `<iframe>`.

---

## 2. Visual Design System

The interface is **light-mode-first**, pairing institutional restraint with warm Indian sandstone/ivory tones and crisp typography. Root theme tokens live in [src/index.css](src/index.css), while Citizen Portal styles are strictly scoped under `.cipher-citizen` in [src/citizen/styles/](src/citizen/styles/citizen-tokens.css) (detailed further in [docs/CIPHER_CITIZEN_DESIGN_SYSTEM.md](docs/CIPHER_CITIZEN_DESIGN_SYSTEM.md) and [docs/CIPHER_CITIZEN_MOTION_SPECIFICATION.md](docs/CIPHER_CITIZEN_MOTION_SPECIFICATION.md)).

### 2.1 Core Color Tokens (`src/index.css`)

| Token | Hex | Usage |
| --- | --- | --- |
| `--color-ivory` | `#F8F7F3` | Primary page canvas |
| `--color-surface` | `#FFFFFF` | Cards, panels, workspace containers |
| `--color-navy` | `#17283E` | Primary headings, primary actions, active navigation |
| `--color-navy-hover` | `#1F3552` | Primary hover states (`#293D53` secondary navy) |
| `--color-slate-muted` | `#697586` | Secondary copy, timestamps, metadata labels |
| `--color-brass` | `#B38B52` | Subtle Indian architectural accents, focus highlights |
| `--color-brass-soft` | `#F6F1E7` | Advisory / architectural accent surface |
| `--color-stone-warm` | `#EAE6DE` | Neutral dividers, subtle tags |
| `--color-border-warm` | `#E8E4DC` | Hairline 1px borders across cards and cards/panels |
| `--color-teal-deep` | `#287B69` | Verified/confirmed states, success feedback (`#EDF6F4` tint) |
| `--color-amber-muted` | `#C58A25` | Review-needed, uncertain, warning states (`#FBF5EA` tint) |
| `--color-red-signal` | `#B94B47` | Emergency `112` callout, destructive actions, validation errors (`#FCF3F2` tint) |

### 2.2 Typography

- **Headings (`--font-heading`):** `Manrope` (with `Noto Sans Devanagari` fallback, `-0.015em` tracking)
- **Body (`--font-sans`):** `Inter` (with `Noto Sans Devanagari` fallback)
- **Multilingual Devanagari (`.devanagari-safe`):** `Noto Sans Devanagari` with `line-height: 1.72` (`1.65` in `.cipher-citizen`) and `letter-spacing: 0` for English (`en`), Hindi (`hi`), and Marathi (`mr`)
- **Identifiers & Timestamps (`--font-mono`):** `IBM Plex Mono` for reference IDs, evidence IDs, checksums, and timestamps

---

## 3. Technology Stack

Defined in [package.json](package.json) and [vite.config.ts](vite.config.ts):

- **UI Runtime:** React 19 + React DOM 19 + TypeScript 5.7
- **Styling:** Tailwind CSS v4 (`@tailwindcss/vite`)
- **Motion & 3D Storytelling:** `motion` + `three` / `@react-three/fiber` / `@react-three/drei` (3D used exclusively in `src/landing/three/`)
- **Icons:** `lucide-react`
- **Build & Formatting:** Vite 8 + `oxfmt`

---

## 4. Application Architecture & Routing

[src/App.tsx](src/App.tsx) coordinates two hash-routed experiences:

| Route Hash | Experience | Entry Point |
| --- | --- | --- |
| `#` (default) | Public Storytelling Landing Page | [src/landing/LandingPage.tsx](src/landing/LandingPage.tsx) |
| `#/portal` and `#/portal/*` | Citizen Portal (lazy-loaded) | [src/citizen/CitizenApp.tsx](src/citizen/CitizenApp.tsx) |

### 4.1 Landing Page (`src/landing/`)
- 8 narrative chapters (`HeroChapter`, `ProblemChapter`, `IntakeChapter`, `IntelligenceChapter`, `UnbrokenThreadChapter`, `GoldenPassageChapter`, `TrackingChapter`, `OutcomeChapter`) with lazy-loaded 3D scenes (`src/landing/three/`) and static WebP plates in `src/assets/landing/` (tracked via `.gitattributes` for reliable deployments).
- Navigation ([LandingNav.tsx](src/landing/LandingNav.tsx)) provides multilingual switching (`en`, `hi`, `mr`), smooth chapter scrolling, emergency `112` access on mobile, and Citizen Portal entry (`Report an Incident` → `#/portal/intake`).

### 4.2 Citizen Portal (`src/citizen/`)
Resolved via [src/citizen/routes.ts](src/citizen/routes.ts) inside `ConversationalShell`:

- **Unified Conversational Intake (`#/portal`, `#/portal/intake/*`):** `ConversationWorkspace` hosts `ConversationWelcome` and `ConversationViewport` around a single invariant `ConversationComposer` fiber, paired with `ContextualSurfaceHost` (`VoiceSurface`, `EvidenceSurface`, `ReviewSurface`, `RegistrationReceiptSurface`) and the adaptive `LivingDocumentPanel` (`BrassThreadOverlay` in docked desktop split mode).
- **Grievance Library (`#/portal/grievances`):** `GrievanceLibrary` renders authoritative citizen grievance lists when connected, alongside an isolated `Unregistered Local Draft (In Memory Only)` summary when active.
- **Living Case Workspace (`#/portal/grievances/:reference`):** Lazy-loaded `CaseWorkspacePage` / `CaseWorkspace` with 5 tabs (`Overview`, `Journey` via `GoldenJourney`, `Evidence` via `RegisteredEvidenceSection`, `Communication` via `CaseCommunicationSection` & `SupplementalResponseComposer`, and `Resolution` via `ResolutionDossier`, `ArchitecturalConclusion`, and `ResolutionActionHost`).
- **Updates (`#/portal/updates`, legacy `#/portal/notifications`):** Lazy-loaded `NotificationsPage` (`NotificationStream`, `NotificationDetailSurface`, `BrassSignal`, `NotificationContext`).
- **Help & Profile (`#/portal/help`, `#/portal/profile`):** Lazy-loaded `HelpPage` and `ProfilePage` (`CommunicationPreferences` & consent management).
- Clicking the CIPHER brand mark in the sidebar or mobile utility header returns to the landing page (`#`), guarded by `ConfirmDialog` when unsaved local draft changes exist.

---

## 5. Service Boundaries, Storage & Contracts

- **Service Factory:** [src/citizen/services/serviceFactory.ts](src/citizen/services/serviceFactory.ts) delegates to [createUnavailableLiveServices()](src/citizen/services/live/unavailableServices.ts). Capability flags in [src/citizen/config/runtimeConfig.ts](src/citizen/config/runtimeConfig.ts) (`LIVE_CAPABILITY_AVAILABILITY`) all report `{ available: false, state: 'unsupported' }`, and `UNVERIFIED_EXTERNAL_CHANNELS` keeps unverified phone/WhatsApp/Telegram/email destinations `null`.
- **Browser Storage Isolation:** [src/citizen/utils/legacyStorage.ts](src/citizen/utils/legacyStorage.ts) persists only UI language under `cipher_ui_language_v1` and offers explicit cleanup for legacy `cipher_portal_state_v1` without calling `localStorage.clear()`.
- **Backend Contract Specs:** Required API contracts and integration matrices are documented in [docs/CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md](docs/CIPHER_FRONTEND_BACKEND_CONTRACT_REQUIREMENTS.md) and `docs/PHASE_3_*_INTEGRATION_MATRIX.md`.

---

## 6. Current Scope & Non-Goals

This repository is an independently maintained frontend codebase. It intentionally does **not** include:
- Production backend APIs, relational databases, or cloud object storage
- Production authentication, OIDC, or server-enforced RBAC
- Live ML/LLM inference, speech-to-text, OCR, or OPA policy evaluation
- External agency, banking, or messaging integrations (CCTNS, ICJS, I4C, NCRP, CFCFRMS, CEIR, SMS/WhatsApp/Telegram/Email gateways)
