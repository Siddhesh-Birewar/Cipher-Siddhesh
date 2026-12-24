import React, { useRef } from 'react';
import { motion, useScroll, useTransform } from 'motion/react';
import { LanguageCode } from '../../types/cipher';
import { ChapterChrome } from '../cinematic';
import { OPTICAL_CLARITY_COPY } from '../intelligenceData';
import { useCinematic } from '../primitives';
import { MobileOpticalClarityFlow, OpticalClarityStage } from './OpticalClarityStage';

const DesktopIntelligenceChapter: React.FC<{ language: LanguageCode }> = ({ language }) => {
  const ref = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start start', 'end end'] });

  const sceneOpacity = useTransform(scrollYProgress, [0, 0.04, 0.96, 1], [0.92, 1, 1, 0.92]);
  const copy = OPTICAL_CLARITY_COPY[language];

  return (
    <section
      id="intelligence"
      ref={ref}
      aria-labelledby="intelligence-title"
      data-tone="ivory"
      className="relative scroll-mt-20"
      style={{ height: '215vh' }}
    >
      <div className="sticky top-0 h-screen overflow-hidden">
        {/* Feathered veil keeping tactile paper ground seamless across Ch03->Ch04->Ch05 */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0"
          style={{
            background:
              'linear-gradient(180deg, rgba(248,247,243,0.45) 0%, rgba(248,247,243,0.88) 12%, rgba(248,247,243,0.9) 84%, rgba(248,247,243,0.92) 100%)',
          }}
        />

        <motion.div
          style={{ opacity: sceneOpacity }}
          className="relative z-10 h-full w-full"
        >
          <div className="pointer-events-none absolute inset-x-0 top-0 z-20 mx-auto max-w-[1440px] px-6 lg:px-10 pt-20">
            <ChapterChrome
              chapterNum={copy.chapterNum}
              chapterLabel={copy.chapterLabel}
              language={language}
              progress={scrollYProgress}
            />
          </div>

          <OpticalClarityStage progress={scrollYProgress} language={language} />
        </motion.div>
      </div>
    </section>
  );
};

export const IntelligenceChapter: React.FC<{ language: LanguageCode }> = ({ language }) => {
  const { pinned } = useCinematic();
  const copy = OPTICAL_CLARITY_COPY[language];
  const isDevanagari = language === 'hi' || language === 'mr';

  if (pinned) {
    return <DesktopIntelligenceChapter language={language} />;
  }

  return (
    <section
      id="intelligence"
      aria-labelledby="intelligence-title"
      data-tone="ivory"
      className="relative scroll-mt-20 border-t border-[#E8E4DC]/55 bg-[#F8F7F3] py-20 md:py-24"
    >
      <div className="relative z-10 max-w-4xl mx-auto px-5 sm:px-6 lg:px-8">
        <div
          className={`flex items-center gap-2.5 font-mono text-[11px] font-medium uppercase mb-5 ${
            isDevanagari ? 'devanagari-safe tracking-normal' : 'tracking-[0.18em]'
          }`}
        >
          <span className="text-[#8A6836] font-semibold">
            {language === 'en' ? `Chapter ${copy.chapterNum}` : `अध्याय ${copy.chapterNum}`}
          </span>
          <span className="h-px w-7 bg-[#D8BD91]" aria-hidden="true" />
          <span className="text-[#5C6778]">{copy.chapterLabel}</span>
        </div>

        <MobileOpticalClarityFlow language={language} />
      </div>
    </section>
  );
};
