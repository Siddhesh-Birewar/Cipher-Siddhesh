import React, { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react';
import { motion, useReducedMotion } from 'motion/react';
import paperStoneGrainImg from '../../assets/landing/paper-stone-grain.webp';
import { EASE } from '../primitives';

/**
 * Session-scoped lifecycle storage key.
 * Uses sessionStorage (with in-memory fallback) so the reveal plays on the
 * first eligible landing entry and when reloading directly from the landing page,
 * while never replaying across internal navigation, citizen/officer/admin portal
 * transitions, or browser back/forward history.
 */
const BRAND_REVEAL_SESSION_KEY = 'cipher_brand_identity_reveal_v1';

let revealSeenInMemory = false;
let activeRevealInstanceToken: symbol | null = null;

export type BrandRevealPhase = 'idle' | 'playing' | 'transitioning';

function isPageReload(): boolean {
  if (typeof window === 'undefined' || typeof window.performance === 'undefined') {
    return false;
  }
  try {
    const entries = window.performance.getEntriesByType(
      'navigation'
    ) as PerformanceNavigationTiming[];
    if (entries.length > 0) {
      return entries[0].type === 'reload';
    }
    if (
      typeof window.performance.navigation !== 'undefined' &&
      window.performance.navigation.type === 1
    ) {
      return true;
    }
  } catch {
    return false;
  }
  return false;
}

export function hasSeenBrandIdentityReveal(): boolean {
  if (revealSeenInMemory) return true;
  if (typeof window === 'undefined') return true;
  if (isPageReload()) return false;
  try {
    return window.sessionStorage.getItem(BRAND_REVEAL_SESSION_KEY) === '1';
  } catch {
    return revealSeenInMemory;
  }
}

export function markBrandIdentityRevealSeen(): void {
  revealSeenInMemory = true;
  if (typeof window === 'undefined') return;
  try {
    window.sessionStorage.setItem(BRAND_REVEAL_SESSION_KEY, '1');
  } catch {
    // Ignore storage restriction errors in strict privacy modes; memory guard still enforces lifecycle.
  }
}

function detectReducedMotionSync(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
    return false;
  }
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/* ============================================================================
 * Authoritative 2D SVG projection of CIPHER's exact fingerprint emblem geometry
 * Preserves the exact flow field (`field`), contour levels, clip ellipse, and
 * 24-tick oval architectural medallion proportions from `HeroChapter.tsx` and
 * `src/landing/three/fingerprint.tsx` — rendered in pure 2D SVG (zero WebGL/3D).
 * ========================================================================== */

const FP_RX = 1.35;
const FP_RY = 1.65;
const SVG_CX = 200;
const SVG_CY = 210;
const PAD_RX = 134;
const PAD_RY = 164;

interface Point2D {
  x: number;
  y: number;
}

export interface CipherSvgRidge {
  id: number;
  d: string;
  tier: 0 | 1 | 2;
  levelNorm: number;
  isBrassAccent: boolean;
  catchesLight: boolean;
  strokeWidth: number;
  strokeOpacity: number;
  drawDelayMs: number;
  drawDurationMs: number;
}

export interface MedallionTick {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  major: boolean;
}

function cipherRidgeField(x: number, y: number): number {
  const dx = x - 0.05;
  const dy = y - 0.2;
  const s = dy < 0 ? Math.exp(-3 * dy * dy) : 1;
  let f = Math.hypot(dx * s, dy / 1.18);
  f +=
    0.022 * Math.sin(7.1 * x + 3.3 * y) +
    0.017 * Math.sin(5.3 * y - 8.7 * x + 1.3) +
    0.011 * Math.sin(11 * x - 6 * y + 0.4);
  return f;
}

function deterministicHash(n: number): number {
  const s = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return s - Math.floor(s);
}

interface RawContourLine {
  points: Point2D[];
  closed: boolean;
}

function extractMarchingContour(
  level: number,
  vals: Float32Array,
  nx: number,
  ny: number,
  x0: number,
  y0: number,
  step: number
): RawContourLine[] {
  const P = new Map<number, Point2D>();
  const adj = new Map<number, number[]>();
  const V = (i: number, j: number) => vals[j * nx + i];
  const kH = (i: number, j: number) => (j * nx + i) * 2;
  const kV = (i: number, j: number) => (j * nx + i) * 2 + 1;

  const pt = (
    key: number,
    ax: number,
    ay: number,
    av: number,
    bx: number,
    by: number,
    bv: number
  ) => {
    if (!P.has(key)) {
      const denom = bv - av;
      const t = Math.abs(denom) < 1e-9 ? 0.5 : (level - av) / denom;
      P.set(key, { x: ax + (bx - ax) * t, y: ay + (by - ay) * t });
    }
    return key;
  };

  const link = (a: number, b: number) => {
    let listA = adj.get(a);
    if (!listA) {
      listA = [];
      adj.set(a, listA);
    }
    let listB = adj.get(b);
    if (!listB) {
      listB = [];
      adj.set(b, listB);
    }
    listA.push(b);
    listB.push(a);
  };

  for (let j = 0; j < ny - 1; j++) {
    for (let i = 0; i < nx - 1; i++) {
      const v0 = V(i, j);
      const v1 = V(i + 1, j);
      const v2 = V(i + 1, j + 1);
      const v3 = V(i, j + 1);
      const b0 = v0 > level;
      const b1 = v1 > level;
      const b2 = v2 > level;
      const b3 = v3 > level;
      if (b0 === b1 && b1 === b2 && b2 === b3) continue;

      const xA = x0 + i * step;
      const xB = xA + step;
      const yA = y0 + j * step;
      const yB = yA + step;
      const e = [
        b0 !== b1 ? pt(kH(i, j), xA, yA, v0, xB, yA, v1) : -1,
        b1 !== b2 ? pt(kV(i + 1, j), xB, yA, v1, xB, yB, v2) : -1,
        b3 !== b2 ? pt(kH(i, j + 1), xA, yB, v3, xB, yB, v2) : -1,
        b0 !== b3 ? pt(kV(i, j), xA, yA, v0, xA, yB, v3) : -1,
      ];
      const cross = e.filter((k) => k >= 0);
      if (cross.length === 2) {
        link(cross[0], cross[1]);
      } else if (cross.length === 4) {
        const centre = (v0 + v1 + v2 + v3) / 4 > level;
        if (centre === b0) {
          link(e[0], e[1]);
          link(e[2], e[3]);
        } else {
          link(e[3], e[0]);
          link(e[1], e[2]);
        }
      }
    }
  }

  const seen = new Set<number>();
  const lines: RawContourLine[] = [];

  const walk = (start: number, checkClosed: boolean): RawContourLine => {
    const line: Point2D[] = [P.get(start)!];
    seen.add(start);
    let prev = -1;
    let cur = start;
    for (;;) {
      const neighbors = adj.get(cur)!;
      const nb = neighbors.find((n) => n !== prev && !seen.has(n));
      if (nb === undefined) break;
      line.push(P.get(nb)!);
      seen.add(nb);
      prev = cur;
      cur = nb;
    }
    const closed =
      checkClosed && line.length > 4 && Boolean(adj.get(cur)?.includes(start));
    return { points: line, closed };
  };

  for (const [k, n] of adj) {
    if (n.length === 1 && !seen.has(k)) {
      lines.push(walk(k, false));
    }
  }
  for (const k of adj.keys()) {
    if (!seen.has(k)) {
      lines.push(walk(k, true));
    }
  }

  return lines;
}

function projectToSvg(p: Point2D): Point2D {
  return {
    x: SVG_CX + (p.x / FP_RX) * PAD_RX,
    y: SVG_CY - (p.y / FP_RY) * PAD_RY,
  };
}

function pointsToSmoothSvgPath(pts: Point2D[], closed: boolean): string {
  const n = pts.length;
  if (n < 2) return '';
  const fmt = (v: number) => v.toFixed(1);

  if (closed && n >= 4) {
    const startMidX = (pts[n - 1].x + pts[0].x) * 0.5;
    const startMidY = (pts[n - 1].y + pts[0].y) * 0.5;
    let d = `M ${fmt(startMidX)} ${fmt(startMidY)}`;
    for (let i = 0; i < n; i++) {
      const curr = pts[i];
      const next = pts[(i + 1) % n];
      const midX = (curr.x + next.x) * 0.5;
      const midY = (curr.y + next.y) * 0.5;
      d += ` Q ${fmt(curr.x)} ${fmt(curr.y)} ${fmt(midX)} ${fmt(midY)}`;
    }
    return `${d} Z`;
  }

  if (n === 2) {
    return `M ${fmt(pts[0].x)} ${fmt(pts[0].y)} L ${fmt(pts[1].x)} ${fmt(pts[1].y)}`;
  }

  let d = `M ${fmt(pts[0].x)} ${fmt(pts[0].y)}`;
  for (let i = 1; i < n - 2; i++) {
    const midX = (pts[i].x + pts[i + 1].x) * 0.5;
    const midY = (pts[i].y + pts[i + 1].y) * 0.5;
    d += ` Q ${fmt(pts[i].x)} ${fmt(pts[i].y)} ${fmt(midX)} ${fmt(midY)}`;
  }
  const penult = pts[n - 2];
  const last = pts[n - 1];
  d += ` Q ${fmt(penult.x)} ${fmt(penult.y)} ${fmt(last.x)} ${fmt(last.y)}`;
  return d;
}

let cachedEmblemGeometry: {
  ridges: CipherSvgRidge[];
  ticks: MedallionTick[];
} | null = null;

function getCipherEmblemGeometry(): {
  ridges: CipherSvgRidge[];
  ticks: MedallionTick[];
} {
  if (cachedEmblemGeometry) return cachedEmblemGeometry;

  const N = 136;
  const gap = 0.082;
  const step = (FP_RY * 2) / (N - 1);
  const nx = Math.ceil((FP_RX * 2) / step) + 1;
  const x0 = -FP_RX;
  const y0 = -FP_RY;
  const vals = new Float32Array(nx * N);

  for (let j = 0; j < N; j++) {
    const y = y0 + j * step;
    for (let i = 0; i < nx; i++) {
      vals[j * nx + i] = cipherRidgeField(x0 + i * step, y);
    }
  }

  const insidePad = (p: Point2D) => (p.x / FP_RX) ** 2 + (p.y / FP_RY) ** 2 < 0.9;
  const ridges: CipherSvgRidge[] = [];
  let id = 0;

  const minLevel = 0.07;
  const maxLevel = 2.04;

  for (let level = minLevel; level < 2.1; level += gap) {
    const tier: 0 | 1 | 2 = level < 0.56 ? 0 : level < 1.15 ? 1 : 2;
    const levelNorm = Math.max(0, Math.min(1, (level - minLevel) / (maxLevel - minLevel)));
    const contours = extractMarchingContour(level, vals, nx, N, x0, y0, step);

    for (const raw of contours) {
      const pieces: { pts: Point2D[]; closed: boolean }[] = [];
      let cur: Point2D[] = [];
      let clippedAny = false;

      for (const p of raw.points) {
        if (insidePad(p)) {
          cur.push(p);
        } else {
          clippedAny = true;
          if (cur.length > 0) {
            pieces.push({ pts: cur, closed: false });
            cur = [];
          }
        }
      }
      if (cur.length > 0) {
        pieces.push({ pts: cur, closed: raw.closed && !clippedAny });
      }

      for (const piece of pieces) {
        let arcLen = 0;
        for (let k = 1; k < piece.pts.length; k++) {
          arcLen += Math.hypot(
            piece.pts[k].x - piece.pts[k - 1].x,
            piece.pts[k].y - piece.pts[k - 1].y
          );
        }
        if (arcLen < 0.14 || piece.pts.length < 4) continue;

        id += 1;
        const sampled = piece.pts
          .filter((_, k) => k % 2 === 0 || k === piece.pts.length - 1)
          .map(projectToSvg);
        if (sampled.length < 3) continue;

        const d = pointsToSmoothSvgPath(sampled, piece.closed);
        if (!d) continue;

        const phaseHash = deterministicHash(id + 7);
        const jitter = deterministicHash(id + 19);

        // Primary ridges are institutional navy (#17283E); selected inner/harmonic details
        // carry subtle antique-brass (#B38B52) accents matching CIPHER's architectural palette.
        const isBrassAccent =
          id === 2 ||
          (tier === 0 && id === 5) ||
          (tier === 1 && phaseHash > 0.9) ||
          (tier === 2 && phaseHash > 0.92);

        // Matches `vPhase >= 0.34` from `makeRidgeMaterial` in `src/landing/three/fingerprint.tsx`
        const catchesLight = phaseHash >= 0.34 || isBrassAccent;

        // Calibrated to match the sculpted ridge weight of the Hero CIPHER Fingerprint Emblem
        const baseWidth = tier === 0 ? 3.35 : tier === 1 ? 3.05 : 2.8;
        const widthMod = 0.88 + deterministicHash(id + 99) * 0.22;
        const strokeWidth = Number((baseWidth * widthMod).toFixed(2));
        const strokeOpacity = isBrassAccent
          ? 0.9
          : tier === 0
          ? 0.96
          : tier === 1
          ? 0.92
          : 0.88;

        // Scene 02 (500ms-1800ms): Progressive inner-to-outer architectural stroke drawing
        const drawDelayMs = Math.round(500 + levelNorm * 710 + jitter * 45);
        const drawDurationMs = Math.round(450 + levelNorm * 75);

        ridges.push({
          id,
          d,
          tier,
          levelNorm,
          isBrassAccent,
          catchesLight,
          strokeWidth,
          strokeOpacity,
          drawDelayMs,
          drawDurationMs,
        });
      }
    }
  }

  // 24 radial antique-brass calibration ticks seated in the institutional navy channel
  const ticks: MedallionTick[] = [];
  const tickCount = 24;
  for (let i = 0; i < tickCount; i++) {
    const angle = (i / tickCount) * Math.PI * 2 - Math.PI / 2;
    const major = i % 6 === 0;
    const cos = Math.cos(angle);
    const sin = Math.sin(angle);
    const halfLen = major ? 2.7 : 1.65;
    const centerRx = 140.2;
    const centerRy = 170.2;
    const cx = SVG_CX + cos * centerRx;
    const cy = SVG_CY + sin * centerRy;
    ticks.push({
      x1: Number((cx - cos * halfLen).toFixed(2)),
      y1: Number((cy - sin * halfLen).toFixed(2)),
      x2: Number((cx + cos * halfLen).toFixed(2)),
      y2: Number((cy + sin * halfLen).toFixed(2)),
      major,
    });
  }

  cachedEmblemGeometry = { ridges, ticks };
  return cachedEmblemGeometry;
}

/** Exact 56px 45-degree repeating Jaali lattice mask from `SiteArchitecturalCanvas.tsx` */
const JAALI_LATTICE_MASK_SVG = `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='56' height='56' viewBox='0 0 56 56'%3E%3Cpath d='M-4 -4L60 60M60 -4L-4 60' stroke='%23000' stroke-width='1.15' fill='none' shape-rendering='geometricPrecision'/%3E%3C/svg%3E")`;

const JAALI_LATTICE_MASK_STYLE: React.CSSProperties = {
  WebkitMaskImage: JAALI_LATTICE_MASK_SVG,
  maskImage: JAALI_LATTICE_MASK_SVG,
  WebkitMaskRepeat: 'repeat',
  maskRepeat: 'repeat',
  WebkitMaskSize: '56px 56px',
  maskSize: '56px 56px',
};

const SCOPED_REVEAL_CSS = `
@keyframes cipherBirRidgeDraw {
  0% {
    stroke-dashoffset: 1.04;
    opacity: 0;
  }
  12% {
    opacity: var(--cipher-ridge-alpha, 0.9);
  }
  100% {
    stroke-dashoffset: 0;
    opacity: var(--cipher-ridge-alpha, 0.9);
  }
}

@keyframes cipherBirRingDraw {
  0% {
    stroke-dashoffset: 1.02;
    opacity: 0;
  }
  18% {
    opacity: 1;
  }
  100% {
    stroke-dashoffset: 0;
    opacity: 1;
  }
}

@keyframes cipherBirFadeIn {
  from {
    opacity: 0;
  }
  to {
    opacity: var(--cipher-target-alpha, 1);
  }
}

@keyframes cipherBirArrivalLight {
  0% {
    transform: translate3d(-115%, 0, 0);
    opacity: 0;
  }
  18% {
    opacity: 0.72;
  }
  78% {
    opacity: 0.56;
  }
  100% {
    transform: translate3d(245%, 0, 0);
    opacity: 0;
  }
}

@keyframes cipherBirDomeSheen {
  0% {
    transform: translateX(0px);
    opacity: 0;
  }
  20% {
    opacity: 0.24;
  }
  80% {
    opacity: 0.2;
  }
  100% {
    transform: translateX(480px);
    opacity: 0;
  }
}

.cipher-bir-ridge-anim {
  stroke-dasharray: 1.04;
  stroke-dashoffset: 1.04;
  opacity: 0;
  animation-name: cipherBirRidgeDraw;
  animation-timing-function: cubic-bezier(0.24, 0.88, 0.32, 1);
  animation-fill-mode: forwards;
}

.cipher-bir-ring-anim {
  stroke-dasharray: 1.02;
  stroke-dashoffset: 1.02;
  opacity: 0;
  animation-name: cipherBirRingDraw;
  animation-timing-function: cubic-bezier(0.22, 1, 0.36, 1);
  animation-fill-mode: forwards;
}

.cipher-bir-fill-anim {
  opacity: 0;
  animation-name: cipherBirFadeIn;
  animation-timing-function: cubic-bezier(0.22, 1, 0.36, 1);
  animation-fill-mode: forwards;
}

.cipher-bir-arrival-sweep {
  animation: cipherBirArrivalLight 1120ms cubic-bezier(0.32, 0.04, 0.24, 1) 40ms both;
  will-change: transform, opacity;
}

.cipher-bir-dome-sheen {
  animation: cipherBirDomeSheen 600ms cubic-bezier(0.33, 0, 0.2, 1) 1800ms both;
  will-change: transform, opacity;
}
`;

export interface BrandIdentityRevealProps {
  onPhaseChange: (phase: BrandRevealPhase) => void;
}

/**
 * Isolated 2D cinematic brand identity introduction for CIPHER.
 * Six coordinated scenes (~4.2s total; ~1.1s static minimal fade under reduced motion):
 * - Scene 01 (0–500ms): Warm ivory + Jaali architectural lattice + subtle brass horizontal light
 * - Scene 02 (500–1800ms): Exact CIPHER oval fingerprint medallion progressively drawn inner-to-outer
 * - Scene 03 (1800–2400ms): Narrow antique-brass highlight sweeping left-to-right across selected ridges
 * - Scene 04 (2400–3100ms): CIPHER wordmark, SOVEREIGN INTELLIGENCE, and tagline reveal beneath emblem
 * - Scene 05 (3100–3600ms): Completed identity settles and holds cleanly over the Jaali canvas
 * - Scene 06 (3600–4200ms): Seamless scale/dissolve transition into the existing CIPHER landing page
 */
export const BrandIdentityReveal: React.FC<BrandIdentityRevealProps> = ({
  onPhaseChange,
}) => {
  const hookReducedMotion = Boolean(useReducedMotion());
  const [reducedMotion] = useState<boolean>(
    () => hookReducedMotion || detectReducedMotionSync()
  );
  const isReduced = reducedMotion || hookReducedMotion;

  const instanceTokenRef = useRef<symbol | null>(null);
  if (!instanceTokenRef.current) {
    instanceTokenRef.current = Symbol('BrandIdentityReveal');
  }

  const [isOwner, setIsOwner] = useState<boolean>(() => {
    if (activeRevealInstanceToken !== null) return false;
    activeRevealInstanceToken = instanceTokenRef.current;
    return true;
  });

  const [wordmarkStage, setWordmarkStage] = useState<boolean>(() => isReduced);
  const [sweepCleaned, setSweepCleaned] = useState<boolean>(() => isReduced);
  const [transitioning, setTransitioning] = useState<boolean>(false);
  const finishedRef = useRef<boolean>(false);
  const timersRef = useRef<number[]>([]);
  const svgRef = useRef<SVGSVGElement | null>(null);

  const rawId = useId().replace(/:/g, '');
  const padClipId = `cipher-bir-pad-clip-${rawId}`;
  const domeGradId = `cipher-bir-dome-grad-${rawId}`;
  const sweepStrokeGradId = `cipher-bir-sweep-stroke-${rawId}`;
  const sheenGradId = `cipher-bir-sheen-grad-${rawId}`;

  const { ridges, ticks } = useMemo(() => getCipherEmblemGeometry(), []);
  const illuminatedRidges = useMemo(
    () => ridges.filter((r) => r.catchesLight),
    [ridges]
  );

  const clearAllTimers = useCallback(() => {
    for (const id of timersRef.current) {
      window.clearTimeout(id);
    }
    timersRef.current = [];
  }, []);

  const handleSkip = useCallback(() => {
    if (finishedRef.current) return;
    finishedRef.current = true;
    clearAllTimers();
    markBrandIdentityRevealSeen();
    if (activeRevealInstanceToken === instanceTokenRef.current) {
      activeRevealInstanceToken = null;
    }
    onPhaseChange('idle');
  }, [clearAllTimers, onPhaseChange]);

  useEffect(() => {
    // Singleton reconciliation across React 19 StrictMode mount -> unmount -> remount
    if (
      activeRevealInstanceToken !== null &&
      activeRevealInstanceToken !== instanceTokenRef.current
    ) {
      setIsOwner(false);
      return;
    }
    activeRevealInstanceToken = instanceTokenRef.current;
    setIsOwner(true);
    if (!isReduced && svgRef.current && typeof svgRef.current.setCurrentTime === 'function') {
      svgRef.current.setCurrentTime(0);
    }

    // Commit session flag after 80ms (safely past StrictMode's 0ms double-invoke check)
    const sessionCommitTimer = window.setTimeout(() => {
      markBrandIdentityRevealSeen();
    }, 80);

    if (isReduced) {
      setWordmarkStage(true);
      setSweepCleaned(true);
      const fadeStartTimer = window.setTimeout(() => {
        if (finishedRef.current) return;
        markBrandIdentityRevealSeen();
        setTransitioning(true);
        onPhaseChange('transitioning');
      }, 860);

      const doneTimer = window.setTimeout(() => {
        if (finishedRef.current) return;
        finishedRef.current = true;
        markBrandIdentityRevealSeen();
        if (activeRevealInstanceToken === instanceTokenRef.current) {
          activeRevealInstanceToken = null;
        }
        onPhaseChange('idle');
      }, 1120);

      timersRef.current = [sessionCommitTimer, fadeStartTimer, doneTimer];
    } else {
      // Scene 04 (2400ms): Reveal CIPHER wordmark & glide emblem into final balanced position
      const scene04Timer = window.setTimeout(() => {
        if (!finishedRef.current) setWordmarkStage(true);
      }, 2400);

      // Scene 05 (3100ms): Remove temporary illumination sweep overlay & hold settled brand composition
      const scene05Timer = window.setTimeout(() => {
        if (!finishedRef.current) setSweepCleaned(true);
      }, 3100);

      // Scene 06 (3600ms): Coordinate seamless landing-page transition
      const scene06Timer = window.setTimeout(() => {
        if (finishedRef.current) return;
        markBrandIdentityRevealSeen();
        setTransitioning(true);
        onPhaseChange('transitioning');
      }, 3600);

      // Complete (4200ms): Unmount reveal cleanly
      const completeTimer = window.setTimeout(() => {
        if (finishedRef.current) return;
        finishedRef.current = true;
        markBrandIdentityRevealSeen();
        if (activeRevealInstanceToken === instanceTokenRef.current) {
          activeRevealInstanceToken = null;
        }
        onPhaseChange('idle');
      }, 4200);

      timersRef.current = [
        sessionCommitTimer,
        scene04Timer,
        scene05Timer,
        scene06Timer,
        completeTimer,
      ];
    }

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        handleSkip();
      }
    };
    window.addEventListener('keydown', onKeyDown);

    return () => {
      window.removeEventListener('keydown', onKeyDown);
      clearAllTimers();
      if (activeRevealInstanceToken === instanceTokenRef.current) {
        activeRevealInstanceToken = null;
      }
    };
  }, [clearAllTimers, handleSkip, isReduced, onPhaseChange]);

  if (!isOwner) return null;

  return (
    <motion.div
      role="region"
      aria-label="CIPHER brand identity introduction"
      initial={false}
      animate={{ opacity: isReduced && transitioning ? 0 : 1 }}
      transition={{ duration: isReduced ? 0.24 : 0.01, ease: 'easeOut' }}
      className={`fixed inset-0 z-[80] flex flex-col items-center justify-center overflow-hidden select-none ${
        transitioning ? 'pointer-events-none' : ''
      }`}
    >
      {!isReduced && <style>{SCOPED_REVEAL_CSS}</style>}

      {/* Accessible brand summary for assistive technologies */}
      <p className="sr-only">
        CIPHER — Sovereign Intelligence. Human-centred. Intelligence-driven. Resolution-focused.
      </p>

      {/* =====================================================================
       * SCENE 01 & ENVIRONMENTAL CANVAS — Exact CIPHER Ivory + Jaali Lattice
       * Seamlessly dissolves into LandingPage's identical SiteArchitecturalCanvas in Scene 06
       * =================================================================== */}
      <motion.div
        aria-hidden="true"
        initial={false}
        animate={{ opacity: !isReduced && transitioning ? 0 : 1 }}
        transition={{
          duration: isReduced ? 0.22 : 0.56,
          delay: !isReduced && transitioning ? 0.04 : 0,
          ease: EASE,
        }}
        className="pointer-events-none absolute inset-0 bg-[#F8F7F3]"
      >
        {/* Layer 0a: Exact CIPHER welcome tonal foundation */}
        <div className="cipher-arch-tone-welcome absolute inset-0" />

        {/* Layer 0b: Existing tactile warm paper-stone surface grain */}
        <img
          src={paperStoneGrainImg}
          alt=""
          className="absolute inset-0 h-full w-full object-cover opacity-[0.38] mix-blend-multiply"
        />

        {/* Layer 1: Gradual reveal of the exact 56px 45-degree Jaali architectural diamond lattice */}
        <motion.div
          initial={isReduced ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: isReduced ? 0 : 0.5, ease: EASE }}
          className="cipher-arch-lattice-mask-welcome absolute inset-0"
        >
          <div className="absolute inset-0" style={JAALI_LATTICE_MASK_STYLE}>
            <div className="absolute inset-0 bg-[#A88248] opacity-[0.34]" />

            {/* Scene 01 subtle horizontal antique-brass illumination travelling across the Jaali lattice */}
            {!isReduced && !sweepCleaned && (
              <div
                className="cipher-bir-arrival-sweep absolute inset-y-0 left-0"
                style={{
                  width: '46%',
                  minWidth: 300,
                  maxWidth: 740,
                  background:
                    'linear-gradient(102deg, transparent 0%, rgba(179,139,82,0.32) 28%, rgba(216,189,145,0.92) 50%, rgba(179,139,82,0.32) 72%, transparent 100%)',
                }}
              />
            )}
          </div>
        </motion.div>

        {/* Subtle ambient warm antique-brass horizontal veil during Scene 01 arrival */}
        {!isReduced && !sweepCleaned && (
          <div
            className="cipher-bir-arrival-sweep absolute inset-y-0 left-0"
            style={{
              width: '50%',
              minWidth: 320,
              maxWidth: 780,
              background:
                'radial-gradient(ellipse 68% 48% at 50% 48%, rgba(179,139,82,0.09) 0%, rgba(233,223,205,0.05) 48%, transparent 78%)',
            }}
          />
        )}

        {/* Layer 2: Warm peripheral stone depth enclosure */}
        <div className="cipher-arch-depth-perimeter absolute inset-0" />
      </motion.div>

      {/* =====================================================================
       * FOREGROUND COMPOSITION — Centered Fingerprint Emblem + CIPHER Wordmark
       * Responsive across 320px–1440px+ and short viewports without clipping
       * =================================================================== */}
      <div
        className="relative z-10 flex w-full max-w-[680px] flex-col items-center justify-center px-5 sm:px-8"
        style={{
          paddingTop: 'max(1.25rem, env(safe-area-inset-top, 0px))',
          paddingBottom: 'max(3.5rem, calc(env(safe-area-inset-bottom, 0px) + 2.75rem))',
        }}
      >
        {/* SCENE 02, 03, 05, 06 — Exact CIPHER Oval Architectural Fingerprint Emblem */}
        <motion.div
          initial={isReduced ? false : { y: 12, scale: 1, opacity: 1 }}
          animate={
            isReduced
              ? { y: 0, scale: 1, opacity: 1 }
              : transitioning
              ? { y: -4, scale: 0.86, opacity: 0 }
              : { y: wordmarkStage ? 0 : 12, scale: 1, opacity: 1 }
          }
          transition={{
            duration: isReduced ? 0 : transitioning ? 0.52 : 0.54,
            ease: EASE,
          }}
          style={{
            width: 'clamp(152px, min(46vw, 35svh), 276px)',
            aspectRatio: '400 / 420',
          }}
          className="relative flex shrink-0 items-center justify-center"
        >
          <svg
            ref={svgRef}
            viewBox="0 0 400 420"
            role="img"
            aria-label="CIPHER architectural fingerprint emblem"
            className="h-full w-full overflow-visible drop-shadow-[0_22px_42px_rgba(23,40,62,0.11)]"
            fill="none"
          >
            <defs>
              <clipPath id={padClipId}>
                <ellipse cx="200" cy="210" rx="131" ry="161" />
              </clipPath>

              <radialGradient id={domeGradId} cx="46%" cy="38%" r="64%">
                <stop offset="0%" stopColor="#FFFDF8" />
                <stop offset="58%" stopColor="#F6F1E7" />
                <stop offset="100%" stopColor="#E9DFCD" />
              </radialGradient>

              {/* Scene 03 (1800–2400ms): Travelling antique-brass ridge illumination gradient
                   Uses userSpaceOnUse coordinates sweeping x=[-90..35] -> [395..520] across pad x=[69..331] */}
              {!isReduced && !sweepCleaned && (
                <linearGradient
                  id={sweepStrokeGradId}
                  gradientUnits="userSpaceOnUse"
                  x1="-110"
                  y1="190"
                  x2="25"
                  y2="225"
                >
                  <stop offset="0%" stopColor="#B38B52" stopOpacity="0" />
                  <stop offset="22%" stopColor="#B38B52" stopOpacity="0.72" />
                  <stop offset="50%" stopColor="#F6F1E7" stopOpacity="1" />
                  <stop offset="62%" stopColor="#D8BD91" stopOpacity="0.96" />
                  <stop offset="82%" stopColor="#B38B52" stopOpacity="0.68" />
                  <stop offset="100%" stopColor="#B38B52" stopOpacity="0" />
                  <animate
                    attributeName="x1"
                    values="-110;390"
                    begin="1.8s"
                    dur="0.6s"
                    calcMode="spline"
                    keyTimes="0;1"
                    keySplines="0.33 0 0.2 1"
                    fill="freeze"
                  />
                  <animate
                    attributeName="x2"
                    values="25;525"
                    begin="1.8s"
                    dur="0.6s"
                    calcMode="spline"
                    keyTimes="0;1"
                    keySplines="0.33 0 0.2 1"
                    fill="freeze"
                  />
                </linearGradient>
              )}

              <linearGradient id={sheenGradId} x1="0" y1="0" x2="1" y2="0">
                <stop offset="0%" stopColor="#B38B52" stopOpacity="0" />
                <stop offset="38%" stopColor="#E9DFCD" stopOpacity="0.55" />
                <stop offset="52%" stopColor="#FFFDF8" stopOpacity="0.88" />
                <stop offset="66%" stopColor="#B38B52" stopOpacity="0.5" />
                <stop offset="100%" stopColor="#B38B52" stopOpacity="0" />
              </linearGradient>
            </defs>

            {/* 1. Sandstone outer plinth & antique brass rim */}
            <ellipse
              cx="200"
              cy="210"
              rx="154"
              ry="184"
              fill="#E9DFCD"
              className={isReduced ? undefined : 'cipher-bir-fill-anim'}
              style={
                isReduced
                  ? undefined
                  : ({
                      animationDuration: '460ms',
                      animationDelay: '500ms',
                      '--cipher-target-alpha': 1,
                    } as React.CSSProperties)
              }
            />
            <ellipse
              cx="200"
              cy="210"
              rx="154"
              ry="184"
              stroke="#B38B52"
              strokeWidth="1.5"
              pathLength={1}
              className={isReduced ? undefined : 'cipher-bir-ring-anim'}
              style={
                isReduced
                  ? undefined
                  : { animationDuration: '520ms', animationDelay: '500ms' }
              }
            />

            {/* 2. Institutional navy backing & champagne-brass outer bezel */}
            <ellipse
              cx="200"
              cy="210"
              rx="146"
              ry="176"
              fill="#17283E"
              className={isReduced ? undefined : 'cipher-bir-fill-anim'}
              style={
                isReduced
                  ? undefined
                  : ({
                      animationDuration: '440ms',
                      animationDelay: '540ms',
                      '--cipher-target-alpha': 1,
                    } as React.CSSProperties)
              }
            />
            <ellipse
              cx="200"
              cy="210"
              rx="146"
              ry="176"
              stroke="#D8BD91"
              strokeWidth="2.1"
              pathLength={1}
              className={isReduced ? undefined : 'cipher-bir-ring-anim'}
              style={
                isReduced
                  ? undefined
                  : { animationDuration: '500ms', animationDelay: '540ms' }
              }
            />

            {/* 24 radial antique-brass calibration ticks */}
            <g
              className={isReduced ? undefined : 'cipher-bir-fill-anim'}
              style={
                isReduced
                  ? undefined
                  : ({
                      animationDuration: '400ms',
                      animationDelay: '660ms',
                      '--cipher-target-alpha': 1,
                    } as React.CSSProperties)
              }
            >
              {ticks.map((t, idx) => (
                <line
                  key={idx}
                  x1={t.x1}
                  y1={t.y1}
                  x2={t.x2}
                  y2={t.y2}
                  stroke={t.major ? '#E9DFCD' : '#B38B52'}
                  strokeOpacity={t.major ? 0.92 : 0.72}
                  strokeWidth={t.major ? 1.45 : 0.95}
                  strokeLinecap="round"
                />
              ))}
            </g>

            {/* 3. Warm ivory sculpted center pad & inner antique-brass bezel */}
            <ellipse
              cx="200"
              cy="210"
              rx="134"
              ry="164"
              fill={`url(#${domeGradId})`}
              className={isReduced ? undefined : 'cipher-bir-fill-anim'}
              style={
                isReduced
                  ? undefined
                  : ({
                      animationDuration: '420ms',
                      animationDelay: '520ms',
                      '--cipher-target-alpha': 1,
                    } as React.CSSProperties)
              }
            />
            <ellipse
              cx="200"
              cy="210"
              rx="134"
              ry="164"
              stroke="#B38B52"
              strokeWidth="1.6"
              pathLength={1}
              className={isReduced ? undefined : 'cipher-bir-ring-anim'}
              style={
                isReduced
                  ? undefined
                  : { animationDuration: '480ms', animationDelay: '530ms' }
              }
            />

            {/* Architectural datum crosshairs */}
            <g
              className={isReduced ? undefined : 'cipher-bir-fill-anim'}
              style={
                isReduced
                  ? undefined
                  : ({
                      animationDuration: '380ms',
                      animationDelay: '560ms',
                      '--cipher-target-alpha': 1,
                    } as React.CSSProperties)
              }
            >
              <line x1="200" y1="54" x2="200" y2="366" stroke="#E4DDD0" strokeWidth="1" />
              <line
                x1="74"
                y1="210"
                x2="326"
                y2="210"
                stroke="#E4DDD0"
                strokeWidth="0.9"
                strokeDasharray="3 4"
              />
            </g>

            {/* 4. SCENE 02 (500–1800ms) — Exact CIPHER fingerprint ridges drawn inner-to-outer */}
            <g clipPath={`url(#${padClipId})`}>
              {ridges.map((r) => (
                <path
                  key={r.id}
                  d={r.d}
                  stroke={r.isBrassAccent ? '#B38B52' : '#17283E'}
                  strokeWidth={r.strokeWidth}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeOpacity={isReduced ? r.strokeOpacity : undefined}
                  pathLength={1}
                  className={isReduced ? undefined : 'cipher-bir-ridge-anim'}
                  style={
                    isReduced
                      ? undefined
                      : ({
                          animationDelay: `${r.drawDelayMs}ms`,
                          animationDuration: `${r.drawDurationMs}ms`,
                          '--cipher-ridge-alpha': r.strokeOpacity,
                        } as React.CSSProperties)
                  }
                />
              ))}
            </g>

            {/* 5. SCENE 03 (1800–2400ms) — Narrow antique-brass highlight sweeping left-to-right;
                 removed cleanly in Scene 05 (`sweepCleaned`) */}
            {!isReduced && !sweepCleaned && (
              <>
                {/* Subtle ivory pad & inner bezel surface sheen */}
                <g clipPath={`url(#${padClipId})`}>
                  <g transform="rotate(11 200 210)">
                    <rect
                      className="cipher-bir-dome-sheen"
                      x="-130"
                      y="-30"
                      width="104"
                      height="480"
                      fill={`url(#${sheenGradId})`}
                    />
                  </g>
                </g>

                {/* Vector-masked ridge specular catch: selected ridges catch the passing brass light */}
                <g clipPath={`url(#${padClipId})`}>
                  {illuminatedRidges.map((r) => (
                    <path
                      key={`lit-${r.id}`}
                      d={r.d}
                      stroke={`url(#${sweepStrokeGradId})`}
                      strokeWidth={r.strokeWidth + 0.35}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  ))}
                </g>

                {/* Inner brass bezel specular catch synchronized with the light band */}
                <ellipse
                  cx="200"
                  cy="210"
                  rx="134"
                  ry="164"
                  stroke={`url(#${sweepStrokeGradId})`}
                  strokeWidth="2.2"
                />
              </>
            )}
          </svg>
        </motion.div>

        {/* ===================================================================
         * SCENE 04 (2400–3100ms), SCENE 05 (3100–3600ms), SCENE 06 (3600–4200ms)
         * Existing CIPHER wordmark treatment, subtitle, and tagline
         * ================================================================= */}
        <div className="mt-4 sm:mt-6 [@media(max-height:700px)]:mt-3 flex flex-col items-center text-center">
          {/* Primary CIPHER Wordmark */}
          <motion.div
            initial={isReduced ? false : { opacity: 0, y: 10 }}
            animate={
              isReduced
                ? { opacity: 1, y: 0 }
                : transitioning
                ? { opacity: 0, y: -6 }
                : wordmarkStage
                ? { opacity: 1, y: 0 }
                : { opacity: 0, y: 10 }
            }
            transition={{
              duration: isReduced ? 0 : transitioning ? 0.28 : 0.46,
              delay: 0,
              ease: EASE,
            }}
          >
            <span className="font-brand block pl-[0.18em] text-[22px] sm:text-[27px] lg:text-[30px] font-extrabold leading-none tracking-[0.18em] text-[#17283E]">
              CIPHER
            </span>
          </motion.div>

          {/* Supporting Sovereign Intelligence Descriptor + Subtle Antique-Brass Architectural Detail */}
          <motion.div
            initial={isReduced ? false : { opacity: 0, y: 9 }}
            animate={
              isReduced
                ? { opacity: 1, y: 0 }
                : transitioning
                ? { opacity: 0, y: -5 }
                : wordmarkStage
                ? { opacity: 1, y: 0 }
                : { opacity: 0, y: 9 }
            }
            transition={{
              duration: isReduced ? 0 : transitioning ? 0.26 : 0.44,
              delay: !isReduced && !transitioning && wordmarkStage ? 0.13 : 0,
              ease: EASE,
            }}
            className="mt-2 sm:mt-2.5 flex items-center justify-center gap-2 sm:gap-3"
          >
            <span
              aria-hidden="true"
              className="hidden min-[360px]:inline-block h-px w-5 sm:w-8 bg-[#D8BD91]"
            />
            <span
              aria-hidden="true"
              className="hidden min-[360px]:inline-block h-1.5 w-1.5 rotate-45 border border-[#B38B52]"
            />
            <span className="font-mono pl-[0.18em] sm:pl-[0.24em] text-[10px] sm:text-[11px] font-medium uppercase tracking-[0.18em] sm:tracking-[0.24em] text-[#8A6836]">
              SOVEREIGN INTELLIGENCE
            </span>
            <span
              aria-hidden="true"
              className="hidden min-[360px]:inline-block h-1.5 w-1.5 rotate-45 border border-[#B38B52]"
            />
            <span
              aria-hidden="true"
              className="hidden min-[360px]:inline-block h-px w-5 sm:w-8 bg-[#D8BD91]"
            />
          </motion.div>

          {/* Tagline */}
          <motion.p
            initial={isReduced ? false : { opacity: 0, y: 8 }}
            animate={
              isReduced
                ? { opacity: 1, y: 0 }
                : transitioning
                ? { opacity: 0, y: -4 }
                : wordmarkStage
                ? { opacity: 1, y: 0 }
                : { opacity: 0, y: 8 }
            }
            transition={{
              duration: isReduced ? 0 : transitioning ? 0.24 : 0.42,
              delay: !isReduced && !transitioning && wordmarkStage ? 0.27 : 0,
              ease: EASE,
            }}
            className="mt-2 sm:mt-2.5 max-w-[276px] min-[460px]:max-w-none text-[12px] sm:text-[13.5px] font-medium leading-[1.55] text-[#697586]"
          >
            Human-centred. Intelligence-driven. Resolution-focused.
          </motion.p>
        </div>
      </div>

      {/* =====================================================================
       * DISCREET ACCESSIBLE SKIP CONTROL (Lower-Right with Safe-Area Insets)
       * =================================================================== */}
      {!transitioning && (
        <motion.button
          type="button"
          onClick={handleSkip}
          initial={isReduced ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: isReduced ? 0 : 0.3, delay: isReduced ? 0 : 0.14, ease: EASE }}
          style={{
            right: 'max(1rem, calc(env(safe-area-inset-right, 0px) + 1rem))',
            bottom: 'max(1rem, calc(env(safe-area-inset-bottom, 0px) + 1rem))',
          }}
          className="fixed z-20 inline-flex min-h-[44px] items-center gap-1.5 rounded-xl border border-[#E8E4DC] bg-[#F8F7F3]/90 px-3.5 py-2 text-[12px] font-medium tracking-[0.03em] text-[#697586] backdrop-blur-xs transition-colors hover:border-[#D8BD91] hover:bg-white hover:text-[#17283E] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#17283E]"
        >
          <span>Skip intro</span>
          <svg
            width="13"
            height="13"
            viewBox="0 0 16 16"
            fill="none"
            aria-hidden="true"
            className="shrink-0 text-[#B38B52]"
          >
            <path
              d="M6 3.5L10.5 8L6 12.5"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </motion.button>
      )}
    </motion.div>
  );
};
