import { useCallback, useEffect, useRef, useState } from 'react';
import { LanguageCode } from '../../../types/cipher';
import { ServiceError } from '../../domain/types';
import { CITIZEN_COPY } from '../../i18n/citizenCopy';
import { CitizenServices } from '../../services/contracts';
import { CaseResourceState } from '../caseTypes';
import {
  CitizenCaseResolution,
  ResolutionAppealRecord,
  ResolutionDecision,
  ResolutionDocument,
  ResolutionFeedbackRecord,
  ResolutionReopeningRecord,
} from './resolutionTypes';
import {
  validateAppealRecordPayload,
  validateFeedbackRecordPayload,
  validateReopeningRecordPayload,
  validateResolutionDocumentPayload,
  validateResolutionHistoryPayload,
  validateResolutionPayload,
} from './resolutionValidation';

interface UseCaseResolutionOptions {
  referenceId: string | null;
  language: LanguageCode;
  services: CitizenServices;
  isCaseAuthorized: boolean;
  onAuthorizationInvalidated?: (
    kind: 'unauthenticated' | 'forbidden',
    message: string
  ) => void;
}

function isAuthError(
  error: ServiceError
): error is Extract<ServiceError, { kind: 'unauthenticated' | 'forbidden' }> {
  return error.kind === 'unauthenticated' || error.kind === 'forbidden';
}

/**
 * Case-scoped resolution resource owner managing independent states for current
 * resolution, historical decisions, official documents, feedback, appeals, and reopenings.
 * Enforces AbortController cancellation, generation guards, immediate wipe on 401/403,
 * stale retention on non-auth refresh failures, and zero browser storage writes.
 */
export function useCaseResolution({
  referenceId,
  language,
  services,
  isCaseAuthorized,
  onAuthorizationInvalidated,
}: UseCaseResolutionOptions) {
  const copy = CITIZEN_COPY[language].cases.resolution;

  const [resolutionState, setResolutionState] = useState<
    CaseResourceState<CitizenCaseResolution>
  >({ status: 'idle' });
  const [historyState, setHistoryState] = useState<CaseResourceState<ResolutionDecision[]>>({
    status: 'idle',
  });
  const [documentsState, setDocumentsState] = useState<CaseResourceState<ResolutionDocument[]>>({
    status: 'idle',
  });
  const [feedbackState, setFeedbackState] = useState<
    CaseResourceState<ResolutionFeedbackRecord[]>
  >({ status: 'idle' });
  const [appealsState, setAppealsState] = useState<CaseResourceState<ResolutionAppealRecord[]>>({
    status: 'idle',
  });
  const [reopeningsState, setReopeningsState] = useState<
    CaseResourceState<ResolutionReopeningRecord[]>
  >({ status: 'idle' });

  const genRef = useRef(0);
  const abortRef = useRef<AbortController | null>(null);
  const activeRef = useRef<string | null>(referenceId);
  activeRef.current = referenceId;

  const resStateRef = useRef(resolutionState);
  resStateRef.current = resolutionState;
  const histRef = useRef(historyState);
  histRef.current = historyState;
  const docsRef = useRef(documentsState);
  docsRef.current = documentsState;

  const clearAllResolutionSlices = useCallback(
    (state: { status: 'idle' } | { status: 'unauthenticated' | 'forbidden'; message: string }) => {
      setResolutionState(state);
      setHistoryState(state);
      setDocumentsState(state);
      setFeedbackState(state);
      setAppealsState(state);
      setReopeningsState(state);
    },
    []
  );

  const loadResolution = useCallback(
    async (mode: 'initial' | 'refresh') => {
      abortRef.current?.abort();
      const gen = ++genRef.current;

      if (!referenceId || !isCaseAuthorized) {
        clearAllResolutionSlices({ status: 'idle' });
        return;
      }

      const resolutionService = services.resolution;
      if (!resolutionService) {
        const unavail = {
          status: 'unavailable' as const,
          reason: copy.unavailableBody,
        };
        setResolutionState(unavail);
        setHistoryState(unavail);
        setDocumentsState(unavail);
        setFeedbackState(unavail);
        setAppealsState(unavail);
        setReopeningsState(unavail);
        return;
      }

      const controller = new AbortController();
      abortRef.current = controller;

      const priorResolution =
        mode === 'refresh' &&
        (resStateRef.current.status === 'available' ||
          resStateRef.current.status === 'refreshing' ||
          resStateRef.current.status === 'stale')
          ? resStateRef.current
          : null;

      if (priorResolution) {
        setResolutionState({
          status: 'refreshing',
          data: priorResolution.data,
          fetchedAt: priorResolution.fetchedAt,
        });
      } else {
        setResolutionState({ status: 'loading' });
        setHistoryState({ status: 'loading' });
        setDocumentsState({ status: 'loading' });
        setFeedbackState({ status: 'loading' });
        setAppealsState({ status: 'loading' });
        setReopeningsState({ status: 'loading' });
      }

      const isStale = () =>
        gen !== genRef.current ||
        controller.signal.aborted ||
        activeRef.current !== referenceId;

      const handleAuthFailure = (kind: 'unauthenticated' | 'forbidden', message: string) => {
        clearAllResolutionSlices({ status: kind, message });
        onAuthorizationInvalidated?.(kind, message);
      };

      try {
        const res = await resolutionService.getByReference(referenceId, controller.signal);
        if (isStale()) return;

        if (!res.ok) {
          if (isAuthError(res.error)) {
            handleAuthFailure(res.error.kind, res.error.message);
            return;
          }
          if (res.error.kind === 'unavailable') {
            const unavail = { status: 'unavailable' as const, reason: res.error.message };
            setResolutionState(unavail);
            setHistoryState(unavail);
            setDocumentsState(unavail);
            setFeedbackState(unavail);
            setAppealsState(unavail);
            setReopeningsState(unavail);
            return;
          }
          if (priorResolution) {
            setResolutionState({
              status: 'stale',
              data: priorResolution.data,
              fetchedAt: priorResolution.fetchedAt,
              staleReason: copy.staleNotice,
              error: res.error,
            });
          } else {
            const errState = { status: 'error' as const, error: res.error };
            setResolutionState(errState);
            setHistoryState(errState);
            setDocumentsState(errState);
            setFeedbackState(errState);
            setAppealsState(errState);
            setReopeningsState(errState);
          }
          return;
        }

        if (res.data === null) {
          const empty = { status: 'empty' as const, message: copy.emptyBody };
          setResolutionState(empty);
          setHistoryState(empty);
          setDocumentsState(empty);
          setFeedbackState(empty);
          setAppealsState(empty);
          setReopeningsState(empty);
          return;
        }

        const validated = validateResolutionPayload(res.data, referenceId);
        if (!validated) {
          clearAllResolutionSlices({ status: 'idle' });
          setResolutionState({
            status: 'error',
            error: {
              kind: 'malformed_response',
              message: copy.malformedResponse,
            },
          });
          return;
        }

        const nowIso = new Date().toISOString();
        setResolutionState({ status: 'available', data: validated, fetchedAt: nowIso });

        const loadHistory = async () => {
          if (resolutionService.listDecisionHistory) {
            const hRes = await resolutionService.listDecisionHistory(
              referenceId,
              validated.resolutionId,
              controller.signal
            );
            if (isStale()) return;
            if (hRes.ok) {
              const parsed = validateResolutionHistoryPayload(
                hRes.data,
                referenceId,
                validated.resolutionId
              );
              if (!parsed) {
                setHistoryState({
                  status: 'error',
                  error: { kind: 'malformed_response', message: copy.malformedResponse },
                });
                return;
              }
              setHistoryState(
                parsed.length === 0
                  ? { status: 'empty', message: copy.noHistoryBody }
                  : { status: 'available', data: parsed, fetchedAt: nowIso }
              );
              return;
            }
            if (isAuthError(hRes.error)) {
              handleAuthFailure(hRes.error.kind, hRes.error.message);
              return;
            }
            if (hRes.error.kind === 'unavailable') {
              setHistoryState({ status: 'unavailable', reason: hRes.error.message });
              return;
            }
            const priorH =
              histRef.current.status === 'available' || histRef.current.status === 'stale'
                ? histRef.current
                : null;
            setHistoryState(
              priorH && mode === 'refresh'
                ? {
                    status: 'stale',
                    data: priorH.data,
                    fetchedAt: priorH.fetchedAt,
                    staleReason: copy.staleNotice,
                    error: hRes.error,
                  }
                : { status: 'error', error: hRes.error }
            );
            return;
          }

          const inlineHistory = validated.historicalDecisions ?? [];
          setHistoryState(
            inlineHistory.length === 0
              ? { status: 'empty', message: copy.noHistoryBody }
              : { status: 'available', data: inlineHistory, fetchedAt: nowIso }
          );
        };

        const loadDocuments = async () => {
          if (resolutionService.listDocuments) {
            const dRes = await resolutionService.listDocuments(
              referenceId,
              validated.resolutionId,
              controller.signal
            );
            if (isStale()) return;
            if (dRes.ok) {
              const parsed = dRes.data
                .map((d) =>
                  validateResolutionDocumentPayload(d, referenceId, validated.resolutionId)
                )
                .filter((d): d is ResolutionDocument => d !== null);
              setDocumentsState(
                parsed.length === 0
                  ? { status: 'empty', message: copy.noDocumentsBody }
                  : { status: 'available', data: parsed, fetchedAt: nowIso }
              );
              return;
            }
            if (isAuthError(dRes.error)) {
              handleAuthFailure(dRes.error.kind, dRes.error.message);
              return;
            }
            if (dRes.error.kind === 'unavailable') {
              setDocumentsState({ status: 'unavailable', reason: dRes.error.message });
              return;
            }
            const priorD =
              docsRef.current.status === 'available' || docsRef.current.status === 'stale'
                ? docsRef.current
                : null;
            setDocumentsState(
              priorD && mode === 'refresh'
                ? {
                    status: 'stale',
                    data: priorD.data,
                    fetchedAt: priorD.fetchedAt,
                    staleReason: copy.staleNotice,
                    error: dRes.error,
                  }
                : { status: 'error', error: dRes.error }
            );
            return;
          }

          const inlineDocs = validated.documents ?? [];
          setDocumentsState(
            inlineDocs.length === 0
              ? { status: 'empty', message: copy.noDocumentsBody }
              : { status: 'available', data: inlineDocs, fetchedAt: nowIso }
          );
        };

        const loadFeedback = async () => {
          if (!resolutionService.listFeedback) {
            setFeedbackState({ status: 'unavailable', reason: copy.feedbackUnavailableNote });
            return;
          }
          const fRes = await resolutionService.listFeedback(referenceId, controller.signal);
          if (isStale()) return;
          if (fRes.ok) {
            const parsed = fRes.data
              .map((item) => validateFeedbackRecordPayload(item, referenceId))
              .filter((x): x is ResolutionFeedbackRecord => x !== null);
            setFeedbackState(
              parsed.length === 0
                ? { status: 'empty', message: copy.noFeedbackHistoryBody }
                : { status: 'available', data: parsed, fetchedAt: nowIso }
            );
          } else if (isAuthError(fRes.error)) {
            handleAuthFailure(fRes.error.kind, fRes.error.message);
          } else if (fRes.error.kind === 'unavailable') {
            setFeedbackState({ status: 'unavailable', reason: fRes.error.message });
          } else {
            setFeedbackState({ status: 'error', error: fRes.error });
          }
        };

        const loadAppeals = async () => {
          if (!resolutionService.listAppeals) {
            setAppealsState({ status: 'unavailable', reason: copy.appealUnavailableNote });
            return;
          }
          const aRes = await resolutionService.listAppeals(referenceId, controller.signal);
          if (isStale()) return;
          if (aRes.ok) {
            const parsed = aRes.data
              .map((item) => validateAppealRecordPayload(item, referenceId))
              .filter((x): x is ResolutionAppealRecord => x !== null);
            setAppealsState(
              parsed.length === 0
                ? { status: 'empty', message: copy.noAppealsBody }
                : { status: 'available', data: parsed, fetchedAt: nowIso }
            );
          } else if (isAuthError(aRes.error)) {
            handleAuthFailure(aRes.error.kind, aRes.error.message);
          } else if (aRes.error.kind === 'unavailable') {
            setAppealsState({ status: 'unavailable', reason: aRes.error.message });
          } else {
            setAppealsState({ status: 'error', error: aRes.error });
          }
        };

        const loadReopenings = async () => {
          if (!resolutionService.listReopenings) {
            setReopeningsState({ status: 'unavailable', reason: copy.reopeningUnavailableNote });
            return;
          }
          const rRes = await resolutionService.listReopenings(referenceId, controller.signal);
          if (isStale()) return;
          if (rRes.ok) {
            const parsed = rRes.data
              .map((item) => validateReopeningRecordPayload(item, referenceId))
              .filter((x): x is ResolutionReopeningRecord => x !== null);
            setReopeningsState(
              parsed.length === 0
                ? { status: 'empty', message: copy.noReopeningsBody }
                : { status: 'available', data: parsed, fetchedAt: nowIso }
            );
          } else if (isAuthError(rRes.error)) {
            handleAuthFailure(rRes.error.kind, rRes.error.message);
          } else if (rRes.error.kind === 'unavailable') {
            setReopeningsState({ status: 'unavailable', reason: rRes.error.message });
          } else {
            setReopeningsState({ status: 'error', error: rRes.error });
          }
        };

        await Promise.all([
          loadHistory(),
          loadDocuments(),
          loadFeedback(),
          loadAppeals(),
          loadReopenings(),
        ]);
      } catch {
        if (isStale()) return;
        const unknownErr: ServiceError = { kind: 'unknown', message: copy.malformedResponse };
        if (priorResolution) {
          setResolutionState({
            status: 'stale',
            data: priorResolution.data,
            fetchedAt: priorResolution.fetchedAt,
            staleReason: copy.staleNotice,
            error: unknownErr,
          });
        } else {
          setResolutionState({ status: 'error', error: unknownErr });
        }
      }
    },
    [
      clearAllResolutionSlices,
      copy.appealUnavailableNote,
      copy.emptyBody,
      copy.feedbackUnavailableNote,
      copy.malformedResponse,
      copy.noAppealsBody,
      copy.noDocumentsBody,
      copy.noFeedbackHistoryBody,
      copy.noHistoryBody,
      copy.noReopeningsBody,
      copy.reopeningUnavailableNote,
      copy.staleNotice,
      copy.unavailableBody,
      isCaseAuthorized,
      onAuthorizationInvalidated,
      referenceId,
      services.resolution,
    ]
  );

  useEffect(() => {
    void loadResolution('initial');
    return () => {
      genRef.current += 1;
      abortRef.current?.abort();
    };
  }, [loadResolution]);

  const refreshResolution = useCallback(async () => {
    await loadResolution('refresh');
  }, [loadResolution]);

  return {
    resolutionState,
    historyState,
    documentsState,
    feedbackState,
    appealsState,
    reopeningsState,
    refreshResolution,
  };
}
