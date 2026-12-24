import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  Check,
  Copy,
  FileText,
  Lock,
  MessageSquare,
  RefreshCw,
  Scale,
  ShieldAlert,
} from 'lucide-react';
import { LanguageCode } from '../../../types/cipher';
import { ConfirmDialog } from '../../components/ConfirmDialog';
import { OperationalStatePanel } from '../../components/OperationalStatePanel';
import { Button } from '../../components/ui/Button';
import { StatusIndicator } from '../../components/ui/StatusIndicator';
import { InlineNotice, Surface } from '../../components/ui/Surface';
import { CITIZEN_COPY } from '../../i18n/citizenCopy';
import { useCitizenServices } from '../../state/CitizenServicesContext';
import { getOpenInformationRequests } from '../caseSelectors';
import { CaseSectionId } from '../caseTypes';
import { CaseCommunicationSection } from '../communication/CaseCommunicationSection';
import { RegisteredEvidenceSection } from '../evidence/RegisteredEvidenceSection';
import { GoldenJourney } from '../journey/GoldenJourney';
import { useResolutionAction } from '../resolution/actions/useResolutionAction';
import { ResolutionSection } from '../resolution/ResolutionSection';
import { useCaseResolution } from '../resolution/useCaseResolution';
import { useCaseWorkspace } from '../useCaseWorkspace';

interface CaseWorkspaceProps {
  caseReference: string | null;
  invalidReason?: string | null;
  initialSection?: CaseSectionId | null;
  language: LanguageCode;
  onBackToLibrary: () => void;
  onOpenHelp: () => void;
}

const SECTION_ORDER: CaseSectionId[] = [
  'overview',
  'journey',
  'evidence',
  'communication',
  'resolution',
];

function formatCaseTimestamp(iso: string, language: LanguageCode): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  const locale = language === 'hi' ? 'hi-IN' : language === 'mr' ? 'mr-IN' : 'en-IN';
  try {
    return dt.toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' });
  } catch {
    return iso;
  }
}

/**
 * Phase 3.8–3.9 Living Case Workspace (`#/portal/grievances/:reference`).
 * Displays authoritative case details, 5-tab section navigation (Overview, Journey,
 * Evidence, Communication, Resolution), Golden Journey, Registered Evidence,
 * correspondence, and Resolution Dossier with continuous follow-up boundaries.
 */
export const CaseWorkspace: React.FC<CaseWorkspaceProps> = ({
  caseReference,
  invalidReason,
  initialSection = null,
  language,
  onBackToLibrary,
  onOpenHelp,
}) => {
  const { services, capabilities } = useCitizenServices();
  const copy = CITIZEN_COPY[language].cases;
  const wsCopy = copy.workspace;

  const [activeSection, setActiveSection] = useState<CaseSectionId>(initialSection ?? 'overview');
  const [copyState, setCopyState] = useState<'idle' | 'copied' | 'failed'>('idle');
  const [confirmLeaveOpen, setConfirmLeaveOpen] = useState(false);
  const tabRefs = useRef<Partial<Record<CaseSectionId, HTMLButtonElement | null>>>({});
  const revealedJourneyKeysRef = useRef<Set<string>>(new Set());
  const consumedResolutionMotionRef = useRef<Set<string>>(new Set());

  const workspace = useCaseWorkspace(caseReference, language, services);

  useEffect(() => {
    setActiveSection(initialSection ?? 'overview');
    setCopyState('idle');
    setConfirmLeaveOpen(false);
  }, [caseReference, initialSection]);

  const loadedDetail = useMemo(() => {
    const s = workspace.detailState;
    if (s.status === 'available' || s.status === 'refreshing' || s.status === 'stale') {
      return s.data;
    }
    return null;
  }, [workspace.detailState]);

  const isCaseAuthorized = Boolean(
    loadedDetail &&
      workspace.detailState.status !== 'unauthenticated' &&
      workspace.detailState.status !== 'forbidden'
  );

  const resolution = useCaseResolution({
    referenceId: caseReference,
    language,
    services,
    isCaseAuthorized,
    onAuthorizationInvalidated: workspace.invalidateAuthorization,
  });

  const loadedResolution = useMemo(() => {
    const s = resolution.resolutionState;
    if (s.status === 'available' || s.status === 'refreshing' || s.status === 'stale') {
      return s.data;
    }
    return null;
  }, [resolution.resolutionState]);

  const resolutionActionState = useResolutionAction({
    referenceId: caseReference,
    resolution: loadedResolution,
    isCaseAuthorized,
    services,
    onActionAcknowledged: () => {
      void resolution.refreshResolution();
      void workspace.refreshWorkspace();
    },
  });

  const hasUnresolvedLeaveRisk =
    resolutionActionState.attemptState.status === 'submitting' ||
    resolutionActionState.attemptState.status === 'uncertain' ||
    Object.values(resolutionActionState.textDrafts).some((t) => t.trim().length > 0);

  const handleRequestBack = () => {
    if (hasUnresolvedLeaveRisk) {
      setConfirmLeaveOpen(true);
      return;
    }
    onBackToLibrary();
  };

  const loadedInfoRequests = useMemo(() => {
    const s = workspace.infoRequestsState;
    if (s.status === 'available' || s.status === 'refreshing' || s.status === 'stale') {
      return s.data;
    }
    return [];
  }, [workspace.infoRequestsState]);

  const openInfoRequests = useMemo(
    () => getOpenInformationRequests(loadedInfoRequests),
    [loadedInfoRequests]
  );

  const loadedEvidenceCount = useMemo(() => {
    const s = workspace.evidenceState;
    if (s.status === 'available' || s.status === 'refreshing' || s.status === 'stale') {
      return s.data.length;
    }
    return null;
  }, [workspace.evidenceState]);

  const loadedCommsCount = useMemo(() => {
    const s = workspace.communicationsState;
    if (s.status === 'available' || s.status === 'refreshing' || s.status === 'stale') {
      return s.data.length;
    }
    return null;
  }, [workspace.communicationsState]);

  const handleCopyReference = async () => {
    if (!caseReference) return;
    if (typeof navigator === 'undefined' || !navigator.clipboard?.writeText) {
      setCopyState('failed');
      return;
    }
    try {
      await navigator.clipboard.writeText(caseReference);
      setCopyState('copied');
      window.setTimeout(() => setCopyState('idle'), 2000);
    } catch {
      setCopyState('failed');
    }
  };

  const handleTabKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>, current: CaseSectionId) => {
    const idx = SECTION_ORDER.indexOf(current);
    let nextIdx: number | null = null;
    if (e.key === 'ArrowRight') nextIdx = (idx + 1) % SECTION_ORDER.length;
    else if (e.key === 'ArrowLeft') nextIdx = (idx - 1 + SECTION_ORDER.length) % SECTION_ORDER.length;
    else if (e.key === 'Home') nextIdx = 0;
    else if (e.key === 'End') nextIdx = SECTION_ORDER.length - 1;
    if (nextIdx !== null) {
      e.preventDefault();
      const target = SECTION_ORDER[nextIdx];
      setActiveSection(target);
      tabRefs.current[target]?.focus();
    }
  };

  const sectionLabel = (id: CaseSectionId): string => {
    switch (id) {
      case 'overview':
        return wsCopy.tabOverview;
      case 'journey':
        return wsCopy.tabJourney;
      case 'evidence':
        return wsCopy.tabEvidence;
      case 'communication':
        return wsCopy.tabCommunication;
      case 'resolution':
        return wsCopy.tabResolution;
    }
  };

  // Invalid or local-draft route reference state
  if (!caseReference) {
    return (
      <section aria-labelledby="invalid-case-heading" className="max-w-[820px] space-y-6 pb-8">
        <div>
          <Button variant="tertiary" size="sm" onClick={onBackToLibrary} className="devanagari-safe">
            <ArrowLeft className="w-4 h-4" aria-hidden="true" />
            <span>{wsCopy.backToLibrary}</span>
          </Button>
        </div>
        <h1 id="invalid-case-heading" className="sr-only">
          {wsCopy.invalidReferenceTitle}
        </h1>
        <OperationalStatePanel
          kind="error"
          title={
            invalidReason === 'local_draft_id'
              ? wsCopy.localDraftRouteTitle
              : wsCopy.invalidReferenceTitle
          }
          description={
            invalidReason === 'local_draft_id'
              ? wsCopy.localDraftRouteBody
              : wsCopy.invalidReferenceBody
          }
          actionLabel={wsCopy.backToLibrary}
          onAction={onBackToLibrary}
        />
      </section>
    );
  }

  return (
    <section aria-labelledby="case-workspace-heading" className="max-w-[1040px] space-y-6 pb-10">
      {/* Top Bar: Back Link & Refresh */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Button variant="tertiary" size="sm" onClick={handleRequestBack} className="devanagari-safe">
          <ArrowLeft className="w-4 h-4" aria-hidden="true" />
          <span>{wsCopy.backToLibrary}</span>
        </Button>

        {capabilities.grievances.available && (
          <Button
            variant="secondary"
            size="sm"
            disabled={workspace.detailState.status === 'refreshing'}
            onClick={() => {
              void workspace.refreshWorkspace();
              void resolution.refreshResolution();
            }}
            className="devanagari-safe"
          >
            <RefreshCw
              className={`w-3.5 h-3.5 text-[var(--citizen-brass-text)] ${
                workspace.detailState.status === 'refreshing' ? 'animate-spin' : ''
              }`}
              aria-hidden="true"
            />
            <span>
              {workspace.detailState.status === 'refreshing'
                ? wsCopy.refreshingBtn
                : wsCopy.refreshBtn}
            </span>
          </Button>
        )}
      </div>

      {/* Case Header Strip */}
      <Surface level={1} padding="lg" className="space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
          <div className="space-y-2 min-w-0">
            <span className="citizen-eyebrow block text-[10.5px] devanagari-safe">
              {wsCopy.eyebrow}
            </span>
            <h1
              id="case-workspace-heading"
              className="font-heading text-xl sm:text-2xl font-bold text-[var(--citizen-navy)] tracking-tight break-words devanagari-safe"
            >
              {loadedDetail?.title || loadedDetail?.summaryText || wsCopy.untitledHeading}
            </h1>
            <div className="flex flex-wrap items-center gap-2.5 pt-0.5">
              <span className="font-mono text-sm sm:text-base font-bold text-[var(--citizen-navy)] break-all">
                {caseReference}
              </span>
              <Button variant="secondary" size="sm" onClick={() => void handleCopyReference()}>
                {copyState === 'copied' ? (
                  <Check className="w-3.5 h-3.5 text-[var(--citizen-success-text)]" aria-hidden="true" />
                ) : (
                  <Copy className="w-3.5 h-3.5 text-[var(--citizen-brass-text)]" aria-hidden="true" />
                )}
                <span className="devanagari-safe">
                  {copyState === 'copied' ? wsCopy.copiedBtn : wsCopy.copyBtn}
                </span>
              </Button>
            </div>
            {copyState === 'failed' && (
              <p role="status" className="text-xs text-[var(--citizen-warning-text)] devanagari-safe">
                {wsCopy.copyFailedNote}
              </p>
            )}
          </div>

          {loadedDetail && (
            <div className="shrink-0">
              <StatusIndicator kind="info" label={loadedDetail.status} />
            </div>
          )}
        </div>

        {loadedDetail && (
          <dl className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-4 border-t border-[var(--citizen-border)] text-xs devanagari-safe">
            <div>
              <dt className="text-[var(--citizen-text-muted)]">{wsCopy.registeredAtLabel}</dt>
              <dd className="font-medium text-[var(--citizen-navy)] mt-0.5">
                {formatCaseTimestamp(loadedDetail.submittedAt, language)}
              </dd>
            </div>
            <div>
              <dt className="text-[var(--citizen-text-muted)]">{wsCopy.departmentLabel}</dt>
              <dd className="font-medium text-[var(--citizen-navy)] mt-0.5">
                {loadedDetail.department || wsCopy.departmentUndisclosed}
              </dd>
            </div>
            <div>
              <dt className="text-[var(--citizen-text-muted)]">{wsCopy.categoryLabel}</dt>
              <dd className="font-medium text-[var(--citizen-navy)] mt-0.5">
                {loadedDetail.proposedCategory || wsCopy.categoryUndisclosed}
              </dd>
            </div>
          </dl>
        )}
      </Surface>

      {/* Non-loaded Operational States for Case Detail */}
      {workspace.detailState.status === 'loading' && (
        <OperationalStatePanel
          kind="loading"
          title={wsCopy.loadingTitle}
          description={wsCopy.loadingBody}
        />
      )}

      {workspace.detailState.status === 'unavailable' && (
        <OperationalStatePanel
          kind="unavailable"
          title={wsCopy.unavailableTitle}
          description={workspace.detailState.reason}
        />
      )}

      {workspace.detailState.status === 'unauthenticated' && (
        <OperationalStatePanel
          kind="unauthenticated"
          title={copy.states.unauthenticatedTitle}
          description={workspace.detailState.message}
        />
      )}

      {workspace.detailState.status === 'forbidden' && (
        <OperationalStatePanel
          kind="forbidden"
          title={copy.states.forbiddenTitle}
          description={workspace.detailState.message}
        />
      )}

      {workspace.detailState.status === 'error' && (
        <OperationalStatePanel
          kind="error"
          title={wsCopy.errorTitle}
          description={workspace.detailState.error.message}
          actionLabel={wsCopy.retryBtn}
          onAction={() => void workspace.refreshWorkspace()}
        />
      )}

      {workspace.detailState.status === 'empty' && (
        <OperationalStatePanel
          kind="empty"
          title={wsCopy.caseNotFoundTitle}
          description={workspace.detailState.message}
          actionLabel={wsCopy.backToLibrary}
          onAction={onBackToLibrary}
        />
      )}

      {/* Loaded Case Workspace Content & 4-Section Navigation */}
      {loadedDetail && (
        <>
          {workspace.detailState.status === 'stale' && (
            <InlineNotice variant="warning" className="devanagari-safe">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span>
                  {workspace.detailState.staleReason} ({workspace.detailState.error.message})
                </span>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => void workspace.refreshWorkspace()}
                >
                  {wsCopy.retryBtn}
                </Button>
              </div>
            </InlineNotice>
          )}

          {/* Accessible 5-Tab Case Navigation */}
          <div className="border-b border-[var(--citizen-border)]">
            <div
              role="tablist"
              aria-label={wsCopy.sectionTabsAria}
              className="flex flex-wrap gap-1 sm:gap-2"
            >
              {SECTION_ORDER.map((sectionId) => {
                const selected = activeSection === sectionId;
                return (
                  <button
                    key={sectionId}
                    ref={(el) => {
                      tabRefs.current[sectionId] = el;
                    }}
                    id={`case-tab-${sectionId}`}
                    type="button"
                    role="tab"
                    aria-selected={selected}
                    aria-controls={`case-panel-${sectionId}`}
                    tabIndex={selected ? 0 : -1}
                    onKeyDown={(e) => handleTabKeyDown(e, sectionId)}
                    onClick={() => setActiveSection(sectionId)}
                    className={`relative px-4 min-h-[44px] text-sm font-medium transition-colors rounded-t-[var(--citizen-radius-md)] devanagari-safe ${
                      selected
                        ? 'text-[var(--citizen-navy)] font-semibold bg-[var(--citizen-surface)] border border-b-0 border-[var(--citizen-border)]'
                        : 'text-[var(--citizen-text-secondary)] hover:text-[var(--citizen-navy)]'
                    }`}
                  >
                    <span>{sectionLabel(sectionId)}</span>
                    {selected && (
                      <span
                        aria-hidden="true"
                        className="absolute inset-x-3 bottom-0 h-[2px] bg-[var(--citizen-brass)]"
                      />
                    )}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Section 1: Overview (~65% Main / ~35% Journey Column on Desktop) */}
          {activeSection === 'overview' && (
            <div
              id="case-panel-overview"
              role="tabpanel"
              aria-labelledby="case-tab-overview"
              className="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_minmax(300px,35%)] gap-6 items-start"
            >
              <div className="space-y-6 min-w-0">
                {openInfoRequests.length > 0 && (
                  <Surface
                    level={2}
                    padding="md"
                    className="border-l-[3px] border-l-[var(--citizen-brass)] space-y-2.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <ShieldAlert
                          className="w-4 h-4 text-[var(--citizen-brass-text)] shrink-0"
                          aria-hidden="true"
                        />
                        <span className="text-sm font-semibold text-[var(--citizen-navy)] devanagari-safe">
                          {openInfoRequests[0].title}
                        </span>
                      </div>
                      <StatusIndicator kind="review_needed" label={copy.communication.requestOpenBadge} />
                    </div>
                    <p className="text-sm text-[var(--citizen-text-primary)] whitespace-pre-wrap">
                      {openInfoRequests[0].prompt}
                    </p>
                    <div>
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() => setActiveSection('communication')}
                        className="devanagari-safe"
                      >
                        {copy.communication.respondActionBtn}
                      </Button>
                    </div>
                  </Surface>
                )}

                <Surface level={1} padding="lg" className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="space-y-0.5">
                      <span className="citizen-eyebrow block text-[10px] devanagari-safe">
                        {wsCopy.narrativeEyebrow}
                      </span>
                      <h2 className="font-heading text-base sm:text-lg font-bold text-[var(--citizen-navy)] devanagari-safe">
                        {wsCopy.narrativeHeading}
                      </h2>
                    </div>
                    <StatusIndicator kind="info" label={wsCopy.readOnlyRecordBadge} />
                  </div>

                  <p className="text-sm text-[var(--citizen-text-primary)] whitespace-pre-wrap leading-relaxed">
                    {loadedDetail.registeredNarrative || loadedDetail.summaryText}
                  </p>

                  {loadedDetail.location && (
                    <div className="pt-3 border-t border-[var(--citizen-border)] text-xs devanagari-safe">
                      <span className="text-[var(--citizen-text-muted)]">
                        {wsCopy.locationLabel}:{' '}
                      </span>
                      <span className="font-medium text-[var(--citizen-navy)]">
                        {loadedDetail.location}
                      </span>
                    </div>
                  )}

                  <InlineNotice variant="info" className="devanagari-safe">
                    <span className="inline-flex items-start gap-2">
                      <Lock className="w-3.5 h-3.5 shrink-0 mt-0.5" aria-hidden="true" />
                      <span>{wsCopy.nonFirDisclosure}</span>
                    </span>
                  </InlineNotice>
                </Surface>

                {loadedResolution && (
                  <Surface
                    level={2}
                    padding="md"
                    className="border-l-[3px] border-l-[var(--citizen-navy)] space-y-2.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Scale
                          className="w-4 h-4 text-[var(--citizen-brass-text)] shrink-0"
                          aria-hidden="true"
                        />
                        <span className="text-sm font-semibold text-[var(--citizen-navy)] devanagari-safe">
                          {loadedResolution.currentDecision.outcomeTitle ||
                            copy.resolution.defaultDecisionTitle}
                        </span>
                      </div>
                      <StatusIndicator
                        kind="info"
                        label={`${copy.resolution.versionPrefix} ${loadedResolution.currentDecision.version}`}
                      />
                    </div>
                    {loadedResolution.currentDecision.issuedAt && (
                      <p className="text-xs text-[var(--citizen-text-muted)]">
                        {formatCaseTimestamp(loadedResolution.currentDecision.issuedAt, language)}
                      </p>
                    )}
                    <div>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => setActiveSection('resolution')}
                        className="devanagari-safe"
                      >
                        <span>{copy.resolution.viewResolutionBtn}</span>
                        <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                      </Button>
                    </div>
                  </Surface>
                )}

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <Surface level={1} padding="md" className="space-y-2.5">
                    <div className="flex items-center gap-2 text-xs font-semibold text-[var(--citizen-navy)] devanagari-safe">
                      <FileText className="w-4 h-4 text-[var(--citizen-brass-text)]" aria-hidden="true" />
                      <span>{wsCopy.tabEvidence}</span>
                    </div>
                    <p className="text-xs text-[var(--citizen-text-secondary)] devanagari-safe">
                      {loadedEvidenceCount !== null
                        ? `${loadedEvidenceCount} ${wsCopy.evidenceCountSuffix}`
                        : wsCopy.seeEvidenceTabNote}
                    </p>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => setActiveSection('evidence')}
                      className="devanagari-safe"
                    >
                      {wsCopy.openEvidenceTabBtn}
                    </Button>
                  </Surface>

                  <Surface level={1} padding="md" className="space-y-2.5">
                    <div className="flex items-center gap-2 text-xs font-semibold text-[var(--citizen-navy)] devanagari-safe">
                      <MessageSquare
                        className="w-4 h-4 text-[var(--citizen-brass-text)]"
                        aria-hidden="true"
                      />
                      <span>{wsCopy.tabCommunication}</span>
                    </div>
                    <p className="text-xs text-[var(--citizen-text-secondary)] devanagari-safe">
                      {loadedCommsCount !== null
                        ? `${loadedCommsCount} ${wsCopy.commsCountSuffix}`
                        : wsCopy.seeCommsTabNote}
                    </p>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => setActiveSection('communication')}
                      className="devanagari-safe"
                    >
                      {wsCopy.openCommsTabBtn}
                    </Button>
                  </Surface>
                </div>
              </div>

              {/* Right Column: Compact Golden Journey Timeline */}
              <Surface level={1} padding="md" className="min-w-0">
                <GoldenJourney
                  caseReference={caseReference}
                  language={language}
                  eventsState={workspace.eventsState}
                  variant="sidebar"
                  revealedCaseKeysRef={revealedJourneyKeysRef}
                  onRetry={() => void workspace.refreshWorkspace()}
                />
              </Surface>
            </div>
          )}

          {/* Section 2: Full Golden Journey */}
          {activeSection === 'journey' && (
            <div
              id="case-panel-journey"
              role="tabpanel"
              aria-labelledby="case-tab-journey"
            >
              <Surface level={1} padding="lg">
                <GoldenJourney
                  caseReference={caseReference}
                  language={language}
                  eventsState={workspace.eventsState}
                  variant="full"
                  hasMoreEvents={workspace.eventsPagination.hasMore}
                  loadingMore={workspace.eventsPagination.loadingMore}
                  revealedCaseKeysRef={revealedJourneyKeysRef}
                  onLoadMore={() => void workspace.loadMoreEvents()}
                  onRetry={() => void workspace.refreshWorkspace()}
                />
              </Surface>
            </div>
          )}

          {/* Section 3: Registered Evidence */}
          {activeSection === 'evidence' && (
            <div
              id="case-panel-evidence"
              role="tabpanel"
              aria-labelledby="case-tab-evidence"
            >
              <RegisteredEvidenceSection
                language={language}
                evidenceState={workspace.evidenceState}
                onRetry={() => void workspace.refreshWorkspace()}
              />
            </div>
          )}

          {/* Section 4: Communication & Supplemental Responses */}
          {activeSection === 'communication' && (
            <div
              id="case-panel-communication"
              role="tabpanel"
              aria-labelledby="case-tab-communication"
            >
              <CaseCommunicationSection
                caseReference={caseReference}
                language={language}
                services={services}
                capabilities={capabilities}
                allowedActions={loadedDetail.allowedActions}
                isDetailLoaded={Boolean(loadedDetail)}
                communicationsState={workspace.communicationsState}
                infoRequestsState={workspace.infoRequestsState}
                hasMoreCommunications={workspace.communicationsPagination.hasMore}
                loadingMoreCommunications={workspace.communicationsPagination.loadingMore}
                onLoadMoreCommunications={() => void workspace.loadMoreCommunications()}
                onRetry={() => void workspace.refreshWorkspace()}
                onConfirmedCommunication={workspace.appendConfirmedCommunication}
              />
            </div>
          )}

          {/* Section 5: Resolution & Continuous Assistance */}
          {activeSection === 'resolution' && (
            <div
              id="case-panel-resolution"
              role="tabpanel"
              aria-labelledby="case-tab-resolution"
            >
              <ResolutionSection
                caseReference={caseReference}
                language={language}
                capabilities={capabilities}
                services={services}
                resolutionState={resolution.resolutionState}
                historyState={resolution.historyState}
                documentsState={resolution.documentsState}
                feedbackState={resolution.feedbackState}
                appealsState={resolution.appealsState}
                reopeningsState={resolution.reopeningsState}
                visibleCaseEvents={
                  workspace.eventsState.status === 'available' ||
                  workspace.eventsState.status === 'refreshing' ||
                  workspace.eventsState.status === 'stale'
                    ? workspace.eventsState.data
                    : []
                }
                consumedMotionKeysRef={consumedResolutionMotionRef}
                actionState={resolutionActionState}
                onRetry={() => void resolution.refreshResolution()}
                onOpenCommunication={() => setActiveSection('communication')}
                onOpenHelp={onOpenHelp}
              />
            </div>
          )}
        </>
      )}

      <ConfirmDialog
        open={confirmLeaveOpen}
        title={copy.resolution.leaveUnresolvedTitle}
        description={copy.resolution.leaveUnresolvedBody}
        confirmLabel={copy.resolution.leaveUnresolvedConfirm}
        cancelLabel={copy.resolution.leaveUnresolvedCancel}
        tone="danger"
        onCancel={() => setConfirmLeaveOpen(false)}
        onConfirm={() => {
          setConfirmLeaveOpen(false);
          onBackToLibrary();
        }}
      />
    </section>
  );
};
