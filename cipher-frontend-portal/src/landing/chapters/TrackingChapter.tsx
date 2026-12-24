import React, { useRef } from 'react';
import { motion, MotionValue, useScroll, useTransform } from 'motion/react';
import { ArrowDown, ArrowRight } from 'lucide-react';
import horizonReliefPlateImg from '../../assets/landing/horizon-relief-plate.webp';
import { LanguageCode } from '../../types/cipher';
import { ChapterChrome, MetallicSilkPath, NarrativeBeat } from '../cinematic';
import { HORIZON_COPY } from '../horizonData';
import { Reveal, useCinematic } from '../primitives';

// Smooth continuous S-curve golden path seated directly inside the sculpted sandstone canyon floor
const HORIZON_ARRIVAL_THREAD = 'M 720 -10 L 720 422';
const TERRAIN_CANYON_PATH =
  'M 720 422 C 795 452, 838 496, 762 544 C 668 602, 538 616, 566 694 C 588 756, 688 806, 720 860 L 720 912';

const HorizonHybridEnvironment: React.FC<{ progress: MotionValue<number> }> = ({ progress }) => {
  const plateScale = useTransform(progress, [0, 0.7, 1], [1.0, 1.07, 1.13]);
  const plateY = useTransform(progress, [0, 1], [12, -26]);
  // Delayed exit mist so terrain stays substantial until returning Ch08 emblem establishes presence (T01, 23.7)
  const calmExitVeil = useTransform(progress, [0.82, 0.96, 1], [0, 0.36, 0.64]);
  const canyonProgress = useTransform(progress, [0, 0.82], [0.28, 1]);

  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
      {/* Shared Architectural Bas-Relief Landscape Plate (continues straight out of Ch06 open doorway) */}
      <motion.div
        style={{ scale: plateScale, y: plateY }}
        className="absolute inset-0 origin-center"
      >
        <img
          src={horizonReliefPlateImg}
          alt=""
          className="h-full w-full object-cover object-center contrast-[1.06] sepia-[0.06]"
        />
      </motion.div>

      {/* Luminous Warm Ivory Upper-Sky & Seam-Matched Top Fade protecting Editorial Headline Contrast */}
      <div
        className="absolute inset-0"
        style={{
          background:
            'linear-gradient(180deg, rgba(248,247,243,0.96) 0%, rgba(248,247,243,0.72) 22%, rgba(250,247,239,0.34) 44%, rgba(250,247,239,0.03) 68%, rgba(248,247,243,0.1) 100%)',
        }}
      />

      {/* Unified Arrival Filament -> Horizon Threshold -> Sculpted Terrain Golden Path */}
      <svg
        viewBox="0 0 1440 900"
        preserveAspectRatio="xMidYMid slice"
        className="absolute inset-0 h-full w-full"
      >
        <defs>
          <linearGradient id="horizon-drop-fade" x1="720" y1="0" x2="720" y2="430" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#8A6836" stopOpacity="0.95" />
            <stop offset="55%" stopColor="#A8895E" stopOpacity="0.6" />
            <stop offset="92%" stopColor="#B38B52" stopOpacity="0.24" />
            <stop offset="100%" stopColor="#FAF7EF" stopOpacity="0" />
          </linearGradient>
        </defs>

        {/* Soft vertical filament dissolving gracefully down to distant horizon ridge pass */}
        <path
          d={HORIZON_ARRIVAL_THREAD}
          fill="none"
          stroke="url(#horizon-drop-fade)"
          strokeWidth={3.2}
        />

        {/* Subtle warm stone trough under canyon path integrating it physically into the terrain */}
        <motion.path
          d={TERRAIN_CANYON_PATH}
          fill="none"
          stroke="#CDBB9E"
          strokeWidth={13}
          strokeLinecap="round"
          strokeOpacity={0.58}
          style={{ pathLength: canyonProgress }}
        />
        <MetallicSilkPath d={TERRAIN_CANYON_PATH} width={4.3} warmth="gold" />

        {/* Seam Lock downward to Chapter 08 Crown (720, 900) */}
        <line x1="720" y1="860" x2="720" y2="900" stroke="#8A6836" strokeWidth={3.8} />
        <line x1="720" y1="860" x2="720" y2="900" stroke="#FFFDF7" strokeOpacity={0.68} strokeWidth={1.1} />
      </svg>

      {/* Calm atmospheric horizon soften near 0.74 -> 1.00 preparing Ch08 brand sanctuary */}
      <motion.div
        style={{ opacity: calmExitVeil }}
        className="absolute inset-0 bg-[#F8F7F3]"
      />
    </div>
  );
};

const DesktopHorizonChapter: React.FC<{
  language: LanguageCode;
  onSignIn?: () => void;
}> = ({ language, onSignIn }) => {
  const ref = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start start', 'end end'] });
  const copy = HORIZON_COPY[language];
  const isDevanagari = language === 'hi' || language === 'mr';

  const headingCls = isDevanagari
    ? 'devanagari-safe text-[clamp(2.25rem,4.3vw,4.15rem)] font-bold tracking-normal leading-[1.16] text-[#17283E]'
    : 'font-heading text-[clamp(2.6rem,4.7vw,4.65rem)] font-extrabold tracking-[-0.032em] leading-[1.02] text-[#17283E]';

  const handoffOpacity = useTransform(scrollYProgress, [0.76, 0.88, 1], [0, 1, 1]);

  return (
    <section
      id="tracking"
      ref={ref}
      aria-labelledby="tracking-title"
      data-tone="stone"
      className="relative scroll-mt-20"
      style={{ height: '195vh' }}
    >
      <div className="sticky top-0 h-screen overflow-hidden">
        <HorizonHybridEnvironment progress={scrollYProgress} />

        {/* Soft Ivory Atmospheric Halo Protecting Upper-Left Narrative Column */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute top-0 left-0 w-[64%] max-w-[760px] h-[68%]"
          style={{
            background:
              'radial-gradient(ellipse 84% 72% at 24% 36%, rgba(250,247,239,0.95) 0%, rgba(250,247,239,0.68) 54%, transparent 100%)',
          }}
        />

        <div className="relative z-10 h-full w-full max-w-[1440px] mx-auto px-6 lg:px-10 pt-20 pb-5 flex flex-col justify-between">
          <ChapterChrome
            chapterNum={copy.chapterNum}
            chapterLabel={copy.chapterLabel}
            language={language}
            progress={scrollYProgress}
          />

          <div className="relative my-auto w-full max-w-[38rem] min-h-[250px] flex items-center">
            <NarrativeBeat
              progress={scrollYProgress}
              window={{ inStart: null, inEnd: null, outStart: 0.25, outEnd: 0.31 }}
              className="w-full"
            >
              <h2 id="tracking-title" className={headingCls}>
                <span className="block">{copy.visibilityHeadline[0]}</span>
                <span className="block text-[#8A6836] mt-1">{copy.visibilityHeadline[1]}</span>
              </h2>
              <div className="mt-5 h-[1.5px] w-24 bg-[#B38B52]" aria-hidden="true" />
              <p
                className={`mt-5 text-[18px] lg:text-[21px] font-medium text-[#1F3248] leading-[1.55] ${
                  isDevanagari ? 'devanagari-safe leading-[1.75]' : ''
                }`}
              >
                {copy.supporting}
              </p>
            </NarrativeBeat>

            <NarrativeBeat
              progress={scrollYProgress}
              window={{ inStart: 0.34, inEnd: 0.41, outStart: 0.63, outEnd: 0.69 }}
              className="absolute inset-x-0"
            >
              <h3 className={headingCls}>{copy.continuityHeadline}</h3>
              <div className="mt-5 h-[1.5px] w-28 bg-[#B38B52]" aria-hidden="true" />
              <p
                className={`mt-5 text-[18px] lg:text-[20.5px] font-medium text-[#22354C] leading-[1.55] ${
                  isDevanagari ? 'devanagari-safe leading-[1.75]' : ''
                }`}
              >
                {copy.supporting}
              </p>
            </NarrativeBeat>

            <NarrativeBeat
              progress={scrollYProgress}
              window={{ inStart: 0.72, inEnd: 0.79, outStart: null, outEnd: null }}
              className="absolute inset-x-0"
            >
              <h3 className={headingCls}>{copy.reassuranceHeadline}</h3>
              <div className="mt-5 h-[1.5px] w-24 bg-[#B38B52]" aria-hidden="true" />
              <p
                className={`mt-5 text-[17px] lg:text-[19px] font-medium text-[#33465E] leading-[1.55] ${
                  isDevanagari ? 'devanagari-safe leading-[1.75]' : ''
                }`}
              >
                {copy.supporting}
              </p>

              {onSignIn && (
                <button
                  type="button"
                  onClick={onSignIn}
                  className={`mt-5 inline-flex items-center gap-2 text-[14.5px] font-semibold text-[#8A6836] hover:text-[#17283E] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B38B52] rounded px-1 py-0.5 ${
                    isDevanagari ? 'devanagari-safe tracking-normal' : ''
                  }`}
                >
                  <span>{copy.portalCta}</span>
                  <ArrowRight className="w-4 h-4" />
                </button>
              )}
            </NarrativeBeat>
          </div>

          <motion.div
            style={{ opacity: handoffOpacity }}
            className="pointer-events-none shrink-0 flex flex-col items-center gap-1 text-center"
          >
            <span
              className={`font-mono text-[11px] uppercase font-medium text-[#8A6836] ${
                isDevanagari ? 'devanagari-safe tracking-normal font-sans text-xs' : 'tracking-[0.16em]'
              }`}
            >
              {copy.handoffCue}
            </span>
            <ArrowDown className="h-3.5 w-3.5 text-[#8A6836]" aria-hidden="true" />
          </motion.div>
        </div>
      </div>
    </section>
  );
};

export const TrackingChapter: React.FC<{
  language?: LanguageCode;
  onSignIn?: () => void;
}> = ({ language = 'en', onSignIn }) => {
  const { pinned } = useCinematic();
  const copy = HORIZON_COPY[language];
  const isDevanagari = language === 'hi' || language === 'mr';

  if (pinned) {
    return <DesktopHorizonChapter language={language} onSignIn={onSignIn} />;
  }

  return (
    <section
      id="tracking"
      aria-labelledby="tracking-title"
      data-tone="stone"
      className="relative scroll-mt-20 bg-[#F8F7F3]/90 py-20 md:py-24"
    >
      <div className="relative z-10 max-w-4xl mx-auto px-5 sm:px-6 lg:px-8 space-y-8">
        <div
          className={`flex items-center gap-2.5 font-mono text-[11px] font-medium uppercase ${
            isDevanagari ? 'devanagari-safe tracking-normal' : 'tracking-[0.18em]'
          }`}
        >
          <span className="text-[#8A6836] font-semibold">
            {language === 'en' ? `Chapter ${copy.chapterNum}` : `अध्याय ${copy.chapterNum}`}
          </span>
          <span className="h-px w-7 bg-[#D8BD91]" aria-hidden="true" />
          <span className="text-[#5C6778]">{copy.chapterLabel}</span>
        </div>

        <Reveal>
          <h2
            id="tracking-title"
            className={`font-heading text-[2.3rem] font-extrabold text-[#17283E] tracking-[-0.025em] leading-[1.08] ${
              isDevanagari ? 'devanagari-safe leading-[1.18]' : ''
            }`}
          >
            <span className="block">{copy.visibilityHeadline[0]}</span>
            <span className="block text-[#8A6836] mt-1">{copy.visibilityHeadline[1]}</span>
          </h2>
          <p
            className={`mt-3 text-[16px] font-medium text-[#2A3B53] leading-[1.6] ${
              isDevanagari ? 'devanagari-safe leading-[1.78]' : ''
            }`}
          >
            {copy.continuityHeadline}
          </p>
        </Reveal>

        {/* Mobile Hybrid Relief Terrain Snapshot with Seamless Embedded Golden Path */}
        <Reveal delay={0.06}>
          <div className="relative overflow-hidden rounded-2xl border border-[#E8E4DC] aspect-[16/10] bg-[#FAF7EF]">
            <img
              src={horizonReliefPlateImg}
              alt=""
              className="h-full w-full object-cover object-center"
              loading="lazy"
            />
            <svg viewBox="0 0 360 225" className="absolute inset-0 w-full h-full" aria-hidden="true">
              <path d="M 180 0 C 180 38, 214 74, 224 126" fill="none" stroke="#A8895E" strokeWidth="1.7" />
              <MetallicSilkPath
                d="M 224 126 C 178 138, 98 144, 108 172 C 118 198, 176 202, 180 225"
                width={2.6}
                warmth="gold"
              />
            </svg>
          </div>
        </Reveal>

        <Reveal delay={0.1}>
          <div className="border-l-2 border-[#B38B52] pl-4 space-y-2.5">
            <p
              className={`font-heading text-[1.2rem] font-bold text-[#17283E] ${
                isDevanagari ? 'devanagari-safe leading-[1.45]' : ''
              }`}
            >
              {copy.reassuranceHeadline}
            </p>
            <p
              className={`text-[15.5px] text-[#33465E] leading-[1.6] ${
                isDevanagari ? 'devanagari-safe leading-[1.78]' : ''
              }`}
            >
              {copy.supporting}
            </p>
            {onSignIn && (
              <button
                type="button"
                onClick={onSignIn}
                className={`mt-2 inline-flex items-center gap-2 text-[14.5px] font-semibold text-[#8A6836] hover:text-[#17283E] transition-colors ${
                  isDevanagari ? 'devanagari-safe tracking-normal' : ''
                }`}
              >
                <span>{copy.portalCta}</span>
                <ArrowRight className="w-4 h-4" />
              </button>
            )}
          </div>
        </Reveal>
      </div>
    </section>
  );
};
