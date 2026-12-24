import React, { useState } from 'react';
import {
  ArrowUpRight,
  Check,
  Download,
  File,
  FileAudio,
  FileText,
  Image as ImageIcon,
  Lock,
  Pencil,
  ShieldCheck,
  Video,
  X,
} from 'lucide-react';
import { EvidenceCategory, LanguageCode } from '../../types/cipher';
import { Button } from '../components/ui/Button';
import { IconButton } from '../components/ui/IconButton';
import { StatusIndicator } from '../components/ui/StatusIndicator';
import { InlineNotice } from '../components/ui/Surface';
import { useCitizenReducedMotion } from '../components/motion/motionTokens';
import { useContextualSurface } from '../contextual/ContextualSurfaceContext';
import { LivingDocumentSectionId } from '../domain/types';
import { buildUnregisteredDraftExportText } from '../domain/validation';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { useCitizenDraft } from '../state/CitizenDraftContext';
import { useLivingDocument } from './LivingDocumentContext';

interface LivingDocumentPanelProps {
  language: LanguageCode;
  mode: 'docked' | 'overlay';
}

export const LivingDocumentPanel: React.FC<LivingDocumentPanelProps> = ({
  language,
  mode,
}) => {
  const copy = CITIZEN_COPY[language].document;
  const reviewCopy = CITIZEN_COPY[language].review;
  const evCopy = CITIZEN_COPY[language].evidence;
  const reduce = useCitizenReducedMotion();
  const { openSurface } = useContextualSurface();
  const {
    draft,
    messages,
    attachments,
    appendStatementToDescription,
  } = useCitizenDraft();
  const {
    projection,
    activeSectionHighlight,
    isEditingNarrative,
    narrativeEditBuffer,
    narrativeConflictDetected,
    closeDocument,
    navigateToStatement,
    startNarrativeEdit,
    updateNarrativeEditBuffer,
    saveNarrativeEdit,
    cancelNarrativeEdit,
    resolveNarrativeConflictKeepMine,
    resolveNarrativeConflictLoadLatest,
  } = useLivingDocument();

  const [expandedStatementIds, setExpandedStatementIds] = useState<Set<string>>(() => new Set());
  const [exportedDraft, setExportedDraft] = useState(false);

  const toggleExpandStatement = (id: string) => {
    setExpandedStatementIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleExportLocalDraft = () => {
    const content = buildUnregisteredDraftExportText(draft, attachments, messages);
    const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${draft.localDraftId}-Unregistered-Draft.txt`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
    setExportedDraft(true);
  };

  const statusMeta = (() => {
    switch (projection.status) {
      case 'reviewed_locally':
        return { kind: 'citizen_confirmed' as const, label: copy.statusReviewedLocally };
      case 'changes_require_review':
        return { kind: 'review_needed' as const, label: copy.statusChangesRequireReview };
      default:
        return { kind: 'local_only' as const, label: copy.statusLocalDraft };
    }
  })();

  const sectionHighlightClass = (id: LivingDocumentSectionId) => {
    const highlighted = activeSectionHighlight === id;
    const transition = reduce ? '' : 'transition-colors duration-500';
    return highlighted
      ? `${transition} pl-3 -ml-3 border-l-2 border-[var(--citizen-brass)] bg-[var(--citizen-brass-subtle)]/35 rounded-r-[var(--citizen-radius-sm)]`
      : `${transition} pl-0 border-l-2 border-transparent`;
  };

  const getCategoryIcon = (category: EvidenceCategory) => {
    switch (category) {
      case 'photo':
        return <ImageIcon className="w-4 h-4 text-[var(--citizen-navy)]" aria-hidden="true" />;
      case 'video':
        return <Video className="w-4 h-4 text-[var(--citizen-navy)]" aria-hidden="true" />;
      case 'audio':
        return <FileAudio className="w-4 h-4 text-[var(--citizen-brass-text)]" aria-hidden="true" />;
      case 'pdf':
        return <FileText className="w-4 h-4 text-[var(--citizen-navy)]" aria-hidden="true" />;
      default:
        return <File className="w-4 h-4 text-[var(--citizen-text-muted)]" aria-hidden="true" />;
    }
  };

  return (
    <div className="flex-1 min-h-0 flex flex-col bg-[var(--citizen-surface)]">
      {/* Document Header (shown inside overlay only as sub-meta since FloatingSurface provides modal title bar) */}
      {mode === 'docked' && (
        <div className="px-6 pt-5 pb-4 border-b border-[var(--citizen-border)] shrink-0">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0 space-y-1">
              <span className="citizen-eyebrow block text-[10.5px] devanagari-safe">
                {copy.eyebrow}
              </span>
              <h2 className="font-heading text-[24px] leading-tight font-bold text-[var(--citizen-navy)] devanagari-safe">
                {copy.title}
              </h2>
            </div>
            <IconButton
              variant="subtle"
              aria-label={copy.closePanelAria}
              onClick={closeDocument}
            >
              <X className="w-4 h-4" aria-hidden="true" />
            </IconButton>
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <StatusIndicator kind={statusMeta.kind} label={statusMeta.label} />
            <span className="text-[11.5px] text-[var(--citizen-text-muted)] devanagari-safe">
              {copy.notSubmittedNote}
            </span>
          </div>
        </div>
      )}

      {mode === 'overlay' && (
        <div className="pb-4 mb-4 border-b border-[var(--citizen-border)] flex flex-wrap items-center justify-between gap-2 shrink-0">
          <div className="flex flex-wrap items-center gap-2">
            <StatusIndicator kind={statusMeta.kind} label={statusMeta.label} />
            <span className="text-xs text-[var(--citizen-text-muted)] devanagari-safe">
              {copy.notSubmittedNote}
            </span>
          </div>
        </div>
      )}

      {/* Independently scrollable editorial body */}
      <div
        className={`flex-1 min-h-0 overflow-y-auto space-y-7 ${
          mode === 'docked' ? 'px-6 py-5' : 'py-1'
        }`}
      >
        {/* 01 — Grievance Narrative */}
        <section
          data-document-section="narrative"
          aria-labelledby="doc-sec-narrative-title"
          className={`pb-6 border-b border-[var(--citizen-brass-hairline)]/65 space-y-3 ${sectionHighlightClass(
            'narrative'
          )}`}
        >
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0">
              <span className="citizen-eyebrow block text-[10px] devanagari-safe">
                {copy.sec1Eyebrow}
              </span>
              <h3
                id="doc-sec-narrative-title"
                className="font-heading text-[16px] font-bold text-[var(--citizen-navy)] mt-0.5 devanagari-safe"
              >
                {copy.sec1Title}
              </h3>
            </div>
            {!isEditingNarrative && (
              <Button variant="secondary" size="sm" onClick={startNarrativeEdit}>
                <Pencil className="w-3.5 h-3.5" aria-hidden="true" />
                <span className="devanagari-safe">{copy.editBtn}</span>
              </Button>
            )}
          </div>

          {isEditingNarrative ? (
            <div className="space-y-2.5">
              {narrativeConflictDetected && (
                <InlineNotice variant="warning" role="alert">
                  <div className="space-y-2">
                    <p className="text-xs devanagari-safe">{copy.conflictNotice}</p>
                    <div className="flex flex-wrap gap-2">
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={resolveNarrativeConflictKeepMine}
                      >
                        <span className="devanagari-safe">{copy.conflictKeepMine}</span>
                      </Button>
                      <Button
                        variant="tertiary"
                        size="sm"
                        onClick={resolveNarrativeConflictLoadLatest}
                      >
                        <span className="devanagari-safe">{copy.conflictLoadLatest}</span>
                      </Button>
                    </div>
                  </div>
                </InlineNotice>
              )}

              <label htmlFor="living-doc-narrative-editor" className="sr-only">
                {copy.narrativeInputLabel}
              </label>
              <textarea
                id="living-doc-narrative-editor"
                rows={4}
                value={narrativeEditBuffer}
                onChange={(e) => updateNarrativeEditBuffer(e.target.value)}
                className="w-full p-3 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border-interactive)] focus:border-[var(--citizen-navy)] focus:outline-none text-base sm:text-sm leading-relaxed text-[var(--citizen-text-primary)] devanagari-safe"
              />
              <div className="flex justify-end gap-2">
                <Button variant="tertiary" size="sm" onClick={cancelNarrativeEdit}>
                  <X className="w-3.5 h-3.5" aria-hidden="true" />
                  <span className="devanagari-safe">{copy.cancelBtn}</span>
                </Button>
                <Button variant="primary" size="sm" onClick={saveNarrativeEdit}>
                  <Check className="w-3.5 h-3.5" aria-hidden="true" />
                  <span className="devanagari-safe">{copy.saveBtn}</span>
                </Button>
              </div>
            </div>
          ) : projection.narrativeText.trim() ? (
            <div className="space-y-2">
              <p className="text-[15px] leading-[1.72] text-[var(--citizen-navy)] whitespace-pre-wrap break-words devanagari-safe">
                {projection.narrativeText}
              </p>
              <p className="text-[11.5px] text-[var(--citizen-text-muted)] devanagari-safe">
                {projection.narrativeProvenance === 'citizen_confirmed'
                  ? copy.narrativeProvenanceEdited
                  : copy.narrativeProvenanceFromStatements}
              </p>
            </div>
          ) : (
            <p className="text-xs text-[var(--citizen-text-muted)] italic devanagari-safe">
              {copy.narrativeEmpty}
            </p>
          )}
        </section>

        {/* 02 — Original Statements */}
        <section
          data-document-section="statements"
          aria-labelledby="doc-sec-statements-title"
          className={`pb-6 border-b border-[var(--citizen-brass-hairline)]/65 space-y-3 ${sectionHighlightClass(
            'statements'
          )}`}
        >
          <div>
            <span className="citizen-eyebrow block text-[10px] devanagari-safe">
              {copy.sec2Eyebrow}
            </span>
            <h3
              id="doc-sec-statements-title"
              className="font-heading text-[15px] font-bold text-[var(--citizen-navy)] mt-0.5 devanagari-safe"
            >
              {copy.sec2Title} ({projection.statements.length})
            </h3>
          </div>

          {projection.statements.length === 0 ? (
            <p className="text-xs text-[var(--citizen-text-muted)] italic devanagari-safe">
              {copy.statementsEmpty}
            </p>
          ) : (
            <ol className="divide-y divide-[var(--citizen-border)] border-y border-[var(--citizen-border)]">
              {projection.statements.map((stmt) => {
                const isLong = stmt.text.length > 260;
                const isExpanded = expandedStatementIds.has(stmt.id);
                const visibleText =
                  isLong && !isExpanded ? `${stmt.text.slice(0, 260).trimEnd()}…` : stmt.text;

                return (
                  <li key={stmt.id} className="py-3.5 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-[var(--citizen-text-muted)]">
                      <span className="font-mono">
                        #{stmt.orderNumber} · {stmt.timestamp} ·{' '}
                        {stmt.sourceKind === 'voice_transcript'
                          ? copy.modalityVoice
                          : copy.modalityWritten}
                      </span>
                      <StatusIndicator
                        kind={stmt.isIncorporated ? 'citizen_confirmed' : 'review_needed'}
                        label={
                          stmt.isIncorporated ? copy.incorporatedBadge : copy.unreviewedBadge
                        }
                      />
                    </div>

                    <p className="text-sm leading-relaxed text-[var(--citizen-navy)] whitespace-pre-wrap break-words devanagari-safe">
                      {visibleText}
                    </p>

                    {isLong && (
                      <button
                        type="button"
                        onClick={() => toggleExpandStatement(stmt.id)}
                        className="text-xs font-semibold text-[var(--citizen-brass-text)] underline devanagari-safe"
                      >
                        {isExpanded ? copy.showLess : copy.showMore}
                      </button>
                    )}

                    {stmt.linkedAttachments.length > 0 && (
                      <p className="text-[11px] text-[var(--citizen-text-muted)] font-mono">
                        {stmt.linkedAttachments.map((a) => `${a.fileName} (${a.sizeLabel})`).join(' · ')}
                      </p>
                    )}

                    {stmt.removedAttachmentNames.length > 0 && (
                      <p className="text-[11px] text-[var(--citizen-text-muted)] italic devanagari-safe">
                        {copy.removedFilesPrefix} {stmt.removedAttachmentNames.join(', ')}
                      </p>
                    )}

                    <div className="flex flex-wrap items-center gap-3 pt-0.5">
                      <button
                        type="button"
                        onClick={() => navigateToStatement(stmt.id)}
                        className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--citizen-navy)] hover:text-[var(--citizen-brass-text)] transition-colors devanagari-safe"
                      >
                        <span>{copy.viewInConversation}</span>
                        <ArrowUpRight className="w-3.5 h-3.5" aria-hidden="true" />
                      </button>

                      {!stmt.isIncorporated && (
                        <button
                          type="button"
                          onClick={() => appendStatementToDescription(stmt.id)}
                          className="text-xs font-semibold underline text-[var(--citizen-brass-text)] hover:text-[var(--citizen-navy)] transition-colors devanagari-safe"
                        >
                          {copy.appendToNarrative}
                        </button>
                      )}
                    </div>
                  </li>
                );
              })}
            </ol>
          )}
        </section>

        {/* 03 — Supporting Evidence */}
        <section
          data-document-section="evidence"
          aria-labelledby="doc-sec-evidence-title"
          className={`pb-6 border-b border-[var(--citizen-brass-hairline)]/65 space-y-3 ${sectionHighlightClass(
            'evidence'
          )}`}
        >
          <div className="flex items-start justify-between gap-2">
            <div>
              <span className="citizen-eyebrow block text-[10px] devanagari-safe">
                {copy.sec3Eyebrow}
              </span>
              <h3
                id="doc-sec-evidence-title"
                className="font-heading text-[15px] font-bold text-[var(--citizen-navy)] mt-0.5 devanagari-safe"
              >
                {copy.sec3Title} ({projection.attachments.length})
              </h3>
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={(e) => openSurface('evidence', e.currentTarget)}
            >
              <span className="devanagari-safe">{copy.manageEvidenceBtn}</span>
            </Button>
          </div>

          {projection.attachments.length === 0 ? (
            <p className="text-xs text-[var(--citizen-text-muted)] italic devanagari-safe">
              {copy.evidenceEmpty}
            </p>
          ) : (
            <ul className="divide-y divide-[var(--citizen-border)] border-y border-[var(--citizen-border)]">
              {projection.attachments.map((att) => (
                <li
                  key={att.localAttachmentId}
                  data-document-evidence-row={att.localAttachmentId}
                  className="py-3 space-y-2"
                >
                  <div className="flex items-start justify-between gap-2">
                    <button
                      type="button"
                      onClick={(e) =>
                        openSurface('evidence', e.currentTarget, {
                          selectedAttachmentId: att.localAttachmentId,
                        })
                      }
                      aria-label={`${evCopy.inspectAriaPrefix} ${att.fileName}`}
                      className="flex items-center gap-2.5 min-w-0 text-left flex-1 group"
                    >
                      <div className="w-8 h-8 rounded-[var(--citizen-radius-sm)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border)] group-hover:border-[var(--citizen-brass)] flex items-center justify-center shrink-0 transition-colors">
                        {getCategoryIcon(att.category)}
                      </div>
                      <div className="min-w-0">
                        <p className="text-xs font-bold text-[var(--citizen-navy)] group-hover:underline truncate">
                          {att.fileName}
                        </p>
                        <p className="font-mono text-[10.5px] text-[var(--citizen-text-muted)]">
                          {att.mimeType} · {att.sizeLabel}
                        </p>
                      </div>
                    </button>
                    <StatusIndicator kind="local_only" label={copy.localOnlyStatus} />
                  </div>

                  {att.previewUrl && att.category === 'photo' && (
                    <div className="overflow-hidden rounded-[var(--citizen-radius-sm)] border border-[var(--citizen-border)] bg-[var(--citizen-surface-pure)]">
                      <img
                        src={att.previewUrl}
                        alt={att.fileName}
                        className="max-h-36 w-full object-contain"
                      />
                    </div>
                  )}
                  {att.previewUrl && att.category === 'video' && (
                    <div className="overflow-hidden rounded-[var(--citizen-radius-sm)] border border-[var(--citizen-border)] bg-[var(--citizen-navy)]">
                      <video src={att.previewUrl} controls className="max-h-36 w-full" />
                    </div>
                  )}
                  {att.previewUrl && att.category === 'audio' && (
                    <audio src={att.previewUrl} controls className="w-full h-8" />
                  )}

                  {att.citizenDescription.trim() && (
                    <p className="text-xs text-[var(--citizen-text-secondary)] whitespace-pre-wrap break-words devanagari-safe">
                      {att.citizenDescription}
                    </p>
                  )}

                  <p className="text-[11px] text-[var(--citizen-text-muted)] devanagari-safe">
                    {att.linkedStatementNumbers.length > 0
                      ? `${copy.linkedToStatementPrefix} ${att.linkedStatementNumbers
                          .map((n) => `#${n}`)
                          .join(', ')}${
                          att.associatedWithGrievance ? ` · ${evCopy.assocGrievanceLabel}` : ''
                        }`
                      : att.associatedWithGrievance
                      ? evCopy.assocGrievanceLabel
                      : copy.unassignedEvidence}
                  </p>

                  {att.supersededAttachmentNames.length > 0 && (
                    <p className="text-[11px] text-[var(--citizen-text-muted)] italic devanagari-safe">
                      {copy.replacedPreviousPrefix} {att.supersededAttachmentNames.join(', ')}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* 04 — Review Requirements */}
        <section
          data-document-section="review"
          aria-labelledby="doc-sec-review-title"
          className={`space-y-3 ${sectionHighlightClass('review')}`}
        >
          <div>
            <span className="citizen-eyebrow block text-[10px] devanagari-safe">
              {copy.sec4Eyebrow}
            </span>
            <h3
              id="doc-sec-review-title"
              className="font-heading text-[15px] font-bold text-[var(--citizen-navy)] mt-0.5 devanagari-safe"
            >
              {copy.sec4Title}
            </h3>
          </div>

          <ul className="space-y-2 text-xs text-[var(--citizen-text-secondary)] devanagari-safe">
            {projection.isReviewConfirmed && projection.unreviewedStatementCount === 0 && (
              <li className="flex items-start gap-2 text-[var(--citizen-success-text)] font-medium">
                <Check className="w-3.5 h-3.5 shrink-0 mt-0.5" aria-hidden="true" />
                <span>{copy.reqConfirmedLocally}</span>
              </li>
            )}

            {projection.reviewRequirements.map((req) => {
              let label = '';
              switch (req.kind) {
                case 'missing_narrative':
                  label = copy.reqMissingNarrative;
                  break;
                case 'unreviewed_statements':
                  label =
                    req.count === 1
                      ? copy.reqUnreviewedSingular
                      : `${req.count} ${copy.reqUnreviewedPlural}`;
                  break;
                case 'confirmation_invalidated':
                  label = copy.reqConfirmationInvalidated;
                  break;
                case 'confirmation_needed':
                  label = copy.reqConfirmationNeeded;
                  break;
                case 'submission_unavailable':
                  label = copy.reqSubmissionUnavailable;
                  break;
              }
              const isUnavailable = req.kind === 'submission_unavailable';
              return (
                <li
                  key={req.id}
                  className={`flex items-start gap-2 ${
                    isUnavailable
                      ? 'text-[var(--citizen-text-muted)]'
                      : 'text-[var(--citizen-navy)]'
                  }`}
                >
                  <Lock
                    className={`w-3.5 h-3.5 shrink-0 mt-0.5 ${
                      isUnavailable
                        ? 'text-[var(--citizen-text-muted)]'
                        : 'text-[var(--citizen-brass-text)]'
                    }`}
                    aria-hidden="true"
                  />
                  <span>{label}</span>
                </li>
              );
            })}
          </ul>

          {projection.hasContactPreferences && (
            <div className="pt-2 border-t border-[var(--citizen-border)] text-xs text-[var(--citizen-text-secondary)] devanagari-safe">
              <span className="font-semibold text-[var(--citizen-navy)] block mb-1">
                {copy.contactPrefsHeading}
              </span>
              <div className="flex flex-wrap gap-2">
                {projection.contactPreferences.sms && <span>{reviewCopy.smsUpdates}</span>}
                {projection.contactPreferences.whatsapp && (
                  <span>{reviewCopy.whatsappUpdates}</span>
                )}
                {projection.contactPreferences.email && <span>{reviewCopy.emailUpdates}</span>}
              </div>
            </div>
          )}
        </section>
      </div>

      {/* Document Footer Actions */}
      <div
        className={`shrink-0 pt-3 border-t border-[var(--citizen-border)] flex flex-wrap items-center justify-between gap-2 ${
          mode === 'docked'
            ? 'px-6 pb-4 bg-[var(--citizen-surface)]'
            : 'pb-1 mt-3'
        }`}
      >
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="secondary" size="sm" onClick={handleExportLocalDraft}>
            <Download className="w-3.5 h-3.5 text-[var(--citizen-brass-text)]" aria-hidden="true" />
            <span className="devanagari-safe">
              {exportedDraft ? copy.exportedDraftBtn : copy.exportDraftBtn}
            </span>
          </Button>

          {mode === 'overlay' && (
            <Button variant="tertiary" size="sm" onClick={closeDocument}>
              <span className="devanagari-safe">{copy.returnToConversation}</span>
            </Button>
          )}
        </div>

        <Button
          variant="primary"
          size="sm"
          onClick={(e) => openSurface('review', e.currentTarget)}
        >
          <ShieldCheck className="w-3.5 h-3.5" aria-hidden="true" />
          <span className="devanagari-safe">{copy.openReviewBtn}</span>
        </Button>
      </div>
    </div>
  );
};
