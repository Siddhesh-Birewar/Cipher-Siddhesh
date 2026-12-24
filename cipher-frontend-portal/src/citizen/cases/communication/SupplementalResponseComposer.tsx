import React, { useRef } from 'react';
import { Loader2, Paperclip, Send, Trash2 } from 'lucide-react';
import { LanguageCode } from '../../../types/cipher';
import { Button } from '../../components/ui/Button';
import { IconButton } from '../../components/ui/IconButton';
import { StatusIndicator } from '../../components/ui/StatusIndicator';
import { InlineNotice, Surface } from '../../components/ui/Surface';
import { LocalAttachmentId } from '../../domain/types';
import { CITIZEN_COPY } from '../../i18n/citizenCopy';
import {
  CitizenCaseInformationRequest,
  LocalSupplementalAttachment,
  SupplementalSubmissionState,
} from '../caseTypes';

interface SupplementalResponseComposerProps {
  language: LanguageCode;
  canRespond: boolean;
  canAttachFiles: boolean;
  unavailableReason?: string;
  messageText: string;
  onChangeMessageText: (next: string) => void;
  targetRequest: CitizenCaseInformationRequest | null;
  onClearTargetRequest: () => void;
  stagedAttachments: LocalSupplementalAttachment[];
  validationWarnings: string[];
  onClearWarnings: () => void;
  onAddFiles: (files: FileList | File[]) => void;
  onRemoveAttachment: (id: LocalAttachmentId) => void;
  onUpdateAttachmentDescription: (id: LocalAttachmentId, desc: string) => void;
  submissionState: SupplementalSubmissionState;
  canReconcile: boolean;
  onSubmit: () => void;
  onReconcile: () => void;
  textareaRef?: React.RefObject<HTMLTextAreaElement | null>;
}

/**
 * Isolated case-scoped composer for sending supplemental citizen responses and
 * locally staged supporting files only when backend capability and explicit
 * case authorization permit. Never conflates staged local files with registered evidence.
 */
export const SupplementalResponseComposer: React.FC<SupplementalResponseComposerProps> = ({
  language,
  canRespond,
  canAttachFiles,
  unavailableReason,
  messageText,
  onChangeMessageText,
  targetRequest,
  onClearTargetRequest,
  stagedAttachments,
  validationWarnings,
  onClearWarnings,
  onAddFiles,
  onRemoveAttachment,
  onUpdateAttachmentDescription,
  submissionState,
  canReconcile,
  onSubmit,
  onReconcile,
  textareaRef,
}) => {
  const copy = CITIZEN_COPY[language].cases.communication;
  const fileInputRef = useRef<HTMLInputElement>(null);

  if (!canRespond) {
    return (
      <Surface level={1} padding="md" className="space-y-2">
        <span className="citizen-eyebrow block text-[10px] devanagari-safe">
          {copy.composerEyebrow}
        </span>
        <InlineNotice variant="info" className="devanagari-safe">
          {unavailableReason || copy.composerUnavailableBody}
        </InlineNotice>
      </Surface>
    );
  }

  const isSubmitting = submissionState.status === 'submitting';
  const isUncertain = submissionState.status === 'uncertain';
  const canSendNow = messageText.trim().length > 0 && !isSubmitting && !isUncertain;

  return (
    <Surface level={2} padding="md" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="citizen-eyebrow block text-[10px] devanagari-safe">
          {copy.composerEyebrow}
        </span>
        {targetRequest && (
          <div className="flex items-center gap-2">
            <StatusIndicator
              kind="info"
              label={`${copy.respondingToPrefix} ${targetRequest.title}`}
            />
            <button
              type="button"
              onClick={onClearTargetRequest}
              className="text-[11px] font-medium text-[var(--citizen-text-muted)] hover:text-[var(--citizen-navy)] underline min-h-[28px] devanagari-safe"
            >
              {copy.clearTargetBtn}
            </button>
          </div>
        )}
      </div>

      {submissionState.status === 'uncertain' && (
        <InlineNotice variant="warning" className="space-y-2 devanagari-safe">
          <p className="font-semibold">{copy.uncertainTitle}</p>
          <p>{submissionState.message || copy.uncertainBody}</p>
          {submissionState.correlationId && (
            <p className="font-mono text-[11px] text-[var(--citizen-text-muted)]">
              {submissionState.correlationId}
            </p>
          )}
          {canReconcile && (
            <div className="pt-1">
              <Button variant="secondary" size="sm" onClick={onReconcile}>
                {copy.reconcileBtn}
              </Button>
            </div>
          )}
        </InlineNotice>
      )}

      {submissionState.status === 'error' && (
        <InlineNotice variant="error" className="devanagari-safe">
          {submissionState.error?.message}
        </InlineNotice>
      )}

      {submissionState.status === 'unavailable' && (
        <InlineNotice variant="info" className="devanagari-safe">
          {submissionState.message || copy.composerUnavailableBody}
        </InlineNotice>
      )}

      {validationWarnings.length > 0 && (
        <InlineNotice variant="warning" className="space-y-1">
          {validationWarnings.map((w) => (
            <p key={w}>{w}</p>
          ))}
          <button
            type="button"
            onClick={onClearWarnings}
            className="text-xs font-medium underline text-[var(--citizen-navy)] devanagari-safe"
          >
            {copy.dismissWarningBtn}
          </button>
        </InlineNotice>
      )}

      <div className="space-y-1.5">
        <label
          htmlFor="case-supplemental-input"
          className="text-xs font-medium text-[var(--citizen-navy)] block devanagari-safe"
        >
          {copy.composerLabel}
        </label>
        <textarea
          ref={textareaRef}
          id="case-supplemental-input"
          rows={4}
          value={messageText}
          disabled={isSubmitting || isUncertain}
          onChange={(e) => onChangeMessageText(e.target.value)}
          placeholder={copy.composerPlaceholder}
          className="w-full rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border)] px-3.5 py-2.5 text-sm text-[var(--citizen-text-primary)] placeholder:text-[var(--citizen-text-muted)] focus:outline-none focus:border-[var(--citizen-navy)] disabled:opacity-60"
        />
      </div>

      {stagedAttachments.length > 0 && (
        <div className="space-y-2 pt-1">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-medium text-[var(--citizen-text-muted)] devanagari-safe">
              {copy.stagedFilesHeading}
            </span>
            <StatusIndicator kind="local_only" label={copy.stagedNotRegisteredBadge} />
          </div>
          <div className="space-y-2">
            {stagedAttachments.map((att) => (
              <div
                key={att.localAttachmentId}
                className="p-2.5 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border)] space-y-2"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <p className="text-xs font-medium text-[var(--citizen-navy)] truncate">
                      {att.fileName}
                    </p>
                    <p className="text-[11px] text-[var(--citizen-text-muted)]">
                      {att.sizeLabel} · {att.mimeType}
                    </p>
                  </div>
                  <IconButton
                    variant="subtle"
                    aria-label={`${copy.removeStagedAria}: ${att.fileName}`}
                    disabled={isSubmitting || isUncertain}
                    onClick={() => onRemoveAttachment(att.localAttachmentId)}
                  >
                    <Trash2 className="w-4 h-4" aria-hidden="true" />
                  </IconButton>
                </div>
                <input
                  type="text"
                  value={att.citizenDescription}
                  disabled={isSubmitting || isUncertain}
                  onChange={(e) =>
                    onUpdateAttachmentDescription(att.localAttachmentId, e.target.value)
                  }
                  placeholder={copy.stagedNotePlaceholder}
                  aria-label={`${copy.stagedNotePlaceholder}: ${att.fileName}`}
                  className="w-full min-h-[36px] rounded-[var(--citizen-radius-sm)] bg-[var(--citizen-canvas)] border border-[var(--citizen-border)] px-2.5 text-xs text-[var(--citizen-text-primary)] focus:outline-none focus:border-[var(--citizen-navy)]"
                />
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        {canAttachFiles ? (
          <div>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".jpg,.jpeg,.png,.webp,.gif,.mp4,.mov,.webm,.mp3,.wav,.m4a,.ogg,.pdf,.doc,.docx,.txt"
              className="sr-only"
              aria-label={copy.attachFileBtn}
              onChange={(e) => {
                if (e.target.files) onAddFiles(e.target.files);
                e.currentTarget.value = '';
              }}
            />
            <Button
              variant="secondary"
              size="sm"
              disabled={isSubmitting || isUncertain}
              onClick={() => fileInputRef.current?.click()}
              className="devanagari-safe"
            >
              <Paperclip className="w-3.5 h-3.5 text-[var(--citizen-brass-text)]" aria-hidden="true" />
              <span>{copy.attachFileBtn}</span>
            </Button>
          </div>
        ) : (
          <span className="text-[11px] text-[var(--citizen-text-muted)] devanagari-safe">
            {copy.attachmentsNotAuthorizedNote}
          </span>
        )}

        <Button
          variant="primary"
          size="md"
          disabled={!canSendNow}
          onClick={onSubmit}
          className="devanagari-safe"
        >
          {isSubmitting ? (
            <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
          ) : (
            <Send className="w-4 h-4 text-[var(--citizen-brass-hairline)]" aria-hidden="true" />
          )}
          <span>{isSubmitting ? copy.submittingBtn : copy.submitBtn}</span>
        </Button>
      </div>
    </Surface>
  );
};
