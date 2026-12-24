import React, { useEffect, useState } from 'react';
import {
  ExternalLink,
  File,
  FileAudio,
  FileText,
  Image as ImageIcon,
  Lock,
  Video,
} from 'lucide-react';
import { LanguageCode } from '../../../types/cipher';
import { StatusIndicator } from '../../components/ui/StatusIndicator';
import { InlineNotice } from '../../components/ui/Surface';
import { FloatingSurface } from '../../contextual/FloatingSurface';
import { CITIZEN_COPY } from '../../i18n/citizenCopy';
import { ResolutionDocument } from './resolutionTypes';
import { isSafeResolutionDocumentUrl } from './resolutionValidation';

interface ResolutionDocumentModalProps {
  document: ResolutionDocument | null;
  language: LanguageCode;
  onClose: () => void;
}

/**
 * Safe read-only modal for inspecting department-issued resolution documents.
 * Enforces origin and expiry validation, never embeds unsandboxed PDFs (`<object>`/`<iframe>`),
 * and never invents preview or download URLs.
 */
export const ResolutionDocumentModal: React.FC<ResolutionDocumentModalProps> = ({
  document: doc,
  language,
  onClose,
}) => {
  const copy = CITIZEN_COPY[language].cases.resolution;
  const evCopy = CITIZEN_COPY[language].cases.evidence;
  const closeLabel = CITIZEN_COPY[language].surfaces.closeSurface;
  const [decodeError, setDecodeError] = useState(false);

  useEffect(() => {
    setDecodeError(false);
  }, [doc?.documentId]);

  const previewUrl =
    doc && isSafeResolutionDocumentUrl(doc.authorizedPreviewUrl, doc.urlExpiresAt)
      ? doc.authorizedPreviewUrl
      : null;
  const downloadUrl =
    doc && isSafeResolutionDocumentUrl(doc.authorizedDownloadUrl, doc.urlExpiresAt)
      ? doc.authorizedDownloadUrl
      : null;

  const CategoryIcon = !doc
    ? File
    : doc.category === 'photo'
    ? ImageIcon
    : doc.category === 'video'
    ? Video
    : doc.category === 'audio'
    ? FileAudio
    : FileText;

  return (
    <FloatingSurface
      open={doc !== null}
      title={doc ? doc.title : copy.documentModalTitle}
      closeLabel={closeLabel}
      variant="modal"
      widthClass="max-w-[680px]"
      onClose={onClose}
    >
      {doc && (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <StatusIndicator kind="info" label={copy.officialDocumentBadge} />
            {doc.decisionVersion && (
              <StatusIndicator
                kind="citizen_provided"
                label={`${copy.versionPrefix} ${doc.decisionVersion}`}
              />
            )}
          </div>

          <div className="rounded-[var(--citizen-radius-lg)] bg-[var(--citizen-canvas)] border border-[var(--citizen-border)] p-4">
            {previewUrl && !decodeError && doc.category === 'photo' ? (
              <div className="flex justify-center">
                <img
                  src={previewUrl}
                  alt={doc.title}
                  onError={() => setDecodeError(true)}
                  className="max-h-[340px] w-auto object-contain rounded-[var(--citizen-radius-sm)]"
                />
              </div>
            ) : previewUrl && !decodeError && doc.category === 'audio' ? (
              <audio
                controls
                src={previewUrl}
                onError={() => setDecodeError(true)}
                className="w-full"
              />
            ) : previewUrl && !decodeError && doc.category === 'video' ? (
              <video
                controls
                src={previewUrl}
                onError={() => setDecodeError(true)}
                className="w-full max-h-[340px] rounded-[var(--citizen-radius-sm)] bg-black"
              />
            ) : (
              <div className="flex items-start gap-3 py-2 text-xs text-[var(--citizen-text-secondary)] devanagari-safe">
                <CategoryIcon
                  className="w-5 h-5 text-[var(--citizen-brass-text)] shrink-0 mt-0.5"
                  aria-hidden="true"
                />
                <p>
                  {decodeError
                    ? evCopy.previewDecodeError
                    : doc.category === 'pdf'
                    ? evCopy.pdfMetadataOnlyNote
                    : evCopy.previewUnavailableNote}
                </p>
              </div>
            )}
          </div>

          <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs p-3.5 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface)] border border-[var(--citizen-border)] devanagari-safe">
            <div>
              <dt className="text-[var(--citizen-text-muted)]">{copy.documentIdLabel}</dt>
              <dd className="font-mono text-[var(--citizen-navy)] font-semibold break-all mt-0.5">
                {doc.documentId}
              </dd>
            </div>
            <div>
              <dt className="text-[var(--citizen-text-muted)]">{evCopy.mimeTypeLabel}</dt>
              <dd className="font-mono text-[var(--citizen-navy)] mt-0.5">
                {doc.mimeType}
                {doc.sizeLabel ? ` · ${doc.sizeLabel}` : ''}
              </dd>
            </div>
            {doc.issuedAt && (
              <div>
                <dt className="text-[var(--citizen-text-muted)]">{copy.issuedAtLabel}</dt>
                <dd className="text-[var(--citizen-navy)] mt-0.5">{doc.issuedAt}</dd>
              </div>
            )}
            {doc.signatureMetadata && (
              <div>
                <dt className="text-[var(--citizen-text-muted)]">{copy.signatureMetaLabel}</dt>
                <dd className="font-mono text-[11px] text-[var(--citizen-navy)] break-all mt-0.5">
                  {doc.signatureMetadata}
                </dd>
              </div>
            )}
          </dl>

          <InlineNotice variant="info" className="devanagari-safe">
            <span className="inline-flex items-start gap-2">
              <Lock className="w-3.5 h-3.5 shrink-0 mt-0.5" aria-hidden="true" />
              <span>{copy.documentReadOnlyNote}</span>
            </span>
          </InlineNotice>

          {downloadUrl && (
            <div className="flex justify-end">
              <a
                href={downloadUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-2 px-4 min-h-[44px] rounded-[var(--citizen-radius-md)] bg-[var(--citizen-navy)] hover:bg-[var(--citizen-navy-hover)] text-white text-sm font-medium transition-colors devanagari-safe"
              >
                <ExternalLink className="w-4 h-4" aria-hidden="true" />
                <span>{evCopy.openAuthorizedFileBtn}</span>
              </a>
            </div>
          )}
        </div>
      )}
    </FloatingSurface>
  );
};
