import React, { useEffect, useRef, useState } from 'react';
import { ArrowLeft, ChevronDown, Globe, HelpCircle, ShieldCheck } from 'lucide-react';
import { LANGUAGES } from '../../data/translations';
import { LanguageCode } from '../../types/cipher';
import { CipherLogoMark } from '../../components/BrandMark';
import { CitizenArchitecturalBackground } from '../components/CitizenArchitecturalBackground';
import { AUTH_COPY } from './authCopy';

interface AuthShellProps {
  language: LanguageCode;
  onChangeLanguage: (lang: LanguageCode) => void;
  onReturnToLanding: () => void;
  onOpenHelp: () => void;
  variant?: 'login' | 'default';
  children: React.ReactNode;
}

export const AuthShell: React.FC<AuthShellProps> = ({
  language,
  onChangeLanguage,
  onReturnToLanding,
  onOpenHelp,
  variant = 'default',
  children,
}) => {
  const copy = AUTH_COPY[language];
  const [langOpen, setLangOpen] = useState(false);
  const langRef = useRef<HTMLDivElement>(null);
  const langBtnRef = useRef<HTMLButtonElement>(null);
  const currentLang = LANGUAGES.find((l) => l.code === language) || LANGUAGES[0];
  const isLogin = variant === 'login';

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (langRef.current && !langRef.current.contains(e.target as Node)) {
        setLangOpen(false);
      }
    };
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && langOpen) {
        e.preventDefault();
        setLangOpen(false);
        langBtnRef.current?.focus();
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [langOpen]);

  return (
    <div className="relative cipher-citizen cipher-citizen-canvas min-h-[100dvh] text-[var(--citizen-text-primary)] flex flex-col overflow-x-clip">
      <CitizenArchitecturalBackground mode="welcome" />

      <header className="relative z-30 h-16 shrink-0 bg-transparent border-0 shadow-none backdrop-blur-none">
        <div className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 h-full flex items-center justify-between gap-2 sm:gap-4">
          <button
            type="button"
            onClick={onReturnToLanding}
            aria-label={copy.backHome}
            className="inline-flex items-center gap-2.5 min-h-[44px] rounded-[var(--citizen-radius-md)] px-1 -ml-1 text-[var(--citizen-navy)] hover:opacity-85 transition-opacity focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--citizen-focus-ring)]"
          >
            <CipherLogoMark size={30} />
            <span className="font-brand text-[16px] sm:text-[17px] font-extrabold tracking-[0.14em] text-[var(--citizen-navy)]">
              CIPHER
            </span>
          </button>

          <nav aria-label="Citizen portal navigation" className="flex items-center gap-1 sm:gap-2">
            {/* Language selector dropdown (translucent/opaque menu surface only, trigger stays transparent) */}
            <div className="relative" ref={langRef}>
              <button
                ref={langBtnRef}
                type="button"
                onClick={() => setLangOpen((prev) => !prev)}
                aria-expanded={langOpen}
                aria-haspopup="listbox"
                aria-label={`Language: ${currentLang.englishLabel}`}
                className="inline-flex items-center justify-center gap-1 sm:gap-1.5 px-2 sm:px-2.5 min-w-[44px] min-h-[44px] rounded-[var(--citizen-radius-md)] bg-transparent hover:bg-[var(--citizen-stone)]/55 text-[var(--citizen-navy)] text-xs sm:text-[13px] font-medium transition-colors"
              >
                <Globe className="w-4 h-4 text-[var(--citizen-brass-text)] shrink-0" aria-hidden="true" />
                <span className="sm:hidden font-mono text-[11px] font-semibold">
                  {currentLang.shortLabel}
                </span>
                <span className="hidden sm:inline devanagari-safe">{currentLang.nativeLabel}</span>
                <ChevronDown
                  className={`w-3.5 h-3.5 text-[var(--citizen-text-muted)] transition-transform ${
                    langOpen ? 'rotate-180' : ''
                  }`}
                  aria-hidden="true"
                />
              </button>

              {langOpen && (
                <div
                  role="listbox"
                  aria-label="Language"
                  className="absolute right-0 mt-1.5 w-48 rounded-[var(--citizen-radius-lg)] bg-[var(--citizen-surface-pure)]/98 border border-[var(--citizen-border)] shadow-[var(--citizen-panel-shadow)] py-1.5 z-50 citizen-menu-reveal"
                >
                  {LANGUAGES.map((lang) => {
                    const selected = lang.code === language;
                    return (
                      <button
                        key={lang.code}
                        type="button"
                        role="option"
                        aria-selected={selected}
                        onClick={() => {
                          onChangeLanguage(lang.code);
                          setLangOpen(false);
                          langBtnRef.current?.focus();
                        }}
                        className={`w-full px-3.5 py-2.5 min-h-[44px] flex items-center justify-between text-left text-sm transition-colors ${
                          selected
                            ? 'bg-[var(--citizen-stone)]/80 text-[var(--citizen-navy)] font-semibold'
                            : 'text-[var(--citizen-text-primary)] hover:bg-[var(--citizen-canvas)]'
                        }`}
                      >
                        <span className="devanagari-safe">{lang.nativeLabel}</span>
                        <span className="text-xs text-[var(--citizen-text-muted)]">
                          {lang.englishLabel}
                        </span>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>

            <button
              type="button"
              onClick={onOpenHelp}
              aria-label={copy.helpLink}
              className="inline-flex items-center justify-center gap-1.5 px-2 sm:px-2.5 min-w-[44px] min-h-[44px] rounded-[var(--citizen-radius-md)] text-xs sm:text-[13px] font-medium text-[var(--citizen-text-secondary)] hover:text-[var(--citizen-navy)] hover:bg-[var(--citizen-stone)]/55 transition-colors whitespace-nowrap"
            >
              <HelpCircle className="w-4 h-4 text-[var(--citizen-brass-text)] shrink-0 sm:hidden" aria-hidden="true" />
              <span className="hidden sm:inline devanagari-safe">{copy.helpLink}</span>
              <span className="sm:hidden font-mono text-[11px] font-semibold">112</span>
            </button>

            <button
              type="button"
              onClick={onReturnToLanding}
              aria-label={copy.backHome}
              className="inline-flex items-center justify-center gap-1.5 px-2 sm:px-2.5 min-w-[44px] min-h-[44px] rounded-[var(--citizen-radius-md)] text-xs sm:text-[13px] font-medium text-[var(--citizen-navy)] hover:bg-[var(--citizen-stone)]/55 transition-colors whitespace-nowrap"
            >
              <ArrowLeft className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span className="hidden sm:inline devanagari-safe">{copy.backHome}</span>
            </button>
          </nav>
        </div>
      </header>

      <main
        className={`relative z-10 flex-1 w-full max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 ${
          isLogin
            ? 'flex flex-col justify-center py-6 sm:py-10 lg:py-12'
            : 'py-8 sm:py-12'
        }`}
      >
        {!isLogin && (
          <div className="mb-6 flex items-center gap-2 text-[11px] font-mono tracking-[0.16em] uppercase text-[var(--citizen-brass-text)]">
            <ShieldCheck className="w-4 h-4" aria-hidden="true" />
            <span>{copy.portalEyebrow}</span>
          </div>
        )}
        {children}
      </main>
    </div>
  );
};
