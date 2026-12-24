import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { LocalAttachmentId } from '../../../domain/types';
import {
  createCorrelationId,
  createLocalAttachmentId,
  formatFileSize,
  inferEvidenceCategory,
  validateEvidenceFile,
} from '../../../domain/validation';
import { CitizenServices } from '../../../services/contracts';
import { detectDecisionVersionConflict } from '../resolutionSelectors';
import {
  CitizenCaseResolution,
  LocalActionStagedAttachment,
  ResolutionActionAttemptState,
  ResolutionActionSnapshot,
  ResolutionActionType,
} from '../resolutionTypes';

interface UseResolutionActionOptions {
  referenceId: string | null;
  resolution: CitizenCaseResolution | null;
  isCaseAuthorized: boolean;
  services: CitizenServices;
  onActionAcknowledged?: () => void;
}

type ActionTextDrafts = Record<ResolutionActionType, string>;
type ActionDeclarations = Record<ResolutionActionType, boolean>;

const EMPTY_TEXTS: ActionTextDrafts = {
  feedback: '',
  clarification: '',
  acknowledgement: '',
  appeal: '',
  reopening: '',
};

const EMPTY_DECLARATIONS: ActionDeclarations = {
  feedback: false,
  clarification: false,
  acknowledgement: false,
  appeal: false,
  reopening: false,
};

/**
 * Shared resolution follow-up action coordinator mounted above transient tab/modal
 * components so in-memory drafts, confirmation snapshots, and unresolved transaction
 * states survive tab switching and contextual surface dismissal, while wiping
 * cleanly on case switch, unmount, or authorization invalidation.
 */
export function useResolutionAction({
  referenceId,
  resolution,
  isCaseAuthorized,
  services,
  onActionAcknowledged,
}: UseResolutionActionOptions) {
  const [activeAction, setActiveAction] = useState<ResolutionActionType | null>(null);
  const [textDrafts, setTextDrafts] = useState<ActionTextDrafts>(EMPTY_TEXTS);
  const [declarations, setDeclarations] = useState<ActionDeclarations>(EMPTY_DECLARATIONS);
  const [stagedAttachments, setStagedAttachments] = useState<
    Record<ResolutionActionType, LocalActionStagedAttachment[]>
  >({
    feedback: [],
    clarification: [],
    acknowledgement: [],
    appeal: [],
    reopening: [],
  });
  const [validationWarnings, setValidationWarnings] = useState<string[]>([]);
  const [snapshots, setSnapshots] = useState<
    Partial<Record<ResolutionActionType, ResolutionActionSnapshot>>
  >({});
  const [attemptState, setAttemptState] = useState<ResolutionActionAttemptState>({
    status: 'idle',
  });

  const fileMapRef = useRef<Map<LocalAttachmentId, File>>(new Map());
  const previewUrlsRef = useRef<Map<LocalAttachmentId, string>>(new Map());
  const caseGenRef = useRef(0);
  const submitLockRef = useRef(false);

  const cleanupResources = useCallback(() => {
    for (const url of previewUrlsRef.current.values()) {
      URL.revokeObjectURL(url);
    }
    previewUrlsRef.current.clear();
    fileMapRef.current.clear();
    submitLockRef.current = false;
  }, []);

  useEffect(() => {
    caseGenRef.current += 1;
    cleanupResources();
    setActiveAction(null);
    setTextDrafts(EMPTY_TEXTS);
    setDeclarations(EMPTY_DECLARATIONS);
    setStagedAttachments({
      feedback: [],
      clarification: [],
      acknowledgement: [],
      appeal: [],
      reopening: [],
    });
    setValidationWarnings([]);
    setSnapshots({});
    setAttemptState({ status: 'idle' });

    return () => {
      caseGenRef.current += 1;
      cleanupResources();
    };
  }, [cleanupResources, isCaseAuthorized, referenceId]);

  const currentDecision = resolution?.currentDecision ?? null;

  const setTextDraft = useCallback((action: ResolutionActionType, value: string) => {
    setTextDrafts((prev) => ({ ...prev, [action]: value }));
    setSnapshots((prev) => {
      if (!prev[action]) return prev;
      const next = { ...prev };
      delete next[action];
      return next;
    });
  }, []);

  const setDeclarationAccepted = useCallback((action: ResolutionActionType, accepted: boolean) => {
    setDeclarations((prev) => ({ ...prev, [action]: accepted }));
    setSnapshots((prev) => {
      if (!prev[action]) return prev;
      const next = { ...prev };
      delete next[action];
      return next;
    });
  }, []);

  const addActionFiles = useCallback((action: ResolutionActionType, files: FileList | File[]) => {
    const incoming = Array.from(files);
    if (incoming.length === 0) return;
    const accepted: LocalActionStagedAttachment[] = [];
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
      setStagedAttachments((prev) => ({
        ...prev,
        [action]: [...prev[action], ...accepted],
      }));
      setSnapshots((prev) => {
        if (!prev[action]) return prev;
        const next = { ...prev };
        delete next[action];
        return next;
      });
    }
  }, []);

  const removeActionFile = useCallback((action: ResolutionActionType, id: LocalAttachmentId) => {
    const url = previewUrlsRef.current.get(id);
    if (url) {
      URL.revokeObjectURL(url);
      previewUrlsRef.current.delete(id);
    }
    fileMapRef.current.delete(id);
    setStagedAttachments((prev) => ({
      ...prev,
      [action]: prev[action].filter((item) => item.localAttachmentId !== id),
    }));
    setSnapshots((prev) => {
      if (!prev[action]) return prev;
      const next = { ...prev };
      delete next[action];
      return next;
    });
  }, []);

  const confirmActionSnapshot = useCallback(
    (action: ResolutionActionType) => {
      if (!referenceId || !resolution || !currentDecision) return;
      const token =
        typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
          ? crypto.randomUUID().slice(0, 8).toUpperCase()
          : Date.now().toString(36).toUpperCase();
      const snapshot: ResolutionActionSnapshot = {
        snapshotId: `LOCAL-ACT-SNAP-${token}`,
        caseReference: referenceId,
        resolutionId: resolution.resolutionId,
        decisionId: currentDecision.decisionId,
        decisionVersion: currentDecision.version,
        actionType: action,
        citizenText: textDrafts[action].trim(),
        attachmentIds: stagedAttachments[action].map((a) => a.localAttachmentId),
        declarationAccepted: declarations[action],
        confirmedAt: new Date().toISOString(),
      };
      setSnapshots((prev) => ({ ...prev, [action]: snapshot }));
    },
    [currentDecision, declarations, referenceId, resolution, stagedAttachments, textDrafts]
  );

  // Invalidate any confirmation snapshot cleanly if currentDecision version amended underneath.
  const activeSnapshot = activeAction ? snapshots[activeAction] ?? null : null;
  const hasVersionConflict = useMemo(() => {
    if (!activeSnapshot || !currentDecision) return false;
    return detectDecisionVersionConflict(
      activeSnapshot.decisionId,
      activeSnapshot.decisionVersion,
      currentDecision
    );
  }, [activeSnapshot, currentDecision]);

  const submitAction = useCallback(
    async (action: ResolutionActionType) => {
      if (!referenceId || !resolution || !currentDecision || !isCaseAuthorized) return;
      if (submitLockRef.current || attemptState.status === 'uncertain') return;

      const snapshot = snapshots[action];
      if (
        (action === 'appeal' || action === 'reopening') &&
        (!snapshot ||
          detectDecisionVersionConflict(
            snapshot.decisionId,
            snapshot.decisionVersion,
            currentDecision
          ))
      ) {
        return;
      }

      if (!services.resolution?.submitFollowUpAction) {
        setAttemptState({
          status: 'unavailable',
          actionType: action,
          message: 'Follow-up resolution submission service is unavailable.',
        });
        return;
      }

      submitLockRef.current = true;
      const gen = caseGenRef.current;
      const correlationId = createCorrelationId();
      const attemptToken =
        typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
          ? crypto.randomUUID().slice(0, 8).toUpperCase()
          : Date.now().toString(36).toUpperCase();
      const attemptId = `RES-ATTEMPT-${attemptToken}` as const;

      const attachedFiles = stagedAttachments[action]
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

      setAttemptState({
        status: 'submitting',
        actionType: action,
        attemptId,
        correlationId,
        targetDecisionId: currentDecision.decisionId,
        targetDecisionVersion: currentDecision.version,
      });

      try {
        const res = await services.resolution.submitFollowUpAction({
          actionType: action,
          referenceId,
          resolutionId: resolution.resolutionId,
          targetDecisionId: currentDecision.decisionId,
          targetDecisionVersion: currentDecision.version,
          correlationId,
          citizenText: textDrafts[action].trim(),
          declarationAccepted: declarations[action],
          attachments: attachedFiles.length > 0 ? attachedFiles : undefined,
        });

        if (gen !== caseGenRef.current) return;
        submitLockRef.current = false;

        if (res.ok && res.data.acknowledged) {
          setAttemptState({
            status: 'acknowledged',
            actionType: action,
            attemptId,
            correlationId,
            targetDecisionId: currentDecision.decisionId,
            targetDecisionVersion: currentDecision.version,
            acknowledgementRef: res.data.officialActionRef,
            message: res.data.statusLabel ?? undefined,
          });
          setTextDrafts((prev) => ({ ...prev, [action]: '' }));
          setDeclarations((prev) => ({ ...prev, [action]: false }));
          stagedAttachments[action].forEach((att) => {
            const url = previewUrlsRef.current.get(att.localAttachmentId);
            if (url) URL.revokeObjectURL(url);
            previewUrlsRef.current.delete(att.localAttachmentId);
            fileMapRef.current.delete(att.localAttachmentId);
          });
          setStagedAttachments((prev) => ({ ...prev, [action]: [] }));
          setSnapshots((prev) => {
            const next = { ...prev };
            delete next[action];
            return next;
          });
          onActionAcknowledged?.();
          return;
        }

        if (!res.ok) {
          if (res.error.kind === 'unavailable') {
            setAttemptState({
              status: 'unavailable',
              actionType: action,
              attemptId,
              correlationId,
              message: res.error.message,
            });
            return;
          }
          if (res.error.kind === 'uncertain' || res.error.kind === 'timeout' || res.error.kind === 'network') {
            setAttemptState({
              status: 'uncertain',
              actionType: action,
              attemptId,
              correlationId,
              targetDecisionId: currentDecision.decisionId,
              targetDecisionVersion: currentDecision.version,
              message: res.error.message,
              error: res.error,
            });
            return;
          }
          setAttemptState({
            status: 'failed',
            actionType: action,
            attemptId,
            correlationId,
            error: res.error,
          });
          return;
        }

        setAttemptState({
          status: 'uncertain',
          actionType: action,
          attemptId,
          correlationId,
          message: 'Follow-up response acknowledgement could not be verified.',
        });
      } catch {
        if (gen !== caseGenRef.current) return;
        submitLockRef.current = false;
        setAttemptState({
          status: 'uncertain',
          actionType: action,
          attemptId,
          correlationId,
          message: 'Follow-up submission outcome could not be verified.',
        });
      }
    },
    [
      attemptState.status,
      currentDecision,
      declarations,
      isCaseAuthorized,
      onActionAcknowledged,
      referenceId,
      resolution,
      services.resolution,
      snapshots,
      stagedAttachments,
      textDrafts,
    ]
  );

  const reconcileAttempt = useCallback(async () => {
    if (
      !referenceId ||
      attemptState.status !== 'uncertain' ||
      !attemptState.correlationId ||
      !services.resolution?.reconcileFollowUpAction
    ) {
      return;
    }
    const gen = caseGenRef.current;
    const prevAction = attemptState.actionType;
    const prevCorr = attemptState.correlationId;
    setAttemptState((prev) => ({ ...prev, status: 'submitting' }));

    try {
      const res = await services.resolution.reconcileFollowUpAction(referenceId, prevCorr);
      if (gen !== caseGenRef.current) return;
      if (res.ok && res.data && res.data.acknowledged) {
        setAttemptState({
          status: 'acknowledged',
          actionType: res.data.actionType,
          correlationId: prevCorr,
          acknowledgementRef: res.data.officialActionRef,
          message: res.data.statusLabel ?? undefined,
        });
        onActionAcknowledged?.();
      } else if (res.ok && res.data === null) {
        setAttemptState({ status: 'idle' });
      } else if (!res.ok) {
        setAttemptState({
          status: res.error.kind === 'unavailable' ? 'unavailable' : 'uncertain',
          actionType: prevAction,
          correlationId: prevCorr,
          message: res.error.message,
          error: res.error,
        });
      } else {
        setAttemptState({
          status: 'uncertain',
          actionType: prevAction,
          correlationId: prevCorr,
          message: 'Submission status remains uncertain.',
        });
      }
    } catch {
      if (gen !== caseGenRef.current) return;
      setAttemptState({
        status: 'uncertain',
        actionType: prevAction,
        correlationId: prevCorr,
        message: 'Reconciliation check could not be completed.',
      });
    }
  }, [attemptState, onActionAcknowledged, referenceId, services.resolution]);

  return {
    activeAction,
    setActiveAction,
    textDrafts,
    setTextDraft,
    declarations,
    setDeclarationAccepted,
    stagedAttachments,
    addActionFiles,
    removeActionFile,
    validationWarnings,
    clearWarnings: () => setValidationWarnings([]),
    snapshots,
    hasVersionConflict,
    confirmActionSnapshot,
    attemptState,
    clearAttemptOutcome: () => setAttemptState({ status: 'idle' }),
    submitAction,
    reconcileAttempt,
  };
}
