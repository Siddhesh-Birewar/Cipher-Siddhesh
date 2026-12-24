import type { PortalSessionSummary } from '../services/live/portalApiClient';

export type ConversationDateGroupKey =
  | 'today'
  | 'yesterday'
  | 'previous7Days'
  | 'older'
  | 'undated';

export interface ConversationDateGroup {
  key: ConversationDateGroupKey;
  sessions: PortalSessionSummary[];
}

const GREETING_ONLY_PATTERN =
  /^(?:hi+|hello+|hey+|hlo+|yo+|namaste|namaskar|pranam|good\s+(?:morning|afternoon|evening|night)|help|test(?:ing)?|ok(?:ay)?|yes|no|start|new|नमस्ते|नमस्कार|प्रणाम|हॅलो|हेलो|हाय|मदद|मदत)[.!?\s]*$/i;

const EMAIL_PATTERN = /\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi;
const UPI_PATTERN = /\b[a-z0-9._-]{2,}@(?:upi|okaxis|okicici|oksbi|okhdfcbank|ybl|ibl|axl|paytm|apl|fbl|pthdfc|sbi|icici|hdfcbank|kotak)\b/gi;
const URL_PATTERN = /\bhttps?:\/\/\S+|\bwww\.\S+/gi;
const FILENAME_PATTERN = /\b[\w.-]+\.(?:jpe?g|png|webp|gif|pdf|docx?|xlsx?|csv|txt|mp3|mp4|wav|m4a|zip)\b/gi;
const LONG_NUMBER_PATTERN = /(?:\+?\d[\s-]?){6,}\d/g;

const MAX_TITLE_LENGTH = 54;

/**
 * Derives a discreet, readable, deterministic sidebar title from already-loaded
 * backend conversation metadata without inventing categories or exposing
 * sensitive identifiers (emails, UPI IDs, URLs, long numbers, filenames).
 */
export function deriveSafeConversationTitle(
  session: PortalSessionSummary,
  fallbackLabel = 'New conversation'
): string {
  const raw = (session.summary || '').replace(/\s+/g, ' ').trim();
  if (!raw) return fallbackLabel;

  if (GREETING_ONLY_PATTERN.test(raw)) {
    return fallbackLabel;
  }

  const sanitized = raw
    .replace(URL_PATTERN, '')
    .replace(UPI_PATTERN, '')
    .replace(EMAIL_PATTERN, '')
    .replace(FILENAME_PATTERN, '')
    .replace(LONG_NUMBER_PATTERN, '')
    .replace(/[\s,.;:/\\|()-]+$/g, '')
    .replace(/^[\s,.;:/\\|()-]+/g, '')
    .replace(/\s+/g, ' ')
    .trim();

  if (!sanitized || sanitized.length < 4 || GREETING_ONLY_PATTERN.test(sanitized)) {
    return fallbackLabel;
  }

  if (sanitized.length <= MAX_TITLE_LENGTH) {
    return sanitized;
  }

  const sliced = sanitized.slice(0, MAX_TITLE_LENGTH);
  const lastSpace = sliced.lastIndexOf(' ');
  const cut = lastSpace >= Math.floor(MAX_TITLE_LENGTH * 0.55) ? sliced.slice(0, lastSpace) : sliced;
  return `${cut.replace(/[\s,.;:-]+$/, '')}…`;
}

function getValidTimestampMs(session: PortalSessionSummary): number | null {
  const candidates = [session.updated_at, session.created_at];
  for (const raw of candidates) {
    if (!raw) continue;
    const ms = Date.parse(raw);
    if (Number.isFinite(ms)) return ms;
  }
  return null;
}

function getLocalStartOfDay(date: Date): number {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
}

const DAY_MS = 24 * 60 * 60 * 1000;

/**
 * Organizes authorized loaded conversations into mutually exclusive local
 * calendar date groups, omitting empty groups and keeping undated records in
 * an honest fallback bucket.
 */
export function groupConversationsByDate(
  sessions: PortalSessionSummary[],
  now: Date = new Date()
): ConversationDateGroup[] {
  const startOfToday = getLocalStartOfDay(now);
  const startOfYesterday = startOfToday - DAY_MS;
  const startOfPrevious7Days = startOfToday - 7 * DAY_MS;

  const buckets: Record<ConversationDateGroupKey, Array<{ session: PortalSessionSummary; ts: number | null; index: number }>> = {
    today: [],
    yesterday: [],
    previous7Days: [],
    older: [],
    undated: [],
  };

  sessions.forEach((session, index) => {
    const ts = getValidTimestampMs(session);
    if (ts === null) {
      buckets.undated.push({ session, ts: null, index });
      return;
    }
    if (ts >= startOfToday) {
      buckets.today.push({ session, ts, index });
    } else if (ts >= startOfYesterday) {
      buckets.yesterday.push({ session, ts, index });
    } else if (ts >= startOfPrevious7Days) {
      buckets.previous7Days.push({ session, ts, index });
    } else {
      buckets.older.push({ session, ts, index });
    }
  });

  const order: ConversationDateGroupKey[] = [
    'today',
    'yesterday',
    'previous7Days',
    'older',
    'undated',
  ];

  return order
    .map((key) => {
      const entries = buckets[key];
      if (entries.length === 0) return null;
      if (key !== 'undated') {
        entries.sort((a, b) => (b.ts ?? 0) - (a.ts ?? 0) || a.index - b.index);
      }
      return {
        key,
        sessions: entries.map((e) => e.session),
      };
    })
    .filter((group): group is ConversationDateGroup => group !== null);
}

/**
 * Filters only the already-loaded authorized conversations against their safe
 * display title or official grievance reference (if registered).
 */
export function filterConversations(
  sessions: PortalSessionSummary[],
  query: string,
  fallbackLabel = 'New conversation'
): PortalSessionSummary[] {
  const normalized = query.trim().toLowerCase();
  if (!normalized) return sessions;

  return sessions.filter((session) => {
    const safeTitle = deriveSafeConversationTitle(session, fallbackLabel).toLowerCase();
    if (safeTitle.includes(normalized)) return true;
    const grievanceRef = (session.grievance_id || '').toLowerCase();
    if (grievanceRef && grievanceRef.includes(normalized)) return true;
    return false;
  });
}
