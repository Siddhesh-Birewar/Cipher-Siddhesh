import React from 'react';
import { motion } from 'motion/react';
import { LanguageCode } from '../../types/cipher';
import {
  CITIZEN_DURATIONS,
  CITIZEN_EASE_OUT,
  useCitizenReducedMotion,
} from '../components/motion/motionTokens';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { CitizenStaticRouteId } from '../routes';

interface ConversationWelcomeHeaderProps {
  language: LanguageCode;
  animateArrival: boolean;
}

/**
 * Welcome header intentionally cleared for minimal composition.
 */
export const ConversationWelcomeHeader: React.FC<ConversationWelcomeHeaderProps> = () => {
  return null;
};

interface ConversationWelcomeFooterProps {
  language: LanguageCode;
  intakeAvailable: boolean;
  animateArrival: boolean;
  onNavigate: (route: CitizenStaticRouteId) => void;
}

/**
 * Operational offline availability notice beneath the Welcome composer (renders nothing when online).
 */
export const ConversationWelcomeFooter: React.FC<ConversationWelcomeFooterProps> = ({
  language,
  intakeAvailable,
  animateArrival,
}) => {
  const reduce = useCitizenReducedMotion();
  const copy = CITIZEN_COPY[language].welcome;
  const play = animateArrival && !reduce;

  if (intakeAvailable) {
    return null;
  }

  return (
    <motion.div
      initial={play ? { opacity: 0, y: 4 } : false}
      animate={{ opacity: 1, y: 0 }}
      transition={{
        duration: play ? CITIZEN_DURATIONS.deliberate : 0,
        delay: play ? 0.65 : 0,
        ease: CITIZEN_EASE_OUT,
      }}
      className="w-full max-w-[880px] mx-auto flex flex-col items-center text-center"
    >
      <p className="px-3 py-1 rounded-full bg-[var(--citizen-unavailable-bg)] border border-[var(--citizen-unavailable-border)] text-[11.5px] sm:text-xs font-medium text-[var(--citizen-unavailable-text)] devanagari-safe">
        {copy.offlineCompact}
      </p>
    </motion.div>
  );
};
