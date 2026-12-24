import React, { useRef } from 'react';
import { Loader2, Paperclip, Send, ShieldCheck, Trash2 } from 'lucide-react';
import { LanguageCode } from '../../../../types/cipher';
import { Button } from '../../../components/ui/Button';
import { Checkbox } from '../../../components/ui/FormFields';
import { IconButton } from '../../../components/ui/IconButton';
import { StatusIndicator } from '../../../components/ui/StatusIndicator';
import { InlineNotice } from '../../../components/ui/Surface';
import { FloatingSurface } from '../../../contextual/FloatingSurface';
import { CapabilityAvailabilityMap, LocalAttachmentId } from '../../../domain/types';
import { CITIZEN_COPY } from '../../../i18n/citizenCopy';
import { CitizenServices } from '../../../services/contracts';
import { getResolutionAllowedAction, isResolutionActionPermitted } from '../resolutionSelectors';
import {
  CitizenCaseResolution,
  LocalActionStagedAttachment,
  ResolutionActionAttemptState,
  ResolutionActionSnapshot,
  ResolutionActionType,
  ResolutionAllowedActionKind,
} from '../resolutionTypes';

interface ResolutionActionHostProps {
  language: LanguageCode;
  resolution: CitizenCaseResolution | null;
  capabilities: CapabilityAvailabilityMap;
  services: CitizenServices;
  activeAction: ResolutionActionType | null;
  onClose: () => void;
  textDrafts: Record<ResolutionActionType, string>;
  onChangeText: (action: ResolutionActionType, value: string) => void;
  declarations: Record<ResolutionActionType, boolean>;
  onChangeDeclaration: (action: ResolutionActionType, accepted: boolean) => void;
  stagedAttachments: Record<ResolutionActionType, LocalActionStagedAttachment[]>;
  validationWarnings: string[];
  onClearWarnings: () => void;
  onAddFiles: (action: ResolutionActionType, files: FileList | File[]) => void;
  onRemoveFile: (action: ResolutionActionType, id: LocalAttachmentId) => void;
  snapshots: Partial<Record<ResolutionActionType, ResolutionActionSnapshot>>;
  hasVersionConflict: boolean;
  onConfirmSnapshot: (action: ResolutionActionType) => void;
  attemptState: ResolutionActionAttemptState;
  onSubmit: (action: ResolutionActionType) => void;
  onReconcile: () => void;
}

function mapActionToAllowedKind(action: ResolutionActionType): ResolutionAllowedActionKind {
  switch (action) {
    case 'feedback':
      return 'provide_feedback';
    case 'clarification':
      return 'request_clarification';
    case 'acknowledgement':
      return 'acknowledge_receipt';
    case 'appeal':
      return 'submit_appeal';
    case 'reopening':
      return 'request_reopening';
  }
}

/**
 * Single-active contextual host for authorized resolution follow-up actions
 * (`feedback`, `clarification`, `acknowledgement`, `appeal`, `reopening`).
 * Enforces capability + permission gates, neutral disclosures, confirmation
 * snapshots for formal appeals/reopenings, and memory-only local file staging.
 */
export const ResolutionActionHost: React.FC<ResolutionActionHostProps> = ({
  language,
  resolution,
  capabilities,
  services,
  activeAction,
  onClose,
  textDrafts,
  onChangeText,
  declarations,
  onChangeDeclaration,
  stagedAttachments,
  validationWarnings,
  onClearWarnings,
  onAddFiles,
  onRemoveFile,
  snapshots,
  hasVersionConflict,
  onConfirmSnapshot,
  attemptState,
  onSubmit,
  onReconcile,
}) => {
  const copy = CITIZEN_COPY[language].cases.resolution;
  const closeLabel = CITIZEN_COPY[language].surfaces.closeSurface;
  const fileInputRef = useRef<HTMLInputElement>(null);

  const allowedKind = activeAction ? mapActionToAllowedKind(activeAction) : null;
  const isPermitted = Boolean(
    activeAction &&
      allowedKind &&
      resolution &&
      isResolutionActionPermitted(allowedKind, resolution.allowedActions, capabilities)
  );
  const descriptor =
    allowedKind && resolution
      ? getResolutionAllowedAction(resolution.allowedActions, allowedKind)
      : null;

  const isFormalAction = activeAction === 'appeal' || activeAction === 'reopening';
  const requiresConfirmation =
    isFormalAction || Boolean(descriptor?.requiresConfirmation);
  const snapshot = activeAction ? snapshots[activeAction] ?? null : null;
  const isSubmitting = attemptState.status === 'submitting';
  const isUncertain = attemptState.status === 'uncertain';
  const currentText = activeAction ? textDrafts[activeAction] : '';
  const currentDeclaration = activeAction ? declarations[activeAction] : false;
  const currentFiles = activeAction ? stagedAttachments[activeAction] : [];

  const title = (() => {
    switch (activeAction) {
      case 'feedback':
        return copy.feedbackModalTitle;
      case 'clarification':
        return copy.clarificationModalTitle;
      case 'acknowledgement':
        return copy.acknowledgementModalTitle;
      case 'appeal':
        return copy.appealModalTitle;
      case 'reopening':
        return copy.reopeningModalTitle;
      default:
        return '';
    }
  })();

  const canSubmit =
    isPermitted &&
    !isSubmitting &&
    !isUncertain &&
    (activeAction === 'acknowledgement' || currentText.trim().length > 0) &&
    (!requiresConfirmation || (snapshot !== null && !hasVersionConflict));

  return (
    <FloatingSurface
      open={activeAction !== null}
      title={title}
      closeLabel={closeLabel}
      variant="modal"
      widthClass="max-w-[680px]"
      onClose={onClose}
    >
      {activeAction && resolution && (
        <div className="space-y-5">
          {/* Neutral Administrative Disclosure per Action Semantics */}
          <InlineNotice variant="info" className="devanagari-safe">
            {activeAction === 'feedback'
              ? copy.feedbackDisclosure
              : activeAction === 'clarification'
              ? copy.clarificationDisclosure
              : activeAction === 'acknowledgement'
              ? copy.acknowledgementDisclosure
              : activeAction === 'appeal'
              ? copy.appealDisclosure
              : copy.reopeningDisclosure}
          </InlineNotice>

          {/* Target Decision Context */}
          <div className="p-3.5 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-canvas)] border border-[var(--citizen-border)] text-xs space-y-1 devanagari-safe">
            <span className="text-[var(--citizen-text-muted)] block">
              {copy.targetDecisionLabel}
            </span>
            <p className="font-mono font-semibold text-[var(--citizen-navy)]">
              {resolution.currentDecision.officialDecisionRef || resolution.currentDecision.decisionId} ·{' '}
              {copy.versionPrefix} {resolution.currentDecision.version}
            </p>
            {descriptor?.policyDisclosure && (
              <p className="text-[var(--citizen-text-secondary)] pt-1">
                {descriptor.policyDisclosure}
              </p>
            )}
          </div>

          {!isPermitted ? (
            <InlineNotice variant="unavailable" className="devanagari-safe">
              {copy.actionUnavailableNote}
            </InlineNotice>
          ) : (
            <>
              {hasVersionConflict && (
                <InlineNotice variant="warning" className="devanagari-safe">
                  {copy.decisionConflictNotice}
                </InlineNotice>
              )}

              {attemptState.status === 'uncertain' && (
                <InlineNotice variant="warning" className="space-y-2 devanagari-safe">
                  <p className="font-semibold">{copy.actionUncertainTitle}</p>
                  <p>{attemptState.message || copy.actionUncertainBody}</p>
                  {attemptState.correlationId && (
                    <p className="font-mono text-[11px]">{attemptState.correlationId}</p>
                  )}
                  {services.resolution?.reconcileFollowUpAction && (
                    <Button variant="secondary" size="sm" onClick={onReconcile}>
                      {copy.reconcileActionBtn}
                    </Button>
                  )}
                </InlineNotice>
              )}

              {attemptState.status === 'failed' && (
                <InlineNotice variant="error" className="devanagari-safe">
                  {attemptState.error?.message}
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
                    className="text-xs underline font-medium text-[var(--citizen-navy)] devanagari-safe"
                  >
                    {CITIZEN_COPY[language].cases.communication.dismissWarningBtn}
                  </button>
                </InlineNotice>
              )}

              <div className="space-y-1.5">
                <label
                  htmlFor="resolution-action-text"
                  className="text-xs font-medium text-[var(--citizen-navy)] block devanagari-safe"
                >
                  {activeAction === 'appeal'
                    ? copy.appealTextLabel
                    : activeAction === 'reopening'
                    ? copy.reopeningTextLabel
                    : activeAction === 'clarification'
                    ? copy.clarificationTextLabel
                    : activeAction === 'acknowledgement'
                    ? copy.acknowledgementNoteLabel
                    : copy.feedbackTextLabel}
                </label>
                <textarea
                  id="resolution-action-text"
                  rows={4}
                  value={currentText}
                  disabled={isSubmitting || isUncertain}
                  onChange={(e) => onChangeText(activeAction, e.target.value)}
                  placeholder={copy.actionTextPlaceholder}
                  className="w-full rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border)] px-3.5 py-2.5 text-sm text-[var(--citizen-text-primary)] placeholder:text-[var(--citizen-text-muted)] focus:outline-none focus:border-[var(--citizen-navy)] disabled:opacity-60"
                />
              </div>

              {descriptor?.allowAttachments && (
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-medium text-[var(--citizen-navy)] devanagari-safe">
                      {copy.stagedAttachmentsLabel}
                    </span>
                    <StatusIndicator kind="local_only" label={copy.stagedLocalBadge} />
                  </div>
                  <input
                    ref={fileInputRef}
                    type="file"
                    multiple
                    accept=".jpg,.jpeg,.png,.webp,.gif,.mp4,.mov,.webm,.mp3,.wav,.m4a,.ogg,.pdf,.doc,.docx,.txt"
                    className="sr-only"
                    onChange={(e) => {
                      if (e.target.files) onAddFiles(activeAction, e.target.files);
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
                    <span>{copy.attachSupportingBtn}</span>
                  </Button>

                  {currentFiles.map((att) => (
                    <div
                      key={att.localAttachmentId}
                      className="p-2.5 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border)] flex items-center justify-between gap-2"
                    >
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
                        aria-label={`${CITIZEN_COPY[language].cases.communication.removeStagedAria}: ${att.fileName}`}
                        disabled={isSubmitting || isUncertain}
                        onClick={() => onRemoveFile(activeAction, att.localAttachmentId)}
                      >
                        <Trash2 className="w-4 h-4" aria-hidden="true" />
                      </IconButton>
                    </div>
                  ))}
                </div>
              )}

              {requiresConfirmation && (
                <div className="p-3.5 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface)] border border-[var(--citizen-border)] space-y-3">
                  <Checkbox
                    id="resolution-action-confirm"
                    checked={currentDeclaration}
                    disabled={isSubmitting || isUncertain}
                    onChange={(e) => {
                      const checked = e.target.checked;
                      onChangeDeclaration(activeAction, checked);
                      if (checked) {
                        onConfirmSnapshot(activeAction);
                      }
                    }}
                    label={descriptor?.requiredDeclarationText || copy.defaultConfirmationLabel}
                  />
                  {snapshot && !hasVersionConflict && (
                    <div className="flex items-center gap-1.5 text-[11px] text-[var(--citizen-success-text)] devanagari-safe">
                      <ShieldCheck className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                      <span>
                        {copy.snapshotConfirmedNote} ({snapshot.snapshotId})
                      </span>
                    </div>
                  )}
                </div>
              )}

              <div className="flex flex-wrap items-center justify-end gap-2 pt-2 border-t border-[var(--citizen-border)]">
                <Button variant="secondary" size="md" onClick={onClose} className="devanagari-safe">
                  {copy.closeBtn}
                </Button>
                <Button
                  variant="primary"
                  size="md"
                  disabled={!canSubmit}
                  onClick={() => onSubmit(activeAction)}
                  className="devanagari-safe"
                >
                  {isSubmitting ? (
                    <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                  ) : (
                    <Send className="w-4 h-4 text-[var(--citizen-brass-hairline)]" aria-hidden="true" />
                  )}
                  <span>{isSubmitting ? copy.submittingActionBtn : copy.submitActionBtn}</span>
                </Button>
              </div>
            </>
          )}
        </div>
      )}
    </FloatingSurface>
  );
};
