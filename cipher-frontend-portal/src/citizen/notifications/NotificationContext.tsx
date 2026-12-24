import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { useCitizenAuth } from '../auth/AuthContext';
import { CaseResourceState } from '../cases/caseTypes';
import { ServiceError } from '../domain/types';
import { createCorrelationId } from '../domain/validation';
import { useCitizenServices } from '../state/CitizenServicesContext';
import { mergeAndDeduplicateNotifications } from './notificationSelectors';
import {
  AuthoritativeCitizenNotification,
  NotificationPageResult,
  NotificationReadMutationState,
} from './notificationTypes';
import {
  validateNotificationPagePayload,
  validateUnreadCountPayload,
} from './notificationValidation';

interface NotificationPagination {
  hasMore: boolean;
  nextCursor: string | null;
  loadingMore: boolean;
}

interface NotificationContextValue {
  unreadCountState: CaseResourceState<number>;
  notificationsState: CaseResourceState<AuthoritativeCitizenNotification[]>;
  pagination: NotificationPagination;
  readMutations: Record<string, NotificationReadMutationState>;
  newlyArrivedIds: ReadonlySet<string>;
  consumedSignalIdsRef: React.MutableRefObject<Set<string>>;
  loadInitialNotifications: () => Promise<void>;
  refreshNotifications: () => Promise<void>;
  loadMoreNotifications: () => Promise<void>;
  refreshUnreadCount: () => Promise<void>;
  markNotificationRead: (notificationId: string) => Promise<void>;
  markNotificationUnread: (notificationId: string) => Promise<void>;
  reconcileReadMutation: (notificationId: string) => Promise<void>;
  clearProtectedNotificationState: (
    authState?: { status: 'unauthenticated' | 'forbidden'; message: string }
  ) => void;
}

const NotificationContext = createContext<NotificationContextValue | null>(null);

function isAuthError(
  error: ServiceError
): error is Extract<ServiceError, { kind: 'unauthenticated' | 'forbidden' }> {
  return error.kind === 'unauthenticated' || error.kind === 'forbidden';
}

export const NotificationProvider: React.FC<{ children: React.ReactNode }> = ({
  children,
}) => {
  const { services, capabilities } = useCitizenServices();
  const { status: authStatus, user: authUser } = useCitizenAuth();
  const activeUserIdRef = useRef<string | null>(null);

  const [unreadCountState, setUnreadCountState] = useState<CaseResourceState<number>>({
    status: 'loading',
  });
  const [notificationsState, setNotificationsState] = useState<
    CaseResourceState<AuthoritativeCitizenNotification[]>
  >({ status: 'idle' });
  const [pagination, setPagination] = useState<NotificationPagination>({
    hasMore: false,
    nextCursor: null,
    loadingMore: false,
  });
  const [readMutations, setReadMutations] = useState<
    Record<string, NotificationReadMutationState>
  >({});
  const [newlyArrivedIds, setNewlyArrivedIds] = useState<Set<string>>(new Set());

  const consumedSignalIdsRef = useRef<Set<string>>(new Set());
  const knownIdsRef = useRef<Set<string>>(new Set());
  const hasInitialBaselineRef = useRef(false);

  const sessionGenRef = useRef(0);
  const countAbortRef = useRef<AbortController | null>(null);
  const listAbortRef = useRef<AbortController | null>(null);
  const readLocksRef = useRef<Set<string>>(new Set());

  const listStateRef = useRef(notificationsState);
  listStateRef.current = notificationsState;
  const countStateRef = useRef(unreadCountState);
  countStateRef.current = unreadCountState;

  const clearProtectedNotificationState = useCallback(
    (authState?: { status: 'unauthenticated' | 'forbidden'; message: string }) => {
      sessionGenRef.current += 1;
      countAbortRef.current?.abort();
      listAbortRef.current?.abort();
      readLocksRef.current.clear();
      knownIdsRef.current.clear();
      consumedSignalIdsRef.current.clear();
      hasInitialBaselineRef.current = false;
      setNewlyArrivedIds(new Set());
      setReadMutations({});
      setPagination({ hasMore: false, nextCursor: null, loadingMore: false });

      if (authState) {
        setUnreadCountState(authState);
        setNotificationsState(authState);
      } else {
        setUnreadCountState({ status: 'idle' });
        setNotificationsState({ status: 'idle' });
      }
    },
    []
  );

  const refreshUnreadCount = useCallback(async () => {
    countAbortRef.current?.abort();
    const controller = new AbortController();
    countAbortRef.current = controller;
    const gen = sessionGenRef.current;

    const prior =
      countStateRef.current.status === 'available' ||
      countStateRef.current.status === 'refreshing' ||
      countStateRef.current.status === 'stale'
        ? countStateRef.current
        : null;

    if (prior) {
      setUnreadCountState({ status: 'refreshing', data: prior.data, fetchedAt: prior.fetchedAt });
    } else {
      setUnreadCountState({ status: 'loading' });
    }

    try {
      const res = await services.notifications.getUnreadCount(controller.signal);
      if (gen !== sessionGenRef.current || controller.signal.aborted) return;

      if (res.ok) {
        const validCount = validateUnreadCountPayload(res.data);
        if (validCount === null) {
          setUnreadCountState({
            status: 'error',
            error: {
              kind: 'malformed_response',
              message: 'Unread count response format was invalid.',
            },
          });
          return;
        }
        setUnreadCountState({
          status: 'available',
          data: validCount,
          fetchedAt: new Date().toISOString(),
        });
        return;
      }

      if (isAuthError(res.error)) {
        clearProtectedNotificationState({ status: res.error.kind, message: res.error.message });
        return;
      }
      if (res.error.kind === 'unavailable') {
        setUnreadCountState({ status: 'unavailable', reason: res.error.message });
        return;
      }
      if (prior) {
        setUnreadCountState({
          status: 'stale',
          data: prior.data,
          fetchedAt: prior.fetchedAt,
          staleReason: 'Unable to refresh unread count.',
          error: res.error,
        });
      } else {
        setUnreadCountState({ status: 'error', error: res.error });
      }
    } catch {
      if (gen !== sessionGenRef.current || controller.signal.aborted) return;
      if (!prior) {
        setUnreadCountState({
          status: 'error',
          error: { kind: 'unknown', message: 'Unable to query unread count.' },
        });
      }
    }
  }, [clearProtectedNotificationState, services.notifications]);

  useEffect(() => {
    if (authStatus === 'loading') {
      return;
    }
    if (authStatus === 'unauthenticated') {
      clearProtectedNotificationState();
      activeUserIdRef.current = null;
      return;
    }
    const nextUserId = authUser?.id ?? null;
    if (activeUserIdRef.current && activeUserIdRef.current !== nextUserId) {
      clearProtectedNotificationState();
    }
    activeUserIdRef.current = nextUserId;
    void refreshUnreadCount();
    return () => {
      countAbortRef.current?.abort();
      listAbortRef.current?.abort();
    };
  }, [authStatus, authUser?.id, clearProtectedNotificationState, refreshUnreadCount]);

  const fetchNotifications = useCallback(
    async (mode: 'initial' | 'refresh' | 'append', cursor?: string | null) => {
      listAbortRef.current?.abort();
      const controller = new AbortController();
      listAbortRef.current = controller;
      const gen = sessionGenRef.current;

      const priorList =
        listStateRef.current.status === 'available' ||
        listStateRef.current.status === 'refreshing' ||
        listStateRef.current.status === 'stale'
          ? listStateRef.current
          : null;

      if (mode === 'append') {
        setPagination((prev) => ({ ...prev, loadingMore: true }));
      } else if (mode === 'refresh' && priorList) {
        setNotificationsState({
          status: 'refreshing',
          data: priorList.data,
          fetchedAt: priorList.fetchedAt,
        });
      } else {
        setNotificationsState({ status: 'loading' });
      }

      try {
        const res = services.notifications.listPage
          ? await services.notifications.listPage(cursor ?? null, controller.signal)
          : await services.notifications.list(controller.signal);

        if (gen !== sessionGenRef.current || controller.signal.aborted) return;

        if (!res.ok) {
          setPagination((prev) => ({ ...prev, loadingMore: false }));
          if (isAuthError(res.error)) {
            clearProtectedNotificationState({ status: res.error.kind, message: res.error.message });
            return;
          }
          if (res.error.kind === 'unavailable') {
            setNotificationsState({ status: 'unavailable', reason: res.error.message });
            return;
          }
          if (priorList) {
            setNotificationsState({
              status: 'stale',
              data: priorList.data,
              fetchedAt: priorList.fetchedAt,
              staleReason: 'Unable to refresh updates.',
              error: res.error,
            });
          } else {
            setNotificationsState({ status: 'error', error: res.error });
          }
          return;
        }

        const page: NotificationPageResult | null = validateNotificationPagePayload(res.data);
        if (!page) {
          setPagination((prev) => ({ ...prev, loadingMore: false }));
          setNotificationsState({
            status: 'error',
            error: {
              kind: 'malformed_response',
              message: 'Received an invalid notification response payload.',
            },
          });
          return;
        }

        // Record genuinely new incremental arrivals ONLY after an initial baseline exists.
        if (mode === 'refresh' && hasInitialBaselineRef.current) {
          const fresh = new Set<string>();
          for (const item of page.items) {
            if (
              !knownIdsRef.current.has(item.notificationId) &&
              !consumedSignalIdsRef.current.has(item.notificationId)
            ) {
              fresh.add(item.notificationId);
            }
          }
          if (fresh.size > 0) {
            setNewlyArrivedIds(fresh);
          }
        }

        page.items.forEach((item) => knownIdsRef.current.add(item.notificationId));
        hasInitialBaselineRef.current = true;

        const merged =
          mode === 'append' && priorList
            ? mergeAndDeduplicateNotifications(priorList.data, page.items, 'append')
            : mergeAndDeduplicateNotifications([], page.items, 'replace');

        setPagination({
          hasMore: page.hasMore,
          nextCursor: page.nextCursor,
          loadingMore: false,
        });

        if (merged.length === 0) {
          setNotificationsState({
            status: 'empty',
            message: 'No updates recorded for your session.',
          });
        } else {
          setNotificationsState({
            status: 'available',
            data: merged,
            fetchedAt: new Date().toISOString(),
          });
        }
      } catch {
        if (gen !== sessionGenRef.current || controller.signal.aborted) return;
        setPagination((prev) => ({ ...prev, loadingMore: false }));
        const err: ServiceError = {
          kind: 'unknown',
          message: 'Unable to load updates.',
        };
        if (priorList) {
          setNotificationsState({
            status: 'stale',
            data: priorList.data,
            fetchedAt: priorList.fetchedAt,
            staleReason: 'Unable to refresh updates.',
            error: err,
          });
        } else {
          setNotificationsState({ status: 'error', error: err });
        }
      }
    },
    [clearProtectedNotificationState, services.notifications]
  );

  const loadInitialNotifications = useCallback(async () => {
    if (listStateRef.current.status !== 'idle') return;
    await fetchNotifications('initial');
  }, [fetchNotifications]);

  const refreshNotifications = useCallback(async () => {
    await Promise.all([fetchNotifications('refresh'), refreshUnreadCount()]);
  }, [fetchNotifications, refreshUnreadCount]);

  const loadMoreNotifications = useCallback(async () => {
    if (!pagination.hasMore || !pagination.nextCursor || pagination.loadingMore) return;
    await fetchNotifications('append', pagination.nextCursor);
  }, [fetchNotifications, pagination]);

  const runReadMutation = useCallback(
    async (notificationId: string, target: 'read' | 'unread') => {
      if (!capabilities.notificationReadMutation.available) return;
      if (readLocksRef.current.has(notificationId)) return;
      const fn =
        target === 'read' ? services.notifications.markRead : services.notifications.markUnread;
      if (!fn) return;

      readLocksRef.current.add(notificationId);
      const correlationId = createCorrelationId();
      const gen = sessionGenRef.current;

      setReadMutations((prev) => ({
        ...prev,
        [notificationId]: { status: 'pending', correlationId },
      }));

      try {
        const res = await fn(notificationId, correlationId);
        if (gen !== sessionGenRef.current) return;
        readLocksRef.current.delete(notificationId);

        if (res.ok) {
          setNotificationsState((prev) => {
            if (prev.status !== 'available' && prev.status !== 'stale') return prev;
            return {
              ...prev,
              data: prev.data.map((item) =>
                item.notificationId === notificationId
                  ? { ...item, readState: res.data.readState, readAt: res.data.readAt }
                  : item
              ),
            };
          });
          setReadMutations((prev) => ({
            ...prev,
            [notificationId]: { status: 'confirmed', correlationId },
          }));

          if (
            typeof res.data.updatedUnreadCount === 'number' &&
            Number.isInteger(res.data.updatedUnreadCount) &&
            res.data.updatedUnreadCount >= 0
          ) {
            setUnreadCountState({
              status: 'available',
              data: res.data.updatedUnreadCount,
              fetchedAt: new Date().toISOString(),
            });
          } else {
            void refreshUnreadCount();
          }
          return;
        }

        if (isAuthError(res.error)) {
          clearProtectedNotificationState({ status: res.error.kind, message: res.error.message });
          return;
        }

        if (
          res.error.kind === 'uncertain' ||
          res.error.kind === 'timeout' ||
          res.error.kind === 'network' ||
          res.error.kind === 'malformed_response'
        ) {
          setReadMutations((prev) => ({
            ...prev,
            [notificationId]: {
              status: 'uncertain',
              correlationId,
              message: res.error.message,
              error: res.error,
            },
          }));
        } else {
          setReadMutations((prev) => ({
            ...prev,
            [notificationId]: { status: 'failed', correlationId, error: res.error },
          }));
        }
      } catch {
        if (gen !== sessionGenRef.current) return;
        readLocksRef.current.delete(notificationId);
        setReadMutations((prev) => ({
          ...prev,
          [notificationId]: {
            status: 'uncertain',
            correlationId,
            message: 'Unable to confirm whether read state changed.',
          },
        }));
      }
    },
    [
      capabilities.notificationReadMutation.available,
      clearProtectedNotificationState,
      refreshUnreadCount,
      services.notifications.markRead,
      services.notifications.markUnread,
    ]
  );

  const reconcileReadMutation = useCallback(
    async (notificationId: string) => {
      const current = readMutations[notificationId];
      if (
        !current ||
        current.status !== 'uncertain' ||
        !current.correlationId ||
        !services.notifications.reconcileReadMutation
      ) {
        return;
      }
      const gen = sessionGenRef.current;
      const correlationId = current.correlationId;
      setReadMutations((prev) => ({
        ...prev,
        [notificationId]: { status: 'pending', correlationId },
      }));

      try {
        const res = await services.notifications.reconcileReadMutation(
          notificationId,
          correlationId
        );
        if (gen !== sessionGenRef.current) return;
        if (res.ok && res.data) {
          const updated = res.data;
          setNotificationsState((prev) => {
            if (prev.status !== 'available' && prev.status !== 'stale') return prev;
            return {
              ...prev,
              data: prev.data.map((item) =>
                item.notificationId === notificationId
                  ? { ...item, readState: updated.readState, readAt: updated.readAt }
                  : item
              ),
            };
          });
          setReadMutations((prev) => ({
            ...prev,
            [notificationId]: { status: 'confirmed', correlationId },
          }));
          void refreshUnreadCount();
        } else if (res.ok && res.data === null) {
          setReadMutations((prev) => ({
            ...prev,
            [notificationId]: { status: 'idle' },
          }));
        } else if (!res.ok) {
          setReadMutations((prev) => ({
            ...prev,
            [notificationId]: {
              status: 'uncertain',
              correlationId,
              message: res.error.message,
              error: res.error,
            },
          }));
        }
      } catch {
        if (gen !== sessionGenRef.current) return;
        setReadMutations((prev) => ({
          ...prev,
          [notificationId]: {
            status: 'uncertain',
            correlationId,
            message: 'Reconciliation check could not be completed.',
          },
        }));
      }
    },
    [readMutations, refreshUnreadCount, services.notifications]
  );

  return (
    <NotificationContext.Provider
      value={{
        unreadCountState,
        notificationsState,
        pagination,
        readMutations,
        newlyArrivedIds,
        consumedSignalIdsRef,
        loadInitialNotifications,
        refreshNotifications,
        loadMoreNotifications,
        refreshUnreadCount,
        markNotificationRead: (id) => runReadMutation(id, 'read'),
        markNotificationUnread: (id) => runReadMutation(id, 'unread'),
        reconcileReadMutation,
        clearProtectedNotificationState,
      }}
    >
      {children}
    </NotificationContext.Provider>
  );
};

export function useCitizenNotifications(): NotificationContextValue {
  const ctx = useContext(NotificationContext);
  if (!ctx) {
    throw new Error('useCitizenNotifications must be used inside NotificationProvider.');
  }
  return ctx;
}
