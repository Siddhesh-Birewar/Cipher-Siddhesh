import React from 'react';
import { motion } from 'motion/react';
import {
  Bell,
  FolderOpen,
  HelpCircle,
  Home,
  LogOut,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  User,
} from 'lucide-react';
import { CipherLogoMark } from '../../components/BrandMark';
import { LanguageCode } from '../../types/cipher';
import { CITIZEN_EASE_OUT, useCitizenReducedMotion } from '../components/motion/motionTokens';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { CitizenRouteId, CitizenStaticRouteId } from '../routes';
import { PortalSessionSummary } from '../services/live/portalApiClient';
import { ConversationHistorySection } from './ConversationHistoryList';

interface CitizenSidebarProps {
  activeRoute: CitizenRouteId;
  language: LanguageCode;
  collapsed: boolean;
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
  onToggleCollapse: () => void;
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

export const CitizenSidebar: React.FC<CitizenSidebarProps> = ({
  activeRoute,
  language,
  collapsed,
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
  onToggleCollapse,
  onNavigate,
  onNewReport,
  onLogoClick,
}) => {
  const copy = CITIZEN_COPY[language].shell;
  const reduce = useCitizenReducedMotion();

  const primaryItems: {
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
    <aside
      aria-label="Citizen workspace navigation"
      className={`relative z-10 hidden lg:flex flex-col shrink-0 h-full bg-[var(--citizen-sidebar)] border-r border-[var(--citizen-border)] select-none overflow-hidden ${
        reduce
          ? 'transition-none'
          : 'transition-[width] duration-[320ms] ease-[var(--citizen-ease-out)]'
      } ${collapsed ? 'w-[68px]' : 'w-[256px]'}`}
    >
      {/* Region A — Brand & Collapse Control */}
      <div
        className={`h-[60px] shrink-0 flex items-center ${
          collapsed ? 'justify-center gap-0.5 px-1.5' : 'justify-between gap-2 px-4'
        }`}
      >
        <button
          type="button"
          onClick={onLogoClick}
          aria-label={copy.returnToLandingAria}
          className={`flex items-center min-h-[40px] rounded-[var(--citizen-radius-md)] text-left group min-w-0 ${
            collapsed ? 'justify-center px-0.5' : 'gap-2.5 px-0.5'
          }`}
        >
          <CipherLogoMark
            size={collapsed ? 25 : 30}
            className="shrink-0 transition-transform duration-[160ms] group-hover:scale-[1.03]"
          />
          {!collapsed && (
            <span className="flex flex-col min-w-0 whitespace-nowrap overflow-hidden">
              <span className="font-brand text-[16px] font-extrabold tracking-[0.11em] text-[var(--citizen-navy)] leading-none">
                CIPHER
              </span>
              <span className="mt-1 text-[10px] font-mono uppercase tracking-[0.12em] text-[var(--citizen-text-muted)] devanagari-safe">
                {copy.portalLabel}
              </span>
            </span>
          )}
        </button>

        <button
          type="button"
          onClick={onToggleCollapse}
          aria-label={collapsed ? copy.expandSidebar : copy.collapseSidebar}
          aria-expanded={!collapsed}
          title={collapsed ? copy.expandSidebar : copy.collapseSidebar}
          className={`inline-flex items-center justify-center rounded-[var(--citizen-radius-md)] text-[var(--citizen-text-secondary)] hover:text-[var(--citizen-navy)] hover:bg-[var(--citizen-surface-muted)] transition-colors duration-[160ms] shrink-0 ${
            collapsed ? 'w-7 h-8' : 'w-8 h-8'
          }`}
        >
          {collapsed ? (
            <PanelLeftOpen className="w-4 h-4" aria-hidden="true" />
          ) : (
            <PanelLeftClose className="w-[17px] h-[17px]" aria-hidden="true" />
          )}
        </button>
      </div>

      {/* Primary New Report Action */}
      <div className="px-3.5 pt-2 pb-3 shrink-0">
        {collapsed ? (
          <button
            type="button"
            onClick={onNewReport}
            aria-label={copy.newReport}
            title={copy.newReport}
            className="w-10 h-10 mx-auto flex items-center justify-center rounded-[10px] bg-[var(--citizen-navy)] hover:bg-[var(--citizen-navy-hover)] active:bg-[var(--citizen-navy-deep)] text-white transition-colors duration-[180ms]"
          >
            <Plus className="w-[18px] h-[18px] text-[var(--citizen-brass-hairline)]" aria-hidden="true" />
          </button>
        ) : (
          <button
            type="button"
            onClick={onNewReport}
            className="w-full min-h-[44px] px-3.5 flex items-center gap-2.5 rounded-[10px] bg-[var(--citizen-navy)] hover:bg-[var(--citizen-navy-hover)] active:bg-[var(--citizen-navy-deep)] text-white text-[13.5px] font-semibold transition-colors duration-[180ms] whitespace-nowrap overflow-hidden devanagari-safe"
          >
            <Plus className="w-[18px] h-[18px] text-[var(--citizen-brass-hairline)] shrink-0" aria-hidden="true" />
            <span className="truncate">{copy.newReport}</span>
          </button>
        )}
      </div>

      {/* Region B — Primary Navigation */}
      <nav aria-label="Primary Citizen Navigation" className="px-2.5 pb-2 space-y-1 shrink-0">
        {primaryItems.map((item) => {
          const isActive =
            activeRoute === item.id ||
            (item.id === 'grievances' && activeRoute === 'case-detail');
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onNavigate(item.id)}
              aria-current={isActive ? 'page' : undefined}
              aria-label={collapsed ? item.ariaLabel ?? item.label : item.ariaLabel}
              title={collapsed ? item.label : undefined}
              className={`relative w-full min-h-[42px] flex items-center rounded-[var(--citizen-radius-md)] text-[13.5px] transition-colors duration-[160ms] whitespace-nowrap overflow-hidden ${
                collapsed ? 'justify-center px-0' : 'justify-between px-3'
              } ${
                isActive
                  ? 'bg-[var(--citizen-stone)]/90 text-[var(--citizen-navy)] font-semibold'
                  : 'text-[var(--citizen-text-secondary)] hover:bg-[var(--citizen-surface-muted)]/75 hover:text-[var(--citizen-navy)] font-medium'
              }`}
            >
              {isActive && (
                <motion.span
                  layoutId="citizen-sidebar-primary-indicator"
                  transition={{ duration: reduce ? 0 : 0.21, ease: CITIZEN_EASE_OUT }}
                  aria-hidden="true"
                  className="absolute left-0 top-1/2 -translate-y-1/2 w-[2.5px] h-[24px] rounded-full bg-[var(--citizen-brass)]"
                />
              )}
              <span className="relative flex items-center gap-3 min-w-0">
                <span className="relative inline-flex shrink-0">
                  {item.icon}
                  {collapsed && item.showDot && (
                    <span
                      aria-hidden="true"
                      className="absolute -top-0.5 -right-0.5 w-[6px] h-[6px] rounded-full bg-[var(--citizen-brass)]"
                    />
                  )}
                </span>
                {!collapsed && <span className="truncate devanagari-safe">{item.label}</span>}
              </span>
              {!collapsed && item.showDot && (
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
        {!collapsed && (
          <ConversationHistorySection
            sessions={savedSessions}
            language={language}
            activeConversationId={activeConversationId}
            deletingConversationId={deletingConversationId}
            intakeConnected={intakeConnected}
            searchOpen={searchOpen}
            searchQuery={searchQuery}
            resetMenuSignal={collapsed}
            onToggleSearch={onToggleSearch}
            onChangeSearchQuery={onChangeSearchQuery}
            onClearSearch={onClearSearch}
            onSelectSession={onResumeSession}
            onRequestDelete={onRequestDeleteSession}
          />
        )}
      </div>

      {/* Region D — Supporting Navigation & Account Footer */}
      <div className="px-2.5 py-3 border-t border-[var(--citizen-border)]/80 shrink-0">
        <button
          type="button"
          onClick={() => onNavigate('help')}
          aria-current={activeRoute === 'help' ? 'page' : undefined}
          aria-label={collapsed ? copy.helpNav : undefined}
          title={collapsed ? copy.helpNav : undefined}
          className={`relative w-full min-h-[40px] flex items-center gap-2.5 rounded-[var(--citizen-radius-md)] text-[13px] transition-colors duration-[160ms] whitespace-nowrap overflow-hidden ${
            collapsed ? 'justify-center px-0' : 'px-3'
          } ${
            activeRoute === 'help'
              ? 'bg-[var(--citizen-stone)]/90 text-[var(--citizen-navy)] font-semibold'
              : 'text-[var(--citizen-text-secondary)] hover:bg-[var(--citizen-surface-muted)]/75 hover:text-[var(--citizen-navy)] font-medium'
          }`}
        >
          {activeRoute === 'help' && <StaticBrassIndicator />}
          <HelpCircle className="w-[17px] h-[17px] shrink-0" aria-hidden="true" />
          {!collapsed && <span className="truncate devanagari-safe">{copy.helpNav}</span>}
        </button>

        <div className="my-2 border-t border-[var(--citizen-border)]/70" aria-hidden="true" />

        {collapsed ? (
          <div className="flex flex-col items-center gap-1">
            <button
              type="button"
              onClick={() => onNavigate('profile')}
              aria-current={activeRoute === 'profile' ? 'page' : undefined}
              aria-label={copy.accountNav}
              title={copy.accountNav}
              className={`relative w-10 h-10 flex items-center justify-center rounded-[var(--citizen-radius-md)] transition-colors duration-[160ms] ${
                activeRoute === 'profile'
                  ? 'bg-[var(--citizen-stone)]/90 text-[var(--citizen-navy)]'
                  : 'text-[var(--citizen-text-secondary)] hover:bg-[var(--citizen-surface-muted)]/75 hover:text-[var(--citizen-navy)]'
              }`}
            >
              {activeRoute === 'profile' && <StaticBrassIndicator />}
              <User className="w-[17px] h-[17px] shrink-0" aria-hidden="true" />
            </button>

            {isAuthenticated && (
              <button
                type="button"
                onClick={onSignOut}
                disabled={signingOut}
                aria-label={signingOut ? copy.signingOutNav : copy.signOutNav}
                title={signingOut ? copy.signingOutNav : copy.signOutNav}
                className="w-10 h-10 flex items-center justify-center rounded-[var(--citizen-radius-md)] text-[var(--citizen-text-secondary)] hover:bg-[var(--citizen-surface-muted)]/75 hover:text-[var(--citizen-navy)] disabled:opacity-50 disabled:cursor-not-allowed transition-colors duration-[160ms]"
              >
                <LogOut className="w-[17px] h-[17px] shrink-0" aria-hidden="true" />
              </button>
            )}
          </div>
        ) : (
          <div className="flex items-center gap-1 whitespace-nowrap overflow-hidden">
            <button
              type="button"
              onClick={() => onNavigate('profile')}
              aria-current={activeRoute === 'profile' ? 'page' : undefined}
              className={`relative flex-1 min-w-0 min-h-[40px] px-2 flex items-center justify-center gap-1.5 rounded-[var(--citizen-radius-md)] text-[12.5px] transition-colors duration-[160ms] ${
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
                  onClick={onSignOut}
                  disabled={signingOut}
                  aria-label={signingOut ? copy.signingOutNav : copy.signOutNav}
                  className="flex-1 min-w-0 min-h-[40px] px-2 flex items-center justify-center gap-1.5 rounded-[var(--citizen-radius-md)] text-[12.5px] font-medium text-[var(--citizen-text-secondary)] hover:bg-[var(--citizen-surface-muted)]/75 hover:text-[var(--citizen-navy)] disabled:opacity-50 disabled:cursor-not-allowed transition-colors duration-[160ms]"
                >
                  <LogOut className="w-[17px] h-[17px] shrink-0" aria-hidden="true" />
                  <span className="truncate devanagari-safe">
                    {signingOut ? copy.signingOutNav : copy.signOutNav}
                  </span>
                </button>
              </>
            )}
          </div>
        )}
      </div>
    </aside>
  );
};
