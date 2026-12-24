import React, { useEffect, useRef, useState } from 'react';
import { useReducedMotion } from 'motion/react';

export type LatticeVariant = 'landing' | 'portal';

interface ArchitecturalLatticeProps {
  variant: LatticeVariant;
  embedded?: boolean;
  className?: string;
}

const LATTICE_TILE_SIZE = 56;
const LATTICE_MASK_SVG = `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='56' height='56' viewBox='0 0 56 56'%3E%3Cpath d='M-4 -4L60 60M60 -4L-4 60' stroke='%23000' stroke-width='1.05' fill='none' shape-rendering='geometricPrecision'/%3E%3C/svg%3E")`;

const VARIANT_CONFIG: Record<
  LatticeVariant,
  {
    baseOpacity: number;
    shimmerOpacity: number;
    shimmerDuration: string;
    spotSize: number;
    spotOpacity: number;
    ambientOpacity: number;
  }
> = {
  landing: {
    baseOpacity: 0.13,
    shimmerOpacity: 0.42,
    shimmerDuration: '12s',
    spotSize: 480,
    spotOpacity: 0.48,
    ambientOpacity: 0.032,
  },
  portal: {
    baseOpacity: 0.18,
    shimmerOpacity: 0.42,
    shimmerDuration: '13.5s',
    spotSize: 440,
    spotOpacity: 0.48,
    ambientOpacity: 0.03,
  },
};

const MASK_STYLE: React.CSSProperties = {
  WebkitMaskImage: LATTICE_MASK_SVG,
  maskImage: LATTICE_MASK_SVG,
  WebkitMaskRepeat: 'repeat',
  maskRepeat: 'repeat',
  WebkitMaskSize: `${LATTICE_TILE_SIZE}px ${LATTICE_TILE_SIZE}px`,
  maskSize: `${LATTICE_TILE_SIZE}px ${LATTICE_TILE_SIZE}px`,
};

/**
 * Shared living architectural diamond lattice background across all CIPHER routes.
 * Renders a GPU-composited continuous golden shimmer and cursor-responsive illumination
 * directly onto thin intersecting 45-degree lattice geometry.
 */
export const ArchitecturalLattice: React.FC<ArchitecturalLatticeProps> = ({
  variant,
  embedded = false,
  className = '',
}) => {
  const cfg = VARIANT_CONFIG[variant];
  const reduce = Boolean(useReducedMotion());

  const [coarse, setCoarse] = useState<boolean>(() =>
    typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(pointer: coarse)').matches
      : false
  );
  const [hidden, setHidden] = useState<boolean>(() =>
    typeof document !== 'undefined' ? document.hidden : false
  );

  const spotlightRef = useRef<HTMLDivElement>(null);
  const ambientRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return;
    const mq = window.matchMedia('(pointer: coarse)');
    const onChange = () => setCoarse(mq.matches);
    onChange();
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);

  useEffect(() => {
    const onVisibility = () => setHidden(document.hidden);
    document.addEventListener('visibilitychange', onVisibility);
    return () => document.removeEventListener('visibilitychange', onVisibility);
  }, []);

  const interactive = !reduce && !coarse;

  useEffect(() => {
    if (!interactive) return;

    const halfSpot = cfg.spotSize / 2;
    const state = {
      targetX: 0,
      targetY: 0,
      curX: 0,
      curY: 0,
      rafId: 0,
      initialized: false,
      active: false,
    };

    const applyTransform = (x: number, y: number) => {
      const tx = `translate3d(${(x - halfSpot).toFixed(2)}px, ${(y - halfSpot).toFixed(2)}px, 0)`;
      if (spotlightRef.current) spotlightRef.current.style.transform = tx;
      if (ambientRef.current) ambientRef.current.style.transform = tx;
    };

    const setVisibility = (visible: boolean) => {
      if (state.active === visible) return;
      state.active = visible;
      if (spotlightRef.current) {
        spotlightRef.current.style.opacity = visible ? String(cfg.spotOpacity) : '0';
      }
      if (ambientRef.current) {
        ambientRef.current.style.opacity = visible ? String(cfg.ambientOpacity) : '0';
      }
    };

    const tick = () => {
      state.rafId = 0;
      if (document.hidden) return;
      const dx = state.targetX - state.curX;
      const dy = state.targetY - state.curY;
      if (Math.abs(dx) < 0.2 && Math.abs(dy) < 0.2) {
        state.curX = state.targetX;
        state.curY = state.targetY;
        applyTransform(state.curX, state.curY);
        return;
      }
      state.curX += dx * 0.16;
      state.curY += dy * 0.16;
      applyTransform(state.curX, state.curY);
      state.rafId = requestAnimationFrame(tick);
    };

    const onPointerMove = (e: PointerEvent) => {
      if (e.pointerType === 'touch' || document.hidden) return;
      state.targetX = e.clientX;
      state.targetY = e.clientY;

      if (!state.initialized) {
        state.initialized = true;
        state.curX = e.clientX;
        state.curY = e.clientY;
        applyTransform(state.curX, state.curY);
      }

      setVisibility(true);
      if (!state.rafId) {
        state.rafId = requestAnimationFrame(tick);
      }
    };

    const hideGlow = () => {
      setVisibility(false);
      if (state.rafId) {
        cancelAnimationFrame(state.rafId);
        state.rafId = 0;
      }
    };

    const onVisibilityChange = () => {
      if (document.hidden && state.rafId) {
        cancelAnimationFrame(state.rafId);
        state.rafId = 0;
      }
    };

    window.addEventListener('pointermove', onPointerMove, { passive: true });
    document.documentElement.addEventListener('mouseleave', hideGlow);
    window.addEventListener('blur', hideGlow);
    document.addEventListener('visibilitychange', onVisibilityChange);

    return () => {
      window.removeEventListener('pointermove', onPointerMove);
      document.documentElement.removeEventListener('mouseleave', hideGlow);
      window.removeEventListener('blur', hideGlow);
      document.removeEventListener('visibilitychange', onVisibilityChange);
      if (state.rafId) cancelAnimationFrame(state.rafId);
    };
  }, [interactive, cfg.spotSize, cfg.spotOpacity, cfg.ambientOpacity]);

  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none select-none overflow-hidden ${
        embedded ? 'absolute inset-0' : 'fixed inset-0 z-0'
      } ${className}`}
    >
      {/* Ultra-faint unmasked ivory warmth around active cursor */}
      {interactive && (
        <div
          ref={ambientRef}
          className="absolute left-0 top-0 rounded-full will-change-transform"
          style={{
            width: cfg.spotSize,
            height: cfg.spotSize,
            opacity: 0,
            transition: 'opacity 420ms ease',
            background:
              'radial-gradient(circle, rgba(216,189,145,1) 0%, transparent 68%)',
          }}
        />
      )}

      {/* Masked repeating architectural diamond lattice */}
      <div className="absolute inset-0" style={MASK_STYLE}>
        {/* Layer 1: Static base antique-brass diamond lattice */}
        <div
          className="absolute inset-0 bg-[#B38B52]"
          style={{ opacity: cfg.baseOpacity }}
        />

        {/* Layer 2: Continuous left-to-right golden shimmer */}
        {!reduce && (
          <div
            className="cipher-lattice-shimmer absolute inset-y-0 left-0"
            style={{
              width: '44%',
              minWidth: 320,
              maxWidth: 760,
              opacity: cfg.shimmerOpacity,
              animationDuration: cfg.shimmerDuration,
              animationPlayState: hidden ? 'paused' : 'running',
              background:
                'linear-gradient(102deg, transparent 0%, rgba(179,139,82,0.28) 28%, rgba(218,176,102,0.95) 50%, rgba(179,139,82,0.28) 72%, transparent 100%)',
            }}
          />
        )}

        {/* Layer 3: Subtle cursor-responsive radial gold illumination on the lattice */}
        {interactive && (
          <div
            ref={spotlightRef}
            className="absolute left-0 top-0 will-change-transform"
            style={{
              width: cfg.spotSize,
              height: cfg.spotSize,
              opacity: 0,
              transition: 'opacity 420ms ease',
              background:
                'radial-gradient(circle, rgba(214,170,94,1) 0%, rgba(179,139,82,0.68) 32%, rgba(179,139,82,0.18) 60%, transparent 76%)',
            }}
          />
        )}
      </div>
    </div>
  );
};
