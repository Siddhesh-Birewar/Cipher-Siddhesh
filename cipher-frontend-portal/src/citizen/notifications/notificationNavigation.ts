import { CaseSectionId } from '../cases/caseTypes';
import { parseCaseReferenceParam } from '../cases/caseValidation';
import {
  AuthoritativeCitizenNotification,
  NotificationNavigationDescriptor,
} from './notificationTypes';

export type SafeNotificationDestination =
  | { kind: 'case'; caseReference: string; section: CaseSectionId; label?: string }
  | { kind: 'preferences'; label?: string }
  | { kind: 'help'; label?: string }
  | { kind: 'detail'; notificationId: string; label?: string };

function mapNavKindToCaseSection(kind: NotificationNavigationDescriptor['kind']): CaseSectionId | null {
  switch (kind) {
    case 'case_overview':
      return 'overview';
    case 'case_journey':
      return 'journey';
    case 'case_evidence':
      return 'evidence';
    case 'case_communication':
      return 'communication';
    case 'case_resolution':
      return 'resolution';
    default:
      return null;
  }
}

/**
 * Resolves closed-allowlist navigation actions for an authoritative notification
 * without executing arbitrary URLs, hash strings, or message text.
 */
export function resolveNotificationDestinations(
  item: AuthoritativeCitizenNotification
): SafeNotificationDestination[] {
  const destinations: SafeNotificationDestination[] = [];

  for (const desc of item.navigationDescriptors) {
    const section = mapNavKindToCaseSection(desc.kind);
    if (section && desc.caseReference) {
      const parsed = parseCaseReferenceParam(desc.caseReference);
      if (parsed.valid) {
        destinations.push({
          kind: 'case',
          caseReference: parsed.referenceId,
          section,
          label: desc.label,
        });
      }
      continue;
    }

    if (desc.kind === 'preferences') {
      destinations.push({ kind: 'preferences', label: desc.label });
    } else if (desc.kind === 'help') {
      destinations.push({ kind: 'help', label: desc.label });
    } else if (desc.kind === 'notification_detail') {
      destinations.push({
        kind: 'detail',
        notificationId: item.notificationId,
        label: desc.label,
      });
    }
  }

  // Fallback strictly from structured `caseReference` + structured `category` when descriptors omitted.
  if (destinations.length === 0 && item.caseReference) {
    const parsed = parseCaseReferenceParam(item.caseReference);
    if (parsed.valid) {
      let section: CaseSectionId = 'overview';
      if (item.category === 'case_development') section = 'journey';
      else if (
        item.category === 'departmental_communication' ||
        item.category === 'information_request'
      ) {
        section = 'communication';
      } else if (item.category === 'evidence_update') {
        section = 'evidence';
      } else if (
        item.category === 'resolution_decision' ||
        item.category === 'decision_amendment' ||
        item.category === 'appeal_update' ||
        item.category === 'reopening_update'
      ) {
        section = 'resolution';
      }
      destinations.push({
        kind: 'case',
        caseReference: parsed.referenceId,
        section,
      });
    }
  }

  return destinations;
}
