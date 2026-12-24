import React, { memo, useEffect, useState } from 'react';
import { motion, useReducedMotion } from 'motion/react';
import paperStoneGrainImg from '../assets/landing/paper-stone-grain.webp';

export type SiteArchitecturalMode = 'welcome' | 'active' | 'supporting';

/**
 * Exact 56px 45-degree repeating diagonal diamond lattice derived verbatim from
 * `src/components/ArchitecturalLattice.tsx` (`M-4 -4L60 60M60 -4L-4 60`).
 */
export const SITE_LATTICE_TILE = 56;
const LATTICE_MASK_SVG = `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='56' height='56' viewBox='0 0 56 56'%3E%3Cpath d='M-4 -4L60 60M60 -4L-4 60' stroke='%23000' stroke-width='1.15' fill='none' shape-rendering='geometricPrecision'/%3E%3C/svg%3E")`;

const LATTICE_MASK_STYLE: React.CSSProperties = {
  WebkitMaskImage: LATTICE_MASK_SVG,
  maskImage: LATTICE_MASK_SVG,
  WebkitMaskRepeat: 'repeat',
  maskRepeat: 'repeat',
  WebkitMaskSize: `${SITE_LATTICE_TILE}px ${SITE_LATTICE_TILE}px`,
  maskSize: `${SITE_LATTICE_TILE}px ${SITE_LATTICE_TILE}px`,
};

const LATTICE_OPACITY: Record<SiteArchitecturalMode, { default: number; docked: number }> = {
  welcome: { default: 0.34, docked: 0.25 },
  active: { default: 0.245, docked: 0.21 },
  supporting: { default: 0.215, docked: 0.2 },
};

const LATTICE_MASK_CLASS: Record<SiteArchitecturalMode, string> = {
  welcome: 'cipher-arch-lattice-mask-welcome',
  active: 'cipher-arch-lattice-mask-active',
  supporting: 'cipher-arch-lattice-mask-supporting',
};

const ARCH_EASE_OUT = [0.22, 1, 0.36, 1] as const;

export interface SiteArchitecturalCanvasProps {
  mode?: SiteArchitecturalMode;
  docked?: boolean;
  fixed?: boolean;
}

/**
 * Unified CIPHER site-wide architectural background (Layers 0–2):
 * - Layer 0a: Directional warm ivory-to-stone foundation (#FFFEF8 -> #F5F2E9 -> #EEE9DD -> #E6DFD0)
 * - Layer 0b: Tactile paper-stone grain texture
 * - Layer 1: 56px 45-degree antique-brass (#A88248) diamond lattice + 13.5s golden shimmer
 * - Layer 2: Warm peripheral stone depth enclosure
 *
 * Used identically across Landing Page, Citizen Portal (Auth + Workspace),
 * Admin Portal (Login + Dashboard), and Developer Observatory (Login + Dashboard).
 */
export const SiteArchitecturalCanvas: React.FC<SiteArchitecturalCanvasProps> = memo(
  ({ mode = 'welcome', docked = false, fixed = false }) => {
    const reduce = Boolean(useReducedMotion());
    const [hidden, setHidden] = useState<boolean>(() =>
      typeof document !== 'undefined' ? document.hidden : false
    );

    useEffect(() => {
      const onVisibility = () => setHidden(document.hidden);
      document.addEventListener('visibilitychange', onVisibility);
      return () => document.removeEventListener('visibilitychange', onVisibility);
    }, []);

    const latticeOpacity = docked
      ? LATTICE_OPACITY[mode].docked
      : LATTICE_OPACITY[mode].default;
    const depthOpacity = mode === 'welcome' ? 1 : mode === 'active' ? 0.72 : 0.65;

    return (
      <div
        aria-hidden="true"
        className={`cipher-arch-layer ${fixed ? 'fixed' : 'absolute'} inset-0 z-0 overflow-hidden`}
      >
        {/* Layer 0a — Calibrated tonal foundation (#FFFEF8 -> #F5F2E9 -> #EEE9DD -> #E6DFD0) */}
        <motion.div
          initial={false}
          animate={{ opacity: mode === 'welcome' ? 1 : 0 }}
          transition={{ duration: reduce ? 0 : 0.82, ease: ARCH_EASE_OUT }}
          className="cipher-arch-tone-welcome absolute inset-0"
        />
        <motion.div
          initial={false}
          animate={{ opacity: mode === 'active' ? 1 : 0 }}
          transition={{ duration: reduce ? 0 : 0.82, ease: ARCH_EASE_OUT }}
          className="cipher-arch-tone-active absolute inset-0"
        />
        <motion.div
          initial={false}
          animate={{ opacity: mode === 'supporting' ? 1 : 0 }}
          transition={{ duration: reduce ? 0 : 0.82, ease: ARCH_EASE_OUT }}
          className="cipher-arch-tone-supporting absolute inset-0"
        />

        {/* Layer 0b — Tactile warm paper-stone surface texture */}
        <img
          src={paperStoneGrainImg}
          alt=""
          className="absolute inset-0 h-full w-full object-cover opacity-[0.38] mix-blend-multiply"
        />

        {/* Layer 1 — 56px 45-degree antique-brass diamond lattice (single opacity owner) */}
        <div className={`absolute inset-0 ${LATTICE_MASK_CLASS[mode]}`}>
          <div className="absolute inset-0" style={LATTICE_MASK_STYLE}>
            <motion.div
              initial={false}
              animate={{ opacity: latticeOpacity }}
              transition={{ duration: reduce ? 0 : 0.58, ease: ARCH_EASE_OUT }}
              className="absolute inset-0 bg-[#A88248]"
            />

            {/* Subtle continuous left-to-right architectural gold shimmer */}
            {!reduce && (
              <div
                className="cipher-lattice-shimmer absolute inset-y-0 left-0"
                style={{
                  width: '44%',
                  minWidth: 320,
                  maxWidth: 760,
                  opacity: mode === 'welcome' ? 0.56 : 0.34,
                  animationDuration: '13.5s',
                  animationPlayState: hidden ? 'paused' : 'running',
                  background:
                    'linear-gradient(102deg, transparent 0%, rgba(179,139,82,0.34) 28%, rgba(218,176,102,0.96) 50%, rgba(179,139,82,0.34) 72%, transparent 100%)',
                }}
              />
            )}
          </div>
        </div>

        {/* Layer 2 — Warm peripheral stone enclosure */}
        <motion.div
          initial={false}
          animate={{ opacity: depthOpacity }}
          transition={{ duration: reduce ? 0 : 0.72, ease: ARCH_EASE_OUT }}
          className="cipher-arch-depth-perimeter absolute inset-0"
        />
      </div>
    );
  }
);

SiteArchitecturalCanvas.displayName = 'SiteArchitecturalCanvas';
