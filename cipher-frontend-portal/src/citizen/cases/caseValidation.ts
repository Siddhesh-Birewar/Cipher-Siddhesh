import { EvidenceCategory } from '../../types/cipher';
import {
  CaseCommunication,
  CaseEvent,
  GrievanceSummary,
} from '../domain/types';
import { formatFileSize, inferEvidenceCategory } from '../domain/validation';
import {
  CaseWorkspaceDetail,
  CitizenCaseAllowedAction,
  CitizenCaseAllowedActionKind,
  CitizenCaseInformationRequest,
  RegisteredCaseEvidence,
} from './caseTypes';

export const MAX_CASE_REFERENCE_LENGTH = 96;

export type CaseReferenceInvalidReason =
  | 'empty'
  | 'malformed_encoding'
  | 'too_long'
  | 'invalid_chars'
  | 'local_draft_id';

export type CaseReferenceParseResult =
  | { valid: true; referenceId: string }
  | { valid: false; reason: CaseReferenceInvalidReason };

const ALLOWED_ACTION_KINDS = new Set<CitizenCaseAllowedActionKind>([
  'respond_to_information_request',
  'send_supplemental_communication',
  'attach_supplemental_evidence',
  'refresh_case',
]);

const RESERVED_LOCAL_PREFIX_RE = /^(LOCAL-|CORR-|REG-ATTEMPT-|LOCAL-SNAP-)/i;
const SAFE_REFERENCE_CHARS_RE = /^[A-Za-z0-9._:-]+$/;
const CONTROL_CHAR_RE = /[\u0000-\u001F\u007F]/;
const EMBEDDED_SCRIPT_RE = /<\s*script\b|<\s*iframe\b|javascript:/i;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isSafeString(value: unknown): value is string {
  return (
    typeof value === 'string' &&
    !CONTROL_CHAR_RE.test(value) &&
    !EMBEDDED_SCRIPT_RE.test(value)
  );
}

function isNonEmptySafeString(value: unknown): value is string {
  return isSafeString(value) && value.trim().length > 0;
}

function normalizeOptionalSafeString(value: unknown): string | null {
  if (!isNonEmptySafeString(value)) return null;
  return value.trim();
}

/**
 * Safely decodes and validates a route grievance reference segment.
 * Rejects malformed percent-encoding, oversized strings, path traversal/control characters,
 * and local browser draft/correlation identifiers.
 */
export function parseCaseReferenceParam(rawSegment: string): CaseReferenceParseResult {
  let decoded: string;
  try {
    decoded = decodeURIComponent(rawSegment);
  } catch {
    return { valid: false, reason: 'malformed_encoding' };
  }

  const trimmed = decoded.trim();
  if (!trimmed) {
    return { valid: false, reason: 'empty' };
  }
  if (trimmed.length > MAX_CASE_REFERENCE_LENGTH) {
    return { valid: false, reason: 'too_long' };
  }
  if (RESERVED_LOCAL_PREFIX_RE.test(trimmed)) {
    return { valid: false, reason: 'local_draft_id' };
  }
  if (
    trimmed.includes('..') ||
    trimmed.includes('/') ||
    trimmed.includes('\\') ||
    CONTROL_CHAR_RE.test(trimmed) ||
    !SAFE_REFERENCE_CHARS_RE.test(trimmed)
  ) {
    return { valid: false, reason: 'invalid_chars' };
  }

  return { valid: true, referenceId: trimmed };
}

/**
 * Permits only same-origin relative URLs or explicitly approved HTTPS origins,
 * rejecting protocol-relative URLs, embedded credentials, and unsafe schemes.
 */
export function isSafeAuthorizedMediaUrl(
  url: unknown,
  approvedOrigins?: ReadonlySet<string>
): url is string {
  if (!isNonEmptySafeString(url)) return false;
  const trimmed = url.trim();
  if (trimmed.startsWith('/')) {
    return !trimmed.startsWith('//') && !trimmed.startsWith('/\\');
  }
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol !== 'https:') return false;
    if (parsed.username || parsed.password) return false;
    if (approvedOrigins && approvedOrigins.size > 0) {
      return approvedOrigins.has(parsed.origin);
    }
    if (typeof window !== 'undefined' && window.location?.origin) {
      return parsed.origin === window.location.origin;
    }
    return false;
  } catch {
    return false;
  }
}

export function validateGrievanceSummaryPayload(raw: unknown): GrievanceSummary | null {
  if (!isRecord(raw)) return null;
  if (!isNonEmptySafeString(raw.referenceId) || RESERVED_LOCAL_PREFIX_RE.test(raw.referenceId.trim())) {
    return null;
  }
  if (!isNonEmptySafeString(raw.submittedAt) || !isNonEmptySafeString(raw.status) || !isNonEmptySafeString(raw.summaryText)) {
    return null;
  }

  return {
    referenceId: raw.referenceId.trim(),
    submittedAt: raw.submittedAt.trim(),
    status: raw.status.trim(),
    department: normalizeOptionalSafeString(raw.department),
    summaryText: raw.summaryText.trim(),
  };
}

export function validateGrievanceListPayload(raw: unknown): GrievanceSummary[] | null {
  if (!Array.isArray(raw)) return null;
  const validated: GrievanceSummary[] = [];
  for (const item of raw) {
    const summary = validateGrievanceSummaryPayload(item);
    if (!summary) return null;
    validated.push(summary);
  }
  return validated;
}

export function validateCaseEventPayload(raw: unknown): CaseEvent | null {
  if (!isRecord(raw)) return null;
  const hasExplicitInvalidTs =
    raw.timestampStatus === 'MISSING' || raw.timestampStatus === 'INVALID';
  if (
    !isNonEmptySafeString(raw.eventId) ||
    (!hasExplicitInvalidTs && !isNonEmptySafeString(raw.timestamp)) ||
    !isNonEmptySafeString(raw.title) ||
    !isSafeString(raw.detail)
  ) {
    return null;
  }
  const provenance =
    raw.provenance === 'citizen_provided' || raw.provenance === 'backend_confirmed'
      ? raw.provenance
      : 'backend_confirmed';

  return {
    eventId: raw.eventId.trim(),
    timestamp: isNonEmptySafeString(raw.timestamp) ? raw.timestamp.trim() : '',
    title: raw.title.trim(),
    detail: raw.detail.trim(),
    provenance,
  };
}

export function validateCaseCommunicationPayload(raw: unknown): CaseCommunication | null {
  if (!isRecord(raw)) return null;
  if (
    !isNonEmptySafeString(raw.communicationId) ||
    !isNonEmptySafeString(raw.authorLabel) ||
    !isNonEmptySafeString(raw.message) ||
    !isNonEmptySafeString(raw.timestamp)
  ) {
    return null;
  }
  if (raw.sender !== 'citizen' && raw.sender !== 'department' && raw.sender !== 'system') {
    return null;
  }

  return {
    communicationId: raw.communicationId.trim(),
    sender: raw.sender,
    authorLabel: raw.authorLabel.trim(),
    message: raw.message.trim(),
    timestamp: raw.timestamp.trim(),
  };
}

export function validateInformationRequestPayload(
  raw: unknown
): CitizenCaseInformationRequest | null {
  if (!isRecord(raw)) return null;
  if (
    !isNonEmptySafeString(raw.requestId) ||
    !isNonEmptySafeString(raw.title) ||
    !isNonEmptySafeString(raw.prompt) ||
    !isNonEmptySafeString(raw.requestedAt)
  ) {
    return null;
  }
  const status =
    raw.status === 'open' || raw.status === 'answered' || raw.status === 'closed'
      ? raw.status
      : 'unknown';

  return {
    requestId: raw.requestId.trim(),
    title: raw.title.trim(),
    prompt: raw.prompt.trim(),
    requestedAt: raw.requestedAt.trim(),
    dueAt: normalizeOptionalSafeString(raw.dueAt),
    status,
    requestedBy: normalizeOptionalSafeString(raw.requestedBy),
    allowAttachments: Boolean(raw.allowAttachments),
  };
}

export function validateRegisteredEvidencePayload(raw: unknown): RegisteredCaseEvidence | null {
  if (!isRecord(raw)) return null;
  if (
    !isNonEmptySafeString(raw.evidenceId) ||
    !isNonEmptySafeString(raw.fileName) ||
    !isNonEmptySafeString(raw.uploadedAt) ||
    RESERVED_LOCAL_PREFIX_RE.test(raw.evidenceId.trim())
  ) {
    return null;
  }

  const mimeType = isNonEmptySafeString(raw.mimeType)
    ? raw.mimeType.trim()
    : 'application/octet-stream';
  const rawCategory = raw.category;
  const validCategories: EvidenceCategory[] = ['photo', 'video', 'audio', 'pdf', 'document'];
  const category =
    typeof rawCategory === 'string' && validCategories.includes(rawCategory as EvidenceCategory)
      ? (rawCategory as EvidenceCategory)
      : inferEvidenceCategory(mimeType, raw.fileName);

  const sizeBytes =
    typeof raw.sizeBytes === 'number' && Number.isFinite(raw.sizeBytes) && raw.sizeBytes >= 0
      ? raw.sizeBytes
      : null;
  const sizeLabel =
    normalizeOptionalSafeString(raw.sizeLabel) ??
    (sizeBytes !== null ? formatFileSize(sizeBytes) : null);

  const origin =
    raw.origin === 'initial_registration' || raw.origin === 'supplemental_submission'
      ? raw.origin
      : 'unknown';

  return {
    evidenceId: raw.evidenceId.trim(),
    fileName: raw.fileName.trim(),
    category,
    mimeType,
    sizeBytes,
    sizeLabel,
    uploadedAt: raw.uploadedAt.trim(),
    citizenDescription: normalizeOptionalSafeString(raw.citizenDescription),
    processingStatus: normalizeOptionalSafeString(raw.processingStatus),
    authorizedPreviewUrl: isSafeAuthorizedMediaUrl(raw.authorizedPreviewUrl)
      ? raw.authorizedPreviewUrl.trim()
      : undefined,
    authorizedDownloadUrl: isSafeAuthorizedMediaUrl(raw.authorizedDownloadUrl)
      ? raw.authorizedDownloadUrl.trim()
      : undefined,
    sha256: normalizeOptionalSafeString(raw.sha256) ?? undefined,
    origin,
  };
}

/**
 * Closed-allowlist filter for server-provided allowed case actions.
 * Unknown or unapproved action kinds are dropped cleanly.
 */
export function validateAllowedActionsPayload(raw: unknown): CitizenCaseAllowedAction[] {
  if (!Array.isArray(raw)) return [];
  const actions: CitizenCaseAllowedAction[] = [];

  for (const item of raw) {
    if (!isRecord(item)) continue;
    const kind = item.kind;
    if (typeof kind === 'string' && ALLOWED_ACTION_KINDS.has(kind as CitizenCaseAllowedActionKind)) {
      actions.push({
        kind: kind as CitizenCaseAllowedActionKind,
        label: normalizeOptionalSafeString(item.label) ?? undefined,
        targetRequestId: normalizeOptionalSafeString(item.targetRequestId) ?? undefined,
      });
    }
  }

  return actions;
}

/**
 * Validates authoritative case detail payloads and ensures the returned
 * `referenceId` matches the requested route reference strictly.
 */
export function validateCaseDetailPayload(
  raw: unknown,
  expectedReferenceId: string
): CaseWorkspaceDetail | null {
  const baseSummary = validateGrievanceSummaryPayload(raw);
  if (!baseSummary || !isRecord(raw)) return null;

  if (baseSummary.referenceId !== expectedReferenceId.trim()) {
    return null;
  }

  const events: CaseEvent[] = [];
  if (Array.isArray(raw.events)) {
    for (const ev of raw.events) {
      const parsed = validateCaseEventPayload(ev);
      if (parsed) events.push(parsed);
    }
  }

  const communications: CaseCommunication[] = [];
  if (Array.isArray(raw.communications)) {
    for (const comm of raw.communications) {
      const parsed = validateCaseCommunicationPayload(comm);
      if (parsed) communications.push(parsed);
    }
  }

  const informationRequests: CitizenCaseInformationRequest[] = [];
  if (Array.isArray(raw.informationRequests)) {
    for (const req of raw.informationRequests) {
      const parsed = validateInformationRequestPayload(req);
      if (parsed) informationRequests.push(parsed);
    }
  }

  const registeredEvidence: RegisteredCaseEvidence[] = [];
  if (Array.isArray(raw.registeredEvidence)) {
    for (const att of raw.registeredEvidence) {
      const parsed = validateRegisteredEvidencePayload(att);
      if (parsed) registeredEvidence.push(parsed);
    }
  }

  return {
    ...baseSummary,
    title: normalizeOptionalSafeString(raw.title) ?? undefined,
    updatedAt: normalizeOptionalSafeString(raw.updatedAt) ?? undefined,
    location: normalizeOptionalSafeString(raw.location),
    proposedCategory: normalizeOptionalSafeString(raw.proposedCategory),
    registeredNarrative: normalizeOptionalSafeString(raw.registeredNarrative) ?? undefined,
    events,
    communications,
    resolutionSummary: normalizeOptionalSafeString(raw.resolutionSummary),
    informationRequests: Array.isArray(raw.informationRequests) ? informationRequests : undefined,
    registeredEvidence: Array.isArray(raw.registeredEvidence) ? registeredEvidence : undefined,
    allowedActions: Array.isArray(raw.allowedActions)
      ? validateAllowedActionsPayload(raw.allowedActions)
      : undefined,
    hasMoreEvents: typeof raw.hasMoreEvents === 'boolean' ? raw.hasMoreEvents : undefined,
    eventsNextCursor: normalizeOptionalSafeString(raw.eventsNextCursor),
    hasMoreCommunications:
      typeof raw.hasMoreCommunications === 'boolean' ? raw.hasMoreCommunications : undefined,
    communicationsNextCursor: normalizeOptionalSafeString(raw.communicationsNextCursor),
  };
}
