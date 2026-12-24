import React, { Suspense, lazy, useEffect, useRef, useState } from 'react';
import { LanguageCode } from '../types/cipher';
import './styles/citizen-tokens.css';
import './styles/citizen-base.css';
import './styles/citizen-motion.css';
import './styles/citizen-architectural-canvas.css';
import {
  ActivateCallbackPage,
  ActivationPendingPage,
  ForgotPasswordPage,
  ResetPasswordPage,
} from './auth/ActivationPages';
import { AuthProvider, useCitizenAuth } from './auth/AuthContext';
import { AuthShell } from './auth/AuthShell';
import { sanitizeNextPortalPath } from './auth/authTypes';
import { LoginPage } from './auth/LoginPage';
import { RegisterPage } from './auth/RegisterPage';
import { CaseSectionId } from './cases/caseTypes';
import { CitizenErrorBoundary } from './components/CitizenErrorBoundary';
import { OperationalStatePanel } from './components/OperationalStatePanel';
import { SiteArchitecturalCanvas } from '../components/SiteArchitecturalCanvas';
import {
  ContextualSurfaceProvider,
  useContextualSurface,
} from './contextual/ContextualSurfaceContext';
import { ConversationWorkspace } from './conversation/ConversationWorkspace';
import { LivingDocumentProvider } from './document/LivingDocumentContext';
import { CITIZEN_COPY } from './i18n/citizenCopy';
import { ConversationalShell } from './layouts/ConversationalShell';
import { NotificationProvider } from './notifications/NotificationContext';
import { NotFoundPage } from './pages/NotFoundPage';
import {
  CITIZEN_ROUTE_PATHS,
  CitizenRouteId,
  CitizenStaticRouteId,
  LegacySurfaceIntent,
  buildCaseDetailSubPath,
  isAuthRoute,
  isProtectedCitizenRoute,
  resolveCitizenLocation,
} from './routes';
import { CitizenDraftProvider } from './state/CitizenDraftContext';
import { CitizenServicesProvider } from './state/CitizenServicesContext';

const CaseWorkspacePage = lazy(() => import('./pages/CaseWorkspacePage'));
const GrievancesPage = lazy(() => import('./pages/GrievancesPage'));
const HelpPage = lazy(() => import('./pages/HelpPage'));
const NotificationsPage = lazy(() => import('./pages/NotificationsPage'));
const ProfilePage = lazy(() => import('./pages/ProfilePage'));

export interface CitizenAppProps {
  portalSubPath: string;
  language: LanguageCode;
  onChangeLanguage: (lang: LanguageCode) => void;
  onNavigateSubPath: (subPath: string) => void;
  onReturnToLanding: () => void;
}

const CitizenInnerRouter: React.FC<
  CitizenAppProps & {
    surfaceIntent: LegacySurfaceIntent;
    activeRoute: CitizenRouteId;
    nextSubPath?: string;
    caseReference?: string | null;
    caseReferenceInvalidReason?: string | null;
  }
> = ({
  portalSubPath,
  activeRoute,
  surfaceIntent,
  nextSubPath = '/intake',
  caseReference = null,
  caseReferenceInvalidReason = null,
  language,
  onChangeLanguage,
  onNavigateSubPath,
  onReturnToLanding,
}) => {
  const auth = useCitizenAuth();
  const { openSurface, closeSurface } = useContextualSurface();
  const [composerText, setComposerText] = useState('');
  const [pendingCaseSection, setPendingCaseSection] = useState<CaseSectionId | null>(null);
  const [pendingEmail, setPendingEmail] = useState('');
  const [pendingMessage, setPendingMessage] = useState('');
  const prevSurfaceIntentRef = useRef<LegacySurfaceIntent>(null);
  const activeAuthUserIdRef = useRef<string | null>(null);
  const copy = CITIZEN_COPY[language].cases.workspace;

  const isProtected = isProtectedCitizenRoute(activeRoute);
  const isAuth = isAuthRoute(activeRoute);

  // Session isolation: clear local composer text and pending case section on logout or account switch
  useEffect(() => {
    const nextUserId = auth.user?.id ?? null;
    if (auth.status === 'unauthenticated') {
      if (activeAuthUserIdRef.current !== null) {
        setComposerText('');
        setPendingCaseSection(null);
        activeAuthUserIdRef.current = null;
      }
      return;
    }
    if (auth.status === 'authenticated' && nextUserId) {
      if (activeAuthUserIdRef.current !== null && activeAuthUserIdRef.current !== nextUserId) {
        setComposerText('');
        setPendingCaseSection(null);
      }
      activeAuthUserIdRef.current = nextUserId;
    }
  }, [auth.status, auth.user?.id]);

  // Route protection: redirect unauthenticated citizens away from protected routes
  useEffect(() => {
    if (isProtected && auth.status === 'unauthenticated') {
      const safeTarget = sanitizeNextPortalPath(portalSubPath || '/intake');
      onNavigateSubPath(`/auth/login?next=${encodeURIComponent(safeTarget)}`);
    }
  }, [auth.status, isProtected, onNavigateSubPath, portalSubPath]);

  // Redirect already-authenticated citizens away from login/register/pending/forgot
  useEffect(() => {
    if (
      auth.status === 'authenticated' &&
      (activeRoute === 'auth-login' ||
        activeRoute === 'auth-register' ||
        activeRoute === 'auth-pending' ||
        activeRoute === 'auth-forgot')
    ) {
      onNavigateSubPath(sanitizeNextPortalPath(nextSubPath));
    }
  }, [activeRoute, auth.status, nextSubPath, onNavigateSubPath]);

  useEffect(() => {
    if (surfaceIntent) {
      openSurface(surfaceIntent);
    } else if (activeRoute !== 'conversation' || prevSurfaceIntentRef.current !== null) {
      closeSurface();
    }
    prevSurfaceIntentRef.current = surfaceIntent;
  }, [activeRoute, closeSurface, openSurface, portalSubPath, surfaceIntent]);

  const handleNavigate = (route: CitizenStaticRouteId) => {
    setPendingCaseSection(null);
    onNavigateSubPath(CITIZEN_ROUTE_PATHS[route]);
  };

  const handleOpenCase = (referenceId: string, section: CaseSectionId | null = null) => {
    setPendingCaseSection(section);
    onNavigateSubPath(buildCaseDetailSubPath(referenceId));
  };

  // Prevent flashing protected content during session restoration or redirect
  if (isProtected && auth.status !== 'authenticated') {
    return (
      <div className="cipher-citizen relative min-h-screen text-[#17283E] flex items-center justify-center px-4">
        <SiteArchitecturalCanvas mode="welcome" fixed />
        <div className="relative z-10 text-center space-y-2">
          <p className="font-mono text-xs uppercase tracking-[0.16em] text-[#7D5D2E]">
            CIPHER Citizen Portal
          </p>
          <p className="text-sm text-[#536170]">
            {auth.status === 'loading'
              ? 'Verifying citizen session...'
              : 'Redirecting to citizen sign in...'}
          </p>
        </div>
      </div>
    );
  }

  if (isAuth) {
    return (
      <AuthShell
        language={language}
        onChangeLanguage={onChangeLanguage}
        onReturnToLanding={onReturnToLanding}
        onOpenHelp={() => onNavigateSubPath('/help')}
        variant={activeRoute === 'auth-login' ? 'login' : 'default'}
      >
        {activeRoute === 'auth-login' && (
          <LoginPage
            language={language}
            nextSubPath={nextSubPath}
            onSuccessNavigate={(dest) => onNavigateSubPath(sanitizeNextPortalPath(dest))}
            onNavigateRegister={() =>
              onNavigateSubPath(`/auth/register?next=${encodeURIComponent(nextSubPath)}`)
            }
            onNavigateForgotPassword={() => onNavigateSubPath('/auth/forgot-password')}
          />
        )}
        {activeRoute === 'auth-register' && (
          <RegisterPage
            language={language}
            onNavigateLogin={() =>
              onNavigateSubPath(`/auth/login?next=${encodeURIComponent(nextSubPath)}`)
            }
            onRegistrationPending={(em, msg) => {
              setPendingEmail(em);
              setPendingMessage(msg);
              onNavigateSubPath('/auth/pending');
            }}
          />
        )}
        {activeRoute === 'auth-pending' && (
          <ActivationPendingPage
            language={language}
            initialEmail={pendingEmail}
            initialMessage={pendingMessage}
            onNavigateLogin={() => onNavigateSubPath('/auth/login')}
          />
        )}
        {activeRoute === 'auth-activate' && (
          <ActivateCallbackPage
            language={language}
            onContinuePortal={() => onNavigateSubPath('/intake')}
            onNavigateLogin={() => onNavigateSubPath('/auth/login')}
          />
        )}
        {activeRoute === 'auth-forgot' && (
          <ForgotPasswordPage
            language={language}
            onNavigateLogin={() => onNavigateSubPath('/auth/login')}
          />
        )}
        {activeRoute === 'auth-reset' && (
          <ResetPasswordPage
            language={language}
            onNavigateLogin={() => onNavigateSubPath('/auth/login')}
          />
        )}
      </AuthShell>
    );
  }

  return (
    <ConversationalShell
      activeRoute={activeRoute}
      caseReference={caseReference}
      language={language}
      hasUnsentComposerText={composerText.trim().length > 0}
      onClearComposerText={() => setComposerText('')}
      onChangeLanguage={onChangeLanguage}
      onNavigate={handleNavigate}
      onViewGrievance={(refId) => handleOpenCase(refId, null)}
      onReturnToLanding={onReturnToLanding}
    >
      {activeRoute === 'conversation' && (
        <ConversationWorkspace
          language={language}
          composerText={composerText}
          onChangeComposerText={setComposerText}
          onNavigate={handleNavigate}
        />
      )}
      {activeRoute === 'grievances' && (
        <Suspense
          fallback={
            <div className="max-w-[960px] py-4">
              <OperationalStatePanel
                kind="loading"
                title={CITIZEN_COPY[language].cases.library.loadingTitle}
                description={CITIZEN_COPY[language].cases.library.loadingBody}
              />
            </div>
          }
        >
          <GrievancesPage
            key={auth.user?.id ?? 'anon'}
            language={language}
            onNavigate={handleNavigate}
            onOpenCase={(refId) => handleOpenCase(refId, null)}
          />
        </Suspense>
      )}
      {activeRoute === 'case-detail' && (
        <Suspense
          fallback={
            <div className="max-w-[1040px] py-4">
              <OperationalStatePanel
                kind="loading"
                title={copy.lazyLoading}
                description={copy.loadingBody}
              />
            </div>
          }
        >
          <CaseWorkspacePage
            key={auth.user?.id ?? 'anon'}
            caseReference={caseReference}
            invalidReason={caseReferenceInvalidReason}
            initialSection={pendingCaseSection}
            language={language}
            onBackToLibrary={() => handleNavigate('grievances')}
            onOpenHelp={() => handleNavigate('help')}
            onReturnHome={() => handleNavigate('conversation')}
          />
        </Suspense>
      )}
      {activeRoute === 'updates' && (
        <Suspense
          fallback={
            <div className="max-w-[860px] py-4">
              <OperationalStatePanel
                kind="loading"
                title={CITIZEN_COPY[language].notifications.loadingTitle}
                description={CITIZEN_COPY[language].notifications.loadingBody}
              />
            </div>
          }
        >
          <NotificationsPage
            key={auth.user?.id ?? 'anon'}
            language={language}
            onNavigate={handleNavigate}
            onOpenCaseSection={(refId, section) => handleOpenCase(refId, section)}
          />
        </Suspense>
      )}
      {activeRoute === 'help' && (
        <Suspense
          fallback={
            <div className="max-w-[820px] py-4">
              <OperationalStatePanel
                kind="loading"
                title={CITIZEN_COPY[language].pages.helpTitle}
                description={CITIZEN_COPY[language].pages.helpSubtitle}
              />
            </div>
          }
        >
          <HelpPage language={language} />
        </Suspense>
      )}
      {activeRoute === 'profile' && (
        <Suspense
          fallback={
            <div className="max-w-[840px] py-4">
              <OperationalStatePanel
                kind="loading"
                title={CITIZEN_COPY[language].preferences.sessionCheckingTitle}
                description={CITIZEN_COPY[language].preferences.sessionCheckingBody}
              />
            </div>
          }
        >
          <ProfilePage
            key={auth.user?.id ?? 'anon'}
            language={language}
            onChangeLanguage={onChangeLanguage}
          />
        </Suspense>
      )}
      {activeRoute === 'not-found' && (
        <NotFoundPage
          subPath={portalSubPath}
          language={language}
          onNavigate={handleNavigate}
        />
      )}
    </ConversationalShell>
  );
};

export const CitizenApp: React.FC<CitizenAppProps> = (props) => {
  const { route, surfaceIntent, nextSubPath, caseReference, caseReferenceInvalidReason } =
    resolveCitizenLocation(props.portalSubPath);

  return (
    <CitizenErrorBoundary onReturnHome={props.onReturnToLanding}>
      <AuthProvider>
        <CitizenServicesProvider>
          <NotificationProvider>
            <CitizenDraftProvider initialLanguage={props.language}>
              <ContextualSurfaceProvider>
                <LivingDocumentProvider language={props.language}>
                  <CitizenInnerRouter
                    {...props}
                    activeRoute={route}
                    surfaceIntent={surfaceIntent}
                    nextSubPath={nextSubPath}
                    caseReference={caseReference}
                    caseReferenceInvalidReason={caseReferenceInvalidReason}
                  />
                </LivingDocumentProvider>
              </ContextualSurfaceProvider>
            </CitizenDraftProvider>
          </NotificationProvider>
        </CitizenServicesProvider>
      </AuthProvider>
    </CitizenErrorBoundary>
  );
};

export default CitizenApp;
