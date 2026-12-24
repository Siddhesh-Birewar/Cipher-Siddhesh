import React, { useEffect, useState } from 'react';
import {
  ArrowUpRight,
  Check,
  Download,
  FileText,
  Loader2,
  Lock,
  Pencil,
  ShieldCheck,
  Trash2,
  X,
} from 'lucide-react';
import { CipherLogoMark } from '../../components/BrandMark';
import { UI_COPY } from '../../data/translations';
import { LanguageCode } from '../../types/cipher';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { OperationalStatePanel } from '../components/OperationalStatePanel';
import { Button } from '../components/ui/Button';
import { Checkbox } from '../components/ui/FormFields';
import { StatusIndicator } from '../components/ui/StatusIndicator';
import { InlineNotice } from '../components/ui/Surface';
import { useLivingDocument } from '../document/LivingDocumentContext';
import { buildUnregisteredDraftExportText } from '../domain/validation';
import { getStatementNumbersForAttachment } from '../evidence/evidenceSelectors';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { parseCaseReferenceParam } from '../cases/caseValidation';
import { useCitizenAuth } from '../auth/AuthContext';
import { RegistrationReceiptSurface } from '../registration/RegistrationReceiptSurface';
import { evaluateRegistrationEligibility } from '../registration/reviewSnapshot';
import { useCitizenDraft } from '../state/CitizenDraftContext';
import { useCitizenServices } from '../state/CitizenServicesContext';
import { useContextualSurface } from './ContextualSurfaceContext';
import { CybercrimeSchemaPreviewCard } from './CybercrimeSchemaPreviewCard';
import { WomenSafetySchemaPreviewCard } from './WomenSafetySchemaPreviewCard';

interface ReviewSurfaceProps {
  language: LanguageCode;
  onClose: () => void;
  onOpenEvidence: () => void;
  onViewGrievance?: (referenceId: string) => void;
  onAfterDiscard?: () => void;
}

export const ReviewSurface: React.FC<ReviewSurfaceProps> = ({
  language,
  onClose,
  onOpenEvidence,
  onViewGrievance,
  onAfterDiscard,
}) => {
  const uiCopy = UI_COPY[language];
  const copy = CITIZEN_COPY[language].review;
  const evCopy = CITIZEN_COPY[language].evidence;
  const { openSurface } = useContextualSurface();
  const { capabilities, services } = useCitizenServices();
  const { navigateToStatement } = useLivingDocument();
  const { profile, user } = useCitizenAuth();
  const accountFullName = (profile?.full_name || user?.user_metadata?.full_name || '').toString().trim();
  const accountMobile = (profile?.mobile_number || '').toString().trim();
  const accountEmail = (profile?.email || user?.email || '').toString().trim();
  const accountEmailVerified = Boolean(user?.email_confirmed_at);
  const missingAccountIdentity = [
    !accountFullName ? 'Full Name' : null,
    !accountMobile ? 'Mobile Number' : null,
    !accountEmail ? 'Email Address' : null,
  ].filter(Boolean) as string[];
  const {
    draft,
    serverSession,
    messages,
    citizenStatements,
    unreviewedStatements,
    incorporatedMessageIds,
    attachments,
    registrationState,
    isDraftDirty,
    reviewRevision,
    isReviewConfirmed,
    confirmedSnapshot,
    wasConfirmationInvalidated,
    setReviewConfirmed,
    updateDraftField,
    updateContactPreferences,
    markAllStatementsReviewed,
    appendStatementToDescription,
    submitConfirmedDraft,
    reconcileRegistrationAttempt,
    markSealAnimationConsumed,
    discardDraft,
  } = useCitizenDraft();

  const [showValidationHint, setShowValidationHint] = useState(false);
  const [downloadedDraft, setDownloadedDraft] = useState(false);
  const [discardDialogOpen, setDiscardDialogOpen] = useState(false);
  const [editingDescription, setEditingDescription] = useState(false);
  const [descriptionInput, setDescriptionInput] = useState('');
  const [descriptionBaseline, setDescriptionBaseline] = useState('');
  const [descriptionConflict, setDescriptionConflict] = useState(false);

  // Detect concurrent narrative updates while the Review summary editor is open.
  useEffect(() => {
    if (!editingDescription) return;
    if (draft.description.value !== descriptionBaseline) {
      setDescriptionConflict(true);
    }
  }, [draft.description.value, editingDescription, descriptionBaseline]);

  const handleDownloadLocalDraft = () => {
    const reviewStatusLabel = isReviewConfirmed
      ? `${copy.reviewedLocallyStatus} #${reviewRevision})`
      : wasConfirmationInvalidated
      ? copy.statusChangesRequireReview
      : copy.statusLocalDraft;
    const content = buildUnregisteredDraftExportText(
      draft,
      attachments,
      messages,
      reviewStatusLabel
    );
    const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${draft.localDraftId}-Unregistered-Draft.txt`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
    setDownloadedDraft(true);
  };

  if (registrationState.status === 'confirmed') {
    const canViewCase =
      capabilities.grievances.available &&
      parseCaseReferenceParam(registrationState.receipt.officialReferenceId).valid;
    return (
      <RegistrationReceiptSurface
        language={language}
        receipt={registrationState.receipt}
        attemptId={registrationState.attemptId}
        sealConsumed={Boolean(registrationState.sealConsumed)}
        canViewCase={canViewCase}
        onSealSettled={() => markSealAnimationConsumed(registrationState.attemptId)}
        onExportLocalCopy={handleDownloadLocalDraft}
        onStartNewReport={() => {
          discardDraft(language);
          onAfterDiscard?.();
          onClose();
        }}
        onViewGrievance={(refId) => {
          onViewGrievance?.(refId);
          onClose();
        }}
        onClose={onClose}
      />
    );
  }

  const eligibility = evaluateRegistrationEligibility({
    draft,
    reviewRevision,
    isReviewConfirmed,
    confirmedSnapshot,
    registrationAvailable: capabilities.registration.available,
    isTransactionBusy:
      registrationState.status === 'submitting' ||
      registrationState.status === 'reconciling',
    hasUnresolvedUncertainAttempt: registrationState.status === 'uncertain',
    citizenStatementsCount: citizenStatements.length,
    attachmentsCount: attachments.length,
  });

  const handleSubmitAttempt = () => {
    if (!isReviewConfirmed) {
      setShowValidationHint(true);
      return;
    }
    setShowValidationHint(false);
    void submitConfirmedDraft();
  };

  const reviewHeaderStatus = (() => {
    if (isReviewConfirmed && unreviewedStatements.length === 0) {
      return { kind: 'citizen_confirmed' as const, label: copy.statusReviewedLocally };
    }
    if (wasConfirmationInvalidated || unreviewedStatements.length > 0) {
      return { kind: 'review_needed' as const, label: copy.statusChangesRequireReview };
    }
    return { kind: 'local_only' as const, label: copy.statusLocalDraft };
  })();

  const hasNarrative = draft.description.value.trim().length > 0;
  const hasAnySelectedContact =
    draft.contactPreferences.sms ||
    draft.contactPreferences.whatsapp ||
    draft.contactPreferences.email;

  return (
    <div className="max-w-[680px] mx-auto space-y-6">
      {/* Institutional Formal Review Header (Original Emblem — Never Official Seal) */}
      <div className="pb-4 border-b border-[var(--citizen-border)] space-y-2.5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-3 min-w-0">
            <div className="mt-0.5 shrink-0">
              <CipherLogoMark size={26} />
            </div>
            <div className="min-w-0">
              <span className="citizen-eyebrow block text-[10px] devanagari-safe">
                {copy.formalReviewEyebrow}
              </span>
              <h3 className="font-heading text-lg font-bold text-[var(--citizen-navy)] devanagari-safe">
                {copy.formalReviewTitle}
              </h3>
              <p className="text-xs text-[var(--citizen-text-secondary)] mt-0.5 devanagari-safe">
                {copy.formalReviewSubtitle}
              </p>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 pt-1">
          <StatusIndicator kind={reviewHeaderStatus.kind} label={reviewHeaderStatus.label} />
          {!capabilities.registration.available && (
            <StatusIndicator kind="unavailable" label={copy.statusRegistrationUnavailable} />
          )}
        </div>
      </div>

      {/* Transaction Status Feedback */}
      {registrationState.status === 'submitting' && (
        <div
          role="status"
          className="p-4 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-info-bg)] border border-[var(--citizen-info-border)] flex items-start gap-3"
        >
          <Loader2
            className="w-4 h-4 text-[var(--citizen-navy)] shrink-0 mt-0.5 animate-spin motion-reduce:animate-none"
            aria-hidden="true"
          />
          <div className="space-y-0.5 text-xs">
            <p className="font-semibold text-[var(--citizen-navy)] devanagari-safe">
              {copy.submittingTitle}
            </p>
            <p className="text-[var(--citizen-text-secondary)] devanagari-safe">
              {copy.submittingBody}
            </p>
          </div>
        </div>
      )}

      {registrationState.status === 'reconciling' && (
        <div
          role="status"
          className="p-4 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-info-bg)] border border-[var(--citizen-info-border)] flex items-start gap-3"
        >
          <Loader2
            className="w-4 h-4 text-[var(--citizen-navy)] shrink-0 mt-0.5 animate-spin motion-reduce:animate-none"
            aria-hidden="true"
          />
          <div className="space-y-0.5 text-xs">
            <p className="font-semibold text-[var(--citizen-navy)] devanagari-safe">
              {copy.reconcilingTitle}
            </p>
            <p className="font-mono text-[11px] text-[var(--citizen-text-muted)]">
              {copy.correlationIdLabel}: {registrationState.correlationId}
            </p>
          </div>
        </div>
      )}

      {registrationState.status === 'uncertain' && (
        <div className="space-y-2.5">
          <OperationalStatePanel
            kind="uncertain"
            title={copy.uncertainTitle}
            description={`${copy.uncertainBody} (${copy.correlationIdLabel}: ${registrationState.correlationId})`}
          />
          {capabilities.registration.available && services.registration.reconcileSubmission ? (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => void reconcileRegistrationAttempt()}
            >
              <span className="devanagari-safe">{copy.reconcileAction}</span>
            </Button>
          ) : (
            <p className="text-xs text-[var(--citizen-text-muted)] devanagari-safe">
              {copy.reconciliationUnavailableNote}
            </p>
          )}
        </div>
      )}

      {!capabilities.registration.available && (
        <OperationalStatePanel
          kind="unavailable"
          title={copy.unavailableTitle}
          description={copy.unavailableBody}
        />
      )}

      {registrationState.status === 'unavailable' && (
        <OperationalStatePanel
          kind="unavailable"
          title={copy.submissionPreventedTitle}
          description={registrationState.reason}
        />
      )}

      {registrationState.status === 'error' && (
        <OperationalStatePanel
          kind="error"
          title={copy.registrationFailedTitle}
          description={registrationState.error.message}
        />
      )}

      {/* 01 · Grievance Narrative */}
      <section className="py-1 pb-5 border-b border-[var(--citizen-border)] space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div>
            <span className="citizen-eyebrow block text-[10px] devanagari-safe">
              {copy.section1Eyebrow}
            </span>
            <h4 className="font-heading text-base font-bold text-[var(--citizen-navy)] mt-0.5 devanagari-safe">
              {copy.section1Title}
            </h4>
          </div>
          {!editingDescription && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setDescriptionBaseline(draft.description.value);
                setDescriptionInput(draft.description.value);
                setDescriptionConflict(false);
                setEditingDescription(true);
              }}
            >
              <Pencil className="w-3.5 h-3.5" aria-hidden="true" />
              <span className="devanagari-safe">{copy.editSummary}</span>
            </Button>
          )}
        </div>

        {editingDescription ? (
          <div className="space-y-2">
            {descriptionConflict && (
              <InlineNotice variant="warning" role="alert">
                <div className="space-y-2">
                  <p className="text-xs devanagari-safe">{copy.narrativeConflictNotice}</p>
                  <div className="flex flex-wrap gap-2">
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => {
                        setDescriptionBaseline(draft.description.value);
                        setDescriptionConflict(false);
                      }}
                    >
                      <span className="devanagari-safe">{copy.narrativeConflictKeep}</span>
                    </Button>
                    <Button
                      variant="tertiary"
                      size="sm"
                      onClick={() => {
                        setDescriptionBaseline(draft.description.value);
                        setDescriptionInput(draft.description.value);
                        setDescriptionConflict(false);
                      }}
                    >
                      <span className="devanagari-safe">{copy.narrativeConflictLoadLatest}</span>
                    </Button>
                  </div>
                </div>
              </InlineNotice>
            )}

            <label htmlFor="review-description-editor" className="sr-only">
              {copy.incidentDescriptionLabel}
            </label>
            <textarea
              id="review-description-editor"
              rows={3}
              value={descriptionInput}
              onChange={(e) => setDescriptionInput(e.target.value)}
              className="w-full p-3 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border-interactive)] focus:border-[var(--citizen-navy)] focus:outline-none text-base sm:text-sm text-[var(--citizen-text-primary)] devanagari-safe"
            />
            <div className="flex justify-end gap-2">
              <Button
                variant="tertiary"
                size="sm"
                onClick={() => {
                  setEditingDescription(false);
                  setDescriptionConflict(false);
                }}
              >
                <X className="w-3.5 h-3.5" aria-hidden="true" />
                <span className="devanagari-safe">{copy.cancel}</span>
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={() => {
                  const trimmed = descriptionInput.trim();
                  if (trimmed !== draft.description.value.trim()) {
                    updateDraftField(
                      'description',
                      trimmed,
                      trimmed ? 'citizen_confirmed' : 'unknown'
                    );
                  }
                  setEditingDescription(false);
                  setDescriptionConflict(false);
                }}
              >
                <Check className="w-3.5 h-3.5" aria-hidden="true" />
                <span className="devanagari-safe">{copy.saveSummary}</span>
              </Button>
            </div>
          </div>
        ) : (
          <p className="text-[15px] text-[var(--citizen-navy)] whitespace-pre-wrap break-words devanagari-safe leading-[1.7]">
            {draft.description.value || copy.noDescriptionYet}
          </p>
        )}
      </section>

      {/* 02 · Original Citizen Statements */}
      <section className="pb-5 border-b border-[var(--citizen-border)] space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <span className="citizen-eyebrow block text-[10px] devanagari-safe">
              {copy.section2Eyebrow}
            </span>
            <h4 className="font-heading text-sm font-bold text-[var(--citizen-navy)] mt-0.5 devanagari-safe">
              {copy.section2Title} ({citizenStatements.length})
            </h4>
          </div>
          {unreviewedStatements.length > 0 && (
            <Button variant="secondary" size="sm" onClick={markAllStatementsReviewed}>
              <span className="devanagari-safe">{copy.markStatementsReviewed}</span>
            </Button>
          )}
        </div>

        {unreviewedStatements.length > 0 && (
          <InlineNotice variant="warning" role="status">
            <span className="devanagari-safe">
              {unreviewedStatements.length === 1
                ? copy.unreviewedNoticeSingular
                : `${unreviewedStatements.length} ${copy.unreviewedNoticePlural}`}
            </span>
          </InlineNotice>
        )}

        {citizenStatements.length === 0 ? (
          <p className="text-xs text-[var(--citizen-text-muted)] italic devanagari-safe">
            {copy.noStatementsYet}
          </p>
        ) : (
          <ol className="divide-y divide-[var(--citizen-border)] border-y border-[var(--citizen-border)]">
            {citizenStatements.map((stmt, idx) => {
              const incorporated = incorporatedMessageIds.includes(stmt.id);
              const linkedFiles = attachments.filter(
                (att) =>
                  att.linkedStatementIds.includes(stmt.id) ||
                  stmt.linkedAttachmentIds?.includes(att.localAttachmentId)
              );
              return (
                <li key={stmt.id} className="py-3 space-y-1.5 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[var(--citizen-text-muted)]">
                    <span className="font-mono">
                      {copy.statementPrefix} #{idx + 1} · {stmt.timestamp}
                      {stmt.sourceKind === 'voice_transcript' ? ` · ${copy.reviewedVoiceTag}` : ''}
                    </span>
                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          onClose();
                          navigateToStatement(stmt.id);
                        }}
                        className="inline-flex items-center gap-1 font-semibold text-[var(--citizen-navy)] hover:text-[var(--citizen-brass-text)] min-h-[28px] px-1 devanagari-safe"
                      >
                        <span>{copy.viewInConversationAction}</span>
                        <ArrowUpRight className="w-3 h-3" aria-hidden="true" />
                      </button>
                      {!incorporated && (
                        <button
                          type="button"
                          onClick={() => appendStatementToDescription(stmt.id)}
                          className="font-semibold underline text-[var(--citizen-navy)] min-h-[28px] px-1 devanagari-safe"
                        >
                          {copy.appendAction}
                        </button>
                      )}
                      <StatusIndicator
                        kind={incorporated ? 'citizen_confirmed' : 'review_needed'}
                        label={incorporated ? copy.includedReviewedBadge : copy.additionalBadge}
                      />
                    </div>
                  </div>
                  <p className="text-sm text-[var(--citizen-navy)] whitespace-pre-wrap break-words devanagari-safe leading-relaxed">
                    {stmt.text}
                  </p>
                  {linkedFiles.length > 0 && (
                    <p className="font-mono text-[11px] text-[var(--citizen-text-muted)]">
                      {linkedFiles.map((f) => `${f.fileName} (${f.sizeLabel})`).join(' · ')}
                    </p>
                  )}
                </li>
              );
            })}
          </ol>
        )}
      </section>

      {/* 03 · Supporting Evidence */}
      <section className="pb-5 border-b border-[var(--citizen-border)] space-y-2.5">
        <div className="flex items-center justify-between gap-2">
          <div>
            <span className="citizen-eyebrow block text-[10px] devanagari-safe">
              {copy.section3Eyebrow}
            </span>
            <h4 className="font-heading text-sm font-bold text-[var(--citizen-navy)] mt-0.5 devanagari-safe">
              {copy.section3Title} ({attachments.length})
            </h4>
          </div>
          <Button variant="secondary" size="sm" onClick={onOpenEvidence}>
            <span className="devanagari-safe">{copy.manageFiles}</span>
          </Button>
        </div>

        {attachments.length === 0 ? (
          <p className="text-xs text-[var(--citizen-text-muted)] italic devanagari-safe">
            {copy.noFilesSelected}
          </p>
        ) : (
          <ul className="divide-y divide-[var(--citizen-border)] border-y border-[var(--citizen-border)]">
            {attachments.map((item) => {
              const stmtNums = getStatementNumbersForAttachment(item, citizenStatements);
              return (
                <li
                  key={item.localAttachmentId}
                  className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs"
                >
                  <button
                    type="button"
                    onClick={(e) =>
                      openSurface('evidence', e.currentTarget, {
                        selectedAttachmentId: item.localAttachmentId,
                        returnSurface: 'review',
                      })
                    }
                    className="flex flex-col items-start text-left gap-0.5 min-w-0 flex-1 hover:underline"
                  >
                    <span className="flex items-center gap-2 min-w-0 max-w-full">
                      <FileText className="w-3.5 h-3.5 text-[var(--citizen-text-muted)] shrink-0" aria-hidden="true" />
                      <span className="font-medium text-[var(--citizen-navy)] truncate">
                        {item.fileName}
                      </span>
                      <span className="font-mono text-[11px] text-[var(--citizen-text-muted)] shrink-0">
                        ({item.sizeLabel})
                      </span>
                    </span>
                    <span className="pl-5 text-[11px] text-[var(--citizen-text-secondary)] truncate max-w-full devanagari-safe">
                      {copy.localFileNotUploaded}
                      {stmtNums.length > 0
                        ? ` · ${evCopy.assocStatementPrefix} ${stmtNums.map((n) => `#${n}`).join(', ')}`
                        : ''}
                      {item.citizenDescription.trim() ? ` · ${item.citizenDescription.trim()}` : ''}
                    </span>
                  </button>
                  <StatusIndicator kind="local_only" label={copy.localOnlyBadge} />
                </li>
              );
            })}
          </ul>
        )}
      </section>

      {/* 03b · Subcategory Grievance Schema Preview (Cybercrime / Women Safety, additive) */}
      {serverSession?.cybercrime_schema && (
        <CybercrimeSchemaPreviewCard snapshot={serverSession.cybercrime_schema} />
      )}
      {serverSession?.women_safety_schema && (
        <WomenSafetySchemaPreviewCard snapshot={serverSession.women_safety_schema} />
      )}

      {/* 04 · Contact and Submission Preferences */}
      <section className="pb-5 border-b border-[var(--citizen-border)] space-y-3">
        <div>
          <span className="citizen-eyebrow block text-[10px] devanagari-safe">
            {copy.section4ContactEyebrow}
          </span>
          <h4 className="font-heading text-sm font-bold text-[var(--citizen-navy)] mt-0.5 devanagari-safe">
            {copy.section4ContactTitle}
          </h4>
        </div>

        {/* Mandatory Citizen Identity — Derived from Authenticated Account */}
        <div className="rounded-[var(--citizen-radius-md)] border border-[var(--citizen-border)] bg-[var(--citizen-surface-pure)] p-3.5 space-y-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-[var(--citizen-navy)]">
              Verified Account Identity (Required to Register)
            </span>
            <ShieldCheck className="w-4 h-4 text-[var(--citizen-success-text)] shrink-0" aria-hidden="true" />
          </div>
          <dl className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-xs">
            <div>
              <dt className="text-[var(--citizen-text-muted)]">Full Name</dt>
              <dd className="font-semibold text-[var(--citizen-navy)] mt-0.5 break-words">
                {accountFullName || <span className="text-[var(--citizen-warning-text)]">Missing</span>}
              </dd>
              <dd className="text-[10.5px] text-[var(--citizen-text-muted)]">
                {profile?.full_name ? 'Account profile' : accountFullName ? 'Account metadata' : 'Required'}
              </dd>
            </div>
            <div>
              <dt className="text-[var(--citizen-text-muted)]">Mobile Number</dt>
              <dd className="font-semibold text-[var(--citizen-navy)] mt-0.5 break-words">
                {accountMobile || <span className="text-[var(--citizen-warning-text)]">Missing</span>}
              </dd>
              <dd className="text-[10.5px] text-[var(--citizen-text-muted)]">
                {accountMobile ? 'Account profile' : 'Required'}
              </dd>
            </div>
            <div>
              <dt className="text-[var(--citizen-text-muted)]">Email Address</dt>
              <dd className="font-semibold text-[var(--citizen-navy)] mt-0.5 break-words">
                {accountEmail || <span className="text-[var(--citizen-warning-text)]">Missing</span>}
              </dd>
              <dd className="text-[10.5px] text-[var(--citizen-text-muted)]">
                {accountEmail ? (accountEmailVerified ? 'Verified account email' : 'Unverified') : 'Required'}
              </dd>
            </div>
          </dl>
          {missingAccountIdentity.length > 0 && (
            <InlineNotice variant="warning" role="alert">
              <p className="text-xs">
                Missing required identity details ({missingAccountIdentity.join(', ')}). Please update your Citizen Profile before registering a grievance.
              </p>
            </InlineNotice>
          )}
        </div>

        <div className="flex flex-wrap gap-2">
          {(
            [
              { key: 'sms', label: copy.smsUpdates },
              { key: 'whatsapp', label: copy.whatsappUpdates },
              { key: 'email', label: copy.emailUpdates },
            ] as const
          ).map((ch) => {
            const active = draft.contactPreferences[ch.key];
            return (
              <button
                key={ch.key}
                type="button"
                role="checkbox"
                aria-checked={active}
                onClick={() =>
                  updateContactPreferences({
                    ...draft.contactPreferences,
                    [ch.key]: !active,
                  })
                }
                className={`inline-flex items-center gap-1.5 px-3 min-h-[44px] rounded-[var(--citizen-radius-md)] border text-xs font-medium devanagari-safe ${
                  active
                    ? 'bg-[var(--citizen-success-bg)] border-[var(--citizen-success-border)] text-[var(--citizen-navy)] font-semibold'
                    : 'bg-[var(--citizen-surface-pure)] border-[var(--citizen-border)] text-[var(--citizen-text-secondary)]'
                }`}
              >
                <Check
                  className={`w-3.5 h-3.5 ${
                    active ? 'text-[var(--citizen-success-text)]' : 'opacity-30'
                  }`}
                  aria-hidden="true"
                />
                <span>{ch.label}</span>
              </button>
            );
          })}
        </div>

        <p className="text-[11.5px] text-[var(--citizen-text-muted)] devanagari-safe">
          {hasAnySelectedContact ? copy.contactChannelUnverifiedNote : copy.contactNoneSelected}
        </p>
      </section>

      {/* 05 · Review Requirements and Disclosures */}
      <section className="pb-5 border-b border-[var(--citizen-border)] space-y-3">
        <div>
          <span className="citizen-eyebrow block text-[10px] devanagari-safe">
            {copy.section5Eyebrow}
          </span>
          <h4 className="font-heading text-sm font-bold text-[var(--citizen-navy)] mt-0.5 devanagari-safe">
            {copy.section5Title}
          </h4>
        </div>

        <div className="p-3.5 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-canvas)] border border-[var(--citizen-border)] space-y-3 text-xs text-[var(--citizen-text-secondary)] devanagari-safe">
          <div className="space-y-1">
            <span className="font-semibold text-[var(--citizen-navy)] block">
              {copy.reqLocalHeading}
            </span>
            {!hasNarrative && <p>• {copy.reqMissingNarrative}</p>}
            {unreviewedStatements.length > 0 && (
              <p>
                •{' '}
                {unreviewedStatements.length === 1
                  ? copy.unreviewedNoticeSingular
                  : `${unreviewedStatements.length} ${copy.unreviewedNoticePlural}`}
              </p>
            )}
            <p>
              •{' '}
              {isReviewConfirmed
                ? `${copy.reviewedLocallyStatus} #${reviewRevision})`
                : copy.confirmCheckboxDesc}
            </p>
          </div>

          <div className="space-y-1 pt-2 border-t border-[var(--citizen-border)]">
            <span className="font-semibold text-[var(--citizen-navy)] block">
              {copy.reqBackendHeading}
            </span>
            <p>
              • <strong>{copy.classificationLabel}</strong>{' '}
              {serverSession?.session_state === 'OUT_OF_SCOPE' ||
              serverSession?.classification?.is_supported === false
                ? 'Out of Scope — CIPHER accepts only Cybercrime, Online Fraud, Women Safety, and Child Safety.'
                : capabilities.review.available
                ? draft.category.value || 'AI intake classification pending'
                : copy.classificationUnavailable}
            </p>
            {serverSession?.classification?.secondary_categories &&
              serverSession.classification.secondary_categories.length > 0 && (
                <p>
                  • <strong>Secondary tags (read-only):</strong>{' '}
                  {serverSession.classification.secondary_categories.join(', ')}
                </p>
              )}
            {serverSession?.classification?.emergency_guidance && (
              <p className="text-[var(--citizen-error-text)] font-medium whitespace-pre-line">
                • {serverSession.classification.emergency_guidance}
              </p>
            )}
            {!capabilities.registration.available && <p>• {copy.reqBackendUnavailable}</p>}
          </div>

          <div className="space-y-1 pt-2 border-t border-[var(--citizen-border)]">
            <span className="font-semibold text-[var(--citizen-navy)] block">
              {copy.reqInfoHeading}
            </span>
            <p>• {copy.reqTabMemoryDisclosure}</p>
            <p>• {copy.reqLocalReviewNotSubmission}</p>
            <p className="flex items-start gap-2 pt-0.5">
              <Lock className="w-3.5 h-3.5 text-[var(--citizen-success-text)] shrink-0 mt-0.5" aria-hidden="true" />
              <span>{copy.firNotice}</span>
            </p>
          </div>
        </div>
      </section>

      {/* 06 · Explicit Citizen Confirmation & Action Footer */}
      <section className="space-y-4">
        <div>
          <span className="citizen-eyebrow block text-[10px] devanagari-safe">
            {copy.section6Eyebrow}
          </span>
          <h4 className="font-heading text-sm font-bold text-[var(--citizen-navy)] mt-0.5 devanagari-safe">
            {copy.section6Title}
          </h4>
        </div>

        {wasConfirmationInvalidated && !isReviewConfirmed && (
          <InlineNotice variant="warning" role="status">
            <span className="devanagari-safe">{copy.confirmationInvalidatedNotice}</span>
          </InlineNotice>
        )}

        <div
          className={`p-4 rounded-[var(--citizen-radius-lg)] border ${
            isReviewConfirmed
              ? 'bg-[var(--citizen-success-bg)]/55 border-[var(--citizen-success-border)]'
              : showValidationHint
              ? 'bg-[var(--citizen-error-bg)]/55 border-[var(--citizen-error-border)]'
              : 'border-[var(--citizen-brass)]'
          }`}
        >
          <Checkbox
            id="citizen-confirmation-checkbox"
            checked={isReviewConfirmed}
            onChange={(e) => {
              setReviewConfirmed(e.target.checked);
              if (e.target.checked) setShowValidationHint(false);
            }}
            label={
              <span className="font-heading text-sm font-bold text-[var(--citizen-navy)] devanagari-safe">
                {copy.confirmationCheckboxLabel}
              </span>
            }
            description={<span className="devanagari-safe">{copy.confirmCheckboxDesc}</span>}
          />
          {showValidationHint && !isReviewConfirmed && (
            <p role="alert" className="mt-2 text-xs font-semibold text-[var(--citizen-error-text)] devanagari-safe">
              {copy.confirmValidationHint}
            </p>
          )}
          {isReviewConfirmed && !capabilities.registration.available && (
            <p className="mt-2 text-xs font-medium text-[var(--citizen-success-text)] devanagari-safe">
              {copy.confirmLocalReviewHint}
            </p>
          )}
        </div>

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-2 border-t border-[var(--citizen-border)]">
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="secondary" size="md" onClick={handleDownloadLocalDraft}>
              <Download className="w-4 h-4 text-[var(--citizen-brass-text)]" aria-hidden="true" />
              <span className="devanagari-safe">
                {downloadedDraft ? copy.exportedLocalDraft : copy.exportLocalDraft}
              </span>
            </Button>

            {isDraftDirty && (
              <Button
                variant="destructive"
                size="md"
                onClick={() => setDiscardDialogOpen(true)}
              >
                <Trash2 className="w-4 h-4" aria-hidden="true" />
                <span className="devanagari-safe">{copy.discardDraft}</span>
              </Button>
            )}
          </div>

          <Button
            variant="primary"
            size="md"
            disabled={
              !capabilities.registration.available ||
              registrationState.status === 'submitting' ||
              registrationState.status === 'reconciling' ||
              registrationState.status === 'uncertain'
            }
            aria-disabled={!capabilities.registration.available || !eligibility.eligible}
            onClick={handleSubmitAttempt}
          >
            <ShieldCheck className="w-4 h-4" aria-hidden="true" />
            <span className="devanagari-safe">
              {capabilities.registration.available
                ? uiCopy.confirmSubmit
                : copy.submissionUnavailableBtn}
            </span>
          </Button>
        </div>
      </section>

      <ConfirmDialog
        open={discardDialogOpen}
        title={copy.discardDialogTitle}
        description={copy.discardDialogBody}
        confirmLabel={copy.discardDialogConfirm}
        cancelLabel={copy.discardDialogCancel}
        tone="danger"
        onCancel={() => setDiscardDialogOpen(false)}
        onConfirm={() => {
          setDiscardDialogOpen(false);
          discardDraft(language);
          onAfterDiscard?.();
          onClose();
        }}
      />
    </div>
  );
};
