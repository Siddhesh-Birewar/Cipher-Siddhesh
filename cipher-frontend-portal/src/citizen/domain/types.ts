import { EvidenceCategory, LanguageCode } from '../../types/cipher';

/**
 * Distinct identifier brands to prevent local browser IDs from ever being
 * confused with or rendered as official backend-issued grievance references.
 */
export type LocalDraftId = `LOCAL-DRAFT-${string}`;
export type LocalStatementId = `msg-cit-${string}` | `voice-${string}` | `msg-sys-${string}`;
export type LocalAttachmentId = `LOCAL-FILE-${string}`;
export type CorrelationId = `CORR-${string}`;
export type ServerConversationId = string & { readonly __serverConversationBrand?: unique symbol };
export type ServerMessageId = string & { readonly __serverMessageBrand?: unique symbol };
export type OfficialGrievanceReferenceId = string & { readonly __officialRefBrand?: unique symbol };

export type InformationProvenance =
  | 'citizen_provided'
  | 'locally_transcribed'
  | 'backend_extracted'
  | 'suggested_unconfirmed'
  | 'citizen_confirmed'
  | 'backend_confirmed'
  | 'unknown';

export type LocalWorkflowStage =
  | 'draft'
  | 'editing'
  | 'awaiting_review'
  | 'submitting'
  | 'submission_outcome_unknown'
  | 'submission_failed';

export type LocalIntakeMethod = 'text' | 'voice' | 'evidence';

export type CapabilityStateKind =
  | 'supported'
  | 'unsupported'
  | 'unknown'
  | 'temporarily_unavailable'
  | 'auth_required'
  | 'forbidden';

export type ServiceError =
  | { kind: 'missing_config'; message: string }
  | { kind: 'unsupported'; message: string }
  | { kind: 'unavailable'; message: string }
  | { kind: 'unauthenticated'; message: string }
  | { kind: 'forbidden'; message: string }
  | { kind: 'validation'; message: string }
  | { kind: 'network'; message: string }
  | { kind: 'timeout'; message: string }
  | { kind: 'malformed_response'; message: string }
  | { kind: 'rate_limited'; message: string }
  | { kind: 'uncertain'; message: string }
  | { kind: 'cancelled'; message: string }
  | { kind: 'unknown'; message: string };

export type ServiceResult<T> =
  | { ok: true; data: T }
  | { ok: false; error: ServiceError };

export type OperationState<T> =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; data: T }
  | { status: 'empty'; message: string }
  | { status: 'unavailable'; reason: string }
  | { status: 'unauthenticated'; message: string }
  | { status: 'forbidden'; message: string }
  | { status: 'error'; error: ServiceError };

export type RegistrationState =
  | { status: 'idle' }
  | {
      status: 'submitting';
      attemptId?: `REG-ATTEMPT-${string}`;
      correlationId: CorrelationId;
      snapshotId?: `LOCAL-SNAP-${string}`;
    }
  | {
      status: 'reconciling';
      attemptId?: `REG-ATTEMPT-${string}`;
      correlationId: CorrelationId;
      snapshotId?: `LOCAL-SNAP-${string}`;
    }
  | {
      status: 'confirmed';
      attemptId?: `REG-ATTEMPT-${string}`;
      sealConsumed?: boolean;
      receipt: RegistrationReceipt;
    }
  | {
      status: 'uncertain';
      attemptId?: `REG-ATTEMPT-${string}`;
      correlationId: CorrelationId;
      snapshotId?: `LOCAL-SNAP-${string}`;
      message: string;
    }
  | { status: 'unavailable'; reason: string }
  | {
      status: 'error';
      attemptId?: `REG-ATTEMPT-${string}`;
      error: ServiceError;
    };

export type CapabilityKey =
  | 'session'
  | 'profile'
  | 'intake'
  | 'voiceTranscription'
  | 'evidenceUpload'
  | 'review'
  | 'registration'
  | 'grievances'
  | 'communications'
  | 'resolution'
  | 'resolutionDocuments'
  | 'resolutionFeedback'
  | 'resolutionAppeal'
  | 'resolutionReopening'
  | 'notifications'
  | 'notificationReadMutation'
  | 'notificationPreferences'
  | 'channelAssociations'
  | 'communicationConsent'
  | 'externalChannels';

export interface CapabilityStatus {
  available: boolean;
  state?: CapabilityStateKind;
  reason: string;
}

export type CapabilityAvailabilityMap = Record<CapabilityKey, CapabilityStatus>;

export interface ExternalChannelDestination {
  label: string;
  destination: string;
  verified: boolean;
}

export interface ExternalChannelConfig {
  phone: ExternalChannelDestination | null;
  whatsapp: ExternalChannelDestination | null;
  telegram: ExternalChannelDestination | null;
  email: ExternalChannelDestination | null;
}

export interface CitizenProfile {
  citizenId: string;
  displayName: string | null;
  maskedPhone: string | null;
  maskedEmail: string | null;
  preferredLanguage: LanguageCode;
}

export type CitizenSessionState =
  | { status: 'loading' }
  | { status: 'authenticated'; profile: CitizenProfile }
  | { status: 'unauthenticated'; reason: string }
  | { status: 'forbidden'; reason: string }
  | { status: 'unavailable'; reason: string }
  | { status: 'error'; error: ServiceError };

export interface DraftFieldValue {
  value: string;
  provenance: InformationProvenance;
  updatedAt?: string;
}

export interface DraftContactPreferences {
  sms: boolean;
  whatsapp: boolean;
  email: boolean;
  phone: string;
  emailAddress: string;
  preferredLanguage: LanguageCode;
}

export interface GrievanceDraft {
  localDraftId: LocalDraftId;
  stage: LocalWorkflowStage;
  lastUpdatedAt: string | null;
  selectedMethod: LocalIntakeMethod;
  category: DraftFieldValue;
  location: DraftFieldValue;
  incidentDate: DraftFieldValue;
  incidentTime: DraftFieldValue;
  description: DraftFieldValue;
  additionalInfo: DraftFieldValue;
  contactPreferences: DraftContactPreferences;
}

export type MessageOperationStatus =
  | 'local'
  | 'sending'
  | 'acknowledged'
  | 'processing'
  | 'completed'
  | 'failed'
  | 'uncertain'
  | 'cancelled_locally';

export type ContextualActionHintKind =
  | 'attach_document'
  | 'record_voice'
  | 'open_review'
  | 'clarify_in_composer';

export interface ContextualActionHint {
  kind: ContextualActionHintKind;
  label: string;
}

export interface IntakeMessage {
  id: string;
  sender: 'citizen' | 'assistant' | 'system';
  text: string;
  timestamp: string;
  language: LanguageCode;
  provenance: InformationProvenance;
  sourceKind?: 'text_entry' | 'voice_transcript' | 'backend_assistant' | 'system';
  operationStatus?: MessageOperationStatus;
  correlationId?: CorrelationId;
  linkedAttachmentIds?: LocalAttachmentId[];
  removedAttachmentNames?: string[];
  actionHints?: ContextualActionHint[];
  errorSummary?: string;
}

export type LocalEvidenceState =
  | 'selected_locally'
  | 'validation_failed'
  | 'ready_for_upload'
  | 'upload_unavailable'
  | 'uploading'
  | 'upload_failed'
  | 'uploaded_unverified';

export type EvidenceTransferState =
  | 'local_only'
  | 'upload_requested'
  | 'uploading'
  | 'upload_acknowledged'
  | 'upload_failed'
  | 'upload_uncertain';

export type EvidenceProcessingState =
  | 'unavailable'
  | 'not_requested'
  | 'queued'
  | 'processing'
  | 'results_available'
  | 'processing_failed'
  | 'processing_uncertain';

export interface EvidenceReplacementRecord {
  previousAttachmentId: LocalAttachmentId;
  previousFileName: string;
  previousSizeBytes: number;
  previousSizeLabel: string;
  replacedAt: string;
  successorAttachmentId: LocalAttachmentId;
  previousSha256?: string;
}

export interface LocalEvidenceAttachment {
  localAttachmentId: LocalAttachmentId;
  fileName: string;
  category: EvidenceCategory;
  mimeType: string;
  sizeBytes: number;
  sizeLabel: string;
  fileLastModified?: number;
  selectedAt: string;
  localState: LocalEvidenceState;
  transferState: EvidenceTransferState;
  processingState: EvidenceProcessingState;
  citizenDescription: string;
  previewUrl?: string;
  linkedStatementId?: string;
  linkedStatementIds: string[];
  associatedWithGrievance: boolean;
  replacementHistory?: EvidenceReplacementRecord[];
  supersededAttachmentNames?: string[];
  sha256?: string;
  serverEvidenceId?: string;
  errorMessage?: string;
}

export type LivingDocumentSectionId = 'narrative' | 'statements' | 'evidence' | 'review';

export interface DraftDocumentUpdateEvent {
  id: number;
  draftId: LocalDraftId;
  section: LivingDocumentSectionId;
  sourceStatementId?: string;
  attachmentId?: LocalAttachmentId;
}

export interface VoiceRecordingAsset {
  blob: Blob;
  mimeType: string;
  durationSeconds: number;
  language: LanguageCode;
  recordedAt: string;
  previewUrl: string;
}

export interface MissingInformationItem {
  fieldKey: string;
  prompt: string;
  required: boolean;
  provenance: 'backend_confirmed' | 'suggested_unconfirmed';
}

export interface GrievanceReviewSnapshot {
  proposedCategory: string | null;
  proposedUrgency: string | null;
  proposedDepartment: string | null;
  proposedJurisdiction: string | null;
  missingInformation: MissingInformationItem[];
  authoritativeReviewAvailable: boolean;
}

export interface RegistrationReceipt {
  officialReferenceId: OfficialGrievanceReferenceId;
  registeredAt: string;
  initialStatus: string;
  assignedDepartment: string | null;
}

export interface CaseEvent {
  eventId: string;
  timestamp: string;
  title: string;
  detail: string;
  provenance: 'backend_confirmed' | 'citizen_provided';
}

export interface CaseCommunication {
  communicationId: string;
  sender: 'citizen' | 'department' | 'system';
  authorLabel: string;
  message: string;
  timestamp: string;
}

export interface GrievanceSummary {
  referenceId: string;
  submittedAt: string;
  status: string;
  department: string | null;
  summaryText: string;
}

export interface GrievanceDetail extends GrievanceSummary {
  location: string | null;
  proposedCategory: string | null;
  events: CaseEvent[];
  communications: CaseCommunication[];
  resolutionSummary: string | null;
}

export interface CitizenNotification {
  notificationId: string;
  title: string;
  body: string;
  timestamp: string;
  read: boolean;
  referenceId?: string;
}
