import React, { useMemo, useRef } from 'react';
import { MessageSquare, ShieldAlert } from 'lucide-react';
import { LanguageCode } from '../../../types/cipher';
import { OperationalStatePanel } from '../../components/OperationalStatePanel';
import { Button } from '../../components/ui/Button';
import { StatusIndicator } from '../../components/ui/StatusIndicator';
import { InlineNotice, Surface } from '../../components/ui/Surface';
import { CapabilityAvailabilityMap } from '../../domain/types';
import { CITIZEN_COPY } from '../../i18n/citizenCopy';
import { CitizenServices } from '../../services/contracts';
import { hasAllowedAction } from '../caseSelectors';
import {
  CaseCommunication,
  CaseResourceState,
  CitizenCaseAllowedAction,
  CitizenCaseInformationRequest,
} from '../caseTypes';
import { SupplementalResponseComposer } from './SupplementalResponseComposer';
import { useSupplementalResponse } from './useSupplementalResponse';

interface CaseCommunicationSectionProps {
  caseReference: string;
  language: LanguageCode;
  services: CitizenServices;
  capabilities: CapabilityAvailabilityMap;
  allowedActions?: CitizenCaseAllowedAction[];
  isDetailLoaded: boolean;
  communicationsState: CaseResourceState<CaseCommunication[]>;
  infoRequestsState: CaseResourceState<CitizenCaseInformationRequest[]>;
  hasMoreCommunications: boolean;
  loadingMoreCommunications: boolean;
  onLoadMoreCommunications: () => void;
  onRetry: () => void;
  onConfirmedCommunication: (comm: CaseCommunication, targetRequestId?: string) => void;
}

function formatCommDate(iso: string, language: LanguageCode): string {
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
 * Citizen-visible case communication & departmental information request feed.
 * Renders plain text only (no HTML/script execution), separates departmental
 * replies visually without AI emblems, and gates supplemental submission strictly
 * behind backend capability availability and allowed case actions.
 */
export const CaseCommunicationSection: React.FC<CaseCommunicationSectionProps> = ({
  caseReference,
  language,
  services,
  capabilities,
  allowedActions,
  isDetailLoaded,
  communicationsState,
  infoRequestsState,
  hasMoreCommunications,
  loadingMoreCommunications,
  onLoadMoreCommunications,
  onRetry,
  onConfirmedCommunication,
}) => {
  const copy = CITIZEN_COPY[language].cases;
  const commCopy = copy.communication;
  const composerRef = useRef<HTMLTextAreaElement | null>(null);

  const responseHook = useSupplementalResponse({
    referenceId: isDetailLoaded ? caseReference : null,
    services,
    onConfirmed: onConfirmedCommunication,
  });

  const infoRequests = useMemo(() => {
    if (
      infoRequestsState.status === 'available' ||
      infoRequestsState.status === 'refreshing' ||
      infoRequestsState.status === 'stale'
    ) {
      return infoRequestsState.data;
    }
    return [];
  }, [infoRequestsState]);

  const openRequests = useMemo(
    () => infoRequests.filter((req) => req.status === 'open'),
    [infoRequests]
  );

  const canRespond =
    isDetailLoaded &&
    capabilities.communications.available &&
    (hasAllowedAction(allowedActions, 'respond_to_information_request') ||
      hasAllowedAction(allowedActions, 'send_supplemental_communication') ||
      openRequests.length > 0);

  const canAttachFiles =
    canRespond &&
    (hasAllowedAction(allowedActions, 'attach_supplemental_evidence') ||
      openRequests.some((req) => req.allowAttachments));

  const targetRequest =
    infoRequests.find((r) => r.requestId === responseHook.targetRequestId) ?? null;

  const loadedComms = useMemo(() => {
    if (
      communicationsState.status === 'available' ||
      communicationsState.status === 'refreshing' ||
      communicationsState.status === 'stale'
    ) {
      return communicationsState.data;
    }
    return null;
  }, [communicationsState]);

  const handleRespondToRequest = (requestId: string) => {
    responseHook.setTargetRequestId(requestId);
    window.requestAnimationFrame(() => composerRef.current?.focus());
  };

  return (
    <div className="space-y-6">
      {/* Prioritized Genuine Information Requests */}
      {infoRequests.length > 0 && (
        <section aria-labelledby="case-info-requests-heading" className="space-y-3">
          <div className="space-y-1">
            <span className="citizen-eyebrow block text-[10px] devanagari-safe">
              {commCopy.requestsEyebrow}
            </span>
            <h3
              id="case-info-requests-heading"
              className="font-heading text-base font-bold text-[var(--citizen-navy)] devanagari-safe"
            >
              {commCopy.requestsHeading}
            </h3>
          </div>

          <div className="space-y-3">
            {infoRequests.map((req) => (
              <Surface
                key={req.requestId}
                level={2}
                padding="md"
                className={`space-y-2.5 border-l-[3px] ${
                  req.status === 'open'
                    ? 'border-l-[var(--citizen-brass)]'
                    : 'border-l-[var(--citizen-border-strong)]'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <ShieldAlert
                      className="w-4 h-4 text-[var(--citizen-brass-text)] shrink-0"
                      aria-hidden="true"
                    />
                    <span className="text-sm font-semibold text-[var(--citizen-navy)]">
                      {req.title}
                    </span>
                  </div>
                  <StatusIndicator
                    kind={
                      req.status === 'open'
                        ? 'review_needed'
                        : req.status === 'answered'
                        ? 'success'
                        : 'info'
                    }
                    label={
                      req.status === 'open'
                        ? commCopy.requestOpenBadge
                        : req.status === 'answered'
                        ? commCopy.requestAnsweredBadge
                        : commCopy.requestClosedBadge
                    }
                  />
                </div>
                <p className="text-sm text-[var(--citizen-text-primary)] whitespace-pre-wrap leading-relaxed">
                  {req.prompt}
                </p>
                <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs text-[var(--citizen-text-muted)]">
                  <span>
                    {req.requestedBy || commCopy.officialSenderFallback} ·{' '}
                    {formatCommDate(req.requestedAt, language)}
                    {req.dueAt ? ` · ${commCopy.duePrefix} ${formatCommDate(req.dueAt, language)}` : ''}
                  </span>
                  {req.status === 'open' && canRespond && (
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => handleRespondToRequest(req.requestId)}
                      className="devanagari-safe"
                    >
                      {commCopy.respondActionBtn}
                    </Button>
                  )}
                </div>
              </Surface>
            ))}
          </div>
        </section>
      )}

      {/* Citizen-Visible Communication Log */}
      <section aria-labelledby="case-communication-feed-heading" className="space-y-3">
        <div className="space-y-1">
          <span className="citizen-eyebrow block text-[10px] devanagari-safe">
            {commCopy.eyebrow}
          </span>
          <h3
            id="case-communication-feed-heading"
            className="font-heading text-base font-bold text-[var(--citizen-navy)] devanagari-safe"
          >
            {commCopy.heading}
          </h3>
        </div>

        {(communicationsState.status === 'idle' || communicationsState.status === 'loading') && (
          <OperationalStatePanel
            kind="loading"
            title={commCopy.loadingTitle}
            description={commCopy.loadingBody}
          />
        )}

        {communicationsState.status === 'unavailable' && (
          <OperationalStatePanel
            kind="unavailable"
            title={commCopy.unavailableTitle}
            description={communicationsState.reason}
          />
        )}

        {communicationsState.status === 'unauthenticated' && (
          <OperationalStatePanel
            kind="unauthenticated"
            title={copy.states.unauthenticatedTitle}
            description={communicationsState.message}
          />
        )}

        {communicationsState.status === 'forbidden' && (
          <OperationalStatePanel
            kind="forbidden"
            title={copy.states.forbiddenTitle}
            description={communicationsState.message}
          />
        )}

        {communicationsState.status === 'error' && (
          <OperationalStatePanel
            kind="error"
            title={commCopy.errorTitle}
            description={communicationsState.error.message}
            actionLabel={copy.workspace.retryBtn}
            onAction={onRetry}
          />
        )}

        {communicationsState.status === 'empty' && (
          <OperationalStatePanel
            kind="empty"
            title={commCopy.emptyTitle}
            description={communicationsState.message}
          />
        )}

        {loadedComms !== null && (
          <div className="space-y-3">
            {communicationsState.status === 'stale' && (
              <InlineNotice variant="warning" className="devanagari-safe">
                {communicationsState.staleReason}
              </InlineNotice>
            )}

            <div className="space-y-3">
              {loadedComms.map((comm) => (
                <Surface
                  key={comm.communicationId}
                  level={comm.sender === 'citizen' ? 1 : 2}
                  padding="md"
                  className="space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <MessageSquare
                        className="w-3.5 h-3.5 text-[var(--citizen-brass-text)] shrink-0"
                        aria-hidden="true"
                      />
                      <span className="text-xs font-semibold text-[var(--citizen-navy)]">
                        {comm.authorLabel}
                      </span>
                      <StatusIndicator
                        kind={comm.sender === 'department' ? 'info' : 'local_only'}
                        label={
                          comm.sender === 'citizen'
                            ? commCopy.senderCitizenBadge
                            : comm.sender === 'department'
                            ? commCopy.senderDepartmentBadge
                            : commCopy.senderSystemBadge
                        }
                      />
                    </div>
                    <time
                      dateTime={comm.timestamp}
                      className="font-mono text-[11px] text-[var(--citizen-text-muted)]"
                    >
                      {formatCommDate(comm.timestamp, language)}
                    </time>
                  </div>
                  <p className="text-sm text-[var(--citizen-text-primary)] whitespace-pre-wrap leading-relaxed">
                    {comm.message}
                  </p>
                </Surface>
              ))}
            </div>

            {hasMoreCommunications && (
              <div className="pt-1">
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={loadingMoreCommunications}
                  onClick={onLoadMoreCommunications}
                  className="devanagari-safe"
                >
                  {loadingMoreCommunications
                    ? commCopy.loadingMoreBtn
                    : commCopy.loadMoreBtn}
                </Button>
              </div>
            )}
          </div>
        )}
      </section>

      {/* Isolated Supplemental Citizen Response Composer */}
      <SupplementalResponseComposer
        language={language}
        canRespond={canRespond}
        canAttachFiles={canAttachFiles}
        unavailableReason={
          !capabilities.communications.available
            ? capabilities.communications.reason
            : undefined
        }
        messageText={responseHook.messageText}
        onChangeMessageText={responseHook.setMessageText}
        targetRequest={targetRequest}
        onClearTargetRequest={() => responseHook.setTargetRequestId(undefined)}
        stagedAttachments={responseHook.stagedAttachments}
        validationWarnings={responseHook.validationWarnings}
        onClearWarnings={responseHook.clearWarnings}
        onAddFiles={responseHook.addFiles}
        onRemoveAttachment={responseHook.removeAttachment}
        onUpdateAttachmentDescription={responseHook.updateAttachmentDescription}
        submissionState={responseHook.submissionState}
        canReconcile={Boolean(services.grievances.reconcileSupplementalResponse)}
        onSubmit={() => void responseHook.submitResponse()}
        onReconcile={() => void responseHook.reconcileUncertainSubmission()}
        textareaRef={composerRef}
      />
    </div>
  );
};
