import React, { useEffect, useId, useRef } from 'react';
import { motion, MotionValue, useMotionValueEvent, useTransform } from 'motion/react';
import { ArrowDown } from 'lucide-react';
import opticalGlassImg from '../../assets/landing/optical-glass-surface.webp';
import { LanguageCode } from '../../types/cipher';
import { OPTICAL_CLARITY_COPY } from '../intelligenceData';
import { CHAPTER_SEAMS, MetallicSilkPath, NarrativeBeat } from '../cinematic';
import { Reveal } from '../primitives';

// 10 paired visual fragments: tilted/misaligned sandstone slips outside lens -> aligned bright editorial rows inside lens
const FRAGMENT_PAIRS = [
  { fx: 495, fy: 132, fw: 215, fh: 72, fRot: -12.5, ax: 620, ay: 155, aw: 245, ah: 60 },
  { fx: 995, fy: 118, fw: 235, fh: 68, fRot: 11.2, ax: 905, ay: 155, aw: 245, ah: 60 },
  { fx: 645, fy: 245, fw: 225, fh: 76, fRot: 8.6, ax: 620, ay: 238, aw: 245, ah: 60 },
  { fx: 1090, fy: 275, fw: 210, fh: 74, fRot: -10.4, ax: 905, ay: 238, aw: 245, ah: 60 },
  { fx: 530, fy: 392, fw: 240, fh: 70, fRot: -9.8, ax: 620, ay: 321, aw: 245, ah: 60 },
  { fx: 935, fy: 425, fw: 225, fh: 76, fRot: 13.4, ax: 905, ay: 321, aw: 245, ah: 60 },
  { fx: 685, fy: 535, fw: 230, fh: 72, fRot: 7.4, ax: 620, ay: 404, aw: 245, ah: 60 },
  { fx: 1040, fy: 560, fw: 215, fh: 70, fRot: -11.6, ax: 905, ay: 404, aw: 245, ah: 60 },
  { fx: 590, fy: 665, fw: 245, fh: 68, fRot: -6.8, ax: 620, ay: 487, aw: 530, ah: 62 },
] as const;

const FRAGMENTED_TRACES = [
  'M 465 188 C 660 85, 810 385, 1085 162 C 1240 65, 1320 315, 1410 218',
  'M 450 385 C 630 535, 795 225, 995 435 C 1170 595, 1280 285, 1405 450',
  'M 485 605 C 685 455, 865 745, 1075 555 C 1225 425, 1315 685, 1410 590',
  'M 555 110 C 645 330, 505 520, 650 795',
  'M 905 95 C 800 325, 995 510, 845 810',
  'M 1210 105 C 1290 335, 1110 540, 1245 800',
];

// Outgoing clarified filaments emerging smoothly from organized block bottom (y=549)
// and arriving vertically tangent at exact Ch05 entrance X stops [190, 315, 470, 720, 970, 1125, 1250]
const ALIGNED_FILAMENTS = [
  { d: `M 640 549 C 610 660, ${CHAPTER_SEAMS.strandXs[0]} 715, ${CHAPTER_SEAMS.strandXs[0]} 900`, w: 1.5, warmth: 'soft' as const },
  { d: `M 702 549 C 668 672, ${CHAPTER_SEAMS.strandXs[1]} 725, ${CHAPTER_SEAMS.strandXs[1]} 900`, w: 2.35, warmth: 'deep' as const },
  { d: `M 768 549 C 735 678, ${CHAPTER_SEAMS.strandXs[2]} 738, ${CHAPTER_SEAMS.strandXs[2]} 900`, w: 1.85, warmth: 'gold' as const },
  { d: `M 885 549 C 885 690, ${CHAPTER_SEAMS.strandXs[3]} 735, ${CHAPTER_SEAMS.strandXs[3]} 900`, w: 2.8, warmth: 'gold' as const },
  { d: `M 976 549 C 976 680, ${CHAPTER_SEAMS.strandXs[4]} 735, ${CHAPTER_SEAMS.strandXs[4]} 900`, w: 1.85, warmth: 'gold' as const },
  { d: `M 1052 549 C 1072 678, ${CHAPTER_SEAMS.strandXs[5]} 730, ${CHAPTER_SEAMS.strandXs[5]} 900`, w: 2.35, warmth: 'deep' as const },
  { d: `M 1126 549 C 1152 668, ${CHAPTER_SEAMS.strandXs[6]} 720, ${CHAPTER_SEAMS.strandXs[6]} 900`, w: 1.5, warmth: 'soft' as const },
];

export const OpticalClarityStage: React.FC<{
  progress: MotionValue<number>;
  language: LanguageCode;
}> = ({ progress, language }) => {
  const uid = useId().replace(/:/g, '');
  const lensClipId = `optical-lens-v3-${uid}`;
  const shadowGradId = `optical-shadow-v3-${uid}`;
  const rimGradId = `optical-rim-grad-${uid}`;
  const handleGradId = `optical-handle-grad-${uid}`;
  const ferruleGradId = `optical-ferrule-grad-${uid}`;
  const glassTintGradId = `optical-glass-tint-${uid}`;
  const glassSpecGradId = `optical-glass-spec-${uid}`;
  const handleShadowGradId = `optical-handle-shadow-${uid}`;

  const copy = OPTICAL_CLARITY_COPY[language];
  const isDevanagari = language === 'hi' || language === 'mr';

  // Substantial architectural optical lens sweeping left cleanly without bottom/top/handle clipping
  const BASE_R = 250;
  const cx = useTransform(progress, [0, 0.25, 0.56, 0.84, 1], [1110, 980, 892, 855, 860]);
  const cy = useTransform(progress, [0, 0.25, 0.56, 0.84, 1], [322, 360, 396, 422, 434]);
  const r = useTransform(progress, [0, 0.26, 0.65, 0.9, 1], [168, 214, 254, 272, 278]);
  // Inner glass aperture radius matched inside the metallic rim hairline to prevent stroke leakage
  const rAperture = useTransform(r, (val) => Math.max(40, val - 4.5));
  const lensScale = useTransform(r, (val) => val / BASE_R);
  const rShadow = useTransform(r, (val) => val + 38);
  const glassSize = useTransform(r, (val) => val * 2.18);
  const glassLeft = useTransform([cx, glassSize], ([x, s]: number[]) => x - s / 2);
  const glassTop = useTransform([cy, glassSize], ([y, s]: number[]) => y - s / 2);
  // Subtle coherent instrument tilt synced with scroll progression
  const lensTilt = useTransform(progress, [0, 0.5, 1], [-1.6, 0.4, 0]);
  const instrumentRef = useRef<SVGGElement>(null);
  // Explicit SVG transform attribute applied directly via DOM ref so scale/rotate pivot strictly
  // around local origin (0,0) and never stall at corner (0,0) under motion/react v14 SVG props
  const instrumentTransform = useTransform(
    [cx, cy, lensScale, lensTilt],
    ([x, y, s, deg]: number[]) => `translate(${x} ${y}) rotate(${deg}) scale(${s})`
  );
  useEffect(() => {
    if (instrumentRef.current) {
      instrumentRef.current.setAttribute('transform', instrumentTransform.get());
    }
  }, [instrumentTransform]);
  useMotionValueEvent(instrumentTransform, 'change', (latest) => {
    if (instrumentRef.current) {
      instrumentRef.current.setAttribute('transform', latest);
    }
  });

  const fragOpacity = useTransform(progress, [0, 0.62, 0.9, 1], [0.98, 0.9, 0.36, 0.14]);
  const fullOrderReveal = useTransform(progress, [0.7, 0.9, 1], [0, 0.72, 0.94]);
  const exitThreadsOpacity = useTransform(progress, [0.64, 0.84, 1], [0.06, 0.86, 1]);
  const handoffOpacity = useTransform(progress, [0.76, 0.88, 1], [0, 1, 1]);

  const headingCls = isDevanagari
    ? 'devanagari-safe text-[clamp(2.3rem,4.4vw,4.35rem)] font-bold tracking-normal leading-[1.16] text-[#17283E]'
    : 'font-heading text-[clamp(2.85rem,5.2vw,5.2rem)] font-extrabold tracking-[-0.034em] leading-[1.01] text-[#17283E]';

  return (
    <div className="relative h-full w-full">
      {/* Unified Hybrid Optical Environment (Full Viewport Seam-Locked 1:1 with Ch05) */}
      <svg
        viewBox="0 0 1440 900"
        preserveAspectRatio="xMidYMid slice"
        className="pointer-events-none absolute inset-0 h-full w-full"
        aria-hidden="true"
      >
        <defs>
          <clipPath id={lensClipId}>
            <motion.circle cx={cx} cy={cy} r={rAperture} />
          </clipPath>

          <radialGradient id={shadowGradId} cx="52%" cy="54%" r="54%">
            <stop offset="52%" stopColor="#17283E" stopOpacity="0.14" />
            <stop offset="80%" stopColor="#8A6836" stopOpacity="0.06" />
            <stop offset="100%" stopColor="#17283E" stopOpacity="0" />
          </radialGradient>

          <linearGradient id={rimGradId} x1="12%" y1="8%" x2="88%" y2="92%">
            <stop offset="0%" stopColor="#E6D2AE" />
            <stop offset="28%" stopColor="#9A7640" />
            <stop offset="56%" stopColor="#C9AD7E" />
            <stop offset="80%" stopColor="#7A5B2C" />
            <stop offset="100%" stopColor="#D7BE94" />
          </linearGradient>

          <linearGradient id={ferruleGradId} x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#DFC79C" />
            <stop offset="42%" stopColor="#9E7941" />
            <stop offset="78%" stopColor="#6F5127" />
            <stop offset="100%" stopColor="#B8945B" />
          </linearGradient>

          <linearGradient id={handleGradId} x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#EFE4CF" />
            <stop offset="24%" stopColor="#C8AC7D" />
            <stop offset="62%" stopColor="#8E6C39" />
            <stop offset="88%" stopColor="#6E5128" />
            <stop offset="100%" stopColor="#A6824B" />
          </linearGradient>

          <linearGradient id={handleShadowGradId} x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#17283E" stopOpacity="0.14" />
            <stop offset="82%" stopColor="#17283E" stopOpacity="0.08" />
            <stop offset="100%" stopColor="#17283E" stopOpacity="0" />
          </linearGradient>

          <radialGradient id={glassTintGradId} cx="42%" cy="38%" r="64%">
            <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.03" />
            <stop offset="72%" stopColor="#F4EFE4" stopOpacity="0.02" />
            <stop offset="92%" stopColor="#D8BD91" stopOpacity="0.07" />
            <stop offset="100%" stopColor="#17283E" stopOpacity="0.08" />
          </radialGradient>

          <linearGradient id={glassSpecGradId} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.34" />
            <stop offset="45%" stopColor="#FAF6EC" stopOpacity="0.1" />
            <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0" />
          </linearGradient>
        </defs>

        {/* ENVIRONMENT A — Unresolved Fragmented Context (Tilted Sandstone Slips & Interrupted Contours) */}
        <motion.g style={{ opacity: fragOpacity }}>
          {FRAGMENTED_TRACES.map((d, i) => (
            <path
              key={i}
              d={d}
              fill="none"
              stroke={i % 2 === 0 ? '#17283E' : '#8A6836'}
              strokeOpacity={i % 2 === 0 ? 0.28 : 0.34}
              strokeWidth={i % 3 === 0 ? 1.7 : 1.15}
              strokeDasharray={i % 2 === 0 ? '6 7' : undefined}
            />
          ))}

          {FRAGMENT_PAIRS.map((c, idx) => (
            <g
              key={idx}
              transform={`translate(${c.fx} ${c.fy}) rotate(${c.fRot})`}
            >
              <rect
                x={0}
                y={0}
                width={c.fw}
                height={c.fh}
                rx={3}
                fill={idx % 2 === 0 ? '#E8DEC9' : '#EFE7D6'}
                fillOpacity={0.94}
                stroke="#B38B52"
                strokeOpacity={0.62}
                strokeWidth={1.1}
              />
              {/* Skewed muted ink scratches signaling unordered noise outside lens (I02) */}
              <line x1={14} y1={22} x2={c.fw * 0.65} y2={19} stroke="#17283E" strokeOpacity={0.28} strokeWidth={2.6} strokeLinecap="round" />
              <line x1={24} y1={38} x2={c.fw * 0.84} y2={42} stroke="#5C6778" strokeOpacity={0.25} strokeWidth={2} strokeLinecap="round" />
              <line x1={16} y1={54} x2={c.fw * 0.44} y2={52} stroke="#8A6836" strokeOpacity={0.36} strokeWidth={2} strokeLinecap="round" />
            </g>
          ))}
        </motion.g>

        {/* Ambient Cast Shadow Beneath Moving Optical Glass */}
        <motion.circle cx={cx} cy={cy} r={rShadow} fill={`url(#${shadowGradId})`} />

        {/* Movement 03 Broadening Order Beyond Lens */}
        <motion.g style={{ opacity: fullOrderReveal }}>
          <rect x={580} y={120} width={610} height={458} rx={8} fill="#FFFDF8" fillOpacity={0.55} />
          {FRAGMENT_PAIRS.map((c, idx) => (
            <g key={`settle-${idx}`}>
              <rect
                x={c.ax}
                y={c.ay}
                width={c.aw}
                height={c.ah}
                rx={4}
                fill="#FFFFFF"
                fillOpacity={0.9}
                stroke="#D8BD91"
                strokeWidth={1}
              />
              <line x1={c.ax + 18} y1={c.ay + 22} x2={c.ax + c.aw - 28} y2={c.ay + 22} stroke="#17283E" strokeOpacity={0.52} strokeWidth={3} strokeLinecap="round" />
              <line x1={c.ax + 18} y1={c.ay + 39} x2={c.ax + c.aw - 80} y2={c.ay + 39} stroke="#8A6836" strokeOpacity={0.58} strokeWidth={2} strokeLinecap="round" />
            </g>
          ))}
        </motion.g>

        {/* Crisp Transparent Ivory Optical Interior Foundation */}
        <motion.circle cx={cx} cy={cy} r={rAperture} fill="#FFFDF8" fillOpacity={0.9} />

        {/* ENVIRONMENT B — Corresponding Ordered Context Inside Moving Aperture */}
        <g clipPath={`url(#${lensClipId})`}>
          {/* Architectural vertical alignment axis */}
          <line x1={885} y1={130} x2={885} y2={548} stroke="#B38B52" strokeOpacity={0.56} strokeWidth={1.8} />

          {/* Clean paired horizontal structural bridges */}
          {[185, 268, 351, 434].map((bridgeY) => (
            <line
              key={bridgeY}
              x1={865}
              y1={bridgeY}
              x2={905}
              y2={bridgeY}
              stroke="#8A6836"
              strokeWidth={1.9}
              strokeOpacity={0.85}
            />
          ))}

          {/* Upright, parallel, high-contrast structured blocks */}
          {FRAGMENT_PAIRS.map((c, idx) => (
            <g key={`ord-${idx}`}>
              <rect
                x={c.ax}
                y={c.ay}
                width={c.aw}
                height={c.ah}
                rx={4}
                fill="#FFFFFF"
                stroke="#B38B52"
                strokeOpacity={0.86}
                strokeWidth={1.35}
              />
              <rect x={c.ax} y={c.ay} width={5} height={c.ah} rx={1.5} fill="#8A6836" />
              <line
                x1={c.ax + 20}
                y1={c.ay + 21}
                x2={c.ax + c.aw - 24}
                y2={c.ay + 21}
                stroke="#17283E"
                strokeOpacity={0.94}
                strokeWidth={3.8}
                strokeLinecap="round"
              />
              <line
                x1={c.ax + 20}
                y1={c.ay + 39}
                x2={c.ax + c.aw * 0.62}
                y2={c.ay + 39}
                stroke="#8A6836"
                strokeOpacity={0.9}
                strokeWidth={2.4}
                strokeLinecap="round"
              />
            </g>
          ))}

          {ALIGNED_FILAMENTS.map((fil, i) => (
            <MetallicSilkPath key={`in-${i}`} d={fil.d} width={fil.w} warmth={fil.warmth} />
          ))}
        </g>

        {/* Outgoing Aligned Silk Strands Solidifying Downward to y=900 -> Ch05 */}
        <motion.g style={{ opacity: exitThreadsOpacity }}>
          {ALIGNED_FILAMENTS.map((fil, i) => (
            <MetallicSilkPath key={`out-${i}`} d={fil.d} width={fil.w} warmth={fil.warmth} />
          ))}
        </motion.g>

        {/* Hybrid Material Optical Glass Crystal Rim Overlay Circular-Clipped 1:1 to Lens */}
        <g clipPath={`url(#${lensClipId})`}>
          <motion.foreignObject
            x={glassLeft}
            y={glassTop}
            width={glassSize}
            height={glassSize}
            className="pointer-events-none"
          >
            <div
              className="h-full w-full rounded-full overflow-hidden"
              style={{
                WebkitMaskImage:
                  'radial-gradient(circle, rgba(0,0,0,0.92) 72%, rgba(0,0,0,0.45) 88%, transparent 100%)',
                maskImage:
                  'radial-gradient(circle, rgba(0,0,0,0.92) 72%, rgba(0,0,0,0.45) 88%, transparent 100%)',
              }}
            >
              <img
                src={opticalGlassImg}
                alt=""
                className="h-full w-full object-cover mix-blend-multiply opacity-42 select-none"
              />
            </div>
          </motion.foreignObject>
        </g>

        {/* Unified Optical Instrument: Rim, Optical Glass, Connector Collar & 42° Handle */}
        <g ref={instrumentRef}>
          {/* Grounded Diagonal Handle & Metallic Connector (single transform hierarchy) */}
          <g transform="rotate(42)">
            {/* Subtle offset contact shadow under connector & handle */}
            <rect
              x={BASE_R - 2}
              y={-18}
              width={254}
              height={46}
              rx={22}
              fill={`url(#${handleShadowGradId})`}
              transform="translate(8 14)"
            />

            {/* Precision metallic collar/ferrule bridging the circular rim and handle */}
            <rect
              x={BASE_R - 4}
              y={-18}
              width={32}
              height={36}
              rx={5}
              fill={`url(#${ferruleGradId})`}
              stroke="#6B4D25"
              strokeOpacity={0.45}
              strokeWidth={1}
            />
            <line
              x1={BASE_R + 7}
              y1={-17}
              x2={BASE_R + 7}
              y2={17}
              stroke="#FAF7EF"
              strokeOpacity={0.55}
              strokeWidth={1.1}
            />
            <line
              x1={BASE_R + 20}
              y1={-17}
              x2={BASE_R + 20}
              y2={17}
              stroke="#5A401E"
              strokeOpacity={0.35}
              strokeWidth={1}
            />

            {/* Slender champagne-gold/muted-brass handle with rounded terminal */}
            <rect
              x={BASE_R + 26}
              y={-22}
              width={220}
              height={44}
              rx={22}
              fill={`url(#${handleGradId})`}
              stroke="#6D4F26"
              strokeOpacity={0.42}
              strokeWidth={1.1}
            />
            {/* Restrained longitudinal brushed-metal highlight */}
            <line
              x1={BASE_R + 38}
              y1={-11}
              x2={BASE_R + 228}
              y2={-11}
              stroke="#FFFDF7"
              strokeOpacity={0.52}
              strokeWidth={2.2}
              strokeLinecap="round"
            />
            <line
              x1={BASE_R + 40}
              y1={12}
              x2={BASE_R + 224}
              y2={12}
              stroke="#4D3618"
              strokeOpacity={0.22}
              strokeWidth={1.4}
              strokeLinecap="round"
            />
            {/* Refined terminal cap seam */}
            <line
              x1={BASE_R + 216}
              y1={-20}
              x2={BASE_R + 216}
              y2={20}
              stroke="#FAF7EF"
              strokeOpacity={0.38}
              strokeWidth={1}
            />
          </g>

          {/* Subtle Optical Glass Tint & Restrained Edge Refraction */}
          <circle cx={0} cy={0} r={BASE_R} fill={`url(#${glassTintGradId})`} />
          <circle
            cx={0}
            cy={0}
            r={BASE_R - 11}
            fill="none"
            stroke="#17283E"
            strokeOpacity={0.07}
            strokeWidth={8}
          />
          {/* Delicate Upper-Left Optical Specular Reflection */}
          <path
            d={`M ${-BASE_R * 0.68} ${-BASE_R * 0.24} A ${BASE_R * 0.78} ${BASE_R * 0.78} 0 0 1 ${-BASE_R * 0.14} ${-BASE_R * 0.74}`}
            fill="none"
            stroke={`url(#${glassSpecGradId})`}
            strokeWidth={10}
            strokeLinecap="round"
          />
          <path
            d={`M ${-BASE_R * 0.62} ${-BASE_R * 0.18} A ${BASE_R * 0.72} ${BASE_R * 0.72} 0 0 1 ${-BASE_R * 0.3} ${-BASE_R * 0.61}`}
            fill="none"
            stroke="#FFFFFF"
            strokeOpacity={0.28}
            strokeWidth={2}
            strokeLinecap="round"
          />

          {/* Refined Champagne-Gold Multi-Ring Optical Bezel */}
          <circle
            cx={0}
            cy={0}
            r={BASE_R + 5}
            fill="none"
            stroke="#705328"
            strokeOpacity={0.28}
            strokeWidth={1.2}
          />
          <circle
            cx={0}
            cy={0}
            r={BASE_R}
            fill="none"
            stroke={`url(#${rimGradId})`}
            strokeOpacity={0.94}
            strokeWidth={9}
          />
          <circle
            cx={0}
            cy={0}
            r={BASE_R - 4.5}
            fill="none"
            stroke="#FAF7EF"
            strokeOpacity={0.82}
            strokeWidth={1.35}
          />
          <circle
            cx={0}
            cy={0}
            r={BASE_R - 6.8}
            fill="none"
            stroke="#17283E"
            strokeOpacity={0.14}
            strokeWidth={0.9}
          />
        </g>
      </svg>

      {/* Atmospheric Ivory Mist Protecting Left Editorial Region */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-y-0 left-0 w-[56%] max-w-[680px]"
        style={{
          background:
            'radial-gradient(ellipse 88% 72% at 24% 50%, rgba(248,247,243,0.96) 0%, rgba(248,247,243,0.84) 55%, transparent 100%)',
        }}
      />

      {/* Left-Side Non-Overlapping Monumental Narrative aligned safely inside chrome bounds */}
      <div className="relative z-10 h-full w-full max-w-[1440px] mx-auto px-6 lg:px-10 pt-24 pb-8 flex items-center pointer-events-none">
      <div className="w-full max-w-[32rem] flex flex-col justify-between min-h-[340px]">
        <div className="relative min-h-[220px] flex items-center">
          <NarrativeBeat
            progress={progress}
            window={{ inStart: null, inEnd: null, outStart: 0.24, outEnd: 0.29 }}
            className="w-full"
          >
            <h2 id="intelligence-title" className={headingCls}>
              {copy.complexityHeadline}
            </h2>
            <div className="mt-5 h-[1.5px] w-24 bg-[#B38B52]" aria-hidden="true" />
            <p
              className={`mt-5 text-[18px] lg:text-[20px] font-medium text-[#2A3B53] leading-[1.55] ${
                isDevanagari ? 'devanagari-safe leading-[1.75]' : ''
              }`}
            >
              {copy.complexitySubline}
            </p>
          </NarrativeBeat>

          <NarrativeBeat
            progress={progress}
            window={{ inStart: 0.32, inEnd: 0.39, outStart: 0.65, outEnd: 0.7 }}
            className="absolute inset-x-0"
          >
            <h3 className={`${headingCls} text-[#8A6836]`}>{copy.clarityHeadline}</h3>
            <div className="mt-5 h-[1.5px] w-28 bg-[#B38B52]" aria-hidden="true" />
            <p
              className={`mt-5 text-[18px] lg:text-[20px] font-medium text-[#17283E] leading-[1.55] ${
                isDevanagari ? 'devanagari-safe leading-[1.75]' : ''
              }`}
            >
              {copy.claritySubline}
            </p>
          </NarrativeBeat>

          <NarrativeBeat
            progress={progress}
            window={{ inStart: 0.73, inEnd: 0.8, outStart: null, outEnd: null }}
            className="absolute inset-x-0"
          >
            <h3
              className={`font-heading text-[clamp(2.1rem,3.6vw,3.35rem)] font-bold leading-[1.08] tracking-[-0.028em] text-[#17283E] ${
                isDevanagari ? 'devanagari-safe leading-[1.22]' : ''
              }`}
            >
              {copy.understandingHeadline}
            </h3>
            <div className="mt-5 h-[1.5px] w-24 bg-[#B38B52]" aria-hidden="true" />
            <p
              className={`mt-5 text-[16px] lg:text-[17.5px] font-semibold text-[#8A6836] ${
                isDevanagari ? 'devanagari-safe leading-[1.65]' : ''
              }`}
            >
              {copy.humanEssential}
            </p>
          </NarrativeBeat>
        </div>

        <motion.div
          style={{ opacity: handoffOpacity }}
          className="pt-8 flex items-center gap-2.5 text-[#8A6836]"
        >
          <span
            className={`font-mono text-[11px] uppercase font-medium ${
              isDevanagari ? 'devanagari-safe tracking-normal font-sans text-xs' : 'tracking-[0.16em]'
            }`}
          >
            {copy.handoffCue}
          </span>
          <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
        </motion.div>
      </div>
      </div>
    </div>
  );
};

export const MobileOpticalClarityFlow: React.FC<{ language: LanguageCode }> = ({ language }) => {
  const uid = useId().replace(/:/g, '');
  const clipId = `mobile-optical-v3-${uid}`;
  const copy = OPTICAL_CLARITY_COPY[language];
  const isDevanagari = language === 'hi' || language === 'mr';

  return (
    <div className="space-y-8">
      <Reveal>
        <h2
          id="intelligence-title"
          className={`font-heading text-[2.35rem] font-extrabold text-[#17283E] tracking-[-0.025em] leading-[1.06] ${
            isDevanagari ? 'devanagari-safe leading-[1.18]' : ''
          }`}
        >
          <span className="block">{copy.complexityHeadline}</span>
          <span className="block text-[#8A6836] mt-1">{copy.clarityHeadline}</span>
        </h2>
        <p
          className={`mt-3 text-[16px] font-medium text-[#2A3B53] leading-[1.6] ${
            isDevanagari ? 'devanagari-safe leading-[1.78]' : ''
          }`}
        >
          {copy.claritySubline}
        </p>
      </Reveal>

      <Reveal delay={0.05}>
        <div className="relative w-full overflow-hidden rounded-2xl border border-[#E8E4DC] bg-[#F8F7F3] p-3">
          <svg viewBox="0 0 360 278" className="w-full h-auto" aria-hidden="true">
            <defs>
              <clipPath id={clipId}>
                <circle cx="164" cy="116" r="82" />
              </clipPath>
              <linearGradient id={`${clipId}-handle`} x1="0%" y1="0%" x2="0%" y2="100%">
                <stop offset="0%" stopColor="#EFE4CF" />
                <stop offset="32%" stopColor="#C4A574" />
                <stop offset="78%" stopColor="#836133" />
                <stop offset="100%" stopColor="#A6824B" />
              </linearGradient>
            </defs>

            <g transform="translate(14 24) rotate(-11)">
              <rect width="118" height="42" rx="3" fill="#E8DEC9" stroke="#B38B52" strokeOpacity="0.6" strokeWidth="1" />
              <line x1="12" y1="15" x2="84" y2="13" stroke="#17283E" strokeOpacity="0.35" strokeWidth="2.4" />
              <line x1="14" y1="27" x2="64" y2="29" stroke="#8A6836" strokeOpacity="0.4" strokeWidth="1.8" />
            </g>
            <g transform="translate(212 142) rotate(10)">
              <rect width="118" height="42" rx="3" fill="#E8DEC9" stroke="#B38B52" strokeOpacity="0.6" strokeWidth="1" />
              <line x1="12" y1="15" x2="90" y2="17" stroke="#17283E" strokeOpacity="0.35" strokeWidth="2.4" />
              <line x1="14" y1="28" x2="68" y2="26" stroke="#8A6836" strokeOpacity="0.4" strokeWidth="1.8" />
            </g>

            {/* Attached mobile optical handle at 42° */}
            <g transform="translate(164 116) rotate(42)">
              <rect x="80" y="-6.5" width="12" height="13" rx="2" fill="#9E7941" stroke="#6B4D25" strokeOpacity="0.45" strokeWidth="0.7" />
              <rect x="91" y="-8.5" width="76" height="17" rx="8.5" fill={`url(#${clipId}-handle)`} stroke="#6B4D25" strokeOpacity="0.4" strokeWidth="0.8" />
              <line x1="97" y1="-3.5" x2="159" y2="-3.5" stroke="#FFFDF7" strokeOpacity="0.52" strokeWidth="1.1" strokeLinecap="round" />
            </g>

            <circle cx="164" cy="116" r="82" fill="#FFFDF8" />
            <g clipPath={`url(#${clipId})`}>
              {[56, 92, 128].map((y, idx) => (
                <g key={idx}>
                  <rect
                    x="100"
                    y={y}
                    width="128"
                    height="26"
                    rx="3"
                    fill="#FFFFFF"
                    stroke="#B38B52"
                    strokeWidth="1"
                  />
                  <rect x="100" y={y} width="3" height="26" fill="#8A6836" />
                  <line x1="112" y1={y + 10} x2="214" y2={y + 10} stroke="#17283E" strokeWidth="2.4" strokeLinecap="round" />
                  <line x1="112" y1={y + 18} x2="174" y2={y + 18} stroke="#8A6836" strokeWidth="1.6" strokeLinecap="round" />
                </g>
              ))}
              <line x1="138" y1="154" x2="118" y2="278" stroke="#9E7740" strokeWidth="1.7" />
              <line x1="164" y1="154" x2="164" y2="278" stroke="#B38B52" strokeWidth="2.4" />
              <line x1="190" y1="154" x2="210" y2="278" stroke="#9E7740" strokeWidth="1.7" />
            </g>

            <MetallicSilkPath d="M 164 198 L 164 278" width={2.3} warmth="gold" shadow={false} />
            <line x1="128" y1="192" x2="118" y2="278" stroke="#9E7740" strokeWidth="1.4" />
            <line x1="200" y1="192" x2="210" y2="278" stroke="#9E7740" strokeWidth="1.4" />

            <g clipPath={`url(#${clipId})`}>
              <foreignObject x="70" y="22" width="188" height="188">
                <div
                  className="h-full w-full rounded-full overflow-hidden"
                  style={{
                    WebkitMaskImage:
                      'radial-gradient(circle, rgba(0,0,0,0.92) 72%, rgba(0,0,0,0.45) 88%, transparent 100%)',
                    maskImage:
                      'radial-gradient(circle, rgba(0,0,0,0.92) 72%, rgba(0,0,0,0.45) 88%, transparent 100%)',
                  }}
                >
                  <img
                    src={opticalGlassImg}
                    alt=""
                    className="h-full w-full object-cover mix-blend-multiply opacity-75"
                  />
                </div>
              </foreignObject>
              <path
                d="M 108 98 A 62 62 0 0 1 152 54"
                fill="none"
                stroke="#FFFFFF"
                strokeOpacity="0.38"
                strokeWidth="4"
                strokeLinecap="round"
              />
            </g>
            <circle cx="164" cy="116" r="82" fill="none" stroke="#8A6836" strokeWidth="3.2" />
            <circle cx="164" cy="116" r="80.2" fill="none" stroke="#FAF7EF" strokeOpacity="0.72" strokeWidth="0.9" />
          </svg>
        </div>
      </Reveal>

      <Reveal delay={0.1}>
        <div className="space-y-3 border-l-2 border-[#B38B52] pl-4">
          <p
            className={`font-heading text-[1.15rem] font-bold text-[#17283E] ${
              isDevanagari ? 'devanagari-safe leading-[1.45]' : ''
            }`}
          >
            {copy.understandingHeadline}
          </p>
          <p
            className={`text-[15px] font-semibold text-[#8A6836] ${
              isDevanagari ? 'devanagari-safe leading-[1.65]' : ''
            }`}
          >
            {copy.humanEssential}
          </p>
        </div>
      </Reveal>
    </div>
  );
};
