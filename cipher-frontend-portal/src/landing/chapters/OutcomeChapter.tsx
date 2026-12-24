import React, { useId, useRef } from 'react';
import { motion, useScroll, useTransform } from 'motion/react';
import { ArrowRight, PhoneCall } from 'lucide-react';
import jaaliImg from '../../assets/landing/jaali-architecture.webp';
import { CipherLogoMark } from '../../components/BrandMark';
import { LanguageCode } from '../../types/cipher';
import { ChapterChrome, MetallicSilkPath } from '../cinematic';
import { LANDING_COPY } from '../copy';
import { OUTCOME_COPY } from '../outcomeData';
import { Reveal, useCinematic } from '../primitives';

interface OutcomeProps {
  language: LanguageCode;
  onReport: () => void;
  onExplore: () => void;
  onSignIn?: () => void;
  sceneReady?: boolean;
}

const DesktopUnifiedConclusion: React.FC<{
  language: LanguageCode;
  onReport: () => void;
  onPortal: () => void;
  sceneReady: boolean;
}> = ({ language, onReport, onPortal, sceneReady }) => {
  const ref = useRef<HTMLDivElement>(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start start', 'end end'] });
  const uid = useId().replace(/:/g, '');
  const crownGlowId = `unified-crown-${uid}`;

  const baseCopy = LANDING_COPY[language];
  const copy = OUTCOME_COPY[language];
  const isDevanagari = language === 'hi' || language === 'mr';

  // Golden path descends seamlessly into balanced crown halo framing the returning emblem
  const threadLen = useTransform(scrollYProgress, [0, 0.38], [0.22, 1]);
  const haloOpacity = useTransform(scrollYProgress, [0.06, 0.42, 1], [0.35, 0.95, 1]);
  const haloScale = useTransform(scrollYProgress, [0, 0.42, 1], [0.9, 1.02, 1]);

  // Subtle architectural jaali backdrop blooms delicately behind lower region in M02->M03
  const jaaliBackdropOpacity = useTransform(scrollYProgress, [0.22, 0.68, 1], [0.04, 0.12, 0.16]);
  const statementY = useTransform(scrollYProgress, [0.04, 0.45], [14, 0]);
  const rightToBeHeardOpacity = useTransform(scrollYProgress, [0.32, 0.64, 1], [0.72, 0.95, 1]);

  return (
    <div ref={ref} className="relative" style={{ height: '165vh' }}>
      <div className="sticky top-0 h-screen overflow-hidden flex flex-col justify-between pt-20 pb-6 px-6 lg:px-10 max-w-[1440px] mx-auto">
        {/* Alpha-masked architectural Jaali photography — zero opaque box edge cutting across the diamond lattice */}
        <motion.div
          aria-hidden="true"
          style={{
            opacity: jaaliBackdropOpacity,
            maskImage:
              'linear-gradient(180deg, transparent 0%, rgba(0,0,0,0.48) 38%, rgba(0,0,0,0.88) 100%)',
            WebkitMaskImage:
              'linear-gradient(180deg, transparent 0%, rgba(0,0,0,0.48) 38%, rgba(0,0,0,0.88) 100%)',
          }}
          className="pointer-events-none absolute inset-x-0 bottom-0 h-[58vh] z-0 overflow-hidden"
        >
          <img
            src={jaaliImg}
            alt=""
            className="h-full w-full object-cover object-center"
            loading="lazy"
          />
        </motion.div>

        {/* Golden Thread Arrival & Balanced Architectural Crown Framing Returning 3D Emblem (x=720) */}
        <svg
          viewBox="0 0 1440 900"
          preserveAspectRatio="xMidYMid slice"
          className="pointer-events-none absolute inset-0 h-full w-full"
          aria-hidden="true"
        >
          <defs>
            <radialGradient id={crownGlowId} cx="50%" cy="32%" r="28%">
              <stop offset="0%" stopColor="#FAF7EF" stopOpacity="0.96" />
              <stop offset="56%" stopColor="#F8F7F3" stopOpacity="0.48" />
              <stop offset="100%" stopColor="#F8F7F3" stopOpacity="0" />
            </radialGradient>
          </defs>

          <motion.circle
            cx="720"
            cy="304"
            r="196"
            fill={`url(#${crownGlowId})`}
            style={{ opacity: haloOpacity, scale: haloScale, transformOrigin: '720px 304px' }}
          />

          <MetallicSilkPath
            d="M 720 -10 L 720 170"
            width={3.4}
            opacity={threadLen}
            warmth="gold"
          />

          {/* Subtle golden halo framing the settled 3D emblem cleanly below sticky navbar & well above eyebrow */}
          <motion.circle
            cx="720"
            cy="304"
            r="118"
            fill="none"
            stroke="#B38B52"
            strokeOpacity="0.48"
            strokeWidth="1.25"
            strokeDasharray="3 6"
            style={{ opacity: haloOpacity, scale: haloScale, transformOrigin: '720px 304px' }}
          />
        </svg>

        {/* Minimal Top Chrome */}
        <div className="relative z-10 w-full shrink-0">
          <ChapterChrome
            chapterNum={copy.chapterNum}
            chapterLabel={copy.chapterLabel}
            language={language}
            progress={scrollYProgress}
          />
        </div>

        {/* Unified Centerpiece: Emblem Chamber (upper half) + Editorial Typography & Immediate CTAs (lower half) */}
        <div className="relative z-10 flex-1 min-h-0 flex flex-col items-center justify-end pb-1 sm:pb-2">
          <div
            className="flex-1 min-h-[290px] lg:min-h-[345px] w-full flex items-center justify-center"
            aria-hidden={sceneReady}
          >
            {!sceneReady && (
              <div className="flex h-36 w-36 items-center justify-center rounded-full border border-[#D8BD91] bg-[#FFFDF8]/95 shadow-[0_24px_60px_-20px_rgba(179,139,82,0.4)]">
                <CipherLogoMark size={64} />
              </div>
            )}
          </div>

          <motion.div
            style={{ y: statementY }}
            className="w-full max-w-4xl text-center rounded-3xl px-6 py-2"
          >
            <p
              className={`font-mono text-[11px] font-medium uppercase text-[#8A6836] ${
                isDevanagari ? 'devanagari-safe tracking-normal' : 'tracking-[0.18em]'
              }`}
            >
              {copy.personEyebrow}
            </p>

            <h2
              id="mission-title"
              className={`mt-2 font-heading font-extrabold text-[#17283E] tracking-[-0.032em] leading-[1.02] ${
                isDevanagari ? 'devanagari-safe leading-[1.14]' : ''
              }`}
              style={{
                fontSize: isDevanagari
                  ? 'clamp(1.85rem, 3.55vw, 3.35rem)'
                  : 'clamp(2.05rem, 4.0vw, 3.85rem)',
              }}
            >
              <span className="block">{copy.headlineLines[0]}</span>
              <span className="block text-[#8A6836] mt-0.5">{copy.headlineLines[1]}</span>
            </h2>

            <motion.p
              style={{ opacity: rightToBeHeardOpacity }}
              className={`mx-auto mt-3 max-w-2xl text-[16.5px] lg:text-[18.5px] font-medium text-[#2A3B53] leading-[1.52] ${
                isDevanagari ? 'devanagari-safe leading-[1.72]' : ''
              }`}
            >
              {baseCopy.finalHeadline}
            </motion.p>

            {/* Unified Primary & Secondary CTAs + Immediate Emergency 112 Link */}
            <div className="mt-5 flex flex-wrap items-center justify-center gap-3.5">
              <button
                type="button"
                onClick={onReport}
                className={`group inline-flex items-center justify-center gap-2.5 px-7 min-h-[48px] rounded-2xl bg-[#17283E] hover:bg-[#1F3552] text-white text-[15px] font-semibold shadow-[0_12px_30px_rgba(23,40,62,0.2)] transition-colors ${
                  isDevanagari ? 'devanagari-safe tracking-normal' : ''
                }`}
              >
                {copy.reportCta}
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" />
              </button>
              <button
                type="button"
                onClick={onPortal}
                className={`inline-flex items-center justify-center px-7 min-h-[48px] rounded-2xl border border-[#D8BD91] bg-[#FFFDF8]/95 hover:bg-white text-[#17283E] text-[15px] font-semibold transition-colors ${
                  isDevanagari ? 'devanagari-safe tracking-normal' : ''
                }`}
              >
                {copy.portalCta}
              </button>
            </div>

            <div className="mt-3.5">
              <a
                href="tel:112"
                className={`inline-flex items-center gap-2 rounded-full border border-[#B94B47]/25 bg-white/95 px-4 py-1.5 text-[12.5px] font-medium text-[#B94B47] hover:border-[#B94B47]/50 transition-colors ${
                  isDevanagari ? 'devanagari-safe tracking-normal' : ''
                }`}
              >
                <PhoneCall className="h-3.5 w-3.5" />
                {baseCopy.emergency}
              </a>
            </div>
          </motion.div>
        </div>
      </div>
    </div>
  );
};

export const OutcomeChapter: React.FC<OutcomeProps> = ({
  language,
  onReport,
  onExplore,
  onSignIn,
  sceneReady = false,
}) => {
  const { pinned } = useCinematic();
  const baseCopy = LANDING_COPY[language];
  const copy = OUTCOME_COPY[language];
  const isDevanagari = language === 'hi' || language === 'mr';

  const handlePortal = onSignIn ?? onExplore;

  if (pinned) {
    return (
      <section
        id="mission"
        aria-labelledby="mission-title"
        data-tone="ivory"
        className="relative scroll-mt-20"
      >
        <DesktopUnifiedConclusion
          language={language}
          onReport={onReport}
          onPortal={handlePortal}
          sceneReady={sceneReady}
        />
      </section>
    );
  }

  return (
    <section
      id="mission"
      aria-labelledby="mission-title"
      data-tone="ivory"
      className="relative scroll-mt-20 overflow-hidden bg-[#F8F7F3] py-16 px-5 sm:px-6"
    >
      {/* Subtle architectural Jaali environmental texture on mobile conclusion */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 bottom-0 h-2/3 opacity-[0.14]"
        style={{
          maskImage:
            'linear-gradient(180deg, transparent 0%, rgba(0,0,0,0.65) 50%, transparent 100%)',
          WebkitMaskImage:
            'linear-gradient(180deg, transparent 0%, rgba(0,0,0,0.65) 50%, transparent 100%)',
        }}
      >
        <img src={jaaliImg} alt="" className="h-full w-full object-cover" loading="lazy" />
      </div>

      <div className="relative z-10 max-w-3xl mx-auto text-center space-y-6">
        <div
          className={`inline-flex items-center gap-2.5 font-mono text-[11px] font-medium uppercase ${
            isDevanagari ? 'devanagari-safe tracking-normal' : 'tracking-[0.18em]'
          }`}
        >
          <span className="text-[#8A6836] font-semibold">
            {language === 'en' ? `Chapter ${copy.chapterNum}` : `अध्याय ${copy.chapterNum}`}
          </span>
          <span className="h-px w-6 bg-[#D8BD91]" aria-hidden="true" />
          <span className="text-[#5C6778]">{copy.chapterLabel}</span>
        </div>

        <Reveal>
          <div className="mx-auto my-2 flex h-32 w-32 items-center justify-center rounded-full border border-[#D8BD91] bg-[#FFFDF8] shadow-[0_20px_50px_-18px_rgba(179,139,82,0.38)]">
            <CipherLogoMark size={56} />
          </div>
        </Reveal>

        <Reveal delay={0.05}>
          <p
            className={`font-mono text-[11px] uppercase text-[#8A6836] ${
              isDevanagari ? 'devanagari-safe tracking-normal' : 'tracking-[0.16em]'
            }`}
          >
            {copy.personEyebrow}
          </p>
          <h2
            id="mission-title"
            className={`mt-2.5 font-heading text-[2.2rem] sm:text-[2.7rem] font-extrabold text-[#17283E] tracking-[-0.025em] leading-[1.08] ${
              isDevanagari ? 'devanagari-safe leading-[1.18]' : ''
            }`}
          >
            <span className="block">{copy.headlineLines[0]}</span>
            <span className="block text-[#8A6836] mt-1">{copy.headlineLines[1]}</span>
          </h2>
          <p
            className={`mx-auto mt-3.5 max-w-lg text-[16px] font-medium text-[#2A3B53] leading-[1.6] ${
              isDevanagari ? 'devanagari-safe leading-[1.78]' : ''
            }`}
          >
            {baseCopy.finalHeadline}
          </p>
        </Reveal>

        <Reveal delay={0.1}>
          <div className="pt-2 flex flex-col sm:flex-row items-center justify-center gap-3">
            <button
              type="button"
              onClick={onReport}
              className={`group inline-flex w-full sm:w-auto items-center justify-center gap-2.5 px-7 min-h-[52px] rounded-2xl bg-[#17283E] hover:bg-[#1F3552] text-white text-[15px] font-semibold shadow-[0_12px_30px_rgba(23,40,62,0.18)] transition-colors ${
                isDevanagari ? 'devanagari-safe tracking-normal' : ''
              }`}
            >
              {copy.reportCta}
              <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" />
            </button>
            <button
              type="button"
              onClick={handlePortal}
              className={`inline-flex w-full sm:w-auto items-center justify-center px-7 min-h-[52px] rounded-2xl border border-[#D8BD91] bg-[#FFFDF8] hover:bg-white text-[#17283E] text-[15px] font-semibold transition-colors ${
                isDevanagari ? 'devanagari-safe tracking-normal' : ''
              }`}
            >
              {copy.portalCta}
            </button>
          </div>
          <a
            href="tel:112"
            className={`mt-6 inline-flex items-center gap-2 rounded-full border border-[#B94B47]/25 bg-white px-4 py-2 text-[13px] font-medium text-[#B94B47] ${
              isDevanagari ? 'devanagari-safe tracking-normal' : ''
            }`}
          >
            <PhoneCall className="h-4 w-4" />
            {baseCopy.emergency}
          </a>
        </Reveal>
      </div>
    </section>
  );
};
