import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import { LanguageCode } from '../../types/cipher';
import {
  DraftContactPreferences,
  DraftDocumentUpdateEvent,
  EvidenceReplacementRecord,
  GrievanceDraft,
  InformationProvenance,
  IntakeMessage,
  LivingDocumentSectionId,
  LocalAttachmentId,
  LocalDraftId,
  LocalEvidenceAttachment,
  LocalIntakeMethod,
  RegistrationState,
  ServiceError,
} from '../domain/types';
import { getUncommittedComposerAttachments } from '../evidence/evidenceSelectors';
import {
  createCorrelationId,
  createEmptyDraft,
  createLocalAttachmentId,
  formatFileSize,
  hasUserEnteredContactPreferences,
  hasUserEnteredDraftContent,
  inferEvidenceCategory,
  validateEvidenceFile,
} from '../domain/validation';
import {
  normalizeServiceError,
  validateAssistantMessagePayload,
  validateRegistrationReceiptPayload,
} from '../services/transport';
import {
  buildImmutableReviewSnapshot,
  evaluateRegistrationEligibility,
} from '../registration/reviewSnapshot';
import {
  ConfirmedReviewSnapshot,
  RegistrationAttemptId,
} from '../registration/registrationTypes';
import { useObjectUrls } from '../hooks/useObjectUrls';
import { useCitizenAuth } from '../auth/AuthContext';
import {
  backendLanguageToCode,
  LANGUAGE_CODE_TO_BACKEND,
  portalApi,
  PortalCapabilitiesResponse,
  PortalDraftSession,
  PortalIntakeMethod,
  PortalProcessingMode,
  PortalSessionSummary,
} from '../services/live/portalApiClient';
import {
  getActiveServerConversationId,
  setActiveServerConversationId,
} from '../services/live/livePortalServices';
import { useCitizenServices } from './CitizenServicesContext';

export type EditableDraftField =
  | 'category'
  | 'location'
  | 'incidentDate'
  | 'incidentTime'
  | 'description'
  | 'additionalInfo';

export type VoiceTranscriptApplyMode = 'auto_if_empty' | 'append' | 'statement_only';

interface CitizenDraftContextValue {
  draft: GrievanceDraft;
  messages: IntakeMessage[];
  citizenStatements: IntakeMessage[];
  unreviewedStatements: IntakeMessage[];
  incorporatedMessageIds: string[];
  attachments: LocalEvidenceAttachment[];
  intakeError: ServiceError | null;
  isSendingMessage: boolean;
  registrationState: RegistrationState;
  isDraftDirty: boolean;
  hasUnsentComposerText: boolean;
  setHasUnsentComposerText: (dirty: boolean) => void;
  hasUnsavedNarrativeEdit: boolean;
  setHasUnsavedNarrativeEdit: (dirty: boolean) => void;
  lastDocumentUpdate: DraftDocumentUpdateEvent | null;
  reviewRevision: number;
  isReviewConfirmed: boolean;
  wasConfirmationInvalidated: boolean;
  setReviewConfirmed: (confirmed: boolean) => void;
  setSelectedMethod: (method: LocalIntakeMethod) => void;
  updateDraftField: (
    field: EditableDraftField,
    value: string,
    provenance?: InformationProvenance
  ) => void;
  updateContactPreferences: (prefs: DraftContactPreferences) => void;
  sendIntakeMessage: (
    text: string,
    language: LanguageCode,
    onLocalAccepted?: () => void
  ) => Promise<boolean>;
  clearIntakeError: () => void;
  appendStatementToDescription: (messageId: string) => void;
  markAllStatementsReviewed: () => void;
  applyReviewedVoiceTranscript: (
    transcript: string,
    languageUsed: LanguageCode,
    mode?: VoiceTranscriptApplyMode
  ) => void;
  setHasUnsavedVoiceRecording: (dirty: boolean) => void;
  registerRecorderCleanup: (cleanup: (() => void) | null) => void;
  addEvidenceFiles: (files: FileList) => string | null;
  replaceEvidenceFile: (
    localAttachmentId: LocalAttachmentId,
    file: File,
    keepDescription?: boolean
  ) => string | null;
  removeEvidenceFile: (localAttachmentId: LocalAttachmentId) => void;
  updateAttachmentDescription: (
    localAttachmentId: LocalAttachmentId,
    description: string
  ) => void;
  toggleAttachmentStatementLink: (
    localAttachmentId: LocalAttachmentId,
    statementId: string
  ) => void;
  setAttachmentGrievanceAssociation: (
    localAttachmentId: LocalAttachmentId,
    associated: boolean
  ) => void;
  readAttachmentTextPreview: (
    localAttachmentId: LocalAttachmentId
  ) => Promise<{ text: string; truncated: boolean } | null>;
  computeAttachmentSha256: (
    localAttachmentId: LocalAttachmentId
  ) => Promise<
    { ok: true; hash: string } | { ok: false; reason: 'unsupported' | 'too_large' | 'unavailable' }
  >;
  confirmedSnapshot: ConfirmedReviewSnapshot | null;
  submitConfirmedDraft: () => Promise<void>;
  reconcileRegistrationAttempt: () => Promise<void>;
  markSealAnimationConsumed: (attemptId?: RegistrationAttemptId) => void;
  resetRegistrationState: () => void;
  discardDraft: (language: LanguageCode) => void;
  processingMode: PortalProcessingMode;
  intakeMethod: PortalIntakeMethod;
  onlineConsentGiven: boolean;
  serverSession: PortalDraftSession | null;
  savedSessions: PortalSessionSummary[];
  capabilitiesDetail: PortalCapabilitiesResponse | null;
  draftSaveStatus: 'idle' | 'saving' | 'saved' | 'paused' | 'error';
  setProcessingModeChoice: (
    mode: PortalProcessingMode,
    consent?: boolean
  ) => Promise<boolean>;
  setIntakeMethodChoice: (method: PortalIntakeMethod) => Promise<boolean>;
  syncSessionLanguage: (language: LanguageCode) => Promise<void>;
  refreshSavedSessions: () => Promise<void>;
  resumeSavedSession: (conversationId: string) => Promise<boolean>;
  deleteSavedSession: (
    conversationId: string
  ) => Promise<{ ok: true; wasActive: boolean } | { ok: false; error: string }>;
  deletingConversationId: string | null;
  pauseCurrentSession: () => Promise<boolean>;
  startNewDraft: (language: LanguageCode) => void;
  transcribeVoiceBlob: (
    audioBlob: Blob,
    language: LanguageCode
  ) => Promise<{ ok: true; transcript: string } | { ok: false; error: string }>;
}

const CitizenDraftContext = createContext<CitizenDraftContextValue | null>(null);

function nowTimeLabel(language: LanguageCode): string {
  const locale = language === 'hi' ? 'hi-IN' : language === 'mr' ? 'mr-IN' : 'en-IN';
  try {
    return new Date().toLocaleTimeString(locale, {
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return new Date().toISOString();
  }
}

export const CitizenDraftProvider: React.FC<{
  initialLanguage: LanguageCode;
  children: React.ReactNode;
}> = ({ initialLanguage, children }) => {
  const { services, capabilities } = useCitizenServices();
  const { status: authStatus, user: authUser } = useCitizenAuth();
  const isAuthenticated = authStatus === 'authenticated';
  const authUserId = authUser?.id ?? null;
  const prevAuthUserIdRef = useRef<string | null>(null);
  const { createUrl, revokeUrl, revokeAll } = useObjectUrls();

  const [processingMode, setProcessingMode] = useState<PortalProcessingMode>('online');
  const [intakeMethod, setIntakeMethod] = useState<PortalIntakeMethod>('FREEFORM');
  const [onlineConsentGiven, setOnlineConsentGiven] = useState<boolean>(true);
  const processingModeRef = useRef<PortalProcessingMode>('online');
  const onlineConsentRef = useRef<boolean>(true);
  const [serverSession, setServerSession] = useState<PortalDraftSession | null>(null);
  const [savedSessions, setSavedSessions] = useState<PortalSessionSummary[]>([]);
  const [capabilitiesDetail, setCapabilitiesDetail] =
    useState<PortalCapabilitiesResponse | null>(null);
  const [draftSaveStatus, setDraftSaveStatus] = useState<
    'idle' | 'saving' | 'saved' | 'paused' | 'error'
  >('idle');

  const [draft, setDraft] = useState<GrievanceDraft>(() =>
    createEmptyDraft(initialLanguage)
  );
  const [messages, setMessages] = useState<IntakeMessage[]>([]);
  const [incorporatedMessageIds, setIncorporatedMessageIds] = useState<string[]>([]);
  const [attachments, setAttachments] = useState<LocalEvidenceAttachment[]>([]);
  const [hasUnsavedVoiceRecording, setHasUnsavedVoiceRecording] = useState(false);
  const [hasUnsentComposerText, setHasUnsentComposerText] = useState(false);
  const [hasUnsavedNarrativeEdit, setHasUnsavedNarrativeEdit] = useState(false);
  const [lastDocumentUpdate, setLastDocumentUpdate] = useState<DraftDocumentUpdateEvent | null>(
    null
  );
  const [reviewRevision, setReviewRevision] = useState(0);
  const [confirmedReviewRevision, setConfirmedReviewRevision] = useState<number | null>(null);
  const [confirmedSnapshot, setConfirmedSnapshot] = useState<ConfirmedReviewSnapshot | null>(null);
  const [wasConfirmationInvalidated, setWasConfirmationInvalidated] = useState(false);
  const [intakeError, setIntakeError] = useState<ServiceError | null>(null);
  const [isSendingMessage, setIsSendingMessage] = useState(false);
  const [deletingConversationId, setDeletingConversationId] = useState<string | null>(null);
  const deletingIdsRef = useRef<Set<string>>(new Set());
  const [registrationState, setRegistrationState] = useState<RegistrationState>({
    status: 'idle',
  });

  const activeRecorderCleanupRef = useRef<(() => void) | null>(null);
  const draftGenerationRef = useRef(0);
  const activeIntakeAbortRef = useRef<AbortController | null>(null);
  const activeRegistrationAbortRef = useRef<AbortController | null>(null);
  const inFlightDispatchRef = useRef(false);
  const registrationInFlightRef = useRef(false);
  const pendingAttemptRef = useRef<{
    snapshotId: ConfirmedReviewSnapshot['snapshotId'];
    attemptId: RegistrationAttemptId;
    correlationId: ReturnType<typeof createCorrelationId>;
  } | null>(null);
  const reviewRevisionRef = useRef(0);
  const confirmedRevisionRef = useRef<number | null>(null);
  const updateEventIdRef = useRef(0);
  const fileMapRef = useRef<Map<LocalAttachmentId, File>>(new Map());
  const attachmentsRef = useRef<LocalEvidenceAttachment[]>(attachments);

  useEffect(() => {
    attachmentsRef.current = attachments;
  }, [attachments]);

  const emitDocumentUpdate = useCallback(
    (
      section: LivingDocumentSectionId,
      sourceStatementId?: string,
      attachmentId?: LocalAttachmentId,
      draftIdOverride?: LocalDraftId
    ) => {
      updateEventIdRef.current += 1;
      setLastDocumentUpdate({
        id: updateEventIdRef.current,
        draftId: draftIdOverride ?? draft.localDraftId,
        section,
        sourceStatementId,
        attachmentId,
      });
    },
    [draft.localDraftId]
  );

  useEffect(() => {
    const fileMap = fileMapRef.current;
    return () => {
      activeRegistrationAbortRef.current?.abort();
      fileMap.clear();
    };
  }, []);

  const hydrateFromServerSession = useCallback(
    (sess: PortalDraftSession) => {
      setActiveServerConversationId(sess.conversation_id);
      setServerSession(sess);
      processingModeRef.current = sess.processing_mode;
      onlineConsentRef.current = sess.online_consent_given;
      setProcessingMode(sess.processing_mode);
      setIntakeMethod(sess.intake_mode);
      setOnlineConsentGiven(sess.online_consent_given);
      setDraftSaveStatus(sess.session_state === 'PAUSED' ? 'paused' : 'saved');

      const langCode = backendLanguageToCode(sess.selected_language);
      const nowIso = sess.updated_at || new Date().toISOString();

      const viewFields =
        sess.selected_language_code &&
        sess.selected_language_code !== 'en' &&
        sess.localized_fields &&
        Object.keys(sess.localized_fields).length > 0
          ? { ...sess.fields, ...sess.localized_fields }
          : sess.fields;

      setDraft((prev) => ({
        ...prev,
        stage:
          sess.completeness?.completeness_status === 'READY_FOR_REVIEW' ||
          sess.session_state === 'AWAITING_REVIEW'
            ? 'awaiting_review'
            : 'editing',
        lastUpdatedAt: nowIso,
        category:
          sess.classification?.display_label &&
          sess.classification.display_label !== 'Pending Classification'
            ? {
                value: sess.classification.subcategory
                  ? `${sess.classification.display_label} (${sess.classification.subcategory})`
                  : sess.classification.display_label,
                provenance: 'backend_extracted',
                updatedAt: nowIso,
              }
            : prev.category,
        location: viewFields.incident_location
          ? { value: viewFields.incident_location, provenance: 'backend_extracted', updatedAt: nowIso }
          : prev.location,
        incidentDate: viewFields.incident_date
          ? { value: viewFields.incident_date, provenance: 'backend_extracted', updatedAt: nowIso }
          : prev.incidentDate,
        incidentTime: viewFields.incident_time
          ? { value: viewFields.incident_time, provenance: 'backend_extracted', updatedAt: nowIso }
          : prev.incidentTime,
        description: viewFields.complaint_narrative
          ? { value: viewFields.complaint_narrative, provenance: 'backend_extracted', updatedAt: nowIso }
          : prev.description,
        additionalInfo:
          viewFields.impact_summary || viewFields.desired_assistance || viewFields.prior_action_taken
            ? {
                value: [
                  viewFields.impact_summary ? `Impact: ${viewFields.impact_summary}` : '',
                  viewFields.desired_assistance
                    ? `Requested assistance: ${viewFields.desired_assistance}`
                    : '',
                  viewFields.prior_action_taken
                    ? `Prior action: ${viewFields.prior_action_taken}`
                    : '',
                ]
                  .filter(Boolean)
                  .join('\n'),
                provenance: 'backend_extracted',
                updatedAt: nowIso,
              }
            : prev.additionalInfo,
        contactPreferences: {
          ...prev.contactPreferences,
          emailAddress: sess.profile?.email || prev.contactPreferences.emailAddress,
          preferredLanguage: langCode,
        },
      }));

      if (Array.isArray(sess.messages) && sess.messages.length > 0) {
        const isOutOfScope =
          sess.session_state === 'OUT_OF_SCOPE' ||
          sess.classification?.is_supported === false;
        const isReadyForReview =
          !isOutOfScope &&
          (sess.completeness?.completeness_status === 'READY_FOR_REVIEW' ||
            sess.session_state === 'AWAITING_REVIEW');
        const lastAssistantIdx = sess.messages.reduce(
          (acc, m, idx) => (m.role === 'assistant' ? idx : acc),
          -1
        );
        const mappedMessages: IntakeMessage[] = sess.messages.map((m, idx) => ({
          id: m.message_id,
          sender: m.role === 'citizen' ? 'citizen' : m.role === 'assistant' ? 'assistant' : 'system',
          text: m.corrected_transcript || m.raw_transcript || m.original_text,
          timestamp: m.created_at
            ? new Date(m.created_at).toLocaleTimeString(
                langCode === 'hi' ? 'hi-IN' : langCode === 'mr' ? 'mr-IN' : 'en-IN',
                { hour: '2-digit', minute: '2-digit' }
              )
            : nowTimeLabel(langCode),
          language: backendLanguageToCode(m.selected_language || sess.selected_language),
          provenance: m.role === 'citizen' ? 'citizen_provided' : 'backend_extracted',
          sourceKind:
            m.input_type === 'voice'
              ? 'voice_transcript'
              : m.role === 'assistant'
              ? 'backend_assistant'
              : 'text_entry',
          operationStatus: m.processing_status === 'FAILED' ? 'failed' : 'completed',
          errorSummary: m.error_code ?? undefined,
          actionHints:
            isReadyForReview && idx === lastAssistantIdx
              ? [{ kind: 'open_review', label: 'Review & Submit' }]
              : undefined,
        }));
        setMessages((prev) => {
          const serverIds = new Set(mappedMessages.map((m) => m.id));
          const pendingOptimistic = prev.filter(
            (m) =>
              m.sender === 'citizen' &&
              (m.operationStatus === 'sending' || m.operationStatus === 'local') &&
              !serverIds.has(m.id) &&
              !mappedMessages.some(
                (sm) => sm.sender === 'citizen' && sm.text.trim() === m.text.trim()
              )
          );
          return [...mappedMessages, ...pendingOptimistic];
        });
      }

      if (sess.evidence.length > 0) {
        setAttachments((prev) => {
          const byServerId = new Map(
            prev.filter((a) => a.serverEvidenceId).map((a) => [a.serverEvidenceId!, a])
          );
          const merged: LocalEvidenceAttachment[] = sess.evidence.map((ev) => {
            const existing = byServerId.get(ev.evidence_id);
            const processingState: LocalEvidenceAttachment['processingState'] =
              ev.extraction_status === 'SUCCEEDED'
                ? 'results_available'
                : ev.extraction_status === 'FAILED_RETRYABLE' || ev.extraction_status === 'UNSUPPORTED'
                ? 'processing_failed'
                : 'queued';
            return (
              existing || {
                localAttachmentId: `LOCAL-FILE-${ev.evidence_id}`,
                fileName: ev.original_filename,
                category: inferEvidenceCategory(ev.mime_type, ev.original_filename),
                mimeType: ev.mime_type,
                sizeBytes: ev.file_size,
                sizeLabel: formatFileSize(ev.file_size),
                selectedAt: ev.created_at,
                localState: 'uploaded_unverified',
                transferState: 'upload_acknowledged',
                processingState,
                citizenDescription: ev.extracted_text ? ev.extracted_text.slice(0, 240) : '',
                linkedStatementIds: [],
                associatedWithGrievance: true,
                sha256: ev.sha256_hash,
                serverEvidenceId: ev.evidence_id,
              }
            );
          });
          const localOnly = prev.filter((a) => !a.serverEvidenceId);
          return [...merged, ...localOnly];
        });
      }
    },
    []
  );

  const refreshSavedSessions = useCallback(async () => {
    if (!isAuthenticated) return;
    const res = await portalApi.listSessions();
    if (res.ok) {
      setSavedSessions(Array.isArray(res.data?.sessions) ? res.data.sessions : []);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    let active = true;
    portalApi.getCapabilities().then((res) => {
      if (!active || !res.ok) return;
      setCapabilitiesDetail(res.data);
      if (!res.data.online.available && res.data.offline.available) {
        processingModeRef.current = 'offline';
        onlineConsentRef.current = false;
        setProcessingMode('offline');
        setOnlineConsentGiven(false);
      }
    });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (isAuthenticated) {
      void refreshSavedSessions();
    } else {
      setSavedSessions([]);
      setServerSession(null);
      setActiveServerConversationId(null);
    }
  }, [isAuthenticated, refreshSavedSessions]);

  const ensureServerSession = useCallback(
    async (language: LanguageCode, signal?: AbortSignal): Promise<string | null> => {
      const existingId = getActiveServerConversationId();
      if (existingId) return existingId;
      setDraftSaveStatus('saving');
      const activeMode = processingModeRef.current;
      const activeConsent = activeMode === 'online' ? onlineConsentRef.current : false;
      const created = await portalApi.createSession(
        {
          processing_mode: activeMode,
          intake_mode: intakeMethod,
          online_consent_given: activeConsent,
          preferred_language: LANGUAGE_CODE_TO_BACKEND[language] || 'English',
        },
        signal
      );
      if (!created.ok) {
        setDraftSaveStatus('error');
        setIntakeError(created.error);
        return null;
      }
      hydrateFromServerSession(created.data);
      void refreshSavedSessions();
      return created.data.conversation_id;
    },
    [hydrateFromServerSession, intakeMethod, onlineConsentGiven, processingMode, refreshSavedSessions]
  );

  const setProcessingModeChoice = useCallback(
    async (mode: PortalProcessingMode, consent = true): Promise<boolean> => {
      const prevMode = processingModeRef.current;
      const prevConsent = onlineConsentRef.current;
      const nextConsent = mode === 'online' ? consent : false;
      processingModeRef.current = mode;
      onlineConsentRef.current = nextConsent;
      setProcessingMode(mode);
      setOnlineConsentGiven(nextConsent);
      const convId = getActiveServerConversationId();
      if (!convId) return true;
      setDraftSaveStatus('saving');
      const res = await portalApi.switchProcessingMode(convId, {
        processing_mode: mode,
        online_consent_given: mode === 'online' ? consent : false,
      });
      if (!res.ok) {
        processingModeRef.current = prevMode;
        onlineConsentRef.current = prevConsent;
        setProcessingMode(prevMode);
        setOnlineConsentGiven(prevConsent);
        setDraftSaveStatus('error');
        setIntakeError(res.error);
        return false;
      }
      hydrateFromServerSession(res.data);
      return true;
    },
    [hydrateFromServerSession]
  );

  const setIntakeMethodChoice = useCallback(
    async (method: PortalIntakeMethod): Promise<boolean> => {
      setIntakeMethod(method);
      const convId = getActiveServerConversationId();
      if (!convId) return true;
      setDraftSaveStatus('saving');
      const res = await portalApi.switchIntakeMethod(convId, method);
      if (!res.ok) {
        setDraftSaveStatus('error');
        setIntakeError(res.error);
        return false;
      }
      hydrateFromServerSession(res.data);
      return true;
    },
    [hydrateFromServerSession]
  );

  const syncSessionLanguage = useCallback(
    async (language: LanguageCode) => {
      const convId = getActiveServerConversationId();
      if (!convId) return;
      const res = await portalApi.updateLanguage(
        convId,
        LANGUAGE_CODE_TO_BACKEND[language] || 'English'
      );
      if (res.ok) {
        hydrateFromServerSession(res.data);
      }
    },
    [hydrateFromServerSession]
  );

  const resumeSavedSession = useCallback(
    async (conversationId: string): Promise<boolean> => {
      setDraftSaveStatus('saving');
      const res = await portalApi.resumeSession(conversationId);
      if (!res.ok) {
        setDraftSaveStatus('error');
        setIntakeError(res.error);
        return false;
      }
      hydrateFromServerSession(res.data);
      void refreshSavedSessions();
      return true;
    },
    [hydrateFromServerSession, refreshSavedSessions]
  );

  const deleteSavedSession = useCallback(
    async (
      conversationId: string
    ): Promise<{ ok: true; wasActive: boolean } | { ok: false; error: string }> => {
      if (!conversationId || deletingIdsRef.current.has(conversationId)) {
        return { ok: false, error: 'Deletion already in progress.' };
      }
      deletingIdsRef.current.add(conversationId);
      setDeletingConversationId(conversationId);
      try {
        const res = await portalApi.deleteSession(conversationId);
        if (!res.ok || !res.data?.deleted) {
          return {
            ok: false,
            error: res.ok
              ? 'This conversation could not be deleted.'
              : res.error.message || 'Unable to delete this conversation.',
          };
        }
        const wasActive =
          getActiveServerConversationId() === conversationId ||
          serverSession?.conversation_id === conversationId;
        setSavedSessions((prev) =>
          prev.filter((s) => s.conversation_id !== conversationId)
        );
        if (wasActive) {
          draftGenerationRef.current += 1;
          activeIntakeAbortRef.current?.abort();
          setActiveServerConversationId(null);
          setServerSession(null);
          setMessages([]);
          setIncorporatedMessageIds([]);
          revokeAll();
          fileMapRef.current.clear();
          setAttachments([]);
          setDraft(createEmptyDraft(initialLanguage));
          setDraftSaveStatus('idle');
          setIntakeError(null);
          setHasUnsentComposerText(false);
          setHasUnsavedNarrativeEdit(false);
          setHasUnsavedVoiceRecording(false);
          setReviewRevision(0);
          reviewRevisionRef.current = 0;
          setConfirmedReviewRevision(null);
          confirmedRevisionRef.current = null;
          setConfirmedSnapshot(null);
          setWasConfirmationInvalidated(false);
        }
        void refreshSavedSessions();
        return { ok: true, wasActive };
      } finally {
        deletingIdsRef.current.delete(conversationId);
        setDeletingConversationId((curr) => (curr === conversationId ? null : curr));
      }
    },
    [initialLanguage, refreshSavedSessions, revokeAll, serverSession?.conversation_id]
  );

  const pauseCurrentSession = useCallback(async (): Promise<boolean> => {
    const convId = getActiveServerConversationId();
    if (!convId) return false;
    setDraftSaveStatus('saving');
    const res = await portalApi.pauseSession(convId);
    if (!res.ok) {
      setDraftSaveStatus('error');
      setIntakeError(res.error);
      return false;
    }
    hydrateFromServerSession(res.data);
    void refreshSavedSessions();
    return true;
  }, [hydrateFromServerSession, refreshSavedSessions]);

  const transcribeVoiceBlob = useCallback(
    async (
      audioBlob: Blob,
      language: LanguageCode
    ): Promise<{ ok: true; transcript: string } | { ok: false; error: string }> => {
      const convId = await ensureServerSession(language);
      if (!convId) {
        return {
          ok: false,
          error: 'Could not initialize a grievance session for voice transcription.',
        };
      }
      setDraftSaveStatus('saving');
      const res = await portalApi.transcribeVoice(convId, audioBlob, 'voice_note.webm');
      if (!res.ok) {
        setDraftSaveStatus('error');
        return { ok: false, error: res.error.message };
      }
      setDraftSaveStatus('saved');
      const directTranscript = (res.data.raw_transcript || '').trim();
      if (directTranscript) {
        return { ok: true, transcript: directTranscript };
      }
      if (Array.isArray(res.data.messages) && res.data.messages.length > 0) {
        const lastVoice = [...res.data.messages]
          .reverse()
          .find((m) => m.input_type === 'voice');
        return {
          ok: true,
          transcript: (lastVoice?.corrected_transcript || lastVoice?.raw_transcript || '').trim(),
        };
      }
      return { ok: true, transcript: '' };
    },
    [ensureServerSession, hydrateFromServerSession]
  );

  const citizenStatements = useMemo(
    () => messages.filter((m) => m.sender === 'citizen'),
    [messages]
  );

  const isReviewConfirmed =
    confirmedReviewRevision !== null &&
    confirmedReviewRevision === reviewRevision &&
    confirmedSnapshot !== null;

  const setReviewConfirmed = useCallback(
    (confirmed: boolean) => {
      const next = confirmed ? reviewRevisionRef.current : null;
      confirmedRevisionRef.current = next;
      setConfirmedReviewRevision(next);
      setWasConfirmationInvalidated(false);
      if (confirmed) {
        setConfirmedSnapshot(
          buildImmutableReviewSnapshot({
            draft,
            reviewRevision: reviewRevisionRef.current,
            citizenStatements,
            incorporatedMessageIds,
            attachments,
          })
        );
      } else {
        setConfirmedSnapshot(null);
      }
    },
    [attachments, citizenStatements, draft, incorporatedMessageIds]
  );

  const bumpReviewRevision = useCallback(() => {
    reviewRevisionRef.current += 1;
    setReviewRevision(reviewRevisionRef.current);
    pendingAttemptRef.current = null;
    if (confirmedRevisionRef.current !== null) {
      confirmedRevisionRef.current = null;
      setConfirmedReviewRevision(null);
      setConfirmedSnapshot(null);
      setWasConfirmationInvalidated(true);
    }
  }, []);

  useEffect(() => {
    return () => {
      activeIntakeAbortRef.current?.abort();
    };
  }, []);

  const registerRecorderCleanup = useCallback((cleanup: (() => void) | null) => {
    activeRecorderCleanupRef.current = cleanup;
  }, []);

  // (citizenStatements defined above for snapshot capture)

  const unreviewedStatements = useMemo(
    () => citizenStatements.filter((m) => !incorporatedMessageIds.includes(m.id)),
    [citizenStatements, incorporatedMessageIds]
  );

  const isDraftDirty = useMemo(
    () =>
      hasUserEnteredDraftContent(draft) ||
      hasUserEnteredContactPreferences(draft) ||
      citizenStatements.length > 0 ||
      attachments.length > 0 ||
      hasUnsavedVoiceRecording ||
      hasUnsentComposerText ||
      hasUnsavedNarrativeEdit,
    [
      attachments.length,
      citizenStatements.length,
      draft,
      hasUnsavedNarrativeEdit,
      hasUnsavedVoiceRecording,
      hasUnsentComposerText,
    ]
  );

  useEffect(() => {
    if (!isDraftDirty || typeof window === 'undefined') return;
    const handleBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = '';
    };
    window.addEventListener('beforeunload', handleBeforeUnload);
    return () => {
      window.removeEventListener('beforeunload', handleBeforeUnload);
    };
  }, [isDraftDirty]);

  const setSelectedMethod = useCallback((method: LocalIntakeMethod) => {
    setDraft((prev) => ({
      ...prev,
      selectedMethod: method,
      lastUpdatedAt: new Date().toISOString(),
    }));
  }, []);

  const updateDraftField = useCallback(
    (
      field: EditableDraftField,
      value: string,
      provenance: InformationProvenance = 'citizen_provided'
    ) => {
      if (draft[field].value === value && draft[field].provenance === provenance) return;
      const changedText = draft[field].value !== value;
      const nowIso = new Date().toISOString();
      setDraft((prev) => ({
        ...prev,
        stage: prev.stage === 'draft' ? 'editing' : prev.stage,
        lastUpdatedAt: nowIso,
        [field]: {
          value,
          provenance,
          updatedAt: nowIso,
        },
      }));
      if (changedText) {
        bumpReviewRevision();
        if (field === 'description') {
          emitDocumentUpdate('narrative');
        }
        const convId = getActiveServerConversationId();
        if (convId && provenance !== 'backend_extracted') {
          const backendKeyMap: Record<EditableDraftField, string> = {
            category: 'desired_assistance',
            location: 'incident_location',
            incidentDate: 'incident_date',
            incidentTime: 'incident_time',
            description: 'complaint_narrative',
            additionalInfo: 'impact_summary',
          };
          const backendKey = backendKeyMap[field];
          void portalApi.updateField(convId, backendKey, value || null).then((res) => {
            if (res.ok) {
              setServerSession(res.data);
              setDraftSaveStatus('saved');
            }
          });
        }
      }
    },
    [bumpReviewRevision, draft, emitDocumentUpdate]
  );

  const updateContactPreferences = useCallback(
    (prefs: DraftContactPreferences) => {
      const prev = draft.contactPreferences;
      const changed =
        prev.sms !== prefs.sms ||
        prev.whatsapp !== prefs.whatsapp ||
        prev.email !== prefs.email ||
        prev.phone !== prefs.phone ||
        prev.emailAddress !== prefs.emailAddress ||
        prev.preferredLanguage !== prefs.preferredLanguage;
      if (!changed) return;
      setDraft((current) => ({
        ...current,
        lastUpdatedAt: new Date().toISOString(),
        contactPreferences: prefs,
      }));
      bumpReviewRevision();
      emitDocumentUpdate('review');
    },
    [bumpReviewRevision, draft.contactPreferences, emitDocumentUpdate]
  );

  const sendIntakeMessage = useCallback(
    async (
      text: string,
      language: LanguageCode,
      onLocalAccepted?: () => void
    ): Promise<boolean> => {
      const trimmed = text.trim();
      if (!trimmed || inFlightDispatchRef.current) return false;

      const correlationId = createCorrelationId();
      const msgId = `msg-cit-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
      const uncommittedIds = getUncommittedComposerAttachments(attachments).map(
        (item) => item.localAttachmentId
      );
      const isOnlineIntake = capabilities.intake.available;

      const citizenMessage: IntakeMessage = {
        id: msgId,
        sender: 'citizen',
        text: trimmed,
        timestamp: nowTimeLabel(language),
        language,
        provenance: 'citizen_provided',
        sourceKind: 'text_entry',
        operationStatus: isOnlineIntake ? 'sending' : 'local',
        correlationId,
        linkedAttachmentIds: uncommittedIds.length > 0 ? uncommittedIds : undefined,
      };

      const shouldAutoInitializeDescription = draft.description.value.trim() === '';
      const nowIso = new Date().toISOString();

      setMessages((prev) => [...prev, citizenMessage]);
      if (uncommittedIds.length > 0) {
        const linkedSet = new Set(uncommittedIds);
        setAttachments((prev) =>
          prev.map((item) =>
            linkedSet.has(item.localAttachmentId)
              ? {
                  ...item,
                  linkedStatementId: msgId,
                  linkedStatementIds: item.linkedStatementIds.includes(msgId)
                    ? item.linkedStatementIds
                    : [...item.linkedStatementIds, msgId],
                }
              : item
          )
        );
      }
      if (shouldAutoInitializeDescription) {
        setIncorporatedMessageIds((prev) => (prev.includes(msgId) ? prev : [...prev, msgId]));
      }
      setDraft((prev) => ({
        ...prev,
        stage: prev.stage === 'draft' ? 'editing' : prev.stage,
        lastUpdatedAt: nowIso,
        description:
          prev.description.value.trim() === ''
            ? {
                value: trimmed,
                provenance: 'citizen_provided',
                updatedAt: nowIso,
              }
            : prev.description,
      }));
      setIntakeError(null);
      bumpReviewRevision();
      emitDocumentUpdate('statements', msgId, uncommittedIds[0]);

      // Statement is safely accepted into the local draft; composer may now clear cleanly.
      onLocalAccepted?.();

      // Track B boundary: do not run fake sending animations or network dispatches when disconnected.
      if (!isOnlineIntake) {
        return true;
      }

      const capturedGeneration = draftGenerationRef.current;
      activeIntakeAbortRef.current?.abort();
      const controller = new AbortController();
      activeIntakeAbortRef.current = controller;
      inFlightDispatchRef.current = true;
      setIsSendingMessage(true);

      const updateStatementStatus = (
        status: IntakeMessage['operationStatus'],
        errorSummary?: string
      ) => {
        if (draftGenerationRef.current !== capturedGeneration) return;
        setMessages((prev) =>
          prev.map((m) =>
            m.id === msgId ? { ...m, operationStatus: status, errorSummary } : m
          )
        );
      };

      try {
        const convId = await ensureServerSession(language, controller.signal);
        if (!convId) {
          updateStatementStatus('failed', 'Could not start grievance session.');
          return false;
        }
        setDraftSaveStatus('saving');
        const res = await portalApi.sendMessage(
          convId,
          { message_text: trimmed, idempotency_key: correlationId },
          controller.signal
        );

        if (draftGenerationRef.current !== capturedGeneration || controller.signal.aborted) {
          return false;
        }

        if (res.ok) {
          hydrateFromServerSession(res.data);
          void refreshSavedSessions();
          return true;
        }

        const nextStatus: IntakeMessage['operationStatus'] =
          res.error.kind === 'timeout' ||
          res.error.kind === 'uncertain' ||
          res.error.kind === 'network' ||
          res.error.kind === 'malformed_response'
            ? 'uncertain'
            : res.error.kind === 'cancelled'
            ? 'cancelled_locally'
            : res.error.kind === 'unavailable' || res.error.kind === 'unsupported'
            ? 'local'
            : 'failed';
        updateStatementStatus(nextStatus, res.error.message);
        setDraftSaveStatus('error');
        setIntakeError(res.error);
        return false;
      } catch (err: unknown) {
        if (draftGenerationRef.current !== capturedGeneration) return false;
        const normalized = normalizeServiceError(
          err,
          'Unable to reach the conversational intake service. Your statement remains in your local draft.'
        );
        const statusOnCatch: IntakeMessage['operationStatus'] =
          normalized.kind === 'cancelled'
            ? 'cancelled_locally'
            : normalized.kind === 'timeout' ||
              normalized.kind === 'uncertain' ||
              normalized.kind === 'network' ||
              normalized.kind === 'malformed_response'
            ? 'uncertain'
            : 'failed';
        updateStatementStatus(statusOnCatch, normalized.message);
        setIntakeError(normalized);
        return false;
      } finally {
        inFlightDispatchRef.current = false;
        if (activeIntakeAbortRef.current === controller) {
          activeIntakeAbortRef.current = null;
        }
        setIsSendingMessage(false);
      }
    },
    [
      attachments,
      bumpReviewRevision,
      capabilities.intake.available,
      draft.description.value,
      draft.localDraftId,
      emitDocumentUpdate,
      ensureServerSession,
      hydrateFromServerSession,
      refreshSavedSessions,
      services.intake,
    ]
  );

  const clearIntakeError = useCallback(() => {
    setIntakeError(null);
  }, []);

  const appendStatementToDescription = useCallback(
    (messageId: string) => {
      const target = messages.find((m) => m.id === messageId && m.sender === 'citizen');
      if (!target) return;

      const nowIso = new Date().toISOString();
      setDraft((prev) => {
        const existing = prev.description.value.trim();
        const combined = existing ? `${existing}\n\n${target.text}` : target.text;
        return {
          ...prev,
          stage: 'editing',
          lastUpdatedAt: nowIso,
          description: {
            value: combined,
            provenance: 'citizen_confirmed',
            updatedAt: nowIso,
          },
        };
      });
      setIncorporatedMessageIds((prev) =>
        prev.includes(messageId) ? prev : [...prev, messageId]
      );
      bumpReviewRevision();
      emitDocumentUpdate('narrative', messageId);
    },
    [bumpReviewRevision, emitDocumentUpdate, messages]
  );

  const markAllStatementsReviewed = useCallback(() => {
    if (unreviewedStatements.length === 0) return;
    setIncorporatedMessageIds((prev) => {
      const next = new Set(prev);
      citizenStatements.forEach((stmt) => next.add(stmt.id));
      return Array.from(next);
    });
    bumpReviewRevision();
    emitDocumentUpdate('review');
  }, [bumpReviewRevision, citizenStatements, emitDocumentUpdate, unreviewedStatements.length]);

  const applyReviewedVoiceTranscript = useCallback(
    (
      transcript: string,
      languageUsed: LanguageCode,
      mode: VoiceTranscriptApplyMode = 'auto_if_empty'
    ) => {
      const trimmed = transcript.trim();
      if (!trimmed) return;
      const nowIso = new Date().toISOString();
      const msgId = `voice-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;

      setMessages((prev) => [
        ...prev,
        {
          id: msgId,
          sender: 'citizen',
          text: trimmed,
          timestamp: nowTimeLabel(languageUsed),
          language: languageUsed,
          provenance: 'citizen_confirmed',
          sourceKind: 'voice_transcript',
          operationStatus: 'local',
        },
      ]);

      const shouldUpdateDescription =
        mode === 'append' ||
        (mode === 'auto_if_empty' && draft.description.value.trim() === '');

      if (shouldUpdateDescription) {
        setIncorporatedMessageIds((prev) => (prev.includes(msgId) ? prev : [...prev, msgId]));
      }

      setDraft((prev) => {
        const existing = prev.description.value.trim();
        let nextDescription = prev.description;
        if (existing === '' && mode !== 'statement_only') {
          nextDescription = {
            value: trimmed,
            provenance: 'citizen_confirmed',
            updatedAt: nowIso,
          };
        } else if (mode === 'append') {
          nextDescription = {
            value: existing ? `${existing}\n\n${trimmed}` : trimmed,
            provenance: 'citizen_confirmed',
            updatedAt: nowIso,
          };
        }

        return {
          ...prev,
          stage: 'editing',
          selectedMethod: 'voice',
          lastUpdatedAt: nowIso,
          description: nextDescription,
        };
      });
      bumpReviewRevision();
      emitDocumentUpdate('statements', msgId);
    },
    [bumpReviewRevision, draft.description.value, emitDocumentUpdate]
  );

  const buildLocalAttachment = useCallback(
    (file: File): LocalEvidenceAttachment => {
      const localAttachmentId = createLocalAttachmentId();
      const category = inferEvidenceCategory(file.type, file.name);
      const previewable =
        category === 'photo' ||
        category === 'video' ||
        category === 'audio';
      fileMapRef.current.set(localAttachmentId, file);
      const previewUrl = previewable ? createUrl(localAttachmentId, file) : undefined;

      return {
        localAttachmentId,
        fileName: file.name,
        category,
        mimeType: file.type || 'application/octet-stream',
        sizeBytes: file.size,
        sizeLabel: formatFileSize(file.size),
        fileLastModified: file.lastModified,
        selectedAt: new Date().toISOString(),
        localState: 'selected_locally',
        transferState: 'local_only',
        processingState: 'unavailable',
        citizenDescription: '',
        previewUrl,
        linkedStatementIds: [],
        associatedWithGrievance: false,
      };
    },
    [createUrl]
  );

  const addEvidenceFiles = useCallback(
    (files: FileList): string | null => {
      const errors: string[] = [];
      const created: LocalEvidenceAttachment[] = [];

      Array.from(files).forEach((file) => {
        const err = validateEvidenceFile(file);
        if (err) {
          errors.push(err);
        } else {
          created.push(buildLocalAttachment(file));
        }
      });

      if (created.length > 0) {
        setAttachments((prev) => [...created, ...prev]);
        setDraft((prev) => ({
          ...prev,
          lastUpdatedAt: new Date().toISOString(),
        }));
        bumpReviewRevision();
        emitDocumentUpdate('evidence', undefined, created[0].localAttachmentId);
        // Immediately persist uploaded evidence to CIPHER backend
        void (async () => {
          const convId = await ensureServerSession(draft.contactPreferences.preferredLanguage);
          if (!convId) return;
          for (const item of created) {
            const rawFile = fileMapRef.current.get(item.localAttachmentId);
            if (!rawFile) continue;
            setAttachments((prev) =>
              prev.map((a) =>
                a.localAttachmentId === item.localAttachmentId
                  ? { ...a, localState: 'uploading', transferState: 'uploading', processingState: 'queued' }
                  : a
              )
            );
            const up = await portalApi.uploadEvidence(convId, rawFile);
            if (up.ok) {
              hydrateFromServerSession(up.data);
              void refreshSavedSessions();
            } else {
              setAttachments((prev) =>
                prev.map((a) =>
                  a.localAttachmentId === item.localAttachmentId
                    ? {
                        ...a,
                        localState: 'upload_failed',
                        transferState: 'upload_failed',
                        errorMessage: up.error.message,
                      }
                    : a
                )
              );
            }
          }
        })();
      }

      return errors.length > 0 ? errors.join(' ') : null;
    },
    [
      buildLocalAttachment,
      bumpReviewRevision,
      draft.contactPreferences.preferredLanguage,
      emitDocumentUpdate,
      ensureServerSession,
      hydrateFromServerSession,
      refreshSavedSessions,
    ]
  );

  const replaceEvidenceFile = useCallback(
    (
      localAttachmentId: LocalAttachmentId,
      file: File,
      keepDescription = false
    ): string | null => {
      const err = validateEvidenceFile(file);
      if (err) return err;

      const target = attachments.find((item) => item.localAttachmentId === localAttachmentId);
      if (!target) return null;

      const nextAttachmentId = createLocalAttachmentId();
      const category = inferEvidenceCategory(file.type, file.name);
      const previewable =
        category === 'photo' ||
        category === 'video' ||
        category === 'audio';
      fileMapRef.current.set(nextAttachmentId, file);
      fileMapRef.current.delete(localAttachmentId);
      const previewUrl = previewable ? createUrl(nextAttachmentId, file) : undefined;
      revokeUrl(localAttachmentId);

      const replacedAt = new Date().toISOString();
      const replacementRecord: EvidenceReplacementRecord = {
        previousAttachmentId: target.localAttachmentId,
        previousFileName: target.fileName,
        previousSizeBytes: target.sizeBytes,
        previousSizeLabel: target.sizeLabel,
        replacedAt,
        successorAttachmentId: nextAttachmentId,
        previousSha256: target.sha256,
      };

      setAttachments((prev) =>
        prev.map((item) =>
          item.localAttachmentId === localAttachmentId
            ? {
                ...item,
                localAttachmentId: nextAttachmentId,
                fileName: file.name,
                category,
                mimeType: file.type || 'application/octet-stream',
                sizeBytes: file.size,
                sizeLabel: formatFileSize(file.size),
                fileLastModified: file.lastModified,
                selectedAt: replacedAt,
                localState: 'selected_locally',
                transferState: 'local_only',
                processingState: 'unavailable',
                citizenDescription: keepDescription ? item.citizenDescription : '',
                previewUrl,
                sha256: undefined,
                replacementHistory: [
                  replacementRecord,
                  ...(item.replacementHistory || []),
                ],
                supersededAttachmentNames: [
                  ...(item.supersededAttachmentNames || []),
                  item.fileName,
                ],
                errorMessage: undefined,
                serverEvidenceId: undefined,
              }
            : item
        )
      );

      if (target.linkedStatementIds.length > 0 || target.linkedStatementId) {
        const linkedSet = new Set(target.linkedStatementIds);
        if (target.linkedStatementId) linkedSet.add(target.linkedStatementId);
        setMessages((prev) =>
          prev.map((m) =>
            linkedSet.has(m.id) || m.linkedAttachmentIds?.includes(localAttachmentId)
              ? {
                  ...m,
                  linkedAttachmentIds: m.linkedAttachmentIds?.map((id) =>
                    id === localAttachmentId ? nextAttachmentId : id
                  ),
                }
              : m
          )
        );
      }

      setDraft((prev) => ({ ...prev, lastUpdatedAt: replacedAt }));
      bumpReviewRevision();
      emitDocumentUpdate('evidence', target.linkedStatementIds[0], nextAttachmentId);
      return null;
    },
    [attachments, bumpReviewRevision, createUrl, emitDocumentUpdate, revokeUrl]
  );

  const removeEvidenceFile = useCallback(
    (localAttachmentId: LocalAttachmentId) => {
      const target = attachments.find((item) => item.localAttachmentId === localAttachmentId);
      if (!target) return;

      fileMapRef.current.delete(localAttachmentId);
      revokeUrl(localAttachmentId);
      setAttachments((prev) =>
        prev.filter((item) => item.localAttachmentId !== localAttachmentId)
      );

      if (target.linkedStatementIds.length > 0 || target.linkedStatementId) {
        const linkedSet = new Set(target.linkedStatementIds);
        if (target.linkedStatementId) linkedSet.add(target.linkedStatementId);
        setMessages((prev) =>
          prev.map((m) => {
            if (!linkedSet.has(m.id) && !m.linkedAttachmentIds?.includes(localAttachmentId)) {
              return m;
            }
            const nextLinked = (m.linkedAttachmentIds || []).filter(
              (id) => id !== localAttachmentId
            );
            const prevRemoved = m.removedAttachmentNames || [];
            return {
              ...m,
              linkedAttachmentIds: nextLinked.length > 0 ? nextLinked : undefined,
              removedAttachmentNames: [...prevRemoved, target.fileName],
            };
          })
        );
      }

      setDraft((prev) => ({ ...prev, lastUpdatedAt: new Date().toISOString() }));
      bumpReviewRevision();
      emitDocumentUpdate('evidence');
    },
    [attachments, bumpReviewRevision, emitDocumentUpdate, revokeUrl]
  );

  const updateAttachmentDescription = useCallback(
    (localAttachmentId: LocalAttachmentId, citizenDescription: string) => {
      const target = attachments.find((item) => item.localAttachmentId === localAttachmentId);
      const normalized = citizenDescription.trim();
      if (!target || target.citizenDescription.trim() === normalized) return;
      setAttachments((prev) =>
        prev.map((item) =>
          item.localAttachmentId === localAttachmentId
            ? { ...item, citizenDescription: normalized }
            : item
        )
      );
      setDraft((prev) => ({ ...prev, lastUpdatedAt: new Date().toISOString() }));
      bumpReviewRevision();
      emitDocumentUpdate('evidence', target.linkedStatementIds[0], localAttachmentId);
    },
    [attachments, bumpReviewRevision, emitDocumentUpdate]
  );

  const toggleAttachmentStatementLink = useCallback(
    (localAttachmentId: LocalAttachmentId, statementId: string) => {
      const target = attachments.find((item) => item.localAttachmentId === localAttachmentId);
      if (!target) return;
      const exists = target.linkedStatementIds.includes(statementId);
      const nextIds = exists
        ? target.linkedStatementIds.filter((id) => id !== statementId)
        : [...target.linkedStatementIds, statementId];

      setAttachments((prev) =>
        prev.map((item) =>
          item.localAttachmentId === localAttachmentId
            ? {
                ...item,
                linkedStatementIds: nextIds,
                linkedStatementId: nextIds[0],
              }
            : item
        )
      );

      setMessages((prev) =>
        prev.map((m) => {
          if (m.id !== statementId) return m;
          const current = m.linkedAttachmentIds || [];
          const nextLinked = exists
            ? current.filter((id) => id !== localAttachmentId)
            : current.includes(localAttachmentId)
            ? current
            : [...current, localAttachmentId];
          return {
            ...m,
            linkedAttachmentIds: nextLinked.length > 0 ? nextLinked : undefined,
          };
        })
      );

      setDraft((prev) => ({ ...prev, lastUpdatedAt: new Date().toISOString() }));
      bumpReviewRevision();
      emitDocumentUpdate('evidence', exists ? undefined : statementId, localAttachmentId);
    },
    [attachments, bumpReviewRevision, emitDocumentUpdate]
  );

  const setAttachmentGrievanceAssociation = useCallback(
    (localAttachmentId: LocalAttachmentId, associated: boolean) => {
      const target = attachments.find((item) => item.localAttachmentId === localAttachmentId);
      if (!target || target.associatedWithGrievance === associated) return;
      setAttachments((prev) =>
        prev.map((item) =>
          item.localAttachmentId === localAttachmentId
            ? { ...item, associatedWithGrievance: associated }
            : item
        )
      );
      setDraft((prev) => ({ ...prev, lastUpdatedAt: new Date().toISOString() }));
      bumpReviewRevision();
      emitDocumentUpdate('evidence', undefined, localAttachmentId);
    },
    [attachments, bumpReviewRevision, emitDocumentUpdate]
  );

  const readAttachmentTextPreview = useCallback(
    async (
      localAttachmentId: LocalAttachmentId
    ): Promise<{ text: string; truncated: boolean } | null> => {
      const file = fileMapRef.current.get(localAttachmentId);
      if (!file) return null;
      const capturedGen = draftGenerationRef.current;
      const PREVIEW_BYTE_LIMIT = 32 * 1024;
      const truncated = file.size > PREVIEW_BYTE_LIMIT;
      try {
        const text = await file.slice(0, PREVIEW_BYTE_LIMIT).text();
        if (
          draftGenerationRef.current !== capturedGen ||
          fileMapRef.current.get(localAttachmentId) !== file
        ) {
          return null;
        }
        return { text, truncated };
      } catch {
        return null;
      }
    },
    []
  );

  const computeAttachmentSha256 = useCallback(
    async (
      localAttachmentId: LocalAttachmentId
    ): Promise<
      { ok: true; hash: string } | { ok: false; reason: 'unsupported' | 'too_large' | 'unavailable' }
    > => {
      if (typeof crypto === 'undefined' || !crypto.subtle?.digest) {
        return { ok: false, reason: 'unsupported' };
      }
      const file = fileMapRef.current.get(localAttachmentId);
      if (!file) {
        return { ok: false, reason: 'unavailable' };
      }
      const MAX_HASH_BYTES = 25 * 1024 * 1024;
      if (file.size > MAX_HASH_BYTES) {
        return { ok: false, reason: 'too_large' };
      }
      const capturedGen = draftGenerationRef.current;
      try {
        const buf = await file.arrayBuffer();
        if (
          draftGenerationRef.current !== capturedGen ||
          fileMapRef.current.get(localAttachmentId) !== file
        ) {
          return { ok: false, reason: 'unavailable' };
        }
        const digest = await crypto.subtle.digest('SHA-256', buf);
        if (
          draftGenerationRef.current !== capturedGen ||
          fileMapRef.current.get(localAttachmentId) !== file
        ) {
          return { ok: false, reason: 'unavailable' };
        }
        if (!attachmentsRef.current.some((a) => a.localAttachmentId === localAttachmentId)) {
          return { ok: false, reason: 'unavailable' };
        }
        const hex = Array.from(new Uint8Array(digest))
          .map((b) => b.toString(16).padStart(2, '0'))
          .join('');
        // Checksum calculation does NOT invalidate review revision.
        setAttachments((prev) =>
          prev.map((item) =>
            item.localAttachmentId === localAttachmentId ? { ...item, sha256: hex } : item
          )
        );
        return { ok: true, hash: hex };
      } catch {
        return { ok: false, reason: 'unavailable' };
      }
    },
    []
  );

  const submitConfirmedDraft = useCallback(async () => {
    if (
      registrationInFlightRef.current ||
      registrationState.status === 'submitting' ||
      registrationState.status === 'reconciling'
    ) {
      return;
    }

    const eligibility = evaluateRegistrationEligibility({
      draft,
      reviewRevision,
      isReviewConfirmed,
      confirmedSnapshot,
      registrationAvailable: capabilities.registration.available,
      isTransactionBusy: registrationInFlightRef.current,
      hasUnresolvedUncertainAttempt: registrationState.status === 'uncertain',
      citizenStatementsCount: citizenStatements.length,
      attachmentsCount: attachments.length,
    });

    if (!eligibility.eligible) {
      if (
        eligibility.reasons.includes('registration_unavailable') &&
        isReviewConfirmed &&
        confirmedSnapshot
      ) {
        setRegistrationState({
          status: 'unavailable',
          reason: capabilities.registration.reason,
        });
      }
      return;
    }

    if (!confirmedSnapshot) return;

    const existingAttempt =
      pendingAttemptRef.current &&
      pendingAttemptRef.current.snapshotId === confirmedSnapshot.snapshotId
        ? pendingAttemptRef.current
        : null;

    const correlationId = existingAttempt?.correlationId ?? createCorrelationId();
    const attemptId: RegistrationAttemptId =
      existingAttempt?.attemptId ??
      `REG-ATTEMPT-${Date.now().toString(36).toUpperCase()}`;

    pendingAttemptRef.current = {
      snapshotId: confirmedSnapshot.snapshotId,
      attemptId,
      correlationId,
    };

    const capturedGeneration = draftGenerationRef.current;
    activeRegistrationAbortRef.current?.abort();
    const controller = new AbortController();
    activeRegistrationAbortRef.current = controller;
    registrationInFlightRef.current = true;

    setRegistrationState({
      status: 'submitting',
      attemptId,
      correlationId,
      snapshotId: confirmedSnapshot.snapshotId,
    });
    setDraft((prev) => ({ ...prev, stage: 'submitting' }));

    try {
      const res = await services.registration.confirmSubmission(
        draft,
        attachments,
        correlationId,
        controller.signal
      );

      if (draftGenerationRef.current !== capturedGeneration) return;

      if (res.ok) {
        const validated = validateRegistrationReceiptPayload(res.data);
        if (validated.ok) {
          setRegistrationState({
            status: 'confirmed',
            attemptId,
            sealConsumed: false,
            receipt: validated.receipt,
          });
          return;
        }
        setDraft((prev) => ({ ...prev, stage: 'submission_outcome_unknown' }));
        setRegistrationState({
          status: 'uncertain',
          attemptId,
          correlationId,
          snapshotId: confirmedSnapshot.snapshotId,
          message: validated.error.message,
        });
        return;
      }

      if (
        res.error.kind === 'timeout' ||
        res.error.kind === 'network' ||
        res.error.kind === 'malformed_response' ||
        res.error.kind === 'uncertain' ||
        res.error.kind === 'cancelled'
      ) {
        setDraft((prev) => ({ ...prev, stage: 'submission_outcome_unknown' }));
        setRegistrationState({
          status: 'uncertain',
          attemptId,
          correlationId,
          snapshotId: confirmedSnapshot.snapshotId,
          message:
            'Registration status could not be confirmed. Submitting again before verification could create a duplicate grievance.',
        });
        return;
      }

      setDraft((prev) => ({ ...prev, stage: 'submission_failed' }));
      if (res.error.kind === 'unavailable' || res.error.kind === 'unsupported') {
        setRegistrationState({ status: 'unavailable', reason: res.error.message });
      } else {
        setRegistrationState({ status: 'error', attemptId, error: res.error });
      }
    } catch (err: unknown) {
      if (draftGenerationRef.current !== capturedGeneration) return;
      const normalized = normalizeServiceError(
        err,
        'Registration status could not be confirmed due to a transport interruption.'
      );
      if (
        normalized.kind === 'timeout' ||
        normalized.kind === 'network' ||
        normalized.kind === 'malformed_response' ||
        normalized.kind === 'uncertain' ||
        normalized.kind === 'cancelled'
      ) {
        setDraft((prev) => ({ ...prev, stage: 'submission_outcome_unknown' }));
        setRegistrationState({
          status: 'uncertain',
          attemptId,
          correlationId,
          snapshotId: confirmedSnapshot.snapshotId,
          message: normalized.message,
        });
        return;
      }
      setDraft((prev) => ({ ...prev, stage: 'submission_failed' }));
      setRegistrationState({ status: 'error', attemptId, error: normalized });
    } finally {
      registrationInFlightRef.current = false;
      if (activeRegistrationAbortRef.current === controller) {
        activeRegistrationAbortRef.current = null;
      }
    }
  }, [
    attachments,
    capabilities.registration.available,
    capabilities.registration.reason,
    citizenStatements.length,
    confirmedSnapshot,
    draft,
    isReviewConfirmed,
    registrationState.status,
    reviewRevision,
    services.registration,
  ]);

  const reconcileRegistrationAttempt = useCallback(async () => {
    if (
      registrationInFlightRef.current ||
      registrationState.status !== 'uncertain' ||
      !services.registration.reconcileSubmission
    ) {
      return;
    }

    const attemptId =
      registrationState.attemptId ??
      (`REG-ATTEMPT-${Date.now().toString(36).toUpperCase()}` as RegistrationAttemptId);
    const { correlationId, snapshotId } = registrationState;
    const capturedGeneration = draftGenerationRef.current;

    activeRegistrationAbortRef.current?.abort();
    const controller = new AbortController();
    activeRegistrationAbortRef.current = controller;
    registrationInFlightRef.current = true;

    setRegistrationState({
      status: 'reconciling',
      attemptId,
      correlationId,
      snapshotId,
    });

    try {
      const res = await services.registration.reconcileSubmission(
        correlationId,
        controller.signal
      );
      if (draftGenerationRef.current !== capturedGeneration) return;

      if (res.ok) {
        if (res.data === null) {
          setRegistrationState({
            status: 'uncertain',
            attemptId,
            correlationId,
            snapshotId,
            message:
              'Reconciliation did not yet confirm a final outcome. Please check again later.',
          });
          return;
        }
        const validated = validateRegistrationReceiptPayload(res.data);
        if (validated.ok) {
          setRegistrationState({
            status: 'confirmed',
            attemptId,
            sealConsumed: false,
            receipt: validated.receipt,
          });
          return;
        }
      }

      if (!res.ok && (res.error.kind === 'unavailable' || res.error.kind === 'unsupported')) {
        setRegistrationState({
          status: 'uncertain',
          attemptId,
          correlationId,
          snapshotId,
          message: res.error.message,
        });
        return;
      }

      setRegistrationState({
        status: 'uncertain',
        attemptId,
        correlationId,
        snapshotId,
        message: 'Reconciliation could not establish registration completion.',
      });
    } finally {
      registrationInFlightRef.current = false;
      if (activeRegistrationAbortRef.current === controller) {
        activeRegistrationAbortRef.current = null;
      }
    }
  }, [registrationState, services.registration]);

  const markSealAnimationConsumed = useCallback(
    (attemptId?: RegistrationAttemptId) => {
      setRegistrationState((prev) => {
        if (prev.status !== 'confirmed') return prev;
        if (attemptId && prev.attemptId !== attemptId) return prev;
        if (prev.sealConsumed) return prev;
        return { ...prev, sealConsumed: true };
      });
    },
    []
  );

  const resetRegistrationState = useCallback(() => {
    pendingAttemptRef.current = null;
    setRegistrationState({ status: 'idle' });
  }, []);

  const discardDraft = useCallback(
    (language: LanguageCode) => {
      draftGenerationRef.current += 1;
      activeIntakeAbortRef.current?.abort();
      activeIntakeAbortRef.current = null;
      activeRegistrationAbortRef.current?.abort();
      activeRegistrationAbortRef.current = null;
      inFlightDispatchRef.current = false;
      registrationInFlightRef.current = false;
      pendingAttemptRef.current = null;
      reviewRevisionRef.current = 0;
      confirmedRevisionRef.current = null;
      activeRecorderCleanupRef.current?.();
      fileMapRef.current.clear();
      revokeAll();
      setDraft(createEmptyDraft(language));
      setMessages([]);
      setIncorporatedMessageIds([]);
      setAttachments([]);
      setHasUnsavedVoiceRecording(false);
      setHasUnsentComposerText(false);
      setHasUnsavedNarrativeEdit(false);
      setLastDocumentUpdate(null);
      setReviewRevision(0);
      setConfirmedReviewRevision(null);
      setConfirmedSnapshot(null);
      setWasConfirmationInvalidated(false);
      setIntakeError(null);
      setIsSendingMessage(false);
      setRegistrationState({ status: 'idle' });
      setServerSession(null);
      setActiveServerConversationId(null);
      setDraftSaveStatus('idle');
    },
    [revokeAll]
  );

  const startNewDraft = useCallback(
    (language: LanguageCode) => {
      discardDraft(language);
    },
    [discardDraft]
  );

  // Prevent stale in-memory conversations/drafts from leaking across logout or account switch.
  useEffect(() => {
    const prevId = prevAuthUserIdRef.current;
    if (prevId !== null && prevId !== authUserId) {
      discardDraft(initialLanguage);
      setSavedSessions([]);
    }
    prevAuthUserIdRef.current = authUserId;
  }, [authUserId, discardDraft, initialLanguage]);

  return (
    <CitizenDraftContext.Provider
      value={{
        draft,
        messages,
        citizenStatements,
        unreviewedStatements,
        incorporatedMessageIds,
        attachments,
        intakeError,
        isSendingMessage,
        registrationState,
        isDraftDirty,
        hasUnsentComposerText,
        setHasUnsentComposerText,
        hasUnsavedNarrativeEdit,
        setHasUnsavedNarrativeEdit,
        lastDocumentUpdate,
        reviewRevision,
        isReviewConfirmed,
        wasConfirmationInvalidated,
        setReviewConfirmed,
        setSelectedMethod,
        updateDraftField,
        updateContactPreferences,
        sendIntakeMessage,
        clearIntakeError,
        appendStatementToDescription,
        markAllStatementsReviewed,
        applyReviewedVoiceTranscript,
        setHasUnsavedVoiceRecording,
        registerRecorderCleanup,
        addEvidenceFiles,
        replaceEvidenceFile,
        removeEvidenceFile,
        updateAttachmentDescription,
        toggleAttachmentStatementLink,
        setAttachmentGrievanceAssociation,
        readAttachmentTextPreview,
        computeAttachmentSha256,
        confirmedSnapshot,
        submitConfirmedDraft,
        reconcileRegistrationAttempt,
        markSealAnimationConsumed,
        resetRegistrationState,
        discardDraft,
        processingMode,
        intakeMethod,
        onlineConsentGiven,
        serverSession,
        savedSessions,
        capabilitiesDetail,
        draftSaveStatus,
        setProcessingModeChoice,
        setIntakeMethodChoice,
        syncSessionLanguage,
        refreshSavedSessions,
        resumeSavedSession,
        deleteSavedSession,
        deletingConversationId,
        pauseCurrentSession,
        startNewDraft,
        transcribeVoiceBlob,
      }}
    >
      {children}
    </CitizenDraftContext.Provider>
  );
};

export function useCitizenDraft(): CitizenDraftContextValue {
  const ctx = useContext(CitizenDraftContext);
  if (!ctx) {
    throw new Error('useCitizenDraft must be used inside CitizenDraftProvider.');
  }
  return ctx;
}
