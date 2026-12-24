import React, { useCallback, useEffect, useRef, useState } from 'react';
import { motion } from 'motion/react';
import { LanguageCode } from '../../types/cipher';
import { useCitizenAuth } from '../auth/AuthContext';
import { ConfirmDialog } from '../components/ConfirmDialog';
import {
  CitizenArchitecturalBackground,
  CitizenBackgroundMode,
  CitizenWorkspaceLighting,
} from '../components/CitizenArchitecturalBackground';
import { CITIZEN_DURATIONS, CITIZEN_EASE_OUT, useCitizenReducedMotion } from '../components/motion/motionTokens';
import { ContextualSurfaceHost } from '../contextual/ContextualSurfaceHost';
import { FloatingSurface } from '../contextual/FloatingSurface';
import { useContextualSurface } from '../contextual/ContextualSurfaceContext';
import { BrassThreadOverlay } from '../document/BrassThreadOverlay';
import { LivingDocumentPanel } from '../document/LivingDocumentPanel';
import { useLivingDocument } from '../document/LivingDocumentContext';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { CitizenNavigationDrawer } from '../navigation/CitizenNavigationDrawer';
import { CitizenSidebar } from '../navigation/CitizenSidebar';
import { CitizenUtilityHeader, HeaderDraftStatus } from '../navigation/CitizenUtilityHeader';
import {
  getConversationDisplayTitle,
  isSessionEligibleForDeletion,
} from '../navigation/ConversationHistoryList';
import { useCitizenNotifications } from '../notifications/NotificationContext';
import { CitizenRouteId, CitizenStaticRouteId } from '../routes';
import { PortalSessionSummary } from '../services/live/portalApiClient';
import { useCitizenDraft } from '../state/CitizenDraftContext';
import { useCitizenServices } from '../state/CitizenServicesContext';

interface ConversationalShellProps {
  activeRoute: CitizenRouteId;
  caseReference?: string | null;
  language: LanguageCode;
  hasUnsentComposerText: boolean;
  onClearComposerText: () => void;
  onChangeLanguage: (lang: LanguageCode) => void;
  onNavigate: (route: CitizenStaticRouteId) => void;
  onViewGrievance?: (referenceId: string) => void;
  onReturnToLanding: () => void;
  children: React.ReactNode;
}

export const ConversationalShell: React.FC<ConversationalShellProps> = ({
  activeRoute,
  caseReference = null,
  language,
  hasUnsentComposerText,
  onClearComposerText,
  onChangeLanguage,
  onNavigate,
  onViewGrievance,
  onReturnToLanding,
  children,
}) => {
  const auth = useCitizenAuth();
  const { unreadCountState, newlyArrivedIds } = useCitizenNotifications();
  const { capabilities } = useCitizenServices();
  const {
    citizenStatements,
    isDraftDirty,
    savedSessions,
    serverSession,
    draftSaveStatus,
    isSendingMessage,
    registrationState,
    setHasUnsentComposerText,
    resumeSavedSession,
    deleteSavedSession,
    deletingConversationId,
    discardDraft,
  } = useCitizenDraft();
  const { activeSurface, openSurface, closeSurface } = useContextualSurface();
  const {
    isOpen: isDocumentOpen,
    canDockSplit,
    brassThreadTrigger,
    announcement: documentAnnouncement,
    closeDocument,
    registerWorkspaceElement,
  } = useLivingDocument();
  const reduce = useCitizenReducedMotion();

  useEffect(() => {
    setHasUnsentComposerText(hasUnsentComposerText);
    return () => setHasUnsentComposerText(false);
  }, [hasUnsentComposerText, setHasUnsentComposerText]);

  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [isWorkspaceScrolled, setIsWorkspaceScrolled] = useState(false);
  const [pendingAction, setPendingAction] = useState<'leave-portal' | 'new-report' | null>(null);
  const [pendingResumeSessionId, setPendingResumeSessionId] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<PortalSessionSummary | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [signingOut, setSigningOut] = useState(false);
  const [signOutDialogOpen, setSignOutDialogOpen] = useState(false);
  const [toastMessage, setToastMessage] = useState<string | null>(null);
  const [liveStatusAnnouncement, setLiveStatusAnnouncement] = useState('');
  const prevAuthUserIdRef = useRef<string | null>(auth.user?.id ?? null);

  // Clear ephemeral conversation search state on logout or account switch
  useEffect(() => {
    const nextUserId = auth.user?.id ?? null;
    if (auth.status === 'unauthenticated' || (prevAuthUserIdRef.current && prevAuthUserIdRef.current !== nextUserId)) {
      setSearchOpen(false);
      setSearchQuery('');
    }
    prevAuthUserIdRef.current = nextUserId;
  }, [auth.status, auth.user?.id]);

  // Reset scrolled header tint when route changes
  useEffect(() => {
    setIsWorkspaceScrolled(false);
  }, [activeRoute]);

  useEffect(() => {
    if (!toastMessage) return;
    const t = window.setTimeout(() => setToastMessage(null), 3500);
    return () => window.clearTimeout(t);
  }, [toastMessage]);

  const performSignOut = async () => {
    if (signingOut) return;
    setSigningOut(true);
    setSignOutDialogOpen(false);
    closeSurface();
    closeDocument();
    try {
      await auth.signOut();
      onClearComposerText();
      if (activeRoute === 'help' || activeRoute === 'not-found') {
        onReturnToLanding();
      }
    } catch {
      setToastMessage(copy.dialogs.signOutError);
    } finally {
      setSigningOut(false);
    }
  };

  const handleRequestSignOut = () => {
    if (signingOut) return;
    if (!hasUnsavedWork) {
      void performSignOut();
      return;
    }
    setSignOutDialogOpen(true);
  };

  const handleRequestDeleteSession = (session: PortalSessionSummary) => {
    if (!isSessionEligibleForDeletion(session)) {
      setToastMessage('This conversation is linked to a registered grievance and cannot be deleted.');
      return;
    }
    setDeleteError(null);
    setDeleteTarget(session);
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget || deletingConversationId === deleteTarget.conversation_id) return;
    const targetId = deleteTarget.conversation_id;
    setDeleteError(null);
    const res = await deleteSavedSession(targetId);
    if (res.ok) {
      setDeleteTarget(null);
      if (res.wasActive) {
        closeSurface();
        closeDocument();
        onClearComposerText();
        onNavigate('conversation');
      }
      setToastMessage('Conversation deleted.');
      setLiveStatusAnnouncement('Conversation deleted.');
    } else {
      setDeleteError(res.error);
    }
  };
  const [isActivelyTyping, setIsActivelyTyping] = useState(false);

  // Gently pause ambient thread only during active keystrokes; resume after a short quiet pause
  useEffect(() => {
    if (!hasUnsentComposerText) {
      setIsActivelyTyping(false);
      return;
    }
    setIsActivelyTyping(true);
    const timer = window.setTimeout(() => setIsActivelyTyping(false), 1800);
    return () => window.clearTimeout(timer);
  }, [hasUnsentComposerText]);

  const drawerTriggerRef = useRef<HTMLButtonElement>(null);
  const workspaceElRef = useRef<HTMLElement | null>(null);
  const setMainRef = useCallback(
    (el: HTMLElement | null) => {
      workspaceElRef.current = el;
      registerWorkspaceElement(el);
    },
    [registerWorkspaceElement]
  );

  // Detect scroll inside either supporting pages or the active conversation log
  useEffect(() => {
    const mainEl = workspaceElRef.current;
    if (!mainEl) return;
    const handleScrollCapture = (e: Event) => {
      const target = e.target;
      if (target instanceof HTMLElement && mainEl.contains(target)) {
        setIsWorkspaceScrolled(target.scrollTop > 6);
      }
    };
    mainEl.addEventListener('scroll', handleScrollCapture, { capture: true, passive: true });
    return () => {
      mainEl.removeEventListener('scroll', handleScrollCapture, { capture: true });
    };
  }, [activeRoute]);

  const copy = CITIZEN_COPY[language];
  const hasUnsavedWork = isDraftDirty || hasUnsentComposerText;
  const isActiveConversation = citizenStatements.length > 0 || serverSession !== null;

  // Honest notification indicator: never present historical updates.length as an unread count
  // unless authoritative read/unread mutations are supported by the backend.
  const hasNotificationIndicator = capabilities.notificationReadMutation.available
    ? unreadCountState.status === 'available' && unreadCountState.data > 0
    : newlyArrivedIds.size > 0 && activeRoute !== 'updates';

  const notificationAriaLabel =
    capabilities.notificationReadMutation.available &&
    unreadCountState.status === 'available' &&
    unreadCountState.data > 0
      ? `${copy.shell.updatesNav} (${unreadCountState.data})`
      : hasNotificationIndicator
      ? copy.shell.updatesNewAria
      : copy.shell.updatesNav;

  const headerDraftStatus: HeaderDraftStatus | null = (() => {
    if (registrationState.status === 'submitting' || registrationState.status === 'uncertain') {
      return { text: copy.shell.draftStatus.checkingSubmission, tone: 'warning' };
    }
    if (draftSaveStatus === 'error') {
      return { text: copy.shell.draftStatus.error, tone: 'error' };
    }
    if (!capabilities.intake.available && hasUnsavedWork) {
      return { text: copy.shell.draftStatus.unsaved, tone: 'warning' };
    }
    return null;
  })();

  const handleRequestNewReport = () => {
    closeSurface();
    discardDraft(language);
    onClearComposerText();
    onNavigate('conversation');
    setLiveStatusAnnouncement(copy.shell.newReport);
  };

  const handleRequestLanding = () => {
    closeSurface();
    const hasUnsavedLocalOnlyWork = (!serverSession && isDraftDirty) || hasUnsentComposerText;
    if (!hasUnsavedLocalOnlyWork) {
      onReturnToLanding();
      return;
    }
    setPendingAction('leave-portal');
  };

  const executeResumeSession = (conversationId: string) => {
    closeSurface();
    void resumeSavedSession(conversationId).then((ok) => {
      if (ok) {
        onClearComposerText();
        onNavigate('conversation');
      }
    });
  };

  const handleRequestResumeSession = (conversationId: string) => {
    if (serverSession?.conversation_id === conversationId) {
      closeSurface();
      onNavigate('conversation');
      return;
    }
    const hasUnsavedLocalOnlyWork = hasUnsavedWork && !serverSession;
    if (hasUnsavedLocalOnlyWork) {
      closeSurface();
      setPendingResumeSessionId(conversationId);
      return;
    }
    executeResumeSession(conversationId);
  };

  const handleConfirmPendingAction = () => {
    const action = pendingAction;
    setPendingAction(null);
    discardDraft(language);
    onClearComposerText();
    if (action === 'leave-portal') {
      onReturnToLanding();
    } else if (action === 'new-report') {
      onNavigate('conversation');
      setLiveStatusAnnouncement(copy.shell.newReport);
    }
  };

  const isConversationView = activeRoute === 'conversation';
  const isDocumentDocked = isConversationView && isDocumentOpen && canDockSplit;
  const backgroundMode: CitizenBackgroundMode = !isConversationView
    ? 'supporting'
    : citizenStatements.length > 0
    ? 'active'
    : 'welcome';

  return (
    <div className="relative cipher-citizen cipher-citizen-canvas h-[100dvh] w-full flex overflow-hidden text-[var(--citizen-text-primary)]">
      <CitizenArchitecturalBackground mode={backgroundMode} docked={isDocumentDocked} />

      <a
        href="#citizen-main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[80] focus:rounded-[var(--citizen-radius-md)] focus:bg-[var(--citizen-surface-pure)] focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-[var(--citizen-navy)] focus:border focus:border-[var(--citizen-navy)]"
      >
        Skip to main content
      </a>

      <CitizenSidebar
        activeRoute={activeRoute}
        language={language}
        collapsed={sidebarCollapsed}
        hasNotificationIndicator={hasNotificationIndicator}
        notificationAriaLabel={notificationAriaLabel}
        savedSessions={savedSessions}
        activeConversationId={serverSession?.conversation_id ?? null}
        deletingConversationId={deletingConversationId}
        intakeConnected={capabilities.intake.available}
        searchOpen={searchOpen}
        searchQuery={searchQuery}
        isAuthenticated={auth.status === 'authenticated'}
        signingOut={signingOut}
        onToggleSearch={() => setSearchOpen((prev) => !prev)}
        onChangeSearchQuery={setSearchQuery}
        onClearSearch={() => setSearchQuery('')}
        onResumeSession={handleRequestResumeSession}
        onRequestDeleteSession={handleRequestDeleteSession}
        onSignOut={handleRequestSignOut}
        onToggleCollapse={() => setSidebarCollapsed((c) => !c)}
        onNavigate={onNavigate}
        onNewReport={handleRequestNewReport}
        onLogoClick={handleRequestLanding}
      />

      <div className="relative z-[1] flex-1 min-w-0 min-h-0 flex flex-col">
        <CitizenUtilityHeader
          activeRoute={activeRoute}
          caseReference={caseReference}
          language={language}
          isScrolled={isWorkspaceScrolled}
          showReviewDraft={hasUnsavedWork || serverSession !== null}
          isSendingMessage={isSendingMessage}
          draftStatus={headerDraftStatus}
          drawerTriggerRef={drawerTriggerRef}
          onOpenDrawer={() => setDrawerOpen(true)}
          onBackToGrievances={() => onNavigate('grievances')}
          onChangeLanguage={onChangeLanguage}
          onOpenReviewSurface={(el) => openSurface('review', el)}
          onLogoClick={handleRequestLanding}
        />

        <main
          ref={setMainRef}
          id="citizen-main-content"
          className="relative flex-1 min-w-0 min-h-0 flex flex-row overflow-hidden"
        >
          <div className="relative flex-1 min-w-0 min-h-0 flex flex-col">
            <CitizenWorkspaceLighting
              mode={backgroundMode}
              docked={isDocumentDocked}
              suppressAmbientThread={
                isActivelyTyping ||
                activeSurface === 'voice' ||
                activeSurface === 'review' ||
                pendingAction !== null ||
                Boolean(brassThreadTrigger)
              }
            />
            {isConversationView ? (
              children
            ) : (
              <div className="relative z-10 flex-1 min-h-0 overflow-y-auto px-4 sm:px-8 py-7 sm:py-10">
                <div className="max-w-[1040px] mx-auto">{children}</div>
              </div>
            )}
          </div>

          {isConversationView && isDocumentOpen && canDockSplit && (
            <motion.aside
              aria-label={copy.document.title}
              initial={reduce ? false : { opacity: 0, x: 18 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{
                duration: reduce ? 0 : CITIZEN_DURATIONS.deliberate,
                ease: CITIZEN_EASE_OUT,
              }}
              className="relative z-10 w-[380px] xl:w-[440px] 2xl:w-[500px] shrink-0 min-h-0 border-l border-[var(--citizen-border)] bg-[var(--citizen-surface)] flex flex-col"
            >
              <LivingDocumentPanel language={language} mode="docked" />
            </motion.aside>
          )}

          {isConversationView && <BrassThreadOverlay containerRef={workspaceElRef} />}
        </main>
      </div>

      <CitizenNavigationDrawer
        open={drawerOpen}
        activeRoute={activeRoute}
        language={language}
        hasNotificationIndicator={hasNotificationIndicator}
        notificationAriaLabel={notificationAriaLabel}
        savedSessions={savedSessions}
        activeConversationId={serverSession?.conversation_id ?? null}
        deletingConversationId={deletingConversationId}
        intakeConnected={capabilities.intake.available}
        searchOpen={searchOpen}
        searchQuery={searchQuery}
        isAuthenticated={auth.status === 'authenticated'}
        signingOut={signingOut}
        onToggleSearch={() => setSearchOpen((prev) => !prev)}
        onChangeSearchQuery={setSearchQuery}
        onClearSearch={() => setSearchQuery('')}
        onResumeSession={handleRequestResumeSession}
        onRequestDeleteSession={handleRequestDeleteSession}
        onSignOut={handleRequestSignOut}
        triggerRef={drawerTriggerRef}
        onClose={() => setDrawerOpen(false)}
        onNavigate={onNavigate}
        onNewReport={handleRequestNewReport}
        onLogoClick={handleRequestLanding}
      />

      <FloatingSurface
        open={isConversationView && isDocumentOpen && !canDockSplit && activeSurface === null}
        title={copy.document.overlayDialogTitle}
        closeLabel={copy.surfaces.closeSurface}
        variant="modal"
        widthClass="max-w-[680px]"
        onClose={closeDocument}
      >
        <LivingDocumentPanel language={language} mode="overlay" />
      </FloatingSurface>

      <ContextualSurfaceHost
        language={language}
        onChangeLanguage={onChangeLanguage}
        onViewGrievance={onViewGrievance}
        onAfterDiscard={() => {
          onClearComposerText();
          setLiveStatusAnnouncement(copy.shell.newReport);
        }}
      />

      <div role="status" aria-live="polite" className="sr-only">
        {documentAnnouncement || liveStatusAnnouncement}
      </div>

      {toastMessage && (
        <div
          role="status"
          aria-live="polite"
          className="fixed bottom-5 right-5 z-[85] rounded-[var(--citizen-radius-md)] border border-[var(--citizen-border)] bg-[var(--citizen-surface-pure)] px-4 py-2.5 text-xs font-medium text-[var(--citizen-navy)] shadow-[var(--citizen-panel-shadow)] citizen-menu-reveal"
        >
          {toastMessage}
        </div>
      )}

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Delete conversation?"
        description={
          deleteTarget
            ? deleteError
              ? deleteError
              : `This will permanently delete "${getConversationDisplayTitle(
                  deleteTarget,
                  copy.shell.newConversationFallback
                )}" and its unfinished grievance draft.${
                  (deleteTarget.evidence_count ?? 0) > 0
                    ? ` ${deleteTarget.evidence_count} attached evidence file${
                        deleteTarget.evidence_count === 1 ? '' : 's'
                      } will also be permanently deleted.`
                    : ''
                } This action cannot be undone.`
            : ''
        }
        confirmLabel="Delete conversation"
        confirmPendingLabel="Deleting..."
        confirmDisabled={
          deleteTarget !== null && deletingConversationId === deleteTarget.conversation_id
        }
        cancelLabel="Cancel"
        tone="danger"
        onCancel={() => {
          if (deleteTarget && deletingConversationId === deleteTarget.conversation_id) return;
          setDeleteTarget(null);
          setDeleteError(null);
        }}
        onConfirm={() => void handleConfirmDelete()}
      />

      <ConfirmDialog
        open={signOutDialogOpen}
        title={copy.dialogs.signOutTitle}
        description={copy.dialogs.signOutBody}
        confirmLabel={copy.dialogs.signOutConfirm}
        confirmPendingLabel={copy.shell.signingOutNav}
        confirmDisabled={signingOut}
        cancelLabel={copy.dialogs.signOutCancel}
        tone="danger"
        onCancel={() => {
          if (signingOut) return;
          setSignOutDialogOpen(false);
        }}
        onConfirm={() => void performSignOut()}
      />

      <ConfirmDialog
        open={pendingAction !== null}
        title={
          pendingAction === 'leave-portal'
            ? copy.dialogs.leaveTitle
            : copy.dialogs.newReportTitle
        }
        description={
          pendingAction === 'leave-portal'
            ? copy.dialogs.leaveBody
            : copy.dialogs.newReportBody
        }
        confirmLabel={
          pendingAction === 'leave-portal'
            ? copy.dialogs.leaveConfirm
            : copy.dialogs.newReportConfirm
        }
        cancelLabel={
          pendingAction === 'leave-portal'
            ? copy.dialogs.leaveCancel
            : copy.dialogs.newReportCancel
        }
        tone="danger"
        onCancel={() => setPendingAction(null)}
        onConfirm={handleConfirmPendingAction}
      />

      <ConfirmDialog
        open={pendingResumeSessionId !== null}
        title="Switch to saved draft?"
        description="You have an unsaved local draft in this tab that has not been saved to the backend. Opening the selected saved conversation will replace it."
        confirmLabel="Open saved draft"
        cancelLabel="Keep current draft"
        tone="danger"
        onCancel={() => setPendingResumeSessionId(null)}
        onConfirm={() => {
          const targetId = pendingResumeSessionId;
          setPendingResumeSessionId(null);
          if (targetId) {
            executeResumeSession(targetId);
          }
        }}
      />
    </div>
  );
};
