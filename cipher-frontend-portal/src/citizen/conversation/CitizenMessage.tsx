import React from 'react';
import {
  AlertCircle,
  Check,
  Clock,
  Mic,
  Paperclip,
  XCircle,
} from 'lucide-react';
import { LanguageCode } from '../../types/cipher';
import { useContextualSurface } from '../contextual/ContextualSurfaceContext';
import { useLivingDocument } from '../document/LivingDocumentContext';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import {
  IntakeMessage,
  LocalEvidenceAttachment,
  MessageOperationStatus,
} from '../domain/types';

interface CitizenMessageProps {
  message: IntakeMessage;
  language: LanguageCode;
  linkedAttachments?: LocalEvidenceAttachment[];
  animateArrival?: boolean;
}

export const CitizenMessage: React.FC<CitizenMessageProps> = ({
  message,
  language,
  linkedAttachments = [],
  animateArrival = false,
}) => {
  const copy = CITIZEN_COPY[language].conversation;
  const evCopy = CITIZEN_COPY[language].evidence;
  const { openSurface } = useContextualSurface();
  const { highlightedStatementId } = useLivingDocument();
  const isHighlighted = highlightedStatementId === message.id;
  const isVoice = message.sourceKind === 'voice_transcript';
  const opStatus: MessageOperationStatus = message.operationStatus ?? 'local';

  const statusMeta = (() => {
    switch (opStatus) {
      case 'sending':
        return {
          label: copy.msgSending,
          tone: 'bg-[var(--citizen-info-bg)] border-[var(--citizen-info-border)] text-[var(--citizen-info-text)]',
          icon: <Clock className="w-3 h-3" aria-hidden="true" />,
        };
      case 'acknowledged':
        return {
          label: copy.msgAcknowledged,
          tone: 'bg-[var(--citizen-info-bg)] border-[var(--citizen-info-border)] text-[var(--citizen-info-text)]',
          icon: <Check className="w-3 h-3" aria-hidden="true" />,
        };
      case 'processing':
        return {
          label: copy.msgProcessing,
          tone: 'bg-[var(--citizen-info-bg)] border-[var(--citizen-info-border)] text-[var(--citizen-info-text)]',
          icon: <Clock className="w-3 h-3" aria-hidden="true" />,
        };
      case 'completed':
        return {
          label: copy.msgCompleted,
          tone: 'bg-[var(--citizen-success-bg)] border-[var(--citizen-success-border)] text-[var(--citizen-success-text)]',
          icon: <Check className="w-3 h-3" aria-hidden="true" />,
        };
      case 'failed':
        return {
          label: copy.msgFailed,
          tone: 'bg-[var(--citizen-error-bg)] border-[var(--citizen-error-border)] text-[var(--citizen-error-text)]',
          icon: <XCircle className="w-3 h-3" aria-hidden="true" />,
        };
      case 'uncertain':
        return {
          label: copy.msgUncertain,
          tone: 'bg-[var(--citizen-warning-bg)] border-[var(--citizen-warning-border)] text-[var(--citizen-warning-text)]',
          icon: <AlertCircle className="w-3 h-3" aria-hidden="true" />,
        };
      case 'cancelled_locally':
        return {
          label: copy.msgCancelled,
          tone: 'bg-[var(--citizen-unavailable-bg)] border-[var(--citizen-unavailable-border)] text-[var(--citizen-unavailable-text)]',
          icon: <XCircle className="w-3 h-3" aria-hidden="true" />,
        };
      default:
        return {
          label: isVoice ? copy.citizenBadgeVoice : copy.citizenBadgeLocal,
          tone: 'bg-[var(--citizen-surface-pure)]/85 border-[var(--citizen-border)] text-[var(--citizen-navy)]',
          icon: null,
        };
    }
  })();

  return (
    <div className={`flex justify-end ${animateArrival ? 'citizen-message-enter' : ''}`}>
      <article
        data-citizen-statement-id={message.id}
        aria-label={copy.citizenStatementAria}
        className={`max-w-[90%] sm:max-w-[82%] rounded-[var(--citizen-radius-message)] bg-[var(--citizen-stone)] border px-4 py-3 text-[var(--citizen-navy)] space-y-2 transition-shadow ${
          isHighlighted
            ? 'border-[var(--citizen-brass)] ring-2 ring-[var(--citizen-brass)]/45'
            : 'border-[var(--citizen-border)]'
        }`}
      >
        <p className="text-[15px] leading-[1.68] whitespace-pre-wrap break-words devanagari-safe">
          {message.text}
        </p>

        {linkedAttachments.length > 0 && (
          <ul
            aria-label={copy.linkedFilesLabel}
            className="flex flex-wrap gap-1.5 pt-1 border-t border-[var(--citizen-border)]/70"
          >
            {linkedAttachments.map((att) => (
              <li key={att.localAttachmentId}>
                <button
                  type="button"
                  data-evidence-anchor={att.localAttachmentId}
                  onClick={(e) =>
                    openSurface('evidence', e.currentTarget, {
                      selectedAttachmentId: att.localAttachmentId,
                    })
                  }
                  aria-label={`${evCopy.inspectAriaPrefix} ${att.fileName}`}
                  className="inline-flex items-center gap-1.5 px-2 py-0.5 min-h-[28px] rounded-[var(--citizen-radius-sm)] bg-[var(--citizen-surface-pure)]/90 border border-[var(--citizen-border)] hover:border-[var(--citizen-brass)] text-[11px] text-[var(--citizen-navy)] max-w-[230px] transition-colors"
                >
                  <Paperclip className="w-3 h-3 text-[var(--citizen-brass-text)] shrink-0" aria-hidden="true" />
                  <span className="truncate font-medium">{att.fileName}</span>
                  <span className="font-mono text-[10px] text-[var(--citizen-text-muted)] shrink-0">
                    {att.sizeLabel}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}

        {message.removedAttachmentNames && message.removedAttachmentNames.length > 0 && (
          <p className="text-[11px] text-[var(--citizen-text-muted)] italic devanagari-safe pt-0.5">
            {copy.removedAttachmentLabel}: {message.removedAttachmentNames.join(', ')}
          </p>
        )}

        {message.errorSummary && (
          <p className="text-xs text-[var(--citizen-error-text)] leading-snug devanagari-safe">
            {message.errorSummary}
          </p>
        )}

        <div className="flex flex-wrap items-center justify-end gap-1.5 text-[11px] text-[var(--citizen-text-muted)]">
          {opStatus === 'completed' || opStatus === 'acknowledged' ? (
            <span
              className="inline-flex items-center text-[var(--citizen-text-muted)]"
              aria-label={statusMeta.label}
              title={statusMeta.label}
            >
              <Check className="w-3 h-3" aria-hidden="true" />
            </span>
          ) : opStatus === 'local' ? (
            isVoice ? (
              <span
                className="inline-flex items-center text-[var(--citizen-brass-text)]"
                aria-label={copy.citizenBadgeVoice}
                title={copy.citizenBadgeVoice}
              >
                <Mic className="w-3 h-3" aria-hidden="true" />
              </span>
            ) : null
          ) : (
            <span
              className={`inline-flex items-center gap-1 px-2 py-0.5 rounded border text-[10.5px] font-medium devanagari-safe ${statusMeta.tone}`}
            >
              {statusMeta.icon}
              <span>{statusMeta.label}</span>
            </span>
          )}
          <span className="font-mono">{message.timestamp}</span>
        </div>
      </article>
    </div>
  );
};
