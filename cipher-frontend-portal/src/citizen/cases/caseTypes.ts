import { EvidenceCategory } from '../../types/cipher';
import {
  CaseCommunication,
  CaseEvent,
  CorrelationId,
  GrievanceDetail,
  GrievanceSummary,
  LocalAttachmentId,
  ServiceError,
} from '../domain/types';

export type CaseSectionId =
  | 'overview'
  | 'journey'
  | 'evidence'
  | 'communication'
  | 'resolution';

export type CitizenCaseAllowedActionKind =
  | 'respond_to_information_request'
  | 'send_supplemental_communication'
  | 'attach_supplemental_evidence'
  | 'refresh_case';

export interface CitizenCaseAllowedAction {
  kind: CitizenCaseAllowedActionKind;
  label?: string;
  targetRequestId?: string;
}

export interface CitizenCaseInformationRequest {
  requestId: string;
  title: string;
  prompt: string;
  requestedAt: string;
  dueAt: string | null;
  status: 'open' | 'answered' | 'closed' | 'unknown';
  requestedBy: string | null;
  allowAttachments: boolean;
}

export interface RegisteredCaseEvidence {
  evidenceId: string;
  fileName: string;
  category: EvidenceCategory;
  mimeType: string;
  sizeBytes: number | null;
  sizeLabel: string | null;
  uploadedAt: string;
  citizenDescription: string | null;
  processingStatus: string | null;
  authorizedPreviewUrl?: string;
  authorizedDownloadUrl?: string;
  sha256?: string;
  origin: 'initial_registration' | 'supplemental_submission' | 'unknown';
}

export interface CaseWorkspaceDetail extends GrievanceDetail {
  title?: string;
  updatedAt?: string;
  registeredNarrative?: string;
  informationRequests?: CitizenCaseInformationRequest[];
  registeredEvidence?: RegisteredCaseEvidence[];
  allowedActions?: CitizenCaseAllowedAction[];
  hasMoreEvents?: boolean;
  eventsNextCursor?: string | null;
  hasMoreCommunications?: boolean;
  communicationsNextCursor?: string | null;
}

export interface CaseLibraryPagination {
  mode: 'unpaged' | 'cursor' | 'offset';
  nextCursor: string | null;
  hasMore: boolean;
  totalCount: number | null;
}

export interface CaseLibraryQuery {
  searchText?: string;
  sortOrder?: 'newest' | 'oldest';
  cursor?: string | null;
  limit?: number;
}

export interface CaseLibraryPage {
  items: GrievanceSummary[];
  pagination: CaseLibraryPagination;
  scope: 'server' | 'loaded_page';
}

export type CaseResourceState<T> =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'available'; data: T; fetchedAt: string }
  | { status: 'empty'; message: string }
  | { status: 'unavailable'; reason: string }
  | { status: 'unauthenticated'; message: string }
  | { status: 'forbidden'; message: string }
  | { status: 'error'; error: ServiceError }
  | { status: 'refreshing'; data: T; fetchedAt: string }
  | { status: 'stale'; data: T; fetchedAt: string; staleReason: string; error: ServiceError };

export interface LocalSupplementalAttachment {
  localAttachmentId: LocalAttachmentId;
  fileName: string;
  category: EvidenceCategory;
  mimeType: string;
  sizeBytes: number;
  sizeLabel: string;
  citizenDescription: string;
  previewUrl?: string;
}

export interface SupplementalResponseSubmission {
  referenceId: string;
  messageText: string;
  correlationId: CorrelationId;
  targetRequestId?: string;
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

export interface SupplementalSubmissionState {
  status: 'idle' | 'submitting' | 'confirmed' | 'uncertain' | 'unavailable' | 'error';
  correlationId?: CorrelationId;
  message?: string;
  error?: ServiceError;
}

export type { CaseCommunication, CaseEvent, GrievanceSummary };
