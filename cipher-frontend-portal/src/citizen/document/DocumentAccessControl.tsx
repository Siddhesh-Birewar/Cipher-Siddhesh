import React from 'react';
import { FileText } from 'lucide-react';
import { LanguageCode } from '../../types/cipher';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { useLivingDocument } from './LivingDocumentContext';

interface DocumentAccessControlProps {
  language: LanguageCode;
}

/**
 * Restrained header toggle giving citizens one-click access to their developing
 * Living Document once genuine local draft information exists.
 */
export const DocumentAccessControl: React.FC<DocumentAccessControlProps> = ({
  language,
}) => {
  const { projection, isOpen, hasUnseenUpdate, toggleDocument } = useLivingDocument();
  const copy = CITIZEN_COPY[language].document;

  if (!projection.hasContent) return null;

  return (
    <button
      type="button"
      onClick={(e) => toggleDocument(e.currentTarget)}
      aria-expanded={isOpen}
      aria-label={isOpen ? copy.accessButtonAriaOpen : copy.accessButtonAriaClosed}
      className={`relative inline-flex items-center justify-center gap-1.5 px-2.5 sm:px-3 min-w-[44px] min-h-[44px] rounded-[var(--citizen-radius-md)] border text-xs font-semibold transition-colors whitespace-nowrap ${
        isOpen
          ? 'bg-[var(--citizen-brass-subtle)] border-[var(--citizen-brass)] text-[var(--citizen-navy)]'
          : 'bg-[var(--citizen-surface-pure)] border-[var(--citizen-border-strong)] hover:border-[var(--citizen-navy)] text-[var(--citizen-navy)]'
      }`}
    >
      <FileText className="w-3.5 h-3.5 text-[var(--citizen-brass-text)] shrink-0" aria-hidden="true" />
      <span className="max-[359px]:sr-only devanagari-safe">{copy.accessButtonLabel}</span>
      {hasUnseenUpdate && !isOpen && (
        <span
          title={copy.unseenUpdateLabel}
          className="w-2 h-2 rounded-full bg-[var(--citizen-brass)] shrink-0"
          aria-hidden="true"
        />
      )}
    </button>
  );
};
