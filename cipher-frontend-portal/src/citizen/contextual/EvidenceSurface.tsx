import React, { useEffect, useRef, useState } from 'react';
import {
  Check,
  ChevronRight,
  File,
  FileAudio,
  FileText,
  Image as ImageIcon,
  Link2,
  Pencil,
  Replace,
  Trash2,
  UploadCloud,
  Video,
  X,
} from 'lucide-react';
import { EvidenceCategory, LanguageCode } from '../../types/cipher';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { Button } from '../components/ui/Button';
import { Checkbox } from '../components/ui/FormFields';
import { StatusIndicator } from '../components/ui/StatusIndicator';
import { InlineNotice } from '../components/ui/Surface';
import { LocalAttachmentId } from '../domain/types';
import { EvidencePreviewPane } from '../evidence/EvidencePreviewPane';
import { getStatementNumbersForAttachment } from '../evidence/evidenceSelectors';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { useCitizenDraft } from '../state/CitizenDraftContext';
import { useCitizenServices } from '../state/CitizenServicesContext';
import { EvidenceAcceptHint, useContextualSurface } from './ContextualSurfaceContext';

interface EvidenceSurfaceProps {
  language: LanguageCode;
  acceptHint: EvidenceAcceptHint;
  onClose: () => void;
}

export const EvidenceSurface: React.FC<EvidenceSurfaceProps> = ({
  language,
  acceptHint,
  onClose,
}) => {
  const copy = CITIZEN_COPY[language].surfaces;
  const evCopy = CITIZEN_COPY[language].evidence;
  const { selectedAttachmentId, selectAttachment } = useContextualSurface();
  const { capabilities } = useCitizenServices();
  const {
    citizenStatements,
    attachments,
    isReviewConfirmed,
    addEvidenceFiles,
    replaceEvidenceFile,
    removeEvidenceFile,
    updateAttachmentDescription,
    toggleAttachmentStatementLink,
    setAttachmentGrievanceAssociation,
    readAttachmentTextPreview,
    computeAttachmentSha256,
  } = useCitizenDraft();

  const fileInputRef = useRef<HTMLInputElement>(null);
  const replaceInputRef = useRef<HTMLInputElement>(null);
  const [replaceTargetId, setReplaceTargetId] = useState<LocalAttachmentId | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [removeTargetId, setRemoveTargetId] = useState<LocalAttachmentId | null>(null);
  const [isEditingDesc, setIsEditingDesc] = useState(false);
  const [descBuffer, setDescBuffer] = useState('');
  const [checksumStatus, setChecksumStatus] = useState<{
    id: LocalAttachmentId | null;
    loading: boolean;
    message: string | null;
  }>({ id: null, loading: false, message: null });

  // Resolve currently active item: explicit selection or first attachment when items exist.
  const selectedItem =
    attachments.find((att) => att.localAttachmentId === selectedAttachmentId) ||
    attachments[0] ||
    null;

  useEffect(() => {
    if (selectedItem && selectedAttachmentId !== selectedItem.localAttachmentId) {
      selectAttachment(selectedItem.localAttachmentId);
    } else if (!selectedItem && selectedAttachmentId !== null) {
      selectAttachment(null);
    }
  }, [selectAttachment, selectedAttachmentId, selectedItem]);

  useEffect(() => {
    setIsEditingDesc(false);
    setDescBuffer(selectedItem?.citizenDescription || '');
    setChecksumStatus((prev) =>
      prev.id === selectedItem?.localAttachmentId
        ? prev
        : { id: selectedItem?.localAttachmentId ?? null, loading: false, message: null }
    );
  }, [selectedItem?.citizenDescription, selectedItem?.localAttachmentId]);

  const acceptAttr =
    acceptHint === 'images'
      ? 'image/jpeg,image/png,image/webp,image/gif'
      : 'image/jpeg,image/png,image/webp,image/gif,video/*,audio/*,.pdf,.doc,.docx,.txt';

  const getCategoryIcon = (category: EvidenceCategory, sizeClass = 'w-4 h-4') => {
    switch (category) {
      case 'photo':
        return <ImageIcon className={`${sizeClass} text-[var(--citizen-navy)]`} aria-hidden="true" />;
      case 'video':
        return <Video className={`${sizeClass} text-[var(--citizen-navy)]`} aria-hidden="true" />;
      case 'audio':
        return <FileAudio className={`${sizeClass} text-[var(--citizen-brass-text)]`} aria-hidden="true" />;
      case 'pdf':
        return <FileText className={`${sizeClass} text-[var(--citizen-navy)]`} aria-hidden="true" />;
      default:
        return <File className={`${sizeClass} text-[var(--citizen-text-muted)]`} aria-hidden="true" />;
    }
  };

  const formatLocaleTimestamp = (value: string | number | undefined) => {
    if (!value) return '—';
    const d = new Date(value);
    if (Number.isNaN(d.getTime())) return '—';
    const locale = language === 'hi' ? 'hi-IN' : language === 'mr' ? 'mr-IN' : 'en-IN';
    try {
      return d.toLocaleString(locale, {
        dateStyle: 'medium',
        timeStyle: 'short',
      });
    } catch {
      return d.toISOString();
    }
  };

  const handleFilesSelected = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const err = addEvidenceFiles(files);
    setValidationError(err);
  };

  const handleRequestRemove = (id: LocalAttachmentId) => {
    const item = attachments.find((a) => a.localAttachmentId === id);
    if (!item) return;
    const requiresConfirm =
      item.linkedStatementIds.length > 0 ||
      Boolean(item.linkedStatementId) ||
      item.associatedWithGrievance ||
      isReviewConfirmed;
    if (requiresConfirm) {
      setRemoveTargetId(id);
      return;
    }
    removeEvidenceFile(id);
  };

  const handleComputeSha256 = async () => {
    if (!selectedItem || checksumStatus.loading) return;
    const targetId = selectedItem.localAttachmentId;
    setChecksumStatus({ id: targetId, loading: true, message: null });
    const res = await computeAttachmentSha256(targetId);
    if (res.ok) {
      setChecksumStatus({ id: targetId, loading: false, message: null });
    } else {
      const msg =
        res.reason === 'too_large'
          ? evCopy.checksumTooLarge
          : res.reason === 'unsupported'
          ? evCopy.checksumUnsupported
          : evCopy.previewUnavailable;
      setChecksumStatus({ id: targetId, loading: false, message: msg });
    }
  };

  return (
    <div className="space-y-4">
      <div className="space-y-1">
        <span className="citizen-eyebrow block devanagari-safe">{copy.evidenceEyebrow}</span>
        <p className="text-xs text-[var(--citizen-text-secondary)] devanagari-safe">
          {copy.evidenceSubtitle}
        </p>
      </div>

      <input
        ref={replaceInputRef}
        type="file"
        aria-label={evCopy.replaceFileAria}
        accept="image/jpeg,image/png,image/webp,image/gif,video/*,audio/*,.pdf,.doc,.docx,.txt"
        className="sr-only"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f && replaceTargetId) {
            const err = replaceEvidenceFile(replaceTargetId, f, false);
            setValidationError(err);
          }
          setReplaceTargetId(null);
          e.target.value = '';
        }}
      />

      {!capabilities.evidenceUpload.available && (
        <InlineNotice variant="unavailable" role="status">
          <span className="devanagari-safe">{copy.evidenceUnavailableNote}</span>
        </InlineNotice>
      )}

      {validationError && (
        <InlineNotice
          variant="error"
          role="alert"
          action={
            <button
              type="button"
              onClick={() => setValidationError(null)}
              className="font-semibold underline text-xs devanagari-safe"
            >
              {evCopy.dismiss}
            </button>
          }
        >
          {validationError}
        </InlineNotice>
      )}

      {/* Upload Dropzone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setIsDragging(false);
          handleFilesSelected(e.dataTransfer.files);
        }}
        className={`rounded-[var(--citizen-radius-lg)] border-2 border-dashed p-4 text-center transition-colors bg-[var(--citizen-canvas)] ${
          isDragging
            ? 'border-[var(--citizen-brass)] bg-[var(--citizen-brass-subtle)]/50'
            : 'border-[var(--citizen-border-strong)] hover:border-[var(--citizen-navy)]'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          multiple
          aria-label={evCopy.selectFilesAria}
          accept={acceptAttr}
          onChange={(e) => {
            handleFilesSelected(e.target.files);
            e.target.value = '';
          }}
          className="sr-only"
          id="cipher-evidence-file-input"
        />

        <div className="flex flex-col items-center gap-1.5">
          <UploadCloud className="w-5 h-5 text-[var(--citizen-brass-text)]" aria-hidden="true" />
          <p className="text-xs sm:text-sm font-medium text-[var(--citizen-navy)] devanagari-safe">
            {acceptHint === 'images' ? evCopy.selectImagesPrompt : evCopy.selectAllFilesPrompt}
          </p>
          <p className="text-[11px] text-[var(--citizen-text-muted)] devanagari-safe">
            {evCopy.limitAndRejectedHint}
          </p>
          <Button
            variant="primary"
            size="sm"
            onClick={() => fileInputRef.current?.click()}
            className="mt-1 min-h-[40px]"
          >
            <span className="devanagari-safe">{evCopy.chooseFiles}</span>
          </Button>
        </div>
      </div>

      {attachments.length === 0 ? (
        <div className="p-5 rounded-[var(--citizen-radius-md)] border border-[var(--citizen-border)] bg-[var(--citizen-canvas)] text-center space-y-1">
          <h3 className="font-heading text-sm font-bold text-[var(--citizen-navy)] devanagari-safe">
            {evCopy.emptyTitle}
          </h3>
          <p className="text-xs text-[var(--citizen-text-secondary)] devanagari-safe">
            {evCopy.emptyBody}
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {/* Collection Strip when >= 1 file exists */}
          {attachments.length > 1 && (
            <div className="space-y-2">
              <h3 className="text-xs font-semibold text-[var(--citizen-navy)] devanagari-safe">
                {evCopy.locallySelectedHeading} ({attachments.length})
              </h3>
              <div className="flex flex-wrap gap-2">
                {attachments.map((item) => {
                  const active = item.localAttachmentId === selectedItem?.localAttachmentId;
                  return (
                    <button
                      key={item.localAttachmentId}
                      type="button"
                      onClick={() => selectAttachment(item.localAttachmentId)}
                      aria-label={`${evCopy.inspectAriaPrefix} ${item.fileName}`}
                      aria-pressed={active}
                      className={`inline-flex items-center gap-2 px-2.5 py-1.5 min-h-[40px] max-w-[240px] rounded-[var(--citizen-radius-md)] border text-left text-xs transition-colors ${
                        active
                          ? 'bg-[var(--citizen-brass-subtle)] border-[var(--citizen-brass)] text-[var(--citizen-navy)] font-semibold'
                          : 'bg-[var(--citizen-surface-pure)] border-[var(--citizen-border)] text-[var(--citizen-text-primary)] hover:border-[var(--citizen-navy)]'
                      }`}
                    >
                      {getCategoryIcon(item.category, 'w-3.5 h-3.5 shrink-0')}
                      <span className="truncate">{item.fileName}</span>
                      <span className="font-mono text-[10px] text-[var(--citizen-text-muted)] shrink-0">
                        {item.sizeLabel}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {/* Selected Evidence Examination Desk */}
          {selectedItem && (
            <div className="border-t border-[var(--citizen-brass-hairline)]/70 pt-4 space-y-4">
              <EvidencePreviewPane
                attachment={selectedItem}
                labels={{
                  zoomInAria: evCopy.zoomInAria,
                  zoomOutAria: evCopy.zoomOutAria,
                  zoomResetAria: evCopy.zoomResetAria,
                  fitViewLabel: evCopy.fitViewLabel,
                  previewUnavailable: evCopy.previewUnavailable,
                  previewDecodeError: evCopy.previewDecodeError,
                  textPreviewTruncated: evCopy.textPreviewTruncated,
                  loadingTextPreview: evCopy.loadingTextPreview,
                }}
                readTextPreview={readAttachmentTextPreview}
              />

              {/* Metadata */}
              <div className="space-y-2 pb-3 border-b border-[var(--citizen-border)]">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <h3 className="font-heading text-sm font-bold text-[var(--citizen-navy)] break-all">
                    {selectedItem.fileName}
                  </h3>
                  <StatusIndicator
                    kind={
                      getStatementNumbersForAttachment(selectedItem, citizenStatements).length > 0 ||
                      selectedItem.associatedWithGrievance
                        ? 'citizen_provided'
                        : 'local_only'
                    }
                    label={
                      getStatementNumbersForAttachment(selectedItem, citizenStatements).length > 0 ||
                      selectedItem.associatedWithGrievance
                        ? evCopy.linkedToStatementBadge
                        : evCopy.localOnlyBadge
                    }
                  />
                </div>

                <dl className="grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-1 text-[11.5px] text-[var(--citizen-text-secondary)] devanagari-safe">
                  <div>
                    <dt className="inline font-medium text-[var(--citizen-navy)]">
                      {evCopy.metadataSizeLabel}:{' '}
                    </dt>
                    <dd className="inline font-mono">{selectedItem.sizeLabel}</dd>
                  </div>
                  <div>
                    <dt className="inline font-medium text-[var(--citizen-navy)]">
                      {evCopy.metadataTypeLabel}:{' '}
                    </dt>
                    <dd className="inline font-mono">{selectedItem.mimeType}</dd>
                  </div>
                  <div>
                    <dt className="inline font-medium text-[var(--citizen-navy)]">
                      {evCopy.metadataDateAdded}:{' '}
                    </dt>
                    <dd className="inline">{formatLocaleTimestamp(selectedItem.selectedAt)}</dd>
                  </div>
                  <div>
                    <dt className="inline font-medium text-[var(--citizen-navy)]">
                      {evCopy.metadataLastModified}:{' '}
                    </dt>
                    <dd className="inline">
                      {formatLocaleTimestamp(selectedItem.fileLastModified)}
                    </dd>
                  </div>
                </dl>

                <p className="text-[11px] text-[var(--citizen-text-muted)] devanagari-safe">
                  {evCopy.localOnlyStatus}
                </p>

                {/* Optional On-Demand Local SHA-256 Fingerprint */}
                <div className="pt-1 space-y-1">
                  {selectedItem.sha256 ? (
                    <div className="p-2.5 rounded-[var(--citizen-radius-sm)] bg-[var(--citizen-canvas)] border border-[var(--citizen-border)] space-y-1">
                      <span className="block text-[11px] font-semibold text-[var(--citizen-navy)] devanagari-safe">
                        {evCopy.checksumLabel}
                      </span>
                      <code className="block font-mono text-[10.5px] text-[var(--citizen-text-secondary)] break-all">
                        {selectedItem.sha256}
                      </code>
                      <p className="text-[10.5px] text-[var(--citizen-text-muted)] devanagari-safe">
                        {evCopy.checksumNote}
                      </p>
                    </div>
                  ) : (
                    <div className="flex flex-wrap items-center gap-2">
                      <Button
                        variant="tertiary"
                        size="sm"
                        disabled={checksumStatus.loading}
                        onClick={() => void handleComputeSha256()}
                      >
                        <span className="devanagari-safe">
                          {checksumStatus.loading
                            ? evCopy.checksumComputing
                            : evCopy.checksumComputeBtn}
                        </span>
                      </Button>
                      {checksumStatus.message && (
                        <span className="text-[11px] text-[var(--citizen-warning-text)] devanagari-safe">
                          {checksumStatus.message}
                        </span>
                      )}
                    </div>
                  )}
                </div>
              </div>

              {/* Citizen-Controlled Buffered Description */}
              <div className="space-y-2 pb-3 border-b border-[var(--citizen-border)]">
                <div className="flex items-center justify-between gap-2">
                  <label
                    htmlFor={`surface-desc-${selectedItem.localAttachmentId}`}
                    className="text-xs font-semibold text-[var(--citizen-navy)] devanagari-safe"
                  >
                    {evCopy.descLabel}
                  </label>
                  {!isEditingDesc && (
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => {
                        setDescBuffer(selectedItem.citizenDescription);
                        setIsEditingDesc(true);
                      }}
                    >
                      <Pencil className="w-3.5 h-3.5" aria-hidden="true" />
                      <span className="devanagari-safe">{evCopy.descEditBtn}</span>
                    </Button>
                  )}
                </div>

                {isEditingDesc ? (
                  <div className="space-y-2">
                    <textarea
                      id={`surface-desc-${selectedItem.localAttachmentId}`}
                      rows={2}
                      value={descBuffer}
                      onChange={(e) => setDescBuffer(e.target.value)}
                      placeholder={evCopy.fileDescPlaceholder}
                      className="w-full p-2.5 rounded-[var(--citizen-radius-sm)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border-interactive)] focus:border-[var(--citizen-navy)] focus:outline-none text-base sm:text-xs text-[var(--citizen-text-primary)] devanagari-safe"
                    />
                    <div className="flex justify-end gap-2">
                      <Button
                        variant="tertiary"
                        size="sm"
                        onClick={() => {
                          setIsEditingDesc(false);
                          setDescBuffer(selectedItem.citizenDescription);
                        }}
                      >
                        <X className="w-3.5 h-3.5" aria-hidden="true" />
                        <span className="devanagari-safe">{evCopy.descCancelBtn}</span>
                      </Button>
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() => {
                          updateAttachmentDescription(selectedItem.localAttachmentId, descBuffer);
                          setIsEditingDesc(false);
                        }}
                      >
                        <Check className="w-3.5 h-3.5" aria-hidden="true" />
                        <span className="devanagari-safe">{evCopy.descSaveBtn}</span>
                      </Button>
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-[var(--citizen-text-secondary)] whitespace-pre-wrap break-words devanagari-safe">
                    {selectedItem.citizenDescription.trim() || evCopy.descEmpty}
                  </p>
                )}
              </div>

              {/* Statement & Grievance Association Controls */}
              <div className="space-y-2.5 pb-3 border-b border-[var(--citizen-border)]">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--citizen-navy)] devanagari-safe">
                  <Link2 className="w-3.5 h-3.5 text-[var(--citizen-brass-text)]" aria-hidden="true" />
                  <span>{evCopy.assocHeading}</span>
                </span>

                <Checkbox
                  id={`assoc-grievance-${selectedItem.localAttachmentId}`}
                  checked={selectedItem.associatedWithGrievance}
                  onChange={(e) =>
                    setAttachmentGrievanceAssociation(
                      selectedItem.localAttachmentId,
                      e.target.checked
                    )
                  }
                  label={
                    <span className="text-xs text-[var(--citizen-navy)] devanagari-safe">
                      {evCopy.assocGrievanceLabel}
                    </span>
                  }
                />

                {citizenStatements.length === 0 ? (
                  <p className="text-[11px] text-[var(--citizen-text-muted)] italic devanagari-safe">
                    {evCopy.assocStatementsEmpty}
                  </p>
                ) : (
                  <div className="max-h-36 overflow-y-auto space-y-1.5 pr-1">
                    {citizenStatements.map((stmt, idx) => {
                      const linked = selectedItem.linkedStatementIds.includes(stmt.id);
                      const excerpt =
                        stmt.text.length > 96
                          ? `${stmt.text.slice(0, 96).trimEnd()}…`
                          : stmt.text;
                      return (
                        <label
                          key={stmt.id}
                          className={`flex items-start gap-2.5 p-2 rounded-[var(--citizen-radius-sm)] border text-xs cursor-pointer transition-colors ${
                            linked
                              ? 'bg-[var(--citizen-brass-subtle)]/60 border-[var(--citizen-brass)]'
                              : 'bg-[var(--citizen-canvas)] border-[var(--citizen-border)]'
                          }`}
                        >
                          <input
                            type="checkbox"
                            checked={linked}
                            onChange={() =>
                              toggleAttachmentStatementLink(selectedItem.localAttachmentId, stmt.id)
                            }
                            className="mt-0.5 accent-[var(--citizen-navy)] shrink-0"
                          />
                          <div className="min-w-0">
                            <span className="font-mono text-[10.5px] text-[var(--citizen-text-muted)] block">
                              {evCopy.assocStatementPrefix} #{idx + 1} · {stmt.timestamp}
                            </span>
                            <span className="text-[var(--citizen-navy)] break-words devanagari-safe">
                              {excerpt}
                            </span>
                          </div>
                        </label>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Collapsible Local Replacement History */}
              {selectedItem.replacementHistory && selectedItem.replacementHistory.length > 0 && (
                <details className="rounded-[var(--citizen-radius-sm)] border border-[var(--citizen-border)] bg-[var(--citizen-canvas)] px-3 py-2 text-xs">
                  <summary className="cursor-pointer font-semibold text-[var(--citizen-navy)] flex items-center gap-1.5 devanagari-safe">
                    <ChevronRight className="w-3.5 h-3.5 text-[var(--citizen-brass-text)]" aria-hidden="true" />
                    <span>
                      {evCopy.replacementHistoryHeading} ({selectedItem.replacementHistory.length})
                    </span>
                  </summary>
                  <div className="mt-2 space-y-1.5 pl-5 text-[11px] text-[var(--citizen-text-secondary)]">
                    <p className="text-[var(--citizen-text-muted)] devanagari-safe">
                      {evCopy.replacementHistoryNote}
                    </p>
                    {selectedItem.replacementHistory.map((rec) => (
                      <div key={rec.previousAttachmentId} className="font-mono">
                        {evCopy.replacedFromPrefix}: {rec.previousFileName} ({rec.previousSizeLabel}) ·{' '}
                        {formatLocaleTimestamp(rec.replacedAt)}
                      </div>
                    ))}
                  </div>
                </details>
              )}

              {/* Studio Action Footer */}
              <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => {
                      setReplaceTargetId(selectedItem.localAttachmentId);
                      replaceInputRef.current?.click();
                    }}
                  >
                    <Replace className="w-3.5 h-3.5" aria-hidden="true" />
                    <span className="devanagari-safe">{evCopy.replaceFileTitle}</span>
                  </Button>
                  <Button
                    variant="destructive"
                    size="sm"
                    onClick={() => handleRequestRemove(selectedItem.localAttachmentId)}
                  >
                    <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                    <span className="devanagari-safe">{evCopy.removeFileTitle}</span>
                  </Button>
                </div>

                <Button variant="primary" size="sm" onClick={onClose}>
                  <span className="devanagari-safe">{copy.doneStaging}</span>
                </Button>
              </div>
            </div>
          )}
        </div>
      )}

      {attachments.length === 0 && (
        <div className="flex justify-end pt-1">
          <Button variant="secondary" size="md" onClick={onClose}>
            <span className="devanagari-safe">{copy.doneStaging}</span>
          </Button>
        </div>
      )}

      <ConfirmDialog
        open={removeTargetId !== null}
        title={evCopy.removeConfirmTitle}
        description={evCopy.removeConfirmBody}
        confirmLabel={evCopy.removeConfirmBtn}
        cancelLabel={evCopy.removeCancelBtn}
        tone="danger"
        onCancel={() => setRemoveTargetId(null)}
        onConfirm={() => {
          if (removeTargetId) {
            removeEvidenceFile(removeTargetId);
          }
          setRemoveTargetId(null);
        }}
      />
    </div>
  );
};
