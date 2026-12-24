import { EvidenceCategory } from '../../types/cipher';
import { IntakeMessage, LocalEvidenceAttachment } from '../domain/types';

/**
 * Pure evidence selectors derived from authoritative CitizenDraftContext state.
 */

export function getUncommittedComposerAttachments(
  attachments: LocalEvidenceAttachment[]
): LocalEvidenceAttachment[] {
  return attachments.filter(
    (att) => att.linkedStatementIds.length === 0 && !att.associatedWithGrievance
  );
}

export function getAttachmentsForStatement(
  attachments: LocalEvidenceAttachment[],
  message: IntakeMessage
): LocalEvidenceAttachment[] {
  const idSet = new Set(message.linkedAttachmentIds || []);
  return attachments.filter(
    (att) => idSet.has(att.localAttachmentId) || att.linkedStatementIds.includes(message.id)
  );
}

export function isSafePlainTextAttachment(
  mimeType: string,
  fileName: string,
  category: EvidenceCategory
): boolean {
  const lowerMime = mimeType.toLowerCase();
  const lowerName = fileName.toLowerCase();
  return (
    category === 'document' &&
    (lowerMime === 'text/plain' || lowerName.endsWith('.txt'))
  );
}

export function getStatementNumbersForAttachment(
  attachment: LocalEvidenceAttachment,
  citizenStatements: IntakeMessage[]
): number[] {
  const linkedSet = new Set(attachment.linkedStatementIds);
  if (attachment.linkedStatementId) {
    linkedSet.add(attachment.linkedStatementId);
  }
  const numbers: number[] = [];
  citizenStatements.forEach((stmt, idx) => {
    if (linkedSet.has(stmt.id) || stmt.linkedAttachmentIds?.includes(attachment.localAttachmentId)) {
      numbers.push(idx + 1);
    }
  });
  return numbers;
}
