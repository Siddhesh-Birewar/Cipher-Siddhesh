import React from 'react';
import { motion, MotionValue, useTransform } from 'motion/react';
import { ArrowDown } from 'lucide-react';
import { LanguageCode } from '../../../types/cipher';
import { NarrativeBeat } from '../../cinematic';
import { GOLDEN_PASSAGE_COPY } from '../../goldenPassageData';

interface NarrativeProps {
  progress: MotionValue<number>;
  language: LanguageCode;
}

/**
 * Non-overlapping four-beat editorial narrative centered cleanly inside the
 * luminous architectural passage aperture.
 */
export const PassageNarrative: React.FC<NarrativeProps> = ({ progress, language }) => {
  const copy = GOLDEN_PASSAGE_COPY[language];
  const isDevanagari = language === 'hi' || language === 'mr';

  const openRuleScale = useTransform(progress, [0, 0.14], [0.35, 1]);
  const respRuleScale = useTransform(progress, [0.42, 0.56], [0.22, 1]);
  const handoffOpacity = useTransform(progress, [0.76, 0.86, 1], [0, 1, 1]);

  const headingClass = isDevanagari
    ? 'devanagari-safe text-[clamp(2.35rem,4.5vw,4.35rem)] font-bold tracking-normal leading-[1.15] text-[#17283E]'
    : 'font-heading text-[clamp(2.75rem,5.2vw,5.4rem)] font-extrabold tracking-[-0.036em] leading-[0.98] text-[#17283E]';

  const bodyClass = `mt-4 text-[17px] lg:text-[20px] font-normal text-[#33465E] max-w-2xl mx-auto leading-relaxed ${
    isDevanagari ? 'devanagari-safe tracking-normal' : ''
  }`;

  return (
    <div className="pointer-events-none relative flex-1 min-h-0 flex items-center justify-center px-4">
      <div
        aria-hidden="true"
        className="pointer-events-none fixed sm:absolute -inset-x-24 -inset-y-16"
        style={{
          background:
            'radial-gradient(ellipse 38% 32% at 50% 48%, rgba(248,247,243,0.88) 0%, rgba(248,247,243,0.45) 48%, rgba(248,247,243,0) 82%)',
        }}
      />

      <div className="relative z-10 w-full max-w-5xl mx-auto -mt-12 sm:-mt-16 text-center min-h-[190px] flex items-center justify-center">
        <NarrativeBeat
          progress={progress}
          window={{ inStart: null, inEnd: null, outStart: 0.14, outEnd: 0.19 }}
          className="absolute inset-x-0"
        >
          <h2 id="routing-title" className={headingClass}>
            {copy.opening.headline}
          </h2>
          <motion.div
            style={{ scaleX: openRuleScale }}
            className="mt-5 mx-auto h-[1.5px] w-44 sm:w-56 origin-center bg-gradient-to-r from-transparent via-[#B38B52] to-transparent"
            aria-hidden="true"
          />
          <p className={bodyClass}>{copy.opening.subline}</p>
        </NarrativeBeat>

        <NarrativeBeat
          progress={progress}
          window={{ inStart: 0.21, inEnd: 0.27, outStart: 0.35, outEnd: 0.4 }}
          className="absolute inset-x-0"
        >
          <h3 className={headingClass}>{copy.understanding.headline}</h3>
          <div
            className="mt-5 mx-auto h-[1.5px] w-40 bg-gradient-to-r from-transparent via-[#B38B52] to-transparent"
            aria-hidden="true"
          />
          <p className={bodyClass}>{copy.understanding.body}</p>
        </NarrativeBeat>

        <NarrativeBeat
          progress={progress}
          window={{ inStart: 0.42, inEnd: 0.48, outStart: 0.65, outEnd: 0.7 }}
          className="absolute inset-x-0"
        >
          <h3 className={headingClass}>
            <span className="block">{copy.responsibility.headlineLines[0]}</span>
            <span className="block text-[#263C57]">{copy.responsibility.headlineLines[1]}</span>
          </h3>
          <motion.div
            style={{ scaleX: respRuleScale }}
            className="mt-5 mx-auto h-[1.5px] w-48 sm:w-64 origin-center bg-gradient-to-r from-transparent via-[#B38B52] to-transparent"
            aria-hidden="true"
          />
          <p className={bodyClass}>{copy.responsibility.body}</p>
        </NarrativeBeat>

        <NarrativeBeat
          progress={progress}
          window={{ inStart: 0.72, inEnd: 0.79, outStart: null, outEnd: null }}
          className="absolute inset-x-0"
        >
          <h3 className={headingClass}>
            <span className="block">{copy.connection.headlineLines[0]}</span>
            <span className="block text-[#8A6836]">{copy.connection.headlineLines[1]}</span>
          </h3>
          <div
            className="mt-5 mx-auto h-[1.5px] w-44 bg-gradient-to-r from-transparent via-[#B38B52] to-transparent"
            aria-hidden="true"
          />
          <p className={bodyClass}>{copy.connection.body}</p>
        </NarrativeBeat>
      </div>

      <motion.div
        style={{ opacity: handoffOpacity }}
        className="pointer-events-none absolute inset-x-0 bottom-5 flex flex-col items-center gap-1 text-center"
      >
        <span
          className={`font-mono text-[11px] font-medium uppercase text-[#8A6836] px-3 py-0.5 ${
            isDevanagari ? 'devanagari-safe tracking-normal font-sans text-xs' : 'tracking-[0.16em]'
          }`}
          style={{ textShadow: '0 0 10px rgba(248,247,243,0.95), 0 0 4px #F8F7F3' }}
        >
          {copy.connection.handoffLabel}
        </span>
        <ArrowDown className="h-3.5 w-3.5 text-[#8A6836]" aria-hidden="true" />
      </motion.div>
    </div>
  );
};
