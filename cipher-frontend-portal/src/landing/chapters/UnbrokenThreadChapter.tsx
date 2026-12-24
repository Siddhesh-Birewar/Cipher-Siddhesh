import React, { useRef } from 'react';
import { useScroll } from 'motion/react';
import { LanguageCode } from '../../types/cipher';
import { ChapterChrome } from '../cinematic';
import { UNBROKEN_THREAD_COPY } from '../unbrokenThreadData';
import { useCinematic } from '../primitives';
import { EditorialArtifacts } from './thread/EditorialArtifacts';
import { GoldenStrands } from './thread/GoldenStrands';
import { MobileUnbrokenThread } from './thread/MobileUnbrokenThread';
import { ThreadLighting } from './thread/ThreadLighting';
import { ThreadNarrative } from './thread/ThreadNarrative';

const DesktopUnbrokenThread: React.FC<{ language: LanguageCode }> = ({ language }) => {
  const ref = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start start', 'end end'] });
  const copy = UNBROKEN_THREAD_COPY[language];

  return (
    <section
      id="evidence"
      ref={ref}
      aria-labelledby="evidence-title"
      data-tone="stone"
      className="relative scroll-mt-20"
      style={{ height: '240vh' }}
    >
      <div className="sticky top-0 h-screen overflow-hidden">
        {/* Warm ivory-sandstone ambient lighting + minimal lattice */}
        <ThreadLighting progress={scrollYProgress} />

        {/* Peripheral editorial artifacts seated between background & foreground weave */}
        <EditorialArtifacts progress={scrollYProgress} language={language} />

        {/* Full-viewport braided 7-strand over/under metallic silk transformation */}
        <GoldenStrands progress={scrollYProgress} />

        {/* Restrained Chapter Chrome & Non-Overlapping Narrative */}
        <div className="relative z-10 h-full w-full max-w-[1440px] mx-auto px-6 lg:px-10 pt-20 pb-5 flex flex-col justify-between">
          <ChapterChrome
            chapterNum={copy.chapterNum}
            chapterLabel={copy.chapterLabel}
            language={language}
            progress={scrollYProgress}
          />

          <ThreadNarrative progress={scrollYProgress} language={language} />

          <div className="shrink-0 flex justify-end">
            <span className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-[#5C6778]">
              {copy.scrollCue}
            </span>
          </div>
        </div>
      </div>
    </section>
  );
};

export const UnbrokenThreadChapter: React.FC<{ language: LanguageCode }> = ({ language }) => {
  const { pinned } = useCinematic();

  if (pinned) {
    return <DesktopUnbrokenThread language={language} />;
  }

  return (
    <section
      id="evidence"
      aria-labelledby="evidence-title"
      data-tone="stone"
      className="relative scroll-mt-20 bg-[#F8F7F3]/90 py-20 px-4 sm:px-6"
    >
      <MobileUnbrokenThread language={language} />
    </section>
  );
};
