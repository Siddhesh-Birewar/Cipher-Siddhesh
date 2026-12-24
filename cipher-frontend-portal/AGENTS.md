# CIPHER

CIPHER is an independently maintained, code-driven agentic grievance intelligence frontend.

## Project Identity & Frontend Independence

All frontend components must be maintained as ordinary React, TypeScript, CSS, SVG, or other independently executable frontend code.

Do not introduce:

- Figma runtime integrations
- Figma Make scaffolding
- Figma-specific build plugins
- Figma-hosted assets
- Figma prototype embeds
- Figma-specific asset imports
- External Figma design-file dependencies

## Development Server

A Vite development server is typically running on `$PORT` (default `8443`, configured in `vite.config.ts`) via `pnpm run dev`.

- Hot reload: Changes to source files are reflected immediately

## Project Structure

This is the canonical project structure. Start with task-relevant files below. Only follow imports or inspect other files when required, when a documented path is missing, or when the repository contradicts this guide.

- `src/main.tsx` - React entrypoint; imports `src/index.css` and mounts `src/App.tsx` into the `#root` element
- `src/App.tsx` - Primary application component and hash-route coordinator (Landing Page `#` and lazy-loaded Citizen Portal `#/portal/*`)
- `src/index.css` - Global CSS entrypoint, `@theme` design tokens, and Tailwind CSS v4 import
- `src/landing/` - Storytelling landing page chapters, navigation, footer, primitives, and lazy-loaded Three.js scenes (`src/landing/three/`)
- `src/citizen/` - Reconstructed Citizen Portal: unified conversational workspace, contextual surfaces (`voice`, `evidence`, `review`), Living Document panel, Case Workspace (`overview`, `journey`, `evidence`, `communication`, `resolution`), notifications, communication preferences, `.cipher-citizen`-scoped CSS (`src/citizen/styles/`), and authoritative-only service boundaries (`src/citizen/services/`)
- `src/components/` - Shared branding and architectural background (`src/components/BrandMark.tsx`, `src/components/ArchitecturalLattice.tsx`)
- `src/data/translations.ts` - Shared multilingual metadata (`LANGUAGES`) and UI strings (`UI_COPY`) for `en`, `hi`, and `mr`
- `src/types/cipher.ts` - Shared core frontend types (`LanguageCode`, `EvidenceCategory`, and related shared shapes)
- `index.html` - Vite HTML shell containing the `#root` element and loading `src/main.tsx`
- `package.json` - Project dependencies and the Vite dev, build, preview, typecheck, and formatting scripts
- `vite.config.ts` - Standalone Vite configuration with `@vitejs/plugin-react`, `@tailwindcss/vite`, and the `@` alias for `src`
- `.mise.toml` - Toolchain versions for Node.js and pnpm

## Technology Stack

Use the existing verified technology stack without introducing additional technologies unless justified:

- React 19 (`react`, `react-dom`)
- TypeScript 5.7
- Vite 8 (`vite`, `@vitejs/plugin-react`)
- Tailwind CSS v4 (`tailwindcss`, `@tailwindcss/vite`)
- Motion (`motion`)
- Three.js (`three`), React Three Fiber (`@react-three/fiber`), and Drei (`@react-three/drei`)
- Icons (`lucide-react`)
- Formatting (`oxfmt`)

## CIPHER Design Lock

The existing CIPHER design system is authoritative across all portals. Preserve:

- Existing colour tokens in `src/index.css` (`--color-ivory`, `--color-surface`, `--color-navy`, `--color-brass`, `--color-teal-deep`, `--color-amber-muted`, `--color-red-signal`, etc.) and `.cipher-citizen`-scoped Citizen Portal tokens in `src/citizen/styles/citizen-tokens.css`
- Existing typography (`Manrope`, `Inter`, `IBM Plex Mono`, `Noto Sans Devanagari`, `.devanagari-safe`)
- Architectural shield branding (`CipherLogoMark`, `CipherAssistantMark`, `CipherEmblemArrival`, `CipherEmblemWatermark`)
- Fingerprint identity and 3D sculptural motifs (Landing Page `src/landing/three/`)
- Jaali architectural patterns (`ArchitecturalLattice`, `jaali-subtle`, `JaaliAccentMotif`)
- Existing light-mode-first visual identity
- Existing spacing, borders, shadows, and component styling

Page layouts, animations, interactions, and visualisations may be improved, but the core design identity must remain unchanged.

## Development Boundaries

The current frontend transformation is exclusively a UI/UX implementation initiative. Backend services are being developed separately. Do not modify backend functionality, authentication, or core data-processing logic unless explicitly instructed.

## Styling

This project uses **Tailwind CSS v4** through the `@tailwindcss/vite` plugin configured in `vite.config.ts`. `src/index.css` imports Tailwind with `@import 'tailwindcss';`. Use Tailwind utility classes directly in JSX and put global CSS or Tailwind v4 theme customization in `src/index.css`. This project does not need a Tailwind config file or PostCSS config.

`src/main.tsx` imports `src/index.css`, so global font wiring belongs in `src/index.css`. Keep CSS `@import` statements first, then add any `@font-face` rules and font-family defaults there.

Tailwind emits utility classes in `@layer utilities`, and CSS outside any cascade layer overrides every layer regardless of specificity. Put global element styles, such as resets and defaults for `body`, headings, `button`, or `input`, inside `@layer base { ... }` so utility classes on those elements still apply. Tailwind's Preflight already applies `box-sizing: border-box`, removes default margins, and sets `font: inherit` on form controls, so do not repeat those rules.
