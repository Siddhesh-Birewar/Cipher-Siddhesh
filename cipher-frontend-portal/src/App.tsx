import React, { Suspense, lazy, useCallback, useEffect, useState } from 'react';
import { LanguageCode } from './types/cipher';
import {
  readLanguagePreference,
  writeLanguagePreference,
} from './citizen/utils/legacyStorage';
import {
  BrandIdentityReveal,
  BrandRevealPhase,
  hasSeenBrandIdentityReveal,
  markBrandIdentityRevealSeen,
} from './landing/components/BrandIdentityReveal';

const LandingPage = lazy(() =>
  import('./landing/LandingPage').then((m) => ({ default: m.LandingPage }))
);
const CitizenApp = lazy(() => import('./citizen/CitizenApp'));
const AdminApp = lazy(() => import('./admin/AdminApp'));
const DeveloperApp = lazy(() => import('./developer/DeveloperApp'));
const AppAdminApp = lazy(() => import('./app-admin/AppAdminApp'));

type RootLocation =
  | { view: 'landing' }
  | { view: 'portal'; subPath: string }
  | { view: 'admin'; subPath: string }
  | { view: 'developer'; subPath: string }
  | { view: 'app-admin'; subPath: string };

function parseHashLocation(hash: string): RootLocation {
  if (hash.startsWith('#/portal')) {
    const rawSub = hash.slice('#/portal'.length);
    return { view: 'portal', subPath: rawSub };
  }
  if (hash.startsWith('#/app-admin')) {
    const rawSub = hash.slice('#/app-admin'.length);
    return { view: 'app-admin', subPath: rawSub };
  }
  if (hash.startsWith('#/admin')) {
    const rawSub = hash.slice('#/admin'.length);
    return { view: 'admin', subPath: rawSub };
  }
  if (hash.startsWith('#/developer')) {
    const rawSub = hash.slice('#/developer'.length);
    return { view: 'developer', subPath: rawSub };
  }
  return { view: 'landing' };
}

function buildPortalHash(subPath: string): string {
  const normalized = subPath.startsWith('/') ? subPath : subPath ? `/${subPath}` : '';
  return `#/portal${normalized}`;
}

function buildAdminHash(subPath: string): string {
  const normalized =
    subPath.startsWith('/') || subPath.startsWith('?')
      ? subPath
      : subPath
      ? `/${subPath}`
      : '';
  return `#/admin${normalized}`;
}

function buildDeveloperHash(subPath: string): string {
  const normalized =
    subPath.startsWith('/') || subPath.startsWith('?')
      ? subPath
      : subPath
      ? `/${subPath}`
      : '';
  return `#/developer${normalized}`;
}

export default function App() {
  const [language, setLanguage] = useState<LanguageCode>(() => readLanguagePreference());
  const [location, setLocation] = useState<RootLocation>(() => {
    if (typeof window === 'undefined') return { view: 'landing' };
    return parseHashLocation(window.location.hash);
  });
  const [revealPhase, setRevealPhase] = useState<BrandRevealPhase>(() => {
    if (typeof window === 'undefined') return 'idle';
    const initial = parseHashLocation(window.location.hash);
    if (initial.view !== 'landing') {
      markBrandIdentityRevealSeen();
      return 'idle';
    }
    return hasSeenBrandIdentityReveal() ? 'idle' : 'playing';
  });

  useEffect(() => {
    if (location.view !== 'landing') {
      markBrandIdentityRevealSeen();
      setRevealPhase((prev) => (prev === 'idle' ? prev : 'idle'));
    }
  }, [location.view]);

  useEffect(() => {
    const syncFromHash = () => {
      setLocation(parseHashLocation(window.location.hash));
    };
    window.addEventListener('popstate', syncFromHash);
    window.addEventListener('hashchange', syncFromHash);
    return () => {
      window.removeEventListener('popstate', syncFromHash);
      window.removeEventListener('hashchange', syncFromHash);
    };
  }, []);

  useEffect(() => {
    document.documentElement.lang = language;
    document.title =
      location.view === 'portal'
        ? 'CIPHER — Citizen Portal'
        : location.view === 'app-admin'
        ? 'CIPHER — Application Administration'
        : location.view === 'admin'
        ? 'CIPHER — Administrator Portal'
        : location.view === 'developer'
        ? 'CIPHER — Developer Observatory'
        : 'CIPHER — Justice begins with being heard.';
  }, [language, location.view]);

  const handleLanguageChange = useCallback((nextLang: LanguageCode) => {
    setLanguage(nextLang);
    writeLanguagePreference(nextLang);
  }, []);

  const navigateToLanding = useCallback(() => {
    if (window.location.hash) {
      window.history.pushState(null, '', window.location.pathname + window.location.search);
    }
    setLocation({ view: 'landing' });
    window.scrollTo({ top: 0, behavior: 'auto' });
  }, []);

  const navigatePortal = useCallback((subPath: string) => {
    const nextHash = buildPortalHash(subPath);
    if (window.location.hash !== nextHash) {
      window.history.pushState(null, '', nextHash);
    }
    setLocation(parseHashLocation(nextHash));
    window.scrollTo({ top: 0, behavior: 'auto' });
  }, []);

  const navigateAdmin = useCallback((subPath: string) => {
    const nextHash = buildAdminHash(subPath);
    if (window.location.hash !== nextHash) {
      window.history.pushState(null, '', nextHash);
    }
    setLocation(parseHashLocation(nextHash));
    window.scrollTo({ top: 0, behavior: 'auto' });
  }, []);

  const navigateDeveloper = useCallback((subPath: string) => {
    const nextHash = buildDeveloperHash(subPath);
    if (window.location.hash !== nextHash) {
      window.history.pushState(null, '', nextHash);
    }
    setLocation(parseHashLocation(nextHash));
    window.scrollTo({ top: 0, behavior: 'auto' });
  }, []);

  if (location.view === 'developer') {
    return (
      <Suspense
        fallback={
          <div className="min-h-screen bg-[#F8F7F3] text-[#17283E] flex items-center justify-center text-sm">
            Loading Developer Observatory...
          </div>
        }
      >
        <DeveloperApp
          subPath={location.subPath}
          onNavigateDeveloper={navigateDeveloper}
          onReturnToLanding={navigateToLanding}
        />
      </Suspense>
    );
  }

  if (location.view === 'app-admin') {
    return (
      <Suspense
        fallback={
          <div className="min-h-screen bg-[#F7F6F2] text-[#17283E] flex items-center justify-center text-sm">
            Loading Application Administration...
          </div>
        }
      >
        <AppAdminApp onReturnToLanding={navigateToLanding} />
      </Suspense>
    );
  }

  if (location.view === 'admin') {
    return (
      <Suspense
        fallback={
          <div className="min-h-screen bg-[#F8F7F3] text-[#17283E] flex items-center justify-center text-sm">
            Loading Administrator Portal...
          </div>
        }
      >
        <AdminApp
          subPath={location.subPath}
          onNavigateAdmin={navigateAdmin}
          onReturnToLanding={navigateToLanding}
          onOpenCitizenPortal={() => navigatePortal('/intake')}
        />
      </Suspense>
    );
  }

  if (location.view === 'portal') {
    return (
      <Suspense
        fallback={
          <div className="min-h-screen bg-[#F8F7F3] text-[#17283E] flex items-center justify-center text-sm">
            Loading Citizen Portal...
          </div>
        }
      >
        <CitizenApp
          portalSubPath={location.subPath}
          language={language}
          onChangeLanguage={handleLanguageChange}
          onNavigateSubPath={navigatePortal}
          onReturnToLanding={navigateToLanding}
        />
      </Suspense>
    );
  }

  return (
    <>
      {revealPhase !== 'idle' && (
        <BrandIdentityReveal onPhaseChange={setRevealPhase} />
      )}
      <Suspense
        fallback={
          <div className="min-h-[101vh] bg-[#F8F7F3]" aria-hidden="true" />
        }
      >
        <LandingPage
          language={language}
          onChangeLanguage={handleLanguageChange}
          onReport={() => navigatePortal('/intake')}
          onSignIn={() => navigatePortal('')}
          onOpenPortal={() => navigatePortal('/help')}
          onAdminPortal={() => navigateAdmin('/login')}
          onDeveloperObservatory={() => navigateDeveloper('/login')}
          revealPhase={revealPhase}
        />
      </Suspense>
    </>
  );
}
