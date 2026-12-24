import React from 'react';
import { motion, MotionValue, useTransform } from 'motion/react';
import { ArrowDown } from 'lucide-react';
import { LanguageCode } from '../../types/cipher';
import { MetallicSilkPath, NarrativeBeat } from '../cinematic';
import { SILENCE_COPY, type SilenceQuestionItem } from '../problemData';

interface ExhibitionPlacement {
  top: string;
  left?: string;
  right?: string;
  rotateY: number;
  rotateZ: number;
  driftY: [number, number];
  driftX: [number, number];
  scaleRange: [number, number];
  align: 'left' | 'right' | 'center';
  hasPlumb?: boolean;
}

// Architectural exhibition spatial coordinates across 3 true depth planes
const PLACEMENTS: Record<string, ExhibitionPlacement> = {
  q1: {
    top: '13%',
    left: '3.5%',
    rotateY: 10,
    rotateZ: -1.6,
    driftY: [14, -84],
    driftX: [0, -72],
    scaleRange: [1.06, 0.86],
    align: 'left',
    hasPlumb: true,
  },
  q2: {
    top: '66%',
    right: '4%',
    rotateY: -10,
    rotateZ: -1.4,
    driftY: [-10, 72],
    driftX: [0, 74],
    scaleRange: [1.06, 0.86],
    align: 'right',
    hasPlumb: true,
  },
  q3: {
    top: '19%',
    right: '6.5%',
    rotateY: -6,
    rotateZ: 1.5,
    driftY: [8, -48],
    driftX: [0, 48],
    scaleRange: [1, 0.85],
    align: 'right',
    hasPlumb: true,
  },
  q4: {
    top: '68%',
    left: '6.5%',
    rotateY: 6,
    rotateZ: 1.2,
    driftY: [-8, 46],
    driftX: [0, -44],
    scaleRange: [1, 0.85],
    align: 'left',
    hasPlumb: true,
  },
  q5: {
    top: '9%',
    left: '36%',
    rotateY: 0,
    rotateZ: 0.4,
    driftY: [0, -38],
    driftX: [0, -14],
    scaleRange: [1, 0.82],
    align: 'center',
    hasPlumb: false,
  },
};

const SuspendedQuestion: React.FC<{
  item: SilenceQuestionItem;
  progress: MotionValue<number>;
  isDevanagari: boolean;
}> = ({ item, progress, isDevanagari }) => {
  const pos = PLACEMENTS[item.id];
  const y = useTransform(progress, [0, 0.72], pos.driftY);
  const x = useTransform(progress, [0, 0.72], pos.driftX);
  const scale = useTransform(progress, [0, 0.72], pos.scaleRange);

  const isFg = item.depth === 'fg';
  const baseOp = isFg ? 0.94 : 0.72;
  const opacity = useTransform(
    progress,
    [0, 0.24, 0.56, 0.74],
    [baseOp, baseOp * 0.94, baseOp * 0.24, 0]
  );

  const typographyCls = isFg
    ? isDevanagari
      ? 'devanagari-safe text-[clamp(1.85rem,3.1vw,3.05rem)] font-extrabold text-[#17283E]'
      : 'font-heading text-[clamp(2.05rem,3.4vw,3.35rem)] font-extrabold tracking-[-0.028em] text-[#17283E]'
    : isDevanagari
    ? 'devanagari-safe text-[clamp(1.25rem,1.95vw,1.85rem)] font-semibold text-[#475569]'
    : 'font-heading text-[clamp(1.32rem,2.05vw,1.98rem)] font-semibold tracking-[-0.015em] text-[#475569]';

  return (
    <motion.div
      aria-hidden="true"
      style={{
        top: pos.top,
        left: pos.left,
        right: pos.right,
        transformPerspective: 1100,
        rotateY: pos.rotateY,
        rotate: pos.rotateZ,
        x,
        y,
        scale,
        opacity,
      }}
      className={`pointer-events-none hidden md:flex flex-col absolute max-w-[410px] select-none ${
        pos.align === 'right'
          ? 'items-end text-right'
          : pos.align === 'center'
          ? 'items-center text-center'
          : 'items-start text-left'
      }`}
    >
      {pos.hasPlumb && (
        <span
          className="mb-2 block h-8 w-px bg-gradient-to-b from-[#B38B52]/0 via-[#B38B52]/45 to-[#B38B52]/75"
          aria-hidden="true"
        />
      )}
      <p
        className={`leading-[1.12] ${typographyCls}`}
        style={
          isFg
            ? { textShadow: '0 14px 28px rgba(23, 40, 62, 0.08)' }
            : undefined
        }
      >
        {item.text}
      </p>
    </motion.div>
  );
};

// Multi-harmonic speech contour rising cleanly into full-width Chapter 03 continuity
function buildEmergingContour(
  morphT: number,
  phaseMul: number,
  yCenter: number,
  ampMax: number
): string {
  const m = Math.max(0, Math.min(1, morphT));
  const samples = [
    0, 0.1, -0.18, 0.36, -0.6, 0.84, -0.7, 0.46, -0.86, 0.98, -0.74, 0.5, -0.64, 0.8, -0.54,
    0.34, -0.18, 0.1, 0,
  ];
  const width = 1440;
  const step = width / (samples.length - 1);
  let d = `M 0 ${yCenter}`;
  for (let i = 0; i < samples.length - 1; i++) {
    const x1 = i * step;
    const x2 = (i + 1) * step;
    const cx = (x1 + x2) / 2;
    const y1 = yCenter - samples[i] * phaseMul * ampMax * m;
    const y2 = yCenter - samples[i + 1] * phaseMul * ampMax * m;
    d += ` C ${cx.toFixed(1)} ${y1.toFixed(1)}, ${cx.toFixed(1)} ${y2.toFixed(1)}, ${x2.toFixed(
      1
    )} ${y2.toFixed(1)}`;
  }
  return d;
}

export const SilenceStage: React.FC<{
  progress: MotionValue<number>;
  language: LanguageCode;
}> = ({ progress, language }) => {
  const copy = SILENCE_COPY[language];
  const isDevanagari = language === 'hi' || language === 'mr';

  const bgOpacity = useTransform(progress, [0, 0.24, 0.62, 0.82], [0.28, 0.24, 0.12, 0]);
  const bgShiftLeft = useTransform(progress, [0, 0.82], [0, -85]);
  const bgShiftRight = useTransform(progress, [0, 0.82], [0, 85]);

  const waveGroupOpacity = useTransform(progress, [0.44, 0.62, 1], [0.24, 0.94, 1]);
  const wavePrimary = useTransform(progress, (v) =>
    buildEmergingContour((v - 0.5) / 0.48, 1, 74, 56)
  );
  const waveMid = useTransform(progress, (v) =>
    buildEmergingContour((v - 0.56) / 0.44, -0.76, 74, 41)
  );
  const waveSoft = useTransform(progress, (v) =>
    buildEmergingContour((v - 0.62) / 0.38, 0.5, 74, 30)
  );
  const handoffOpacity = useTransform(progress, [0.76, 0.88, 1], [0, 1, 1]);

  const headingCls = isDevanagari
    ? 'devanagari-safe text-[clamp(2.35rem,4.5vw,4.35rem)] font-bold tracking-normal leading-[1.18] text-[#17283E]'
    : 'font-heading text-[clamp(2.85rem,5.2vw,5.4rem)] font-extrabold tracking-[-0.034em] leading-[1.01] text-[#17283E]';

  return (
    <div className="relative flex-1 min-h-0 w-full flex flex-col items-center justify-center px-4">
      {/* Distant Architectural Typographic Plane + Stone Elevation Contours */}
      <motion.div
        aria-hidden="true"
        style={{ opacity: bgOpacity }}
        className="pointer-events-none hidden lg:block absolute inset-0 overflow-hidden select-none"
      >
        <motion.span
          style={{ x: bgShiftLeft }}
          className={`absolute -left-10 top-[23%] font-heading font-extrabold leading-none text-[#8A6836]/40 ${
            isDevanagari ? 'devanagari-safe text-[clamp(4.2rem,7.2vw,7.4rem)]' : 'text-[clamp(5.8rem,10vw,10.5rem)] tracking-[-0.045em]'
          }`}
        >
          {copy.bgFragments[0]}
        </motion.span>
        <motion.span
          style={{ x: bgShiftRight }}
          className={`absolute -right-8 bottom-[20%] font-heading font-extrabold leading-none text-[#8A6836]/40 ${
            isDevanagari ? 'devanagari-safe text-[clamp(4.2rem,7.2vw,7.4rem)]' : 'text-[clamp(6rem,10.2vw,10.8rem)] tracking-[-0.045em]'
          }`}
        >
          {copy.bgFragments[1]}
        </motion.span>
      </motion.div>

      <svg
        viewBox="0 0 1440 720"
        preserveAspectRatio="xMidYMid slice"
        className="pointer-events-none absolute inset-0 h-full w-full"
        aria-hidden="true"
      >
        {/* Subtle stone spatial partition arcs connecting exhibition planes */}
        <path
          d="M -40 535 Q 460 350 960 445 T 1480 275"
          fill="none"
          stroke="#B38B52"
          strokeOpacity="0.22"
          strokeWidth="1.2"
        />
        <path
          d="M -40 215 Q 520 345 1040 185 T 1480 265"
          fill="none"
          stroke="#17283E"
          strokeOpacity="0.09"
          strokeWidth="1"
        />
      </svg>

      {/* Suspended Spatial Exhibition Question Planes */}
      <div className="pointer-events-none absolute inset-0">
        {copy.questions.map((q) => (
          <SuspendedQuestion key={q.id} item={q} progress={progress} isDevanagari={isDevanagari} />
        ))}
      </div>

      {/* Atmospheric Center Sanctuary Separation (no white rectangular boxes) */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 top-[20%] h-[54%] mx-auto max-w-4xl"
        style={{
          background:
            'radial-gradient(ellipse 68% 54% at 50% 48%, rgba(240,237,230,0.92) 0%, rgba(240,237,230,0.5) 60%, transparent 100%)',
        }}
      />

      {/* Non-Overlapping Narrative Beats */}
      <div className="relative z-10 w-full max-w-4xl mx-auto -mt-12 text-center min-h-[180px] flex items-center justify-center">
        <NarrativeBeat
          progress={progress}
          window={{ inStart: null, inEnd: null, outStart: 0.25, outEnd: 0.31 }}
          className="absolute inset-x-0"
        >
          <h2 id="problem-title" className={headingCls}>
            {copy.uncertainty.headline}
          </h2>
          <div
            className="mt-5 mx-auto h-[1.5px] w-40 bg-gradient-to-r from-transparent via-[#B38B52] to-transparent"
            aria-hidden="true"
          />
        </NarrativeBeat>

        <NarrativeBeat
          progress={progress}
          window={{ inStart: 0.32, inEnd: 0.39, outStart: 0.64, outEnd: 0.7 }}
          className="absolute inset-x-0"
        >
          <h3 className={headingCls}>{copy.recognition.headline}</h3>
          <div
            className="mt-5 mx-auto h-[1.5px] w-48 bg-gradient-to-r from-transparent via-[#B38B52] to-transparent"
            aria-hidden="true"
          />
          <p
            className={`mt-4 text-[18px] lg:text-[21px] text-[#2A3B53] max-w-2xl mx-auto leading-relaxed ${
              isDevanagari ? 'devanagari-safe tracking-normal' : ''
            }`}
          >
            {copy.recognition.supporting}
          </p>
        </NarrativeBeat>

        <NarrativeBeat
          progress={progress}
          window={{ inStart: 0.72, inEnd: 0.78, outStart: null, outEnd: null }}
          className="absolute inset-x-0"
        >
          <h3 className={headingCls}>{copy.possibility.headline}</h3>
        </NarrativeBeat>
      </div>

      {/* Full-Width Emerging Metallic-Silk Voice Contour Connecting into Chapter 03 */}
      <motion.div
        style={{ opacity: waveGroupOpacity }}
        className="pointer-events-none absolute inset-x-0 bottom-[13%] w-full"
      >
        <svg
          viewBox="0 0 1440 148"
          preserveAspectRatio="none"
          className="w-full h-24 sm:h-28 overflow-visible"
          aria-hidden="true"
        >
          <motion.path
            d={waveSoft}
            fill="none"
            stroke="#D8BD91"
            strokeOpacity="0.62"
            strokeWidth="1.2"
          />
          <motion.path
            d={waveMid}
            fill="none"
            stroke="#17283E"
            strokeOpacity="0.34"
            strokeWidth="1.4"
          />
          <MetallicSilkPath d={wavePrimary} width={2.8} warmth="gold" />
        </svg>
      </motion.div>

      <motion.div
        style={{ opacity: handoffOpacity }}
        className="pointer-events-none absolute inset-x-0 bottom-3.5 flex flex-col items-center gap-1 text-center"
      >
        <span
          className={`font-mono text-[11px] uppercase text-[#8A6836] font-medium ${
            isDevanagari ? 'devanagari-safe tracking-normal font-sans text-xs' : 'tracking-[0.16em]'
          }`}
        >
          {copy.possibility.handoffCue}
        </span>
        <ArrowDown className="h-3.5 w-3.5 text-[#8A6836]" aria-hidden="true" />
      </motion.div>
    </div>
  );
};

export const MobileSilenceFlow: React.FC<{ language: LanguageCode }> = ({ language }) => {
  const copy = SILENCE_COPY[language];
  const isDevanagari = language === 'hi' || language === 'mr';

  return (
    <div className="mx-auto max-w-3xl space-y-9">
      <div className="space-y-3 text-center">
        <div
          className={`inline-flex items-center gap-2.5 font-mono text-[11px] uppercase ${
            isDevanagari ? 'devanagari-safe tracking-normal' : 'tracking-[0.18em]'
          }`}
        >
          <span className="text-[#8A6836] font-semibold">
            {language === 'en' ? `Chapter ${copy.chapterNum}` : `अध्याय ${copy.chapterNum}`}
          </span>
          <span className="h-px w-6 bg-[#B38B52]" aria-hidden="true" />
          <span className="text-[#5C6778]">{copy.chapterLabel}</span>
        </div>

        <h2
          id="problem-title"
          className={
            isDevanagari
              ? 'devanagari-safe text-[2rem] sm:text-5xl font-bold text-[#17283E]'
              : 'font-heading text-[2.45rem] sm:text-5xl font-extrabold tracking-[-0.03em] text-[#17283E]'
          }
        >
          {copy.uncertainty.headline}
        </h2>
      </div>

      {/* Portrait suspended architectural exhibition typography */}
      <div className="space-y-4 px-1 py-5 border-y border-[#E8E4DC]">
        {copy.questions.slice(0, 4).map((q, i) => (
          <div
            key={q.id}
            className={`flex flex-col ${i % 2 === 1 ? 'items-end text-right' : 'items-start text-left'}`}
          >
            <span className="mb-1 block h-3 w-px bg-[#B38B52]/55" aria-hidden="true" />
            <p
              className={`font-heading leading-snug ${
                q.depth === 'fg'
                  ? 'text-[1.3rem] sm:text-2xl font-bold text-[#17283E]'
                  : 'text-[1.05rem] sm:text-lg font-medium text-[#4F5D71]'
              } ${isDevanagari ? 'devanagari-safe tracking-normal' : ''}`}
            >
              {q.text}
            </p>
          </div>
        ))}
      </div>

      <div className="text-center space-y-3">
        <h3
          className={
            isDevanagari
              ? 'devanagari-safe text-2xl sm:text-3xl font-bold text-[#17283E]'
              : 'font-heading text-[1.9rem] sm:text-4xl font-bold tracking-[-0.025em] text-[#17283E]'
          }
        >
          {copy.recognition.headline}
        </h3>
        <p
          className={`text-[15.5px] sm:text-[17px] text-[#33465E] max-w-md mx-auto leading-relaxed ${
            isDevanagari ? 'devanagari-safe tracking-normal' : ''
          }`}
        >
          {copy.recognition.supporting}
        </p>
      </div>

      <div className="text-center space-y-4 pt-2">
        <h3
          className={
            isDevanagari
              ? 'devanagari-safe text-2xl sm:text-3xl font-bold text-[#8A6836]'
              : 'font-heading text-2xl sm:text-3xl font-bold tracking-[-0.02em] text-[#8A6836]'
          }
        >
          {copy.possibility.headline}
        </h3>

        <svg viewBox="0 0 360 48" className="w-full max-w-sm mx-auto h-12" fill="none" aria-hidden="true">
          <path
            d="M 4 24 C 54 14, 82 34, 114 24 C 146 14, 162 4, 182 24 C 202 44, 224 8, 256 24 C 288 40, 314 14, 356 24"
            stroke="#17283E"
            strokeOpacity="0.3"
            strokeWidth="1.1"
          />
          <MetallicSilkPath
            d="M 4 24 C 52 24, 78 10, 108 24 C 138 38, 162 4, 180 24 C 198 44, 222 8, 252 24 C 282 40, 304 14, 356 24"
            width={2.1}
            warmth="gold"
          />
        </svg>

        <div className="flex flex-col items-center gap-1">
          <span
            className={`font-mono text-[11px] uppercase text-[#8A6836] ${
              isDevanagari ? 'devanagari-safe tracking-normal font-sans text-xs' : 'tracking-[0.15em]'
            }`}
          >
            {copy.possibility.handoffCue}
          </span>
          <ArrowDown className="h-3.5 w-3.5 text-[#8A6836]" aria-hidden="true" />
        </div>
      </div>
    </div>
  );
};
