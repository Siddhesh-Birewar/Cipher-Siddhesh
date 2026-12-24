import { LanguageCode } from '../../types/cipher';
import {
  ChannelAssociationRecord,
  ChannelAssociationStatus,
  CitizenCommunicationPreferences,
  CommunicationChannelKey,
  CommunicationConsentRecord,
  NotificationCategoryPreference,
} from './preferenceTypes';

const RESERVED_LOCAL_PREFIX_RE = /^(LOCAL-|CORR-|REG-ATTEMPT-|LOCAL-SNAP-|RES-ATTEMPT-)/i;
const CONTROL_CHAR_RE = /[\u0000-\u001F\u007F]/;
const PLAIN_TEXT_CTRL_RE = /[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/;
const EMBEDDED_SCRIPT_RE = /<\s*script\b|<\s*iframe\b|javascript:/i;

const VALID_CHANNELS = new Set<CommunicationChannelKey>([
  'in_portal',
  'email',
  'telegram',
  'whatsapp',
]);

const VALID_ASSOC_STATUS = new Set<ChannelAssociationStatus>([
  'unavailable',
  'not_associated',
  'verification_pending',
  'associated_unverified',
  'verified',
  'removed',
  'unknown',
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

function isValidLanguage(val: unknown): val is LanguageCode {
  return val === 'en' || val === 'hi' || val === 'mr';
}

function normalizeTimestamp(value: unknown): string | null {
  const trimmed = normalizeOptionalString(value);
  if (!trimmed || Number.isNaN(Date.parse(trimmed))) return null;
  return trimmed;
}

export function validateChannelAssociationPayload(raw: unknown): ChannelAssociationRecord | null {
  if (!isRecord(raw) || typeof raw.channel !== 'string') return null;
  if (!VALID_CHANNELS.has(raw.channel as CommunicationChannelKey)) return null;

  const status: ChannelAssociationStatus =
    typeof raw.status === 'string' && VALID_ASSOC_STATUS.has(raw.status as ChannelAssociationStatus)
      ? (raw.status as ChannelAssociationStatus)
      : 'unknown';

  return {
    channel: raw.channel as CommunicationChannelKey,
    supported: Boolean(raw.supported),
    availableToCitizen: Boolean(raw.availableToCitizen),
    status,
    maskedDestination: normalizeOptionalString(raw.maskedDestination),
    verifiedAt: normalizeTimestamp(raw.verifiedAt),
    canAssociate: Boolean(raw.canAssociate),
    canRemove: Boolean(raw.canRemove),
    associationNotice: normalizeOptionalString(raw.associationNotice, true),
  };
}

export function validateConsentRecordPayload(raw: unknown): CommunicationConsentRecord | null {
  if (!isRecord(raw) || typeof raw.channel !== 'string') return null;
  if (!VALID_CHANNELS.has(raw.channel as CommunicationChannelKey)) return null;

  const consentId = normalizeOptionalString(raw.consentId);
  const purpose = normalizeOptionalString(raw.purpose);
  const disclosureVersion = normalizeOptionalString(raw.disclosureVersion);
  const disclosureText = normalizeOptionalString(raw.disclosureText, true);
  if (
    !consentId ||
    RESERVED_LOCAL_PREFIX_RE.test(consentId) ||
    !purpose ||
    !disclosureVersion ||
    !disclosureText
  ) {
    return null;
  }

  const status =
    raw.status === 'granted' || raw.status === 'withdrawn' || raw.status === 'not_recorded'
      ? raw.status
      : 'unknown';

  return {
    consentId,
    purpose,
    channel: raw.channel as CommunicationChannelKey,
    categoryId: normalizeOptionalString(raw.categoryId),
    disclosureVersion,
    disclosureText,
    status,
    recordedAt: normalizeTimestamp(raw.recordedAt),
    policyReference: normalizeOptionalString(raw.policyReference),
    canGrant: Boolean(raw.canGrant),
    canWithdraw: Boolean(raw.canWithdraw),
  };
}

function validateCategoryPref(raw: unknown): NotificationCategoryPreference | null {
  if (!isRecord(raw)) return null;
  const categoryId = normalizeOptionalString(raw.categoryId);
  const label = normalizeOptionalString(raw.label);
  if (!categoryId || !label || typeof raw.enabled !== 'boolean') return null;

  const channels: CommunicationChannelKey[] = [];
  if (Array.isArray(raw.channels)) {
    for (const ch of raw.channels) {
      if (typeof ch === 'string' && VALID_CHANNELS.has(ch as CommunicationChannelKey)) {
        channels.push(ch as CommunicationChannelKey);
      }
    }
  }

  return {
    categoryId,
    label,
    description: normalizeOptionalString(raw.description, true),
    mandatory: Boolean(raw.mandatory),
    editable: typeof raw.editable === 'boolean' ? raw.editable : !Boolean(raw.mandatory),
    enabled: raw.enabled,
    channels,
  };
}

export function validatePreferencesPayload(raw: unknown): CitizenCommunicationPreferences | null {
  if (!isRecord(raw)) return null;
  const preferenceId = normalizeOptionalString(raw.preferenceId);
  const version = normalizeOptionalString(raw.version);
  if (!preferenceId || RESERVED_LOCAL_PREFIX_RE.test(preferenceId) || !version) {
    return null;
  }

  const supportedLanguages: LanguageCode[] = [];
  if (Array.isArray(raw.supportedLanguages)) {
    for (const lang of raw.supportedLanguages) {
      if (isValidLanguage(lang)) supportedLanguages.push(lang);
    }
  }

  const categories: NotificationCategoryPreference[] = [];
  if (Array.isArray(raw.categories)) {
    for (const cat of raw.categories) {
      const parsed = validateCategoryPref(cat);
      if (parsed) categories.push(parsed);
    }
  }

  const channels: ChannelAssociationRecord[] = [];
  if (Array.isArray(raw.channels)) {
    for (const ch of raw.channels) {
      const parsed = validateChannelAssociationPayload(ch);
      if (parsed) channels.push(parsed);
    }
  }

  const consents: CommunicationConsentRecord[] = [];
  if (Array.isArray(raw.consents)) {
    for (const con of raw.consents) {
      const parsed = validateConsentRecordPayload(con);
      if (parsed) consents.push(parsed);
    }
  }

  return {
    preferenceId,
    version,
    communicationLanguage: isValidLanguage(raw.communicationLanguage)
      ? raw.communicationLanguage
      : null,
    supportedLanguages,
    categories,
    channels,
    consents,
    updatedAt: normalizeTimestamp(raw.updatedAt),
  };
}
