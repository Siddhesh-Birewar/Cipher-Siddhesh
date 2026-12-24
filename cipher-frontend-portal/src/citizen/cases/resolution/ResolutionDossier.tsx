import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Clock,
  ExternalLink,
  Eye,
  FileText,
  HelpCircle,
  History,
  Scale,
} from 'lucide-react';
import { LanguageCode } from '../../../types/cipher';
import { OperationalStatePanel } from '../../components/OperationalStatePanel';
import { Button } from '../../components/ui/Button';
import { StatusIndicator } from '../../components/ui/StatusIndicator';
import { InlineNotice, Surface } from '../../components/ui/Surface';
import { CapabilityAvailabilityMap } from '../../domain/types';
import { CITIZEN_COPY } from '../../i18n/citizenCopy';
import { CaseEvent, CaseResourceState } from '../caseTypes';
import { ArchitecturalConclusion } from './motion/ArchitecturalConclusion';
import { ResolutionDocumentModal } from './ResolutionDocumentModal';
import { getPrioritizedNextSteps } from './resolutionSelectors';
import {
  CitizenCaseResolution,
  ResolutionActionType,
  ResolutionAllowedActionKind,
  ResolutionAppealRecord,
  ResolutionDecision,
  ResolutionDocument,
  ResolutionFeedbackRecord,
  ResolutionReopeningRecord,
} from './resolutionTypes';
import { isSafeResolutionDocumentUrl } from './resolutionValidation';

interface ResolutionDossierProps {
  caseReference: string;
  language: LanguageCode;
  capabilities: CapabilityAvailabilityMap;
  resolutionState: CaseResourceState<CitizenCaseResolution>;
  historyState: CaseResourceState<ResolutionDecision[]>;
  documentsState: CaseResourceState<ResolutionDocument[]>;
  feedbackState: CaseResourceState<ResolutionFeedbackRecord[]>;
  appealsState: CaseResourceState<ResolutionAppealRecord[]>;
  reopeningsState: CaseResourceState<ResolutionReopeningRecord[]>;
  visibleCaseEvents: CaseEvent[];
  consumedMotionKeysRef: React.MutableRefObject<Set<string>>;
  onRetry: () => void;
  onTriggerAction: (action: ResolutionActionType, triggerEl?: HTMLElement | null) => void;
  onOpenCommunication: () => void;
  onOpenHelp: () => void;
}

function formatDate(iso: string | null, language: LanguageCode): string | null {
  if (!iso) return null;
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  const locale = language === 'hi' ? 'hi-IN' : language === 'mr' ? 'mr-IN' : 'en-IN';
  try {
    return parsed.toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' });
  } catch {
    return iso;
  }
}

/**
 * Reading-oriented institutional Resolution Dossier displaying strictly genuine
 * official outcomes, reasoning, recorded actions, citizen obligations, official
 * documents, decision history, and authorized follow-up steps with neutral styling.
 */
export const ResolutionDossier: React.FC<ResolutionDossierProps> = ({
  caseReference,
  language,
  capabilities,
  resolutionState,
  historyState,
  documentsState,
  feedbackState,
  appealsState,
  reopeningsState,
  visibleCaseEvents,
  consumedMotionKeysRef,
  onRetry,
  onTriggerAction,
  onOpenCommunication,
  onOpenHelp,
}) => {
  const copy = CITIZEN_COPY[language].cases.resolution;
  const stateCopy = CITIZEN_COPY[language].cases.states;
  const retryLabel = CITIZEN_COPY[language].cases.workspace.retryBtn;

  const [selectedDecisionId, setSelectedDecisionId] = useState<string | null>(null);
  const [selectedDoc, setSelectedDoc] = useState<ResolutionDocument | null>(null);

  useEffect(() => {
    setSelectedDecisionId(null);
    setSelectedDoc(null);
  }, [caseReference]);

  const loadedResolution = useMemo(() => {
    if (
      resolutionState.status === 'available' ||
      resolutionState.status === 'refreshing' ||
      resolutionState.status === 'stale'
    ) {
      return resolutionState.data;
    }
    return null;
  }, [resolutionState]);

  const historicalDecisions = useMemo(() => {
    if (
      historyState.status === 'available' ||
      historyState.status === 'refreshing' ||
      historyState.status === 'stale'
    ) {
      return historyState.data;
    }
    return loadedResolution?.historicalDecisions ?? [];
  }, [historyState, loadedResolution]);

  const displayedDecision = useMemo(() => {
    if (!loadedResolution) return null;
    if (selectedDecisionId && selectedDecisionId !== loadedResolution.currentDecision.decisionId) {
      return (
        historicalDecisions.find((d) => d.decisionId === selectedDecisionId) ??
        loadedResolution.currentDecision
      );
    }
    return loadedResolution.currentDecision;
  }, [historicalDecisions, loadedResolution, selectedDecisionId]);

  const isInspectingHistorical = Boolean(
    displayedDecision &&
      loadedResolution &&
      displayedDecision.decisionId !== loadedResolution.currentDecision.decisionId
  );

  const loadedDocuments = useMemo(() => {
    if (
      documentsState.status === 'available' ||
      documentsState.status === 'refreshing' ||
      documentsState.status === 'stale'
    ) {
      return documentsState.data;
    }
    return null;
  }, [documentsState]);

  const nextSteps = useMemo(() => {
    if (!loadedResolution) return [];
    return getPrioritizedNextSteps(loadedResolution.allowedActions, capabilities);
  }, [capabilities, loadedResolution]);

  const hasLinkedEvent = useMemo(() => {
    const relatedId = loadedResolution?.currentDecision.relatedEventId;
    if (!relatedId) return false;
    return visibleCaseEvents.some((ev) => ev.eventId === relatedId);
  }, [loadedResolution, visibleCaseEvents]);

  const nextStepLabel = (kind: ResolutionAllowedActionKind, override?: string) => {
    if (override) return override;
    switch (kind) {
      case 'provide_supplemental_information':
        return copy.stepSupplementalInfo;
      case 'acknowledge_receipt':
        return copy.stepAcknowledge;
      case 'request_clarification':
        return copy.stepClarification;
      case 'submit_appeal':
        return copy.stepAppeal;
      case 'request_reopening':
        return copy.stepReopening;
      case 'provide_feedback':
        return copy.stepFeedback;
      case 'view_resolution_document':
      case 'download_resolution_document':
        return copy.stepViewDocuments;
      case 'view_followup_record':
        return copy.stepViewFollowups;
    }
  };

  const handleNextStepClick = (
    kind: ResolutionAllowedActionKind,
    triggerEl: HTMLElement | null
  ) => {
    switch (kind) {
      case 'provide_feedback':
        onTriggerAction('feedback', triggerEl);
        break;
      case 'request_clarification':
        onTriggerAction('clarification', triggerEl);
        break;
      case 'acknowledge_receipt':
        onTriggerAction('acknowledgement', triggerEl);
        break;
      case 'submit_appeal':
        onTriggerAction('appeal', triggerEl);
        break;
      case 'request_reopening':
        onTriggerAction('reopening', triggerEl);
        break;
      case 'provide_supplemental_information':
        onOpenCommunication();
        break;
      case 'view_resolution_document':
      case 'download_resolution_document':
        if (loadedDocuments && loadedDocuments.length > 0) {
          setSelectedDoc(loadedDocuments[0]);
        }
        break;
      default:
        break;
    }
  };

  const loadedFeedback =
    feedbackState.status === 'available' ||
    feedbackState.status === 'refreshing' ||
    feedbackState.status === 'stale'
      ? feedbackState.data
      : [];
  const loadedAppeals =
    appealsState.status === 'available' ||
    appealsState.status === 'refreshing' ||
    appealsState.status === 'stale'
      ? appealsState.data
      : [];
  const loadedReopenings =
    reopeningsState.status === 'available' ||
    reopeningsState.status === 'refreshing' ||
    reopeningsState.status === 'stale'
      ? reopeningsState.data
      : [];

  return (
    <div className="max-w-[840px] space-y-8">
      {/* Header */}
      <div className="space-y-1.5">
        <span className="citizen-eyebrow block text-[10.5px] devanagari-safe">
          {copy.sectionEyebrow}
        </span>
        <h2 className="font-heading text-lg sm:text-xl font-bold text-[var(--citizen-navy)] devanagari-safe">
          {copy.sectionHeading}
        </h2>
        <p className="text-xs sm:text-sm text-[var(--citizen-text-secondary)] max-w-[680px] devanagari-safe">
          {copy.sectionSubtitle}
        </p>
      </div>

      {(resolutionState.status === 'idle' || resolutionState.status === 'loading') && (
        <OperationalStatePanel
          kind="loading"
          title={copy.loadingTitle}
          description={copy.loadingBody}
        />
      )}

      {resolutionState.status === 'unavailable' && (
        <OperationalStatePanel
          kind="unavailable"
          title={copy.unavailableTitle}
          description={resolutionState.reason || copy.unavailableBody}
        />
      )}

      {resolutionState.status === 'unauthenticated' && (
        <OperationalStatePanel
          kind="unauthenticated"
          title={stateCopy.unauthenticatedTitle}
          description={resolutionState.message}
        />
      )}

      {resolutionState.status === 'forbidden' && (
        <OperationalStatePanel
          kind="forbidden"
          title={stateCopy.forbiddenTitle}
          description={resolutionState.message}
        />
      )}

      {resolutionState.status === 'error' && (
        <OperationalStatePanel
          kind="error"
          title={copy.errorTitle}
          description={resolutionState.error.message}
          actionLabel={retryLabel}
          onAction={onRetry}
        />
      )}

      {resolutionState.status === 'empty' && (
        <OperationalStatePanel
          kind="empty"
          title={copy.emptyTitle}
          description={resolutionState.message}
        />
      )}

      {/* Authoritative Resolution Dossier */}
      {loadedResolution && displayedDecision && (
        <div className="space-y-7">
          {resolutionState.status === 'stale' && (
            <InlineNotice variant="warning" className="devanagari-safe">
              {resolutionState.staleReason}
            </InlineNotice>
          )}

          {isInspectingHistorical && (
            <InlineNotice variant="warning" className="devanagari-safe">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span>
                  {copy.inspectingHistoricalNotice} ({copy.versionPrefix}{' '}
                  {displayedDecision.version})
                </span>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setSelectedDecisionId(null)}
                >
                  {copy.returnCurrentDecisionBtn}
                </Button>
              </div>
            </InlineNotice>
          )}

          {/* Procedural Architectural Conclusion + Official Outcome */}
          <ArchitecturalConclusion
            consumptionKey={`${caseReference}:${loadedResolution.resolutionId}:${loadedResolution.currentDecision.version}`}
            hasLinkedEvent={hasLinkedEvent}
            consumedKeysRef={consumedMotionKeysRef}
          >
            <Surface level={1} padding="lg" className="space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-[var(--citizen-border)]">
                <div className="space-y-1.5 min-w-0">
                  <span className="citizen-eyebrow block text-[10px] devanagari-safe">
                    {copy.officialOutcomeEyebrow}
                  </span>
                  <h3 className="font-heading text-lg sm:text-xl font-bold text-[var(--citizen-navy)] devanagari-safe">
                    {displayedDecision.outcomeTitle || copy.defaultDecisionTitle}
                  </h3>
                </div>
                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <StatusIndicator
                    kind={isInspectingHistorical ? 'unconfirmed' : 'info'}
                    label={
                      isInspectingHistorical
                        ? copy.historicalVersionBadge
                        : copy.currentVersionBadge
                    }
                  />
                  <StatusIndicator
                    kind="citizen_provided"
                    label={`${copy.versionPrefix} ${displayedDecision.version}`}
                  />
                </div>
              </div>

              {/* Plain-text Official Decision Statement */}
              <div className="space-y-2">
                <span className="text-[11px] font-mono uppercase tracking-[0.1em] text-[var(--citizen-text-muted)] block devanagari-safe">
                  {copy.decisionStatementLabel}
                </span>
                <p className="text-sm sm:text-[15px] text-[var(--citizen-text-primary)] whitespace-pre-wrap leading-relaxed">
                  {displayedDecision.decisionStatement}
                </p>
              </div>

              {/* Provenance & Metadata */}
              <dl className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-4 border-t border-[var(--citizen-border)] text-xs devanagari-safe">
                <div>
                  <dt className="text-[var(--citizen-text-muted)]">{copy.issuingAuthorityLabel}</dt>
                  <dd className="font-medium text-[var(--citizen-navy)] mt-0.5">
                    {displayedDecision.issuingAuthority || copy.authorityUndisclosed}
                  </dd>
                </div>
                <div>
                  <dt className="text-[var(--citizen-text-muted)]">{copy.issuedAtLabel}</dt>
                  <dd className="font-medium text-[var(--citizen-navy)] mt-0.5">
                    {formatDate(displayedDecision.issuedAt, language) || copy.dateUndisclosed}
                  </dd>
                </div>
                <div>
                  <dt className="text-[var(--citizen-text-muted)]">{copy.decisionRefLabel}</dt>
                  <dd className="font-mono font-semibold text-[var(--citizen-navy)] break-all mt-0.5">
                    {displayedDecision.officialDecisionRef || displayedDecision.decisionId}
                  </dd>
                </div>
              </dl>

              {displayedDecision.supersessionNote && (
                <InlineNotice variant="info" className="devanagari-safe">
                  {displayedDecision.supersessionNote}
                </InlineNotice>
              )}
            </Surface>
          </ArchitecturalConclusion>

          {/* Reasoning Behind the Decision */}
          <Surface level={1} padding="md" className="space-y-2.5">
            <div className="flex items-center gap-2">
              <Scale className="w-4 h-4 text-[var(--citizen-brass-text)] shrink-0" aria-hidden="true" />
              <h3 className="font-heading text-base font-bold text-[var(--citizen-navy)] devanagari-safe">
                {copy.reasoningHeading}
              </h3>
            </div>
            {displayedDecision.reasoning ? (
              <p className="text-sm text-[var(--citizen-text-primary)] whitespace-pre-wrap leading-relaxed">
                {displayedDecision.reasoning}
              </p>
            ) : (
              <p className="text-xs text-[var(--citizen-text-muted)] devanagari-safe">
                {copy.noReasoningProvided}
              </p>
            )}
            {displayedDecision.policyReferences.length > 0 && (
              <div className="pt-2 border-t border-[var(--citizen-border)] text-xs text-[var(--citizen-text-secondary)]">
                <span className="font-medium text-[var(--citizen-navy)] devanagari-safe">
                  {copy.policyRefsLabel}:{' '}
                </span>
                <span>{displayedDecision.policyReferences.join(' · ')}</span>
              </div>
            )}
          </Surface>

          {/* Recorded Actions (Only rendered when genuine actions exist) */}
          {displayedDecision.recordedActions.length > 0 && (
            <Surface level={1} padding="md" className="space-y-3">
              <h3 className="font-heading text-base font-bold text-[var(--citizen-navy)] devanagari-safe">
                {copy.recordedActionsHeading}
              </h3>
              <ul className="divide-y divide-[var(--citizen-border)]">
                {displayedDecision.recordedActions.map((act) => (
                  <li key={act.actionId} className="py-3 first:pt-0 last:pb-0 space-y-1">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-[var(--citizen-navy)]">
                        {act.title}
                      </span>
                      {act.status && <StatusIndicator kind="info" label={act.status} />}
                    </div>
                    {act.description && (
                      <p className="text-xs text-[var(--citizen-text-primary)] whitespace-pre-wrap">
                        {act.description}
                      </p>
                    )}
                    <p className="text-[11px] text-[var(--citizen-text-muted)]">
                      {[act.department, formatDate(act.recordedAt, language)]
                        .filter(Boolean)
                        .join(' · ')}
                    </p>
                  </li>
                ))}
              </ul>
            </Surface>
          )}

          {/* Outstanding Citizen Obligations (Only rendered when genuine obligations exist) */}
          {displayedDecision.obligations.length > 0 && (
            <Surface
              level={2}
              padding="md"
              className="border-l-[3px] border-l-[var(--citizen-brass)] space-y-3"
            >
              <div className="flex items-center gap-2">
                <AlertTriangle
                  className="w-4 h-4 text-[var(--citizen-brass-text)] shrink-0"
                  aria-hidden="true"
                />
                <h3 className="font-heading text-base font-bold text-[var(--citizen-navy)] devanagari-safe">
                  {copy.obligationsHeading}
                </h3>
              </div>
              <ul className="space-y-3">
                {displayedDecision.obligations.map((ob) => (
                  <li
                    key={ob.obligationId}
                    className="p-3.5 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-canvas)] border border-[var(--citizen-border)] space-y-1.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-[var(--citizen-navy)]">
                        {ob.title}
                      </span>
                      <StatusIndicator
                        kind={ob.status === 'pending' ? 'review_needed' : 'info'}
                        label={
                          ob.status === 'pending'
                            ? copy.obligationPendingBadge
                            : ob.status === 'completed'
                            ? copy.obligationCompletedBadge
                            : copy.obligationUnknownBadge
                        }
                      />
                    </div>
                    <p className="text-xs text-[var(--citizen-text-primary)] whitespace-pre-wrap">
                      {ob.explanation}
                    </p>
                    <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-[var(--citizen-text-muted)]">
                      {ob.authority && <span>{ob.authority}</span>}
                      {ob.dueAt && (
                        <span className="inline-flex items-center gap-1 font-medium text-[var(--citizen-navy)]">
                          <Clock className="w-3 h-3" aria-hidden="true" />
                          <span>
                            {copy.dueByPrefix} {formatDate(ob.dueAt, language)}
                          </span>
                        </span>
                      )}
                    </div>
                    {ob.consequenceNote && (
                      <p className="text-[11px] text-[var(--citizen-text-secondary)]">
                        {ob.consequenceNote}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            </Surface>
          )}

          {/* Official Documents Section */}
          {(documentsState.status !== 'idle' &&
            !(documentsState.status === 'empty' && loadedResolution.documents?.length === 0)) && (
            <Surface level={1} padding="md" className="space-y-3">
              <h3 className="font-heading text-base font-bold text-[var(--citizen-navy)] devanagari-safe">
                {copy.documentsHeading}
              </h3>

              {documentsState.status === 'loading' && (
                <OperationalStatePanel
                  kind="loading"
                  title={copy.documentsLoadingTitle}
                  description={copy.documentsLoadingBody}
                />
              )}

              {documentsState.status === 'unavailable' && (
                <InlineNotice variant="unavailable" className="devanagari-safe">
                  {documentsState.reason}
                </InlineNotice>
              )}

              {documentsState.status === 'error' && (
                <InlineNotice variant="error">{documentsState.error.message}</InlineNotice>
              )}

              {documentsState.status === 'empty' && (
                <p className="text-xs text-[var(--citizen-text-muted)] devanagari-safe">
                  {documentsState.message}
                </p>
              )}

              {loadedDocuments !== null && loadedDocuments.length > 0 && (
                <div className="divide-y divide-[var(--citizen-border)] border border-[var(--citizen-border)] rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface-pure)]">
                  {loadedDocuments.map((doc) => {
                    const safeDownload = isSafeResolutionDocumentUrl(
                      doc.authorizedDownloadUrl,
                      doc.urlExpiresAt
                    )
                      ? doc.authorizedDownloadUrl
                      : null;
                    return (
                      <div
                        key={doc.documentId}
                        className="px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                      >
                        <div className="flex items-start gap-3 min-w-0">
                          <FileText
                            className="w-4 h-4 text-[var(--citizen-brass-text)] shrink-0 mt-0.5"
                            aria-hidden="true"
                          />
                          <div className="min-w-0 space-y-0.5">
                            <p className="text-sm font-medium text-[var(--citizen-navy)] truncate">
                              {doc.title}
                            </p>
                            <p className="text-xs text-[var(--citizen-text-muted)]">
                              {doc.fileName}
                              {doc.sizeLabel ? ` · ${doc.sizeLabel}` : ''}
                              {doc.issuedAt ? ` · ${formatDate(doc.issuedAt, language)}` : ''}
                            </p>
                          </div>
                        </div>
                        <div className="flex flex-wrap gap-2 shrink-0">
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => setSelectedDoc(doc)}
                            className="devanagari-safe"
                          >
                            <Eye className="w-3.5 h-3.5" aria-hidden="true" />
                            <span>{copy.viewDocumentBtn}</span>
                          </Button>
                          {safeDownload && (
                            <a
                              href={safeDownload}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-1.5 px-3 min-h-[38px] rounded-[var(--citizen-radius-md)] border border-[var(--citizen-border)] bg-[var(--citizen-canvas)] hover:border-[var(--citizen-navy)] text-xs font-semibold text-[var(--citizen-navy)] devanagari-safe"
                            >
                              <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
                              <span>{copy.downloadDocumentBtn}</span>
                            </a>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </Surface>
          )}

          {/* Decision History (Only shown when historical decisions exist) */}
          {historicalDecisions.length > 0 && (
            <Surface level={1} padding="md" className="space-y-3">
              <div className="flex items-center gap-2">
                <History
                  className="w-4 h-4 text-[var(--citizen-brass-text)] shrink-0"
                  aria-hidden="true"
                />
                <h3 className="font-heading text-base font-bold text-[var(--citizen-navy)] devanagari-safe">
                  {copy.decisionHistoryHeading}
                </h3>
              </div>
              <div className="divide-y divide-[var(--citizen-border)]">
                {[loadedResolution.currentDecision, ...historicalDecisions].map((entry) => {
                  const selected = displayedDecision.decisionId === entry.decisionId;
                  return (
                    <div
                      key={entry.decisionId}
                      className="py-2.5 flex flex-wrap items-center justify-between gap-2"
                    >
                      <div className="space-y-0.5 min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-xs font-semibold text-[var(--citizen-navy)]">
                            {entry.outcomeTitle || copy.defaultDecisionTitle}
                          </span>
                          <StatusIndicator
                            kind={entry.isCurrent ? 'info' : 'citizen_provided'}
                            label={`${copy.versionPrefix} ${entry.version}`}
                          />
                        </div>
                        <p className="text-[11px] text-[var(--citizen-text-muted)]">
                          {formatDate(entry.issuedAt, language) || copy.dateUndisclosed}
                        </p>
                      </div>
                      <Button
                        variant={selected ? 'primary' : 'secondary'}
                        size="sm"
                        onClick={() =>
                          setSelectedDecisionId(
                            entry.decisionId === loadedResolution.currentDecision.decisionId
                              ? null
                              : entry.decisionId
                          )
                        }
                        className="devanagari-safe"
                      >
                        {selected ? copy.viewingDecisionBtn : copy.inspectDecisionBtn}
                      </Button>
                    </div>
                  );
                })}
              </div>
            </Surface>
          )}

          {/* Follow-up Records Returned by Backend (Appeals / Reopenings / Feedback) */}
          {(loadedAppeals.length > 0 || loadedReopenings.length > 0 || loadedFeedback.length > 0) && (
            <Surface level={1} padding="md" className="space-y-4">
              <h3 className="font-heading text-base font-bold text-[var(--citizen-navy)] devanagari-safe">
                {copy.followUpRecordsHeading}
              </h3>

              {loadedAppeals.map((app) => (
                <div
                  key={app.appealId}
                  className="p-3 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border)] space-y-1 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-[var(--citizen-navy)] devanagari-safe">
                      {copy.appealRecordPrefix}: {app.officialAppealRef || app.appealId}
                    </span>
                    <StatusIndicator kind="info" label={app.status} />
                  </div>
                  <p className="text-[var(--citizen-text-primary)] whitespace-pre-wrap">
                    {app.groundsSummary}
                  </p>
                  <p className="text-[var(--citizen-text-muted)]">
                    {formatDate(app.submittedAt, language)}
                  </p>
                </div>
              ))}

              {loadedReopenings.map((reo) => (
                <div
                  key={reo.reopeningId}
                  className="p-3 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border)] space-y-1 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-[var(--citizen-navy)] devanagari-safe">
                      {copy.reopeningRecordPrefix}: {reo.officialRequestRef || reo.reopeningId}
                    </span>
                    <StatusIndicator kind="info" label={reo.status} />
                  </div>
                  <p className="text-[var(--citizen-text-primary)] whitespace-pre-wrap">
                    {reo.reasonSummary}
                  </p>
                  <p className="text-[var(--citizen-text-muted)]">
                    {formatDate(reo.submittedAt, language)}
                  </p>
                </div>
              ))}

              {loadedFeedback.map((fb) => (
                <div
                  key={fb.feedbackId}
                  className="p-3 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border)] space-y-1 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-[var(--citizen-navy)] devanagari-safe">
                      {copy.feedbackRecordPrefix}
                    </span>
                    {fb.status && <StatusIndicator kind="info" label={fb.status} />}
                  </div>
                  {fb.comment && (
                    <p className="text-[var(--citizen-text-primary)] whitespace-pre-wrap">
                      {fb.comment}
                    </p>
                  )}
                  <p className="text-[var(--citizen-text-muted)]">
                    {formatDate(fb.submittedAt, language)}
                  </p>
                </div>
              ))}
            </Surface>
          )}

          {/* Your Next Steps & Continued Assistance */}
          <Surface level={1} padding="md" className="space-y-4">
            <div className="space-y-1">
              <h3 className="font-heading text-base font-bold text-[var(--citizen-navy)] devanagari-safe">
                {copy.nextStepsHeading}
              </h3>
              <p className="text-xs text-[var(--citizen-text-secondary)] devanagari-safe">
                {copy.nextStepsSubtitle}
              </p>
            </div>

            {isInspectingHistorical ? (
              <InlineNotice variant="info" className="devanagari-safe">
                {copy.historicalActionsDisabledNote}
              </InlineNotice>
            ) : nextSteps.length > 0 ? (
              <div className="flex flex-wrap gap-2.5">
                {nextSteps.map((action, index) => (
                  <Button
                    key={`${action.kind}-${index}`}
                    variant={index === 0 ? 'primary' : 'secondary'}
                    size="md"
                    onClick={(e) => handleNextStepClick(action.kind, e.currentTarget)}
                    className="devanagari-safe"
                  >
                    <span>{nextStepLabel(action.kind, action.label)}</span>
                    <ArrowRight className="w-4 h-4" aria-hidden="true" />
                  </Button>
                ))}
              </div>
            ) : (
              <InlineNotice variant="info" className="devanagari-safe">
                {copy.noAuthorizedNextStepsNote}
              </InlineNotice>
            )}

            <div className="pt-3 border-t border-[var(--citizen-border)] flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2 text-xs text-[var(--citizen-text-secondary)] devanagari-safe">
                <HelpCircle
                  className="w-4 h-4 text-[var(--citizen-brass-text)] shrink-0"
                  aria-hidden="true"
                />
                <span>{copy.continuedAssistanceNote}</span>
              </div>
              <Button
                variant="secondary"
                size="sm"
                onClick={onOpenHelp}
                className="devanagari-safe"
              >
                {copy.openHelpBtn}
              </Button>
            </div>
          </Surface>
        </div>
      )}

      <ResolutionDocumentModal
        document={selectedDoc}
        language={language}
        onClose={() => setSelectedDoc(null)}
      />
    </div>
  );
};
