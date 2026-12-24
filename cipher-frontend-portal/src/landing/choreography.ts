import { useEffect, useRef } from 'react';
import { MotionValue, useMotionValue, useReducedMotion } from 'motion/react';
import { CHAPTERS, ChapterId } from './copy';
import { useIsDesktop } from './primitives';

export interface ChapterPose {
  x: 'hero-anchor' | number;
  y: 'hero-anchor' | number;
  depthZ: number;
  rotX: number;
  rotY: number;
  rotZ: number;
  scaleMul: number;
  cameraZ: number;
  tierSpread: number;
  conduitReveal: number;
  extReveal: number;
  glow: number;
  prominence: number;
  beaconWeight: number;
}

export interface ChapterKeyframe {
  desktop: ChapterPose;
  mobile: ChapterPose;
  tone: 'ivory' | 'stone';
}

export interface ResolvedPose {
  x: number;
  y: number;
  depthZ: number;
  rotX: number;
  rotY: number;
  rotZ: number;
  scaleMul: number;
  cameraZ: number;
  tierSpread: number;
  conduitReveal: number;
  extReveal: number;
  glow: number;
  prominence: number;
  beaconWeight: number;
}

/**
 * Spatial choreography across all 8 CIPHER landing chapters (Option B: Dynamic Foreground & Background).
 * Measured dynamically against actual DOM chapter boundaries on desktop & mobile.
 */
export const CHAPTER_KEYFRAMES: Record<ChapterId, ChapterKeyframe> = {
  home: {
    tone: 'ivory',
    desktop: {
      x: 'hero-anchor',
      y: 'hero-anchor',
      depthZ: 0.15,
      rotX: 0.07,
      rotY: -0.32,
      rotZ: 0,
      scaleMul: 1.18,
      cameraZ: 7.45,
      tierSpread: 0,
      conduitReveal: 0,
      extReveal: 0,
      glow: 0.34,
      prominence: 1,
      beaconWeight: 0,
    },
    mobile: {
      x: 'hero-anchor',
      y: 'hero-anchor',
      depthZ: 0.05,
      rotX: 0.06,
      rotY: -0.24,
      rotZ: 0,
      scaleMul: 1.06,
      cameraZ: 7.55,
      tierSpread: 0,
      conduitReveal: 0,
      extReveal: 0,
      glow: 0.32,
      prominence: 1,
      beaconWeight: 0,
    },
  },
  problem: {
    tone: 'stone',
    desktop: {
      x: 2.1,
      y: -0.02,
      depthZ: -2.05,
      rotX: 0.05,
      rotY: -0.44,
      rotZ: -0.04,
      scaleMul: 1.08,
      cameraZ: 7.6,
      tierSpread: 0,
      conduitReveal: 0,
      extReveal: 0,
      glow: 0.22,
      prominence: 0.22,
      beaconWeight: 0,
    },
    mobile: {
      x: 1.1,
      y: -0.04,
      depthZ: -1.8,
      rotX: 0.08,
      rotY: -0.34,
      rotZ: -0.03,
      scaleMul: 0.85,
      cameraZ: 7.55,
      tierSpread: 0,
      conduitReveal: 0,
      extReveal: 0,
      glow: 0.18,
      prominence: 0.05,
      beaconWeight: 0,
    },
  },
  intake: {
    tone: 'ivory',
    desktop: {
      x: -9.4,
      y: -0.08,
      depthZ: -2.6,
      rotX: 0.06,
      rotY: 0.52,
      rotZ: 0.08,
      scaleMul: 0.85,
      cameraZ: 7.55,
      tierSpread: 0,
      conduitReveal: 0,
      extReveal: 0,
      glow: 0.18,
      prominence: 0,
      beaconWeight: 0,
    },
    mobile: {
      x: -5.2,
      y: -0.04,
      depthZ: -2.2,
      rotX: 0.08,
      rotY: 0.4,
      rotZ: 0.06,
      scaleMul: 0.65,
      cameraZ: 7.55,
      tierSpread: 0,
      conduitReveal: 0,
      extReveal: 0,
      glow: 0.16,
      prominence: 0,
      beaconWeight: 0,
    },
  },
  intelligence: {
    tone: 'ivory',
    desktop: {
      x: -8.6,
      y: -0.06,
      depthZ: -2.6,
      scaleMul: 0.76,
      rotX: 0.08,
      rotY: 0.28,
      rotZ: -0.04,
      cameraZ: 7.45,
      tierSpread: 0,
      conduitReveal: 0,
      extReveal: 0,
      glow: 0.2,
      prominence: 0,
      beaconWeight: 0,
    },
    mobile: {
      x: -3.2,
      y: -0.1,
      depthZ: -2.0,
      scaleMul: 0.54,
      rotX: 0.08,
      rotY: 0.24,
      rotZ: -0.04,
      cameraZ: 7.45,
      tierSpread: 0,
      conduitReveal: 0,
      extReveal: 0,
      glow: 0.2,
      prominence: 0,
      beaconWeight: 0,
    },
  },
  evidence: {
    tone: 'stone',
    desktop: {
      x: 9.6,
      y: 0.04,
      depthZ: -2.4,
      rotX: -0.06,
      rotY: -0.42,
      rotZ: -0.06,
      scaleMul: 0.78,
      cameraZ: 7.65,
      tierSpread: 0,
      conduitReveal: 0,
      extReveal: 0,
      glow: 0.16,
      prominence: 0,
      beaconWeight: 0,
    },
    mobile: {
      x: 5.2,
      y: 0.06,
      depthZ: -2.2,
      rotX: -0.05,
      rotY: -0.3,
      rotZ: -0.04,
      scaleMul: 0.56,
      cameraZ: 7.65,
      tierSpread: 0,
      conduitReveal: 0,
      extReveal: 0,
      glow: 0.14,
      prominence: 0,
      beaconWeight: 0,
    },
  },
  routing: {
    tone: 'ivory',
    desktop: {
      x: -9.8,
      y: 0.04,
      depthZ: -2.8,
      rotX: 0.08,
      rotY: -0.26,
      rotZ: 0.02,
      scaleMul: 0.72,
      cameraZ: 7.7,
      tierSpread: 0,
      conduitReveal: 0,
      extReveal: 0,
      glow: 0.14,
      prominence: 0,
      beaconWeight: 0,
    },
    mobile: {
      x: -5.4,
      y: 0.04,
      depthZ: -2.4,
      rotX: 0.06,
      rotY: -0.2,
      rotZ: 0.02,
      scaleMul: 0.55,
      cameraZ: 7.7,
      tierSpread: 0,
      conduitReveal: 0,
      extReveal: 0,
      glow: 0.12,
      prominence: 0,
      beaconWeight: 0,
    },
  },
  tracking: {
    tone: 'stone',
    desktop: {
      x: 0,
      y: 0.64,
      depthZ: -1.65,
      rotX: 0.06,
      rotY: -0.22,
      rotZ: 0,
      scaleMul: 0.62,
      cameraZ: 7.4,
      tierSpread: 0,
      conduitReveal: 0,
      extReveal: 0,
      glow: 0.24,
      prominence: 0.26,
      beaconWeight: 0,
    },
    mobile: {
      x: 0,
      y: 0.22,
      depthZ: -1.8,
      rotX: 0.06,
      rotY: -0.18,
      rotZ: 0,
      scaleMul: 0.68,
      cameraZ: 7.6,
      tierSpread: 0,
      conduitReveal: 0,
      extReveal: 0,
      glow: 0.16,
      prominence: 0,
      beaconWeight: 0,
    },
  },
  mission: {
    tone: 'ivory',
    desktop: {
      x: 0,
      y: 0.46,
      depthZ: -0.2,
      rotX: 0.06,
      rotY: -0.15,
      rotZ: 0,
      scaleMul: 0.62,
      cameraZ: 7.25,
      tierSpread: 0,
      conduitReveal: 0,
      extReveal: 0,
      glow: 0.44,
      prominence: 1,
      beaconWeight: 0,
    },
    mobile: {
      x: 0,
      y: 0.22,
      depthZ: -0.65,
      rotX: 0.07,
      rotY: -0.16,
      rotZ: 0,
      scaleMul: 0.92,
      cameraZ: 7.45,
      tierSpread: 0,
      conduitReveal: 0,
      extReveal: 0,
      glow: 0.36,
      prominence: 0.16,
      beaconWeight: 0,
    },
  },
};

export interface HeroAnchorGeometry {
  viewportW: number;
  viewportH: number;
  /** Center X in viewport coordinates (px) at scrollY = 0 */
  anchorX: number;
  /** Center Y in viewport coordinates (px) at scrollY = 0 */
  anchorY: number;
  /** Height of hero stage slot (px) */
  anchorH: number;
  /** Width of hero stage slot (px) */
  anchorW: number;
}

export interface LandingChoreographyState {
  /** Global normalized document scroll progress across landing chapters (0 -> 1) */
  scrollProgress: number;
  /** Active primary chapter index (0..7) */
  chapterIndex: number;
  /** Blend factor detaching sculpture from hero anchor into world-space travel (0 -> 1) */
  heroDetach: number;
  /** Continuous interpolated target pose for Layer 2 3D sculpture */
  pose: ResolvedPose;
  /** Normalized stone tone blend (0 = ivory, 1 = stone) */
  bgTone: number;
  /** Viewport opacity for the persistent Layer 2 scene (0 -> 1) */
  sceneOpacity: number;
  /** Whether the WebGL scene should actively render frames */
  sceneActive: boolean;
  /** Whether device is below desktop breakpoint */
  mobile: boolean;
  /** Latest measured hero stage geometry */
  heroAnchor: HeroAnchorGeometry;
  /** Current boundingClientRect().top of #home (0 at scroll top) */
  heroTopPx: number;
  /** Upward pixel offset as Footer enters bottom of viewport so Ch08 emblem rises with DOM */
  footerLiftPx: number;
  /** Active contextual stratum index highlighted on the sculpture (0 | 1 | 2 | null) */
  activeSignal: number | null;
}

interface ChapterBound {
  id: ChapterId;
  top: number;
  height: number;
  holdStart: number;
  holdEnd: number;
}

const clamp01 = (v: number) => Math.max(0, Math.min(1, v));
const smoothstep = (t: number) => {
  const c = clamp01(t);
  return c * c * (3 - 2 * c);
};
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

function resolveNumericPose(p: ChapterPose, fallbackX: number, fallbackY: number): ResolvedPose {
  return {
    x: p.x === 'hero-anchor' ? fallbackX : p.x,
    y: p.y === 'hero-anchor' ? fallbackY : p.y,
    depthZ: p.depthZ,
    rotX: p.rotX,
    rotY: p.rotY,
    rotZ: p.rotZ,
    scaleMul: p.scaleMul,
    cameraZ: p.cameraZ,
    tierSpread: p.tierSpread,
    conduitReveal: p.conduitReveal,
    extReveal: p.extReveal,
    glow: p.glow,
    prominence: p.prominence,
    beaconWeight: p.beaconWeight,
  };
}

function interpolatePose(a: ResolvedPose, b: ResolvedPose, t: number): ResolvedPose {
  return {
    x: lerp(a.x, b.x, t),
    y: lerp(a.y, b.y, t),
    depthZ: lerp(a.depthZ, b.depthZ, t),
    rotX: lerp(a.rotX, b.rotX, t),
    rotY: lerp(a.rotY, b.rotY, t),
    rotZ: lerp(a.rotZ, b.rotZ, t),
    scaleMul: lerp(a.scaleMul, b.scaleMul, t),
    cameraZ: lerp(a.cameraZ, b.cameraZ, t),
    tierSpread: lerp(a.tierSpread, b.tierSpread, t),
    conduitReveal: lerp(a.conduitReveal, b.conduitReveal, t),
    extReveal: lerp(a.extReveal, b.extReveal, t),
    glow: lerp(a.glow, b.glow, t),
    prominence: lerp(a.prominence, b.prominence, t),
    beaconWeight: lerp(a.beaconWeight, b.beaconWeight, t),
  };
}

/**
 * Smooth recession of the hero emblem behind Chapter 02 ("The Weight of Silence").
 * Keeps the sculpture subtle and unobtrusive behind the typographic questions and voice wave.
 */
function computeProblemStagePose(p2: number, base: ResolvedPose): ResolvedPose {
  const c = clamp01(p2);
  const drift = smoothstep((c - 0.08) / 0.8);

  return {
    ...base,
    x: lerp(base.x, 3.2, drift),
    depthZ: lerp(base.depthZ, -2.75, drift),
    rotX: lerp(base.rotX, 0.05, drift),
    rotY: lerp(base.rotY, -0.22, drift),
    rotZ: lerp(base.rotZ, 0.02, drift),
    scaleMul: lerp(base.scaleMul, 0.88, drift),
    prominence: lerp(base.prominence, 0.05, drift),
    glow: lerp(base.glow, 0.18, drift),
    tierSpread: 0,
    conduitReveal: 0,
    extReveal: 0,
  };
}

export function useLandingChoreography(
  heroSectionRef: React.RefObject<HTMLElement | null>,
  heroStageRef: React.RefObject<HTMLDivElement | null>
) {
  const reduce = Boolean(useReducedMotion());
  const desktop = useIsDesktop();
  const mobile = !desktop;

  const scrollProgressMV: MotionValue<number> = useMotionValue(0);
  const bgToneMV: MotionValue<number> = useMotionValue(0);
  const sceneOpacityMV: MotionValue<number> = useMotionValue(reduce ? 0 : 1);
  const heroDetachMV: MotionValue<number> = useMotionValue(0);
  const heroTopPxMV: MotionValue<number> = useMotionValue(0);

  const boundsRef = useRef<ChapterBound[]>([]);
  const footerTopRef = useRef<number>(99999);

  const initialPose = resolveNumericPose(CHAPTER_KEYFRAMES.home[mobile ? 'mobile' : 'desktop'], 0, 0);

  const stateRef = useRef<LandingChoreographyState>({
    scrollProgress: 0,
    chapterIndex: 0,
    heroDetach: 0,
    pose: initialPose,
    bgTone: 0,
    sceneOpacity: reduce ? 0 : 1,
    sceneActive: !reduce,
    mobile,
    heroAnchor: {
      viewportW: typeof window !== 'undefined' ? window.innerWidth : 1440,
      viewportH: typeof window !== 'undefined' ? window.innerHeight : 900,
      anchorX: typeof window !== 'undefined' ? window.innerWidth * 0.72 : 1036,
      anchorY: typeof window !== 'undefined' ? window.innerHeight * 0.42 : 378,
      anchorH: 400,
      anchorW: 680,
    },
    heroTopPx: 0,
    footerLiftPx: 0,
    activeSignal: 0,
  });

  stateRef.current.mobile = mobile;

  useEffect(() => {
    const measureLayout = () => {
      const vw = window.innerWidth || 1440;
      const vh = window.innerHeight || 900;
      const scrollY = window.scrollY || window.pageYOffset || 0;

      // Measure scroll-invariant #hero-stage offset relative to #home top
      const stage = heroStageRef.current;
      const heroEl = heroSectionRef.current;
      if (stage && heroEl) {
        const sr = stage.getBoundingClientRect();
        const hr = heroEl.getBoundingClientRect();
        stateRef.current.heroAnchor = {
          viewportW: vw,
          viewportH: vh,
          anchorX: sr.left + sr.width / 2,
          anchorY: sr.top - hr.top + sr.height / 2,
          anchorH: sr.height || 360,
          anchorW: sr.width || vw * 0.5,
        };
      }

      // Measure actual chapter boundaries in document Y coordinates
      const nextBounds: ChapterBound[] = [];
      for (let i = 0; i < CHAPTERS.length; i++) {
        const id = CHAPTERS[i].id;
        const el = document.getElementById(id);
        if (!el) continue;
        const rect = el.getBoundingClientRect();
        const top = rect.top + scrollY;
        const height = Math.max(1, el.offsetHeight || rect.height);
        if (id === 'home') {
          nextBounds.push({
            id,
            top,
            height,
            holdStart: top,
            holdEnd: top,
          });
        } else if (desktop && !reduce) {
          // Sticky chapter: holds while sticky viewport travels (height - vh)
          const dwell = Math.max(0, height - vh);
          nextBounds.push({
            id,
            top,
            height,
            holdStart: top + Math.min(vh * 0.08, dwell * 0.12),
            holdEnd: top + dwell * 0.84,
          });
        } else {
          // Stacked chapter (mobile / reduced motion)
          nextBounds.push({
            id,
            top,
            height,
            holdStart: top,
            holdEnd: top + height * 0.35,
          });
        }
      }
      boundsRef.current = nextBounds;

      const footerEl = document.querySelector('footer');
      if (footerEl) {
        footerTopRef.current = footerEl.getBoundingClientRect().top + scrollY;
      }
    };

    const updateScroll = () => {
      const vh = window.innerHeight || 900;
      const scrollY = window.scrollY || window.pageYOffset || 0;
      const heroEl = heroSectionRef.current;
      stateRef.current.heroTopPx = heroEl ? heroEl.getBoundingClientRect().top : -scrollY;

      const bounds = boundsRef.current;
      if (bounds.length === 0) return;

      const isMob = !desktop;
      const maxScroll = Math.max(1, bounds[bounds.length - 1].top + bounds[bounds.length - 1].height - vh);
      const docProgress = clamp01(scrollY / maxScroll);

      // Compute continuous piecewise interpolation across measured chapter hold windows & transitions
      let fromIdx = 0;
      let toIdx = 0;
      let t = 0;

      if (scrollY <= bounds[0].holdEnd) {
        fromIdx = 0;
        toIdx = 0;
        t = 0;
      } else if (scrollY >= bounds[bounds.length - 1].holdEnd) {
        const last = bounds.length - 1;
        fromIdx = last;
        toIdx = last;
        t = 0;
      } else {
        for (let i = 0; i < bounds.length; i++) {
          const cur = bounds[i];
          const next = bounds[i + 1];

          // Subtle intra-chapter drift while holding inside sticky chapter i (> 0)
          if (scrollY >= cur.holdStart && scrollY <= cur.holdEnd) {
            fromIdx = i;
            toIdx = Math.min(bounds.length - 1, i + 1);
            const dwellSpan = Math.max(1, cur.holdEnd - cur.holdStart);
            // Gentle 12% anticipation glide across the sticky dwell so sculpture feels alive
            t = smoothstep((scrollY - cur.holdStart) / dwellSpan) * 0.14;
            break;
          }

          // Smooth transition between cur.holdEnd and next.holdStart
          if (next && scrollY > cur.holdEnd && scrollY < next.holdStart) {
            fromIdx = i;
            toIdx = i + 1;
            const span = Math.max(1, next.holdStart - cur.holdEnd);
            const raw = clamp01((scrollY - cur.holdEnd) / span);
            const base = i === 0 ? 0 : 0.14;
            t = base + (1 - base) * smoothstep(raw);
            break;
          }
        }
      }

      const fromDef = CHAPTER_KEYFRAMES[bounds[fromIdx].id];
      const toDef = CHAPTER_KEYFRAMES[bounds[toIdx].id];
      let fromPose = resolveNumericPose(fromDef[isMob ? 'mobile' : 'desktop'], 0, 0);
      let toPose = resolveNumericPose(toDef[isMob ? 'mobile' : 'desktop'], 0, 0);
      let pose: ResolvedPose;

      const problemBound = bounds[1];

      if (!isMob && !reduce && problemBound?.id === 'problem') {
        const problemSpan = Math.max(1, problemBound.height - vh);
        const problemBase = resolveNumericPose(CHAPTER_KEYFRAMES.problem.desktop, 0, 0);
        const p2AtHoldStart = clamp01((problemBound.holdStart - problemBound.top) / problemSpan);
        const p2AtHoldEnd = clamp01((problemBound.holdEnd - problemBound.top) / problemSpan);

        if (fromIdx === 1 && toIdx === 2 && scrollY >= problemBound.holdStart && scrollY <= problemBound.holdEnd) {
          const p2 = clamp01((scrollY - problemBound.top) / problemSpan);
          pose = computeProblemStagePose(p2, problemBase);
        } else {
          if (toIdx === 1) {
            toPose = computeProblemStagePose(p2AtHoldStart, problemBase);
          }
          if (fromIdx === 1) {
            fromPose = computeProblemStagePose(p2AtHoldEnd, problemBase);
            if (toIdx === 2 && scrollY > problemBound.holdEnd) {
              const span = Math.max(1, bounds[2].holdStart - problemBound.holdEnd);
              t = smoothstep(clamp01((scrollY - problemBound.holdEnd) / span));
            }
          }
          pose = interpolatePose(fromPose, toPose, t);
        }
      } else {
        pose = interpolatePose(fromPose, toPose, t);
      }

      const fromTone = fromDef.tone === 'stone' ? 1 : 0;
      const toTone = toDef.tone === 'stone' ? 1 : 0;
      const bgTone = lerp(fromTone, toTone, t);

      // Hero detach drives seamless transition from hero anchor pixels -> Chapter 02 world coords
      const problemTop = bounds[1]?.top ?? vh;
      const heroDetach = smoothstep(scrollY / Math.max(1, problemTop * 0.92));

      // Lock Ch08 upward travel cleanly with Footer approach so emblem never slides behind text
      const footerDist = footerTopRef.current - scrollY;
      const footerLiftPx = footerDist < vh ? Math.max(0, vh - footerDist) : 0;
      const footerFade =
        footerDist < vh * 0.72 ? clamp01((footerDist - vh * 0.22) / (vh * 0.5)) : 1;
      const opacity = reduce ? 0 : clamp01(pose.prominence * footerFade);
      const active = !reduce && opacity > 0.015;
      const chapterIdx = t > 0.5 ? toIdx : fromIdx;
      const heroTopPx = heroEl ? heroEl.getBoundingClientRect().top : -scrollY;

      // Subtle scroll-linked stratum highlight aligned with Chapter 01 Intelligence Imprint emphasis
      const activeSignal =
        chapterIdx <= 1 && heroDetach < 0.92
          ? heroDetach < 0.34
            ? 0
            : heroDetach < 0.68
            ? 1
            : 2
          : null;

      stateRef.current.scrollProgress = docProgress;
      stateRef.current.chapterIndex = chapterIdx;
      stateRef.current.heroDetach = heroDetach;
      stateRef.current.pose = pose;
      stateRef.current.bgTone = bgTone;
      stateRef.current.sceneOpacity = opacity;
      stateRef.current.sceneActive = active;
      stateRef.current.heroTopPx = heroTopPx;
      stateRef.current.footerLiftPx = footerLiftPx;
      stateRef.current.activeSignal = activeSignal;

      scrollProgressMV.set(docProgress);
      bgToneMV.set(bgTone);
      sceneOpacityMV.set(opacity);
      heroDetachMV.set(heroDetach);
      heroTopPxMV.set(heroTopPx);
    };

    let raf = 0;
    const onScroll = () => {
      if (!raf) {
        raf = requestAnimationFrame(() => {
          raf = 0;
          updateScroll();
        });
      }
    };

    const onResize = () => {
      measureLayout();
      updateScroll();
      requestAnimationFrame(() => {
        measureLayout();
        updateScroll();
      });
    };

    measureLayout();
    updateScroll();
    const rafInit = requestAnimationFrame(() => {
      measureLayout();
      updateScroll();
    });

    const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(onResize) : null;
    if (ro && heroStageRef.current) ro.observe(heroStageRef.current);
    const mainEl = heroSectionRef.current?.parentElement;
    if (ro && mainEl) ro.observe(mainEl);

    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onResize, { passive: true });

    return () => {
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('resize', onResize);
      ro?.disconnect();
      cancelAnimationFrame(rafInit);
      if (raf) cancelAnimationFrame(raf);
    };
  }, [desktop, reduce, heroSectionRef, heroStageRef, scrollProgressMV, bgToneMV, sceneOpacityMV, heroDetachMV, heroTopPxMV]);

  return {
    stateRef,
    scrollProgressMV,
    bgToneMV,
    sceneOpacityMV,
    heroDetachMV,
    heroTopPxMV,
    desktop,
    reduce,
  };
}
