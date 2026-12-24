import React from 'react';
import { motion, MotionValue, useReducedMotion, useTransform } from 'motion/react';
import { ArrowDown } from 'lucide-react';
import { LanguageCode } from '../../types/cipher';
import { BEYOND_WORDS_COPY } from '../intakeData';
import { MetallicSilkPath, NarrativeBeat } from '../cinematic';

interface FilamentDef {
  id: string;
  tier: 'core' | 'gold' | 'ink';
  phase: number;
  freqMul: number;
  ampScale: number;
  targetOffsetY: number;
  strokeWidth: number;
  opacity: number;
}

// Curated 14-filament family blending sculptural metallic-silk silhouettes with subtle navy ink contours
const FILAMENTS: FilamentDef[] = [
  { id: 'f0', tier: 'core', phase: 0, freqMul: 1, ampScale: 1, targetOffsetY: 0, strokeWidth: 3.45, opacity: 0.98 },
  { id: 'f1', tier: 'core', phase: 1.85, freqMul: 1.05, ampScale: 0.86, targetOffsetY: -78, strokeWidth: 2.65, opacity: 0.94 },
  { id: 'f2', tier: 'core', phase: 3.65, freqMul: 0.95, ampScale: 0.8, targetOffsetY: 78, strokeWidth: 2.55, opacity: 0.92 },

  { id: 'f3', tier: 'gold', phase: 0.78, freqMul: 1.09, ampScale: 0.68, targetOffsetY: -138, strokeWidth: 1.75, opacity: 0.8 },
  { id: 'f4', tier: 'gold', phase: 2.55, freqMul: 0.91, ampScale: 0.64, targetOffsetY: 138, strokeWidth: 1.75, opacity: 0.78 },
  { id: 'f5', tier: 'gold', phase: 4.35, freqMul: 1.13, ampScale: 0.54, targetOffsetY: -38, strokeWidth: 1.45, opacity: 0.66 },
  { id: 'f6', tier: 'gold', phase: 5.15, freqMul: 0.87, ampScale: 0.5, targetOffsetY: 38, strokeWidth: 1.45, opacity: 0.64 },

  { id: 'f7', tier: 'ink', phase: 0.42, freqMul: 1.02, ampScale: 0.74, targetOffsetY: -108, strokeWidth: 1.55, opacity: 0.46 },
  { id: 'f8', tier: 'ink', phase: 2.18, freqMul: 0.98, ampScale: 0.7, targetOffsetY: 108, strokeWidth: 1.55, opacity: 0.44 },
  { id: 'f9', tier: 'ink', phase: 3.1, freqMul: 1.15, ampScale: 0.52, targetOffsetY: -56, strokeWidth: 1.2, opacity: 0.34 },
  { id: 'f10', tier: 'ink', phase: 4.85, freqMul: 0.85, ampScale: 0.48, targetOffsetY: 56, strokeWidth: 1.2, opacity: 0.34 },
  { id: 'f11', tier: 'ink', phase: 1.15, freqMul: 1.2, ampScale: 0.38, targetOffsetY: -164, strokeWidth: 1.05, opacity: 0.25 },
  { id: 'f12', tier: 'ink', phase: 2.95, freqMul: 0.82, ampScale: 0.36, targetOffsetY: 164, strokeWidth: 1.05, opacity: 0.25 },
  { id: 'f13', tier: 'ink', phase: 5.55, freqMul: 1.07, ampScale: 0.28, targetOffsetY: -18, strokeWidth: 1.0, opacity: 0.22 },
];

const SPEECH_XS = Array.from({ length: 65 }, (_, i) => (i / 64) * 1440);
const SPIRAL_TURNS = 3.25;

// Tier-aware radii so core silk, gold, and ink strands weave together as one coherent helix
function spiralRadius(fil: FilamentDef): number {
  if (fil.tier === 'core') {
    return fil.id === 'f0' ? 48 : fil.id === 'f1' ? 72 : 60;
  }
  if (fil.tier === 'gold') {
    return fil.id === 'f3' || fil.id === 'f4' ? 78 : 56;
  }
  return 42 + fil.ampScale * 38;
}

function spiralEnvelope(u: number): number {
  // Gentle taper at far left/right edges while preserving full helical form across the stage
  return 0.36 + 0.64 * Math.sin(Math.PI * u) ** 0.55;
}

function speechEnvelope(u: number): number {
  const taper = Math.sin(Math.PI * u) ** 0.72;
  const cadence =
    0.6 +
    0.4 * Math.sin(u * Math.PI * 3.1 - 0.35) * Math.cos(u * Math.PI * 1.45);
  return taper * Math.max(0.2, cadence);
}

function buildSculpturalWaveD(
  fil: FilamentDef,
  strandIndex: number,
  flattenT: number,
  scrollV: number,
  reducedMotion: boolean
): string {
  const f = Math.max(0, Math.min(1, flattenT));
  const smoothF = f * f * (3 - 2 * f);
  const axisY = 210;
  const waveGain = (0.94 + Math.sin(scrollV * Math.PI * 1.25) * 0.14) * fil.ampScale;
  const strandPhase = (strandIndex / FILAMENTS.length) * Math.PI * 2;
  const motionPhase = reducedMotion ? 0 : -scrollV * Math.PI * 2.2;
  const radius = spiralRadius(fil);

  const pts: [number, number][] = SPEECH_XS.map((x, idx) => {
    const u = idx / (SPEECH_XS.length - 1);
    const carrier =
      Math.sin(u * Math.PI * 8.2 * fil.freqMul + fil.phase) * 0.68 +
      Math.sin(u * Math.PI * 12.8 * fil.freqMul - fil.phase * 0.62) * 0.32;
    const waveY = axisY + carrier * speechEnvelope(u) * 194 * waveGain;

    const theta = u * Math.PI * 2 * SPIRAL_TURNS + strandPhase + motionPhase;
    const spiralY = axisY + Math.sin(theta) * radius * spiralEnvelope(u);

    // Direct continuous interpolation from multilingual waveforms into unified horizontal spiral
    const y = waveY * (1 - smoothF) + spiralY * smoothF;
    return [x, y];
  });

  let d = `M ${pts[0][0].toFixed(1)} ${pts[0][1].toFixed(1)}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const [x1, y1] = pts[i];
    const [x2, y2] = pts[i + 1];
    const cx = (x1 + x2) / 2;
    d += ` C ${cx.toFixed(1)} ${y1.toFixed(1)}, ${cx.toFixed(1)} ${y2.toFixed(1)}, ${x2.toFixed(1)} ${y2.toFixed(1)}`;
  }
  return d;
}

const SingleFilament: React.FC<{
  fil: FilamentDef;
  strandIndex: number;
  progress: MotionValue<number>;
  reducedMotion: boolean;
}> = ({ fil, strandIndex, progress, reducedMotion }) => {
  const strandPhase = (strandIndex / FILAMENTS.length) * Math.PI * 2;
  const d = useTransform(progress, (v) => {
    const morphT = Math.max(0, Math.min(1, (v - 0.62) / 0.34));
    return buildSculpturalWaveD(fil, strandIndex, morphT, v, reducedMotion);
  });
  // Restrained depth-based opacity & stroke-weight modulation as strands weave into the helix
  const depthOpacity = useTransform(progress, (v) => {
    const morphT = Math.max(0, Math.min(1, (v - 0.62) / 0.34));
    const smoothF = morphT * morphT * (3 - 2 * morphT);
    const motionPhase = reducedMotion ? 0 : -v * Math.PI * 2.2;
    const zMid = Math.cos(Math.PI * SPIRAL_TURNS + strandPhase + motionPhase);
    const depthFactor = 0.72 + 0.28 * ((zMid + 1) * 0.5);
    return fil.opacity * (1 - smoothF + smoothF * depthFactor);
  });
  const depthWidth = useTransform(progress, (v) => {
    const morphT = Math.max(0, Math.min(1, (v - 0.62) / 0.34));
    const smoothF = morphT * morphT * (3 - 2 * morphT);
    const motionPhase = reducedMotion ? 0 : -v * Math.PI * 2.2;
    const zMid = Math.cos(Math.PI * SPIRAL_TURNS + strandPhase + motionPhase);
    const widthFactor = 0.88 + 0.24 * ((zMid + 1) * 0.5);
    return fil.strokeWidth * (1 - smoothF + smoothF * widthFactor);
  });

  if (fil.tier === 'core') {
    return (
      <MetallicSilkPath
        d={d}
        width={fil.strokeWidth}
        opacity={fil.opacity}
        warmth={fil.id === 'f0' ? 'gold' : 'deep'}
        shadow={fil.id === 'f0'}
      />
    );
  }

  return (
    <motion.path
      d={d}
      fill="none"
      stroke={fil.tier === 'ink' ? '#17283E' : '#B38B52'}
      style={{ strokeOpacity: depthOpacity, strokeWidth: depthWidth }}
      strokeLinecap="round"
    />
  );
};

export const BeyondWordsStage: React.FC<{
  progress: MotionValue<number>;
  language: LanguageCode;
}> = ({ progress, language }) => {
  const copy = BEYOND_WORDS_COPY[language];
  const isDevanagari = language === 'hi' || language === 'mr';
  const reducedMotion = Boolean(useReducedMotion());

  // Prominent multilingual typography integrated directly into asymmetric pockets around the sculptural waveform
  const multiOpacity = useTransform(progress, [0.22, 0.34, 0.66, 0.86], [0, 1, 1, 0.38]);
  const multiLift = useTransform(progress, [0.24, 0.72], [18, -10]);
  const silhouetteGlowOpacity = useTransform(progress, [0, 0.45, 0.85], [0.55, 0.85, 0.25]);
  const handoffOpacity = useTransform(progress, [0.78, 0.88, 1], [0, 1, 1]);

  const headingCls = isDevanagari
    ? 'devanagari-safe text-[clamp(2.25rem,4.4vw,4.25rem)] font-bold tracking-normal leading-[1.16] text-[#17283E]'
    : 'font-heading text-[clamp(2.7rem,5vw,5.15rem)] font-extrabold tracking-[-0.034em] leading-[1.01] text-[#17283E]';

  return (
    <div className="relative flex-1 min-h-0 w-full flex flex-col justify-between pt-4 pb-2">
      {/* Upper Headline Sanctuary — Strictly Non-Overlapping Beats */}
      <div className="relative z-10 w-full max-w-4xl mx-auto text-center min-h-[144px] sm:min-h-[164px] flex items-center justify-center">
        <NarrativeBeat
          progress={progress}
          window={{ inStart: null, inEnd: null, outStart: 0.24, outEnd: 0.29 }}
          className="absolute inset-x-0"
        >
          <h2 id="intake-title" className={headingCls}>
            {copy.expression.headline}
          </h2>
          <p
            className={`mt-4 text-[18px] lg:text-[21px] text-[#2A3B53] max-w-2xl mx-auto leading-relaxed ${
              isDevanagari ? 'devanagari-safe tracking-normal' : ''
            }`}
          >
            {copy.expression.supporting}
          </p>
        </NarrativeBeat>

        <NarrativeBeat
          progress={progress}
          window={{ inStart: 0.32, inEnd: 0.39, outStart: 0.61, outEnd: 0.66 }}
          className="absolute inset-x-0"
        >
          <h3 className={headingCls}>{copy.language.headline}</h3>
          <div
            className="mt-4 mx-auto h-[1.5px] w-48 bg-gradient-to-r from-transparent via-[#B38B52] to-transparent"
            aria-hidden="true"
          />
        </NarrativeBeat>

        <NarrativeBeat
          progress={progress}
          window={{ inStart: 0.69, inEnd: 0.76, outStart: null, outEnd: null }}
          className="absolute inset-x-0"
        >
          <h3 className={headingCls}>{copy.meaning.headline}</h3>
        </NarrativeBeat>
      </div>

      {/* Central Full-Width 14-Filament Sculptural Voice & Multilingual Pocket Composition */}
      <div className="relative w-full my-auto flex flex-col items-center">
        {/* Warm limestone relief glow beneath core speech silhouette */}
        <motion.div
          aria-hidden="true"
          style={{ opacity: silhouetteGlowOpacity }}
          className="pointer-events-none absolute inset-x-[10%] inset-y-[12%] rounded-full"
        >
          <div
            className="h-full w-full"
            style={{
              background:
                'radial-gradient(ellipse 68% 58% at 50% 50%, rgba(233,223,205,0.62) 0%, rgba(246,241,231,0.28) 55%, transparent 100%)',
            }}
          />
        </motion.div>

        {/* Expressive Integrated Multilingual Typography across Distinct Spatial Baselines (R09) */}
        <motion.div
          style={{ opacity: multiOpacity, y: multiLift }}
          className="pointer-events-none relative z-10 w-full max-w-[1320px] px-4 sm:px-10 mb-2 grid grid-cols-1 md:grid-cols-3 gap-3 items-end"
        >
          <p className="font-heading text-[clamp(1.5rem,2.45vw,2.3rem)] font-bold tracking-[-0.025em] text-[#17283E] text-center md:text-left">
            {copy.multilingualExpressions.en}
          </p>
          <p className="devanagari-safe text-[clamp(1.5rem,2.55vw,2.4rem)] font-bold text-[#7A592A] text-center md:translate-y-4">
            {copy.multilingualExpressions.hi}
          </p>
          <p className="devanagari-safe text-[clamp(1.5rem,2.45vw,2.3rem)] font-semibold text-[#1F344A] text-center md:text-right">
            {copy.multilingualExpressions.mr}
          </p>
        </motion.div>

        <svg
          viewBox="0 0 1440 420"
          preserveAspectRatio="none"
          className="relative z-10 w-full h-[260px] sm:h-[340px] lg:h-[400px] overflow-visible"
          aria-hidden="true"
        >
          {FILAMENTS.filter((f) => f.tier === 'ink').map((f) => (
            <SingleFilament
              key={f.id}
              fil={f}
              strandIndex={FILAMENTS.indexOf(f)}
              progress={progress}
              reducedMotion={reducedMotion}
            />
          ))}
          {FILAMENTS.filter((f) => f.tier === 'gold').map((f) => (
            <SingleFilament
              key={f.id}
              fil={f}
              strandIndex={FILAMENTS.indexOf(f)}
              progress={progress}
              reducedMotion={reducedMotion}
            />
          ))}
          {FILAMENTS.filter((f) => f.tier === 'core').map((f) => (
            <SingleFilament
              key={f.id}
              fil={f}
              strandIndex={FILAMENTS.indexOf(f)}
              progress={progress}
              reducedMotion={reducedMotion}
            />
          ))}
        </svg>
      </div>

      {/* Chapter 04 Handoff Cue */}
      <motion.div
        style={{ opacity: handoffOpacity }}
        className="pointer-events-none shrink-0 flex flex-col items-center gap-1 text-center pt-1"
      >
        <span
          className={`font-mono text-[11px] uppercase font-medium text-[#8A6836] ${
            isDevanagari ? 'devanagari-safe tracking-normal font-sans text-xs' : 'tracking-[0.16em]'
          }`}
        >
          {copy.meaning.handoffCue}
        </span>
        <ArrowDown className="h-3.5 w-3.5 text-[#8A6836]" aria-hidden="true" />
      </motion.div>
    </div>
  );
};

export const MobileBeyondWordsFlow: React.FC<{ language: LanguageCode }> = ({ language }) => {
  const copy = BEYOND_WORDS_COPY[language];
  const isDevanagari = language === 'hi' || language === 'mr';

  return (
    <div className="mx-auto max-w-3xl space-y-9 text-center">
      <div className="space-y-3">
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
          id="intake-title"
          className={
            isDevanagari
              ? 'devanagari-safe text-[2rem] sm:text-5xl font-bold text-[#17283E]'
              : 'font-heading text-[2.45rem] sm:text-5xl font-extrabold tracking-[-0.03em] text-[#17283E]'
          }
        >
          {copy.expression.headline}
        </h2>
        <p
          className={`text-[15.5px] sm:text-[17px] text-[#33465E] max-w-md mx-auto leading-relaxed ${
            isDevanagari ? 'devanagari-safe tracking-normal' : ''
          }`}
        >
          {copy.expression.supporting}
        </p>
      </div>

      {/* Portrait sculptural voice wave */}
      <svg viewBox="0 0 360 150" className="w-full max-w-md mx-auto h-36" fill="none" aria-hidden="true">
        <path
          d="M 4 75 C 48 112, 86 24, 134 75 C 182 126, 224 18, 274 75 C 308 108, 334 52, 356 75"
          stroke="#17283E"
          strokeOpacity="0.28"
          strokeWidth="1.25"
        />
        <path
          d="M 4 75 C 54 42, 92 118, 146 75 C 200 32, 238 114, 294 75 C 322 52, 342 90, 356 75"
          stroke="#B38B52"
          strokeOpacity="0.52"
          strokeWidth="1.5"
        />
        <MetallicSilkPath
          d="M 4 75 C 42 75, 64 18, 94 75 C 124 132, 150 6, 182 75 C 214 144, 240 12, 270 75 C 298 128, 318 36, 356 75"
          width={2.5}
          warmth="gold"
        />
      </svg>

      {/* Prominent Expressive Multilingual Statements */}
      <div className="space-y-4 py-1">
        <h3
          className={
            isDevanagari
              ? 'devanagari-safe text-2xl sm:text-3xl font-bold text-[#17283E]'
              : 'font-heading text-2xl sm:text-3xl font-bold text-[#17283E]'
          }
        >
          {copy.language.headline}
        </h3>
        <div className="space-y-3 text-[1.35rem] sm:text-2xl">
          <p className="font-heading font-extrabold text-[#17283E]">{copy.multilingualExpressions.en}</p>
          <p className="devanagari-safe font-bold text-[#8A6836]">{copy.multilingualExpressions.hi}</p>
          <p className="devanagari-safe font-bold text-[#293D53]">{copy.multilingualExpressions.mr}</p>
        </div>
      </div>

      {/* Unified multi-strand horizontal spiral & In Your Own Words */}
      <div className="space-y-4 pt-2">
        <svg viewBox="0 0 360 72" className="w-full max-w-sm mx-auto h-16" fill="none" aria-hidden="true">
          {([
            { offset: 0.0, radius: 18, stroke: '#17283E', opacity: 0.34, width: 1.15 },
            { offset: 1.25, radius: 22, stroke: '#B38B52', opacity: 0.62, width: 1.45 },
            { offset: 2.5, radius: 16, stroke: '#D8BD91', opacity: 0.72, width: 1.35 },
            { offset: 3.75, radius: 20, stroke: '#17283E', opacity: 0.28, width: 1.0 },
            { offset: 5.0, radius: 14, stroke: '#8A6836', opacity: 0.92, width: 2.0 },
          ] as const).map((s, idx) => {
            const pts = Array.from({ length: 49 }, (_, i) => {
              const u = i / 48;
              const env = 0.35 + 0.65 * Math.sin(Math.PI * u) ** 0.55;
              const y = 36 + Math.sin(u * Math.PI * 2 * 3 + s.offset) * s.radius * env;
              return `${(u * 360).toFixed(1)},${y.toFixed(1)}`;
            }).join(' ');
            return (
              <polyline
                key={idx}
                points={pts}
                stroke={s.stroke}
                strokeOpacity={s.opacity}
                strokeWidth={s.width}
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            );
          })}
        </svg>
        <h3
          className={
            isDevanagari
              ? 'devanagari-safe text-2xl sm:text-3xl font-bold text-[#17283E]'
              : 'font-heading text-3xl sm:text-4xl font-bold tracking-[-0.025em] text-[#17283E]'
          }
        >
          {copy.meaning.headline}
        </h3>
        <div className="flex flex-col items-center gap-1 pt-1">
          <span
            className={`font-mono text-[11px] uppercase text-[#8A6836] ${
              isDevanagari ? 'devanagari-safe tracking-normal font-sans text-xs' : 'tracking-[0.15em]'
            }`}
          >
            {copy.meaning.handoffCue}
          </span>
          <ArrowDown className="h-3.5 w-3.5 text-[#8A6836]" aria-hidden="true" />
        </div>
      </div>
    </div>
  );
};
