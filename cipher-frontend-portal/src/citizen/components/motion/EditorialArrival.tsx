import React from 'react';
import { motion } from 'motion/react';
import { BrassThread } from './BrassThread';
import { CITIZEN_DURATIONS, CITIZEN_EASE_OUT, useCitizenReducedMotion } from './motionTokens';

interface EditorialArrivalProps {
  eyebrow?: string;
  title: React.ReactNode;
  titleId?: string;
  as?: 'h1' | 'h2';
  subtitle?: React.ReactNode;
  showThread?: boolean;
  action?: React.ReactNode;
  className?: string;
}

/**
 * Restrained architectural arrival sequence (<560ms total).
 * Never hides interactive content behind async loading and renders immediately under reduced motion.
 */
export const EditorialArrival: React.FC<EditorialArrivalProps> = ({
  eyebrow,
  title,
  titleId,
  as = 'h1',
  subtitle,
  showThread = true,
  action,
  className = '',
}) => {
  const reduce = useCitizenReducedMotion();
  const HeadingTag = as;

  return (
    <div className={`flex flex-col sm:flex-row sm:items-end justify-between gap-5 ${className}`}>
      <div className="space-y-2.5 max-w-[var(--citizen-max-reading)]">
        {(eyebrow || showThread) && (
          <motion.div
            className="flex items-center gap-3"
            initial={reduce ? false : { opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: reduce ? 0 : CITIZEN_DURATIONS.fast, ease: CITIZEN_EASE_OUT }}
          >
            {showThread && <BrassThread lengthClassName="w-8" withEndpoint={false} />}
            {eyebrow && <p className="citizen-eyebrow">{eyebrow}</p>}
          </motion.div>
        )}

        <motion.div
          initial={reduce ? false : { opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{
            duration: reduce ? 0 : 0.28,
            delay: reduce ? 0 : 0.06,
            ease: CITIZEN_EASE_OUT,
          }}
        >
          <HeadingTag
            id={titleId}
            className={
              as === 'h1'
                ? 'citizen-page-title devanagari-safe'
                : 'citizen-section-title devanagari-safe'
            }
          >
            {title}
          </HeadingTag>
        </motion.div>

        {subtitle && (
          <motion.p
            className="text-sm sm:text-base text-[var(--citizen-text-secondary)] leading-relaxed devanagari-safe"
            initial={reduce ? false : { opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{
              duration: reduce ? 0 : 0.26,
              delay: reduce ? 0 : 0.1,
              ease: CITIZEN_EASE_OUT,
            }}
          >
            {subtitle}
          </motion.p>
        )}
      </div>

      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
};
