import React from 'react';
import { ArrowDown } from 'lucide-react';
import { LanguageCode } from '../../../types/cipher';
import { GOLDEN_PASSAGE_COPY } from '../../goldenPassageData';

/**
 * Portrait architectural portal alcove card backdrop for Mobile (<1024px) & Reduced-Motion.
 * Preserves civic sandstone arch geometry, warm ivory daylight glow, and continuous vertical golden thread.
 */
const PortraitAlcoveArch: React.FC<{ isThreshold?: boolean }> = ({ isThreshold = false }) => (
  <svg
    viewBox="0 0 360 210"
    preserveAspectRatio="xMidYMin slice"
    className="pointer-events-none absolute inset-x-0 top-0 h-full w-full opacity-90"
    aria-hidden="true"
  >
    <defs>
      <radialGradient id={isThreshold ? 'alcove-glow-t' : 'alcove-glow'} cx="50%" cy="62%" r="60%">
        <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.95" />
        <stop offset="65%" stopColor="#F6F1E7" stopOpacity="0.45" />
        <stop offset="100%" stopColor="#EAE6DE" stopOpacity="0.15" />
      </radialGradient>
    </defs>

    <rect width="360" height="210" fill={`url(#${isThreshold ? 'alcove-glow-t' : 'alcove-glow'})`} />

    {/* Outer recessed stone frame */}
    <path
      d="M 14 210 L 14 66 L 44 26 L 106 10 L 254 10 L 316 26 L 346 66 L 346 210"
      fill="none"
      stroke="#17283E"
      strokeOpacity={isThreshold ? 0.24 : 0.14}
      strokeWidth={isThreshold ? 1.5 : 1.1}
    />

    {/* Inner antique-brass civic arch inlay */}
    <path
      d="M 28 210 L 28 72 L 54 36 L 112 22 L 248 22 L 306 36 L 332 72 L 332 210"
      fill="none"
      stroke="#B38B52"
      strokeOpacity={isThreshold ? 0.85 : 0.55}
      strokeWidth={isThreshold ? 1.5 : 1.1}
    />

    {isThreshold && (
      <rect
        x="166"
        y="10"
        width="28"
        height="12"
        fill="#F6F1E7"
        stroke="#B38B52"
        strokeWidth="1.1"
      />
    )}
  </svg>
);

/**
 * Dedicated Portrait Golden Passage for Mobile (<1024px) & Reduced-Motion Desktop.
 * Three sequential arched sanctuary compositions connected vertically by ONE continuous golden thread.
 */
export const MobileGoldenPassage: React.FC<{ language: LanguageCode }> = ({ language }) => {
  const copy = GOLDEN_PASSAGE_COPY[language];
  const isDevanagari = language === 'hi' || language === 'mr';

  return (
    <div className="relative mx-auto max-w-4xl">
      {/* Chapter Eyebrow */}
      <div className="flex flex-col items-center text-center gap-2 pb-8">
        <div
          className={`inline-flex items-center gap-2.5 font-mono text-[10.5px] uppercase ${
            isDevanagari ? 'devanagari-safe tracking-normal' : 'tracking-[0.18em]'
          }`}
        >
          <span className="text-[#9E7740]">
            {language === 'en' ? `Chapter ${copy.chapterNum}` : `अध्याय ${copy.chapterNum}`}
          </span>
          <span className="h-px w-6 bg-[#B38B52]" aria-hidden="true" />
          <span className="text-[#5C6778]">{copy.chapterLabel}</span>
        </div>

        <h2
          id="routing-title"
          className={
            isDevanagari
              ? 'devanagari-safe text-3xl sm:text-5xl font-semibold tracking-normal leading-[1.18] text-[#17283E]'
              : 'text-4xl sm:text-5xl font-semibold tracking-[-0.03em] leading-[1.03] text-[#17283E]'
          }
        >
          {copy.opening.headline}
        </h2>
        <p
          className={`text-sm sm:text-base text-[#4F5D71] max-w-md ${
            isDevanagari ? 'devanagari-safe tracking-normal' : ''
          }`}
        >
          {copy.opening.subline}
        </p>
      </div>

      {/* Continuous Vertical Architectural Passage with Central Brass Thread */}
      <div className="relative space-y-10 py-2">
        {/* Continuous center Golden Thread spine */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute left-1/2 top-0 bottom-0 -translate-x-1/2 w-[2px] bg-gradient-to-b from-[#D8BD91] via-[#B38B52] to-[#9E7740]"
        />

        {/* 01 — Understanding Alcove */}
        <div className="relative mx-auto max-w-2xl overflow-hidden border-b border-[#D8BD91]/75 bg-[#F8F7F3]/95 px-6 pt-12 pb-10 text-center">
          <PortraitAlcoveArch />
          <div className="relative z-10 space-y-2.5">
            <span className="inline-block font-mono text-[10.5px] tracking-[0.16em] uppercase text-[#9E7740] bg-[#F8F7F3] px-2.5">
              {copy.movements[0].code} · {copy.movements[0].label}
            </span>
            <h3
              className={
                isDevanagari
                  ? 'devanagari-safe text-2xl sm:text-3xl font-semibold text-[#17283E]'
                  : 'text-2xl sm:text-3xl font-semibold tracking-[-0.025em] text-[#17283E]'
              }
            >
              {copy.understanding.headline}
            </h3>
            <p
              className={`text-sm text-[#4F5D71] max-w-md mx-auto ${
                isDevanagari ? 'devanagari-safe tracking-normal' : ''
              }`}
            >
              {copy.understanding.body}
            </p>
          </div>
        </div>

        {/* 02 — Sovereign Responsibility Threshold Alcove */}
        <div className="relative mx-auto max-w-2xl overflow-hidden border-b-2 border-[#17283E]/35 bg-[#FBF7EE]/95 px-6 pt-12 pb-10 text-center shadow-[0_14px_34px_-24px_rgba(23,40,62,0.22)]">
          <PortraitAlcoveArch isThreshold />
          <div className="relative z-10 space-y-2.5">
            <span className="inline-block font-mono text-[10.5px] tracking-[0.16em] uppercase text-[#9E7740] bg-[#FBF7EE] px-2.5">
              {copy.movements[1].code} · {copy.movements[1].label}
            </span>
            <h3
              className={
                isDevanagari
                  ? 'devanagari-safe text-2xl sm:text-3xl font-semibold text-[#17283E]'
                  : 'text-2xl sm:text-3xl font-semibold tracking-[-0.025em] text-[#17283E]'
              }
            >
              <span className="block">{copy.responsibility.headlineLines[0]}</span>
              <span className="block">{copy.responsibility.headlineLines[1]}</span>
            </h3>
            <p
              className={`text-sm text-[#4F5D71] max-w-md mx-auto ${
                isDevanagari ? 'devanagari-safe tracking-normal' : ''
              }`}
            >
              {copy.responsibility.body}
            </p>
          </div>
        </div>

        {/* 03 — Open Connection Alcove */}
        <div className="relative mx-auto max-w-2xl overflow-hidden border-b border-[#B38B52] bg-gradient-to-b from-[#FAF7EF] to-[#FFFFFF] px-6 pt-12 pb-10 text-center">
          <PortraitAlcoveArch />
          <div className="relative z-10 space-y-2.5">
            <span className="inline-block font-mono text-[10.5px] tracking-[0.16em] uppercase text-[#9E7740] bg-[#FAF7EF] px-2.5">
              {copy.movements[2].code} · {copy.movements[2].label}
            </span>
            <h3
              className={
                isDevanagari
                  ? 'devanagari-safe text-2xl sm:text-3xl font-semibold text-[#17283E]'
                  : 'text-2xl sm:text-3xl font-semibold tracking-[-0.025em] text-[#17283E]'
              }
            >
              <span className="block">{copy.connection.headlineLines[0]}</span>
              <span className="block text-[#9E7740]">{copy.connection.headlineLines[1]}</span>
            </h3>
            <p
              className={`text-sm text-[#4F5D71] max-w-md mx-auto ${
                isDevanagari ? 'devanagari-safe tracking-normal' : ''
              }`}
            >
              {copy.connection.body}
            </p>
          </div>
        </div>
      </div>

      {/* Vertical Handoff Termination into Chapter 07 */}
      <div className="pt-6 flex flex-col items-center gap-1.5 text-center">
        <span
          className={`font-mono text-[10.5px] uppercase text-[#9E7740] ${
            isDevanagari ? 'devanagari-safe tracking-normal font-sans text-xs' : 'tracking-[0.15em]'
          }`}
        >
          {copy.connection.handoffLabel}
        </span>
        <ArrowDown className="h-4 w-4 text-[#B38B52]" aria-hidden="true" />
      </div>
    </div>
  );
};
