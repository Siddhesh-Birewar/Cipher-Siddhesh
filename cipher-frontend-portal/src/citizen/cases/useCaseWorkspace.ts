import { useCallback, useEffect, useRef, useState } from 'react';
import { LanguageCode } from '../../types/cipher';
import { ServiceError } from '../domain/types';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { CitizenServices } from '../services/contracts';
import { deduplicateCaseEvents } from './caseSelectors';
import {
  CaseCommunication,
  CaseEvent,
  CaseResourceState,
  CaseWorkspaceDetail,
  CitizenCaseInformationRequest,
  RegisteredCaseEvidence,
} from './caseTypes';
import {
  validateCaseCommunicationPayload,
  validateCaseDetailPayload,
  validateCaseEventPayload,
  validateInformationRequestPayload,
  validateRegisteredEvidencePayload,
} from './caseValidation';

interface UseCaseWorkspaceResult {
  detailState: CaseResourceState<CaseWorkspaceDetail>;
  eventsState: CaseResourceState<CaseEvent[]>;
  evidenceState: CaseResourceState<RegisteredCaseEvidence[]>;
  communicationsState: CaseResourceState<CaseCommunication[]>;
  infoRequestsState: CaseResourceState<CitizenCaseInformationRequest[]>;
  eventsPagination: { hasMore: boolean; nextCursor: string | null; loadingMore: boolean };
  communicationsPagination: { hasMore: boolean; nextCursor: string | null; loadingMore: boolean };
  refreshWorkspace: () => Promise<void>;
  loadMoreEvents: () => Promise<void>;
  loadMoreCommunications: () => Promise<void>;
  appendConfirmedCommunication: (comm: CaseCommunication, targetRequestId?: string) => void;
  invalidateAuthorization: (kind: 'unauthenticated' | 'forbidden', message: string) => void;
}

function isAuthError(error: ServiceError): error is Extract<ServiceError, { kind: 'unauthenticated' | 'forbidden' }> {
  return error.kind === 'unauthenticated' || error.kind === 'forbidden';
}

/**
 * Case-scoped async state coordinator with AbortController isolation,
 * generation guards, independent per-resource states, immediate clearing on
 * authentication/authorization invalidation, and zero browser storage writes.
 */
export function useCaseWorkspace(
  referenceId: string | null,
  language: LanguageCode,
  services: CitizenServices
): UseCaseWorkspaceResult {
  const copy = CITIZEN_COPY[language].cases;

  const [detailState, setDetailState] = useState<CaseResourceState<CaseWorkspaceDetail>>({
    status: 'idle',
  });
  const [eventsState, setEventsState] = useState<CaseResourceState<CaseEvent[]>>({
    status: 'idle',
  });
  const [evidenceState, setEvidenceState] = useState<
    CaseResourceState<RegisteredCaseEvidence[]>
  >({ status: 'idle' });
  const [communicationsState, setCommunicationsState] = useState<
    CaseResourceState<CaseCommunication[]>
  >({ status: 'idle' });
  const [infoRequestsState, setInfoRequestsState] = useState<
    CaseResourceState<CitizenCaseInformationRequest[]>
  >({ status: 'idle' });

  const [eventsPagination, setEventsPagination] = useState({
    hasMore: false,
    nextCursor: null as string | null,
    loadingMore: false,
  });
  const [communicationsPagination, setCommunicationsPagination] = useState({
    hasMore: false,
    nextCursor: null as string | null,
    loadingMore: false,
  });

  const generationRef = useRef(0);
  const abortControllerRef = useRef<AbortController | null>(null);
  const activeRefIdRef = useRef<string | null>(referenceId);
  activeRefIdRef.current = referenceId;

  const detailStateRef = useRef(detailState);
  detailStateRef.current = detailState;
  const eventsStateRef = useRef(eventsState);
  eventsStateRef.current = eventsState;
  const evidenceStateRef = useRef(evidenceState);
  evidenceStateRef.current = evidenceState;
  const commsStateRef = useRef(communicationsState);
  commsStateRef.current = communicationsState;
  const infoReqStateRef = useRef(infoRequestsState);
  infoReqStateRef.current = infoRequestsState;

  const clearProtectedCaseData = useCallback(
    (kind: 'unauthenticated' | 'forbidden', message: string) => {
      const authState =
        kind === 'unauthenticated'
          ? ({ status: 'unauthenticated', message } as const)
          : ({ status: 'forbidden', message } as const);
      setDetailState(authState);
      setEventsState(authState);
      setEvidenceState(authState);
      setCommunicationsState(authState);
      setInfoRequestsState(authState);
      setEventsPagination({ hasMore: false, nextCursor: null, loadingMore: false });
      setCommunicationsPagination({ hasMore: false, nextCursor: null, loadingMore: false });
    },
    []
  );

  const loadWorkspace = useCallback(
    async (mode: 'initial' | 'refresh') => {
      abortControllerRef.current?.abort();
      const gen = ++generationRef.current;

      if (!referenceId) {
        setDetailState({ status: 'idle' });
        setEventsState({ status: 'idle' });
        setEvidenceState({ status: 'idle' });
        setCommunicationsState({ status: 'idle' });
        setInfoRequestsState({ status: 'idle' });
        setEventsPagination({ hasMore: false, nextCursor: null, loadingMore: false });
        setCommunicationsPagination({ hasMore: false, nextCursor: null, loadingMore: false });
        return;
      }

      const controller = new AbortController();
      abortControllerRef.current = controller;

      const priorDetail =
        mode === 'refresh' &&
        (detailStateRef.current.status === 'available' ||
          detailStateRef.current.status === 'refreshing' ||
          detailStateRef.current.status === 'stale')
          ? detailStateRef.current
          : null;

      if (priorDetail) {
        setDetailState({
          status: 'refreshing',
          data: priorDetail.data,
          fetchedAt: priorDetail.fetchedAt,
        });
      } else {
        setDetailState({ status: 'loading' });
        setEventsState({ status: 'loading' });
        setEvidenceState({ status: 'loading' });
        setCommunicationsState({ status: 'loading' });
        setInfoRequestsState({ status: 'loading' });
      }

      const isStale = () =>
        gen !== generationRef.current ||
        controller.signal.aborted ||
        activeRefIdRef.current !== referenceId;

      try {
        const res = await services.grievances.getByReference(referenceId, controller.signal);
        if (isStale()) return;

        if (!res.ok) {
          if (isAuthError(res.error)) {
            clearProtectedCaseData(res.error.kind, res.error.message);
            return;
          }
          if (res.error.kind === 'unavailable') {
            const unavail = { status: 'unavailable' as const, reason: res.error.message };
            setDetailState(unavail);
            setEventsState(unavail);
            setEvidenceState(unavail);
            setCommunicationsState(unavail);
            setInfoRequestsState(unavail);
            return;
          }
          if (priorDetail) {
            setDetailState({
              status: 'stale',
              data: priorDetail.data,
              fetchedAt: priorDetail.fetchedAt,
              staleReason: copy.workspace.staleNotice,
              error: res.error,
            });
          } else {
            const errState = { status: 'error' as const, error: res.error };
            setDetailState(errState);
            setEventsState(errState);
            setEvidenceState(errState);
            setCommunicationsState(errState);
            setInfoRequestsState(errState);
          }
          return;
        }

        if (res.data === null) {
          const emptyMsg = copy.workspace.caseNotFoundBody;
          setDetailState({ status: 'empty', message: emptyMsg });
          setEventsState({ status: 'empty', message: emptyMsg });
          setEvidenceState({ status: 'empty', message: emptyMsg });
          setCommunicationsState({ status: 'empty', message: emptyMsg });
          setInfoRequestsState({ status: 'empty', message: emptyMsg });
          return;
        }

        const validated = validateCaseDetailPayload(res.data, referenceId);
        if (!validated) {
          clearProtectedCaseData('forbidden', copy.workspace.malformedResponse);
          setDetailState({
            status: 'error',
            error: {
              kind: 'malformed_response',
              message: copy.workspace.malformedResponse,
            },
          });
          setEventsState({ status: 'idle' });
          setEvidenceState({ status: 'idle' });
          setCommunicationsState({ status: 'idle' });
          setInfoRequestsState({ status: 'idle' });
          return;
        }

        const nowIso = new Date().toISOString();
        setDetailState({ status: 'available', data: validated, fetchedAt: nowIso });

        // Fetch independent sub-resources when optional service hooks exist, falling back to detail collections cleanly.
        const applyOrFetchEvents = async () => {
          if (services.grievances.listEvents) {
            const evRes = await services.grievances.listEvents(referenceId, null, controller.signal);
            if (isStale()) return;
            if (evRes.ok) {
              const validEvents = evRes.data.events
                .map(validateCaseEventPayload)
                .filter((e): e is CaseEvent => e !== null);
              const deduped = deduplicateCaseEvents(validEvents);
              setEventsPagination({
                hasMore: Boolean(evRes.data.hasMore),
                nextCursor: evRes.data.nextCursor ?? null,
                loadingMore: false,
              });
              setEventsState(
                deduped.length === 0
                  ? { status: 'empty', message: copy.journey.emptyBody }
                  : { status: 'available', data: deduped, fetchedAt: nowIso }
              );
              return;
            }
            if (isAuthError(evRes.error)) {
              clearProtectedCaseData(evRes.error.kind, evRes.error.message);
              return;
            }
            if (evRes.error.kind === 'unavailable') {
              setEventsState({ status: 'unavailable', reason: evRes.error.message });
              return;
            }
            const prior =
              eventsStateRef.current.status === 'available' ||
              eventsStateRef.current.status === 'stale'
                ? eventsStateRef.current
                : null;
            setEventsState(
              prior && mode === 'refresh'
                ? {
                    status: 'stale',
                    data: prior.data,
                    fetchedAt: prior.fetchedAt,
                    staleReason: copy.workspace.staleNotice,
                    error: evRes.error,
                  }
                : { status: 'error', error: evRes.error }
            );
            return;
          }

          const deduped = deduplicateCaseEvents(validated.events);
          setEventsPagination({
            hasMore: Boolean(validated.hasMoreEvents),
            nextCursor: validated.eventsNextCursor ?? null,
            loadingMore: false,
          });
          setEventsState(
            deduped.length === 0
              ? { status: 'empty', message: copy.journey.emptyBody }
              : { status: 'available', data: deduped, fetchedAt: nowIso }
          );
        };

        const applyOrFetchEvidence = async () => {
          if (services.grievances.listEvidence) {
            const eviRes = await services.grievances.listEvidence(referenceId, controller.signal);
            if (isStale()) return;
            if (eviRes.ok) {
              const valid = eviRes.data
                .map(validateRegisteredEvidencePayload)
                .filter((x): x is RegisteredCaseEvidence => x !== null);
              setEvidenceState(
                valid.length === 0
                  ? { status: 'empty', message: copy.evidence.emptyBody }
                  : { status: 'available', data: valid, fetchedAt: nowIso }
              );
              return;
            }
            if (isAuthError(eviRes.error)) {
              clearProtectedCaseData(eviRes.error.kind, eviRes.error.message);
              return;
            }
            if (eviRes.error.kind === 'unavailable') {
              setEvidenceState({ status: 'unavailable', reason: eviRes.error.message });
              return;
            }
            const prior =
              evidenceStateRef.current.status === 'available' ||
              evidenceStateRef.current.status === 'stale'
                ? evidenceStateRef.current
                : null;
            setEvidenceState(
              prior && mode === 'refresh'
                ? {
                    status: 'stale',
                    data: prior.data,
                    fetchedAt: prior.fetchedAt,
                    staleReason: copy.workspace.staleNotice,
                    error: eviRes.error,
                  }
                : { status: 'error', error: eviRes.error }
            );
            return;
          }

          const fromDetail = validated.registeredEvidence ?? [];
          setEvidenceState(
            fromDetail.length === 0
              ? { status: 'empty', message: copy.evidence.emptyBody }
              : { status: 'available', data: fromDetail, fetchedAt: nowIso }
          );
        };

        const applyOrFetchComms = async () => {
          if (services.grievances.listCommunications) {
            const commRes = await services.grievances.listCommunications(
              referenceId,
              null,
              controller.signal
            );
            if (isStale()) return;
            if (commRes.ok) {
              const valid = commRes.data.communications
                .map(validateCaseCommunicationPayload)
                .filter((c): c is CaseCommunication => c !== null);
              setCommunicationsPagination({
                hasMore: Boolean(commRes.data.hasMore),
                nextCursor: commRes.data.nextCursor ?? null,
                loadingMore: false,
              });
              setCommunicationsState(
                valid.length === 0
                  ? { status: 'empty', message: copy.communication.emptyBody }
                  : { status: 'available', data: valid, fetchedAt: nowIso }
              );
              return;
            }
            if (isAuthError(commRes.error)) {
              clearProtectedCaseData(commRes.error.kind, commRes.error.message);
              return;
            }
            if (commRes.error.kind === 'unavailable') {
              setCommunicationsState({ status: 'unavailable', reason: commRes.error.message });
              return;
            }
            const prior =
              commsStateRef.current.status === 'available' ||
              commsStateRef.current.status === 'stale'
                ? commsStateRef.current
                : null;
            setCommunicationsState(
              prior && mode === 'refresh'
                ? {
                    status: 'stale',
                    data: prior.data,
                    fetchedAt: prior.fetchedAt,
                    staleReason: copy.workspace.staleNotice,
                    error: commRes.error,
                  }
                : { status: 'error', error: commRes.error }
            );
            return;
          }

          setCommunicationsPagination({
            hasMore: Boolean(validated.hasMoreCommunications),
            nextCursor: validated.communicationsNextCursor ?? null,
            loadingMore: false,
          });
          setCommunicationsState(
            validated.communications.length === 0
              ? { status: 'empty', message: copy.communication.emptyBody }
              : { status: 'available', data: validated.communications, fetchedAt: nowIso }
          );
        };

        const applyOrFetchInfoRequests = async () => {
          if (services.grievances.listInformationRequests) {
            const reqRes = await services.grievances.listInformationRequests(
              referenceId,
              controller.signal
            );
            if (isStale()) return;
            if (reqRes.ok) {
              const valid = reqRes.data
                .map(validateInformationRequestPayload)
                .filter((r): r is CitizenCaseInformationRequest => r !== null);
              setInfoRequestsState(
                valid.length === 0
                  ? { status: 'empty', message: copy.communication.noInfoRequests }
                  : { status: 'available', data: valid, fetchedAt: nowIso }
              );
              return;
            }
            if (isAuthError(reqRes.error)) {
              clearProtectedCaseData(reqRes.error.kind, reqRes.error.message);
              return;
            }
            if (reqRes.error.kind === 'unavailable') {
              setInfoRequestsState({ status: 'unavailable', reason: reqRes.error.message });
              return;
            }
            const prior =
              infoReqStateRef.current.status === 'available' ||
              infoReqStateRef.current.status === 'stale'
                ? infoReqStateRef.current
                : null;
            setInfoRequestsState(
              prior && mode === 'refresh'
                ? {
                    status: 'stale',
                    data: prior.data,
                    fetchedAt: prior.fetchedAt,
                    staleReason: copy.workspace.staleNotice,
                    error: reqRes.error,
                  }
                : { status: 'error', error: reqRes.error }
            );
            return;
          }

          const fromDetail = validated.informationRequests ?? [];
          setInfoRequestsState(
            fromDetail.length === 0
              ? { status: 'empty', message: copy.communication.noInfoRequests }
              : { status: 'available', data: fromDetail, fetchedAt: nowIso }
          );
        };

        await Promise.all([
          applyOrFetchEvents(),
          applyOrFetchEvidence(),
          applyOrFetchComms(),
          applyOrFetchInfoRequests(),
        ]);
      } catch {
        if (isStale()) return;
        const fallbackError: ServiceError = {
          kind: 'unknown',
          message: copy.workspace.malformedResponse,
        };
        if (priorDetail) {
          setDetailState({
            status: 'stale',
            data: priorDetail.data,
            fetchedAt: priorDetail.fetchedAt,
            staleReason: copy.workspace.staleNotice,
            error: fallbackError,
          });
        } else {
          setDetailState({ status: 'error', error: fallbackError });
        }
      }
    },
    [
      clearProtectedCaseData,
      copy.communication.emptyBody,
      copy.communication.noInfoRequests,
      copy.evidence.emptyBody,
      copy.journey.emptyBody,
      copy.workspace.caseNotFoundBody,
      copy.workspace.malformedResponse,
      copy.workspace.staleNotice,
      referenceId,
      services,
    ]
  );

  useEffect(() => {
    void loadWorkspace('initial');
    return () => {
      generationRef.current += 1;
      abortControllerRef.current?.abort();
    };
  }, [loadWorkspace]);

  const refreshWorkspace = useCallback(async () => {
    await loadWorkspace('refresh');
  }, [loadWorkspace]);

  const loadMoreEvents = useCallback(async () => {
    if (
      !referenceId ||
      !services.grievances.listEvents ||
      !eventsPagination.hasMore ||
      !eventsPagination.nextCursor ||
      eventsPagination.loadingMore
    ) {
      return;
    }

    const gen = generationRef.current;
    const controller = abortControllerRef.current ?? new AbortController();
    setEventsPagination((prev) => ({ ...prev, loadingMore: true }));
    try {
      const res = await services.grievances.listEvents(
        referenceId,
        eventsPagination.nextCursor,
        controller.signal
      );
      if (gen !== generationRef.current || activeRefIdRef.current !== referenceId) return;
      if (res.ok) {
        const incoming = res.data.events
          .map(validateCaseEventPayload)
          .filter((e): e is CaseEvent => e !== null);
        setEventsState((prev) => {
          const existing =
            prev.status === 'available' || prev.status === 'stale' ? prev.data : [];
          // Historical page prepended or merged without losing backend sequence
          const merged = deduplicateCaseEvents([...incoming, ...existing]);
          return {
            status: 'available',
            data: merged,
            fetchedAt: new Date().toISOString(),
          };
        });
        setEventsPagination({
          hasMore: Boolean(res.data.hasMore),
          nextCursor: res.data.nextCursor ?? null,
          loadingMore: false,
        });
        return;
      }
      if (isAuthError(res.error)) {
        clearProtectedCaseData(res.error.kind, res.error.message);
        return;
      }
      setEventsPagination((prev) => ({ ...prev, loadingMore: false }));
    } catch {
      if (gen !== generationRef.current) return;
      setEventsPagination((prev) => ({ ...prev, loadingMore: false }));
    }
  }, [clearProtectedCaseData, eventsPagination, referenceId, services]);

  const loadMoreCommunications = useCallback(async () => {
    if (
      !referenceId ||
      !services.grievances.listCommunications ||
      !communicationsPagination.hasMore ||
      !communicationsPagination.nextCursor ||
      communicationsPagination.loadingMore
    ) {
      return;
    }
    const gen = generationRef.current;
    const controller = abortControllerRef.current ?? new AbortController();
    setCommunicationsPagination((prev) => ({ ...prev, loadingMore: true }));
    try {
      const res = await services.grievances.listCommunications(
        referenceId,
        communicationsPagination.nextCursor,
        controller.signal
      );
      if (gen !== generationRef.current || activeRefIdRef.current !== referenceId) return;
      if (res.ok) {
        const incoming = res.data.communications
          .map(validateCaseCommunicationPayload)
          .filter((c): c is CaseCommunication => c !== null);
        setCommunicationsState((prev) => {
          const existing =
            prev.status === 'available' || prev.status === 'stale' ? prev.data : [];
          const seen = new Set(existing.map((c) => c.communicationId));
          const merged = [...existing, ...incoming.filter((c) => !seen.has(c.communicationId))];
          return {
            status: 'available',
            data: merged,
            fetchedAt: new Date().toISOString(),
          };
        });
        setCommunicationsPagination({
          hasMore: Boolean(res.data.hasMore),
          nextCursor: res.data.nextCursor ?? null,
          loadingMore: false,
        });
        return;
      }
      if (isAuthError(res.error)) {
        clearProtectedCaseData(res.error.kind, res.error.message);
        return;
      }
      setCommunicationsPagination((prev) => ({ ...prev, loadingMore: false }));
    } catch {
      if (gen !== generationRef.current) return;
      setCommunicationsPagination((prev) => ({ ...prev, loadingMore: false }));
    }
  }, [clearProtectedCaseData, communicationsPagination, referenceId, services]);

  const appendConfirmedCommunication = useCallback(
    (comm: CaseCommunication, targetRequestId?: string) => {
      const nowIso = new Date().toISOString();
      setCommunicationsState((prev) => {
        const existing =
          prev.status === 'available' || prev.status === 'stale' ? prev.data : [];
        if (existing.some((item) => item.communicationId === comm.communicationId)) {
          return prev;
        }
        return { status: 'available', data: [...existing, comm], fetchedAt: nowIso };
      });
      if (targetRequestId) {
        setInfoRequestsState((prev) => {
          if (prev.status !== 'available' && prev.status !== 'stale') return prev;
          return {
            ...prev,
            data: prev.data.map((req) =>
              req.requestId === targetRequestId ? { ...req, status: 'answered' } : req
            ),
          };
        });
      }
    },
    []
  );

  return {
    detailState,
    eventsState,
    evidenceState,
    communicationsState,
    infoRequestsState,
    eventsPagination,
    communicationsPagination,
    refreshWorkspace,
    loadMoreEvents,
    loadMoreCommunications,
    appendConfirmedCommunication,
    invalidateAuthorization: clearProtectedCaseData,
  };
}
