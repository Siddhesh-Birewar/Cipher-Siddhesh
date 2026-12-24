import React from 'react';
import { File, FileAudio, FileText, Image as ImageIcon, Video, X } from 'lucide-react';
import { EvidenceCategory, LanguageCode } from '../../types/cipher';
import { LocalAttachmentId, LocalEvidenceAttachment } from '../domain/types';
import { CITIZEN_COPY } from '../i18n/citizenCopy';

interface ConversationAttachmentProps {
  attachment: LocalEvidenceAttachment;
  language: LanguageCode;
  onInspect: (id: LocalAttachmentId, triggerEl?: HTMLElement | null) => void;
  onRemove: (id: LocalAttachmentId) => void;
}

function getSmallIcon(category: EvidenceCategory) {
  switch (category) {
    case 'photo':
      return <ImageIcon className="w-3.5 h-3.5 text-[var(--citizen-navy)]" aria-hidden="true" />;
    case 'video':
      return <Video className="w-3.5 h-3.5 text-[var(--citizen-navy)]" aria-hidden="true" />;
    case 'audio':
      return <FileAudio className="w-3.5 h-3.5 text-[var(--citizen-brass-text)]" aria-hidden="true" />;
    case 'pdf':
      return <FileText className="w-3.5 h-3.5 text-[var(--citizen-navy)]" aria-hidden="true" />;
    default:
      return <File className="w-3.5 h-3.5 text-[var(--citizen-text-muted)]" aria-hidden="true" />;
  }
}

export const ConversationAttachment: React.FC<ConversationAttachmentProps> = ({
  attachment,
  language,
  onInspect,
  onRemove,
}) => {
  const copy = CITIZEN_COPY[language].composer;
  const evCopy = CITIZEN_COPY[language].evidence;

  return (
    <div className="inline-flex items-center gap-1 max-w-[240px] pl-1.5 pr-1 py-1 rounded-[10px] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border)] text-xs">
      <button
        type="button"
        data-evidence-anchor={attachment.localAttachmentId}
        onClick={(e) => onInspect(attachment.localAttachmentId, e.currentTarget)}
        aria-label={`${evCopy.inspectAriaPrefix} ${attachment.fileName}`}
        className="flex items-center gap-2 min-w-0 flex-1 text-left rounded-md px-0.5 py-0.5 hover:bg-[var(--citizen-canvas)] transition-colors"
      >
        {attachment.previewUrl && attachment.category === 'photo' ? (
          <img
            src={attachment.previewUrl}
            alt=""
            className="w-6 h-6 rounded object-cover shrink-0 border border-[var(--citizen-border)]"
          />
        ) : (
          <span className="w-6 h-6 rounded bg-[var(--citizen-canvas)] flex items-center justify-center shrink-0">
            {getSmallIcon(attachment.category)}
          </span>
        )}

        <span className="min-w-0 leading-tight block">
          <span className="block font-medium text-[var(--citizen-navy)] truncate text-[11.5px]">
            {attachment.fileName}
          </span>
          <span className="block font-mono text-[10px] text-[var(--citizen-text-muted)] truncate">
            {attachment.sizeLabel} · {copy.localChipStatus}
          </span>
        </span>
      </button>

      <button
        type="button"
        onClick={() => onRemove(attachment.localAttachmentId)}
        aria-label={`${copy.removeAttachmentAria}: ${attachment.fileName}`}
        className="inline-flex items-center justify-center w-6 h-6 rounded-md text-[var(--citizen-text-muted)] hover:text-[var(--citizen-error-text)] hover:bg-[var(--citizen-error-bg)] shrink-0 transition-colors"
      >
        <X className="w-3.5 h-3.5" aria-hidden="true" />
      </button>
    </div>
  );
};
