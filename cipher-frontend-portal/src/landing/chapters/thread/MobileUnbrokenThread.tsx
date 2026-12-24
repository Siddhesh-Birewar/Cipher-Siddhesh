import React from 'react';
import { ArrowDown } from 'lucide-react';
import busStopImg from '../../../assets/landing/evidence-bus-stop.webp';
import { LanguageCode } from '../../../types/cipher';
import { UNBROKEN_THREAD_COPY } from '../../unbrokenThreadData';

/**
 * Dedicated Portrait Golden Strands Flow for Mobile (<1024px) & Reduced-Motion.
 * Presents three intentional compositions (independent strands, woven silk braid,
 * and converging center golden ribbon aligned with Chapter 06) without shrinking desktop SVGs.
 */
export const MobileUnbrokenThread: React.FC<{ language: LanguageCode }> = ({ language }) => {
  const copy = UNBROKEN_THREAD_COPY[language];
  const isDevanagari = language === 'hi' || language === 'mr';

  return (
    <div className="relative mx-auto max-w-4xl space-y-12">
      {/* Chapter Eyebrow & Opening Statement */}
      <div className="flex flex-col items-center text-center gap-2.5">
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
          id="evidence-title"
          className={
            isDevanagari
              ? 'devanagari-safe text-3xl sm:text-5xl font-semibold tracking-normal leading-[1.18] text-[#17283E]'
              : 'text-4xl sm:text-5xl font-semibold tracking-[-0.03em] leading-[1.03] text-[#17283E]'
          }
        >
          {copy.details.headline}
        </h2>
        <p
          className={`text-sm sm:text-base text-[#4F5D71] max-w-md ${
            isDevanagari ? 'devanagari-safe tracking-normal' : ''
          }`}
        >
          {copy.details.supporting}
        </p>
      </div>

      {/* Stage 01 — Independent Flowing Strands + Editorial Artifacts */}
      <div className="relative space-y-5">
        <svg viewBox="0 0 360 110" className="w-full h-24 overflow-visible" fill="none" aria-hidden="true">
          <path d="M 16 12 C 95 26, 130 78, 172 108" stroke="#D8BD91" strokeWidth="1.2" />
          <path d="M 78 6 C 122 36, 148 70, 176 108" stroke="#9E7740" strokeWidth="1.9" />
          <path d="M 180 4 C 165 40, 195 72, 180 108" stroke="#B38B52" strokeWidth="2.2" />
          <path d="M 282 8 C 236 38, 212 72, 184 108" stroke="#A8895E" strokeWidth="1.6" />
          <path d="M 344 16 C 266 28, 228 76, 188 108" stroke="#D8BD91" strokeWidth="1.2" />
        </svg>

        {/* Tactile Matte Print + Quiet Written Excerpt */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center max-w-2xl mx-auto">
          <figure className="bg-[#FAF7EF] p-2 pb-3 border border-[#D8BD91]/85 shadow-[0_14px_30px_-20px_rgba(23,40,62,0.22)]">
            <div className="overflow-hidden aspect-[4/3] bg-[#EAE6DE]">
              <img
                src={busStopImg}
                alt={copy.artifacts.photoAlt}
                className="h-full w-full object-cover sepia-[0.14] contrast-[0.96]"
                loading="lazy"
              />
            </div>
          </figure>

          <div className="space-y-3">
            <div className="bg-[#FDFCF8] border border-[#E4D7C1] border-l-2 border-l-[#B38B52] p-3.5 text-xs space-y-1.5">
              <p className={`font-medium text-[#17283E] ${isDevanagari ? 'devanagari-safe tracking-normal' : ''}`}>
                {copy.artifacts.statementLineA}
              </p>
              <div className="h-px w-full bg-[#E8E4DC]" aria-hidden="true" />
              <p className={`text-[#4F5D71] ${isDevanagari ? 'devanagari-safe tracking-normal' : ''}`}>
                {copy.artifacts.statementLineB}
              </p>
            </div>
            <div className="bg-[#FBF7EE] border border-[#D8BD91]/75 px-3.5 py-2.5">
              <svg viewBox="0 0 180 22" className="w-full h-5" fill="none" aria-hidden="true">
                <path
                  d="M 4 11 C 14 11, 20 3, 28 11 C 36 19, 44 2, 54 11 C 64 20, 72 5, 82 11 C 92 17, 100 3, 110 11 C 120 19, 128 6, 138 11 C 148 16, 160 8, 176 11"
                  stroke="#9E7740"
                  strokeWidth="1.4"
                  strokeLinecap="round"
                />
              </svg>
              <p className={`mt-1 text-[11px] text-[#5C6778] ${isDevanagari ? 'devanagari-safe tracking-normal' : 'italic'}`}>
                {copy.artifacts.voiceLabel}
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Stage 02 — Coordinated Over/Under Woven Portrait Braid */}
      <div className="relative text-center space-y-4">
        <svg viewBox="0 0 360 116" className="w-full h-24 overflow-visible" fill="none" aria-hidden="true">
          <path d="M 164 0 C 122 34, 214 70, 174 116" stroke="#D8BD91" strokeWidth="1.3" />
          <path d="M 170 0 C 218 32, 134 72, 177 116" stroke="#8A6836" strokeWidth="2.1" />
          <path d="M 180 0 C 152 38, 208 72, 180 116" stroke="#F8F7F3" strokeWidth="5.2" />
          <path d="M 180 0 C 152 38, 208 72, 180 116" stroke="#B38B52" strokeWidth="2.6" />
          <path d="M 190 0 C 142 36, 224 72, 183 116" stroke="#F8F7F3" strokeWidth="4.0" />
          <path d="M 190 0 C 142 36, 224 72, 183 116" stroke="#A8895E" strokeWidth="1.9" />
          <path d="M 196 0 C 236 34, 150 74, 186 116" stroke="#D8BD91" strokeWidth="1.3" />
        </svg>

        <div className="space-y-2 max-w-lg mx-auto">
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
          <p className={`text-sm text-[#4F5D71] ${isDevanagari ? 'devanagari-safe tracking-normal' : ''}`}>
            {copy.connection.supporting}
          </p>
        </div>
      </div>

      {/* Stage 03 — Unified Golden Ribbon Entering Chapter 06 */}
      <div className="relative text-center space-y-4">
        <svg viewBox="0 0 360 88" className="w-full h-20 overflow-visible" fill="none" aria-hidden="true">
          <path d="M 174 0 C 175 28, 176 56, 176 88" stroke="#D8BD91" strokeWidth="1.1" />
          <path d="M 177 0 C 177.5 28, 178 56, 178 88" stroke="#9E7740" strokeWidth="1.9" />
          <path d="M 180 0 L 180 88" stroke="#B38B52" strokeWidth="2.5" />
          <path d="M 183 0 C 182.5 28, 182 56, 182 88" stroke="#A8895E" strokeWidth="1.6" />
          <path d="M 186 0 C 185 28, 184 56, 184 88" stroke="#D8BD91" strokeWidth="1.1" />
        </svg>

        <div className="space-y-2 max-w-lg mx-auto">
          <span className="inline-block font-mono text-[10.5px] tracking-[0.16em] uppercase text-[#9E7740]">
            {copy.movements[2].code} · {copy.movements[2].label}
          </span>
          <h3
            className={
              isDevanagari
                ? 'devanagari-safe text-2xl sm:text-3xl font-semibold text-[#17283E]'
                : 'text-2xl sm:text-3xl font-semibold tracking-[-0.025em] text-[#17283E]'
            }
          >
            {copy.continuation.headline}
          </h3>
          <p className={`text-sm text-[#4F5D71] ${isDevanagari ? 'devanagari-safe tracking-normal' : ''}`}>
            {copy.continuation.supporting}
          </p>
        </div>

        {/* Continuous Center Brass Ribbon Handoff into Chapter 06 */}
        <div className="pt-2 flex flex-col items-center gap-1.5">
          <span
            className={`font-mono text-[10.5px] uppercase text-[#9E7740] ${
              isDevanagari ? 'devanagari-safe tracking-normal font-sans text-xs' : 'tracking-[0.15em]'
            }`}
          >
            {copy.continuation.handoffCue}
          </span>
          <ArrowDown className="h-3.5 w-3.5 text-[#17283E]/70" aria-hidden="true" />
          <div className="h-8 w-[2.5px] bg-gradient-to-b from-[#B38B52] to-[#D8BD91]" aria-hidden="true" />
        </div>
      </div>
    </div>
  );
};
