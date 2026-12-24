import React, { useEffect, useRef, useState } from 'react';
import { ArrowLeft, ChevronDown, FileCheck2, Globe, Menu } from 'lucide-react';
import { CipherLogoMark } from '../../components/BrandMark';
import { LANGUAGES } from '../../data/translations';
import { LanguageCode } from '../../types/cipher';
import { useCitizenReducedMotion } from '../components/motion/motionTokens';
import { IconButton } from '../components/ui/IconButton';
import { DocumentAccessControl } from '../document/DocumentAccessControl';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { CitizenRouteId } from '../routes';

export interface HeaderDraftStatus {
  text: string;
  tone: 'neutral' | 'success' | 'warning' | 'error';
}

interface CitizenUtilityHeaderProps {
  activeRoute: CitizenRouteId;
  caseReference?: string | null;
  language: LanguageCode;
  isScrolled: boolean;
  showReviewDraft: boolean;
  isSendingMessage?: boolean;
  draftStatus?: HeaderDraftStatus | null;
  drawerTriggerRef: React.RefObject<HTMLButtonElement | null>;
  onOpenDrawer: () => void;
  onBackToGrievances?: () => void;
  onChangeLanguage: (lang: LanguageCode) => void;
  onOpenReviewSurface: (triggerEl?: HTMLElement | null) => void;
  onLogoClick: () => void;
}

const STATUS_DOT_CLASS: Record<HeaderDraftStatus['tone'], string> = {
  neutral: 'bg-[var(--citizen-text-muted)]',
  success: 'bg-[var(--citizen-success-text)]',
  warning: 'bg-[var(--citizen-warning-text)]',
  error: 'bg-[var(--citizen-error-text)]',
};

const STATUS_TEXT_CLASS: Record<HeaderDraftStatus['tone'], string> = {
  neutral: 'text-[var(--citizen-text-secondary)]',
  success: 'text-[var(--citizen-success-text)]',
  warning: 'text-[var(--citizen-warning-text)]',
  error: 'text-[var(--citizen-error-text)]',
};

export const CitizenUtilityHeader: React.FC<CitizenUtilityHeaderProps> = ({
  activeRoute,
  caseReference = null,
  language,
  isScrolled,
  showReviewDraft,
  isSendingMessage = false,
  draftStatus = null,
  drawerTriggerRef,
  onOpenDrawer,
  onBackToGrievances,
  onChangeLanguage,
  onOpenReviewSurface,
  onLogoClick,
}) => {
  const [langOpen, setLangOpen] = useState(false);
  const langRef = useRef<HTMLDivElement>(null);
  const langBtnRef = useRef<HTMLButtonElement>(null);
  const reduce = useCitizenReducedMotion();
  const copy = CITIZEN_COPY[language].shell;
  const currentLang = LANGUAGES.find((l) => l.code === language) || LANGUAGES[0];

  const workspaceTitle = (() => {
    switch (activeRoute) {
      case 'grievances':
        return copy.workspaceTitles.grievances;
      case 'case-detail':
        return copy.workspaceTitles.caseDetail;
      case 'updates':
        return copy.workspaceTitles.updates;
      case 'help':
        return copy.workspaceTitles.help;
      case 'profile':
        return copy.workspaceTitles.profile;
      case 'not-found':
        return copy.workspaceTitles.notFound;
      default:
        return copy.workspaceTitles.conversation;
    }
  })();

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
    <header
      className={`relative z-20 h-[58px] shrink-0 px-3 sm:px-6 lg:px-7 flex items-center justify-between gap-2 border-b ${
        reduce
          ? 'transition-none'
          : 'transition-[background-color,border-color,backdrop-filter] duration-[180ms] ease-[var(--citizen-ease-out)]'
      } ${
        isScrolled
          ? 'bg-[var(--citizen-canvas)]/92 supports-[backdrop-filter]:bg-[var(--citizen-canvas)]/76 backdrop-blur-[10px] border-[var(--citizen-border)]/80'
          : 'bg-transparent border-transparent'
      }`}
    >
      {/* Left — Mobile Drawer, Route-Aware Title & Case Back Navigation */}
      <div className="flex items-center gap-2 sm:gap-3 min-w-0">
        <div className="lg:hidden flex items-center shrink-0">
          <IconButton
            ref={drawerTriggerRef}
            variant="subtle"
            aria-label={copy.openMenu}
            onClick={onOpenDrawer}
          >
            <Menu className="w-5 h-5" aria-hidden="true" />
          </IconButton>
        </div>

        {activeRoute === 'case-detail' && onBackToGrievances ? (
          <div className="flex items-center gap-2 min-w-0">
            <button
              type="button"
              onClick={onBackToGrievances}
              aria-label={copy.backToGrievances}
              className="inline-flex items-center gap-1.5 min-h-[38px] px-2 -ml-2 rounded-[var(--citizen-radius-md)] text-[13px] font-medium text-[var(--citizen-text-secondary)] hover:text-[var(--citizen-navy)] hover:bg-[var(--citizen-stone)]/60 transition-colors shrink-0"
            >
              <ArrowLeft className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span className="hidden sm:inline devanagari-safe">{copy.backToGrievances}</span>
            </button>
            <span className="hidden sm:inline h-3.5 w-px bg-[var(--citizen-border)] shrink-0" aria-hidden="true" />
            <span className="text-[14px] sm:text-[15px] font-semibold text-[var(--citizen-navy)] truncate devanagari-safe">
              {workspaceTitle}
            </span>
            {caseReference && (
              <span className="hidden md:inline font-mono text-[11px] font-medium text-[var(--citizen-brass-text)] bg-[var(--citizen-brass-subtle)]/80 border border-[var(--citizen-brass-hairline)]/60 px-2 py-0.5 rounded-[5px] shrink-0">
                {caseReference}
              </span>
            )}
          </div>
        ) : (
          <>
            <button
              type="button"
              onClick={onLogoClick}
              aria-label={copy.returnToLandingAria}
              className="lg:hidden flex items-center gap-1.5 min-h-[44px] shrink-0"
            >
              <CipherLogoMark size={24} />
              <span className="font-brand text-sm font-extrabold tracking-[0.08em] text-[var(--citizen-navy)] max-[359px]:sr-only">
                CIPHER
              </span>
            </button>

            <span className="hidden lg:inline text-[14.5px] font-semibold text-[var(--citizen-navy)] truncate devanagari-safe">
              {workspaceTitle}
            </span>
          </>
        )}
      </div>

      {/* Right — Honest Draft Status, Document & Review Actions, Language Selector */}
      <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
        {activeRoute === 'conversation' && draftStatus && (
          <span
            role="status"
            aria-live="polite"
            className={`hidden md:inline-flex items-center gap-1.5 px-2 text-[11.5px] font-medium whitespace-nowrap devanagari-safe ${STATUS_TEXT_CLASS[draftStatus.tone]}`}
          >
            <span
              aria-hidden="true"
              className={`w-1.5 h-1.5 rounded-full shrink-0 ${STATUS_DOT_CLASS[draftStatus.tone]}`}
            />
            <span>{draftStatus.text}</span>
          </span>
        )}

        {activeRoute === 'conversation' && <DocumentAccessControl language={language} />}

        {activeRoute === 'conversation' && showReviewDraft && (
          <button
            type="button"
            disabled={isSendingMessage}
            onClick={(e) => onOpenReviewSurface(e.currentTarget)}
            title={
              isSendingMessage
                ? 'Please wait for CIPHER to finish processing your message.'
                : copy.reviewDraftButton
            }
            className="inline-flex items-center justify-center gap-1.5 px-2.5 sm:px-3 min-w-[40px] min-h-[38px] rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface)] border border-[var(--citizen-border-strong)] hover:border-[var(--citizen-navy)] disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:border-[var(--citizen-border-strong)] text-xs font-semibold text-[var(--citizen-navy)] transition-colors whitespace-nowrap"
          >
            <FileCheck2 className="w-3.5 h-3.5 text-[var(--citizen-brass-text)] shrink-0" aria-hidden="true" />
            <span className="max-[420px]:sr-only devanagari-safe">{copy.reviewDraftButton}</span>
          </button>
        )}

        <div className="relative" ref={langRef}>
          <button
            ref={langBtnRef}
            type="button"
            onClick={() => setLangOpen((prev) => !prev)}
            aria-expanded={langOpen}
            aria-haspopup="listbox"
            aria-label={`${copy.selectLanguage}: ${currentLang.englishLabel}`}
            className="inline-flex items-center justify-center gap-1 sm:gap-1.5 px-2 sm:px-2.5 min-w-[40px] min-h-[38px] rounded-[var(--citizen-radius-md)] bg-transparent hover:bg-[var(--citizen-stone)]/55 text-[var(--citizen-navy)] text-xs font-medium transition-colors"
          >
            <Globe className="w-3.5 h-3.5 text-[var(--citizen-brass-text)] shrink-0" aria-hidden="true" />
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
              aria-label={copy.selectLanguage}
              className="absolute right-0 mt-2 w-48 rounded-[var(--citizen-radius-lg)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border)] shadow-[var(--citizen-panel-shadow)] py-1.5 z-50 citizen-menu-reveal"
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
                    className={`w-full px-3.5 py-2.5 min-h-[42px] flex items-center justify-between text-left text-sm transition-colors ${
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
      </div>
    </header>
  );
};
