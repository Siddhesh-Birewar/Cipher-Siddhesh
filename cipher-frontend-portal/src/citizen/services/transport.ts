import {
  ContextualActionHint,
  ContextualActionHintKind,
  IntakeMessage,
  OfficialGrievanceReferenceId,
  RegistrationReceipt,
  ServiceError,
} from '../domain/types';

const ALLOWED_ACTION_HINTS = new Set<ContextualActionHintKind>([
  'attach_document',
  'record_voice',
  'open_review',
  'clarify_in_composer',
]);

function isRecord(val: unknown): val is Record<string, unknown> {
  return typeof val === 'object' && val !== null && !Array.isArray(val);
}

/**
 * Strips potentially unsafe HTML-like angle-bracket markup if plain-text boundaries are violated.
 * Keeps genuine citizen/assistant plain text intact.
 */
function hasEmbeddedHtmlScript(text: string): boolean {
  return /<\s*script\b|<\s*iframe\b|javascript:/i.test(text);
}

/**
 * Normalizes unknown thrown values, aborts, or timeouts into structured `ServiceError` unions
 * without exposing raw stack traces, secrets, or internal workflow identifiers.
 */
export function normalizeServiceError(err: unknown, fallbackMessage: string): ServiceError {
  if (isRecord(err) && typeof err.kind === 'string' && typeof err.message === 'string') {
    const kind = err.kind as ServiceError['kind'];
    switch (kind) {
      case 'missing_config':
      case 'unsupported':
      case 'unavailable':
      case 'unauthenticated':
      case 'forbidden':
      case 'validation':
      case 'network':
      case 'timeout':
      case 'malformed_response':
      case 'rate_limited':
      case 'uncertain':
      case 'cancelled':
      case 'unknown':
        return { kind, message: err.message };
      default:
        return { kind: 'unknown', message: err.message };
    }
  }

  if (err instanceof DOMException && err.name === 'AbortError') {
    return {
      kind: 'cancelled',
      message: 'The request was cancelled in your browser.',
    };
  }

  if (err instanceof TypeError) {
    return {
      kind: 'network',
      message: 'Unable to reach the CIPHER intake service. Your statement remains safely in your local draft.',
    };
  }

  return {
    kind: 'unknown',
    message: fallbackMessage,
  };
}

/**
 * Closed-allowlist validator for future backend-driven contextual action hints.
 * Unknown or malformed hints are discarded rather than executed or trusted.
 */
export function validateContextualActionHints(raw: unknown): ContextualActionHint[] {
  if (!Array.isArray(raw)) return [];
  const valid: ContextualActionHint[] = [];

  for (const item of raw) {
    if (!isRecord(item)) continue;
    const kind = item.kind;
    const label = item.label;
    if (
      typeof kind === 'string' &&
      ALLOWED_ACTION_HINTS.has(kind as ContextualActionHintKind) &&
      typeof label === 'string' &&
      label.trim().length > 0 &&
      !hasEmbeddedHtmlScript(label)
    ) {
      valid.push({
        kind: kind as ContextualActionHintKind,
        label: label.trim().slice(0, 80),
      });
    }
  }

  return valid;
}

/**
 * Strict runtime validator ensuring assistant responses from any future live adapter
 * contain non-empty safe string text and valid identity before rendering.
 */
export function validateAssistantMessagePayload(
  raw: unknown
): { ok: true; message: IntakeMessage } | { ok: false; error: ServiceError } {
  if (!isRecord(raw)) {
    return {
      ok: false,
      error: {
        kind: 'malformed_response',
        message: 'Received an unrecognized response format from the service.',
      },
    };
  }

  const text = raw.text;
  const id = raw.id;
  const language = raw.language;
  if (
    typeof text !== 'string' ||
    text.trim() === '' ||
    hasEmbeddedHtmlScript(text) ||
    typeof id !== 'string' ||
    id.trim() === '' ||
    (language !== 'en' && language !== 'hi' && language !== 'mr')
  ) {
    return {
      ok: false,
      error: {
        kind: 'malformed_response',
        message: 'The response from the service was incomplete or invalid.',
      },
    };
  }

  const timestamp =
    typeof raw.timestamp === 'string' && raw.timestamp.trim() !== ''
      ? raw.timestamp
      : '';

  const hints = validateContextualActionHints(raw.actionHints);

  return {
    ok: true,
    message: {
      id: id.trim(),
      sender: 'assistant',
      text,
      timestamp,
      language,
      provenance: 'backend_confirmed',
      sourceKind: 'backend_assistant',
      actionHints: hints.length > 0 ? hints : undefined,
    },
  };
}

/**
 * Validates that an authoritative registration or reconciliation receipt carries a
 * genuine server-issued grievance ID (never LOCAL-*), valid timestamp, and safe strings.
 */
export function validateRegistrationReceiptPayload(
  raw: unknown
): { ok: true; receipt: RegistrationReceipt } | { ok: false; error: ServiceError } {
  if (!isRecord(raw)) {
    return {
      ok: false,
      error: {
        kind: 'malformed_response',
        message: 'Registration response format was unrecognized.',
      },
    };
  }

  const refId = raw.officialReferenceId;
  const registeredAt = raw.registeredAt;
  const initialStatus = raw.initialStatus;
  const assignedDepartment = raw.assignedDepartment;

  if (
    typeof refId !== 'string' ||
    refId.trim() === '' ||
    refId.trim().toUpperCase().startsWith('LOCAL-') ||
    hasEmbeddedHtmlScript(refId) ||
    typeof registeredAt !== 'string' ||
    registeredAt.trim() === '' ||
    Number.isNaN(Date.parse(registeredAt)) ||
    typeof initialStatus !== 'string' ||
    initialStatus.trim() === '' ||
    hasEmbeddedHtmlScript(initialStatus) ||
    (assignedDepartment !== null &&
      assignedDepartment !== undefined &&
      (typeof assignedDepartment !== 'string' || hasEmbeddedHtmlScript(assignedDepartment)))
  ) {
    return {
      ok: false,
      error: {
        kind: 'malformed_response',
        message:
          'Registration response lacked valid authoritative receipt fields. Status could not be confirmed.',
      },
    };
  }

  return {
    ok: true,
    receipt: {
      officialReferenceId: refId.trim() as OfficialGrievanceReferenceId,
      registeredAt: registeredAt.trim(),
      initialStatus: initialStatus.trim(),
      assignedDepartment:
        typeof assignedDepartment === 'string' && assignedDepartment.trim()
          ? assignedDepartment.trim()
          : null,
    },
  };
}
