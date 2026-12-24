import React from 'react';
import { motion, MotionValue, useTransform } from 'motion/react';
import { CHAPTER_SEAMS } from '../../cinematic';

type Pt = readonly [number, number];
// Deterministic 3-segment cubic Bezier control configuration: [p0, c1, c2, p1, c3, c4, p2, c5, c6, p3]
type SplinePts = readonly [Pt, Pt, Pt, Pt, Pt, Pt, Pt, Pt, Pt, Pt];

interface StrandDef {
  id: string;
  layer: 'bg' | 'mid' | 'fg' | 'spine';
  stroke: string;
  casing: string;
  strokeWidth: number;
  baseOpacity: number;
  poseA: SplinePts; // Movement 01 — Individual trajectories matching Ch04 strandXs
  poseB: SplinePts; // Movement 02 — Coordinated interlocking braid
  poseC: SplinePts; // Movement 03 — Layered multi-ply golden ribbon centered at x=720
}

function makeSpline(xs: readonly number[], ys: readonly [number, number, number, number], curveBias = 0): SplinePts {
  const [x0, x1, x2, x3] = xs;
  const [y0, y1, y2, y3] = ys;
  const dy01 = (y1 - y0) * 0.45;
  const dy12 = (y2 - y1) * 0.46;
  const dy23 = (y3 - y2) * 0.45;

  return [
    [x0, y0],
    [x0 + (x1 - x0) * 0.16 + curveBias, y0 + dy01],
    [x1 - (x2 - x0) * 0.14 - curveBias * 0.5, y1 - dy01],
    [x1, y1],
    [x1 + (x2 - x0) * 0.14 + curveBias * 0.6, y1 + dy12],
    [x2 - (x3 - x1) * 0.14 - curveBias * 0.5, y2 - dy12],
    [x2, y2],
    [x2 + (x3 - x1) * 0.12 + curveBias * 0.4, y2 + dy23],
    [x3 - (x3 - x2) * 0.1, y3 - dy23],
    [x3, y3],
  ];
}

const Y_NODES: readonly [number, number, number, number] = [-16, 285, 610, 932];

// Top node X positions match CHAPTER_SEAMS.strandXs ([190, 315, 470, 720, 970, 1125, 1250])
const STRANDS: StrandDef[] = [
  {
    id: 's0',
    layer: 'bg',
    casing: '#9E7740',
    stroke: '#D8BD91',
    strokeWidth: 1.8,
    baseOpacity: 0.72,
    poseA: makeSpline([CHAPTER_SEAMS.strandXs[0], 130, 310, 495], Y_NODES, -44),
    poseB: makeSpline([540, 815, 625, 712], Y_NODES, -28),
    poseC: makeSpline([668, 692, 704, 712], Y_NODES, -6),
  },
  {
    id: 's1',
    layer: 'fg',
    casing: '#5E431E',
    stroke: '#9E7740',
    strokeWidth: 3.95,
    baseOpacity: 0.96,
    poseA: makeSpline([CHAPTER_SEAMS.strandXs[1], 195, 415, 600], Y_NODES, -58),
    poseB: makeSpline([575, 835, 605, 716], Y_NODES, 36),
    poseC: makeSpline([680, 704, 712, 715.2], Y_NODES, 6),
  },
  {
    id: 's2',
    layer: 'mid',
    casing: '#7A5B2F',
    stroke: '#B38B52',
    strokeWidth: 3.05,
    baseOpacity: 0.9,
    poseA: makeSpline([CHAPTER_SEAMS.strandXs[2], 545, 430, 660], Y_NODES, 44),
    poseB: makeSpline([645, 595, 835, 718], Y_NODES, -32),
    poseC: makeSpline([698, 712, 716, 717.8], Y_NODES, -4),
  },
  {
    id: 's3',
    layer: 'spine',
    casing: '#694C23',
    stroke: '#B38B52',
    strokeWidth: 4.5,
    baseOpacity: 0.98,
    poseA: makeSpline([CHAPTER_SEAMS.strandXs[3], 635, 805, 720], Y_NODES, -42),
    poseB: makeSpline([720, 668, 772, 720], Y_NODES, 24),
    poseC: makeSpline([720, 720, 720, 720], Y_NODES, 0),
  },
  {
    id: 's4',
    layer: 'mid',
    casing: '#7A5B2F',
    stroke: '#A8895E',
    strokeWidth: 3.05,
    baseOpacity: 0.9,
    poseA: makeSpline([CHAPTER_SEAMS.strandXs[4], 880, 1020, 790], Y_NODES, 46),
    poseB: makeSpline([795, 845, 605, 722], Y_NODES, 32),
    poseC: makeSpline([742, 728, 724, 722.2], Y_NODES, 4),
  },
  {
    id: 's5',
    layer: 'fg',
    casing: '#5E431E',
    stroke: '#9E7740',
    strokeWidth: 3.95,
    baseOpacity: 0.96,
    poseA: makeSpline([CHAPTER_SEAMS.strandXs[5], 1225, 1015, 855], Y_NODES, 56),
    poseB: makeSpline([865, 605, 835, 724], Y_NODES, -36),
    poseC: makeSpline([760, 736, 728, 724.8], Y_NODES, -6),
  },
  {
    id: 's6',
    layer: 'bg',
    casing: '#9E7740',
    stroke: '#D8BD91',
    strokeWidth: 1.75,
    baseOpacity: 0.72,
    poseA: makeSpline([CHAPTER_SEAMS.strandXs[6], 1315, 1150, 945], Y_NODES, 44),
    poseB: makeSpline([900, 625, 815, 728], Y_NODES, 28),
    poseC: makeSpline([772, 748, 734, 728], Y_NODES, 6),
  },
];

function smoothstep(x: number): number {
  const c = Math.max(0, Math.min(1, x));
  return c * c * (3 - 2 * c);
}

function lerpPt(a: Pt, b: Pt, t: number): Pt {
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
}

function interpolateSpline(strand: StrandDef, v: number): Pt[] {
  const tB = smoothstep((v - 0.14) / 0.34);
  const tC = smoothstep((v - 0.72) / 0.26);
  return strand.poseA.map((ptA, idx) => {
    const ab = lerpPt(ptA, strand.poseB[idx], tB);
    return lerpPt(ab, strand.poseC[idx], tC);
  });
}

function segSvgD(pts: readonly Pt[], seg: 0 | 1 | 2): string {
  const f = (n: number) => n.toFixed(1);
  if (seg === 0) {
    return `M ${f(pts[0][0])} ${f(pts[0][1])} C ${f(pts[1][0])} ${f(pts[1][1])}, ${f(pts[2][0])} ${f(pts[2][1])}, ${f(pts[3][0])} ${f(pts[3][1])}`;
  }
  if (seg === 1) {
    return `M ${f(pts[3][0])} ${f(pts[3][1])} C ${f(pts[4][0])} ${f(pts[4][1])}, ${f(pts[5][0])} ${f(pts[5][1])}, ${f(pts[6][0])} ${f(pts[6][1])}`;
  }
  return `M ${f(pts[6][0])} ${f(pts[6][1])} C ${f(pts[7][0])} ${f(pts[7][1])}, ${f(pts[8][0])} ${f(pts[8][1])}, ${f(pts[9][0])} ${f(pts[9][1])}`;
}

/**
 * Renders one braided segment with metallic-silk material depth:
 * optional warm-ivory halo collar at crossing intersections + dark brass casing +
 * brushed gold silk core + delicate specular crest highlight.
 */
const WovenSegment: React.FC<{
  strand: StrandDef;
  seg: 0 | 1 | 2;
  progress: MotionValue<number>;
  withOcclusionCollar?: boolean;
}> = ({ strand, seg, progress, withOcclusionCollar = false }) => {
  const d = useTransform(progress, (v) => segSvgD(interpolateSpline(strand, v), seg));

  const opacity = useTransform(
    progress,
    [0, 0.28, 0.64, 0.94, 1],
    strand.layer === 'bg'
      ? [strand.baseOpacity, strand.baseOpacity, 0.44, 0.34, 0.3]
      : [strand.baseOpacity, strand.baseOpacity, 0.94, 0.96, 0.98]
  );

  return (
    <motion.g style={{ opacity }}>
      {withOcclusionCollar && (
        <>
          <motion.path
            d={d}
            transform="translate(2.5 3.5)"
            fill="none"
            stroke="#3B2912"
            strokeOpacity={0.22}
            strokeWidth={strand.strokeWidth * 2.1}
            strokeLinecap="round"
          />
          <motion.path
            d={d}
            fill="none"
            stroke="#F4EFE4"
            strokeOpacity={0.94}
            strokeWidth={strand.strokeWidth * 2.35}
            strokeLinecap="round"
          />
        </>
      )}
      <motion.path
        d={d}
        fill="none"
        stroke={strand.casing}
        strokeOpacity={0.72}
        strokeWidth={strand.strokeWidth * 1.22}
        strokeLinecap="round"
      />
      <motion.path
        d={d}
        fill="none"
        stroke={strand.stroke}
        strokeWidth={strand.strokeWidth}
        strokeLinecap="round"
      />
      {strand.layer !== 'bg' && (
        <motion.path
          d={d}
          fill="none"
          stroke="#FFFDF7"
          strokeOpacity={0.72}
          strokeWidth={Math.max(0.8, strand.strokeWidth * 0.28)}
          strokeLinecap="round"
        />
      )}
    </motion.g>
  );
};

// Back-to-front alternating weave sequence creating physical over/under crossings
const WEAVE_DRAW_ORDER: { strandId: string; seg: 0 | 1 | 2; collar: boolean }[] = [
  // Background whisper strands behind everything
  { strandId: 's0', seg: 0, collar: false },
  { strandId: 's0', seg: 1, collar: false },
  { strandId: 's0', seg: 2, collar: false },
  { strandId: 's6', seg: 0, collar: false },
  { strandId: 's6', seg: 1, collar: false },
  { strandId: 's6', seg: 2, collar: false },

  // Segment 0 (Top arrival): mid underneath -> fg + spine weaving OVER
  { strandId: 's2', seg: 0, collar: false },
  { strandId: 's4', seg: 0, collar: false },
  { strandId: 's1', seg: 0, collar: true },
  { strandId: 's5', seg: 0, collar: true },
  { strandId: 's3', seg: 0, collar: true },

  // Segment 1 (Central Interlock): fg passes UNDER mid & spine weave OVER
  { strandId: 's1', seg: 1, collar: false },
  { strandId: 's5', seg: 1, collar: false },
  { strandId: 's3', seg: 1, collar: true },
  { strandId: 's2', seg: 1, collar: true },
  { strandId: 's4', seg: 1, collar: true },

  // Segment 2 (Lower Braid -> Ribbon Exit): mid passes UNDER -> spine & fg cross OVER
  { strandId: 's2', seg: 2, collar: false },
  { strandId: 's4', seg: 2, collar: false },
  { strandId: 's1', seg: 2, collar: true },
  { strandId: 's5', seg: 2, collar: true },
  { strandId: 's3', seg: 2, collar: true },
];

export const GoldenStrands: React.FC<{ progress: MotionValue<number> }> = ({ progress }) => {
  const sheenY = useTransform(progress, [0.7, 0.98], [-80, 900]);
  const sheenOpacity = useTransform(progress, [0.68, 0.78, 0.94, 1], [0, 0.92, 0.95, 0.72]);
  const ribbonGlowOpacity = useTransform(progress, [0.66, 0.85, 1], [0, 0.75, 1]);

  const byId = Object.fromEntries(STRANDS.map((s) => [s.id, s]));

  return (
    <svg
      viewBox="0 0 1440 900"
      preserveAspectRatio="xMidYMid slice"
      className="pointer-events-none absolute inset-0 z-[6] h-full w-full"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="ribbon-exit-sheen-v2" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#FFFDF7" stopOpacity="0" />
          <stop offset="50%" stopColor="#FFFDF7" stopOpacity="0.96" />
          <stop offset="100%" stopColor="#E4D7C1" stopOpacity="0" />
        </linearGradient>

        <linearGradient id="ribbon-floor-groove-v2" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#F6F1E7" stopOpacity="0" />
          <stop offset="45%" stopColor="#E4D7C1" stopOpacity="0.56" />
          <stop offset="100%" stopColor="#D8BD91" stopOpacity="0.72" />
        </linearGradient>
      </defs>

      {/* Architectural brass recess preparing the Ch06 floor inlay */}
      <motion.rect
        x="706"
        y="360"
        width="28"
        height="540"
        fill="url(#ribbon-floor-groove-v2)"
        style={{ opacity: ribbonGlowOpacity }}
      />

      {WEAVE_DRAW_ORDER.map(({ strandId, seg, collar }) => (
        <WovenSegment
          key={`${strandId}-s${seg}`}
          strand={byId[strandId]}
          seg={seg}
          progress={progress}
          withOcclusionCollar={collar}
        />
      ))}

      {/* Restrained directional metallic sheen traveling down the woven ribbon */}
      <motion.rect
        x="715.5"
        width="9"
        height="112"
        rx="4.5"
        fill="url(#ribbon-exit-sheen-v2)"
        style={{ y: sheenY, opacity: sheenOpacity }}
      />

      {/* Exact seam lock to Chapter 06 golden floor inlay at (720, 900) */}
      <motion.line
        x1="720"
        y1="860"
        x2="720"
        y2="900"
        stroke="#8A6836"
        strokeWidth="3.2"
        style={{ opacity: ribbonGlowOpacity }}
      />
      <motion.line
        x1="720"
        y1="860"
        x2="720"
        y2="900"
        stroke="#FFFDF7"
        strokeOpacity="0.6"
        strokeWidth="0.9"
        style={{ opacity: ribbonGlowOpacity }}
      />
    </svg>
  );
};
