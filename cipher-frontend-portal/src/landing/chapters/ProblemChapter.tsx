import React, { useRef } from 'react';
import { useScroll } from 'motion/react';
import { LanguageCode } from '../../types/cipher';
import { ChapterChrome } from '../cinematic';
import { SILENCE_COPY } from '../problemData';
import { useCinematic } from '../primitives';
import { MobileSilenceFlow, SilenceStage } from './SilenceStage';

const DesktopProblemChapter: React.FC<{ language: LanguageCode }> = ({ language }) => {
  const ref = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start start', 'end end'] });

  const copy = SILENCE_COPY[language];

  return (
    <section
      id="problem"
      ref={ref}
      aria-labelledby="problem-title"
      data-tone="stone"
      className="relative scroll-mt-20"
      style={{ height: '185vh' }}
    >
      <div className="sticky top-0 h-screen overflow-hidden">
        {/* Feathered top/bottom continuous stone veil letting persistent paper-stone + receding Hero emblem gleam gently */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0"
          style={{
            background:
              'linear-gradient(180deg, rgba(248,247,243,0.06) 0%, rgba(240,237,230,0.78) 18%, rgba(240,237,230,0.82) 86%, rgba(248,247,243,0.88) 100%)',
          }}
        />

        {/* Upper-left architectural daylight shaft uniting Hero -> Silence -> Beyond Words */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0"
          style={{
            background:
              'linear-gradient(122deg, rgba(255,253,247,0.52) 0%, rgba(255,253,247,0.14) 38%, transparent 72%)',
          }}
        />

        <div className="relative z-10 h-full w-full max-w-[1440px] mx-auto px-6 lg:px-10 pt-20 pb-5 flex flex-col justify-between">
          <ChapterChrome
            chapterNum={copy.chapterNum}
            chapterLabel={copy.chapterLabel}
            language={language}
            progress={scrollYProgress}
          />

          <SilenceStage progress={scrollYProgress} language={language} />
        </div>
      </div>
    </section>
  );
};

export const ProblemChapter: React.FC<{ language: LanguageCode }> = ({ language }) => {
  const { pinned } = useCinematic();

  if (pinned) {
    return <DesktopProblemChapter language={language} />;
  }

  return (
    <section
      id="problem"
      aria-labelledby="problem-title"
      data-tone="stone"
      className="relative scroll-mt-20 bg-[#F4F0E8]/85 py-20 px-4 sm:px-6"
    >
      <MobileSilenceFlow language={language} />
    </section>
  );
};
