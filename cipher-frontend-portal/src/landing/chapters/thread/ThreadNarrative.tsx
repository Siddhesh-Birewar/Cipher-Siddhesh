import React from 'react';
import { motion, MotionValue, useTransform } from 'motion/react';
import { ArrowDown } from 'lucide-react';
import { LanguageCode } from '../../../types/cipher';
import { NarrativeBeat } from '../../cinematic';
import { UNBROKEN_THREAD_COPY } from '../../unbrokenThreadData';

interface ThreadNarrativeProps {
  progress: MotionValue<number>;
  language: LanguageCode;
}

/**
 * Non-overlapping three-movement editorial narrative integrated into the open center band.
 */
export const ThreadNarrative: React.FC<ThreadNarrativeProps> = ({ progress, language }) => {
  const copy = UNBROKEN_THREAD_COPY[language];
  const isDevanagari = language === 'hi' || language === 'mr';

  const m1RuleScale = useTransform(progress, [0, 0.24], [0.35, 1]);
  const m2RuleScale = useTransform(progress, [0.36, 0.56], [0.22, 1]);
  const handoffOpacity = useTransform(progress, [0.74, 0.84, 1], [0, 1, 1]);

  const headingClass = isDevanagari
    ? 'devanagari-safe text-[clamp(2.3rem,4.4vw,4.25rem)] font-bold tracking-normal leading-[1.16] text-[#17283E]'
    : 'font-heading text-[clamp(2.7rem,5vw,5rem)] font-extrabold tracking-[-0.036em] leading-[1.0] text-[#17283E]';

  const bodyClass = `mt-4 text-[18px] lg:text-[21px] font-normal text-[#26384F] max-w-xl mx-auto leading-relaxed ${
    isDevanagari ? 'devanagari-safe tracking-normal' : ''
  }`;

  return (
    <div className="pointer-events-none relative flex-1 min-h-0 flex items-center justify-center px-4">
      <div
        aria-hidden="true"
        className="absolute inset-x-0 top-[20%] h-[56%] mx-auto max-w-3xl"
        style={{
          background:
            'radial-gradient(ellipse 68% 58% at 50% 48%, rgba(248,247,243,0.88) 0%, rgba(248,247,243,0.48) 58%, transparent 100%)',
        }}
      />

      <div className="relative z-10 w-full max-w-[560px] lg:max-w-[660px] xl:max-w-[700px] mx-auto -mt-6 text-center min-h-[190px] flex items-center justify-center">
        <NarrativeBeat
          progress={progress}
          window={{ inStart: null, inEnd: null, outStart: 0.27, outEnd: 0.32 }}
          className="absolute inset-x-0"
        >
          <h2 id="evidence-title" className={headingClass}>
            {copy.details.headline}
          </h2>
          <motion.div
            style={{ scaleX: m1RuleScale }}
            className="mt-5 mx-auto h-[1.5px] w-44 sm:w-56 origin-center bg-gradient-to-r from-transparent via-[#B38B52] to-transparent"
            aria-hidden="true"
          />
          <p className={bodyClass}>{copy.details.supporting}</p>
        </NarrativeBeat>

        <NarrativeBeat
          progress={progress}
          window={{ inStart: 0.35, inEnd: 0.42, outStart: 0.62, outEnd: 0.67 }}
          className="absolute inset-x-0"
        >
          <h3 className={headingClass}>
            <span className="block">{copy.connection.headlineLines[0]}</span>
            <span className="block text-[#8A6836]">{copy.connection.headlineLines[1]}</span>
          </h3>
          <motion.div
            style={{ scaleX: m2RuleScale }}
            className="mt-5 mx-auto h-[1.5px] w-48 sm:w-64 origin-center bg-gradient-to-r from-transparent via-[#B38B52] to-transparent"
            aria-hidden="true"
          />
          <p className={bodyClass}>{copy.connection.supporting}</p>
        </NarrativeBeat>

        <NarrativeBeat
          progress={progress}
          window={{ inStart: 0.7, inEnd: 0.77, outStart: null, outEnd: null }}
          className="absolute inset-x-0"
        >
          <h3 className={headingClass}>{copy.continuation.headline}</h3>
          <div
            className="mt-5 mx-auto h-[1.5px] w-44 bg-gradient-to-r from-transparent via-[#B38B52] to-transparent"
            aria-hidden="true"
          />
          <p className={bodyClass}>{copy.continuation.supporting}</p>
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
          style={{ textShadow: '0 0 12px rgba(248,247,243,0.95), 0 0 5px #F8F7F3' }}
        >
          {copy.continuation.handoffCue}
        </span>
        <ArrowDown className="h-3.5 w-3.5 text-[#17283E]/70" aria-hidden="true" />
      </motion.div>
    </div>
  );
};
