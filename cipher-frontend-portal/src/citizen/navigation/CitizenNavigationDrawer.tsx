import React, { useEffect, useId, useRef } from 'react';
import {
  Bell,
  FolderOpen,
  HelpCircle,
  Home,
  LogOut,
  Plus,
  User,
  X,
} from 'lucide-react';
import { CipherLogoMark } from '../../components/BrandMark';
import { LanguageCode } from '../../types/cipher';
import { IconButton } from '../components/ui/IconButton';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { CitizenRouteId, CitizenStaticRouteId } from '../routes';
import { PortalSessionSummary } from '../services/live/portalApiClient';
import { ConversationHistorySection } from './ConversationHistoryList';

interface CitizenNavigationDrawerProps {
  open: boolean;
  activeRoute: CitizenRouteId;
  language: LanguageCode;
  hasNotificationIndicator: boolean;
  notificationAriaLabel: string;
  savedSessions: PortalSessionSummary[];
  activeConversationId: string | null;
  deletingConversationId: string | null;
  intakeConnected: boolean;
  searchOpen: boolean;
  searchQuery: string;
  isAuthenticated: boolean;
  signingOut: boolean;
  onToggleSearch: () => void;
  onChangeSearchQuery: (query: string) => void;
  onClearSearch: () => void;
  onResumeSession: (conversationId: string) => void;
  onRequestDeleteSession: (session: PortalSessionSummary) => void;
  onSignOut: () => void;
  triggerRef: React.RefObject<HTMLButtonElement | null>;
  onClose: () => void;
  onNavigate: (route: CitizenStaticRouteId) => void;
  onNewReport: () => void;
  onLogoClick: () => void;
}

const StaticBrassIndicator: React.FC = () => (
  <span
    aria-hidden="true"
    className="absolute left-0 top-1/2 -translate-y-1/2 w-[2.5px] h-[22px] rounded-full bg-[var(--citizen-brass)]"
  />
);

export const CitizenNavigationDrawer: React.FC<CitizenNavigationDrawerProps> = ({
  open,
  activeRoute,
  language,
  hasNotificationIndicator,
  notificationAriaLabel,
  savedSessions,
  activeConversationId,
  deletingConversationId,
  intakeConnected,
  searchOpen,
  searchQuery,
  isAuthenticated,
  signingOut,
  onToggleSearch,
  onChangeSearchQuery,
  onClearSearch,
  onResumeSession,
  onRequestDeleteSession,
  onSignOut,
  triggerRef,
  onClose,
  onNavigate,
  onNewReport,
  onLogoClick,
}) => {
  const titleId = useId();
  const drawerRef = useRef<HTMLDivElement>(null);
  const closeBtnRef = useRef<HTMLButtonElement>(null);
  const copy = CITIZEN_COPY[language].shell;

  useEffect(() => {
    if (!open) return;
    closeBtnRef.current?.focus();

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onClose();
        return;
      }

      if (e.key === 'Tab' && drawerRef.current) {
        const focusable = Array.from(
          drawerRef.current.querySelectorAll<HTMLElement>(
            'button:not([disabled]), [href], input:not([disabled]), [tabindex]:not([tabindex="-1"])'
          )
        );
        if (focusable.length === 0) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      if (triggerRef.current && document.contains(triggerRef.current)) {
        window.requestAnimationFrame(() => triggerRef.current?.focus());
      }
    };
  }, [onClose, open, triggerRef]);

  if (!open) return null;

  const navItems: {
    id: 'conversation' | 'grievances' | 'updates';
    label: string;
    icon: React.ReactNode;
    ariaLabel?: string;
    showDot?: boolean;
  }[] = [
    {
      id: 'conversation',
      label: copy.homeNav,
      icon: <Home className="w-[18px] h-[18px] shrink-0" aria-hidden="true" />,
    },
    {
      id: 'grievances',
      label: copy.grievancesNav,
      icon: <FolderOpen className="w-[18px] h-[18px] shrink-0" aria-hidden="true" />,
    },
    {
      id: 'updates',
      label: copy.updatesNav,
      icon: <Bell className="w-[18px] h-[18px] shrink-0" aria-hidden="true" />,
      ariaLabel: notificationAriaLabel,
      showDot: hasNotificationIndicator,
    },
  ];

  return (
    <div
      className="lg:hidden fixed inset-0 z-[60] flex bg-[var(--citizen-navy-deep)]/40 citizen-dialog-backdrop"
      onClick={onClose}
    >
      <div
        ref={drawerRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onClick={(e) => e.stopPropagation()}
        className="w-[min(86vw,296px)] h-full flex flex-col bg-[var(--citizen-sidebar)] border-r border-[var(--citizen-border)] shadow-[var(--citizen-panel-shadow)]"
      >
        {/* Region A — Brand & Close */}
        <div className="h-[58px] px-4 flex items-center justify-between gap-2 shrink-0">
          <button
            type="button"
            onClick={() => {
              onClose();
              onLogoClick();
            }}
            aria-label={copy.returnToLandingAria}
            className="flex items-center gap-2 min-h-[44px]"
          >
            <CipherLogoMark size={26} />
            <span
              id={titleId}
              className="font-brand text-base font-extrabold tracking-[0.1em] text-[var(--citizen-navy)]"
            >
              CIPHER
            </span>
          </button>

          <IconButton
            ref={closeBtnRef}
            variant="subtle"
            aria-label={copy.closeMenu}
            onClick={onClose}
          >
            <X className="w-5 h-5" aria-hidden="true" />
          </IconButton>
        </div>

        {/* Primary New Report Action */}
        <div className="px-3.5 pt-1 pb-3 shrink-0">
          <button
            type="button"
            onClick={() => {
              onClose();
              onNewReport();
            }}
            className="w-full min-h-[44px] px-3.5 flex items-center gap-2.5 rounded-[10px] bg-[var(--citizen-navy)] hover:bg-[var(--citizen-navy-hover)] active:bg-[var(--citizen-navy-deep)] text-white text-[13.5px] font-semibold transition-colors duration-[180ms] devanagari-safe"
          >
            <Plus className="w-[18px] h-[18px] text-[var(--citizen-brass-hairline)] shrink-0" aria-hidden="true" />
            <span>{copy.newReport}</span>
          </button>
        </div>

        {/* Region B — Stationary Primary Navigation */}
        <nav aria-label="Mobile navigation" className="px-2.5 pb-2 space-y-1 shrink-0">
          {navItems.map((item) => {
            const isActive =
              activeRoute === item.id ||
              (item.id === 'grievances' && activeRoute === 'case-detail');
            return (
              <button
                key={item.id}
                type="button"
                aria-label={item.ariaLabel}
                aria-current={isActive ? 'page' : undefined}
                onClick={() => {
                  onNavigate(item.id);
                  onClose();
                }}
                className={`relative w-full min-h-[44px] px-3 flex items-center justify-between rounded-[var(--citizen-radius-md)] text-[13.5px] transition-colors duration-[160ms] ${
                  isActive
                    ? 'bg-[var(--citizen-stone)]/90 text-[var(--citizen-navy)] font-semibold'
                    : 'text-[var(--citizen-text-secondary)] hover:bg-[var(--citizen-surface-muted)]/75 hover:text-[var(--citizen-navy)] font-medium'
                }`}
              >
                {isActive && <StaticBrassIndicator />}
                <span className="flex items-center gap-3 min-w-0">
                  {item.icon}
                  <span className="truncate devanagari-safe">{item.label}</span>
                </span>
                {item.showDot && (
                  <span
                    aria-hidden="true"
                    className="w-[6px] h-[6px] rounded-full bg-[var(--citizen-brass)] shrink-0"
                  />
                )}
              </button>
            );
          })}
        </nav>

        {/* Region C — Independent Scrollable Conversation History */}
        <div className="flex-1 min-h-0 flex flex-col">
          <ConversationHistorySection
            sessions={savedSessions}
            language={language}
            activeConversationId={activeConversationId}
            deletingConversationId={deletingConversationId}
            intakeConnected={intakeConnected}
            searchOpen={searchOpen}
            searchQuery={searchQuery}
            resetMenuSignal={open}
            onToggleSearch={onToggleSearch}
            onChangeSearchQuery={onChangeSearchQuery}
            onClearSearch={onClearSearch}
            onSelectSession={(convId) => {
              onResumeSession(convId);
              onClose();
            }}
            onRequestDelete={(sess) => {
              onClose();
              onRequestDeleteSession(sess);
            }}
          />
        </div>

        {/* Region D — Safe-Area Supporting Navigation & Account Footer */}
        <div className="px-3 pt-3 border-t border-[var(--citizen-border)]/80 shrink-0 pb-[calc(0.875rem+env(safe-area-inset-bottom))]">
          <button
            type="button"
            aria-current={activeRoute === 'help' ? 'page' : undefined}
            onClick={() => {
              onNavigate('help');
              onClose();
            }}
            className={`relative w-full min-h-[44px] px-3 flex items-center gap-2.5 rounded-[var(--citizen-radius-md)] text-[13.5px] transition-colors duration-[160ms] ${
              activeRoute === 'help'
                ? 'bg-[var(--citizen-stone)]/90 text-[var(--citizen-navy)] font-semibold'
                : 'text-[var(--citizen-text-secondary)] hover:bg-[var(--citizen-surface-muted)]/75 hover:text-[var(--citizen-navy)] font-medium'
            }`}
          >
            {activeRoute === 'help' && <StaticBrassIndicator />}
            <HelpCircle className="w-[17px] h-[17px] shrink-0" aria-hidden="true" />
            <span className="truncate devanagari-safe">{copy.helpNav}</span>
          </button>

          <div className="my-2 border-t border-[var(--citizen-border)]/70" aria-hidden="true" />

          <div className="flex items-center gap-1">
            <button
              type="button"
              aria-current={activeRoute === 'profile' ? 'page' : undefined}
              onClick={() => {
                onNavigate('profile');
                onClose();
              }}
              className={`relative flex-1 min-w-0 min-h-[44px] px-2 flex items-center justify-center gap-1.5 rounded-[var(--citizen-radius-md)] text-[13px] transition-colors duration-[160ms] ${
                activeRoute === 'profile'
                  ? 'bg-[var(--citizen-stone)]/90 text-[var(--citizen-navy)] font-semibold'
                  : 'text-[var(--citizen-text-secondary)] hover:bg-[var(--citizen-surface-muted)]/75 hover:text-[var(--citizen-navy)] font-medium'
              }`}
            >
              {activeRoute === 'profile' && <StaticBrassIndicator />}
              <User className="w-[17px] h-[17px] shrink-0" aria-hidden="true" />
              <span className="truncate devanagari-safe">{copy.accountNav}</span>
            </button>

            {isAuthenticated && (
              <>
                <span className="h-4 w-px bg-[var(--citizen-border)] shrink-0" aria-hidden="true" />
                <button
                  type="button"
                  disabled={signingOut}
                  onClick={() => {
                    onClose();
                    onSignOut();
                  }}
                  aria-label={signingOut ? copy.signingOutNav : copy.signOutNav}
                  className="flex-1 min-w-0 min-h-[44px] px-2 flex items-center justify-center gap-1.5 rounded-[var(--citizen-radius-md)] text-[13px] font-medium text-[var(--citizen-text-secondary)] hover:bg-[var(--citizen-surface-muted)]/75 hover:text-[var(--citizen-navy)] disabled:opacity-50 disabled:cursor-not-allowed transition-colors duration-[160ms]"
                >
                  <LogOut className="w-[17px] h-[17px] shrink-0" aria-hidden="true" />
                  <span className="truncate devanagari-safe">
                    {signingOut ? copy.signingOutNav : copy.signOutNav}
                  </span>
                </button>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
