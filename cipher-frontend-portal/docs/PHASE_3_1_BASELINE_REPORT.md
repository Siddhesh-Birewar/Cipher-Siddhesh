# CIPHER — PHASE 3.1 BASELINE REPORT
## Pre-Implementation Safety Checkpoint & Runtime Baseline (Stage A)

**Date:** 2026-12-13  
**Original Branch:** `main`  
**Original Commit:** `8c6883daebfeb26e8143958e1df43ed9f89c1c0c` (`feat(landing): update storytelling chapters, navigation, and chapter data`)  
**Development Branch:** `feat/citizen-phase-3.1-architecture`  
**Initial Working Tree Status:** Clean relative to tracked files; untracked file `docs/PHASE_3_0_AUDIT_REPORT.md` (created by project-owner authorization after Phase 3.0)

---

## 1. Environment & Toolchain Inspection

- **Node.js:** `v26.13.0`
- **npm:** `11.19.1` (note: `pnpm` CLI is not on `PATH` in this Windows shell environment; `.mise.toml` specifies `node = "22"`, `pnpm = "10.34.3"`).
- **Package scripts (`package.json`):** `dev` (`vite`), `build` (`vite build`), `preview` (`vite preview`), `format` (`oxfmt`). No `typecheck`, `lint`, or `test` script exists at baseline.
- **Lockfiles:** Both `pnpm-lock.yaml` and `package-lock.json` present (untouched).
- **Dev server:** Existing Vite dev server process already running for this project on `http://localhost:8443/` (PID `52752` observed when starting `npm run dev`).

---

## 2. Static & Build Baseline Commands

| Check | Command | Exit Code | Key Output / Observations |
|---|---|---|---|
| TypeScript | `.\node_modules\.bin\tsc --noEmit` | `0` | Zero TypeScript errors at baseline. |
| Production Build | `npm run build` (`vite build`) | `0` | Built in `2.48s` (`3208` modules transformed). |
| Linter / Tests | N/A | N/A | No lint or unit/E2E test script configured in `package.json`. |

### Baseline Production Bundle Output (`npm run build`)
- `dist/index.html`: `0.71 kB` (gzip `0.43 kB`)
- `dist/assets/index-DzCwgF_j.css`: `82.70 kB` (gzip `14.81 kB`)
- `dist/assets/index-DO4n4466.js`: `813.13 kB` (gzip `222.35 kB`) — eager bundle containing Landing, Citizen Portal, Officer Console, and `SEED_GRIEVANCES`
- `dist/assets/CinematicCanvas-M34pT1E-.js`: `999.62 kB` (gzip `269.92 kB`) — lazy-loaded 3D landing canvas
- Pre-existing Vite warnings:
  1. `__dirname` in `vite.config.ts:11:25` (`configLoader: 'native'` deprecation notice)
  2. Chunk size > 500 kB warning on `index` and `CinematicCanvas` chunks.

---

## 3. Runtime & Visual Browser Baseline (`http://localhost:8443`)

Inspected read-only by the `browser` subagent (`visited_origins: http://localhost:8443`, `blocked_origins: none`, latest screenshot `final_step_49.png`) across `1440×900` (desktop) and `390×844` (mobile). Note: `1920×1080` and `768×1024` viewports were not executed during the Stage A baseline pass.

### 3.1 Landing Page (`http://localhost:8443/`)
- **Desktop `1440×900`:** Hero headline (`"Every voice. Every grievance. Understood."`), CTAs (`"Report an Incident"`, `"Explore the journey"`), SVG fallback emblem upgrading to 3D WebGL `<canvas>` (`canvasCount=1`), top nav (`Home`, `How It Works`, `Features`, `Our Mission`, `English`, `Officer (Demo)`, `Report an Incident`), and all 8 chapters (`Chapter 01`–`08`) + footer rendered with zero console errors.
- **Mobile `390×844`:** Zero horizontal overflow; hamburger menu and sticky bottom CTA bar (`Report an Incident` + `112`) rendered cleanly.
- **Pre-existing Landing observation:** Fixed right-side story chapter rail overlaps `"Who should I contact?"` in Chapter 02 and the `112` box in the footer at `1440×900` (protected landing behavior — do not modify).

### 3.2 Citizen Portal (`http://localhost:8443/#/portal`)
- **Synthetic baseline confirmed in runtime:**
  - `CIP-2026-00125` visible on Portal Home (`View CIP-2026-00125`) and My Grievances (`18 Apr 2026 • 10:42 AM IST`).
  - `CIP-DRAFT-842` visible in Stage 1 & Stage 2 workflow header (`5 / 7 structured`, `Theft — Proposed`, Pune Station bus stop chat).
  - `Aarav Kulkarni` (`+91 ••••• •4820`, `aarav.k@example.in`) visible in `AK Profile`.
- **Pre-existing layout defect (`1440×900`):** In Stage 2 AI Chat, the right-side `"Your Incident Report"` draft panel extends past the right edge of the `1440px` viewport (clipping its `Edit` / `Confirm` controls).
- **Mobile `390×844`:** Fits within viewport width with zero horizontal overflow; draft panel converts into a sticky bottom drawer.
- **Console errors:** None.

### 3.3 Officer Command Centre (`http://localhost:8443/#/officer`)
- **Desktop `1440×900`:** Renders `Command Overview` (`Total Grievances: 3`, `Pending Review: 3`, `Unassigned: 2`, `High Priority: 2`, `SLA At Risk: 2`, `Reported Loss: ₹30,500`, `Verified Recovery: ₹0`), `Grievance Queue` (3 synthetic cases `CIP-2026-SYN-001..003`), and `Intelligence` workspace (`CIP-2026-SYN-001` with `EV-SYN-101`, `EV-SYN-102`).
- **Pre-existing Officer UI notes:** Intelligence tablist scrolls horizontally (`Policy`, `Evidence`, `Report`), and Intelligence workspace uses `<h2>` without `<h1>`.
- **Console errors:** None.

### 3.4 Navigation & Refresh Behavior
- `Landing -> #/portal -> Back -> #/officer -> Back -> Landing` works via hash history (`popstate`).
- Direct reload on `#/portal` restores Citizen Portal Home; direct reload on `#/officer` restores `Command Overview`.
- **Pre-existing bug:** On initial/direct load of `#/portal` or `#/officer`, the browser subagent observed `document.title` remaining `"CIPHER — Justice begins with being heard."` initially before/instead of switching as expected in some navigation paths (tracked for post-refactor check).

---

## 4. Rollback Checkpoint Instructions

To roll back Phase 3.1 completely to the pre-implementation baseline:
1. Switch back to the original branch without destructive resets:
   ```powershell
   git checkout main
   ```
2. If you also want to remove the development branch after verification:
   ```powershell
   git branch -d feat/citizen-phase-3.1-architecture
   ```
3. Untracked Phase 3.1 documentation or `src/citizen/` files (if not committed) can be removed selectively by path if desired; never run `git reset --hard` or `git clean -fd`.
