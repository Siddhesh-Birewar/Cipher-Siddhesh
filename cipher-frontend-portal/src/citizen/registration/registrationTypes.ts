import { LanguageCode } from '../../types/cipher';
import {
  CorrelationId,
  DraftContactPreferences,
  InformationProvenance,
  LocalAttachmentId,
  LocalDraftId,
  OfficialGrievanceReferenceId,
  RegistrationReceipt,
  ServiceError,
} from '../domain/types';

export type LocalSnapshotId = `LOCAL-SNAP-${string}`;
export type RegistrationAttemptId = `REG-ATTEMPT-${string}`;

export interface SnapshotStatementRecord {
  readonly id: string;
  readonly orderNumber: number;
  readonly text: string;
  readonly timestamp: string;
  readonly language: LanguageCode;
  readonly sourceKind: 'text_entry' | 'voice_transcript';
  readonly provenance: InformationProvenance;
  readonly isIncorporated: boolean;
  readonly linkedAttachmentIds: readonly LocalAttachmentId[];
}

export interface SnapshotEvidenceRecord {
  readonly localAttachmentId: LocalAttachmentId;
  readonly fileName: string;
  readonly mimeType: string;
  readonly sizeBytes: number;
  readonly sizeLabel: string;
  readonly citizenDescription: string;
  readonly linkedStatementIds: readonly string[];
  readonly associatedWithGrievance: boolean;
  readonly transferState: string;
  readonly processingState: string;
  readonly serverEvidenceId?: string;
}

/**
 * Immutable primitive-only snapshot captured when a citizen explicitly confirms
 * a material draft revision. Contains zero File handles, object URLs, or refs.
 */
export interface ConfirmedReviewSnapshot {
  readonly snapshotId: LocalSnapshotId;
  readonly localDraftId: LocalDraftId;
  readonly reviewRevision: number;
  readonly createdAt: string;
  readonly narrativeText: string;
  readonly narrativeProvenance: InformationProvenance;
  readonly statements: readonly SnapshotStatementRecord[];
  readonly evidence: readonly SnapshotEvidenceRecord[];
  readonly contactPreferences: Readonly<DraftContactPreferences>;
}

export interface RegistrationEligibilityResult {
  eligible: boolean;
  reasons: string[];
}

export interface AuthoritativeReceiptViewModel {
  officialReferenceId: OfficialGrievanceReferenceId;
  registeredAt: string;
  initialStatus: string;
  assignedDepartment: string | null;
  receiptSummaryText: string;
}

export type RegistrationTransactionState =
  | { status: 'idle' }
  | { status: 'unavailable'; reason: string }
  | {
      status: 'submitting';
      attemptId: RegistrationAttemptId;
      correlationId: CorrelationId;
      snapshotId: LocalSnapshotId;
    }
  | {
      status: 'reconciling';
      attemptId: RegistrationAttemptId;
      correlationId: CorrelationId;
      snapshotId: LocalSnapshotId;
    }
  | {
      status: 'confirmed';
      attemptId?: RegistrationAttemptId;
      sealConsumed?: boolean;
      receipt: RegistrationReceipt;
    }
  | {
      status: 'uncertain';
      attemptId?: RegistrationAttemptId;
      correlationId: CorrelationId;
      snapshotId?: LocalSnapshotId;
      message: string;
    }
  | {
      status: 'error';
      attemptId?: RegistrationAttemptId;
      error: ServiceError;
    };
