import { EvidenceCategory, LanguageCode } from '../../types/cipher';
import {
  CorrelationId,
  DraftFieldValue,
  GrievanceDraft,
  IntakeMessage,
  LocalAttachmentId,
  LocalDraftId,
  LocalEvidenceAttachment,
} from './types';

export const MAX_EVIDENCE_FILE_BYTES = 50 * 1024 * 1024;

/**
 * Explicit client-side UX allowlist.
 * Note: SVG (`image/svg+xml`) is intentionally excluded due to active script XSS risks.
 * Authoritative validation and malware scanning remain backend responsibilities.
 */
const ALLOWED_MIME_TYPES = new Set<string>([
  'image/jpeg',
  'image/png',
  'image/webp',
  'image/gif',
  'video/mp4',
  'video/quicktime',
  'video/webm',
  'audio/mpeg',
  'audio/mp3',
  'audio/wav',
  'audio/x-wav',
  'audio/mp4',
  'audio/ogg',
  'audio/webm',
  'application/pdf',
  'application/msword',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  'text/plain',
]);

const ALLOWED_EXTENSION_RE = /\.(jpe?g|png|webp|gif|mp4|mov|webm|mp3|wav|m4a|ogg|pdf|docx?|txt)$/i;

export function createLocalDraftId(): LocalDraftId {
  const token =
    typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
      ? crypto.randomUUID().slice(0, 8).toUpperCase()
      : `${Date.now().toString(36).toUpperCase()}`;
  return `LOCAL-DRAFT-${token}`;
}

export function createLocalAttachmentId(): LocalAttachmentId {
  const token =
    typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
      ? crypto.randomUUID().slice(0, 8).toUpperCase()
      : `${Date.now().toString(36).toUpperCase()}`;
  return `LOCAL-FILE-${token}`;
}

export function createCorrelationId(): CorrelationId {
  const token =
    typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
      ? crypto.randomUUID()
      : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
  return `CORR-${token}`;
}

export function emptyField(): DraftFieldValue {
  return {
    value: '',
    provenance: 'unknown',
  };
}

export function createEmptyDraft(language: LanguageCode = 'en'): GrievanceDraft {
  return {
    localDraftId: createLocalDraftId(),
    stage: 'draft',
    lastUpdatedAt: null,
    selectedMethod: 'text',
    category: emptyField(),
    location: emptyField(),
    incidentDate: emptyField(),
    incidentTime: emptyField(),
    description: emptyField(),
    additionalInfo: emptyField(),
    contactPreferences: {
      sms: false,
      whatsapp: false,
      email: false,
      phone: '',
      emailAddress: '',
      preferredLanguage: language,
    },
  };
}

export function hasUserEnteredDraftContent(draft: GrievanceDraft): boolean {
  return Boolean(
    draft.description.value.trim() ||
      draft.location.value.trim() ||
      draft.incidentDate.value.trim() ||
      draft.incidentTime.value.trim() ||
      draft.additionalInfo.value.trim() ||
      draft.category.value.trim()
  );
}

export function hasUserEnteredContactPreferences(draft: GrievanceDraft): boolean {
  const { phone, emailAddress, sms, whatsapp, email } = draft.contactPreferences;
  return Boolean(phone.trim() || emailAddress.trim() || sms || whatsapp || email);
}

export function inferEvidenceCategory(mimeType: string, fileName: string): EvidenceCategory {
  const lowerMime = mimeType.toLowerCase();
  const lowerName = fileName.toLowerCase();
  if (lowerMime.startsWith('image/')) return 'photo';
  if (lowerMime.startsWith('video/')) return 'video';
  if (lowerMime.startsWith('audio/')) return 'audio';
  if (lowerMime === 'application/pdf' || lowerName.endsWith('.pdf')) return 'pdf';
  return 'document';
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${Math.max(1, Math.round(kb))} KB`;
  return `${(kb / 1024).toFixed(1)} MB`;
}

export function validateEvidenceFile(file: File): string | null {
  if (file.size <= 0) {
    return `"${file.name}" appears to be empty (0 bytes).`;
  }
  if (file.size > MAX_EVIDENCE_FILE_BYTES) {
    return `"${file.name}" exceeds the 50 MB local per-file limit.`;
  }

  const lowerMime = (file.type || '').toLowerCase();
  const lowerName = file.name.toLowerCase();
  if (lowerMime === 'image/svg+xml' || lowerName.endsWith('.svg')) {
    return `"${file.name}" (SVG) is not permitted. Please select a raster image (JPG, PNG, WEBP, GIF) or document.`;
  }

  const mimeAllowed = lowerMime !== '' && ALLOWED_MIME_TYPES.has(lowerMime);
  const extAllowed = ALLOWED_EXTENSION_RE.test(lowerName);
  if (!mimeAllowed && !extAllowed) {
    return `"${file.name}" is not a supported file format (JPG, PNG, WEBP, GIF, MP4, MOV, WEBM, MP3, WAV, M4A, OGG, PDF, DOC, DOCX, TXT).`;
  }

  return null;
}

/**
 * Generates a clearly marked local-only draft summary text file.
 * Never presents a draft as an official CIPHER registration receipt.
 */
export function buildUnregisteredDraftExportText(
  draft: GrievanceDraft,
  attachments: LocalEvidenceAttachment[],
  messages: IntakeMessage[] = [],
  reviewStatusLabel?: string
): string {
  const citizenStatements = messages.filter((m) => m.sender === 'citizen');

  const lines = [
    '====================================================================',
    'UNREGISTERED GRIEVANCE DRAFT — NOT AN OFFICIAL REGISTRATION RECEIPT OR FIR',
    'CIPHER Citizen Portal (Local Browser Draft Only)',
    '====================================================================',
    '',
    `Local Draft ID      : ${draft.localDraftId}`,
    `Last Updated        : ${draft.lastUpdatedAt ?? 'Not yet modified'}`,
    `Local Review Status : ${reviewStatusLabel || 'Local draft — confirmation not yet recorded'}`,
    `Submission Status   : NOT SUBMITTED / UNREGISTERED`,
    '',
    '--- CITIZEN-AUTHORED REPORT FIELDS ---',
    `Location            : ${draft.location.value || 'Not provided'}`,
    `Incident Date       : ${draft.incidentDate.value || 'Not provided'}`,
    `Incident Time       : ${draft.incidentTime.value || 'Not provided'}`,
    `Description         : ${draft.description.value || 'Not provided'}`,
    `Additional Info     : ${draft.additionalInfo.value || 'Not provided'}`,
    '',
    `--- CITIZEN SOURCE STATEMENTS (CHRONOLOGICAL: ${citizenStatements.length}) ---`,
  ];

  if (citizenStatements.length > 0) {
    citizenStatements.forEach((stmt, idx) => {
      const srcTag =
        stmt.sourceKind === 'voice_transcript'
          ? `voice (${stmt.provenance})`
          : 'text';
      lines.push(
        `  ${idx + 1}. [${stmt.timestamp} | ${stmt.language} | ${srcTag}] ${stmt.text}`
      );
    });
  } else {
    lines.push('  No separate chronological statements recorded.');
  }

  lines.push(
    '',
    `--- LOCALLY SELECTED FILES (NOT UPLOADED: ${attachments.length}) ---`
  );

  if (attachments.length > 0) {
    attachments.forEach((att, idx) => {
      const statementNums = citizenStatements
        .map((s, sIdx) =>
          att.linkedStatementIds.includes(s.id) ||
          s.linkedAttachmentIds?.includes(att.localAttachmentId)
            ? sIdx + 1
            : null
        )
        .filter((n): n is number => n !== null);
      const assocTag =
        statementNums.length > 0
          ? `linked to statement ${statementNums.map((n) => `#${n}`).join(', ')}`
          : att.associatedWithGrievance
          ? 'associated with grievance'
          : 'staged in draft';
      lines.push(
        `  ${idx + 1}. ${att.fileName} (${att.sizeLabel}, ${att.mimeType || 'unknown type'}, ${assocTag}, NOT UPLOADED)${
          att.citizenDescription.trim() ? ` — Note: ${att.citizenDescription.trim()}` : ''
        }`
      );
    });
  } else {
    lines.push('  No local files selected.');
  }

  lines.push(
    '',
    'IMPORTANT NOTICE:',
    'This file is a personal local draft export only. It has NOT been',
    'transmitted to or registered by CIPHER or any police/grievance desk,',
    'and does NOT constitute an official acknowledgement, receipt, or FIR.',
    '===================================================================='
  );

  return lines.join('\n');
}
