import { EvidenceCategory, LanguageCode } from '../../types/cipher';
import {
  DraftContactPreferences,
  InformationProvenance,
  LivingDocumentSectionId,
  LocalAttachmentId,
  LocalDraftId,
} from '../domain/types';

export type LivingDocumentStatus =
  | 'dormant'
  | 'local_draft'
  | 'changes_require_review'
  | 'reviewed_locally';

export interface DocumentStatementAttachmentSummary {
  localAttachmentId: LocalAttachmentId;
  fileName: string;
  sizeLabel: string;
}

export interface DocumentStatementEntry {
  id: string;
  orderNumber: number;
  text: string;
  timestamp: string;
  language: LanguageCode;
  sourceKind: 'text_entry' | 'voice_transcript';
  provenance: InformationProvenance;
  isIncorporated: boolean;
  linkedAttachments: DocumentStatementAttachmentSummary[];
  removedAttachmentNames: string[];
}

export interface DocumentEvidenceEntry {
  localAttachmentId: LocalAttachmentId;
  fileName: string;
  category: EvidenceCategory;
  mimeType: string;
  sizeLabel: string;
  citizenDescription: string;
  previewUrl?: string;
  linkedStatementId?: string;
  linkedStatementNumber?: number;
  linkedStatementNumbers: number[];
  associatedWithGrievance: boolean;
  replacementHistoryCount: number;
  supersededAttachmentNames: string[];
}

export type DocumentReviewRequirementKind =
  | 'missing_narrative'
  | 'unreviewed_statements'
  | 'confirmation_invalidated'
  | 'confirmation_needed'
  | 'submission_unavailable';

export interface DocumentReviewRequirement {
  id: string;
  kind: DocumentReviewRequirementKind;
  count?: number;
}

/**
 * Conceptual Track B integration boundary for future validated backend suggestions.
 * Unused and never populated while backend services remain unverified.
 */
export interface FutureBackendDocumentSuggestion {
  suggestionId: string;
  targetSection: LivingDocumentSectionId;
  proposedText: string;
  sourceStatementIds: string[];
  provenance: 'backend_extracted' | 'suggested_unconfirmed';
  serverDocumentVersion?: string;
}

export interface LivingDocumentProjection {
  localDraftId: LocalDraftId;
  hasContent: boolean;
  status: LivingDocumentStatus;
  narrativeText: string;
  narrativeProvenance: InformationProvenance;
  narrativeUpdatedAt: string | null;
  statements: DocumentStatementEntry[];
  unreviewedStatementCount: number;
  attachments: DocumentEvidenceEntry[];
  contactPreferences: DraftContactPreferences;
  hasContactPreferences: boolean;
  reviewRevision: number;
  isReviewConfirmed: boolean;
  wasConfirmationInvalidated: boolean;
  registrationAvailable: boolean;
  reviewRequirements: DocumentReviewRequirement[];
}
