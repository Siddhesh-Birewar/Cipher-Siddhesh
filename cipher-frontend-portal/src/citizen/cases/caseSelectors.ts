import {
  CaseEvent,
  CitizenCaseAllowedAction,
  CitizenCaseAllowedActionKind,
  CitizenCaseInformationRequest,
  GrievanceSummary,
} from './caseTypes';

/**
 * Deduplicates authoritative lifecycle events strictly by `eventId`,
 * preserving backend ordering rather than re-sorting on the frontend.
 */
export function deduplicateCaseEvents(events: CaseEvent[]): CaseEvent[] {
  const indexById = new Map<string, number>();
  const result: CaseEvent[] = [];

  for (const ev of events) {
    const existingIndex = indexById.get(ev.eventId);
    if (existingIndex !== undefined) {
      result[existingIndex] = ev;
    } else {
      indexById.set(ev.eventId, result.length);
      result.push(ev);
    }
  }

  return result;
}

/**
 * Filters and sorts already-loaded grievance summaries locally in browser memory.
 * This never pretends to be global server-side search across unloaded pages.
 */
export function filterAndSortLoadedSummaries(
  items: GrievanceSummary[],
  searchText: string,
  sortOrder: 'newest' | 'oldest'
): GrievanceSummary[] {
  const needle = searchText.trim().toLowerCase();
  const filtered = needle
    ? items.filter((item) => {
        const refMatch = item.referenceId.toLowerCase().includes(needle);
        const summaryMatch = item.summaryText.toLowerCase().includes(needle);
        const statusMatch = item.status.toLowerCase().includes(needle);
        const deptMatch = item.department ? item.department.toLowerCase().includes(needle) : false;
        return refMatch || summaryMatch || statusMatch || deptMatch;
      })
    : [...items];

  return filtered.sort((a, b) => {
    const timeA = Date.parse(a.submittedAt);
    const timeB = Date.parse(b.submittedAt);
    const validA = !Number.isNaN(timeA);
    const validB = !Number.isNaN(timeB);
    if (validA && validB && timeA !== timeB) {
      return sortOrder === 'newest' ? timeB - timeA : timeA - timeB;
    }
    return sortOrder === 'newest'
      ? b.referenceId.localeCompare(a.referenceId)
      : a.referenceId.localeCompare(b.referenceId);
  });
}

export function getOpenInformationRequests(
  requests: CitizenCaseInformationRequest[] | undefined
): CitizenCaseInformationRequest[] {
  if (!requests) return [];
  return requests.filter((req) => req.status === 'open');
}

export function hasAllowedAction(
  actions: CitizenCaseAllowedAction[] | undefined,
  kind: CitizenCaseAllowedActionKind
): boolean {
  if (!actions || actions.length === 0) return false;
  return actions.some((action) => action.kind === kind);
}
