import React from 'react';
import { motion, MotionValue, useTransform } from 'motion/react';
import { LanguageCode } from '../types/cipher';

/**
 * Shared boundary & material contract across all 8 CIPHER landing chapters (1440x900 reference frame).
 */
export const CHAPTER_SEAMS = {
  // Ch02 -> Ch03: horizontal waveform centerline
  voiceCenterY: 450,
  // Ch03 -> Ch04: 7 staggered editorial baselines flowing out of the morphing voice waveform
  baselineYs: [200, 285, 368, 450, 532, 615, 700] as const,
  // Ch04 -> Ch05: 7 vertical silk anchors aligned at bottom of Ch04 (y=900) and top of Ch05 (y=0)
  strandXs: [190, 315, 470, 720, 970, 1125, 1250] as const,
  // Ch05 -> Ch06 -> Ch07 -> Ch08: central brass axis
  centralAxisX: 720,
  vanishingY: 412,
} as const;

export interface NarrativeBeatWindow {
  /** Progress at which this beat begins entering (null = already visible at 0) */
  inStart: number | null;
  /** Progress at which this beat finishes entering */
  inEnd: number | null;
  /** Progress at which this beat begins leaving (null = stays visible through 1) */
  outStart: number | null;
  /** Progress at which this beat is completely hidden (must precede next beat's inStart) */
  outEnd: number | null;
}

/**
 * Non-overlapping headline beat wrapper driven strictly by continuous scroll progress.
 * Guarantees outgoing text reaches opacity 0 before incoming text becomes visible,
 * preventing collision and Devanagari glyph clipping across EN / HI / MR.
 */
export const NarrativeBeat: React.FC<{
  progress: MotionValue<number>;
  window: NarrativeBeatWindow;
  className?: string;
  children: React.ReactNode;
}> = ({ progress, window: w, className = '', children }) => {
  const inputRange: number[] = [];
  const opacityRange: number[] = [];
  const yRange: number[] = [];

  if (w.inStart !== null && w.inEnd !== null) {
    inputRange.push(0, w.inStart, w.inEnd);
    opacityRange.push(0, 0, 1);
    yRange.push(18, 18, 0);
  } else {
    inputRange.push(0);
    opacityRange.push(1);
    yRange.push(0);
  }

  if (w.outStart !== null && w.outEnd !== null) {
    inputRange.push(w.outStart, w.outEnd, 1);
    opacityRange.push(1, 0, 0);
    yRange.push(0, -18, -18);
  } else {
    inputRange.push(1);
    opacityRange.push(1);
    yRange.push(0);
  }

  const opacity = useTransform(progress, inputRange, opacityRange);
  const y = useTransform(progress, inputRange, yRange);

  return (
    <motion.div
      style={{ opacity, y }}
      className={`will-change-transform ${className}`}
    >
      {children}
    </motion.div>
  );
};

/**
 * Restrained Chapter Top Chrome (Phase 2.1A — G06):
 * Preserves editorial chapter identity and clean brass progress bar without
 * noisy internal state-machine movement tags.
 */
export const ChapterChrome: React.FC<{
  chapterNum: string;
  chapterLabel: string;
  language: LanguageCode;
  progress: MotionValue<number>;
}> = ({ chapterNum, chapterLabel, language, progress }) => {
  const isDevanagari = language === 'hi' || language === 'mr';
  const barScaleX = useTransform(progress, [0, 1], [0.06, 1]);

  return (
    <div className="w-full shrink-0 flex items-center justify-between gap-4 pb-1">
      <div
        className={`flex items-center gap-2.5 font-mono text-[11px] font-medium uppercase ${
          isDevanagari ? 'devanagari-safe tracking-normal' : 'tracking-[0.18em]'
        }`}
      >
        <span className="text-[#8A6836] font-semibold">
          {language === 'en' ? `Chapter ${chapterNum}` : `अध्याय ${chapterNum}`}
        </span>
        <span className="h-px w-7 bg-[#D8BD91]" aria-hidden="true" />
        <span className="text-[#5C6778]">{chapterLabel}</span>
      </div>

      <div className="hidden sm:block h-[1.5px] w-36 lg:w-44 bg-[#E8E4DC] overflow-hidden rounded-full">
        <motion.div
          style={{ scaleX: barScaleX }}
          className="h-full origin-left bg-gradient-to-r from-[#8A6836] via-[#B38B52] to-[#D8BD91]"
        />
      </div>
    </div>
  );
};

/**
 * Metallic-Silk SVG Strand (Phase 2.1A — G05):
 * Renders a layered multi-tone antique brass stroke (soft cast shadow + darker casing + warm gold core + subtle ivory crest highlight)
 * so every continuous thread has tangible material presence rather than a flat hairline.
 */
export const MetallicSilkPath: React.FC<{
  d: string | MotionValue<string>;
  width?: number;
  opacity?: number | MotionValue<number>;
  warmth?: 'deep' | 'gold' | 'soft';
  shadow?: boolean;
}> = ({ d, width = 2.4, opacity = 1, warmth = 'gold', shadow = true }) => {
  const coreColor =
    warmth === 'deep' ? '#8A6836' : warmth === 'soft' ? '#C7A977' : '#B38B52';

  return (
    <motion.g style={{ opacity }}>
      {shadow && (
        <motion.path
          d={d}
          transform="translate(0 2.4)"
          fill="none"
          stroke="#4E3A1C"
          strokeOpacity={0.14}
          strokeWidth={width * 1.65}
          strokeLinecap="round"
        />
      )}
      <motion.path
        d={d}
        fill="none"
        stroke="#7D5D2F"
        strokeOpacity={0.68}
        strokeWidth={width * 1.18}
        strokeLinecap="round"
      />
      <motion.path
        d={d}
        fill="none"
        stroke={coreColor}
        strokeWidth={width}
        strokeLinecap="round"
      />
      <motion.path
        d={d}
        fill="none"
        stroke="#FFFDF7"
        strokeOpacity={0.62}
        strokeWidth={Math.max(0.6, width * 0.28)}
        strokeLinecap="round"
      />
    </motion.g>
  );
};
