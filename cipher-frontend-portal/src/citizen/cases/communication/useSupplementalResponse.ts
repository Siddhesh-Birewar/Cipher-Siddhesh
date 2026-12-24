import { useCallback, useEffect, useRef, useState } from 'react';
import { LocalAttachmentId } from '../../domain/types';
import {
  createCorrelationId,
  createLocalAttachmentId,
  formatFileSize,
  inferEvidenceCategory,
  validateEvidenceFile,
} from '../../domain/validation';
import { CitizenServices } from '../../services/contracts';
import {
  CaseCommunication,
  LocalSupplementalAttachment,
  SupplementalSubmissionState,
} from '../caseTypes';

interface UseSupplementalResponseOptions {
  referenceId: string | null;
  services: CitizenServices;
  onConfirmed: (comm: CaseCommunication, targetRequestId?: string) => void;
}

/**
 * Isolated case-scoped state hook for supplemental citizen responses and
 * locally staged supplemental attachments. Never touches `CitizenDraftContext`.
 */
export function useSupplementalResponse({
  referenceId,
  services,
  onConfirmed,
}: UseSupplementalResponseOptions) {
  const [messageText, setMessageText] = useState('');
  const [targetRequestId, setTargetRequestId] = useState<string | undefined>(undefined);
  const [stagedAttachments, setStagedAttachments] = useState<LocalSupplementalAttachment[]>([]);
  const [validationWarnings, setValidationWarnings] = useState<string[]>([]);
  const [submissionState, setSubmissionState] = useState<SupplementalSubmissionState>({
    status: 'idle',
  });

  const fileMapRef = useRef<Map<LocalAttachmentId, File>>(new Map());
  const previewUrlsRef = useRef<Map<LocalAttachmentId, string>>(new Map());
  const caseGenRef = useRef(0);
  const submitLockRef = useRef(false);

  const cleanupAllResources = useCallback(() => {
    for (const url of previewUrlsRef.current.values()) {
      URL.revokeObjectURL(url);
    }
    previewUrlsRef.current.clear();
    fileMapRef.current.clear();
    submitLockRef.current = false;
  }, []);

  // Reset completely whenever the active grievance reference changes or component unmounts.
  useEffect(() => {
    caseGenRef.current += 1;
    cleanupAllResources();
    setMessageText('');
    setTargetRequestId(undefined);
    setStagedAttachments([]);
    setValidationWarnings([]);
    setSubmissionState({ status: 'idle' });
    return () => {
      caseGenRef.current += 1;
      cleanupAllResources();
    };
  }, [cleanupAllResources, referenceId]);

  const addFiles = useCallback((files: FileList | File[]) => {
    const incoming = Array.from(files);
    if (incoming.length === 0) return;

    const accepted: LocalSupplementalAttachment[] = [];
    const warnings: string[] = [];

    for (const file of incoming) {
      const error = validateEvidenceFile(file);
      if (error) {
        warnings.push(error);
        continue;
      }
      const id = createLocalAttachmentId();
      const category = inferEvidenceCategory(file.type || '', file.name);
      let previewUrl: string | undefined;
      if (category === 'photo' || category === 'video' || category === 'audio') {
        previewUrl = URL.createObjectURL(file);
        previewUrlsRef.current.set(id, previewUrl);
      }
      fileMapRef.current.set(id, file);
      accepted.push({
        localAttachmentId: id,
        fileName: file.name,
        category,
        mimeType: file.type || 'application/octet-stream',
        sizeBytes: file.size,
        sizeLabel: formatFileSize(file.size),
        citizenDescription: '',
        previewUrl,
      });
    }

    setValidationWarnings(warnings);
    if (accepted.length > 0) {
      setStagedAttachments((prev) => [...prev, ...accepted]);
    }
  }, []);

  const removeAttachment = useCallback((id: LocalAttachmentId) => {
    const url = previewUrlsRef.current.get(id);
    if (url) {
      URL.revokeObjectURL(url);
      previewUrlsRef.current.delete(id);
    }
    fileMapRef.current.delete(id);
    setStagedAttachments((prev) => prev.filter((item) => item.localAttachmentId !== id));
  }, []);

  const updateAttachmentDescription = useCallback((id: LocalAttachmentId, desc: string) => {
    setStagedAttachments((prev) =>
      prev.map((item) =>
        item.localAttachmentId === id ? { ...item, citizenDescription: desc } : item
      )
    );
  }, []);

  const submitResponse = useCallback(async () => {
    const trimmed = messageText.trim();
    if (!referenceId || !trimmed || submitLockRef.current) return;
    if (submissionState.status === 'uncertain') return;

    submitLockRef.current = true;
    const gen = caseGenRef.current;
    const correlationId = createCorrelationId();
    const attachedFiles = stagedAttachments
      .map((item) => {
        const file = fileMapRef.current.get(item.localAttachmentId);
        if (!file) return null;
        return {
          localAttachmentId: item.localAttachmentId,
          fileName: item.fileName,
          mimeType: item.mimeType,
          sizeBytes: item.sizeBytes,
          citizenDescription: item.citizenDescription.trim(),
          file,
        };
      })
      .filter((x): x is NonNullable<typeof x> => x !== null);

    setSubmissionState({ status: 'submitting', correlationId });

    try {
      if (services.grievances.submitSupplementalResponse) {
        const res = await services.grievances.submitSupplementalResponse({
          referenceId,
          messageText: trimmed,
          correlationId,
          targetRequestId,
          attachments: attachedFiles.length > 0 ? attachedFiles : undefined,
        });
        if (gen !== caseGenRef.current) return;

        if (res.ok) {
          const comm: CaseCommunication = res.data.communication ?? {
            communicationId: `comm-${correlationId}`,
            sender: 'citizen',
            authorLabel: 'Citizen',
            message: trimmed,
            timestamp: res.data.acknowledgedAt,
          };
          onConfirmed(comm, targetRequestId);
          cleanupAllResources();
          setMessageText('');
          setTargetRequestId(undefined);
          setStagedAttachments([]);
          setSubmissionState({ status: 'confirmed', correlationId });
          return;
        }

        if (res.error.kind === 'unavailable') {
          submitLockRef.current = false;
          setSubmissionState({
            status: 'unavailable',
            correlationId,
            message: res.error.message,
          });
          return;
        }

        if (res.error.kind === 'uncertain' || res.error.kind === 'timeout') {
          submitLockRef.current = false;
          setSubmissionState({
            status: 'uncertain',
            correlationId,
            message: res.error.message,
            error: res.error,
          });
          return;
        }

        submitLockRef.current = false;
        setSubmissionState({
          status: 'error',
          correlationId,
          error: res.error,
        });
        return;
      }

      const fallbackRes = await services.grievances.sendCommunication(referenceId, trimmed);
      if (gen !== caseGenRef.current) return;
      if (fallbackRes.ok) {
        onConfirmed(
          {
            communicationId: `comm-${correlationId}`,
            sender: 'citizen',
            authorLabel: 'Citizen',
            message: trimmed,
            timestamp: new Date().toISOString(),
          },
          targetRequestId
        );
        cleanupAllResources();
        setMessageText('');
        setTargetRequestId(undefined);
        setStagedAttachments([]);
        setSubmissionState({ status: 'confirmed', correlationId });
        return;
      }

      submitLockRef.current = false;
      if (fallbackRes.error.kind === 'unavailable') {
        setSubmissionState({
          status: 'unavailable',
          correlationId,
          message: fallbackRes.error.message,
        });
      } else if (fallbackRes.error.kind === 'uncertain' || fallbackRes.error.kind === 'timeout') {
        setSubmissionState({
          status: 'uncertain',
          correlationId,
          message: fallbackRes.error.message,
          error: fallbackRes.error,
        });
      } else {
        setSubmissionState({
          status: 'error',
          correlationId,
          error: fallbackRes.error,
        });
      }
    } catch {
      if (gen !== caseGenRef.current) return;
      submitLockRef.current = false;
      setSubmissionState({
        status: 'uncertain',
        correlationId,
        message: 'Transmission outcome could not be verified.',
      });
    }
  }, [
    cleanupAllResources,
    messageText,
    onConfirmed,
    referenceId,
    services.grievances,
    stagedAttachments,
    submissionState.status,
    targetRequestId,
  ]);

  const reconcileUncertainSubmission = useCallback(async () => {
    if (
      !referenceId ||
      submissionState.status !== 'uncertain' ||
      !submissionState.correlationId ||
      !services.grievances.reconcileSupplementalResponse
    ) {
      return;
    }
    const gen = caseGenRef.current;
    const correlationId = submissionState.correlationId;
    setSubmissionState({ status: 'submitting', correlationId });
    try {
      const res = await services.grievances.reconcileSupplementalResponse(
        referenceId,
        correlationId
      );
      if (gen !== caseGenRef.current) return;
      if (res.ok && res.data.confirmed && res.data.communication) {
        onConfirmed(res.data.communication, targetRequestId);
        cleanupAllResources();
        setMessageText('');
        setTargetRequestId(undefined);
        setStagedAttachments([]);
        setSubmissionState({ status: 'confirmed', correlationId });
      } else if (res.ok && !res.data.confirmed) {
        setSubmissionState({
          status: 'idle',
        });
      } else if (!res.ok) {
        setSubmissionState({
          status: res.error.kind === 'unavailable' ? 'unavailable' : 'uncertain',
          correlationId,
          message: res.error.message,
          error: res.error,
        });
      }
    } catch {
      if (gen !== caseGenRef.current) return;
      setSubmissionState({
        status: 'uncertain',
        correlationId,
        message: 'Reconciliation check could not be completed.',
      });
    }
  }, [
    cleanupAllResources,
    onConfirmed,
    referenceId,
    services.grievances,
    submissionState,
    targetRequestId,
  ]);

  return {
    messageText,
    setMessageText,
    targetRequestId,
    setTargetRequestId,
    stagedAttachments,
    validationWarnings,
    clearWarnings: () => setValidationWarnings([]),
    submissionState,
    addFiles,
    removeAttachment,
    updateAttachmentDescription,
    submitResponse,
    reconcileUncertainSubmission,
  };
}
