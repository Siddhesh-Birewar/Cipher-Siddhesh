import React from 'react';
import { ArrowRight, Check, Clock, MailOpen, ShieldAlert } from 'lucide-react';
import { LanguageCode } from '../../../types/cipher';
import { CaseSectionId } from '../../cases/caseTypes';
import { Button } from '../../components/ui/Button';
import { StatusIndicator } from '../../components/ui/StatusIndicator';
import { InlineNotice } from '../../components/ui/Surface';
import { FloatingSurface } from '../../contextual/FloatingSurface';
import { CapabilityAvailabilityMap } from '../../domain/types';
import { CITIZEN_COPY } from '../../i18n/citizenCopy';
import {
  resolveNotificationDestinations,
  SafeNotificationDestination,
} from '../notificationNavigation';
import {
  AuthoritativeCitizenNotification,
  NotificationReadMutationState,
} from '../notificationTypes';

interface NotificationDetailSurfaceProps {
  notification: AuthoritativeCitizenNotification | null;
  language: LanguageCode;
  capabilities: CapabilityAvailabilityMap;
  mutationState?: NotificationReadMutationState;
  onClose: () => void;
  onMarkRead: (id: string) => void;
  onMarkUnread: (id: string) => void;
  onReconcileRead: (id: string) => void;
  onNavigateDestination: (dest: SafeNotificationDestination) => void;
}

function formatDate(iso: string | null, language: LanguageCode): string | null {
  if (!iso) return null;
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  const locale = language === 'hi' ? 'hi-IN' : language === 'mr' ? 'mr-IN' : 'en-IN';
  try {
    return parsed.toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' });
  } catch {
    return iso;
  }
}

export function getDestinationButtonLabel(
  dest: SafeNotificationDestination,
  copy: (typeof CITIZEN_COPY)['en']['notifications']
): string {
  if (dest.label) return dest.label;
  if (dest.kind === 'preferences') return copy.navPreferencesBtn;
  if (dest.kind === 'help') return copy.navHelpBtn;
  if (dest.kind === 'detail') return copy.inspectBtn;
  const sectionLabels: Record<CaseSectionId, string> = {
    overview: copy.navCaseOverviewBtn,
    journey: copy.navCaseJourneyBtn,
    evidence: copy.navCaseEvidenceBtn,
    communication: copy.navCaseCommunicationBtn,
    resolution: copy.navCaseResolutionBtn,
  };
  return sectionLabels[dest.section];
}

/**
 * Focused contextual notification inspection surface.
 * Displays full authoritative notification content and safe mapped navigation
 * without duplicating case dossiers or embedding remote documents.
 */
export const NotificationDetailSurface: React.FC<NotificationDetailSurfaceProps> = ({
  notification,
  language,
  capabilities,
  mutationState,
  onClose,
  onMarkRead,
  onMarkUnread,
  onReconcileRead,
  onNavigateDestination,
}) => {
  const copy = CITIZEN_COPY[language].notifications;
  const closeLabel = CITIZEN_COPY[language].surfaces.closeSurface;

  const destinations = notification
    ? resolveNotificationDestinations(notification).filter((d) => d.kind !== 'detail')
    : [];

  const isPending = mutationState?.status === 'pending';
  const canMutateRead = capabilities.notificationReadMutation.available;

  return (
    <FloatingSurface
      open={notification !== null}
      title={notification ? notification.title : copy.detailModalTitle}
      closeLabel={closeLabel}
      variant="modal"
      widthClass="max-w-[600px]"
      onClose={onClose}
    >
      {notification && (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center gap-2">
            {notification.readState === 'unread' && (
              <StatusIndicator kind="citizen_provided" label={copy.unreadBadge} />
            )}
            {notification.readState === 'read' && (
              <StatusIndicator kind="info" label={copy.readBadge} />
            )}
            {notification.actionRequired === true && (
              <StatusIndicator kind="review_needed" label={copy.actionRequiredBadge} />
            )}
            {notification.urgency === 'urgent' && (
              <StatusIndicator kind="error" label={copy.urgentBadge} />
            )}
          </div>

          <p className="text-sm text-[var(--citizen-text-primary)] whitespace-pre-wrap leading-relaxed">
            {notification.detail || notification.summary}
          </p>

          <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3 p-3.5 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-canvas)] border border-[var(--citizen-border)] text-xs devanagari-safe">
            <div>
              <dt className="text-[var(--citizen-text-muted)]">{copy.timestampLabel}</dt>
              <dd className="text-[var(--citizen-navy)] font-medium mt-0.5">
                {formatDate(notification.createdAt, language)}
              </dd>
            </div>
            {notification.sourceAuthority && (
              <div>
                <dt className="text-[var(--citizen-text-muted)]">{copy.sourceAuthorityLabel}</dt>
                <dd className="text-[var(--citizen-navy)] font-medium mt-0.5">
                  {notification.sourceAuthority}
                </dd>
              </div>
            )}
            {notification.caseReference && (
              <div>
                <dt className="text-[var(--citizen-text-muted)]">{copy.caseReferenceLabel}</dt>
                <dd className="font-mono font-semibold text-[var(--citizen-navy)] break-all mt-0.5">
                  {notification.caseReference}
                </dd>
              </div>
            )}
            {notification.deadlineAt && (
              <div>
                <dt className="text-[var(--citizen-text-muted)]">{copy.deadlineLabel}</dt>
                <dd className="text-[var(--citizen-navy)] font-semibold mt-0.5 inline-flex items-center gap-1">
                  <Clock className="w-3.5 h-3.5 text-[var(--citizen-brass-text)]" aria-hidden="true" />
                  <span>{formatDate(notification.deadlineAt, language)}</span>
                </dd>
              </div>
            )}
          </dl>

          {notification.actionRequired === true && (
            <InlineNotice variant="warning" className="devanagari-safe">
              <span className="inline-flex items-start gap-2">
                <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
                <span>{copy.actionRequiredDisclosure}</span>
              </span>
            </InlineNotice>
          )}

          {mutationState?.status === 'uncertain' && (
            <InlineNotice variant="warning" className="space-y-2 devanagari-safe">
              <p>{mutationState.message || copy.readMutationUncertain}</p>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => onReconcileRead(notification.notificationId)}
              >
                {copy.reconcileReadBtn}
              </Button>
            </InlineNotice>
          )}

          {mutationState?.status === 'failed' && mutationState.error && (
            <InlineNotice variant="error">{mutationState.error.message}</InlineNotice>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-[var(--citizen-border)]">
            <div className="flex flex-wrap gap-2">
              {canMutateRead && notification.readState !== 'read' && (
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={isPending}
                  onClick={() => onMarkRead(notification.notificationId)}
                  className="devanagari-safe"
                >
                  <Check className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>{isPending ? copy.updatingReadBtn : copy.markReadBtn}</span>
                </Button>
              )}
              {canMutateRead && notification.readState === 'read' && (
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={isPending}
                  onClick={() => onMarkUnread(notification.notificationId)}
                  className="devanagari-safe"
                >
                  <MailOpen className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>{isPending ? copy.updatingReadBtn : copy.markUnreadBtn}</span>
                </Button>
              )}
            </div>

            <div className="flex flex-wrap gap-2">
              {destinations.map((dest, idx) => (
                <Button
                  key={`${dest.kind}-${idx}`}
                  variant={idx === 0 ? 'primary' : 'secondary'}
                  size="md"
                  onClick={() => {
                    onNavigateDestination(dest);
                    onClose();
                  }}
                  className="devanagari-safe"
                >
                  <span>{getDestinationButtonLabel(dest, copy)}</span>
                  <ArrowRight className="w-4 h-4" aria-hidden="true" />
                </Button>
              ))}
            </div>
          </div>
        </div>
      )}
    </FloatingSurface>
  );
};
