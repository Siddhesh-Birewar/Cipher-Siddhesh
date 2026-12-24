import React, { useState } from 'react';
import { FilePlus2, PauseCircle } from 'lucide-react';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { useCitizenDraft } from '../state/CitizenDraftContext';
import { LanguageCode } from '../../types/cipher';

interface IntakeControlBarProps {
  language: LanguageCode;
  compact?: boolean;
}

/**
 * Lightweight pause/new controls shown ONLY when the citizen
 * has an active backend session.
 * Processing engine (Online/Offline) lives inside the `+` composer menu, and
 * Web Portal intake is naturally conversational without a Guided/Explain toggle.
 */
export const IntakeControlBar: React.FC<IntakeControlBarProps> = ({
  language,
  compact = false,
}) => {
  const {
    serverSession,
    isDraftDirty,
    hasUnsentComposerText,
    pauseCurrentSession,
    startNewDraft,
  } = useCitizenDraft();
  const [confirmNewOpen, setConfirmNewOpen] = useState(false);
  const copy = CITIZEN_COPY[language].dialogs;
  const hasUnsavedWork = isDraftDirty || hasUnsentComposerText;

  if (!serverSession) {
    return null;
  }

  const handleRequestNew = () => {
    if (!hasUnsavedWork) {
      startNewDraft(language);
      return;
    }
    setConfirmNewOpen(true);
  };

  return (
    <div
      className={`w-full max-w-[840px] 2xl:max-w-[880px] mx-auto ${
        compact ? 'mb-1.5' : 'mb-2'
      }`}
    >
      <div className="flex flex-wrap items-center justify-end gap-1.5 text-xs">
        {serverSession.session_state !== 'SUBMITTED' && (
          <button
            type="button"
            onClick={() => void pauseCurrentSession()}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full border border-[var(--citizen-border)] bg-[var(--citizen-surface-pure)] text-[var(--citizen-text-secondary)] hover:text-[var(--citizen-navy)] transition-colors"
            title="Pause and save draft"
          >
            <PauseCircle className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Pause</span>
          </button>
        )}

        <button
          type="button"
          onClick={handleRequestNew}
          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full border border-[var(--citizen-border)] bg-[var(--citizen-surface-pure)] text-[var(--citizen-text-secondary)] hover:text-[var(--citizen-navy)] transition-colors"
          title="Start a new grievance draft"
        >
          <FilePlus2 className="w-3.5 h-3.5" aria-hidden="true" />
          <span>New</span>
        </button>
      </div>

      <ConfirmDialog
        open={confirmNewOpen}
        title={copy.newReportTitle}
        description={copy.newReportBody}
        confirmLabel={copy.newReportConfirm}
        cancelLabel={copy.newReportCancel}
        tone="danger"
        onCancel={() => setConfirmNewOpen(false)}
        onConfirm={() => {
          setConfirmNewOpen(false);
          startNewDraft(language);
        }}
      />
    </div>
  );
};
