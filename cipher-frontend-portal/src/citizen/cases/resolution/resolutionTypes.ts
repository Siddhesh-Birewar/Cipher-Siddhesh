import { EvidenceCategory } from '../../../types/cipher';
import {
  CorrelationId,
  LocalAttachmentId,
  ServiceError,
} from '../../domain/types';

export type ResolutionAllowedActionKind =
  | 'view_resolution_document'
  | 'download_resolution_document'
  | 'provide_feedback'
  | 'acknowledge_receipt'
  | 'request_clarification'
  | 'submit_appeal'
  | 'request_reopening'
  | 'provide_supplemental_information'
  | 'view_followup_record';

export interface ResolutionAllowedAction {
  kind: ResolutionAllowedActionKind;
  label?: string;
  targetDecisionId?: string;
  targetDecisionVersion?: string;
  policyDisclosure?: string;
  deadlineAt?: string | null;
  requiresConfirmation?: boolean;
  allowAttachments?: boolean;
  requiredDeclarationText?: string | null;
}

export interface ResolutionRecordedAction {
  actionId: string;
  title: string;
  description: string | null;
  department: string | null;
  recordedAt: string | null;
  status: string | null;
  documentId?: string | null;
}

export interface ResolutionObligation {
  obligationId: string;
  title: string;
  explanation: string;
  authority: string | null;
  dueAt: string | null;
  submissionMethod: string | null;
  consequenceNote: string | null;
  status: 'pending' | 'completed' | 'unknown';
}

export interface ResolutionDocument {
  documentId: string;
  caseReference: string;
  resolutionId: string;
  decisionVersion: string | null;
  title: string;
  fileName: string;
  category: EvidenceCategory;
  mimeType: string;
  sizeBytes: number | null;
  sizeLabel: string | null;
  issuedAt: string | null;
  authorizedPreviewUrl?: string;
  authorizedDownloadUrl?: string;
  urlExpiresAt?: string | null;
  signatureMetadata?: string | null;
}

export interface ResolutionDecision {
  decisionId: string;
  resolutionId: string;
  caseReference: string;
  version: string;
  isCurrent: boolean;
  supersessionNote: string | null;
  supersedesDecisionId: string | null;
  outcomeTitle: string | null;
  outcomeCode: string | null;
  decisionStatement: string;
  reasoning: string | null;
  issuingAuthority: string | null;
  issuedAt: string | null;
  effectiveAt: string | null;
  officialDecisionRef: string | null;
  relatedEventId: string | null;
  recordedActions: ResolutionRecordedAction[];
  obligations: ResolutionObligation[];
  policyReferences: string[];
}

export interface CitizenCaseResolution {
  resolutionId: string;
  caseReference: string;
  currentDecision: ResolutionDecision;
  historicalDecisions?: ResolutionDecision[];
  documents?: ResolutionDocument[];
  allowedActions?: ResolutionAllowedAction[];
}

export interface ResolutionFeedbackRecord {
  feedbackId: string;
  caseReference: string;
  decisionId: string;
  decisionVersion: string | null;
  ratingLabel: string | null;
  comment: string | null;
  submittedAt: string;
  status: string | null;
}

export interface ResolutionAppealRecord {
  appealId: string;
  officialAppealRef: string | null;
  caseReference: string;
  targetDecisionId: string;
  targetDecisionVersion: string | null;
  groundsSummary: string;
  status: string;
  submittedAt: string;
  decisionOutcomeNote: string | null;
}

export interface ResolutionReopeningRecord {
  reopeningId: string;
  officialRequestRef: string | null;
  caseReference: string;
  targetDecisionId: string;
  targetDecisionVersion: string | null;
  reasonSummary: string;
  status: string;
  submittedAt: string;
  outcomeNote: string | null;
}

export type ResolutionActionType =
  | 'feedback'
  | 'clarification'
  | 'acknowledgement'
  | 'appeal'
  | 'reopening';

export interface LocalActionStagedAttachment {
  localAttachmentId: LocalAttachmentId;
  fileName: string;
  category: EvidenceCategory;
  mimeType: string;
  sizeBytes: number;
  sizeLabel: string;
  citizenDescription: string;
  previewUrl?: string;
}

export interface ResolutionActionSnapshot {
  snapshotId: `LOCAL-ACT-SNAP-${string}`;
  caseReference: string;
  resolutionId: string;
  decisionId: string;
  decisionVersion: string;
  actionType: ResolutionActionType;
  citizenText: string;
  attachmentIds: LocalAttachmentId[];
  declarationAccepted: boolean;
  confirmedAt: string;
}

export interface ResolutionActionAttemptState {
  status: 'idle' | 'submitting' | 'acknowledged' | 'failed' | 'uncertain' | 'unavailable';
  actionType?: ResolutionActionType;
  attemptId?: `RES-ATTEMPT-${string}`;
  correlationId?: CorrelationId;
  targetDecisionId?: string;
  targetDecisionVersion?: string;
  acknowledgementRef?: string | null;
  message?: string;
  error?: ServiceError;
}

export interface ResolutionActionSubmissionPayload {
  actionType: ResolutionActionType;
  referenceId: string;
  resolutionId: string;
  targetDecisionId: string;
  targetDecisionVersion: string;
  correlationId: CorrelationId;
  citizenText: string;
  ratingLabel?: string;
  declarationAccepted?: boolean;
  attachments?: Array<{
    localAttachmentId: LocalAttachmentId;
    fileName: string;
    mimeType: string;
    sizeBytes: number;
    citizenDescription: string;
    file: File;
  }>;
  signal?: AbortSignal;
}

export interface ResolutionActionAckResult {
  acknowledged: boolean;
  actionType: ResolutionActionType;
  officialActionRef: string | null;
  acknowledgedAt: string | null;
  statusLabel: string | null;
}
