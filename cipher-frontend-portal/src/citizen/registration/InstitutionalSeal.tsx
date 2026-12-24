import React, { useEffect } from 'react';
import { motion } from 'motion/react';
import { CIPHER_EMBLEM_PATHS } from '../brand/CipherEmblem';
import { CITIZEN_EASE_OUT, useCitizenReducedMotion } from '../components/motion/motionTokens';

interface InstitutionalSealProps {
  animate: boolean;
  onSettled?: () => void;
}

/**
 * Signature Phase 3.7 procedural animation ("The Institutional Seal").
 * Strictly dormant until an authoritative registration confirmation event is
 * validated, uses the verbatim 6-path CIPHER emblem geometry, plays once per
 * registration attempt, and renders statically under `prefers-reduced-motion`.
 */
export const InstitutionalSeal: React.FC<InstitutionalSealProps> = ({
  animate,
  onSettled,
}) => {
  const reduce = useCitizenReducedMotion();
  const play = animate && !reduce;

  useEffect(() => {
    if (!play) {
      onSettled?.();
      return;
    }
    const timer = window.setTimeout(() => {
      onSettled?.();
    }, 1000);
    return () => window.clearTimeout(timer);
  }, [onSettled, play]);

  return (
    <div
      aria-hidden="true"
      className="relative inline-flex items-center justify-center w-20 h-20 select-none pointer-events-none"
    >
      <motion.svg
        viewBox="0 0 64 64"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        initial={play ? { opacity: 0, scale: 0.96 } : false}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: play ? 0.18 : 0, ease: CITIZEN_EASE_OUT }}
        className="w-full h-full"
      >
        {/* Stage 2: Architectural brass outer seal boundary */}
        <motion.circle
          cx="32"
          cy="32"
          r="29"
          stroke="#B38B52"
          strokeWidth="1.25"
          strokeDasharray="2 2"
          initial={play ? { pathLength: 0, opacity: 0.25 } : false}
          animate={{ pathLength: 1, opacity: 0.85 }}
          transition={{ duration: play ? 0.34 : 0, delay: play ? 0.12 : 0, ease: CITIZEN_EASE_OUT }}
        />
        <motion.circle
          cx="32"
          cy="32"
          r="26"
          stroke="#D8BD91"
          strokeWidth="0.9"
          initial={play ? { pathLength: 0, opacity: 0 } : false}
          animate={{ pathLength: 1, opacity: 1 }}
          transition={{ duration: play ? 0.32 : 0, delay: play ? 0.18 : 0, ease: CITIZEN_EASE_OUT }}
        />

        {/* Stage 3 & 4: Authoritative 6-path CIPHER shield composition */}
        <g transform="translate(10, 10)">
          <motion.path
            d={CIPHER_EMBLEM_PATHS.shield}
            fill="#FFFFFF"
            initial={play ? { fillOpacity: 0 } : false}
            animate={{ fillOpacity: 1 }}
            transition={{ duration: play ? 0.28 : 0, delay: play ? 0.42 : 0, ease: CITIZEN_EASE_OUT }}
          />
          <motion.path
            d={CIPHER_EMBLEM_PATHS.shield}
            stroke="#17283E"
            strokeWidth="1.75"
            strokeLinejoin="round"
            initial={play ? { pathLength: 0, opacity: 0.25 } : false}
            animate={{ pathLength: 1, opacity: 1 }}
            transition={{ duration: play ? 0.36 : 0, delay: play ? 0.3 : 0, ease: CITIZEN_EASE_OUT }}
          />
          <motion.path
            d={CIPHER_EMBLEM_PATHS.jaaliInner}
            stroke="#E8E4DC"
            strokeWidth="1"
            initial={play ? { pathLength: 0, opacity: 0 } : false}
            animate={{ pathLength: 1, opacity: 1 }}
            transition={{ duration: play ? 0.32 : 0, delay: play ? 0.36 : 0, ease: CITIZEN_EASE_OUT }}
          />
          <motion.path
            d={CIPHER_EMBLEM_PATHS.archOuter}
            stroke="#17283E"
            strokeWidth="1.65"
            strokeLinecap="round"
            initial={play ? { pathLength: 0, opacity: 0 } : false}
            animate={{ pathLength: 1, opacity: 1 }}
            transition={{ duration: play ? 0.28 : 0, delay: play ? 0.42 : 0, ease: CITIZEN_EASE_OUT }}
          />
          <motion.path
            d={CIPHER_EMBLEM_PATHS.archMiddle}
            stroke="#B38B52"
            strokeWidth="1.65"
            strokeLinecap="round"
            initial={play ? { pathLength: 0, opacity: 0 } : false}
            animate={{ pathLength: 1, opacity: 1 }}
            transition={{ duration: play ? 0.28 : 0, delay: play ? 0.5 : 0, ease: CITIZEN_EASE_OUT }}
          />
          <motion.path
            d={CIPHER_EMBLEM_PATHS.archInner}
            stroke="#17283E"
            strokeWidth="1.65"
            strokeLinecap="round"
            initial={play ? { pathLength: 0, opacity: 0 } : false}
            animate={{ pathLength: 1, opacity: 1 }}
            transition={{ duration: play ? 0.26 : 0, delay: play ? 0.56 : 0, ease: CITIZEN_EASE_OUT }}
          />
          <motion.path
            d={CIPHER_EMBLEM_PATHS.crownDiamond}
            fill="#B38B52"
            initial={play ? { opacity: 0, scale: 0.55 } : false}
            animate={{ opacity: 1, scale: 1 }}
            style={{ transformOrigin: '22px 10.4px' }}
            transition={{ duration: play ? 0.25 : 0, delay: play ? 0.62 : 0, ease: CITIZEN_EASE_OUT }}
          />
        </g>
      </motion.svg>
    </div>
  );
};
