# CIPHER

CIPHER is an independently maintained, code-driven agentic grievance intelligence frontend built with React, TypeScript, Vite, Tailwind CSS v4, Motion, and Three.js / React Three Fiber.

## Tech Stack

- **Framework:** React 19 (`react`, `react-dom`)
- **Language:** TypeScript 5.7
- **Build Tool:** Vite 8 (`vite`, `@vitejs/plugin-react`)
- **Styling:** Tailwind CSS v4 (`tailwindcss`, `@tailwindcss/vite`)
- **Animation:** Motion (`motion`)
- **3D Graphics:** Three.js (`three`), React Three Fiber (`@react-three/fiber`), Drei (`@react-three/drei`)
- **Icons:** Lucide React (`lucide-react`)
- **Formatter:** Oxfmt (`oxfmt`)

## Prerequisites

- **Node.js** `22` (see `.mise.toml`)
- **pnpm** `10.34.3` (or `npm` as fallback if `pnpm` is unavailable)

## Installation

```bash
pnpm install
```

*(If `pnpm` is not installed globally, you can enable it via `corepack enable` or use `npm install`.)*

## Environment Configuration

Copy `.env.example` to `.env.local` if you need local overrides (never commit `.env` or `.env.local`):

```bash
cp .env.example .env.local
```

Available variables:

| Variable | Default | Description |
| --- | --- | --- |
| `PORT` | `8443` | Port used by `vite` dev and preview servers (`vite.config.ts`). |
| `VERCEL_OIDC_TOKEN` | *(empty)* | Optional local OIDC token populated by Vercel CLI when linked. |

## Available Commands

| Command | Description |
| --- | --- |
| `pnpm run dev` | Start the Vite development server on `$PORT` (default `8443`). |
| `pnpm run build` | Build the production bundle into `dist/`. |
| `pnpm run preview` | Preview the production build locally on `$PORT` (default `8443`). |
| `pnpm run typecheck` | Run TypeScript type-checking (`tsc --noEmit`). |
| `pnpm run format` | Format source files with `oxfmt`. |

## Project Structure

- `src/main.tsx` — React entrypoint; imports `src/index.css` and mounts `src/App.tsx`
- `src/App.tsx` — Primary application component and route coordinator (Landing Page and Citizen Portal)
- `src/landing/` — Storytelling landing page chapters, navigation, footer, and lazy-loaded Three.js scenes (`src/landing/three/`)
- `src/citizen/` — Citizen Portal conversational workspace, contextual surfaces, pages, domain validation, and service contracts
- `src/components/` — Shared UI components and branding (`BrandMark.tsx`, `ArchitecturalLattice.tsx`)
- `src/index.css` — Global CSS entrypoint, `@theme` design tokens, and Tailwind CSS v4 import
- `vite.config.ts` — Vite configuration (`@` alias to `src/`, default port `8443`)
