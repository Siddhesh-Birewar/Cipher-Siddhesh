import React from 'react';
import { LanguageCode } from '../../../types/cipher';
import { Button } from '../../components/ui/Button';
import { InlineNotice } from '../../components/ui/Surface';
import { CapabilityAvailabilityMap } from '../../domain/types';
import { CITIZEN_COPY } from '../../i18n/citizenCopy';
import { CitizenServices } from '../../services/contracts';
import { CaseEvent, CaseResourceState } from '../caseTypes';
import { ResolutionActionHost } from './actions/ResolutionActionHost';
import { useResolutionAction } from './actions/useResolutionAction';
import { ResolutionDossier } from './ResolutionDossier';
import {
  CitizenCaseResolution,
  ResolutionActionType,
  ResolutionAppealRecord,
  ResolutionDecision,
  ResolutionDocument,
  ResolutionFeedbackRecord,
  ResolutionReopeningRecord,
} from './resolutionTypes';

interface ResolutionSectionProps {
  caseReference: string;
  language: LanguageCode;
  capabilities: CapabilityAvailabilityMap;
  services: CitizenServices;
  resolutionState: CaseResourceState<CitizenCaseResolution>;
  historyState: CaseResourceState<ResolutionDecision[]>;
  documentsState: CaseResourceState<ResolutionDocument[]>;
  feedbackState: CaseResourceState<ResolutionFeedbackRecord[]>;
  appealsState: CaseResourceState<ResolutionAppealRecord[]>;
  reopeningsState: CaseResourceState<ResolutionReopeningRecord[]>;
  visibleCaseEvents: CaseEvent[];
  consumedMotionKeysRef: React.MutableRefObject<Set<string>>;
  actionState: ReturnType<typeof useResolutionAction>;
  onRetry: () => void;
  onOpenCommunication: () => void;
  onOpenHelp: () => void;
}

/**
 * Coordinates the Resolution Dossier, live unresolved follow-up status banners,
 * and the single-active contextual ResolutionActionHost.
 */
export const ResolutionSection: React.FC<ResolutionSectionProps> = ({
  caseReference,
  language,
  capabilities,
  services,
  resolutionState,
  historyState,
  documentsState,
  feedbackState,
  appealsState,
  reopeningsState,
  visibleCaseEvents,
  consumedMotionKeysRef,
  actionState,
  onRetry,
  onOpenCommunication,
  onOpenHelp,
}) => {
  const copy = CITIZEN_COPY[language].cases.resolution;

  const loadedResolution =
    resolutionState.status === 'available' ||
    resolutionState.status === 'refreshing' ||
    resolutionState.status === 'stale'
      ? resolutionState.data
      : null;

  return (
    <div className="space-y-6">
      {actionState.attemptState.status === 'acknowledged' && (
        <InlineNotice variant="info" className="devanagari-safe">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span>
              {copy.actionAcknowledgedNote}
              {actionState.attemptState.acknowledgementRef
                ? ` (${actionState.attemptState.acknowledgementRef})`
                : ''}
            </span>
            <Button variant="secondary" size="sm" onClick={actionState.clearAttemptOutcome}>
              {copy.dismissOutcomeBtn}
            </Button>
          </div>
        </InlineNotice>
      )}

      {actionState.attemptState.status === 'uncertain' && (
        <InlineNotice variant="warning" className="devanagari-safe">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span>{actionState.attemptState.message || copy.actionUncertainBody}</span>
            {services.resolution?.reconcileFollowUpAction && (
              <Button
                variant="secondary"
                size="sm"
                onClick={() => void actionState.reconcileAttempt()}
              >
                {copy.reconcileActionBtn}
              </Button>
            )}
          </div>
        </InlineNotice>
      )}

      <ResolutionDossier
        caseReference={caseReference}
        language={language}
        capabilities={capabilities}
        resolutionState={resolutionState}
        historyState={historyState}
        documentsState={documentsState}
        feedbackState={feedbackState}
        appealsState={appealsState}
        reopeningsState={reopeningsState}
        visibleCaseEvents={visibleCaseEvents}
        consumedMotionKeysRef={consumedMotionKeysRef}
        onRetry={onRetry}
        onTriggerAction={(action: ResolutionActionType) => actionState.setActiveAction(action)}
        onOpenCommunication={onOpenCommunication}
        onOpenHelp={onOpenHelp}
      />

      <ResolutionActionHost
        language={language}
        resolution={loadedResolution}
        capabilities={capabilities}
        services={services}
        activeAction={actionState.activeAction}
        onClose={() => actionState.setActiveAction(null)}
        textDrafts={actionState.textDrafts}
        onChangeText={actionState.setTextDraft}
        declarations={actionState.declarations}
        onChangeDeclaration={actionState.setDeclarationAccepted}
        stagedAttachments={actionState.stagedAttachments}
        validationWarnings={actionState.validationWarnings}
        onClearWarnings={actionState.clearWarnings}
        onAddFiles={actionState.addActionFiles}
        onRemoveFile={actionState.removeActionFile}
        snapshots={actionState.snapshots}
        hasVersionConflict={actionState.hasVersionConflict}
        onConfirmSnapshot={actionState.confirmActionSnapshot}
        attemptState={actionState.attemptState}
        onSubmit={(act) => void actionState.submitAction(act)}
        onReconcile={() => void actionState.reconcileAttempt()}
      />
    </div>
  );
};
