import { CapabilityAvailabilityMap } from '../../domain/types';
import {
  ResolutionAllowedAction,
  ResolutionAllowedActionKind,
  ResolutionDecision,
} from './resolutionTypes';

const NEXT_STEP_PRIORITY: Record<ResolutionAllowedActionKind, number> = {
  provide_supplemental_information: 1,
  acknowledge_receipt: 2,
  request_clarification: 3,
  submit_appeal: 4,
  request_reopening: 5,
  provide_feedback: 6,
  view_resolution_document: 7,
  download_resolution_document: 8,
  view_followup_record: 9,
};

export function hasResolutionAllowedAction(
  actions: ResolutionAllowedAction[] | undefined,
  kind: ResolutionAllowedActionKind
): boolean {
  if (!actions || actions.length === 0) return false;
  return actions.some((action) => action.kind === kind);
}

export function getResolutionAllowedAction(
  actions: ResolutionAllowedAction[] | undefined,
  kind: ResolutionAllowedActionKind
): ResolutionAllowedAction | null {
  if (!actions || actions.length === 0) return null;
  return actions.find((action) => action.kind === kind) ?? null;
}

export function isResolutionActionPermitted(
  kind: ResolutionAllowedActionKind,
  actions: ResolutionAllowedAction[] | undefined,
  capabilities: CapabilityAvailabilityMap
): boolean {
  if (!hasResolutionAllowedAction(actions, kind)) return false;
  switch (kind) {
    case 'view_resolution_document':
    case 'download_resolution_document':
      return capabilities.resolutionDocuments.available;
    case 'provide_feedback':
      return capabilities.resolutionFeedback.available;
    case 'submit_appeal':
      return capabilities.resolutionAppeal.available;
    case 'request_reopening':
      return capabilities.resolutionReopening.available;
    case 'request_clarification':
    case 'provide_supplemental_information':
      return capabilities.communications.available;
    case 'acknowledge_receipt':
    case 'view_followup_record':
      return capabilities.resolution.available;
  }
}

export function getPrioritizedNextSteps(
  actions: ResolutionAllowedAction[] | undefined,
  capabilities: CapabilityAvailabilityMap
): ResolutionAllowedAction[] {
  if (!actions || actions.length === 0) return [];
  return [...actions]
    .filter((action) => isResolutionActionPermitted(action.kind, actions, capabilities))
    .sort((a, b) => NEXT_STEP_PRIORITY[a.kind] - NEXT_STEP_PRIORITY[b.kind]);
}

export function detectDecisionVersionConflict(
  targetDecisionId: string | undefined,
  targetDecisionVersion: string | undefined,
  currentDecision: ResolutionDecision | null
): boolean {
  if (!targetDecisionId || !targetDecisionVersion || !currentDecision) return false;
  return (
    targetDecisionId !== currentDecision.decisionId ||
    targetDecisionVersion !== currentDecision.version
  );
}
