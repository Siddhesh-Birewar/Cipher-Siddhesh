import React, { useEffect, useState } from 'react';
import { ExternalLink, File, FileAudio, FileText, Image as ImageIcon, Lock, Video } from 'lucide-react';
import { LanguageCode } from '../../../types/cipher';
import { FloatingSurface } from '../../contextual/FloatingSurface';
import { StatusIndicator } from '../../components/ui/StatusIndicator';
import { InlineNotice } from '../../components/ui/Surface';
import { CITIZEN_COPY } from '../../i18n/citizenCopy';
import { RegisteredCaseEvidence } from '../caseTypes';
import { isSafeAuthorizedMediaUrl } from '../caseValidation';

interface RegisteredEvidenceModalProps {
  evidence: RegisteredCaseEvidence | null;
  language: LanguageCode;
  onClose: () => void;
}

/**
 * Read-only contextual inspection modal for authoritative server-registered evidence.
 * Preserves Phase 3.7 PDF safety (never renders `<object>` or `<iframe>`),
 * validates preview/download URLs against safe schemes, and offers zero local
 * Replace or Remove mutation controls.
 */
export const RegisteredEvidenceModal: React.FC<RegisteredEvidenceModalProps> = ({
  evidence,
  language,
  onClose,
}) => {
  const copy = CITIZEN_COPY[language].cases.evidence;
  const closeLabel = CITIZEN_COPY[language].surfaces.closeSurface;
  const [decodeError, setDecodeError] = useState(false);

  useEffect(() => {
    setDecodeError(false);
  }, [evidence?.evidenceId]);

  const previewUrl =
    evidence && isSafeAuthorizedMediaUrl(evidence.authorizedPreviewUrl)
      ? evidence.authorizedPreviewUrl
      : null;
  const downloadUrl =
    evidence && isSafeAuthorizedMediaUrl(evidence.authorizedDownloadUrl)
      ? evidence.authorizedDownloadUrl
      : null;

  const CategoryIcon = !evidence
    ? File
    : evidence.category === 'photo'
    ? ImageIcon
    : evidence.category === 'video'
    ? Video
    : evidence.category === 'audio'
    ? FileAudio
    : FileText;

  return (
    <FloatingSurface
      open={evidence !== null}
      title={evidence ? evidence.fileName : copy.inspectModalTitle}
      closeLabel={closeLabel}
      variant="modal"
      widthClass="max-w-[680px]"
      onClose={onClose}
    >
      {evidence && (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <StatusIndicator kind="info" label={copy.registeredReadOnlyBadge} />
            {evidence.processingStatus && (
              <StatusIndicator kind="info" label={evidence.processingStatus} />
            )}
          </div>

          {/* Authorized Preview Area — Never embeds PDF via <object>/<iframe> and never guesses URLs */}
          <div className="rounded-[var(--citizen-radius-lg)] bg-[var(--citizen-canvas)] border border-[var(--citizen-border)] p-4">
            {previewUrl && !decodeError && evidence.category === 'photo' ? (
              <div className="flex justify-center">
                <img
                  src={previewUrl}
                  alt={evidence.fileName}
                  onError={() => setDecodeError(true)}
                  className="max-h-[340px] w-auto object-contain rounded-[var(--citizen-radius-sm)]"
                />
              </div>
            ) : previewUrl && !decodeError && evidence.category === 'audio' ? (
              <audio
                controls
                src={previewUrl}
                onError={() => setDecodeError(true)}
                className="w-full"
              />
            ) : previewUrl && !decodeError && evidence.category === 'video' ? (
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
                    ? copy.previewDecodeError
                    : evidence.category === 'pdf'
                    ? copy.pdfMetadataOnlyNote
                    : copy.previewUnavailableNote}
                </p>
              </div>
            )}
          </div>

          <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs p-3.5 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface)] border border-[var(--citizen-border)] devanagari-safe">
            <div>
              <dt className="text-[var(--citizen-text-muted)]">{copy.evidenceIdLabel}</dt>
              <dd className="font-mono text-[var(--citizen-navy)] font-semibold break-all mt-0.5">
                {evidence.evidenceId}
              </dd>
            </div>
            <div>
              <dt className="text-[var(--citizen-text-muted)]">{copy.mimeTypeLabel}</dt>
              <dd className="font-mono text-[var(--citizen-navy)] mt-0.5">
                {evidence.mimeType}
                {evidence.sizeLabel ? ` · ${evidence.sizeLabel}` : ''}
              </dd>
            </div>
            <div>
              <dt className="text-[var(--citizen-text-muted)]">{copy.uploadedAtLabel}</dt>
              <dd className="text-[var(--citizen-navy)] mt-0.5">{evidence.uploadedAt}</dd>
            </div>
            {evidence.sha256 && (
              <div>
                <dt className="text-[var(--citizen-text-muted)]">SHA-256</dt>
                <dd className="font-mono text-[11px] text-[var(--citizen-navy)] break-all mt-0.5">
                  {evidence.sha256}
                </dd>
              </div>
            )}
          </dl>

          {evidence.citizenDescription && (
            <div className="space-y-1 text-xs devanagari-safe">
              <span className="text-[var(--citizen-text-muted)] block">
                {copy.citizenNoteLabel}
              </span>
              <p className="text-sm text-[var(--citizen-text-primary)] whitespace-pre-wrap">
                {evidence.citizenDescription}
              </p>
            </div>
          )}

          <InlineNotice variant="info" className="devanagari-safe">
            <span className="inline-flex items-start gap-2">
              <Lock className="w-3.5 h-3.5 shrink-0 mt-0.5" aria-hidden="true" />
              <span>{copy.readOnlyIntegrityNote}</span>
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
                <span>{copy.openAuthorizedFileBtn}</span>
              </a>
            </div>
          )}
        </div>
      )}
    </FloatingSurface>
  );
};
