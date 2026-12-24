import {
  GrievanceDraft,
  IntakeMessage,
  LocalEvidenceAttachment,
} from '../domain/types';
import { getStatementNumbersForAttachment } from '../evidence/evidenceSelectors';
import { hasUserEnteredContactPreferences } from '../domain/validation';
import {
  DocumentEvidenceEntry,
  DocumentReviewRequirement,
  DocumentStatementEntry,
  LivingDocumentProjection,
  LivingDocumentStatus,
} from './documentTypes';

interface DeriveProjectionInput {
  draft: GrievanceDraft;
  citizenStatements: IntakeMessage[];
  unreviewedStatements: IntakeMessage[];
  incorporatedMessageIds: string[];
  attachments: LocalEvidenceAttachment[];
  reviewRevision: number;
  isReviewConfirmed: boolean;
  wasConfirmationInvalidated: boolean;
  registrationAvailable: boolean;
}

/**
 * Pure projection mapping authoritative CitizenDraftContext state into the
 * structured Living Document view model without duplicating File blobs or IDs.
 */
export function deriveLivingDocumentProjection({
  draft,
  citizenStatements,
  unreviewedStatements,
  incorporatedMessageIds,
  attachments,
  reviewRevision,
  isReviewConfirmed,
  wasConfirmationInvalidated,
  registrationAvailable,
}: DeriveProjectionInput): LivingDocumentProjection {
  const trimmedNarrative = draft.description.value.trim();
  const hasNarrative = trimmedNarrative.length > 0;
  const hasContactPreferences = hasUserEnteredContactPreferences(draft);
  const hasContent =
    hasNarrative ||
    citizenStatements.length > 0 ||
    attachments.length > 0 ||
    hasContactPreferences;

  const incorporatedSet = new Set(incorporatedMessageIds);
  const attachmentsById = new Map(
    attachments.map((att) => [att.localAttachmentId, att])
  );

  const statements: DocumentStatementEntry[] = citizenStatements.map((stmt, idx) => {
    const idSet = new Set(stmt.linkedAttachmentIds || []);
    attachments.forEach((att) => {
      if (att.linkedStatementIds.includes(stmt.id) || att.linkedStatementId === stmt.id) {
        idSet.add(att.localAttachmentId);
      }
    });
    const linkedAttachments = Array.from(idSet)
      .map((id) => attachmentsById.get(id))
      .filter((att): att is LocalEvidenceAttachment => Boolean(att))
      .map((att) => ({
        localAttachmentId: att.localAttachmentId,
        fileName: att.fileName,
        sizeLabel: att.sizeLabel,
      }));

    return {
      id: stmt.id,
      orderNumber: idx + 1,
      text: stmt.text,
      timestamp: stmt.timestamp,
      language: stmt.language,
      sourceKind: stmt.sourceKind === 'voice_transcript' ? 'voice_transcript' : 'text_entry',
      provenance: stmt.provenance,
      isIncorporated: incorporatedSet.has(stmt.id),
      linkedAttachments,
      removedAttachmentNames: stmt.removedAttachmentNames || [],
    };
  });

  const evidenceEntries: DocumentEvidenceEntry[] = attachments.map((att) => {
    const linkedStatementNumbers = getStatementNumbersForAttachment(att, citizenStatements);
    return {
      localAttachmentId: att.localAttachmentId,
      fileName: att.fileName,
      category: att.category,
      mimeType: att.mimeType,
      sizeLabel: att.sizeLabel,
      citizenDescription: att.citizenDescription,
      previewUrl: att.previewUrl,
      linkedStatementId: att.linkedStatementId,
      linkedStatementNumber: linkedStatementNumbers[0],
      linkedStatementNumbers,
      associatedWithGrievance: att.associatedWithGrievance,
      replacementHistoryCount: att.replacementHistory?.length || 0,
      supersededAttachmentNames: att.supersededAttachmentNames || [],
    };
  });

  const unreviewedStatementCount = unreviewedStatements.length;
  let status: LivingDocumentStatus = 'dormant';
  if (hasContent) {
    if (isReviewConfirmed && unreviewedStatementCount === 0) {
      status = 'reviewed_locally';
    } else if (wasConfirmationInvalidated || unreviewedStatementCount > 0) {
      status = 'changes_require_review';
    } else {
      status = 'local_draft';
    }
  }

  const reviewRequirements: DocumentReviewRequirement[] = [];
  if (hasContent) {
    if (!hasNarrative) {
      reviewRequirements.push({ id: 'req-missing-narrative', kind: 'missing_narrative' });
    }
    if (unreviewedStatementCount > 0) {
      reviewRequirements.push({
        id: 'req-unreviewed-statements',
        kind: 'unreviewed_statements',
        count: unreviewedStatementCount,
      });
    }
    if (wasConfirmationInvalidated && !isReviewConfirmed) {
      reviewRequirements.push({
        id: 'req-confirmation-invalidated',
        kind: 'confirmation_invalidated',
      });
    } else if (!isReviewConfirmed) {
      reviewRequirements.push({
        id: 'req-confirmation-needed',
        kind: 'confirmation_needed',
      });
    }
    if (!registrationAvailable) {
      reviewRequirements.push({
        id: 'req-submission-unavailable',
        kind: 'submission_unavailable',
      });
    }
  }

  return {
    localDraftId: draft.localDraftId,
    hasContent,
    status,
    narrativeText: draft.description.value,
    narrativeProvenance: draft.description.provenance,
    narrativeUpdatedAt: draft.description.updatedAt ?? null,
    statements,
    unreviewedStatementCount,
    attachments: evidenceEntries,
    contactPreferences: draft.contactPreferences,
    hasContactPreferences,
    reviewRevision,
    isReviewConfirmed,
    wasConfirmationInvalidated,
    registrationAvailable,
    reviewRequirements,
  };
}
