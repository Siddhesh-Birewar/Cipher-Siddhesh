import React, { useCallback, useEffect, useRef, useState } from 'react';
import { motion, useReducedMotion } from 'motion/react';
import { LanguageCode } from '../types/cipher';
import { CHAPTERS, ChapterId } from './copy';
import { LandingNav, scrollToChapter } from './LandingNav';
import { LandingFooter } from './LandingFooter';
import { LandingCinematicScene } from './LandingCinematicScene';
import { useLandingChoreography } from './choreography';
import { EASE } from './primitives';
import type { BrandRevealPhase } from './components/BrandIdentityReveal';
import { HeroChapter } from './chapters/HeroChapter';
import { ProblemChapter } from './chapters/ProblemChapter';
import { IntakeChapter } from './chapters/IntakeChapter';
import { IntelligenceChapter } from './chapters/IntelligenceChapter';
import { UnbrokenThreadChapter } from './chapters/UnbrokenThreadChapter';
import { GoldenPassageChapter } from './chapters/GoldenPassageChapter';
import { TrackingChapter } from './chapters/TrackingChapter';
import { OutcomeChapter } from './chapters/OutcomeChapter';

interface LandingPageProps {
  language: LanguageCode;
  onChangeLanguage: (l: LanguageCode) => void;
  onReport: () => void;
  onSignIn: () => void;
  onOpenPortal: (section: 'help' | 'awareness') => void;
  onAdminPortal?: () => void;
  onDeveloperObservatory?: () => void;
  revealPhase?: BrandRevealPhase;
}

function useActiveChapter(): ChapterId {
  const [active, setActive] = useState<ChapterId>('home');
  useEffect(() => {
    let frame = 0;
    const update = () => {
      frame = 0;
      const line = window.innerHeight * 0.4;
      let current: ChapterId = 'home';
      for (const c of CHAPTERS) {
        const el = document.getElementById(c.id);
        if (el && el.getBoundingClientRect().top <= line) current = c.id;
      }
      setActive(current);
    };
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(update);
    };
    update();
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll);
    return () => {
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('resize', onScroll);
      if (frame) cancelAnimationFrame(frame);
    };
  }, []);
  return active;
}

export const LandingPage: React.FC<LandingPageProps> = ({
  language,
  onChangeLanguage,
  onReport,
  onSignIn,
  onOpenPortal,
  onAdminPortal,
  onDeveloperObservatory,
  revealPhase = 'idle',
}) => {
  const active = useActiveChapter();
  const reduce = Boolean(useReducedMotion());
  const heroSectionRef = useRef<HTMLElement>(null);
  const heroStageRef = useRef<HTMLDivElement>(null);
  const [sceneReady, setSceneReady] = useState(false);
  const [enteredSceneTransition, setEnteredSceneTransition] = useState(false);

  useEffect(() => {
    if (revealPhase === 'transitioning') {
      setEnteredSceneTransition(true);
    }
  }, [revealPhase]);

  const isTransitionOrDone = revealPhase === 'transitioning' || enteredSceneTransition;
  const heroEntranceKey = !reduce && isTransitionOrDone ? 1 : 0;
  const concealForeground = !reduce && revealPhase === 'playing';
  const animateLandingEntrance = !reduce && isTransitionOrDone;
  const revealBlocking = revealPhase === 'playing';

  useEffect(() => {
    if (heroEntranceKey === 1) {
      window.dispatchEvent(new Event('resize'));
    }
  }, [heroEntranceKey]);

  const choreography = useLandingChoreography(heroSectionRef, heroStageRef);

  const handleReady = useCallback(() => setSceneReady(true), []);
  const handleUnavailable = useCallback(() => setSceneReady(false), []);

  return (
    <div
      inert={revealBlocking || undefined}
      aria-hidden={revealBlocking || undefined}
      className="relative bg-[#F8F7F3] text-[#17283E]"
    >
      <a
        href="#problem"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-lg focus:bg-white focus:px-4 focus:py-2"
      >
        Skip to how CIPHER works
      </a>

      {/* Layer 1 (Jaali + tone ground) + Layer 2 (Single persistent 3D CIPHER sculpture) */}
      <LandingCinematicScene
        choreographyRef={choreography.stateRef}
        scrollProgressMV={choreography.scrollProgressMV}
        bgToneMV={choreography.bgToneMV}
        sceneOpacityMV={choreography.sceneOpacityMV}
        onReady={handleReady}
        onUnavailable={handleUnavailable}
      />

      {/* Layer 4 (z-50): Fixed navigation, progress bar, chapter rail & mobile CTA bar
          Note: opacity-only wrapper preserves viewport-fixed containing block for fixed children */}
      <motion.div
        initial={false}
        animate={{ opacity: concealForeground ? 0 : 1 }}
        transition={
          animateLandingEntrance
            ? { duration: 0.46, delay: 0.08, ease: EASE }
            : { duration: 0 }
        }
      >
        <LandingNav
          language={language}
          onChangeLanguage={onChangeLanguage}
          activeChapter={active}
          onReport={onReport}
          onSignIn={onSignIn}
          onAdminPortal={onAdminPortal}
        />
      </motion.div>

      {/* Layer 3: Foreground narrative & chapter content */}
      <motion.main
        initial={false}
        animate={concealForeground ? { opacity: 0 } : { opacity: 1 }}
        transition={
          animateLandingEntrance
            ? { duration: 0.36, delay: 0.04, ease: EASE }
            : { duration: 0 }
        }
        className="relative z-20"
      >
        <HeroChapter
          key={heroEntranceKey}
          language={language}
          onReport={onReport}
          onDiscover={() => scrollToChapter('problem')}
          heroSectionRef={heroSectionRef}
          heroStageRef={heroStageRef}
          sceneReady={sceneReady}
        />
        <ProblemChapter language={language} />
        <IntakeChapter language={language} />
        <IntelligenceChapter language={language} />
        <UnbrokenThreadChapter language={language} />
        <GoldenPassageChapter language={language} />
        <TrackingChapter language={language} onSignIn={onSignIn} />
        <OutcomeChapter
          language={language}
          onReport={onReport}
          onExplore={() => scrollToChapter('problem')}
          onSignIn={onSignIn}
          sceneReady={sceneReady}
        />
      </motion.main>

      <div className="relative z-20">
        <LandingFooter
          onOpenPortal={onOpenPortal}
          onDeveloperObservatory={onDeveloperObservatory}
        />
      </div>
    </div>
  );
};
