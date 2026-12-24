import React, { useEffect, useState } from 'react';
import { motion } from 'motion/react';
import { CITIZEN_EASE_OUT, useCitizenReducedMotion } from '../../components/motion/motionTokens';

interface BrassSignalProps {
  notificationId: string;
  isNewArrival: boolean;
  consumedSignalIdsRef: React.MutableRefObject<Set<string>>;
  children: React.ReactNode;
}

/**
 * Procedural Brass Signal motion representing the arrival of genuinely new,
 * authorized information without hiding content or replaying across mounts,
 * filters, or language switches. Cleans up decorative connector geometry once settled.
 */
export const BrassSignal: React.FC<BrassSignalProps> = ({
  notificationId,
  isNewArrival,
  consumedSignalIdsRef,
  children,
}) => {
  const reduce = useCitizenReducedMotion();
  const [shouldPlay] = useState(
    () =>
      Boolean(
        isNewArrival &&
          !reduce &&
          !consumedSignalIdsRef.current.has(notificationId)
      )
  );
  const [signalSettled, setSignalSettled] = useState(false);

  useEffect(() => {
    if (isNewArrival) {
      consumedSignalIdsRef.current.add(notificationId);
    }
    if (!shouldPlay || reduce) return;
    const timer = window.setTimeout(() => setSignalSettled(true), 780);
    return () => window.clearTimeout(timer);
  }, [consumedSignalIdsRef, isNewArrival, notificationId, reduce, shouldPlay]);

  const animateNow = shouldPlay && !reduce;

  if (!animateNow) {
    return <div>{children}</div>;
  }

  return (
    <div className="relative">
      {!signalSettled && (
        <div
          aria-hidden="true"
          className="pointer-events-none flex items-center gap-1.5 mb-1.5"
        >
          <svg width="24" height="10" viewBox="0 0 24 10" className="shrink-0 overflow-visible">
            <motion.line
              x1="0"
              y1="5"
              x2="20"
              y2="5"
              stroke="var(--citizen-brass)"
              strokeWidth="1.5"
              strokeLinecap="round"
              initial={{ pathLength: 0, opacity: 0.45 }}
              animate={{ pathLength: 1, opacity: [0.45, 0.95, 0] }}
              transition={{
                pathLength: { duration: 0.34, delay: 0.08, ease: CITIZEN_EASE_OUT },
                opacity: { duration: 0.74, times: [0, 0.45, 1], ease: CITIZEN_EASE_OUT },
              }}
            />
          </svg>
          <motion.span
            className="w-1.5 h-1.5 rotate-45 bg-[var(--citizen-brass)] shrink-0"
            initial={{ scale: 0.4, opacity: 0 }}
            animate={{ scale: [0.4, 1, 0.85], opacity: [0, 1, 0] }}
            transition={{ duration: 0.65, delay: 0.14, ease: CITIZEN_EASE_OUT }}
          />
        </div>
      )}

      <motion.div
        initial={{ y: 4, opacity: 0.96 }}
        animate={{ y: 0, opacity: 1 }}
        transition={{ duration: 0.38, delay: 0.24, ease: CITIZEN_EASE_OUT }}
      >
        {children}
      </motion.div>
    </div>
  );
};
