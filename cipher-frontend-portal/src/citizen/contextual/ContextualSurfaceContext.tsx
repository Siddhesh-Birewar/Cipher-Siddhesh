import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from 'react';
import { LocalAttachmentId } from '../domain/types';

export type ContextualSurfaceId = 'attachment-menu' | 'voice' | 'evidence' | 'review' | null;
export type EvidenceAcceptHint = 'all' | 'images';

interface OpenSurfaceOptions {
  evidenceAcceptHint?: EvidenceAcceptHint;
  selectedAttachmentId?: LocalAttachmentId;
  returnSurface?: Exclude<ContextualSurfaceId, null>;
}

interface ContextualSurfaceContextValue {
  activeSurface: ContextualSurfaceId;
  evidenceAcceptHint: EvidenceAcceptHint;
  selectedAttachmentId: LocalAttachmentId | null;
  selectAttachment: (id: LocalAttachmentId | null) => void;
  openSurface: (
    id: Exclude<ContextualSurfaceId, null>,
    triggerEl?: HTMLElement | null,
    options?: OpenSurfaceOptions
  ) => void;
  closeSurface: () => void;
  isMobileViewport: boolean;
}

const ContextualSurfaceContext = createContext<ContextualSurfaceContextValue | null>(null);

export const ContextualSurfaceProvider: React.FC<{ children: React.ReactNode }> = ({
  children,
}) => {
  const [activeSurface, setActiveSurface] = useState<ContextualSurfaceId>(null);
  const [evidenceAcceptHint, setEvidenceAcceptHint] = useState<EvidenceAcceptHint>('all');
  const [selectedAttachmentId, setSelectedAttachmentId] = useState<LocalAttachmentId | null>(null);
  const [isMobileViewport, setIsMobileViewport] = useState<boolean>(() => {
    if (typeof window === 'undefined') return false;
    return window.matchMedia('(max-width: 767px)').matches;
  });

  const triggerRef = useRef<HTMLElement | null>(null);
  const returnSurfaceRef = useRef<Exclude<ContextualSurfaceId, null> | null>(null);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    const mq = window.matchMedia('(max-width: 767px)');
    const sync = () => setIsMobileViewport(mq.matches);
    sync();
    mq.addEventListener('change', sync);
    return () => mq.removeEventListener('change', sync);
  }, []);

  const openSurface = useCallback(
    (
      id: Exclude<ContextualSurfaceId, null>,
      triggerEl?: HTMLElement | null,
      options?: OpenSurfaceOptions
    ) => {
      if (triggerEl) {
        triggerRef.current = triggerEl;
      }
      if (options?.evidenceAcceptHint) {
        setEvidenceAcceptHint(options.evidenceAcceptHint);
      } else if (id === 'evidence') {
        setEvidenceAcceptHint('all');
      }
      if (id === 'evidence') {
        setSelectedAttachmentId(options?.selectedAttachmentId ?? null);
      }
      if (options?.returnSurface && options.returnSurface !== id) {
        returnSurfaceRef.current = options.returnSurface;
      } else if (!options?.returnSurface) {
        returnSurfaceRef.current = null;
      }
      setActiveSurface(id);
    },
    []
  );

  const closeSurface = useCallback(() => {
    const returnTarget = returnSurfaceRef.current;
    returnSurfaceRef.current = null;
    setSelectedAttachmentId(null);
    if (returnTarget) {
      setActiveSurface(returnTarget);
      return;
    }
    setActiveSurface(null);
    const prevTrigger = triggerRef.current;
    triggerRef.current = null;
    if (prevTrigger && document.contains(prevTrigger)) {
      window.requestAnimationFrame(() => prevTrigger.focus());
    }
  }, []);

  return (
    <ContextualSurfaceContext.Provider
      value={{
        activeSurface,
        evidenceAcceptHint,
        selectedAttachmentId,
        selectAttachment: setSelectedAttachmentId,
        isMobileViewport,
        openSurface,
        closeSurface,
      }}
    >
      {children}
    </ContextualSurfaceContext.Provider>
  );
};

export function useContextualSurface(): ContextualSurfaceContextValue {
  const ctx = useContext(ContextualSurfaceContext);
  if (!ctx) {
    throw new Error('useContextualSurface must be used inside ContextualSurfaceProvider.');
  }
  return ctx;
}
