import React, { memo, useEffect, useRef, useState } from 'react';
import { motion } from 'motion/react';
import {
  SITE_LATTICE_TILE,
  SiteArchitecturalCanvas,
  type SiteArchitecturalMode,
} from '../../components/SiteArchitecturalCanvas';
import { CITIZEN_EASE_OUT, useCitizenReducedMotion } from './motion/motionTokens';

export type CitizenBackgroundMode = SiteArchitecturalMode;

const LATTICE_TILE = SITE_LATTICE_TILE;

interface CitizenArchitecturalCanvasProps {
  mode: CitizenBackgroundMode;
  docked?: boolean;
}

/**
 * Citizen Portal alias delegating directly to the unified site-wide
 * `SiteArchitecturalCanvas` so Landing, Citizen, Admin, and Developer share
 * the exact same architectural ground, 56px diamond lattice, shimmer, and depth.
 */
export const CitizenArchitecturalCanvas: React.FC<CitizenArchitecturalCanvasProps> = memo(
  ({ mode, docked = false }) => (
    <SiteArchitecturalCanvas mode={mode} docked={docked} />
  )
);

CitizenArchitecturalCanvas.displayName = 'CitizenArchitecturalCanvas';

/* -------------------------------------------------------------------------- */
/* Layer 3 — Living Brass Thread (Pixel-Locked to Shell 56px 45° Lattice)     */
/* -------------------------------------------------------------------------- */

interface Point {
  x: number;
  y: number;
}

interface ActiveThreadSpec {
  id: number;
  points: Point[];
  turnPoint: Point;
  turnFraction: number;
  totalLength: number;
  trailLength: number;
  durationMs: number;
  startTime: number;
  isSecondary: boolean;
}

function buildPolylineLength(pts: Point[]): { segLens: number[]; total: number } {
  const segLens: number[] = [];
  let total = 0;
  for (let i = 1; i < pts.length; i++) {
    const len = Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y);
    segLens.push(len);
    total += len;
  }
  return { segLens, total };
}

function pointAtDistance(pts: Point[], segLens: number[], dist: number): Point {
  let rem = Math.max(0, dist);
  for (let i = 0; i < segLens.length; i++) {
    const l = segLens[i];
    if (rem <= l || i === segLens.length - 1) {
      const t = l > 0 ? Math.min(1, rem / l) : 0;
      return {
        x: pts[i].x + (pts[i + 1].x - pts[i].x) * t,
        y: pts[i].y + (pts[i + 1].y - pts[i].y) * t,
      };
    }
    rem -= l;
  }
  return pts[pts.length - 1];
}

function buildLatticeThreadSpec(
  width: number,
  height: number,
  originX: number,
  originY: number,
  seqIndex: number,
  mode: CitizenBackgroundMode,
  isSecondary: boolean,
  startTime: number
): ActiveThreadSpec | null {
  const cols = Math.floor((width - originX) / LATTICE_TILE);
  const rows = Math.floor((height - originY) / LATTICE_TILE);
  if (cols < 4 || rows < 4) return null;

  const snapX = (c: number) => originX + c * LATTICE_TILE;
  const snapY = (r: number) => originY + r * LATTICE_TILE;

  // Multi-segment (2 to 4 lattice cells) peripheral paths that travel along exact 45° lines
  // and turn only at real 56px lattice intersections, avoiding the dense central text column.
  const desktopPaths: Array<Array<[number, number]>> = [
    // 0: Upper-left sweep down-right -> down-left -> down-right
    [
      [0, 1],
      [3, 4],
      [1, 6],
      [3, 8],
    ],
    // 1: Upper-right sweep down-left -> down-right -> down-left
    [
      [cols, 1],
      [Math.max(2, cols - 3), 4],
      [Math.min(cols, cols - 1), 6],
      [Math.max(2, cols - 3), 8],
    ],
    // 2: Lower-left rising diagonal -> bend up-left
    [
      [1, rows],
      [4, Math.max(2, rows - 3)],
      [2, Math.max(1, rows - 5)],
    ],
    // 3: Lower-right rising sweep -> bend up-right
    [
      [Math.max(2, cols - 1), rows],
      [Math.max(2, cols - 4), Math.max(2, rows - 3)],
      [Math.max(2, cols - 2), Math.max(1, rows - 5)],
    ],
  ];

  const compactPaths: Array<Array<[number, number]>> = [
    [
      [0, 1],
      [2, 3],
      [1, 4],
    ],
    [
      [cols, 1],
      [Math.max(1, cols - 2), 3],
      [cols, 5],
    ],
  ];

  const pool = width >= 680 ? desktopPaths : compactPaths;
  const chosen = pool[seqIndex % pool.length];
  const points: Point[] = chosen.map(([c, r]) => ({
    x: snapX(Math.max(0, Math.min(cols, c))),
    y: snapY(Math.max(0, Math.min(rows, r))),
  }));

  const { segLens, total } = buildPolylineLength(points);
  if (total < 90) return null;

  const turnIdx = 1;
  const turnFraction = total > 0 ? segLens[0] / total : 0.5;
  const trailLength = Math.min(Math.max(120, total * 0.44), width >= 900 ? 210 : 140);
  const durationMs = mode === 'welcome' ? (isSecondary ? 3600 : 3200) : 2800;

  return {
    id: seqIndex * 10 + (isSecondary ? 1 : 0),
    points,
    turnPoint: points[turnIdx],
    turnFraction,
    totalLength: total,
    trailLength,
    durationMs,
    startTime,
    isSecondary,
  };
}

interface CitizenLatticeThreadProps {
  mode: CitizenBackgroundMode;
  paused: boolean;
}

/**
 * Layer 3 — Living Brass Thread rendered in a single lightweight SVG with direct
 * DOM updates in `requestAnimationFrame` (zero React re-renders per frame).
 * Each highlight consists of:
 *   1. Fading brass trail (`#9A753D` -> `#B38B52`)
 *   2. Main illuminated brass segment (`#B38B52` -> `#C5A36B`, 1.8px)
 *   3. Bright leading brass point (`4px` diameter)
 *   4. Precision architectural diamond resolving at the turn intersection
 */
const CitizenLatticeThread: React.FC<CitizenLatticeThreadProps> = memo(({ mode, paused }) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  const dimsRef = useRef<{ w: number; h: number; ox: number; oy: number }>({
    w: 0,
    h: 0,
    ox: 0,
    oy: 0,
  });
  const [svgSize, setSvgSize] = useState<{ w: number; h: number }>({ w: 0, h: 0 });
  const [hidden, setHidden] = useState<boolean>(() =>
    typeof document !== 'undefined' ? document.hidden : false
  );

  // Measure workspace dimensions AND exact phase offset relative to the shell-level 56px lattice
  useEffect(() => {
    const el = containerRef.current;
    if (!el || typeof ResizeObserver === 'undefined') return;

    const measure = () => {
      const rect = el.getBoundingClientRect();
      const shell = el.closest('.cipher-citizen-canvas');
      const shellRect = shell ? shell.getBoundingClientRect() : { left: 0, top: 0 };
      const relLeft = rect.left - shellRect.left;
      const relTop = rect.top - shellRect.top;
      const ox = (LATTICE_TILE - (((relLeft % LATTICE_TILE) + LATTICE_TILE) % LATTICE_TILE)) % LATTICE_TILE;
      const oy = (LATTICE_TILE - (((relTop % LATTICE_TILE) + LATTICE_TILE) % LATTICE_TILE)) % LATTICE_TILE;
      const w = Math.round(rect.width);
      const h = Math.round(rect.height);

      dimsRef.current = { w, h, ox, oy };
      setSvgSize((prev) =>
        Math.abs(prev.w - w) > 2 || Math.abs(prev.h - h) > 2 ? { w, h } : prev
      );
    };

    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    window.addEventListener('resize', measure, { passive: true });
    return () => {
      ro.disconnect();
      window.removeEventListener('resize', measure);
    };
  }, []);

  useEffect(() => {
    const onVisibility = () => setHidden(document.hidden);
    document.addEventListener('visibilitychange', onVisibility);
    return () => document.removeEventListener('visibilitychange', onVisibility);
  }, []);

  const enabled = !paused && !hidden && mode !== 'supporting' && svgSize.w >= 280 && svgSize.h >= 280;

  useEffect(() => {
    const svg = svgRef.current;
    if (!svg) return;

    const clearDom = () => {
      while (svg.lastChild && svg.lastChild.nodeName !== 'defs') {
        svg.removeChild(svg.lastChild);
      }
    };

    if (!enabled) {
      clearDom();
      return;
    }

    let rafId = 0;
    let scheduleTimer: number | null = null;
    let secondaryTimer: number | null = null;
    let seqIndex = 0;
    let active: Array<{
      spec: ActiveThreadSpec;
      segLens: number[];
      group: SVGGElement;
      trailPath: SVGPathElement;
      mainPath: SVGPathElement;
      headDot: SVGCircleElement;
      headCore: SVGCircleElement;
      diamond: SVGRectElement;
    }> = [];

    const NS = 'http://www.w3.org/2000/svg';

    const spawnThread = (isSecondary: boolean) => {
      const { w, h, ox, oy } = dimsRef.current;
      const now = performance.now();
      const spec = buildLatticeThreadSpec(w, h, ox, oy, seqIndex++, mode, isSecondary, now);
      if (!spec) return;

      const d = spec.points
        .map((pt, i) => `${i === 0 ? 'M' : 'L'} ${pt.x.toFixed(1)} ${pt.y.toFixed(1)}`)
        .join(' ');
      const { segLens } = buildPolylineLength(spec.points);

      const group = document.createElementNS(NS, 'g');

      // 1. Trailing soft brass gradient tail
      const trailPath = document.createElementNS(NS, 'path');
      trailPath.setAttribute('d', d);
      trailPath.setAttribute('fill', 'none');
      trailPath.setAttribute('stroke', '#B38B52');
      trailPath.setAttribute('stroke-width', '2.1');
      trailPath.setAttribute('stroke-linecap', 'round');
      trailPath.setAttribute('stroke-linejoin', 'round');
      trailPath.setAttribute('stroke-opacity', isSecondary ? '0.28' : '0.38');
      trailPath.setAttribute('stroke-dasharray', `${spec.trailLength} ${spec.totalLength + spec.trailLength}`);

      // 2. Main illuminated brass core segment (shorter, brighter leading edge)
      const coreLen = Math.max(46, spec.trailLength * 0.42);
      const mainPath = document.createElementNS(NS, 'path');
      mainPath.setAttribute('d', d);
      mainPath.setAttribute('fill', 'none');
      mainPath.setAttribute('stroke', '#C5A36B');
      mainPath.setAttribute('stroke-width', '1.65');
      mainPath.setAttribute('stroke-linecap', 'round');
      mainPath.setAttribute('stroke-linejoin', 'round');
      mainPath.setAttribute('stroke-opacity', isSecondary ? '0.68' : '0.88');
      mainPath.setAttribute('stroke-dasharray', `${coreLen} ${spec.totalLength + coreLen}`);

      // 3. Intersection architectural diamond (resolves when highlight crosses turnPoint)
      const diamond = document.createElementNS(NS, 'rect');
      diamond.setAttribute('x', String(spec.turnPoint.x - 4));
      diamond.setAttribute('y', String(spec.turnPoint.y - 4));
      diamond.setAttribute('width', '8');
      diamond.setAttribute('height', '8');
      diamond.setAttribute('fill', '#C5A36B');
      diamond.setAttribute('stroke', '#9A753D');
      diamond.setAttribute('stroke-width', '0.9');
      diamond.setAttribute('opacity', '0');
      diamond.setAttribute(
        'transform',
        `rotate(45 ${spec.turnPoint.x} ${spec.turnPoint.y})`
      );

      // 4. Leading point (outer brass + warm bright center)
      const headDot = document.createElementNS(NS, 'circle');
      headDot.setAttribute('r', '2.4');
      headDot.setAttribute('fill', '#C5A36B');
      headDot.setAttribute('stroke', '#9A753D');
      headDot.setAttribute('stroke-width', '0.6');
      headDot.setAttribute('opacity', '0');

      const headCore = document.createElementNS(NS, 'circle');
      headCore.setAttribute('r', '1.15');
      headCore.setAttribute('fill', '#FFFEF8');
      headCore.setAttribute('opacity', '0');

      group.appendChild(trailPath);
      group.appendChild(mainPath);
      group.appendChild(diamond);
      group.appendChild(headDot);
      group.appendChild(headCore);
      svg.appendChild(group);

      active.push({ spec, segLens, group, trailPath, mainPath, headDot, headCore, diamond });
      if (!rafId) {
        rafId = window.requestAnimationFrame(tick);
      }
    };

    const tick = (now: number) => {
      rafId = 0;
      const stillAlive: typeof active = [];

      for (const item of active) {
        const elapsed = now - item.spec.startTime;
        const p = Math.min(1, elapsed / item.spec.durationMs);

        if (p >= 1) {
          item.group.remove();
          continue;
        }

        // Smooth architectural ease-in-out
        const eased = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;

        // Opacity envelope: Emergence (0..0.14) -> Travel (0.14..0.78) -> Dissolution (0.78..1.0)
        let env = 1;
        if (p < 0.14) env = p / 0.14;
        else if (p > 0.78) env = (1 - p) / 0.22;

        const maxAlpha = item.spec.isSecondary ? 0.72 : 0.96;
        item.group.setAttribute('opacity', (env * maxAlpha).toFixed(3));

        // Leading head distance travels from 0 -> totalLength + trailLength * 0.25
        const headDist = eased * item.spec.totalLength;
        const coreLen = Math.max(46, item.spec.trailLength * 0.42);

        // Dashoffset shifts the visible segment so its leading tip sits right at headDist
        item.trailPath.setAttribute('stroke-dashoffset', (item.spec.trailLength - headDist).toFixed(2));
        item.mainPath.setAttribute('stroke-dashoffset', (coreLen - headDist).toFixed(2));

        // Position leading point precisely at headDist
        const pt = pointAtDistance(item.spec.points, item.segLens, headDist);
        item.headDot.setAttribute('cx', pt.x.toFixed(1));
        item.headDot.setAttribute('cy', pt.y.toFixed(1));
        item.headDot.setAttribute('opacity', (env * 0.95).toFixed(3));

        item.headCore.setAttribute('cx', pt.x.toFixed(1));
        item.headCore.setAttribute('cy', pt.y.toFixed(1));
        item.headCore.setAttribute('opacity', (env * 0.92).toFixed(3));

        // Intersection diamond pulses cleanly when head crosses turnFraction
        const distFromTurn = Math.abs(eased - item.spec.turnFraction);
        const diamondAlpha = distFromTurn < 0.16 ? (1 - distFromTurn / 0.16) * 0.92 : 0;
        item.diamond.setAttribute('opacity', diamondAlpha.toFixed(3));

        stillAlive.push(item);
      }

      active = stillAlive;
      if (active.length > 0) {
        rafId = window.requestAnimationFrame(tick);
      }
    };

    const runCycle = () => {
      if (document.hidden) return;
      spawnThread(false);

      // Stagger a second peripheral highlight on wide desktop welcome
      if (mode === 'welcome' && dimsRef.current.w >= 1080) {
        secondaryTimer = window.setTimeout(() => {
          if (!document.hidden) spawnThread(true);
        }, 1250);
      }

      // Recurring quiet interval: 4.5–6.5s on welcome, 9.5–12s on active conversation
      const quietMs = mode === 'welcome' ? 4800 + (seqIndex % 3) * 800 : 9500 + (seqIndex % 2) * 2000;
      const cycleDuration = (mode === 'welcome' ? 3400 : 2800) + quietMs;
      scheduleTimer = window.setTimeout(runCycle, cycleDuration);
    };

    // Prompt Welcome choreography: begins at ~950ms so it is immediately observable
    const initialDelay = mode === 'welcome' ? 950 : 2800;
    scheduleTimer = window.setTimeout(runCycle, initialDelay);

    return () => {
      if (rafId) window.cancelAnimationFrame(rafId);
      if (scheduleTimer !== null) window.clearTimeout(scheduleTimer);
      if (secondaryTimer !== null) window.clearTimeout(secondaryTimer);
      clearDom();
      active = [];
    };
  }, [enabled, mode]);

  return (
    <div
      ref={containerRef}
      aria-hidden="true"
      className="citizen-arch-layer absolute inset-0 z-[2] overflow-hidden"
    >
      <svg
        ref={svgRef}
        width={svgSize.w || undefined}
        height={svgSize.h || undefined}
        viewBox={svgSize.w > 0 && svgSize.h > 0 ? `0 0 ${svgSize.w} ${svgSize.h}` : undefined}
        fill="none"
        className="absolute inset-0 h-full w-full"
      >
        <defs />
      </svg>
    </div>
  );
});

CitizenLatticeThread.displayName = 'CitizenLatticeThread';

export interface CitizenWorkspaceLightingProps {
  mode: CitizenBackgroundMode;
  docked?: boolean;
  suppressAmbientThread?: boolean;
}

/**
 * Layers 3 & 4 (Workspace-scoped):
 * - Directional focal illumination aligned to the actual conversation column
 *   (uses subtle warm luminous light without washing out the underlying lattice)
 * - Living Brass Thread rendered ABOVE illumination so its brass strokes & leading point
 *   remain crisp and unmistakable against the lattice.
 */
export const CitizenWorkspaceLighting: React.FC<CitizenWorkspaceLightingProps> = memo(
  ({ mode, docked = false, suppressAmbientThread = false }) => {
    const reduce = useCitizenReducedMotion();
    const isWelcome = mode === 'welcome';
    const isActive = mode === 'active';
    const pauseThread = reduce || docked || suppressAmbientThread;

    return (
      <div
        aria-hidden="true"
        className="citizen-arch-layer absolute inset-0 z-0 overflow-hidden"
      >
        {/* Layer 4a — Directional Welcome focal illumination (aligned to emblem & heading without white washout) */}
        <motion.div
          initial={false}
          animate={{ opacity: isWelcome ? 1 : 0 }}
          transition={{
            duration: reduce ? 0 : 0.85,
            ease: CITIZEN_EASE_OUT,
          }}
          className="absolute inset-0"
          style={{
            background:
              'radial-gradient(ellipse 68% 58% at 47% 37%, rgba(255,254,248,0.46) 0%, rgba(250,247,238,0.2) 48%, transparent 82%)',
          }}
        />

        {/* Layer 4b — Active conversation & supporting workspace directional light */}
        <motion.div
          initial={false}
          animate={{ opacity: isWelcome ? 0 : isActive ? 0.92 : 0.85 }}
          transition={{
            duration: reduce ? 0 : 0.85,
            ease: CITIZEN_EASE_OUT,
          }}
          className="absolute inset-0"
          style={{
            background:
              'radial-gradient(ellipse 76% 68% at 50% 44%, rgba(255,254,248,0.34) 0%, rgba(248,245,237,0.14) 52%, transparent 86%)',
          }}
        />

        {/* Layer 4c — Directional warm stone depth in opposite lower-right perimeter */}
        <div
          className="absolute inset-0"
          style={{
            background:
              'radial-gradient(ellipse 56% 48% at 88% 92%, rgba(214,200,174,0.22) 0%, transparent 74%), radial-gradient(ellipse 48% 42% at 14% 8%, rgba(255,253,245,0.26) 0%, transparent 70%)',
          }}
        />

        {/* Layer 3 — Living Brass Thread rendered above illumination so strokes stay sharp */}
        <CitizenLatticeThread mode={mode} paused={pauseThread} />
      </div>
    );
  }
);

CitizenWorkspaceLighting.displayName = 'CitizenWorkspaceLighting';
