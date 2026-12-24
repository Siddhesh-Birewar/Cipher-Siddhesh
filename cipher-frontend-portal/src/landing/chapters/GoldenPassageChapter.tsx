import React, { useRef } from 'react';
import { useScroll } from 'motion/react';
import { LanguageCode } from '../../types/cipher';
import { ChapterChrome } from '../cinematic';
import { GOLDEN_PASSAGE_COPY } from '../goldenPassageData';
import { useCinematic } from '../primitives';
import { MobileGoldenPassage } from './passage/MobileGoldenPassage';
import { PassageArchitecture } from './passage/PassageArchitecture';
import { PassageLighting } from './passage/PassageLighting';
import { PassageNarrative } from './passage/PassageNarrative';

const DesktopGoldenPassage: React.FC<{ language: LanguageCode }> = ({ language }) => {
  const ref = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start start', 'end end'] });

  const copy = GOLDEN_PASSAGE_COPY[language];
  const isDevanagari = language === 'hi' || language === 'mr';

  return (
    <section
      id="routing"
      ref={ref}
      aria-labelledby="routing-title"
      data-tone="ivory"
      className="relative scroll-mt-20"
      style={{ height: '245vh' }}
    >
      <div className="sticky top-0 h-screen overflow-hidden">
        <PassageLighting progress={scrollYProgress} />
        <PassageArchitecture progress={scrollYProgress} />

        <div className="relative z-10 h-full w-full max-w-[1440px] mx-auto px-6 lg:px-10 pt-20 pb-5 flex flex-col justify-between">
          <ChapterChrome
            chapterNum={copy.chapterNum}
            chapterLabel={copy.chapterLabel}
            language={language}
            progress={scrollYProgress}
          />

          <PassageNarrative progress={scrollYProgress} language={language} />

          <div className="shrink-0 flex flex-wrap items-center justify-between gap-2 text-[11.5px] font-medium text-[#475467]">
            <span className={isDevanagari ? 'devanagari-safe tracking-normal' : ''}>
              {copy.scrollCue}
            </span>
            <span className={isDevanagari ? 'devanagari-safe tracking-normal' : ''}>
              {copy.continuityNote}
            </span>
          </div>
        </div>
      </div>
    </section>
  );
};

export const GoldenPassageChapter: React.FC<{ language: LanguageCode }> = ({ language }) => {
  const { pinned } = useCinematic();

  if (pinned) {
    return <DesktopGoldenPassage language={language} />;
  }

  return (
    <section
      id="routing"
      aria-labelledby="routing-title"
      data-tone="ivory"
      className="relative scroll-mt-20 bg-[#F8F7F3]/90 py-20 px-4 sm:px-6"
    >
      <MobileGoldenPassage language={language} />
    </section>
  );
};
