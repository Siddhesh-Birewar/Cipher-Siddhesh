import { parseCaseReferenceParam } from '../cases/caseValidation';
import {
  AuthoritativeCitizenNotification,
  NotificationCategory,
  NotificationNavigationDescriptor,
  NotificationNavTargetKind,
  NotificationPageResult,
  NotificationReadState,
  NotificationUrgency,
} from './notificationTypes';

const RESERVED_LOCAL_PREFIX_RE = /^(LOCAL-|CORR-|REG-ATTEMPT-|LOCAL-SNAP-|RES-ATTEMPT-)/i;
const CONTROL_CHAR_RE = /[\u0000-\u001F\u007F]/;
const PLAIN_TEXT_CTRL_RE = /[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/;
const EMBEDDED_SCRIPT_RE = /<\s*script\b|<\s*iframe\b|javascript:/i;

const VALID_CATEGORIES = new Set<NotificationCategory>([
  'registration',
  'case_development',
  'departmental_communication',
  'information_request',
  'evidence_update',
  'resolution_decision',
  'decision_amendment',
  'appeal_update',
  'reopening_update',
  'administrative',
  'other',
]);

const VALID_NAV_KINDS = new Set<NotificationNavTargetKind>([
  'case_overview',
  'case_journey',
  'case_evidence',
  'case_communication',
  'case_resolution',
  'notification_detail',
  'preferences',
  'help',
]);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isSafeString(value: unknown, allowNewlines = false): value is string {
  if (typeof value !== 'string') return false;
  const ctrl = allowNewlines ? PLAIN_TEXT_CTRL_RE : CONTROL_CHAR_RE;
  return !ctrl.test(value) && !EMBEDDED_SCRIPT_RE.test(value);
}

function normalizeOptionalString(value: unknown, allowNewlines = false): string | null {
  if (!isSafeString(value, allowNewlines)) return null;
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
}

function isNonEmptySafeServerId(value: unknown): value is string {
  const cleaned = normalizeOptionalString(value);
  return Boolean(cleaned && !RESERVED_LOCAL_PREFIX_RE.test(cleaned));
}

function normalizeTimestamp(value: unknown): string | null {
  const trimmed = normalizeOptionalString(value);
  if (!trimmed || Number.isNaN(Date.parse(trimmed))) return null;
  return trimmed;
}

export function validateNavigationDescriptors(
  raw: unknown,
  fallbackCaseRef: string | null
): NotificationNavigationDescriptor[] {
  if (!Array.isArray(raw)) return [];
  const valid: NotificationNavigationDescriptor[] = [];

  for (const item of raw) {
    if (!isRecord(item) || typeof item.kind !== 'string') continue;
    if (!VALID_NAV_KINDS.has(item.kind as NotificationNavTargetKind)) continue;
    const kind = item.kind as NotificationNavTargetKind;

    let validatedCaseRef: string | undefined;
    const rawRef = normalizeOptionalString(item.caseReference) ?? fallbackCaseRef ?? undefined;
    if (rawRef) {
      const parsed = parseCaseReferenceParam(rawRef);
      if (!parsed.valid) continue;
      validatedCaseRef = parsed.referenceId;
    }

    if (kind.startsWith('case_') && !validatedCaseRef) {
      continue;
    }

    valid.push({
      kind,
      label: normalizeOptionalString(item.label) ?? undefined,
      caseReference: validatedCaseRef,
      targetItemId: normalizeOptionalString(item.targetItemId) ?? undefined,
      targetDecisionVersion: normalizeOptionalString(item.targetDecisionVersion) ?? undefined,
    });
  }

  return valid;
}

/**
 * Validates notification payloads strictly before rendering. Supports both
 * full Phase 3.10 authoritative objects and minimal `CitizenNotification` fields (`timestamp`/`body`).
 */
export function validateNotificationPayload(
  raw: unknown
): AuthoritativeCitizenNotification | null {
  if (!isRecord(raw) || !isNonEmptySafeServerId(raw.notificationId)) return null;

  const title = normalizeOptionalString(raw.title);
  const summary =
    normalizeOptionalString(raw.summary, true) ?? normalizeOptionalString(raw.body, true);
  const createdAt = normalizeTimestamp(raw.createdAt ?? raw.timestamp);
  if (!title || !summary || !createdAt) return null;

  let caseReference: string | null = null;
  const rawCaseRef = normalizeOptionalString(raw.caseReference ?? raw.referenceId);
  if (rawCaseRef) {
    const parsedRef = parseCaseReferenceParam(rawCaseRef);
    if (!parsedRef.valid) return null;
    caseReference = parsedRef.referenceId;
  }

  const category: NotificationCategory =
    typeof raw.category === 'string' && VALID_CATEGORIES.has(raw.category as NotificationCategory)
      ? (raw.category as NotificationCategory)
      : 'other';

  const urgency: NotificationUrgency =
    raw.urgency === 'normal' || raw.urgency === 'important' || raw.urgency === 'urgent'
      ? raw.urgency
      : 'unknown';

  let readState: NotificationReadState = 'unknown';
  if (raw.readState === 'read' || raw.read === true) readState = 'read';
  else if (raw.readState === 'unread' || raw.read === false) readState = 'unread';

  const actionRequired =
    typeof raw.actionRequired === 'boolean' ? raw.actionRequired : null;

  const deliveryChannels: string[] = [];
  if (Array.isArray(raw.deliveryChannels)) {
    for (const ch of raw.deliveryChannels) {
      const cleaned = normalizeOptionalString(ch);
      if (cleaned) deliveryChannels.push(cleaned);
    }
  }

  return {
    notificationId: raw.notificationId.trim(),
    version: normalizeOptionalString(raw.version),
    createdAt,
    updatedAt: normalizeTimestamp(raw.updatedAt),
    title,
    summary,
    detail: normalizeOptionalString(raw.detail, true),
    category,
    urgency,
    actionRequired,
    readState,
    readAt: normalizeTimestamp(raw.readAt),
    caseReference,
    relatedEventId: normalizeOptionalString(raw.relatedEventId),
    relatedCommunicationId: normalizeOptionalString(raw.relatedCommunicationId),
    resolutionId: normalizeOptionalString(raw.resolutionId),
    decisionId: normalizeOptionalString(raw.decisionId),
    decisionVersion: normalizeOptionalString(raw.decisionVersion),
    documentId: normalizeOptionalString(raw.documentId),
    followUpRef: normalizeOptionalString(raw.followUpRef),
    deadlineAt: normalizeTimestamp(raw.deadlineAt),
    sourceAuthority: normalizeOptionalString(raw.sourceAuthority),
    deliveryChannels,
    navigationDescriptors: validateNavigationDescriptors(
      raw.navigationDescriptors,
      caseReference
    ),
  };
}

export function validateNotificationPagePayload(
  raw: unknown
): NotificationPageResult | null {
  if (Array.isArray(raw)) {
    const items: AuthoritativeCitizenNotification[] = [];
    for (const entry of raw) {
      const parsed = validateNotificationPayload(entry);
      if (!parsed) return null;
      items.push(parsed);
    }
    return { items, nextCursor: null, hasMore: false };
  }

  if (!isRecord(raw) || !Array.isArray(raw.items)) return null;
  const items: AuthoritativeCitizenNotification[] = [];
  for (const entry of raw.items) {
    const parsed = validateNotificationPayload(entry);
    if (!parsed) return null;
    items.push(parsed);
  }

  return {
    items,
    nextCursor: normalizeOptionalString(raw.nextCursor),
    hasMore: Boolean(raw.hasMore),
  };
}

export function validateUnreadCountPayload(raw: unknown): number | null {
  if (typeof raw === 'number' && Number.isInteger(raw) && raw >= 0 && Number.isFinite(raw)) {
    return raw;
  }
  return null;
}
