import React from 'react';
import { motion, useReducedMotion } from 'motion/react';
import { ArrowDown, ArrowRight } from 'lucide-react';
import { LanguageCode } from '../../types/cipher';
import { LANDING_COPY } from '../copy';
import { EASE, MonoTag, fingerprintPaths } from '../primitives';

interface HeroProps {
  language: LanguageCode;
  onReport: () => void;
  onDiscover: () => void;
  heroSectionRef: React.RefObject<HTMLElement | null>;
  heroStageRef: React.RefObject<HTMLDivElement | null>;
  sceneReady: boolean;
}

const FALLBACK_PATHS = fingerprintPaths(200, 200, 12, 14, 14);
const FALLBACK_TIERS = [
  FALLBACK_PATHS.slice(0, 4),
  FALLBACK_PATHS.slice(4, 8),
  FALLBACK_PATHS.slice(8, 12),
];

const HeroFingerprintFallback: React.FC<{ reduce: boolean }> = ({ reduce: _reduce }) => {
  return (
    <div className="relative flex h-full w-full items-center justify-center">
      <svg
        viewBox="0 0 400 420"
        className="h-full max-h-[450px] w-full max-w-[450px] overflow-visible drop-shadow-[0_28px_46px_rgba(23,40,62,0.14)]"
        fill="none"
        aria-hidden="true"
      >
        <defs>
          <clipPath id="cipher-emblem-pad-clip">
            <ellipse cx="200" cy="210" rx="130" ry="160" />
          </clipPath>
        </defs>
        {/* Sandstone outer plinth & antique brass rim */}
        <ellipse cx="200" cy="210" rx="154" ry="184" fill="#E9DFCD" stroke="#B38B52" strokeWidth="1.5" />
        {/* Solid institutional navy backing & antique brass outer bezel */}
        <ellipse cx="200" cy="210" rx="146" ry="176" fill="#17283E" stroke="#D8BD91" strokeWidth="2.2" />
        {/* Warm ivory sculpted center pad & inner brass bezel */}
        <ellipse cx="200" cy="210" rx="134" ry="164" fill="#F4EFE6" stroke="#B38B52" strokeWidth="1.6" />
        <line x1="200" y1="54" x2="200" y2="366" stroke="#E4DDD0" strokeWidth="1" />
        <line x1="74" y1="210" x2="326" y2="210" stroke="#E4DDD0" strokeWidth="0.9" strokeDasharray="3 4" />

        <g clipPath="url(#cipher-emblem-pad-clip)">
          {FALLBACK_TIERS.map((paths, tierIdx) => (
            <g key={tierIdx}>
              {paths.map((d, idx) => (
                <path
                  key={idx}
                  d={d}
                  stroke="#17283E"
                  strokeOpacity={tierIdx === 0 ? 0.94 : tierIdx === 1 ? 0.88 : 0.8}
                  strokeWidth={tierIdx === 0 ? 1.85 : 1.55}
                  strokeLinecap="round"
                />
              ))}
            </g>
          ))}
        </g>
      </svg>
    </div>
  );
};

export const HeroChapter: React.FC<HeroProps> = ({
  language,
  onReport,
  onDiscover,
  heroSectionRef,
  heroStageRef,
  sceneReady,
}) => {
  const copy = LANDING_COPY[language];
  const reduce = Boolean(useReducedMotion());
  const isDevanagari = language === 'hi' || language === 'mr';

  return (
    <section
      id="home"
      ref={heroSectionRef}
      aria-labelledby="hero-title"
      className="relative overflow-x-clip"
    >
      <div className="relative min-h-[100svh] flex items-center pt-20 sm:pt-24 pb-28 sm:pb-16 overflow-x-clip">
        <div className="relative w-full max-w-[1380px] mx-auto px-5 sm:px-8 lg:px-12 grid grid-cols-1 lg:grid-cols-[minmax(0,0.46fr)_minmax(0,0.54fr)] gap-8 lg:gap-10 xl:gap-14 items-center">
          {/* Left column (~46%): Title-sequence editorial typography & immediate CTAs */}
          <div className="relative z-10">
            <motion.div
              initial={reduce ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.35, ease: EASE }}
            >
              <MonoTag tone="brass">{copy.heroChapterTag}</MonoTag>
            </motion.div>

            <h1
              id="hero-title"
              className={`mt-3 sm:mt-5 font-heading font-extrabold text-[#17283E] devanagari-safe ${
                isDevanagari
                  ? 'text-[32px] leading-[1.18] sm:text-[50px] xl:text-[64px] tracking-normal'
                  : 'text-[clamp(2.1rem,4.9vw,5.25rem)] leading-[1.02] tracking-[-0.032em]'
              }`}
            >
              {copy.heroHeadline.map((line, i) => {
                const isLast = i === copy.heroHeadline.length - 1;
                return (
                  <span key={i} className="block overflow-hidden pt-[0.06em] pb-[0.14em] -mt-[0.06em]">
                    <motion.span
                      className="block"
                      initial={reduce ? false : { y: '100%', opacity: 0 }}
                      animate={{ y: '0%', opacity: 1 }}
                      transition={{ duration: 0.55, delay: 0.08 + i * 0.1, ease: EASE }}
                    >
                      {isLast ? (
                        <span className="relative inline-block text-[#17283E]">
                          {line}
                          <motion.span
                            aria-hidden="true"
                            className="absolute left-0 right-0 bottom-[0.02em] h-[0.07em] origin-left rounded-full bg-[#B38B52]"
                            initial={reduce ? false : { scaleX: 0 }}
                            animate={{ scaleX: 1 }}
                            transition={{ duration: 0.45, delay: 0.42, ease: EASE }}
                          />
                        </span>
                      ) : (
                        line
                      )}
                    </motion.span>
                  </span>
                );
              })}
            </h1>

            <p className="mt-3.5 sm:mt-5 max-w-[500px] text-[15.5px] sm:text-[19.5px] leading-[1.58] sm:leading-[1.62] text-[#435266] devanagari-safe">
              {copy.heroBody}
            </p>

            {/* Primary & secondary CTAs — immediately accessible without animation delay */}
            <div className="mt-4 sm:mt-7 flex flex-col sm:flex-row flex-wrap gap-2.5 sm:gap-3">
              <button
                type="button"
                onClick={onReport}
                className="group inline-flex items-center justify-center gap-2.5 px-6 sm:px-7 min-h-[44px] sm:min-h-[54px] rounded-2xl bg-[#17283E] hover:bg-[#1F3552] text-white text-[14.5px] sm:text-[15px] font-semibold shadow-[0_12px_30px_rgba(23,40,62,0.18)] transition-colors devanagari-safe"
              >
                {copy.report}
                <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-1" />
              </button>
              <button
                type="button"
                onClick={onDiscover}
                className="group inline-flex items-center justify-center gap-2 px-5 sm:px-6 min-h-[44px] sm:min-h-[54px] rounded-2xl border border-[#E8E4DC] bg-white/85 hover:bg-white hover:border-[#D8BD91] text-[#17283E] text-[14px] sm:text-[15px] font-semibold transition-colors devanagari-safe"
              >
                {copy.heroSecondary}
                <ArrowDown className="w-4 h-4 text-[#B38B52] transition-transform group-hover:translate-y-0.5" />
              </button>
            </div>
          </div>

          {/* Right column (~54%): Monumental 3D CIPHER Emblem + restrained caption */}
          <div className="relative mx-auto w-full max-w-[780px]">
            <div
              ref={heroStageRef}
              role={!sceneReady ? 'img' : undefined}
              aria-label={
                !sceneReady
                  ? 'CIPHER solid oval fingerprint emblem in warm sandstone, institutional navy ceramic, ivory dome and antique brass bezel'
                  : undefined
              }
              className="relative h-[220px] sm:h-[400px] lg:h-[540px] xl:h-[590px] w-full"
            >
              <div
                aria-hidden={sceneReady}
                className={`h-full w-full ${
                  sceneReady ? 'opacity-0 pointer-events-none' : 'opacity-100'
                }`}
              >
                <HeroFingerprintFallback reduce={reduce} />
              </div>
            </div>

            <p
              className={`mt-2 text-center font-mono text-[10.5px] uppercase text-[#8A6836]/85 ${
                isDevanagari ? 'devanagari-safe tracking-normal' : 'tracking-[0.26em]'
              }`}
            >
              {copy.heroEyebrow}
            </p>

            {/* Concise accessible summary of Intelligence Imprint concepts */}
            <p className="sr-only">{copy.heroImprint.srSummary}</p>
          </div>
        </div>

        {/* Scroll indicator */}
        <motion.button
          type="button"
          onClick={onDiscover}
          initial={reduce ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 1.2, duration: 0.7 }}
          className="hidden lg:flex absolute left-1/2 -translate-x-1/2 bottom-3.5 flex-col items-center gap-1 text-[#697586] hover:text-[#17283E] transition-colors"
          aria-label={copy.heroScrollCue}
        >
          <span className="font-mono text-[9.5px] tracking-[0.22em] uppercase devanagari-safe">
            {copy.heroScrollCue}
          </span>
          <span className="relative h-6 w-px overflow-hidden bg-[#E8E4DC]">
            {!reduce && (
              <motion.span
                className="absolute inset-x-0 top-0 h-3 bg-[#B38B52]"
                animate={{ y: [-12, 24] }}
                transition={{ duration: 1.8, repeat: Infinity, ease: 'easeInOut' }}
              />
            )}
          </span>
        </motion.button>
      </div>
    </section>
  );
};
