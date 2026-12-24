import {
  GrievanceDraft,
  IntakeMessage,
  LocalEvidenceAttachment,
} from '../domain/types';
import {
  ConfirmedReviewSnapshot,
  LocalSnapshotId,
  RegistrationEligibilityResult,
} from './registrationTypes';

export function createLocalSnapshotId(): LocalSnapshotId {
  const token =
    typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
      ? crypto.randomUUID().slice(0, 8).toUpperCase()
      : `${Date.now().toString(36).toUpperCase()}`;
  return `LOCAL-SNAP-${token}`;
}

interface BuildSnapshotInput {
  draft: GrievanceDraft;
  reviewRevision: number;
  citizenStatements: IntakeMessage[];
  incorporatedMessageIds: string[];
  attachments: LocalEvidenceAttachment[];
}

/**
 * Produces an immutable clone of genuine citizen-authored data and attachment
 * references for explicit review confirmation binding.
 */
export function buildImmutableReviewSnapshot({
  draft,
  reviewRevision,
  citizenStatements,
  incorporatedMessageIds,
  attachments,
}: BuildSnapshotInput): ConfirmedReviewSnapshot {
  const incorporatedSet = new Set(incorporatedMessageIds);

  const statements = citizenStatements.map((stmt, idx) =>
    Object.freeze({
      id: stmt.id,
      orderNumber: idx + 1,
      text: stmt.text,
      timestamp: stmt.timestamp,
      language: stmt.language,
      sourceKind: (stmt.sourceKind === 'voice_transcript' ? 'voice_transcript' : 'text_entry') as
        | 'text_entry'
        | 'voice_transcript',
      provenance: stmt.provenance,
      isIncorporated: incorporatedSet.has(stmt.id),
      linkedAttachmentIds: Object.freeze([...(stmt.linkedAttachmentIds || [])]),
    })
  );

  const evidence = attachments.map((att) =>
    Object.freeze({
      localAttachmentId: att.localAttachmentId,
      fileName: att.fileName,
      mimeType: att.mimeType,
      sizeBytes: att.sizeBytes,
      sizeLabel: att.sizeLabel,
      citizenDescription: att.citizenDescription,
      linkedStatementIds: Object.freeze([...att.linkedStatementIds]),
      associatedWithGrievance: att.associatedWithGrievance,
      transferState: att.transferState,
      processingState: att.processingState,
      serverEvidenceId: att.serverEvidenceId,
    })
  );

  return Object.freeze({
    snapshotId: createLocalSnapshotId(),
    localDraftId: draft.localDraftId,
    reviewRevision,
    createdAt: new Date().toISOString(),
    narrativeText: draft.description.value,
    narrativeProvenance: draft.description.provenance,
    statements: Object.freeze(statements),
    evidence: Object.freeze(evidence),
    contactPreferences: Object.freeze({ ...draft.contactPreferences }),
  });
}

interface EvaluateEligibilityInput {
  draft: GrievanceDraft;
  reviewRevision: number;
  isReviewConfirmed: boolean;
  confirmedSnapshot: ConfirmedReviewSnapshot | null;
  registrationAvailable: boolean;
  isTransactionBusy: boolean;
  hasUnresolvedUncertainAttempt: boolean;
  citizenStatementsCount: number;
  attachmentsCount: number;
}

/**
 * Authoritative client-side transaction boundary preventing stale snapshots,
 * unconfirmed drafts, duplicate dispatches, or uncertain-outcome retries.
 */
export function evaluateRegistrationEligibility({
  draft,
  reviewRevision,
  isReviewConfirmed,
  confirmedSnapshot,
  registrationAvailable,
  isTransactionBusy,
  hasUnresolvedUncertainAttempt,
  citizenStatementsCount,
  attachmentsCount,
}: EvaluateEligibilityInput): RegistrationEligibilityResult {
  const reasons: string[] = [];

  const hasAnyContent =
    draft.description.value.trim().length > 0 ||
    citizenStatementsCount > 0 ||
    attachmentsCount > 0;

  if (!hasAnyContent) {
    reasons.push('empty_draft');
  }
  if (!isReviewConfirmed || !confirmedSnapshot) {
    reasons.push('missing_confirmation');
  } else {
    if (confirmedSnapshot.localDraftId !== draft.localDraftId) {
      reasons.push('draft_mismatch');
    }
    if (confirmedSnapshot.reviewRevision !== reviewRevision) {
      reasons.push('stale_revision');
    }
  }
  if (!registrationAvailable) {
    reasons.push('registration_unavailable');
  }
  if (isTransactionBusy) {
    reasons.push('transaction_in_flight');
  }
  if (hasUnresolvedUncertainAttempt) {
    reasons.push('unresolved_uncertain_attempt');
  }

  return {
    eligible: reasons.length === 0,
    reasons,
  };
}
