import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { LanguageCode } from '../../types/cipher';
import { CaseResourceState } from '../cases/caseTypes';
import { ServiceError } from '../domain/types';
import { createCorrelationId } from '../domain/validation';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { CitizenServices } from '../services/contracts';
import {
  CitizenCommunicationPreferences,
  CommunicationChannelKey,
  CommunicationPreferencesEditBuffer,
  PreferenceMutationState,
  PreferenceUpdateSnapshot,
} from './preferenceTypes';
import {
  validateChannelAssociationPayload,
  validateConsentRecordPayload,
  validatePreferencesPayload,
} from './preferenceValidation';

function isAuthError(
  error: ServiceError
): error is Extract<ServiceError, { kind: 'unauthenticated' | 'forbidden' }> {
  return error.kind === 'unauthenticated' || error.kind === 'forbidden';
}

function buildEditBuffer(prefs: CitizenCommunicationPreferences): CommunicationPreferencesEditBuffer {
  const enabledCategories: Record<string, boolean> = {};
  const channelEnabledCategories: Record<string, CommunicationChannelKey[]> = {};
  for (const cat of prefs.categories) {
    enabledCategories[cat.categoryId] = cat.enabled;
    channelEnabledCategories[cat.categoryId] = [...cat.channels];
  }
  return {
    communicationLanguage: prefs.communicationLanguage,
    enabledCategories,
    channelEnabledCategories,
  };
}

/**
 * Manages authoritative communication preferences, an isolated local edit buffer,
 * version-conflict detection, channel association mutations, and consent records
 * strictly in browser memory.
 */
export function useCommunicationPreferences(
  language: LanguageCode,
  services: CitizenServices
) {
  const copy = CITIZEN_COPY[language].preferences;

  const [preferencesState, setPreferencesState] = useState<
    CaseResourceState<CitizenCommunicationPreferences>
  >({ status: 'idle' });
  const [editBuffer, setEditBuffer] = useState<CommunicationPreferencesEditBuffer | null>(null);
  const [mutationState, setMutationState] = useState<PreferenceMutationState>({
    status: 'idle',
  });

  const genRef = useRef(0);
  const abortRef = useRef<AbortController | null>(null);
  const saveLockRef = useRef(false);
  const stateRef = useRef(preferencesState);
  stateRef.current = preferencesState;

  const loadPreferences = useCallback(
    async (mode: 'initial' | 'refresh') => {
      abortRef.current?.abort();
      const gen = ++genRef.current;

      if (!services.preferences) {
        setPreferencesState({ status: 'unavailable', reason: copy.unavailableBody });
        setEditBuffer(null);
        return;
      }

      const controller = new AbortController();
      abortRef.current = controller;

      const prior =
        mode === 'refresh' &&
        (stateRef.current.status === 'available' ||
          stateRef.current.status === 'refreshing' ||
          stateRef.current.status === 'stale')
          ? stateRef.current
          : null;

      if (prior) {
        setPreferencesState({
          status: 'refreshing',
          data: prior.data,
          fetchedAt: prior.fetchedAt,
        });
      } else {
        setPreferencesState({ status: 'loading' });
      }

      try {
        const res = await services.preferences.getPreferences(controller.signal);
        if (gen !== genRef.current || controller.signal.aborted) return;

        if (!res.ok) {
          if (isAuthError(res.error)) {
            setEditBuffer(null);
            setMutationState({ status: 'idle' });
            setPreferencesState({ status: res.error.kind, message: res.error.message });
            return;
          }
          if (res.error.kind === 'unavailable') {
            setEditBuffer(null);
            setPreferencesState({ status: 'unavailable', reason: res.error.message });
            return;
          }
          if (prior) {
            setPreferencesState({
              status: 'stale',
              data: prior.data,
              fetchedAt: prior.fetchedAt,
              staleReason: copy.staleNotice,
              error: res.error,
            });
          } else {
            setPreferencesState({ status: 'error', error: res.error });
          }
          return;
        }

        const validated = validatePreferencesPayload(res.data);
        if (!validated) {
          setPreferencesState({
            status: 'error',
            error: { kind: 'malformed_response', message: copy.malformedResponse },
          });
          return;
        }

        setPreferencesState({
          status: 'available',
          data: validated,
          fetchedAt: new Date().toISOString(),
        });
        setEditBuffer((prev) => prev ?? buildEditBuffer(validated));
      } catch {
        if (gen !== genRef.current || controller.signal.aborted) return;
        const unknownErr: ServiceError = { kind: 'unknown', message: copy.malformedResponse };
        if (prior) {
          setPreferencesState({
            status: 'stale',
            data: prior.data,
            fetchedAt: prior.fetchedAt,
            staleReason: copy.staleNotice,
            error: unknownErr,
          });
        } else {
          setPreferencesState({ status: 'error', error: unknownErr });
        }
      }
    },
    [copy.malformedResponse, copy.staleNotice, copy.unavailableBody, services.preferences]
  );

  useEffect(() => {
    void loadPreferences('initial');
    return () => {
      genRef.current += 1;
      abortRef.current?.abort();
    };
  }, [loadPreferences]);

  const savedPreferences = useMemo(() => {
    if (
      preferencesState.status === 'available' ||
      preferencesState.status === 'refreshing' ||
      preferencesState.status === 'stale'
    ) {
      return preferencesState.data;
    }
    return null;
  }, [preferencesState]);

  const isDirty = useMemo(() => {
    if (!savedPreferences || !editBuffer) return false;
    if (editBuffer.communicationLanguage !== savedPreferences.communicationLanguage) return true;
    for (const cat of savedPreferences.categories) {
      if (editBuffer.enabledCategories[cat.categoryId] !== cat.enabled) return true;
      const bufChannels = [...(editBuffer.channelEnabledCategories[cat.categoryId] ?? [])].sort();
      const origChannels = [...cat.channels].sort();
      if (bufChannels.join(',') !== origChannels.join(',')) return true;
    }
    return false;
  }, [editBuffer, savedPreferences]);

  const toggleCategory = useCallback((categoryId: string, enabled: boolean) => {
    setEditBuffer((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        enabledCategories: { ...prev.enabledCategories, [categoryId]: enabled },
      };
    });
    setMutationState((prev) =>
      prev.status === 'confirmed' || prev.status === 'failed' ? { status: 'editing' } : prev
    );
  }, []);

  const setCommunicationLanguage = useCallback((nextLang: LanguageCode | null) => {
    setEditBuffer((prev) => (prev ? { ...prev, communicationLanguage: nextLang } : prev));
    setMutationState((prev) =>
      prev.status === 'confirmed' || prev.status === 'failed' ? { status: 'editing' } : prev
    );
  }, []);

  const discardChanges = useCallback(() => {
    if (!savedPreferences) return;
    setEditBuffer(buildEditBuffer(savedPreferences));
    setMutationState({ status: 'idle' });
  }, [savedPreferences]);

  const saveChanges = useCallback(async () => {
    if (!savedPreferences || !editBuffer || !isDirty || saveLockRef.current) return;
    if (!services.preferences?.updatePreferences) {
      setMutationState({ status: 'unavailable', reason: copy.unavailableBody });
      return;
    }

    saveLockRef.current = true;
    const gen = genRef.current;
    const correlationId = createCorrelationId();
    const snapshot: PreferenceUpdateSnapshot = {
      preferenceId: savedPreferences.preferenceId,
      baseVersion: savedPreferences.version,
      correlationId,
      communicationLanguage: editBuffer.communicationLanguage,
      categories: savedPreferences.categories.map((cat) => ({
        categoryId: cat.categoryId,
        enabled:
          cat.editable && !cat.mandatory
            ? Boolean(editBuffer.enabledCategories[cat.categoryId])
            : cat.enabled,
        channels: editBuffer.channelEnabledCategories[cat.categoryId] ?? cat.channels,
      })),
      capturedAt: new Date().toISOString(),
    };

    setMutationState({ status: 'saving', correlationId });

    try {
      const res = await services.preferences.updatePreferences(snapshot);
      if (gen !== genRef.current) return;
      saveLockRef.current = false;

      if (!res.ok) {
        if (isAuthError(res.error)) {
          setEditBuffer(null);
          setPreferencesState({ status: res.error.kind, message: res.error.message });
          setMutationState({ status: 'idle' });
          return;
        }
        if (res.error.kind === 'unavailable') {
          setMutationState({ status: 'unavailable', reason: res.error.message });
          return;
        }
        if (
          res.error.kind === 'uncertain' ||
          res.error.kind === 'timeout' ||
          res.error.kind === 'network' ||
          res.error.kind === 'malformed_response'
        ) {
          setMutationState({
            status: 'uncertain',
            correlationId,
            message: res.error.message,
            error: res.error,
          });
          return;
        }
        setMutationState({ status: 'failed', error: res.error });
        return;
      }

      if (res.data.status === 'conflict') {
        const latest = validatePreferencesPayload(res.data.latestPreferences);
        if (!latest) {
          setMutationState({
            status: 'uncertain',
            correlationId,
            message: copy.malformedResponse,
          });
          return;
        }
        setPreferencesState({
          status: 'available',
          data: latest,
          fetchedAt: new Date().toISOString(),
        });
        setMutationState({
          status: 'conflict',
          latestServerPreferences: latest,
          message: copy.versionConflictNotice,
        });
        return;
      }

      const updated = validatePreferencesPayload(res.data.preferences);
      if (!updated) {
        setMutationState({
          status: 'uncertain',
          correlationId,
          message: copy.malformedResponse,
        });
        return;
      }

      setPreferencesState({
        status: 'available',
        data: updated,
        fetchedAt: new Date().toISOString(),
      });
      setEditBuffer(buildEditBuffer(updated));
      setMutationState({ status: 'confirmed', updatedAt: updated.updatedAt });
    } catch {
      if (gen !== genRef.current) return;
      saveLockRef.current = false;
      setMutationState({
        status: 'uncertain',
        correlationId,
        message: copy.saveUncertainBody,
      });
    }
  }, [
    copy.malformedResponse,
    copy.saveUncertainBody,
    copy.unavailableBody,
    copy.versionConflictNotice,
    editBuffer,
    isDirty,
    savedPreferences,
    services.preferences,
  ]);

  const removeChannelAssociation = useCallback(
    async (channel: CommunicationChannelKey) => {
      if (!services.preferences?.removeChannelAssociation) return;
      const gen = genRef.current;
      const res = await services.preferences.removeChannelAssociation(channel);
      if (gen !== genRef.current) return;
      if (res.ok) {
        const validated = validateChannelAssociationPayload(res.data);
        if (!validated) return;
        setPreferencesState((prev) => {
          if (prev.status !== 'available' && prev.status !== 'stale') return prev;
          return {
            ...prev,
            data: {
              ...prev.data,
              channels: prev.data.channels.map((ch) =>
                ch.channel === channel ? validated : ch
              ),
            },
          };
        });
      } else if (isAuthError(res.error)) {
        setEditBuffer(null);
        setPreferencesState({ status: res.error.kind, message: res.error.message });
      } else {
        setMutationState({ status: 'failed', error: res.error });
      }
    },
    [services.preferences]
  );

  const recordConsentDecision = useCallback(
    async (consentId: string, disclosureVersion: string, granted: boolean) => {
      if (!services.preferences?.recordConsentDecision) return;
      const gen = genRef.current;
      const correlationId = createCorrelationId();
      const res = await services.preferences.recordConsentDecision(
        consentId,
        disclosureVersion,
        granted,
        correlationId
      );
      if (gen !== genRef.current) return;
      if (res.ok) {
        const validated = validateConsentRecordPayload(res.data);
        if (!validated) return;
        setPreferencesState((prev) => {
          if (prev.status !== 'available' && prev.status !== 'stale') return prev;
          return {
            ...prev,
            data: {
              ...prev.data,
              consents: prev.data.consents.map((c) =>
                c.consentId === consentId ? validated : c
              ),
            },
          };
        });
      } else if (isAuthError(res.error)) {
        setEditBuffer(null);
        setPreferencesState({ status: res.error.kind, message: res.error.message });
      } else {
        setMutationState({ status: 'failed', error: res.error });
      }
    },
    [services.preferences]
  );

  return {
    preferencesState,
    savedPreferences,
    editBuffer,
    isDirty,
    mutationState,
    refreshPreferences: () => loadPreferences('refresh'),
    toggleCategory,
    setCommunicationLanguage,
    discardChanges,
    saveChanges,
    removeChannelAssociation,
    recordConsentDecision,
  };
}
