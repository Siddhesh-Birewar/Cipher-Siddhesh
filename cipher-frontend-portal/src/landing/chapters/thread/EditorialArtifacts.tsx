import React from 'react';
import { motion, MotionValue, useTransform } from 'motion/react';
import busStopImg from '../../../assets/landing/evidence-bus-stop.webp';
import { LanguageCode } from '../../../types/cipher';
import { UNBROKEN_THREAD_COPY } from '../../unbrokenThreadData';

/**
 * Editorial artifacts positioned inside the strand zone (`z-[4]`), intentionally
 * beneath foreground metallic silk strands (`z-[6]`) so golden threads physically
 * sweep over paper edges and frame the photograph rather than leaving artifacts isolated in corners.
 */
export const EditorialArtifacts: React.FC<{
  progress: MotionValue<number>;
  language: LanguageCode;
}> = ({ progress, language }) => {
  const copy = UNBROKEN_THREAD_COPY[language];
  const isDevanagari = language === 'hi' || language === 'mr';

  const groupOpacity = useTransform(progress, [0, 0.44, 0.7, 0.88], [1, 1, 0.72, 0.14]);
  const photoY = useTransform(progress, [0, 0.76], [-12, 30]);
  const photoRotate = useTransform(progress, [0, 0.76], [2.6, 0.4]);

  const voiceY = useTransform(progress, [0, 0.76], [-8, 22]);
  const voiceRotate = useTransform(progress, [0, 0.76], [-2.2, -0.3]);

  const paperY = useTransform(progress, [0, 0.76], [10, -22]);
  const paperRotate = useTransform(progress, [0, 0.76], [1.8, 0.2]);

  const docY = useTransform(progress, [0, 0.76], [14, -26]);
  const docRotate = useTransform(progress, [0, 0.76], [-1.6, -0.1]);

  return (
    <motion.div
      style={{ opacity: groupOpacity }}
      className="pointer-events-none absolute inset-0 z-[4] overflow-hidden"
    >
      {/* Artifact 1 — Matte Photograph Print positioned beside right foreground strand path */}
      <motion.figure
        style={{ y: photoY, rotate: photoRotate }}
        className="hidden md:block absolute right-[5.5%] xl:right-[7.5%] top-[19%] w-[210px] xl:w-[250px] bg-[#FAF7EF] p-2.5 pb-4 shadow-[0_24px_48px_-22px_rgba(23,40,62,0.28)]"
      >
        <div className="overflow-hidden aspect-[4/3] bg-[#EAE6DE]">
          <img
            src={busStopImg}
            alt={copy.artifacts.photoAlt}
            className="h-full w-full object-cover sepia-[0.14] contrast-[0.96] brightness-[1.02]"
            loading="lazy"
          />
        </div>
        <div
          aria-hidden="true"
          className="mt-2.5 h-px w-12 bg-gradient-to-r from-[#8A6836]/75 to-transparent"
        />
      </motion.figure>

      {/* Artifact 2 — Acoustic Voice Contour Strip anchored along upper-left silk arc */}
      <motion.div
        style={{ y: voiceY, rotate: voiceRotate }}
        className="hidden md:block absolute left-[8%] xl:left-[12%] top-[17%] w-[205px] xl:w-[238px] bg-[#FBF7EE]/94 px-4 py-3.5 shadow-[0_18px_36px_-22px_rgba(23,40,62,0.22)]"
      >
        <svg viewBox="0 0 180 28" className="w-full h-6" fill="none" aria-hidden="true">
          <line x1="0" y1="14" x2="180" y2="14" stroke="#E4D7C1" strokeWidth="1" />
          <path
            d="M 4 14 C 14 14, 18 5, 24 14 C 30 23, 35 3, 42 14 C 49 25, 55 8, 62 14 C 69 20, 74 4, 82 14 C 90 24, 96 6, 104 14 C 112 22, 118 9, 125 14 C 132 19, 138 7, 145 14 C 152 21, 160 11, 176 14"
            stroke="#8A6836"
            strokeWidth="1.5"
            strokeLinecap="round"
          />
        </svg>
        <p
          className={`mt-1.5 text-[11.5px] italic text-[#4F5D71] ${
            isDevanagari ? 'devanagari-safe not-italic tracking-normal' : ''
          }`}
        >
          {copy.artifacts.voiceLabel}
        </p>
      </motion.div>

      {/* Artifact 3 — Written Statement Paper Excerpt woven along lower-left strand trajectory */}
      <motion.div
        style={{ y: paperY, rotate: paperRotate }}
        className="hidden md:block absolute left-[10%] xl:left-[14%] bottom-[14%] w-[225px] xl:w-[260px] bg-[#FDFCF8]/96 border-l-2 border-l-[#B38B52] px-4 py-4 shadow-[0_20px_42px_-22px_rgba(23,40,62,0.24)]"
      >
        <div className="space-y-2">
          <p
            className={`text-[12.5px] font-semibold text-[#17283E]/90 leading-snug ${
              isDevanagari ? 'devanagari-safe tracking-normal' : ''
            }`}
          >
            {copy.artifacts.statementLineA}
          </p>
          <div className="h-px w-full bg-[#E8E4DC]" aria-hidden="true" />
          <p
            className={`text-[12px] text-[#4F5D71] leading-snug ${
              isDevanagari ? 'devanagari-safe tracking-normal' : ''
            }`}
          >
            {copy.artifacts.statementLineB}
          </p>
          <div className="h-px w-3/4 bg-[#E8E4DC]" aria-hidden="true" />
        </div>
      </motion.div>

      {/* Artifact 4 — Supporting Financial Reference Ledger Sheet (abstract horizontal bars, zero PII) */}
      <motion.div
        style={{ y: docY, rotate: docRotate }}
        className="hidden lg:block absolute right-[12%] xl:right-[16%] bottom-[16%] w-[188px] xl:w-[215px] bg-[#FBF8F1]/94 px-4 py-4 shadow-[0_18px_36px_-22px_rgba(23,40,62,0.2)]"
      >
        <div className="space-y-2.5" aria-hidden="true">
          <div className="h-1.5 w-16 rounded-full bg-[#8A6836]/75" />
          <div className="h-px w-full bg-[#E4D7C1]" />
          <div className="flex items-center justify-between gap-2">
            <div className="h-1.5 w-20 rounded-full bg-[#17283E]/65" />
            <div className="h-1.5 w-8 rounded-full bg-[#B38B52]" />
          </div>
          <div className="flex items-center justify-between gap-2">
            <div className="h-1.5 w-14 rounded-full bg-[#5C6778]/50" />
            <div className="h-1.5 w-10 rounded-full bg-[#17283E]/45" />
          </div>
        </div>
      </motion.div>
    </motion.div>
  );
};
