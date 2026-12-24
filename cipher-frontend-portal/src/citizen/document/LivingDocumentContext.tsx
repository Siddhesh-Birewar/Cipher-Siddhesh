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
import { useContextualSurface } from '../contextual/ContextualSurfaceContext';
import { LivingDocumentSectionId, LocalAttachmentId } from '../domain/types';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { useCitizenDraft } from '../state/CitizenDraftContext';
import { useCitizenServices } from '../state/CitizenServicesContext';
import { deriveLivingDocumentProjection } from './documentSelectors';
import { LivingDocumentProjection } from './documentTypes';

const DOCK_MIN_WORKSPACE_WIDTH_PX = 1060;

export interface BrassThreadTrigger {
  id: number;
  section: LivingDocumentSectionId;
  sourceStatementId?: string;
  attachmentId?: LocalAttachmentId;
}

interface LivingDocumentContextValue {
  projection: LivingDocumentProjection;
  isOpen: boolean;
  canDockSplit: boolean;
  hasUnseenUpdate: boolean;
  activeSectionHighlight: LivingDocumentSectionId | null;
  brassThreadTrigger: BrassThreadTrigger | null;
  highlightedStatementId: string | null;
  announcement: string;
  isEditingNarrative: boolean;
  narrativeEditBuffer: string;
  narrativeConflictDetected: boolean;
  openDocument: (triggerEl?: HTMLElement | null) => void;
  closeDocument: () => void;
  toggleDocument: (triggerEl?: HTMLElement | null) => void;
  registerWorkspaceElement: (el: HTMLElement | null) => void;
  navigateToStatement: (statementId: string) => void;
  startNarrativeEdit: () => void;
  updateNarrativeEditBuffer: (nextText: string) => void;
  saveNarrativeEdit: () => void;
  cancelNarrativeEdit: () => void;
  resolveNarrativeConflictKeepMine: () => void;
  resolveNarrativeConflictLoadLatest: () => void;
}

const LivingDocumentContext = createContext<LivingDocumentContextValue | null>(null);

export const LivingDocumentProvider: React.FC<{
  language: LanguageCode;
  children: React.ReactNode;
}> = ({ language, children }) => {
  const { capabilities } = useCitizenServices();
  const {
    draft,
    citizenStatements,
    unreviewedStatements,
    incorporatedMessageIds,
    attachments,
    reviewRevision,
    isReviewConfirmed,
    wasConfirmationInvalidated,
    lastDocumentUpdate,
    updateDraftField,
    setHasUnsavedNarrativeEdit,
  } = useCitizenDraft();
  const { closeSurface } = useContextualSurface();

  const projection = useMemo(
    () =>
      deriveLivingDocumentProjection({
        draft,
        citizenStatements,
        unreviewedStatements,
        incorporatedMessageIds,
        attachments,
        reviewRevision,
        isReviewConfirmed,
        wasConfirmationInvalidated,
        registrationAvailable: capabilities.registration.available,
      }),
    [
      attachments,
      capabilities.registration.available,
      citizenStatements,
      draft,
      incorporatedMessageIds,
      isReviewConfirmed,
      reviewRevision,
      unreviewedStatements,
      wasConfirmationInvalidated,
    ]
  );

  const [isOpen, setIsOpen] = useState(false);
  const [workspaceEl, setWorkspaceEl] = useState<HTMLElement | null>(null);
  const [canDockSplit, setCanDockSplit] = useState(false);
  const [hasUnseenUpdate, setHasUnseenUpdate] = useState(false);
  const [activeSectionHighlight, setActiveSectionHighlight] =
    useState<LivingDocumentSectionId | null>(null);
  const [brassThreadTrigger, setBrassThreadTrigger] = useState<BrassThreadTrigger | null>(null);
  const [highlightedStatementId, setHighlightedStatementId] = useState<string | null>(null);
  const [announcement, setAnnouncement] = useState('');

  const [isEditingNarrative, setIsEditingNarrative] = useState(false);
  const [narrativeEditBuffer, setNarrativeEditBuffer] = useState('');
  const [narrativeEditBaseline, setNarrativeEditBaseline] = useState('');
  const [narrativeConflictDetected, setNarrativeConflictDetected] = useState(false);

  const triggerElRef = useRef<HTMLElement | null>(null);
  const prevDraftIdRef = useRef(draft.localDraftId);
  const prevHasContentRef = useRef(projection.hasContent);
  const lastProcessedEventIdRef = useRef<number>(0);

  const registerWorkspaceElement = useCallback((el: HTMLElement | null) => {
    setWorkspaceEl(el);
  }, []);

  useEffect(() => {
    if (!workspaceEl) {
      setCanDockSplit(false);
      return;
    }

    const updateWidth = (width: number) => {
      setCanDockSplit(width >= DOCK_MIN_WORKSPACE_WIDTH_PX);
    };

    updateWidth(workspaceEl.getBoundingClientRect().width);

    if (typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver((entries) => {
      for (const entry of entries) {
        updateWidth(entry.contentRect.width);
      }
    });
    observer.observe(workspaceEl);
    return () => observer.disconnect();
  }, [workspaceEl]);

  // Reset document presentation state cleanly when a new report starts or draft discards.
  useEffect(() => {
    if (prevDraftIdRef.current !== draft.localDraftId) {
      prevDraftIdRef.current = draft.localDraftId;
      prevHasContentRef.current = false;
      lastProcessedEventIdRef.current = lastDocumentUpdate?.id ?? 0;
      setIsOpen(false);
      setHasUnseenUpdate(false);
      setActiveSectionHighlight(null);
      setBrassThreadTrigger(null);
      setHighlightedStatementId(null);
      setAnnouncement('');
      setIsEditingNarrative(false);
      setNarrativeEditBuffer('');
      setNarrativeEditBaseline('');
      setNarrativeConflictDetected(false);
      setHasUnsavedNarrativeEdit(false);
    }
  }, [draft.localDraftId, lastDocumentUpdate?.id, setHasUnsavedNarrativeEdit]);

  // Detect external narrative edits while the temporary document narrative editor is open.
  useEffect(() => {
    if (!isEditingNarrative) return;
    if (draft.description.value !== narrativeEditBaseline) {
      setNarrativeConflictDetected(true);
    }
  }, [draft.description.value, isEditingNarrative, narrativeEditBaseline]);

  // Sync dirty flag for uncommitted narrative buffer.
  useEffect(() => {
    setHasUnsavedNarrativeEdit(
      isEditingNarrative && narrativeEditBuffer.trim() !== narrativeEditBaseline.trim()
    );
  }, [isEditingNarrative, narrativeEditBaseline, narrativeEditBuffer, setHasUnsavedNarrativeEdit]);

  // React to genuine draft update events strictly once per event ID.
  useEffect(() => {
    const docCopy = CITIZEN_COPY[language].document;

    if (!prevHasContentRef.current && projection.hasContent) {
      prevHasContentRef.current = true;
      setAnnouncement(docCopy.announceAvailable);
    }

    if (
      !lastDocumentUpdate ||
      lastDocumentUpdate.draftId !== draft.localDraftId ||
      lastDocumentUpdate.id <= lastProcessedEventIdRef.current
    ) {
      return;
    }

    lastProcessedEventIdRef.current = lastDocumentUpdate.id;

    switch (lastDocumentUpdate.section) {
      case 'statements':
        setAnnouncement(docCopy.announceStatementAdded);
        break;
      case 'narrative':
        setAnnouncement(docCopy.announceNarrativeUpdated);
        break;
      case 'evidence':
        setAnnouncement(docCopy.announceEvidenceUpdated);
        break;
      case 'review':
        setAnnouncement(docCopy.announceReviewUpdated);
        break;
    }

    if (!isOpen) {
      setHasUnseenUpdate(true);
      return;
    }

    setActiveSectionHighlight(lastDocumentUpdate.section);
    setBrassThreadTrigger({
      id: lastDocumentUpdate.id,
      section: lastDocumentUpdate.section,
      sourceStatementId: lastDocumentUpdate.sourceStatementId,
      attachmentId: lastDocumentUpdate.attachmentId,
    });

    const settleTimer = window.setTimeout(() => {
      setActiveSectionHighlight(null);
      setBrassThreadTrigger((prev) => (prev?.id === lastDocumentUpdate.id ? null : prev));
    }, 800);

    return () => window.clearTimeout(settleTimer);
  }, [draft.localDraftId, isOpen, language, lastDocumentUpdate, projection.hasContent]);

  const openDocument = useCallback((triggerEl?: HTMLElement | null) => {
    if (triggerEl) {
      triggerElRef.current = triggerEl;
    }
    closeSurface();
    setIsOpen(true);
    setHasUnseenUpdate(false);
  }, [closeSurface]);

  const closeDocument = useCallback(() => {
    setIsOpen(false);
    setActiveSectionHighlight(null);
    setBrassThreadTrigger(null);
    const prevTrigger = triggerElRef.current;
    triggerElRef.current = null;
    if (prevTrigger && document.contains(prevTrigger)) {
      window.requestAnimationFrame(() => prevTrigger.focus());
    }
  }, []);

  const toggleDocument = useCallback(
    (triggerEl?: HTMLElement | null) => {
      if (isOpen) {
        closeDocument();
      } else {
        openDocument(triggerEl);
      }
    },
    [closeDocument, isOpen, openDocument]
  );

  const navigateToStatement = useCallback(
    (statementId: string) => {
      if (!canDockSplit) {
        closeDocument();
      }
      window.requestAnimationFrame(() => {
        const el = document.querySelector<HTMLElement>(
          `[data-citizen-statement-id="${statementId}"]`
        );
        if (el) {
          const prefersReduced =
            typeof window !== 'undefined' &&
            window.matchMedia('(prefers-reduced-motion: reduce)').matches;
          el.scrollIntoView({
            behavior: prefersReduced ? 'auto' : 'smooth',
            block: 'center',
          });
          setHighlightedStatementId(statementId);
          window.setTimeout(() => {
            setHighlightedStatementId((prev) => (prev === statementId ? null : prev));
          }, 1800);
        }
      });
    },
    [canDockSplit, closeDocument]
  );

  const startNarrativeEdit = useCallback(() => {
    const current = draft.description.value;
    setNarrativeEditBaseline(current);
    setNarrativeEditBuffer(current);
    setNarrativeConflictDetected(false);
    setIsEditingNarrative(true);
  }, [draft.description.value]);

  const updateNarrativeEditBuffer = useCallback((nextText: string) => {
    setNarrativeEditBuffer(nextText);
  }, []);

  const saveNarrativeEdit = useCallback(() => {
    const cleaned = narrativeEditBuffer.trim();
    if (cleaned !== draft.description.value.trim()) {
      updateDraftField(
        'description',
        cleaned,
        cleaned ? 'citizen_confirmed' : 'unknown'
      );
    }
    setIsEditingNarrative(false);
    setNarrativeConflictDetected(false);
    setNarrativeEditBaseline(cleaned);
    setHasUnsavedNarrativeEdit(false);
  }, [
    draft.description.value,
    narrativeEditBuffer,
    setHasUnsavedNarrativeEdit,
    updateDraftField,
  ]);

  const cancelNarrativeEdit = useCallback(() => {
    setIsEditingNarrative(false);
    setNarrativeConflictDetected(false);
    setNarrativeEditBuffer('');
    setNarrativeEditBaseline('');
    setHasUnsavedNarrativeEdit(false);
  }, [setHasUnsavedNarrativeEdit]);

  const resolveNarrativeConflictKeepMine = useCallback(() => {
    setNarrativeEditBaseline(draft.description.value);
    setNarrativeConflictDetected(false);
  }, [draft.description.value]);

  const resolveNarrativeConflictLoadLatest = useCallback(() => {
    const latest = draft.description.value;
    setNarrativeEditBaseline(latest);
    setNarrativeEditBuffer(latest);
    setNarrativeConflictDetected(false);
  }, [draft.description.value]);

  return (
    <LivingDocumentContext.Provider
      value={{
        projection,
        isOpen,
        canDockSplit,
        hasUnseenUpdate,
        activeSectionHighlight,
        brassThreadTrigger,
        highlightedStatementId,
        announcement,
        isEditingNarrative,
        narrativeEditBuffer,
        narrativeConflictDetected,
        openDocument,
        closeDocument,
        toggleDocument,
        registerWorkspaceElement,
        navigateToStatement,
        startNarrativeEdit,
        updateNarrativeEditBuffer,
        saveNarrativeEdit,
        cancelNarrativeEdit,
        resolveNarrativeConflictKeepMine,
        resolveNarrativeConflictLoadLatest,
      }}
    >
      {children}
    </LivingDocumentContext.Provider>
  );
};

export function useLivingDocument(): LivingDocumentContextValue {
  const ctx = useContext(LivingDocumentContext);
  if (!ctx) {
    throw new Error('useLivingDocument must be used inside LivingDocumentProvider.');
  }
  return ctx;
}
