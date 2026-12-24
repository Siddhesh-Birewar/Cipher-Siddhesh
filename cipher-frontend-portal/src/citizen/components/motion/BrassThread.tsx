import React from 'react';
import { motion } from 'motion/react';
import { CITIZEN_DURATIONS, CITIZEN_EASE_OUT, useCitizenReducedMotion } from './motionTokens';

interface BrassThreadProps {
  orientation?: 'horizontal' | 'vertical';
  lengthClassName?: string;
  withEndpoint?: boolean;
  reveal?: boolean;
  className?: string;
}

/**
 * Reusable procedural Brass Thread motif.
 * Uses GPU scale transforms with one-shot reveal (zero continuous loops).
 */
export const BrassThread: React.FC<BrassThreadProps> = ({
  orientation = 'horizontal',
  lengthClassName = 'w-14',
  withEndpoint = true,
  reveal = true,
  className = '',
}) => {
  const reduce = useCitizenReducedMotion();
  const isHorizontal = orientation === 'horizontal';

  return (
    <span
      aria-hidden="true"
      className={`inline-flex items-center ${
        isHorizontal ? `flex-row ${lengthClassName}` : `flex-col ${lengthClassName}`
      } ${className}`}
    >
      <motion.span
        className={`block bg-[var(--citizen-brass)] ${
          isHorizontal ? 'h-[1.5px] flex-1 origin-left' : 'w-[1.5px] flex-1 origin-top'
        }`}
        initial={
          reveal && !reduce
            ? isHorizontal
              ? { scaleX: 0, opacity: 0.35 }
              : { scaleY: 0, opacity: 0.35 }
            : false
        }
        animate={isHorizontal ? { scaleX: 1, opacity: 1 } : { scaleY: 1, opacity: 1 }}
        transition={{
          duration: reduce ? 0 : CITIZEN_DURATIONS.deliberate,
          ease: CITIZEN_EASE_OUT,
        }}
      />
      {withEndpoint && (
        <motion.span
          className="block w-1.5 h-1.5 rotate-45 bg-[var(--citizen-brass)] shrink-0"
          initial={reveal && !reduce ? { opacity: 0 } : false}
          animate={{ opacity: 1 }}
          transition={{
            duration: reduce ? 0 : CITIZEN_DURATIONS.fast,
            delay: reduce ? 0 : 0.22,
            ease: CITIZEN_EASE_OUT,
          }}
        />
      )}
    </span>
  );
};
