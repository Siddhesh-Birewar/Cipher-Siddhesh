import React, { useEffect, useMemo, useRef, useState } from 'react';
import { MoreHorizontal, Search, Trash2, X } from 'lucide-react';
import { LanguageCode } from '../../types/cipher';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { PortalSessionSummary } from '../services/live/portalApiClient';
import {
  deriveSafeConversationTitle,
  filterConversations,
  groupConversationsByDate,
} from './conversationNavigationUtils';

export interface ConversationHistoryListProps {
  sessions: PortalSessionSummary[];
  language: LanguageCode;
  activeConversationId: string | null;
  deletingConversationId: string | null;
  emptyLabel: string;
  isSearching?: boolean;
  resetMenuSignal?: number | boolean;
  onSelectSession: (conversationId: string) => void;
  onRequestDelete: (session: PortalSessionSummary) => void;
}

export interface ConversationHistorySectionProps {
  sessions: PortalSessionSummary[];
  language: LanguageCode;
  activeConversationId: string | null;
  deletingConversationId: string | null;
  intakeConnected: boolean;
  searchOpen: boolean;
  searchQuery: string;
  resetMenuSignal?: number | boolean;
  onToggleSearch: () => void;
  onChangeSearchQuery: (query: string) => void;
  onClearSearch: () => void;
  onSelectSession: (conversationId: string) => void;
  onRequestDelete: (session: PortalSessionSummary) => void;
}

export function isSessionEligibleForDeletion(session: PortalSessionSummary): boolean {
  if (session.grievance_id) return false;
  if (session.session_state === 'SUBMITTED' || session.draft_status === 'SUBMITTED') return false;
  if (
    session.session_state === 'REGISTERING' ||
    session.session_state === 'CONFIRMING' ||
    session.session_state === 'SUBMITTING'
  ) {
    return false;
  }
  return true;
}

export function getConversationDisplayTitle(
  session: PortalSessionSummary,
  fallbackLabel = 'New conversation'
): string {
  return deriveSafeConversationTitle(session, fallbackLabel);
}

/**
 * Shared Region C conversation history section used by both desktop
 * CitizenSidebar and mobile CitizenNavigationDrawer. Keeps the heading and
 * compact search input pinned while only the grouped conversation list scrolls.
 */
export const ConversationHistorySection: React.FC<ConversationHistorySectionProps> = ({
  sessions,
  language,
  activeConversationId,
  deletingConversationId,
  intakeConnected,
  searchOpen,
  searchQuery,
  resetMenuSignal,
  onToggleSearch,
  onChangeSearchQuery,
  onClearSearch,
  onSelectSession,
  onRequestDelete,
}) => {
  const copy = CITIZEN_COPY[language].shell;
  const searchInputRef = useRef<HTMLInputElement>(null);
  const searchToggleRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (searchOpen) {
      window.requestAnimationFrame(() => searchInputRef.current?.focus());
    }
  }, [searchOpen]);

  const trimmedQuery = searchQuery.trim();
  const isSearching = trimmedQuery.length > 0;

  const filteredSessions = useMemo(
    () => filterConversations(sessions, searchQuery, copy.newConversationFallback),
    [sessions, searchQuery, copy.newConversationFallback]
  );

  const emptyLabel = intakeConnected ? copy.noSavedDrafts : copy.conversationsUnavailable;

  const handleSearchKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      if (searchQuery) {
        onClearSearch();
      } else {
        onToggleSearch();
        searchToggleRef.current?.focus();
      }
    }
  };

  return (
    <div className="flex-1 min-h-0 flex flex-col">
      <div className="shrink-0 px-3.5 pt-2.5 pb-1.5 border-t border-[var(--citizen-border)]/75">
        <div className="flex items-center justify-between gap-2 min-h-[28px]">
          <p className="text-[10.5px] font-mono uppercase tracking-[0.12em] text-[var(--citizen-text-muted)] truncate devanagari-safe">
            {copy.conversationsHeading}
          </p>
          <button
            ref={searchToggleRef}
            type="button"
            onClick={onToggleSearch}
            aria-label={copy.searchConversationsAria}
            aria-expanded={searchOpen}
            title={copy.searchConversationsAria}
            className={`inline-flex items-center justify-center w-7 h-7 rounded-[var(--citizen-radius-sm)] transition-colors duration-[160ms] shrink-0 ${
              searchOpen || isSearching
                ? 'bg-[var(--citizen-stone)] text-[var(--citizen-navy)]'
                : 'text-[var(--citizen-text-muted)] hover:bg-[var(--citizen-surface-muted)] hover:text-[var(--citizen-navy)]'
            }`}
          >
            <Search className="w-[14px] h-[14px]" aria-hidden="true" />
          </button>
        </div>

        {searchOpen && (
          <div className="mt-1.5 relative flex items-center">
            <Search
              className="w-3.5 h-3.5 text-[var(--citizen-text-muted)] pointer-events-none absolute left-2.5"
              aria-hidden="true"
            />
            <input
              ref={searchInputRef}
              type="text"
              role="searchbox"
              value={searchQuery}
              onChange={(e) => onChangeSearchQuery(e.target.value)}
              onKeyDown={handleSearchKeyDown}
              placeholder={copy.searchConversationsPlaceholder}
              aria-label={copy.searchConversationsAria}
              className="w-full h-8 pl-8 pr-7 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface)] border border-[var(--citizen-border)] focus:border-[var(--citizen-navy)] text-[12.5px] text-[var(--citizen-navy)] placeholder:text-[var(--citizen-text-muted)] outline-none transition-colors devanagari-safe"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => {
                  onClearSearch();
                  searchInputRef.current?.focus();
                }}
                aria-label={copy.clearSearchAria}
                className="absolute right-1 w-6 h-6 inline-flex items-center justify-center rounded-[5px] text-[var(--citizen-text-muted)] hover:text-[var(--citizen-navy)] hover:bg-[var(--citizen-stone)] transition-colors"
              >
                <X className="w-3.5 h-3.5" aria-hidden="true" />
              </button>
            )}
          </div>
        )}
      </div>

      <div className="flex-1 min-h-0 overflow-y-auto px-2.5 pb-2">
        <ConversationHistoryList
          sessions={filteredSessions}
          language={language}
          activeConversationId={activeConversationId}
          deletingConversationId={deletingConversationId}
          emptyLabel={isSearching ? copy.noMatchingConversations : emptyLabel}
          isSearching={isSearching}
          resetMenuSignal={resetMenuSignal}
          onSelectSession={onSelectSession}
          onRequestDelete={onRequestDelete}
        />

        {isSearching && sessions.length >= 50 && (
          <p className="px-2 pt-2 pb-1 text-[10.5px] text-[var(--citizen-text-muted)] leading-snug devanagari-safe">
            {copy.searchLimitNote}
          </p>
        )}
      </div>
    </div>
  );
};

/**
 * Chronologically grouped saved conversation list shared between desktop
 * CitizenSidebar and mobile CitizenNavigationDrawer. Renders a restrained
 * three-dot contextual menu for eligible unregistered conversations using a
 * fixed viewport-clamped popover so it is never clipped by the scroll container.
 */
export const ConversationHistoryList: React.FC<ConversationHistoryListProps> = ({
  sessions,
  language,
  activeConversationId,
  deletingConversationId,
  emptyLabel,
  resetMenuSignal,
  onSelectSession,
  onRequestDelete,
}) => {
  const copy = CITIZEN_COPY[language].shell;
  const [openMenu, setOpenMenu] = useState<{
    session: PortalSessionSummary;
    top: number;
    left: number;
  } | null>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const triggerBtnRefs = useRef<Map<string, HTMLButtonElement>>(new Map());

  useEffect(() => {
    setOpenMenu(null);
  }, [resetMenuSignal]);

  useEffect(() => {
    if (!openMenu) return;

    const handleOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        const trigger = triggerBtnRefs.current.get(openMenu.session.conversation_id);
        if (trigger && trigger.contains(e.target as Node)) return;
        setOpenMenu(null);
      }
    };

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        e.stopPropagation();
        const convId = openMenu.session.conversation_id;
        setOpenMenu(null);
        triggerBtnRefs.current.get(convId)?.focus();
      }
    };

    const handleScrollOrResize = () => {
      setOpenMenu(null);
    };

    document.addEventListener('mousedown', handleOutside);
    document.addEventListener('keydown', handleKeyDown);
    window.addEventListener('resize', handleScrollOrResize);
    window.addEventListener('scroll', handleScrollOrResize, true);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      document.removeEventListener('keydown', handleKeyDown);
      window.removeEventListener('resize', handleScrollOrResize);
      window.removeEventListener('scroll', handleScrollOrResize, true);
    };
  }, [openMenu]);

  const dateGroups = useMemo(() => groupConversationsByDate(sessions), [sessions]);

  if (sessions.length === 0) {
    return (
      <p className="px-1.5 pt-1 text-[11.5px] text-[var(--citizen-text-muted)] leading-snug devanagari-safe">
        {emptyLabel}
      </p>
    );
  }

  const handleToggleMenu = (
    e: React.MouseEvent<HTMLButtonElement>,
    session: PortalSessionSummary
  ) => {
    e.stopPropagation();
    if (openMenu?.session.conversation_id === session.conversation_id) {
      setOpenMenu(null);
      return;
    }

    const rect = e.currentTarget.getBoundingClientRect();
    const menuWidth = 192;
    const menuHeight = 46;
    const left = Math.max(8, Math.min(window.innerWidth - menuWidth - 8, rect.right - menuWidth));
    const spaceBelow = window.innerHeight - rect.bottom;
    const top = spaceBelow < menuHeight + 12 ? Math.max(8, rect.top - menuHeight - 6) : rect.bottom + 4;
    setOpenMenu({ session, top, left });
  };

  return (
    <div className="space-y-3">
      {dateGroups.map((group) => (
        <section key={group.key} aria-label={copy.dateGroups[group.key]} className="space-y-0.5">
          <h3 className="px-2 pb-0.5 text-[11px] font-medium text-[var(--citizen-text-muted)] devanagari-safe">
            {copy.dateGroups[group.key]}
          </h3>
          <div className="space-y-0.5">
            {group.sessions.map((session) => {
              const isActive = activeConversationId === session.conversation_id;
              const isDeleting = deletingConversationId === session.conversation_id;
              const canDelete = isSessionEligibleForDeletion(session);
              const title = getConversationDisplayTitle(session, copy.newConversationFallback);
              const statusLabel = session.grievance_id
                ? 'Registered'
                : session.session_state === 'PAUSED' || session.draft_status === 'PAUSED'
                ? 'Paused'
                : null;
              const menuOpenForRow = openMenu?.session.conversation_id === session.conversation_id;

              return (
                <div
                  key={session.conversation_id}
                  className={`group relative flex items-center rounded-[var(--citizen-radius-md)] transition-colors duration-[160ms] ${
                    isActive
                      ? 'bg-[var(--citizen-stone)]/90 text-[var(--citizen-navy)]'
                      : 'text-[var(--citizen-text-secondary)] hover:bg-[var(--citizen-surface-muted)]/75 hover:text-[var(--citizen-navy)]'
                  } ${isDeleting ? 'opacity-60' : ''}`}
                >
                  <button
                    type="button"
                    disabled={isDeleting}
                    title={title}
                    onClick={() => onSelectSession(session.conversation_id)}
                    className="flex-1 min-w-0 min-h-[36px] px-2 py-1.5 text-left rounded-[var(--citizen-radius-md)] space-y-0.5 focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--citizen-focus-ring)]"
                  >
                    <span
                      className={`block text-[13px] leading-snug truncate devanagari-safe ${
                        isActive ? 'font-semibold text-[var(--citizen-navy)]' : 'font-normal'
                      }`}
                    >
                      {title}
                    </span>
                    {statusLabel && (
                      <span className="block text-[10.5px] font-medium text-[var(--citizen-text-muted)]">
                        {statusLabel}
                      </span>
                    )}
                  </button>

                  {canDelete && (
                    <button
                      ref={(el) => {
                        if (el) triggerBtnRefs.current.set(session.conversation_id, el);
                        else triggerBtnRefs.current.delete(session.conversation_id);
                      }}
                      type="button"
                      disabled={isDeleting}
                      aria-haspopup="menu"
                      aria-expanded={menuOpenForRow}
                      aria-label={`${copy.conversationActionsAria}: ${title}`}
                      onClick={(e) => handleToggleMenu(e, session)}
                      className={`shrink-0 mr-1 inline-flex items-center justify-center w-7 h-7 rounded-[6px] text-[var(--citizen-text-muted)] hover:text-[var(--citizen-navy)] hover:bg-[var(--citizen-stone)] transition-opacity focus:outline-none focus-visible:opacity-100 focus-visible:ring-2 focus-visible:ring-[var(--citizen-focus-ring)] ${
                        menuOpenForRow
                          ? 'opacity-100 bg-[var(--citizen-stone)] text-[var(--citizen-navy)]'
                          : 'opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 [@media(hover:none)]:opacity-100'
                      }`}
                    >
                      <MoreHorizontal className="w-4 h-4" aria-hidden="true" />
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        </section>
      ))}

      {openMenu && (
        <div
          ref={menuRef}
          role="menu"
          aria-label={`${copy.conversationActionsAria}: ${getConversationDisplayTitle(
            openMenu.session,
            copy.newConversationFallback
          )}`}
          style={{
            position: 'fixed',
            top: openMenu.top,
            left: openMenu.left,
            width: 192,
          }}
          className="z-[90] rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border)] shadow-[var(--citizen-panel-shadow)] p-1 citizen-menu-reveal"
        >
          <button
            type="button"
            role="menuitem"
            onClick={(e) => {
              e.stopPropagation();
              const target = openMenu.session;
              setOpenMenu(null);
              onRequestDelete(target);
            }}
            className="w-full min-h-[38px] px-2.5 py-2 flex items-center gap-2 rounded-[6px] text-xs font-semibold text-[var(--citizen-error-text)] hover:bg-[var(--citizen-error-bg)] transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--citizen-focus-ring)]"
          >
            <Trash2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
            <span className="truncate devanagari-safe">{copy.deleteConversationAction}</span>
          </button>
        </div>
      )}
    </div>
  );
};
