import React, { useRef } from 'react';
import { useScroll } from 'motion/react';
import { LanguageCode } from '../../types/cipher';
import { ChapterChrome } from '../cinematic';
import { BEYOND_WORDS_COPY } from '../intakeData';
import { useCinematic } from '../primitives';
import { BeyondWordsStage, MobileBeyondWordsFlow } from './BeyondWordsStage';

const DesktopIntakeChapter: React.FC<{ language: LanguageCode }> = ({ language }) => {
  const ref = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start start', 'end end'] });

  const copy = BEYOND_WORDS_COPY[language];

  return (
    <section
      id="intake"
      ref={ref}
      aria-labelledby="intake-title"
      data-tone="ivory"
      className="relative scroll-mt-20"
      style={{ height: '205vh' }}
    >
      <div className="sticky top-0 h-screen overflow-hidden">
        {/* Soft continuous ivory veil preserving paper grain & morning sunlight while quieting lattice behind filaments */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0"
          style={{
            background:
              'linear-gradient(180deg, rgba(248,247,243,0.45) 0%, rgba(248,247,243,0.88) 12%, rgba(248,247,243,0.9) 88%, rgba(248,247,243,0.86) 100%)',
          }}
        />

        <div className="relative z-10 h-full w-full max-w-[1440px] mx-auto px-6 lg:px-10 pt-20 pb-5 flex flex-col justify-between">
          <ChapterChrome
            chapterNum={copy.chapterNum}
            chapterLabel={copy.chapterLabel}
            language={language}
            progress={scrollYProgress}
          />

          <BeyondWordsStage progress={scrollYProgress} language={language} />
        </div>
      </div>
    </section>
  );
};

export const IntakeChapter: React.FC<{ language: LanguageCode }> = ({ language }) => {
  const { pinned } = useCinematic();

  if (pinned) {
    return <DesktopIntakeChapter language={language} />;
  }

  return (
    <section
      id="intake"
      aria-labelledby="intake-title"
      data-tone="ivory"
      className="relative scroll-mt-20 bg-[#F8F7F3]/90 py-20 px-4 sm:px-6"
    >
      <MobileBeyondWordsFlow language={language} />
    </section>
  );
};
