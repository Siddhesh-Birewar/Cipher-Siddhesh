import {
  AuthoritativeCitizenNotification,
  NotificationFilterKind,
} from './notificationTypes';

/**
 * Deduplicates notifications strictly by authoritative `notificationId` without
 * guessing merge equivalence across distinct IDs or reordering unexpectedly.
 */
export function mergeAndDeduplicateNotifications(
  existing: AuthoritativeCitizenNotification[],
  incoming: AuthoritativeCitizenNotification[],
  mode: 'replace' | 'append'
): AuthoritativeCitizenNotification[] {
  if (mode === 'replace') {
    const seen = new Set<string>();
    const result: AuthoritativeCitizenNotification[] = [];
    for (const item of incoming) {
      if (seen.has(item.notificationId)) continue;
      seen.add(item.notificationId);
      result.push(item);
    }
    return result;
  }

  const byId = new Map<string, number>();
  const result = [...existing];
  result.forEach((item, index) => byId.set(item.notificationId, index));

  for (const item of incoming) {
    const idx = byId.get(item.notificationId);
    if (idx === undefined) {
      byId.set(item.notificationId, result.length);
      result.push(item);
    } else if (item.version && item.version !== result[idx].version) {
      result[idx] = item;
    }
  }

  return result;
}

export function filterLoadedNotifications(
  items: AuthoritativeCitizenNotification[],
  filter: NotificationFilterKind
): AuthoritativeCitizenNotification[] {
  if (filter === 'all') return items;
  if (filter === 'action_required') {
    return items.filter((item) => item.actionRequired === true);
  }
  // Never treat 'unknown' readState as either read or unread.
  return items.filter((item) => item.readState === 'unread');
}

export function hasSupportedUnreadState(
  items: AuthoritativeCitizenNotification[]
): boolean {
  return items.some((item) => item.readState === 'read' || item.readState === 'unread');
}

export function hasSupportedActionRequiredState(
  items: AuthoritativeCitizenNotification[]
): boolean {
  return items.some((item) => item.actionRequired !== null);
}
