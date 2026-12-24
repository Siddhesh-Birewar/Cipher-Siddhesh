# CIPHER Citizen Website — Complete Exploration, Experience Audit & Intake Discovery Report

**Target Application:** `http://127.0.0.1:8443/` (`D:\CIPHER - Frontend`, branch `Frontend` @ `34f4c66`)
**Exploration Date:** 2026-12-15
**Scope:** Read-only live browser exploration + codebase correlation (zero code, config, or data modifications; zero real grievance submissions).
**Screenshots Directory:** [`docs/exploration/screenshots/`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/) (35 viewport-labeled PNGs)

---

## 1. Executive Overview

The CIPHER Citizen Website is a **React 19 + TypeScript + Vite 8 + Tailwind CSS v4** single-page application using **Motion (`motion/react`)**, **Three.js / React Three Fiber (`@react-three/fiber`, `@react-three/drei`)**, and **Lucide (`lucide-react`)** icons.

It consists of two distinct halves routed via hash URLs in [`src/App.tsx`](file:///D:/CIPHER%20-%20Frontend/src/App.tsx):
1. **Public Narrative Landing Page (`/`)** — An 8-chapter editorial scroll journey (`Home`, `How It Works`, `Features`, `Our Mission`) introducing CIPHER's citizen-first grievance philosophy in English, Hindi (`हिन्दी`), and Marathi (`मराठी`).
2. **Citizen Portal (`#/portal/*`)** — A lazy-loaded conversational intake, local drafting, evidence-staging, living-document, and case-tracking workspace (`src/citizen/`).

### Key Architectural Discovery
By inspecting [`src/citizen/config/runtimeConfig.ts`](file:///D:/CIPHER%20-%20Frontend/src/citizen/config/runtimeConfig.ts), [`src/citizen/services/serviceFactory.ts`](file:///D:/CIPHER%20-%20Agentic%20AI/..) ([`serviceFactory.ts`](file:///D:/CIPHER%20-%20Frontend/src/citizen/services/serviceFactory.ts)), and [`src/citizen/services/live/unavailableServices.ts`](file:///D:/CIPHER%20-%20Frontend/src/citizen/services/live/unavailableServices.ts), **100% of backend capabilities in `LIVE_CAPABILITY_AVAILABILITY` are currently wired to `createUnavailableLiveServices()`** (`available: false, state: 'unsupported'`). The frontend performs **zero live HTTP requests** to FastAPI or n8n; local drafting, local file staging, and local language persistence operate strictly in browser memory/`localStorage`.

---

## 2. Complete Route, Page & Section Inventory

| Route / Anchor | Component / Source File | Purpose | Verification Status |
|---|---|---|---|
| `/` | [`LandingPage.tsx`](file:///D:/CIPHER%20-%20Frontend/src/landing/LandingPage.tsx) | Public 8-chapter editorial landing page | **Working and verified** |
| `/#home` (Ch. 01) | [`HeroChapter.tsx`](file:///D:/CIPHER%20-%20Frontend/src/landing/chapters/HeroChapter.tsx) | Hero, fingerprint emblem, primary CTAs | **Working and verified** |
| `/#problem` (Ch. 02) | [`ProblemChapter.tsx`](file:///D:/CIPHER%20-%20Frontend/src/landing/chapters/ProblemChapter.tsx), [`SilenceStage.tsx`](file:///D:/CIPHER%20-%20Frontend/src/landing/chapters/SilenceStage.tsx) | "How It Works" entry ("The Weight of Silence") | **Working and verified** |
| Ch. 03 (`Beyond Words`) | [`BeyondWordsStage.tsx`](file:///D:/CIPHER%20-%20Frontend/src/landing/chapters/BeyondWordsStage.tsx) | Multilingual expression showcase (`en`/`hi`/`mr`) | **Working and verified** |
| `/#intelligence` (Ch. 04) | [`IntelligenceChapter.tsx`](file:///D:/CIPHER%20-%20Frontend/src/landing/chapters/IntelligenceChapter.tsx), [`OpticalClarityStage.tsx`](file:///D:/CIPHER%20-%20Frontend/src/landing/chapters/OpticalClarityStage.tsx) | "Features" entry ("The Moment of Clarity") | **Working and verified** |
| Ch. 05 (`Unbroken Thread`) | [`UnbrokenThreadChapter.tsx`](file:///D:/CIPHER%20-%20Frontend/src/landing/chapters/UnbrokenThreadChapter.tsx) | Evidence preservation narrative | **Working and verified** |
| Ch. 06 (`Golden Passage`) | [`GoldenPassageChapter.tsx`](file:///D:/CIPHER%20-%20Frontend/src/landing/chapters/GoldenPassageChapter.tsx) | Authority routing narrative | **Working and verified** |
| Ch. 07 (`Tracking`) | [`TrackingChapter.tsx`](file:///D:/CIPHER%20-%20Frontend/src/landing/chapters/TrackingChapter.tsx) | Status transparency + "Open Citizen Portal" | **Working and verified** |
| `/#mission` (Ch. 08) | [`OutcomeChapter.tsx`](file:///D:/CIPHER%20-%20Frontend/src/landing/chapters/OutcomeChapter.tsx) | "Our Mission" ("Built Around You") + 112 link | **Working and verified** |
| Footer | [`LandingFooter.tsx`](file:///D:/CIPHER%20-%20Frontend/src/landing/LandingFooter.tsx) | Navigation, Trust links, 112 & helpline | **Present but partially functional** (Awareness/Accessibility/Privacy all map to `#/portal/help`; Ch. 08 badge overlap) |
| `#/portal`, `#/portal/intake`, `#/portal/intake/chat` | [`CitizenApp.tsx`](file:///D:/CIPHER%20-%20Frontend/src/citizen/CitizenApp.tsx), [`ConversationWorkspace.tsx`](file:///D:/CIPHER%20-%20Frontend/src/citizen/conversation/ConversationWorkspace.tsx) | Unified conversational grievance intake | **Present but partially functional** (local drafting works; AI/backend unavailable) |
| `#/portal/intake/voice` | [`routes.ts`](file:///D:/CIPHER%20-%20Frontend/src/citizen/routes.ts) | Opens conversation with `voice` surface intent | **Present but broken** (headless voice capture stalled/timed out) |
| `#/portal/intake/evidence` | [`routes.ts`](file:///D:/CIPHER%20-%20Frontend/src/citizen/routes.ts) | Opens conversation with `evidence` surface intent | **Working and verified** (local staging only) |
| `#/portal/intake/review` | [`routes.ts`](file:///D:/CIPHER%20-%20Frontend/src/citizen/routes.ts) | Opens conversation with `review` surface intent | **Present but partially functional** (submission disabled) |
| `#/portal/grievances` | [`GrievancesPage.tsx`](file:///D:/CIPHER%20-%20Frontend/src/citizen/pages/GrievancesPage.tsx) | Grievance Library | **Visually present but backend behavior unverified** (`unavailableServices`) |
| `#/portal/grievances/:ref` | [`CaseWorkspacePage.tsx`](file:///D:/CIPHER%20-%20Frontend/src/citizen/pages/CaseWorkspacePage.tsx) | Living case workspace, resolution, appeals | **Inaccessible during exploration** (no live grievances; backend unavailable) |
| `#/portal/updates` (or `/notifications`) | [`NotificationsPage.tsx`](file:///D:/CIPHER%20-%20Frontend/src/citizen/pages/NotificationsPage.tsx) | Notification feed | **Visually present but backend behavior unverified** (`unavailableServices`) |
| `#/portal/help` | [`HelpPage.tsx`](file:///D:/CIPHER%20-%20Frontend/src/citizen/pages/HelpPage.tsx) | 112 emergency card + 4 expandable FAQs | **Working and verified** |
| `#/portal/profile` | [`ProfilePage.tsx`](file:///D:/CIPHER%20-%20Frontend/src/citizen/pages/ProfilePage.tsx) | Account, local language pref, channel toggles | **Present but partially functional** (auth/channels unavailable; local lang works) |
| `#/portal/login` (unknown portal route) | [`NotFoundPage.tsx`](file:///D:/CIPHER%20-%20Frontend/src/citizen/pages/NotFoundPage.tsx) | Citizen Portal 404 with "Return to workspace" | **Working and verified** |
| `/nonexistent-audit`, `#/login` | [`App.tsx`](file:///D:/CIPHER%20-%20Frontend/src/App.tsx) | Falls back to Landing Page (`HTTP 200`) | **Present but partially functional** (no root 404 page) |

---

## 3. Landing Page & Story Chapters Audit

### 3.1 Homepage & Header (`1440×900`)
- **Header (`LandingNav.tsx`):** Fixed top bar (`h-[76px]` un-scrolled, `h-16` compact on scroll) with:
  - Left: **CIPHER** logo mark (`CipherLogoMark`) + wordmark (`aria-label="CIPHER — back to top"`).
  - Center: `Home`, `How It Works`, `Features`, `Our Mission` with animated brass underline (`#B38B52`).
  - Right: `Language: English` dropdown button + `Report an Incident` primary CTA.
- **Hero (`HeroChapter.tsx`):**
  - Eyebrow: `INTELLIGENCE WITH PURPOSE` (`MonoTag` brass).
  - `<h1>`: `Every voice. Every grievance. Understood.`
  - Subtitle: `Intelligent grievance assistance, designed around people.`
  - CTAs: **Report an Incident** (`#/portal/intake`) and **Explore the journey** (smooth-scrolls into Chapter 02).
  - Visuals: Fingerprint emblem on the right (`CinematicFingerprint` / SVG fallback) with caption `HEARD · UNDERSTOOD · GUIDED`, subtle diagonal grid texture, `Scroll the journey` bottom cue, and right-side chapter dots (`01`–`08`).
- **Screenshot:** [`01_home_hero_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/01_home_hero_1440x900.png)

### 3.2 How It Works (`problem` + `intake` chapters)
- **Chapter 02 · The Weight of Silence:** Heading `"Where do I begin?"` with floating citizen doubts (`UNCERTAINTY`, `HEARD?`, `Will anyone listen?`, `How do I explain what happened?`, `Who should I contact?`, `What happens next?`, `Will I be understood?`). Screenshot: [`02_how_it_works_ch02_silence_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/02_how_it_works_ch02_silence_1440x900.png)
- **Chapter 03 · Beyond Words:** Heading `"Understanding begins with listening."` with multilingual voice samples (`My voice matters.` / `मेरी आवाज़ मायने रखती है।` / `माझा आवाज महत्त्वाचा आहे.`). Screenshot: [`03_story_ch03_beyond_words_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/03_story_ch03_beyond_words_1440x900.png)

### 3.3 Features (`intelligence`, `evidence`, `routing`, `tracking` chapters)
- **Chapter 04 · The Moment of Clarity:** Heading `"Complexity."` — *"Every detail matters, yet context often arrives entangled. Intelligence in service of understanding. Human judgement remains essential."* ([`04_features_ch04_clarity_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/04_features_ch04_clarity_1440x900.png))
- **Chapter 05 · The Unbroken Thread:** Heading `"Every detail has meaning."` — *"A photograph. A statement. A moment remembered. Preserved with purpose."* ([`05_story_ch05_unbroken_thread_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/05_story_ch05_unbroken_thread_1440x900.png))
- **Chapter 06 · The Golden Passage:** Heading `"A clearer path forward."` — *"From being heard to reaching the appropriate authority."* ([`06_story_ch06_golden_passage_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/06_story_ch06_golden_passage_1440x900.png))
- **Chapter 07 · Never Left in the Dark:** Heading `"Know where your journey stands."` + **Open Citizen Portal** button. ([`07_story_ch07_tracking_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/07_story_ch07_tracking_1440x900.png))
- *Capability correlation:* These chapters describe **intended** AI intake, evidence preservation, routing, and live tracking capabilities; in this frontend build, all backend hooks return `unavailable`.

### 3.4 Our Mission & Footer
- **Chapter 08 · Built Around You:** Heading `"Technology. With a human purpose."` — *"Behind every grievance is a person. Your voice. Your evidence. Your right to be heard."* with **Report an incident**, **Citizen portal**, and `tel:112` emergency card. ([`08_our_mission_ch08_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/08_our_mission_ch08_1440x900.png))
- **Footer (`LandingFooter.tsx`):**
  - `CIPHER` column: `About CIPHER`, `How It Works`, `Awareness` (`#/portal/help`).
  - `Trust` column: `Accessibility`, `Privacy and Security`, `Help` — **all three route to `#/portal/help`**; dedicated Accessibility Statement and Privacy Policy pages are **missing**.
  - **Visual defect:** At `1440×900`, the floating `08 · Built around you` chapter pill overlaps the footer's `For immediate danger in India, contact 112.` card ([`09_footer_and_ch08_overlap_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/09_footer_and_ch08_overlap_1440x900.png)).

---

## 4. Language Selector Audit

- **Supported Options (`src/types/cipher.ts`, `src/data/translations.ts`):** `English` (`en`), `हिन्दी` (`hi`), `मराठी` (`mr`). ([`10_language_selector_open_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/10_language_selector_open_1440x900.png))
- **Coverage & Persistence:**
  - Switching to **हिन्दी** translates both the Landing Page ([`11_home_hindi_translated_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/11_home_hindi_translated_1440x900.png)) and Citizen Portal pages (`#/portal/help`, sidebar, notices — [`12_portal_help_hindi_persisted_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/12_portal_help_hindi_persisted_1440x900.png)).
  - Switching to **मराठी** translates the Landing Page (`प्रत्येक आवाज. प्रत्येक तक्रार. समजून घेतली जाते.` — [`13_home_marathi_translated_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/13_home_marathi_translated_1440x900.png)) and Citizen Portal.
  - **Persistence:** Stored via `writeLanguagePreference()` (`localStorage`); **verified persisting across route changes and full browser reloads**.
  - **Untranslated footer note:** `LandingFooter.tsx` contains static English copy (`About CIPHER`, `Privacy and Security`, `For immediate danger in India, contact 112.`).

---

## 5. Citizen Intake Experience & Journey Map

### 5.1 Entry & Conversational Workspace (`#/portal/intake`)
- **Entry Screen:** Unified conversational welcome (`A SPACE TO BE HEARD` / `Every voice matters.` / `Tell us what happened, in your own words.`), single freeform `<textarea>` (`#citizen-unified-composer`), `+` attachment/voice menu, mic button, send button (`Add statement to local draft`), and status badge `Local drafting available · Submission unavailable` ([`14_intake_entry_screen_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/14_intake_entry_screen_1440x900.png)).
- **Guided vs. Freeform Modes:** **Missing** in the Portal UI (only freeform conversational entry is presented; no explicit Guided Questionnaire vs. Explain My Grievance selector exists).
- **Empty/Whitespace Validation:** Send button remains `disabled=true` when empty or whitespace-only.
- **Submission Behavior:** Sending a fictional statement creates an in-tab local draft (`Draft kept in memory in this tab`), renders the citizen message bubble, and displays an honest unavailability banner: `Online intake assistance is unavailable` with a `Review local draft` CTA ([`18_intake_conversation_workspace_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/18_intake_conversation_workspace_1440x900.png)).

### 5.2 Voice & Document Upload (`Evidence Studio`)
- **`+` Menu (`AttachmentMenu.tsx`):** Offers `Add documents` (`PDF, Word, video, audio, or text up to 50 MiB`), `Add photographs` (`JPG, PNG, WEBP, or GIF`), and `Record your voice`.
  - **Defect:** Pressing `Escape` did not dismiss the `+` popover during testing, and clicking `Record your voice` / mic button stalled/timed out in headless Chromium (awaiting browser audio/mic permissions; `LIVE_CAPABILITY_AVAILABILITY.voiceTranscription.available === false`).
- **Document Upload Modal (`Evidence Studio`):**
  - Rejects SVG/executables with an inline error banner: `"invalid.svg" (SVG) is not permitted...` ([`16_evidence_svg_rejected_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/16_evidence_svg_rejected_1440x900.png)).
  - Accepts `text/plain` (`fictional-note.txt`, 53 B) into **in-memory local staging** (`Local Only`), exposing `Calculate local SHA-256`, `Edit note`, `Replace file`, and `Remove file` ([`17_evidence_txt_staged_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/17_evidence_txt_staged_1440x900.png)). No backend upload or OCR occurs.

### 5.3 Living Document, Review & Confirmation
- **Living Document (`Document`):** Opens 4-section workspace (`01 — GRIEVANCE NARRATIVE`, `02 — ORIGINAL STATEMENTS`, `03 — SUPPORTING EVIDENCE`, `04 — REVIEW REQUIREMENTS`) with `Export draft (.txt)` ([`19_living_document_panel_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/19_living_document_panel_1440x900.png)).
  - **Critical Defect:** Clicking `Edit` in Section `01 — GRIEVANCE NARRATIVE` opened the edit textarea and then **froze the tab renderer** (subsequent clicks and `Escape` timed out after 30s).
- **Review Local Report (`Review draft`):** Displays `Local Draft ID: LOCAL-DRAFT-07ABAF19`, 6 review sections, optional notification channel checkboxes (`SMS`, `WhatsApp`, `Email` — toggling `Email` shows *"Channel delivery remains unverified until backend contact verification is connected."* without contact inputs), `Export Local Draft (.txt)`, `Discard Draft` (with confirmation `alertdialog`), and disabled `Submission Unavailable (No Backend)` ([`20_review_draft_top_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/20_review_draft_top_1440x900.png), [`21_review_draft_confirmation_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/21_review_draft_confirmation_1440x900.png), [`22_review_draft_email_channel_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/22_review_draft_email_channel_1440x900.png), [`23_discard_draft_confirm_dialog_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/23_discard_draft_confirm_dialog_1440x900.png)).

### 5.4 Citizen Journey Map
```
Homepage (/) ─[Report an Incident]─▶ Intake Entry (#/portal/intake)
                                         │
       ┌─────────────────────────────────┼─────────────────────────────────┐
       ▼                                 ▼                                 ▼
 Freeform Text                   Evidence Studio (+)               Voice Capture (Mic)
 [Local Draft Only]              [Local Memory + SHA-256]          [Stalled / Backend Off]
       │                                 │
       └────────────────┬────────────────┘
                        ▼
        Conversation Workspace (In-Tab Memory)
        ├─▶ Online AI Assistance: UNAVAILABLE (unavailableServices.ts)
        ├─▶ Living Document: 4 Sections (Edit button caused renderer hang)
        └─▶ Review Local Report (6 Sections + Explicit Confirmation Checkbox)
                │
                ├─▶ Export Local Draft (.txt) / Discard Draft [Working]
                └─▶ Official Registration: DISABLED (Submission Unavailable - No Backend)
```

---

## 6. Design System, Responsive, Accessibility & Runtime Audit

- **Design Tokens (`src/citizen/styles/citizen-tokens.css`):**
  - Canvas `#F8F7F3`, Surface `#FDFCF9` / `#FFFFFF`, Sidebar `#EDE9E0`, Stone `#EAE6DE`.
  - Primary Ink / Institutional Navy `#17283E`, Secondary `#536170`, Muted `#5C6778`.
  - Brand Brass `#B38B52` (AA text `#7D5D2E`), Semantic states: Success `#1E6354`, Warning `#7D5212`, Error `#9E3633`.
  - Typography: `Manrope` (display), `Inter` (body), `IBM Plex Mono` (eyebrows/metadata), `Noto Sans Devanagari` fallback.
- **Responsive (`768×1024` Tablet & `390×844` Mobile):**
  - Zero horizontal overflow (`body` ~`752.8px` on tablet, `375.2px`–`390.4px` on mobile).
  - Header and Portal sidebar collapse cleanly into hamburger drawers; Mobile Landing adds a sticky bottom bar (`Report an Incident ->` + `112`).
  - Screenshots: [`28_tablet_home_hero_768x1024.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/28_tablet_home_hero_768x1024.png), [`29_tablet_portal_intake_768x1024.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/29_tablet_portal_intake_768x1024.png), [`30_mobile_home_hero_390x844.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/30_mobile_home_hero_390x844.png), [`32_mobile_portal_intake_390x844.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/32_mobile_portal_intake_390x844.png), [`33_mobile_portal_menu_390x844.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/33_mobile_portal_menu_390x844.png).
- **Accessibility & Runtime:**
  - Semantic `<header>`, `<nav>`, `<main>`, `<aside>`, `<footer>`, `aria-expanded` toggles, and visible keyboard `Tab` focus rings ([`34_a11y_home_keyboard_focus_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/34_a11y_home_keyboard_focus_1440x900.png), [`35_a11y_portal_keyboard_focus_1440x900.png`](file:///D:/CIPHER%20-%20Agentic%20AI/docs/exploration/screenshots/35_a11y_portal_keyboard_focus_1440x900.png)).
  - **0 failed HTTP requests** (`4xx`/`5xx`) out of 50 captured requests; **0 console errors** during normal navigation.

---

## 7. Summary Classification of Findings

- **Working and verified:** 8-chapter Landing Page, `en`/`hi`/`mr` switching & persistence, hash routing (`#/portal/*`, `#/portal/help` FAQs, Portal 404), local in-tab draft creation, `Evidence Studio` file-type validation (`SVG` rejected, `.txt` staged), `Review local report` UI & `Discard Draft` dialog, responsive layouts (`1440×900`, `768×1024`, `390×844`), keyboard focus outlines, 0 network errors.
- **Present but partially functional:** Citizen Intake (local-only, no backend AI), Profile page (local language only, auth/channels disabled), Footer `Trust` links (all go to `#/portal/help`), Chapter 08 floating badge overlaps footer `112` card on desktop, `LandingFooter` strings remain English when `hi`/`mr` selected.
- **Present but broken:** Living Document `01 — GRIEVANCE NARRATIVE` `Edit` button froze the renderer tab; `+` attachment menu did not dismiss on `Escape`; Voice recording action stalled/timed out in headless browser.
- **Visually present but backend behavior unverified:** `#/portal/grievances`, `#/portal/updates`, `#/portal/profile` account details, official submission/registration, and external channel toggles (`SMS`, `Email`, `Telegram`, `WhatsApp` — all wired to `unavailableServices.ts`).
- **Missing:** Dedicated Accessibility & Privacy Policy pages, Guided vs. Freeform mode selector in Web Portal intake, root 404 page for unknown non-portal paths, and live connection to CIPHER's n8n/Supabase backend (`01 - CIPHER Application API` / `00 - CIPHER Core Grievance Processor`).
- **Inaccessible during exploration:** `#/portal/grievances/:referenceId` (Case Workspace, Resolution Dossier, Appeals) because live grievances cannot be loaded or created without backend connectivity.
