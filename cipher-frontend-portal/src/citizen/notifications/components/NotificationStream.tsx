import React, { useEffect, useMemo, useState } from 'react';
import {
  ArrowRight,
  Bell,
  Check,
  FileCheck2,
  FolderOpen,
  MessageSquare,
  RefreshCw,
  Scale,
  SlidersHorizontal,
} from 'lucide-react';
import { LanguageCode } from '../../../types/cipher';
import { EditorialArrival } from '../../components/motion/EditorialArrival';
import { OperationalStatePanel } from '../../components/OperationalStatePanel';
import { Button } from '../../components/ui/Button';
import { StatusIndicator } from '../../components/ui/StatusIndicator';
import { InlineNotice, Surface } from '../../components/ui/Surface';
import { CITIZEN_COPY } from '../../i18n/citizenCopy';
import { useCitizenServices } from '../../state/CitizenServicesContext';
import { BrassSignal } from '../motion/BrassSignal';
import { useCitizenNotifications } from '../NotificationContext';
import {
  resolveNotificationDestinations,
  SafeNotificationDestination,
} from '../notificationNavigation';
import {
  filterLoadedNotifications,
  hasSupportedActionRequiredState,
  hasSupportedUnreadState,
} from '../notificationSelectors';
import {
  AuthoritativeCitizenNotification,
  NotificationCategory,
  NotificationFilterKind,
} from '../notificationTypes';
import {
  getDestinationButtonLabel,
  NotificationDetailSurface,
} from './NotificationDetailSurface';

interface NotificationStreamProps {
  language: LanguageCode;
  onOpenPreferences: () => void;
  onNavigateDestination: (dest: SafeNotificationDestination) => void;
}

function getCategoryIcon(category: NotificationCategory) {
  switch (category) {
    case 'departmental_communication':
    case 'information_request':
      return MessageSquare;
    case 'resolution_decision':
    case 'decision_amendment':
    case 'appeal_update':
    case 'reopening_update':
      return Scale;
    case 'evidence_update':
    case 'registration':
      return FileCheck2;
    case 'case_development':
      return FolderOpen;
    default:
      return Bell;
  }
}

function formatIsoTimestamp(iso: string, language: LanguageCode): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  const locale = language === 'hi' ? 'hi-IN' : language === 'mr' ? 'mr-IN' : 'en-IN';
  try {
    return dt.toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' });
  } catch {
    return iso;
  }
}

/**
 * Editorial Citizen Update Stream (`#/portal/updates`).
 * Consumes the canonical `NotificationContext`, enforces independent read-state
 * and action-required distinctions, avoids nested interactive rows, and remains
 * truthfully unavailable when backend contracts are disconnected.
 */
export const NotificationStream: React.FC<NotificationStreamProps> = ({
  language,
  onOpenPreferences,
  onNavigateDestination,
}) => {
  const { capabilities } = useCitizenServices();
  const {
    notificationsState,
    pagination,
    readMutations,
    newlyArrivedIds,
    consumedSignalIdsRef,
    loadInitialNotifications,
    refreshNotifications,
    loadMoreNotifications,
    markNotificationRead,
    markNotificationUnread,
    reconcileReadMutation,
  } = useCitizenNotifications();

  const copy = CITIZEN_COPY[language].notifications;
  const pagesCopy = CITIZEN_COPY[language].pages;

  const [activeFilter, setActiveFilter] = useState<NotificationFilterKind>('all');
  const [selectedNotification, setSelectedNotification] =
    useState<AuthoritativeCitizenNotification | null>(null);

  useEffect(() => {
    void loadInitialNotifications();
  }, [loadInitialNotifications]);

  const loadedItems = useMemo(() => {
    if (
      notificationsState.status === 'available' ||
      notificationsState.status === 'refreshing' ||
      notificationsState.status === 'stale'
    ) {
      return notificationsState.data;
    }
    return null;
  }, [notificationsState]);

  const supportsUnreadFilter = useMemo(
    () => (loadedItems ? hasSupportedUnreadState(loadedItems) : false),
    [loadedItems]
  );

  const supportsActionFilter = useMemo(
    () => (loadedItems ? hasSupportedActionRequiredState(loadedItems) : false),
    [loadedItems]
  );

  const filteredItems = useMemo(() => {
    if (!loadedItems) return [];
    return filterLoadedNotifications(loadedItems, activeFilter);
  }, [activeFilter, loadedItems]);

  const categoryLabel = (category: NotificationCategory): string => {
    return copy.categories[category] ?? copy.categories.other;
  };

  return (
    <section aria-labelledby="updates-heading" className="max-w-[860px] space-y-8 pb-10">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div className="space-y-1.5">
          <span className="citizen-eyebrow block text-[10.5px] devanagari-safe">
            {copy.eyebrow}
          </span>
          <EditorialArrival
            titleId="updates-heading"
            title={pagesCopy.updatesTitle}
            subtitle={pagesCopy.updatesSubtitle}
          />
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          {capabilities.notifications.available && (
            <Button
              variant="secondary"
              size="md"
              disabled={notificationsState.status === 'refreshing'}
              onClick={() => void refreshNotifications()}
              className="devanagari-safe"
            >
              <RefreshCw
                className={`w-4 h-4 text-[var(--citizen-brass-text)] ${
                  notificationsState.status === 'refreshing' ? 'animate-spin' : ''
                }`}
                aria-hidden="true"
              />
              <span>
                {notificationsState.status === 'refreshing'
                  ? copy.refreshingBtn
                  : copy.refreshBtn}
              </span>
            </Button>
          )}
          <Button
            variant="secondary"
            size="md"
            onClick={onOpenPreferences}
            className="devanagari-safe"
          >
            <SlidersHorizontal
              className="w-4 h-4 text-[var(--citizen-brass-text)]"
              aria-hidden="true"
            />
            <span>{copy.preferencesBtn}</span>
          </Button>
        </div>
      </div>

      {(notificationsState.status === 'idle' || notificationsState.status === 'loading') && (
        <OperationalStatePanel
          kind="loading"
          title={copy.loadingTitle}
          description={copy.loadingBody}
        />
      )}

      {notificationsState.status === 'unavailable' && (
        <OperationalStatePanel
          kind="unavailable"
          title={pagesCopy.updatesUnavailableTitle}
          description={pagesCopy.updatesUnavailableBody}
        />
      )}

      {notificationsState.status === 'unauthenticated' && (
        <OperationalStatePanel
          kind="unauthenticated"
          title={CITIZEN_COPY[language].cases.states.unauthenticatedTitle}
          description={notificationsState.message}
        />
      )}

      {notificationsState.status === 'forbidden' && (
        <OperationalStatePanel
          kind="forbidden"
          title={CITIZEN_COPY[language].cases.states.forbiddenTitle}
          description={notificationsState.message}
        />
      )}

      {notificationsState.status === 'error' && (
        <OperationalStatePanel
          kind="error"
          title={copy.errorTitle}
          description={notificationsState.error.message}
          actionLabel={copy.retryBtn}
          onAction={() => void refreshNotifications()}
        />
      )}

      {notificationsState.status === 'empty' && (
        <OperationalStatePanel
          kind="empty"
          title={copy.emptyTitle}
          description={copy.emptyBody}
        />
      )}

      {loadedItems !== null && (
        <div className="space-y-5">
          {notificationsState.status === 'stale' && (
            <InlineNotice variant="warning" className="devanagari-safe">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span>
                  {copy.staleNotice} ({notificationsState.error.message})
                </span>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => void refreshNotifications()}
                >
                  {copy.retryBtn}
                </Button>
              </div>
            </InlineNotice>
          )}

          {/* Supported Filters */}
          <div className="space-y-2">
            <div
              role="group"
              aria-label={copy.filtersAriaLabel}
              className="flex flex-wrap gap-2"
            >
              {(
                [
                  { id: 'all', label: copy.filterAll, enabled: true },
                  {
                    id: 'action_required',
                    label: copy.filterActionRequired,
                    enabled: supportsActionFilter,
                  },
                  { id: 'unread', label: copy.filterUnread, enabled: supportsUnreadFilter },
                ] as const
              ).map((chip) => {
                const selected = activeFilter === chip.id;
                return (
                  <button
                    key={chip.id}
                    type="button"
                    disabled={!chip.enabled}
                    aria-pressed={selected}
                    onClick={() => setActiveFilter(chip.id)}
                    className={`px-3.5 min-h-[40px] rounded-[var(--citizen-radius-md)] border text-xs font-medium transition-colors devanagari-safe disabled:opacity-50 disabled:cursor-not-allowed ${
                      selected
                        ? 'bg-[var(--citizen-navy)] text-white border-[var(--citizen-navy)]'
                        : 'bg-[var(--citizen-surface-pure)] text-[var(--citizen-text-secondary)] border-[var(--citizen-border)] hover:border-[var(--citizen-navy)] hover:text-[var(--citizen-navy)]'
                    }`}
                  >
                    {chip.label}
                  </button>
                );
              })}
            </div>
            <p className="text-[11px] text-[var(--citizen-text-muted)] devanagari-safe">
              {copy.localFilterScopeNote}
            </p>
          </div>

          {filteredItems.length === 0 ? (
            <OperationalStatePanel
              kind="empty"
              title={copy.emptyFilterTitle}
              description={copy.emptyFilterBody}
              actionLabel={copy.clearFilterBtn}
              onAction={() => setActiveFilter('all')}
            />
          ) : (
            <Surface level={1} padding="none" className="divide-y divide-[var(--citizen-border)]">
              {filteredItems.map((item) => {
                const Icon = getCategoryIcon(item.category);
                const destinations = resolveNotificationDestinations(item).filter(
                  (d) => d.kind !== 'detail'
                );
                const primaryDest = destinations[0] ?? null;
                const readMutation = readMutations[item.notificationId];
                const isNewArrival = newlyArrivedIds.has(item.notificationId);

                return (
                  <div
                    key={item.notificationId}
                    className={`px-4 sm:px-6 py-4 space-y-2.5 ${
                      item.readState === 'unread' ? 'bg-[var(--citizen-surface-pure)]' : ''
                    }`}
                  >
                    <BrassSignal
                      notificationId={item.notificationId}
                      isNewArrival={isNewArrival}
                      consumedSignalIdsRef={consumedSignalIdsRef}
                    >
                      <div className="space-y-2">
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div className="flex items-start gap-3 min-w-0">
                            <div className="w-8 h-8 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-canvas)] border border-[var(--citizen-border)] flex items-center justify-center shrink-0 mt-0.5">
                              <Icon
                                className="w-4 h-4 text-[var(--citizen-brass-text)]"
                                aria-hidden="true"
                              />
                            </div>
                            <div className="min-w-0 space-y-1">
                              <div className="flex flex-wrap items-center gap-2">
                                <span className="text-[11px] font-mono uppercase tracking-[0.08em] text-[var(--citizen-text-muted)] devanagari-safe">
                                  {categoryLabel(item.category)}
                                </span>
                                {item.readState === 'unread' && (
                                  <StatusIndicator
                                    kind="citizen_provided"
                                    label={copy.unreadBadge}
                                  />
                                )}
                                {item.actionRequired === true && (
                                  <StatusIndicator
                                    kind="review_needed"
                                    label={copy.actionRequiredBadge}
                                  />
                                )}
                                {item.urgency === 'urgent' && (
                                  <StatusIndicator kind="error" label={copy.urgentBadge} />
                                )}
                              </div>

                              <h2 className="font-heading text-sm sm:text-base font-bold text-[var(--citizen-navy)]">
                                {item.title}
                              </h2>
                            </div>
                          </div>

                          <time
                            dateTime={item.createdAt}
                            className="font-mono text-[11px] text-[var(--citizen-text-muted)] shrink-0"
                          >
                            {formatIsoTimestamp(item.createdAt, language)}
                          </time>
                        </div>

                        <p className="text-sm text-[var(--citizen-text-secondary)] leading-relaxed pl-11">
                          {item.summary}
                        </p>

                        <div className="flex flex-wrap items-center justify-between gap-2 pl-11 pt-1">
                          <div className="flex flex-wrap items-center gap-3 text-xs text-[var(--citizen-text-muted)]">
                            {item.caseReference && (
                              <span className="font-mono font-semibold text-[var(--citizen-navy)]">
                                {item.caseReference}
                              </span>
                            )}
                            {item.deadlineAt && (
                              <span className="devanagari-safe">
                                {copy.deadlineLabel}:{' '}
                                {formatIsoTimestamp(item.deadlineAt, language)}
                              </span>
                            )}
                          </div>

                          <div className="flex flex-wrap items-center gap-2">
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={() => setSelectedNotification(item)}
                              className="devanagari-safe"
                            >
                              {copy.inspectBtn}
                            </Button>

                            {capabilities.notificationReadMutation.available &&
                              item.readState === 'unread' && (
                                <Button
                                  variant="secondary"
                                  size="sm"
                                  disabled={readMutation?.status === 'pending'}
                                  onClick={() => void markNotificationRead(item.notificationId)}
                                  className="devanagari-safe"
                                >
                                  <Check className="w-3.5 h-3.5" aria-hidden="true" />
                                  <span>
                                    {readMutation?.status === 'pending'
                                      ? copy.updatingReadBtn
                                      : copy.markReadBtn}
                                  </span>
                                </Button>
                              )}

                            {primaryDest && (
                              <Button
                                variant="primary"
                                size="sm"
                                onClick={() => onNavigateDestination(primaryDest)}
                                className="devanagari-safe"
                              >
                                <span>{getDestinationButtonLabel(primaryDest, copy)}</span>
                                <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                              </Button>
                            )}
                          </div>
                        </div>

                        {readMutation?.status === 'uncertain' && (
                          <div className="pl-11 pt-1">
                            <InlineNotice variant="warning" className="devanagari-safe">
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <span>
                                  {readMutation.message || copy.readMutationUncertain}
                                </span>
                                <Button
                                  variant="secondary"
                                  size="sm"
                                  onClick={() => void reconcileReadMutation(item.notificationId)}
                                >
                                  {copy.reconcileReadBtn}
                                </Button>
                              </div>
                            </InlineNotice>
                          </div>
                        )}
                      </div>
                    </BrassSignal>
                  </div>
                );
              })}
            </Surface>
          )}

          {pagination.hasMore && pagination.nextCursor && (
            <div className="pt-2 flex justify-center">
              <Button
                variant="secondary"
                size="md"
                disabled={pagination.loadingMore}
                onClick={() => void loadMoreNotifications()}
                className="devanagari-safe"
              >
                {pagination.loadingMore ? copy.loadingMoreBtn : copy.loadMoreBtn}
              </Button>
            </div>
          )}
        </div>
      )}

      <p className="text-xs text-[var(--citizen-text-muted)] leading-relaxed pt-2 border-t border-[var(--citizen-border)] devanagari-safe">
        {copy.supportingGuidance}
      </p>

      <NotificationDetailSurface
        notification={selectedNotification}
        language={language}
        capabilities={capabilities}
        mutationState={
          selectedNotification ? readMutations[selectedNotification.notificationId] : undefined
        }
        onClose={() => setSelectedNotification(null)}
        onMarkRead={(id) => void markNotificationRead(id)}
        onMarkUnread={(id) => void markNotificationUnread(id)}
        onReconcileRead={(id) => void reconcileReadMutation(id)}
        onNavigateDestination={onNavigateDestination}
      />
    </section>
  );
};
