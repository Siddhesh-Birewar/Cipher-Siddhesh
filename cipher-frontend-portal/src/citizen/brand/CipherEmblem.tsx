import React from 'react';
import { motion } from 'motion/react';
import { CITIZEN_EASE_OUT, useCitizenReducedMotion } from '../components/motion/motionTokens';

/**
 * Exact authoritative CIPHER emblem SVG paths (viewBox="0 0 44 44")
 * preserved verbatim from `src/components/BrandMark.tsx` (`CipherLogoMark`).
 */
const CIPHER_SHIELD_PATH =
  'M22 3.5L34.5 7.5L38 11V22.8C38 31.3 31.3 37.9 22 40.8C12.7 37.9 6 31.3 6 22.8V11L9.5 7.5L22 3.5Z';
const CIPHER_JAALI_INNER_PATH =
  'M22 7.2L31.8 10.3L34.2 12.7V22.4C34.2 28.9 29.1 34.1 22 36.7C14.9 34.1 9.8 28.9 9.8 22.4V12.7L12.2 10.3L22 7.2Z';
const CIPHER_ARCH_OUTER_PATH =
  'M14.2 23.5V20.5C14.2 16.19 17.69 12.7 22 12.7C26.31 12.7 29.8 16.19 29.8 20.5V24.2';
const CIPHER_ARCH_MIDDLE_PATH =
  'M17.4 26.8V20.7C17.4 18.16 19.46 16.1 22 16.1C24.54 16.1 26.6 18.16 26.6 20.7V26.8';
const CIPHER_ARCH_INNER_PATH =
  'M20.6 29.2V21.1C20.6 20.33 21.23 19.7 22 19.7C22.77 19.7 23.4 20.33 23.4 21.1V28.4';
const CIPHER_CROWN_DIAMOND_PATH = 'M22 8.7L23.7 10.4L22 12.1L20.3 10.4L22 8.7Z';

export const CIPHER_EMBLEM_PATHS = {
  shield: CIPHER_SHIELD_PATH,
  jaaliInner: CIPHER_JAALI_INNER_PATH,
  archOuter: CIPHER_ARCH_OUTER_PATH,
  archMiddle: CIPHER_ARCH_MIDDLE_PATH,
  archInner: CIPHER_ARCH_INNER_PATH,
  crownDiamond: CIPHER_CROWN_DIAMOND_PATH,
} as const;

interface CipherEmblemArrivalProps {
  animate?: boolean;
  className?: string;
}

/**
 * Primary Welcome centerpiece using exact `CipherLogoMark` geometry with
 * procedural Architectural Assembly (`80ms–900ms`, one-shot, static under reduced motion).
 */
export const CipherEmblemArrival: React.FC<CipherEmblemArrivalProps> = ({
  animate = true,
  className = '',
}) => {
  const reduce = useCitizenReducedMotion();
  const play = animate && !reduce;

  return (
    <div
      className={`relative inline-flex items-center justify-center w-[62px] h-[62px] sm:w-[112px] sm:h-[112px] lg:w-[136px] lg:h-[136px] 2xl:w-[152px] 2xl:h-[152px] [@media(max-height:800px)]:lg:w-[112px] [@media(max-height:800px)]:lg:h-[112px] [@media(max-height:700px)]:sm:w-[88px] [@media(max-height:700px)]:sm:h-[88px] select-none pointer-events-none ${className}`}
      aria-hidden="true"
    >
      <svg
        viewBox="0 0 44 44"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="w-full h-full drop-shadow-[0_6px_18px_rgba(23,40,62,0.06)]"
      >
        {/* Warm ivory fill settles subtly as outline completes */}
        <motion.path
          d={CIPHER_SHIELD_PATH}
          fill="#FFFFFF"
          initial={play ? { fillOpacity: 0 } : false}
          animate={{ fillOpacity: 1 }}
          transition={{ duration: play ? 0.35 : 0, delay: play ? 0.42 : 0, ease: CITIZEN_EASE_OUT }}
        />

        {/* Primary stepped architectural shield outline */}
        <motion.path
          d={CIPHER_SHIELD_PATH}
          stroke="#17283E"
          strokeWidth="1.75"
          strokeLinejoin="round"
          initial={play ? { pathLength: 0, opacity: 0.25 } : false}
          animate={{ pathLength: 1, opacity: 1 }}
          transition={{ duration: play ? 0.42 : 0, delay: play ? 0.08 : 0, ease: CITIZEN_EASE_OUT }}
        />

        {/* Inner stepped jaali corner frame */}
        <motion.path
          d={CIPHER_JAALI_INNER_PATH}
          stroke="#E8E4DC"
          strokeWidth="1"
          initial={play ? { pathLength: 0, opacity: 0 } : false}
          animate={{ pathLength: 1, opacity: 1 }}
          transition={{ duration: play ? 0.38 : 0, delay: play ? 0.16 : 0, ease: CITIZEN_EASE_OUT }}
        />

        {/* Internal concentric identity arches (navy / signature brass / navy) */}
        <motion.path
          d={CIPHER_ARCH_OUTER_PATH}
          stroke="#17283E"
          strokeWidth="1.65"
          strokeLinecap="round"
          initial={play ? { pathLength: 0, opacity: 0 } : false}
          animate={{ pathLength: 1, opacity: 1 }}
          transition={{ duration: play ? 0.34 : 0, delay: play ? 0.24 : 0, ease: CITIZEN_EASE_OUT }}
        />
        <motion.path
          d={CIPHER_ARCH_MIDDLE_PATH}
          stroke="#B38B52"
          strokeWidth="1.65"
          strokeLinecap="round"
          initial={play ? { pathLength: 0, opacity: 0 } : false}
          animate={{ pathLength: 1, opacity: 1 }}
          transition={{ duration: play ? 0.34 : 0, delay: play ? 0.34 : 0, ease: CITIZEN_EASE_OUT }}
        />
        <motion.path
          d={CIPHER_ARCH_INNER_PATH}
          stroke="#17283E"
          strokeWidth="1.65"
          strokeLinecap="round"
          initial={play ? { pathLength: 0, opacity: 0 } : false}
          animate={{ pathLength: 1, opacity: 1 }}
          transition={{ duration: play ? 0.3 : 0, delay: play ? 0.44 : 0, ease: CITIZEN_EASE_OUT }}
        />

        {/* Architectural keystone diamond at crown */}
        <motion.path
          d={CIPHER_CROWN_DIAMOND_PATH}
          fill="#B38B52"
          initial={play ? { opacity: 0, scale: 0.6 } : false}
          animate={{ opacity: 1, scale: 1 }}
          style={{ transformOrigin: '22px 10.4px' }}
          transition={{ duration: play ? 0.28 : 0, delay: play ? 0.48 : 0, ease: CITIZEN_EASE_OUT }}
        />
      </svg>
    </div>
  );
};

interface CipherEmblemWatermarkProps {
  quiet?: boolean;
}

/**
 * Large restrained architectural outline behind the workspace derived from the exact
 * `CipherLogoMark` paths. Provides subtle Welcome depth (`0.064`) and recedes cleanly (`0.014`)
 * during active conversation.
 */
export const CipherEmblemWatermark: React.FC<CipherEmblemWatermarkProps> = ({
  quiet = false,
}) => {
  const reduce = useCitizenReducedMotion();

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none select-none absolute inset-0 z-0 overflow-hidden flex items-center justify-center"
    >
      <motion.svg
        viewBox="0 0 44 44"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        initial={reduce ? false : { opacity: 0 }}
        animate={{ opacity: quiet ? 0.012 : 0.036 }}
        transition={{
          duration: reduce ? 0 : quiet ? 0.42 : 0.65,
          delay: reduce || quiet ? 0 : 0.38,
          ease: CITIZEN_EASE_OUT,
        }}
        className="w-[320px] h-[320px] sm:w-[480px] sm:h-[480px] lg:w-[600px] lg:h-[600px] 2xl:w-[700px] 2xl:h-[700px] -translate-y-8"
      >
        <path d={CIPHER_SHIELD_PATH} stroke="#17283E" strokeWidth="0.45" strokeLinejoin="round" />
        <path d={CIPHER_JAALI_INNER_PATH} stroke="#B38B52" strokeWidth="0.32" />
        <path d={CIPHER_ARCH_OUTER_PATH} stroke="#17283E" strokeWidth="0.38" strokeLinecap="round" />
        <path d={CIPHER_ARCH_MIDDLE_PATH} stroke="#B38B52" strokeWidth="0.38" strokeLinecap="round" />
        <path d={CIPHER_ARCH_INNER_PATH} stroke="#17283E" strokeWidth="0.34" strokeLinecap="round" />
        <path d={CIPHER_CROWN_DIAMOND_PATH} stroke="#B38B52" strokeWidth="0.3" />
      </motion.svg>
    </div>
  );
};
