import React, { useEffect, useState } from 'react';
import { motion } from 'motion/react';
import { CITIZEN_EASE_OUT, useCitizenReducedMotion } from '../../../components/motion/motionTokens';

interface ArchitecturalConclusionProps {
  consumptionKey: string;
  hasLinkedEvent: boolean;
  consumedKeysRef: React.MutableRefObject<Set<string>>;
  children: React.ReactNode;
}

/**
 * Procedural Architectural Conclusion wrapper connecting an authoritative
 * resolution decision visually to the CIPHER brass geometry without hiding
 * administrative text or replaying across tab switches / language changes / refreshes.
 */
export const ArchitecturalConclusion: React.FC<ArchitecturalConclusionProps> = ({
  consumptionKey,
  hasLinkedEvent,
  consumedKeysRef,
  children,
}) => {
  const reduce = useCitizenReducedMotion();
  const [shouldPlay] = useState(
    () => !reduce && !consumedKeysRef.current.has(consumptionKey)
  );

  useEffect(() => {
    consumedKeysRef.current.add(consumptionKey);
  }, [consumedKeysRef, consumptionKey]);

  const animateNow = shouldPlay && !reduce;

  return (
    <div className="relative">
      {/* Stage 1 & 2 & 3: Architectural Rule + Optional Linked Event Brass Connector + Diamond */}
      <div aria-hidden="true" className="mb-3 flex items-center gap-2.5">
        {hasLinkedEvent && (
          <svg
            width="28"
            height="12"
            viewBox="0 0 28 12"
            className="shrink-0 overflow-visible"
          >
            <motion.line
              x1="0"
              y1="6"
              x2="22"
              y2="6"
              stroke="var(--citizen-brass)"
              strokeWidth="1.5"
              strokeLinecap="round"
              initial={animateNow ? { pathLength: 0, opacity: 0.4 } : false}
              animate={{ pathLength: 1, opacity: 1 }}
              transition={{
                duration: animateNow ? 0.42 : 0,
                delay: animateNow ? 0.1 : 0,
                ease: CITIZEN_EASE_OUT,
              }}
            />
          </svg>
        )}

        <motion.span
          className="w-2 h-2 rotate-45 bg-[var(--citizen-brass)] shrink-0"
          initial={animateNow ? { scale: 0.4, opacity: 0 } : false}
          animate={{ scale: 1, opacity: 1 }}
          transition={{
            duration: animateNow ? 0.24 : 0,
            delay: animateNow ? (hasLinkedEvent ? 0.45 : 0.14) : 0,
            ease: CITIZEN_EASE_OUT,
          }}
        />

        {/* Stage 4: Horizontal Brass Dossier Rule */}
        <motion.span
          className="h-px flex-1 origin-left bg-[var(--citizen-brass-hairline)]"
          initial={animateNow ? { scaleX: 0, opacity: 0.35 } : false}
          animate={{ scaleX: 1, opacity: 1 }}
          transition={{
            duration: animateNow ? 0.36 : 0,
            delay: animateNow ? (hasLinkedEvent ? 0.56 : 0.24) : 0,
            ease: CITIZEN_EASE_OUT,
          }}
        />
      </div>

      {/* Stage 5: Restrained Editorial Settling (content remains readable immediately) */}
      <motion.div
        initial={animateNow ? { y: 4, opacity: 0.96 } : false}
        animate={{ y: 0, opacity: 1 }}
        transition={{
          duration: animateNow ? 0.32 : 0,
          delay: animateNow ? (hasLinkedEvent ? 0.62 : 0.3) : 0,
          ease: CITIZEN_EASE_OUT,
        }}
      >
        {children}
      </motion.div>
    </div>
  );
};
