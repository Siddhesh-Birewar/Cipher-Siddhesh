import { LanguageCode } from '../../types/cipher';

/**
 * Legacy Citizen Portal storage key from the Phase 1/2 prototype.
 * Kept isolated so we never hydrate synthetic prototype state into normal Citizen mode,
 * and never touch the Officer prototype key (`cipher_prototype_data_service_v1`).
 */
export const LEGACY_CITIZEN_STORAGE_KEY = 'cipher_portal_state_v1';

/** Non-sensitive UI preference key for selected display language only. */
export const LANGUAGE_STORAGE_KEY = 'cipher_ui_language_v1';

export function readLanguagePreference(): LanguageCode {
  if (typeof window === 'undefined') return 'en';
  try {
    const raw = window.localStorage.getItem(LANGUAGE_STORAGE_KEY);
    if (raw === 'en' || raw === 'hi' || raw === 'mr') {
      return raw;
    }
  } catch {
    // ignore storage access errors
  }
  return 'en';
}

export function writeLanguagePreference(lang: LanguageCode): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(LANGUAGE_STORAGE_KEY, lang);
  } catch {
    // ignore storage quota errors
  }
}

export type LegacyStorageClassification =
  | 'none'
  | 'unreadable'
  | 'unsent_draft_only'
  | 'synthetic_or_unverified_records'
  | 'mixed_draft_and_records';

export interface LegacyCitizenStorageInspection {
  present: boolean;
  storageKey: typeof LEGACY_CITIZEN_STORAGE_KEY;
  parseValid: boolean;
  hasUnsentDraft: boolean;
  hasLegacyLocalRecords: boolean;
  legacyRecordCount: number;
  classification: LegacyStorageClassification;
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function hasNonEmptyString(value: unknown): boolean {
  return typeof value === 'string' && value.trim().length > 0;
}

function extractDraftCandidate(parsed: Record<string, unknown>): Record<string, unknown> | null {
  if (isPlainObject(parsed.draft)) return parsed.draft;
  if (isPlainObject(parsed.currentDraft)) return parsed.currentDraft;
  return null;
}

function extractLegacyMessages(parsed: Record<string, unknown>, draftObj: Record<string, unknown> | null): unknown[] {
  if (Array.isArray(parsed.messages)) return parsed.messages;
  if (draftObj && Array.isArray(draftObj.messages)) return draftObj.messages;
  return [];
}

function extractLegacyRecordsCount(parsed: Record<string, unknown>): number {
  const candidates = [parsed.grievances, parsed.cases, parsed.submissions, parsed.history];
  for (const candidate of candidates) {
    if (Array.isArray(candidate) && candidate.length > 0) {
      return candidate.length;
    }
  }
  return 0;
}

function hasGenuineDraftContent(parsed: Record<string, unknown>): boolean {
  const draftObj = extractDraftCandidate(parsed);
  const sources = draftObj ? [draftObj, parsed] : [parsed];
  const textKeys = [
    'description',
    'complaint_narrative',
    'narrative',
    'location',
    'incidentLocation',
    'incidentDate',
    'incidentTime',
    'additionalInfo',
    'summary',
  ];

  for (const src of sources) {
    for (const key of textKeys) {
      const val = src[key];
      if (hasNonEmptyString(val)) return true;
      if (isPlainObject(val) && hasNonEmptyString(val.value)) return true;
    }
  }

  const msgs = extractLegacyMessages(parsed, draftObj);
  return msgs.some(
    (m) =>
      hasNonEmptyString(m) ||
      (isPlainObject(m) && (hasNonEmptyString(m.text) || hasNonEmptyString(m.content)))
  );
}

/**
 * Inspects legacy Citizen prototype storage safely without logging or mutating any contents.
 * Never assumes locally stored records are official CIPHER grievances.
 */
export function inspectLegacyCitizenStorage(): LegacyCitizenStorageInspection {
  const empty: LegacyCitizenStorageInspection = {
    present: false,
    storageKey: LEGACY_CITIZEN_STORAGE_KEY,
    parseValid: false,
    hasUnsentDraft: false,
    hasLegacyLocalRecords: false,
    legacyRecordCount: 0,
    classification: 'none',
  };

  if (typeof window === 'undefined') return empty;

  let raw: string | null = null;
  try {
    raw = window.localStorage.getItem(LEGACY_CITIZEN_STORAGE_KEY);
  } catch {
    return empty;
  }

  if (raw === null) return empty;

  try {
    const parsed: unknown = JSON.parse(raw);
    if (!isPlainObject(parsed)) {
      return {
        ...empty,
        present: true,
        classification: 'unreadable',
      };
    }

    const hasUnsentDraft = hasGenuineDraftContent(parsed);
    const legacyRecordCount = extractLegacyRecordsCount(parsed);
    const hasLegacyLocalRecords = legacyRecordCount > 0;

    let classification: LegacyStorageClassification = 'synthetic_or_unverified_records';
    if (hasUnsentDraft && hasLegacyLocalRecords) {
      classification = 'mixed_draft_and_records';
    } else if (hasUnsentDraft) {
      classification = 'unsent_draft_only';
    } else if (!hasLegacyLocalRecords) {
      classification = 'unreadable';
    }

    return {
      present: true,
      storageKey: LEGACY_CITIZEN_STORAGE_KEY,
      parseValid: true,
      hasUnsentDraft,
      hasLegacyLocalRecords,
      legacyRecordCount,
      classification,
    };
  } catch {
    return {
      ...empty,
      present: true,
      classification: 'unreadable',
    };
  }
}

/**
 * Builds a clearly watermarked plain-text recovery export for genuine unsent draft content
 * stored in the legacy browser key. Never uploads data and never logs stored contents.
 */
export function buildLegacyCitizenDraftExportText(): string | null {
  if (typeof window === 'undefined') return null;

  let raw: string | null = null;
  try {
    raw = window.localStorage.getItem(LEGACY_CITIZEN_STORAGE_KEY);
  } catch {
    return null;
  }

  if (raw === null) return null;

  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    return null;
  }

  if (!isPlainObject(parsed) || !hasGenuineDraftContent(parsed)) {
    return null;
  }

  const draftObj = extractDraftCandidate(parsed);
  const readField = (key: string): string => {
    const sources = draftObj ? [draftObj, parsed] : [parsed];
    for (const src of sources) {
      const val = src[key];
      if (hasNonEmptyString(val)) return (val as string).trim();
      if (isPlainObject(val) && hasNonEmptyString(val.value)) {
        return (val.value as string).trim();
      }
    }
    return '';
  };

  const lines: string[] = [
    '====================================================================',
    'UNREGISTERED LEGACY BROWSER DRAFT — NOT AN OFFICIAL CIPHER GRIEVANCE RECORD',
    'Exported directly from legacy local browser storage (cipher_portal_state_v1)',
    '====================================================================',
    '',
    'Status: NOT SUBMITTED / UNVERIFIED LEGACY BROWSER DATA',
    '',
  ];

  const fields: Array<[string, string]> = [
    ['Description', readField('description') || readField('complaint_narrative') || readField('narrative')],
    ['Location', readField('location') || readField('incidentLocation')],
    ['Incident Date', readField('incidentDate')],
    ['Incident Time', readField('incidentTime')],
    ['Additional Info', readField('additionalInfo')],
  ];

  lines.push('--- RECOVERED DRAFT FIELDS ---');
  let anyField = false;
  for (const [label, value] of fields) {
    if (value) {
      lines.push(`${label.padEnd(16)}: ${value}`);
      anyField = true;
    }
  }
  if (!anyField) {
    lines.push('No structured draft fields found.');
  }

  const msgs = extractLegacyMessages(parsed, draftObj);
  const textMsgs = msgs
    .map((m) => {
      if (hasNonEmptyString(m)) return (m as string).trim();
      if (isPlainObject(m)) {
        const text = hasNonEmptyString(m.text)
          ? (m.text as string).trim()
          : hasNonEmptyString(m.content)
          ? (m.content as string).trim()
          : '';
        if (!text) return '';
        const role = hasNonEmptyString(m.sender)
          ? (m.sender as string).trim()
          : hasNonEmptyString(m.role)
          ? (m.role as string).trim()
          : 'entry';
        return `[${role}] ${text}`;
      }
      return '';
    })
    .filter(Boolean);

  lines.push('', `--- RECOVERED LEGACY MESSAGES (${textMsgs.length}) ---`);
  if (textMsgs.length > 0) {
    textMsgs.forEach((entry, idx) => lines.push(`  ${idx + 1}. ${entry}`));
  } else {
    lines.push('  No legacy conversation messages found.');
  }

  lines.push(
    '',
    'IMPORTANT NOTICE:',
    'This export was generated locally on your device from legacy prototype browser',
    'storage. It has NOT been automatically uploaded, verified, or officially',
    'registered by CIPHER.',
    '===================================================================='
  );

  return lines.join('\n');
}

export function hasLegacyCitizenStorage(): boolean {
  if (typeof window === 'undefined') return false;
  try {
    return window.localStorage.getItem(LEGACY_CITIZEN_STORAGE_KEY) !== null;
  } catch {
    return false;
  }
}

/**
 * Narrowly clears only the legacy Citizen prototype storage key upon explicit user action.
 * Never calls localStorage.clear() and never touches Officer prototype state.
 */
export function clearLegacyCitizenStorage(): boolean {
  if (typeof window === 'undefined') return false;
  try {
    window.localStorage.removeItem(LEGACY_CITIZEN_STORAGE_KEY);
    return true;
  } catch {
    return false;
  }
}
