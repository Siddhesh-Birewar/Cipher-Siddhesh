import { EvidenceCategory } from '../../../types/cipher';
import { formatFileSize, inferEvidenceCategory } from '../../domain/validation';
import { isSafeAuthorizedMediaUrl } from '../caseValidation';
import {
  CitizenCaseResolution,
  ResolutionAllowedAction,
  ResolutionAllowedActionKind,
  ResolutionAppealRecord,
  ResolutionDecision,
  ResolutionDocument,
  ResolutionFeedbackRecord,
  ResolutionObligation,
  ResolutionRecordedAction,
  ResolutionReopeningRecord,
} from './resolutionTypes';

const RESERVED_LOCAL_PREFIX_RE = /^(LOCAL-|CORR-|REG-ATTEMPT-|LOCAL-SNAP-|RES-ATTEMPT-)/i;
const CONTROL_CHAR_RE = /[\u0000-\u001F\u007F]/;
const ALLOWED_PLAIN_TEXT_CONTROL_RE = /[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/;
const EMBEDDED_SCRIPT_RE = /<\s*script\b|<\s*iframe\b|javascript:/i;

const ALLOWED_RESOLUTION_ACTIONS = new Set<ResolutionAllowedActionKind>([
  'view_resolution_document',
  'download_resolution_document',
  'provide_feedback',
  'acknowledge_receipt',
  'request_clarification',
  'submit_appeal',
  'request_reopening',
  'provide_supplemental_information',
  'view_followup_record',
]);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isSafeText(value: unknown, allowNewlines = false): value is string {
  if (typeof value !== 'string') return false;
  const ctrl = allowNewlines ? ALLOWED_PLAIN_TEXT_CONTROL_RE : CONTROL_CHAR_RE;
  return !ctrl.test(value) && !EMBEDDED_SCRIPT_RE.test(value);
}

function isNonEmptySafeId(value: unknown): value is string {
  return (
    typeof value === 'string' &&
    value.trim().length > 0 &&
    !CONTROL_CHAR_RE.test(value) &&
    !EMBEDDED_SCRIPT_RE.test(value) &&
    !RESERVED_LOCAL_PREFIX_RE.test(value.trim())
  );
}

function normalizeOptionalText(value: unknown, allowNewlines = false): string | null {
  if (!isSafeText(value, allowNewlines)) return null;
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
}

function normalizeOptionalValidTimestamp(value: unknown): string | null {
  if (!isSafeText(value)) return null;
  const trimmed = value.trim();
  if (!trimmed || Number.isNaN(Date.parse(trimmed))) return null;
  return trimmed;
}

/**
 * Validates resolution document URLs using strict origin checks plus explicit expiration checks.
 */
export function isSafeResolutionDocumentUrl(
  url: unknown,
  urlExpiresAt?: string | null,
  approvedOrigins?: ReadonlySet<string>
): url is string {
  if (!isSafeAuthorizedMediaUrl(url, approvedOrigins)) return false;
  if (urlExpiresAt) {
    const expiryMs = Date.parse(urlExpiresAt);
    if (Number.isNaN(expiryMs) || expiryMs <= Date.now()) {
      return false;
    }
  }
  return true;
}

export function validateResolutionAllowedActionsPayload(
  raw: unknown
): ResolutionAllowedAction[] {
  if (!Array.isArray(raw)) return [];
  const valid: ResolutionAllowedAction[] = [];

  for (const item of raw) {
    if (!isRecord(item) || typeof item.kind !== 'string') continue;
    if (!ALLOWED_RESOLUTION_ACTIONS.has(item.kind as ResolutionAllowedActionKind)) continue;
    valid.push({
      kind: item.kind as ResolutionAllowedActionKind,
      label: normalizeOptionalText(item.label) ?? undefined,
      targetDecisionId: isNonEmptySafeId(item.targetDecisionId)
        ? item.targetDecisionId.trim()
        : undefined,
      targetDecisionVersion: normalizeOptionalText(item.targetDecisionVersion) ?? undefined,
      policyDisclosure: normalizeOptionalText(item.policyDisclosure, true) ?? undefined,
      deadlineAt: normalizeOptionalValidTimestamp(item.deadlineAt),
      requiresConfirmation:
        typeof item.requiresConfirmation === 'boolean' ? item.requiresConfirmation : undefined,
      allowAttachments:
        typeof item.allowAttachments === 'boolean' ? item.allowAttachments : undefined,
      requiredDeclarationText: normalizeOptionalText(item.requiredDeclarationText, true),
    });
  }

  return valid;
}

function validateRecordedAction(raw: unknown): ResolutionRecordedAction | null {
  if (!isRecord(raw) || !isNonEmptySafeId(raw.actionId)) return null;
  const title = normalizeOptionalText(raw.title);
  if (!title) return null;
  return {
    actionId: raw.actionId.trim(),
    title,
    description: normalizeOptionalText(raw.description, true),
    department: normalizeOptionalText(raw.department),
    recordedAt: normalizeOptionalValidTimestamp(raw.recordedAt),
    status: normalizeOptionalText(raw.status),
    documentId: isNonEmptySafeId(raw.documentId) ? raw.documentId.trim() : null,
  };
}

function validateObligation(raw: unknown): ResolutionObligation | null {
  if (!isRecord(raw) || !isNonEmptySafeId(raw.obligationId)) return null;
  const title = normalizeOptionalText(raw.title);
  const explanation = normalizeOptionalText(raw.explanation, true);
  if (!title || !explanation) return null;
  const status =
    raw.status === 'pending' || raw.status === 'completed' ? raw.status : 'unknown';

  return {
    obligationId: raw.obligationId.trim(),
    title,
    explanation,
    authority: normalizeOptionalText(raw.authority),
    dueAt: normalizeOptionalValidTimestamp(raw.dueAt),
    submissionMethod: normalizeOptionalText(raw.submissionMethod),
    consequenceNote: normalizeOptionalText(raw.consequenceNote, true),
    status,
  };
}

export function validateResolutionDocumentPayload(
  raw: unknown,
  expectedCaseReference: string,
  expectedResolutionId?: string,
  approvedOrigins?: ReadonlySet<string>
): ResolutionDocument | null {
  if (!isRecord(raw) || !isNonEmptySafeId(raw.documentId)) return null;
  if (!isNonEmptySafeId(raw.caseReference) || raw.caseReference.trim() !== expectedCaseReference.trim()) {
    return null;
  }
  if (!isNonEmptySafeId(raw.resolutionId)) return null;
  if (expectedResolutionId && raw.resolutionId.trim() !== expectedResolutionId.trim()) {
    return null;
  }
  const fileName = normalizeOptionalText(raw.fileName);
  const title = normalizeOptionalText(raw.title) ?? fileName;
  if (!fileName || !title) return null;

  const mimeType = normalizeOptionalText(raw.mimeType) ?? 'application/octet-stream';
  const validCategories: EvidenceCategory[] = ['photo', 'video', 'audio', 'pdf', 'document'];
  const category =
    typeof raw.category === 'string' && validCategories.includes(raw.category as EvidenceCategory)
      ? (raw.category as EvidenceCategory)
      : inferEvidenceCategory(mimeType, fileName);

  const sizeBytes =
    typeof raw.sizeBytes === 'number' && Number.isFinite(raw.sizeBytes) && raw.sizeBytes >= 0
      ? raw.sizeBytes
      : null;
  const sizeLabel =
    normalizeOptionalText(raw.sizeLabel) ?? (sizeBytes !== null ? formatFileSize(sizeBytes) : null);
  const urlExpiresAt = normalizeOptionalValidTimestamp(raw.urlExpiresAt);

  return {
    documentId: raw.documentId.trim(),
    caseReference: raw.caseReference.trim(),
    resolutionId: raw.resolutionId.trim(),
    decisionVersion: normalizeOptionalText(raw.decisionVersion),
    title,
    fileName,
    category,
    mimeType,
    sizeBytes,
    sizeLabel,
    issuedAt: normalizeOptionalValidTimestamp(raw.issuedAt),
    authorizedPreviewUrl: isSafeResolutionDocumentUrl(
      raw.authorizedPreviewUrl,
      urlExpiresAt,
      approvedOrigins
    )
      ? raw.authorizedPreviewUrl.trim()
      : undefined,
    authorizedDownloadUrl: isSafeResolutionDocumentUrl(
      raw.authorizedDownloadUrl,
      urlExpiresAt,
      approvedOrigins
    )
      ? raw.authorizedDownloadUrl.trim()
      : undefined,
    urlExpiresAt,
    signatureMetadata: normalizeOptionalText(raw.signatureMetadata),
  };
}

export function validateResolutionDecisionPayload(
  raw: unknown,
  expectedCaseReference: string,
  expectedResolutionId?: string
): ResolutionDecision | null {
  if (!isRecord(raw) || !isNonEmptySafeId(raw.decisionId) || !isNonEmptySafeId(raw.resolutionId)) {
    return null;
  }
  if (!isNonEmptySafeId(raw.caseReference) || raw.caseReference.trim() !== expectedCaseReference.trim()) {
    return null;
  }
  if (expectedResolutionId && raw.resolutionId.trim() !== expectedResolutionId.trim()) {
    return null;
  }
  const version = normalizeOptionalText(raw.version);
  const decisionStatement = normalizeOptionalText(raw.decisionStatement, true);
  if (!version || !decisionStatement) return null;

  const recordedActions: ResolutionRecordedAction[] = [];
  if (Array.isArray(raw.recordedActions)) {
    for (const item of raw.recordedActions) {
      const parsed = validateRecordedAction(item);
      if (parsed) recordedActions.push(parsed);
    }
  }

  const obligations: ResolutionObligation[] = [];
  if (Array.isArray(raw.obligations)) {
    for (const item of raw.obligations) {
      const parsed = validateObligation(item);
      if (parsed) obligations.push(parsed);
    }
  }

  const policyReferences: string[] = [];
  if (Array.isArray(raw.policyReferences)) {
    for (const ref of raw.policyReferences) {
      const cleaned = normalizeOptionalText(ref);
      if (cleaned) policyReferences.push(cleaned);
    }
  }

  return {
    decisionId: raw.decisionId.trim(),
    resolutionId: raw.resolutionId.trim(),
    caseReference: raw.caseReference.trim(),
    version,
    isCurrent: typeof raw.isCurrent === 'boolean' ? raw.isCurrent : true,
    supersessionNote: normalizeOptionalText(raw.supersessionNote, true),
    supersedesDecisionId: isNonEmptySafeId(raw.supersedesDecisionId)
      ? raw.supersedesDecisionId.trim()
      : null,
    outcomeTitle: normalizeOptionalText(raw.outcomeTitle),
    outcomeCode: normalizeOptionalText(raw.outcomeCode),
    decisionStatement,
    reasoning: normalizeOptionalText(raw.reasoning, true),
    issuingAuthority: normalizeOptionalText(raw.issuingAuthority),
    issuedAt: normalizeOptionalValidTimestamp(raw.issuedAt),
    effectiveAt: normalizeOptionalValidTimestamp(raw.effectiveAt),
    officialDecisionRef: isNonEmptySafeId(raw.officialDecisionRef)
      ? raw.officialDecisionRef.trim()
      : null,
    relatedEventId: isNonEmptySafeId(raw.relatedEventId) ? raw.relatedEventId.trim() : null,
    recordedActions,
    obligations,
    policyReferences,
  };
}

export function validateResolutionPayload(
  raw: unknown,
  expectedCaseReference: string,
  approvedOrigins?: ReadonlySet<string>
): CitizenCaseResolution | null {
  if (!isRecord(raw) || !isNonEmptySafeId(raw.resolutionId)) return null;
  if (!isNonEmptySafeId(raw.caseReference) || raw.caseReference.trim() !== expectedCaseReference.trim()) {
    return null;
  }
  const resolutionId = raw.resolutionId.trim();
  const currentDecision = validateResolutionDecisionPayload(
    raw.currentDecision,
    expectedCaseReference,
    resolutionId
  );
  if (!currentDecision) return null;

  const historicalDecisions: ResolutionDecision[] = [];
  if (Array.isArray(raw.historicalDecisions)) {
    for (const item of raw.historicalDecisions) {
      const parsed = validateResolutionDecisionPayload(item, expectedCaseReference, resolutionId);
      if (parsed) historicalDecisions.push({ ...parsed, isCurrent: false });
    }
  }

  const documents: ResolutionDocument[] = [];
  if (Array.isArray(raw.documents)) {
    for (const doc of raw.documents) {
      const parsed = validateResolutionDocumentPayload(
        doc,
        expectedCaseReference,
        resolutionId,
        approvedOrigins
      );
      if (parsed) documents.push(parsed);
    }
  }

  return {
    resolutionId,
    caseReference: raw.caseReference.trim(),
    currentDecision,
    historicalDecisions: Array.isArray(raw.historicalDecisions) ? historicalDecisions : undefined,
    documents: Array.isArray(raw.documents) ? documents : undefined,
    allowedActions: Array.isArray(raw.allowedActions)
      ? validateResolutionAllowedActionsPayload(raw.allowedActions)
      : undefined,
  };
}

export function validateResolutionHistoryPayload(
  raw: unknown,
  expectedCaseReference: string,
  expectedResolutionId?: string
): ResolutionDecision[] | null {
  if (!Array.isArray(raw)) return null;
  const result: ResolutionDecision[] = [];
  for (const item of raw) {
    const parsed = validateResolutionDecisionPayload(
      item,
      expectedCaseReference,
      expectedResolutionId
    );
    if (!parsed) return null;
    result.push(parsed);
  }
  return result;
}

export function validateFeedbackRecordPayload(
  raw: unknown,
  expectedCaseReference: string
): ResolutionFeedbackRecord | null {
  if (!isRecord(raw) || !isNonEmptySafeId(raw.feedbackId) || !isNonEmptySafeId(raw.decisionId)) {
    return null;
  }
  if (!isNonEmptySafeId(raw.caseReference) || raw.caseReference.trim() !== expectedCaseReference.trim()) {
    return null;
  }
  const submittedAt = normalizeOptionalValidTimestamp(raw.submittedAt);
  if (!submittedAt) return null;
  return {
    feedbackId: raw.feedbackId.trim(),
    caseReference: raw.caseReference.trim(),
    decisionId: raw.decisionId.trim(),
    decisionVersion: normalizeOptionalText(raw.decisionVersion),
    ratingLabel: normalizeOptionalText(raw.ratingLabel),
    comment: normalizeOptionalText(raw.comment, true),
    submittedAt,
    status: normalizeOptionalText(raw.status),
  };
}

export function validateAppealRecordPayload(
  raw: unknown,
  expectedCaseReference: string
): ResolutionAppealRecord | null {
  if (
    !isRecord(raw) ||
    !isNonEmptySafeId(raw.appealId) ||
    !isNonEmptySafeId(raw.targetDecisionId)
  ) {
    return null;
  }
  if (!isNonEmptySafeId(raw.caseReference) || raw.caseReference.trim() !== expectedCaseReference.trim()) {
    return null;
  }
  const groundsSummary = normalizeOptionalText(raw.groundsSummary, true);
  const status = normalizeOptionalText(raw.status);
  const submittedAt = normalizeOptionalValidTimestamp(raw.submittedAt);
  if (!groundsSummary || !status || !submittedAt) return null;

  return {
    appealId: raw.appealId.trim(),
    officialAppealRef: isNonEmptySafeId(raw.officialAppealRef) ? raw.officialAppealRef.trim() : null,
    caseReference: raw.caseReference.trim(),
    targetDecisionId: raw.targetDecisionId.trim(),
    targetDecisionVersion: normalizeOptionalText(raw.targetDecisionVersion),
    groundsSummary,
    status,
    submittedAt,
    decisionOutcomeNote: normalizeOptionalText(raw.decisionOutcomeNote, true),
  };
}

export function validateReopeningRecordPayload(
  raw: unknown,
  expectedCaseReference: string
): ResolutionReopeningRecord | null {
  if (
    !isRecord(raw) ||
    !isNonEmptySafeId(raw.reopeningId) ||
    !isNonEmptySafeId(raw.targetDecisionId)
  ) {
    return null;
  }
  if (!isNonEmptySafeId(raw.caseReference) || raw.caseReference.trim() !== expectedCaseReference.trim()) {
    return null;
  }
  const reasonSummary = normalizeOptionalText(raw.reasonSummary, true);
  const status = normalizeOptionalText(raw.status);
  const submittedAt = normalizeOptionalValidTimestamp(raw.submittedAt);
  if (!reasonSummary || !status || !submittedAt) return null;

  return {
    reopeningId: raw.reopeningId.trim(),
    officialRequestRef: isNonEmptySafeId(raw.officialRequestRef)
      ? raw.officialRequestRef.trim()
      : null,
    caseReference: raw.caseReference.trim(),
    targetDecisionId: raw.targetDecisionId.trim(),
    targetDecisionVersion: normalizeOptionalText(raw.targetDecisionVersion),
    reasonSummary,
    status,
    submittedAt,
    outcomeNote: normalizeOptionalText(raw.outcomeNote, true),
  };
}
