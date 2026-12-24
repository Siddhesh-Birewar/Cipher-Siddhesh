import React from 'react';
import { WifiOff } from 'lucide-react';
import { LanguageCode } from '../../types/cipher';
import { Button } from '../components/ui/Button';
import { ServiceError } from '../domain/types';
import { CITIZEN_COPY } from '../i18n/citizenCopy';

interface ConversationNoticeProps {
  language: LanguageCode;
  intakeAvailable: boolean;
  intakeError: ServiceError | null;
  onDismissError: () => void;
  onOpenReview: () => void;
}

/**
 * Operational notice clearly visually separated from assistant messages.
 * Communicates unavailable intake or request errors without masquerading as an AI agent reply.
 */
export const ConversationNotice: React.FC<ConversationNoticeProps> = ({
  language,
  intakeAvailable,
  intakeError,
  onDismissError,
  onOpenReview,
}) => {
  const copy = CITIZEN_COPY[language].conversation;

  if (intakeError && intakeError.kind !== 'unavailable') {
    return (
      <div
        role="alert"
        className="rounded-[var(--citizen-radius-lg)] bg-[var(--citizen-error-bg)] border border-[var(--citizen-error-border)] p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs sm:text-sm text-[var(--citizen-error-text)]"
      >
        <p className="leading-relaxed">{intakeError.message}</p>
        <button
          type="button"
          onClick={onDismissError}
          className="self-start sm:self-auto font-semibold underline text-xs shrink-0"
        >
          Dismiss
        </button>
      </div>
    );
  }

  if (!intakeAvailable) {
    return (
      <div
        role="status"
        className="rounded-[var(--citizen-radius-lg)] bg-[var(--citizen-surface)] border border-[var(--citizen-border)] px-4 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
      >
        <div className="flex items-start gap-2.5 max-w-[620px]">
          <WifiOff
            className="w-4 h-4 text-[var(--citizen-brass-text)] shrink-0 mt-0.5"
            aria-hidden="true"
          />
          <div className="space-y-0.5 text-xs leading-relaxed">
            <p className="font-semibold text-[var(--citizen-navy)] devanagari-safe">
              {copy.offlineNoticeTitle}
            </p>
            <p className="text-[var(--citizen-text-secondary)] devanagari-safe">
              {copy.offlineNoticeBody}
            </p>
          </div>
        </div>
        <Button
          variant="secondary"
          size="sm"
          onClick={onOpenReview}
          className="self-start sm:self-auto shrink-0 devanagari-safe"
        >
          {copy.openReviewAction}
        </Button>
      </div>
    );
  }

  return null;
};
