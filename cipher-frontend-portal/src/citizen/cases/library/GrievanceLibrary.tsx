import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ArrowRight, PlusCircle, RefreshCw, Search } from 'lucide-react';
import { LanguageCode } from '../../../types/cipher';
import { EditorialArrival } from '../../components/motion/EditorialArrival';
import { OperationalStatePanel } from '../../components/OperationalStatePanel';
import { Button } from '../../components/ui/Button';
import { StatusIndicator } from '../../components/ui/StatusIndicator';
import { InlineNotice, Surface } from '../../components/ui/Surface';
import { useContextualSurface } from '../../contextual/ContextualSurfaceContext';
import { CITIZEN_COPY } from '../../i18n/citizenCopy';
import { CitizenStaticRouteId } from '../../routes';
import { useCitizenDraft } from '../../state/CitizenDraftContext';
import { useCitizenServices } from '../../state/CitizenServicesContext';
import { filterAndSortLoadedSummaries } from '../caseSelectors';
import { CaseLibraryPagination, CaseResourceState, GrievanceSummary } from '../caseTypes';
import { validateGrievanceListPayload } from '../caseValidation';

interface GrievanceLibraryProps {
  language: LanguageCode;
  onNavigate: (route: CitizenStaticRouteId) => void;
  onOpenCase: (referenceId: string) => void;
}

function formatIsoDate(iso: string, language: LanguageCode): string {
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  const locale = language === 'hi' ? 'hi-IN' : language === 'mr' ? 'mr-IN' : 'en-IN';
  try {
    return parsed.toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' });
  } catch {
    return iso;
  }
}

/**
 * Citizen-owned Grievance Library (`My grievances`) supporting all 10 explicit
 * operational states, generation/abort guards, authorization invalidation clearing,
 * local loaded-page search/sort, pagination readiness, and zero synthetic data.
 */
export const GrievanceLibrary: React.FC<GrievanceLibraryProps> = ({
  language,
  onNavigate,
  onOpenCase,
}) => {
  const { services, capabilities } = useCitizenServices();
  const { draft, attachments, isDraftDirty } = useCitizenDraft();
  const { openSurface } = useContextualSurface();
  const copy = CITIZEN_COPY[language];
  const caseCopy = copy.cases;

  const [libraryState, setLibraryState] = useState<CaseResourceState<GrievanceSummary[]>>({
    status: 'idle',
  });
  const [pagination, setPagination] = useState<CaseLibraryPagination>({
    mode: 'unpaged',
    nextCursor: null,
    hasMore: false,
    totalCount: null,
  });
  const [loadingMore, setLoadingMore] = useState(false);
  const [searchText, setSearchText] = useState('');
  const [sortOrder, setSortOrder] = useState<'newest' | 'oldest'>('newest');

  const requestGenRef = useRef(0);
  const abortControllerRef = useRef<AbortController | null>(null);
  const stateRef = useRef(libraryState);
  stateRef.current = libraryState;

  const fetchLibrary = useCallback(
    async (mode: 'initial' | 'refresh' | 'append', cursor?: string | null) => {
      abortControllerRef.current?.abort();
      const controller = new AbortController();
      abortControllerRef.current = controller;
      const gen = ++requestGenRef.current;

      const currentState = stateRef.current;
      const priorData =
        currentState.status === 'available' ||
        currentState.status === 'refreshing' ||
        currentState.status === 'stale'
          ? { data: currentState.data, fetchedAt: currentState.fetchedAt }
          : null;

      if (mode === 'append') {
        setLoadingMore(true);
      } else if (mode === 'refresh' && priorData) {
        setLibraryState({
          status: 'refreshing',
          data: priorData.data,
          fetchedAt: priorData.fetchedAt,
        });
      } else {
        setLibraryState({ status: 'loading' });
      }

      try {
        const res = services.grievances.listPage
          ? await services.grievances.listPage({ cursor: cursor ?? null }, controller.signal)
          : await services.grievances.list(controller.signal);

        if (gen !== requestGenRef.current || controller.signal.aborted) return;

        if (res.ok) {
          const rawItems = Array.isArray(res.data) ? res.data : res.data.items;
          const validated = validateGrievanceListPayload(rawItems);
          if (!validated) {
            setLibraryState({
              status: 'error',
              error: {
                kind: 'malformed_response',
                message: caseCopy.library.malformedResponse,
              },
            });
            setLoadingMore(false);
            return;
          }

          if (!Array.isArray(res.data)) {
            setPagination(res.data.pagination);
          } else {
            setPagination({
              mode: 'unpaged',
              nextCursor: null,
              hasMore: false,
              totalCount: validated.length,
            });
          }

          if (mode === 'append' && priorData) {
            const seen = new Set(priorData.data.map((i) => i.referenceId));
            const merged = [...priorData.data, ...validated.filter((i) => !seen.has(i.referenceId))];
            setLibraryState({
              status: 'available',
              data: merged,
              fetchedAt: new Date().toISOString(),
            });
          } else if (validated.length === 0) {
            setLibraryState({
              status: 'empty',
              message: caseCopy.library.emptyBody,
            });
          } else {
            setLibraryState({
              status: 'available',
              data: validated,
              fetchedAt: new Date().toISOString(),
            });
          }
          setLoadingMore(false);
          return;
        }

        // Authorization invalidation immediately clears any protected records.
        if (res.error.kind === 'unauthenticated') {
          setLibraryState({ status: 'unauthenticated', message: res.error.message });
          setLoadingMore(false);
          return;
        }
        if (res.error.kind === 'forbidden') {
          setLibraryState({ status: 'forbidden', message: res.error.message });
          setLoadingMore(false);
          return;
        }
        if (
          res.error.kind === 'unavailable' ||
          (!capabilities.grievances.available && res.error.kind === 'network')
        ) {
          setLibraryState({ status: 'unavailable', reason: res.error.message });
          setLoadingMore(false);
          return;
        }

        if (priorData) {
          setLibraryState({
            status: 'stale',
            data: priorData.data,
            fetchedAt: priorData.fetchedAt,
            staleReason: caseCopy.library.staleNotice,
            error: res.error,
          });
        } else {
          setLibraryState({ status: 'error', error: res.error });
        }
        setLoadingMore(false);
      } catch {
        if (gen !== requestGenRef.current || controller.signal.aborted) return;
        const unknownError = {
          kind: 'unknown' as const,
          message: caseCopy.library.queryErrorBody,
        };
        if (priorData) {
          setLibraryState({
            status: 'stale',
            data: priorData.data,
            fetchedAt: priorData.fetchedAt,
            staleReason: caseCopy.library.staleNotice,
            error: unknownError,
          });
        } else {
          setLibraryState({ status: 'error', error: unknownError });
        }
        setLoadingMore(false);
      }
    },
    [capabilities.grievances.available, caseCopy.library, services]
  );

  useEffect(() => {
    void fetchLibrary('initial');
    return () => {
      requestGenRef.current += 1;
      abortControllerRef.current?.abort();
    };
  }, [fetchLibrary]);

  const loadedItems = useMemo(() => {
    if (
      libraryState.status === 'available' ||
      libraryState.status === 'refreshing' ||
      libraryState.status === 'stale'
    ) {
      return libraryState.data;
    }
    return null;
  }, [libraryState]);

  const filteredItems = useMemo(() => {
    if (!loadedItems) return [];
    return filterAndSortLoadedSummaries(loadedItems, searchText, sortOrder);
  }, [loadedItems, searchText, sortOrder]);

  const canRefresh = capabilities.grievances.available;

  return (
    <section aria-labelledby="my-grievances-heading" className="max-w-[960px] space-y-8 pb-8">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div className="space-y-1.5">
          <span className="citizen-eyebrow block text-[10.5px] devanagari-safe">
            {caseCopy.library.eyebrow}
          </span>
          <EditorialArrival
            titleId="my-grievances-heading"
            title={copy.pages.grievancesTitle}
            subtitle={copy.pages.grievancesSubtitle}
          />
        </div>
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          {canRefresh && loadedItems !== null && (
            <Button
              variant="secondary"
              size="md"
              disabled={libraryState.status === 'refreshing'}
              onClick={() => void fetchLibrary('refresh')}
              className="devanagari-safe"
            >
              <RefreshCw
                className={`w-4 h-4 text-[var(--citizen-brass-text)] ${
                  libraryState.status === 'refreshing' ? 'animate-spin' : ''
                }`}
                aria-hidden="true"
              />
              <span>
                {libraryState.status === 'refreshing'
                  ? caseCopy.workspace.refreshingBtn
                  : caseCopy.workspace.refreshBtn}
              </span>
            </Button>
          )}
          <Button
            variant="primary"
            size="md"
            onClick={() => onNavigate('conversation')}
            className="devanagari-safe"
          >
            <PlusCircle className="w-4 h-4 text-[var(--citizen-brass-hairline)]" aria-hidden="true" />
            <span>{copy.shell.newReport}</span>
          </Button>
        </div>
      </div>

      {libraryState.status === 'loading' && (
        <OperationalStatePanel
          kind="loading"
          title={caseCopy.library.loadingTitle}
          description={caseCopy.library.loadingBody}
        />
      )}

      {libraryState.status === 'unavailable' && (
        <OperationalStatePanel
          kind="unavailable"
          title={copy.pages.grievancesUnavailableTitle}
          description={copy.pages.grievancesUnavailableBody}
        />
      )}

      {libraryState.status === 'unauthenticated' && (
        <OperationalStatePanel
          kind="unauthenticated"
          title={caseCopy.states.unauthenticatedTitle}
          description={libraryState.message}
        />
      )}

      {libraryState.status === 'forbidden' && (
        <OperationalStatePanel
          kind="forbidden"
          title={caseCopy.states.forbiddenTitle}
          description={libraryState.message}
        />
      )}

      {libraryState.status === 'error' && (
        <OperationalStatePanel
          kind="error"
          title={caseCopy.library.errorTitle}
          description={libraryState.error.message}
          actionLabel={caseCopy.workspace.retryBtn}
          onAction={() => void fetchLibrary('initial')}
        />
      )}

      {libraryState.status === 'empty' && (
        <OperationalStatePanel
          kind="empty"
          title={caseCopy.library.emptyTitle}
          description={libraryState.message}
          actionLabel={copy.shell.newReport}
          onAction={() => onNavigate('conversation')}
        />
      )}

      {loadedItems !== null && (
        <div className="space-y-4">
          {libraryState.status === 'stale' && (
            <InlineNotice variant="warning" className="devanagari-safe">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span>
                  {libraryState.staleReason} ({libraryState.error.message})
                </span>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => void fetchLibrary('refresh')}
                >
                  {caseCopy.workspace.retryBtn}
                </Button>
              </div>
            </InlineNotice>
          )}

          {/* Local Search & Sort Controls — active only for genuinely loaded records */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="relative flex-1 max-w-md">
              <Search
                className="w-4 h-4 text-[var(--citizen-text-muted)] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
                aria-hidden="true"
              />
              <input
                type="search"
                value={searchText}
                onChange={(e) => setSearchText(e.target.value)}
                aria-label={caseCopy.library.searchPlaceholder}
                placeholder={caseCopy.library.searchPlaceholder}
                className="w-full min-h-[44px] pl-9 pr-3.5 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border)] text-sm text-[var(--citizen-text-primary)] placeholder:text-[var(--citizen-text-muted)] focus:outline-none focus:border-[var(--citizen-navy)]"
              />
            </div>

            <div className="flex items-center gap-2 shrink-0">
              <span className="text-xs text-[var(--citizen-text-muted)] devanagari-safe">
                {caseCopy.library.sortLabel}
              </span>
              <div
                role="group"
                aria-label={caseCopy.library.sortLabel}
                className="inline-flex rounded-[var(--citizen-radius-md)] border border-[var(--citizen-border)] bg-[var(--citizen-surface-pure)] p-0.5"
              >
                <button
                  type="button"
                  onClick={() => setSortOrder('newest')}
                  aria-pressed={sortOrder === 'newest'}
                  className={`px-3 min-h-[38px] text-xs font-medium rounded-[calc(var(--citizen-radius-md)-2px)] transition-colors devanagari-safe ${
                    sortOrder === 'newest'
                      ? 'bg-[var(--citizen-navy)] text-white'
                      : 'text-[var(--citizen-text-secondary)] hover:text-[var(--citizen-navy)]'
                  }`}
                >
                  {caseCopy.library.sortNewest}
                </button>
                <button
                  type="button"
                  onClick={() => setSortOrder('oldest')}
                  aria-pressed={sortOrder === 'oldest'}
                  className={`px-3 min-h-[38px] text-xs font-medium rounded-[calc(var(--citizen-radius-md)-2px)] transition-colors devanagari-safe ${
                    sortOrder === 'oldest'
                      ? 'bg-[var(--citizen-navy)] text-white'
                      : 'text-[var(--citizen-text-secondary)] hover:text-[var(--citizen-navy)]'
                  }`}
                >
                  {caseCopy.library.sortOldest}
                </button>
              </div>
            </div>
          </div>

          <p className="text-[11px] text-[var(--citizen-text-muted)] devanagari-safe">
            {caseCopy.library.localFilterScopeNote}
          </p>

          {filteredItems.length === 0 ? (
            <OperationalStatePanel
              kind="empty"
              title={caseCopy.library.noFilterMatchesTitle}
              description={caseCopy.library.noFilterMatchesBody}
              actionLabel={caseCopy.library.clearSearchBtn}
              onAction={() => setSearchText('')}
            />
          ) : (
            <Surface level={1} padding="none" className="divide-y divide-[var(--citizen-border)]">
              {filteredItems.map((item) => (
                <button
                  key={item.referenceId}
                  type="button"
                  onClick={() => onOpenCase(item.referenceId)}
                  className="w-full text-left px-4 sm:px-6 py-4 min-h-[44px] flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-[var(--citizen-canvas)]/70 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-[var(--citizen-navy)]"
                >
                  <div className="min-w-0 space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2.5">
                      <span className="font-mono text-sm sm:text-base font-bold text-[var(--citizen-navy)]">
                        {item.referenceId}
                      </span>
                      <StatusIndicator kind="info" label={item.status} />
                    </div>
                    <p className="text-sm text-[var(--citizen-text-primary)] line-clamp-2">
                      {item.summaryText}
                    </p>
                    <p className="text-xs text-[var(--citizen-text-muted)] devanagari-safe">
                      {item.department || caseCopy.workspace.departmentUndisclosed} ·{' '}
                      {formatIsoDate(item.submittedAt, language)}
                    </p>
                  </div>
                  <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--citizen-navy)] shrink-0 devanagari-safe">
                    <span>{caseCopy.library.openCaseAction}</span>
                    <ArrowRight className="w-3.5 h-3.5 text-[var(--citizen-brass-text)]" aria-hidden="true" />
                  </span>
                </button>
              ))}
            </Surface>
          )}

          {pagination.hasMore && pagination.nextCursor && (
            <div className="pt-2 flex justify-center">
              <Button
                variant="secondary"
                size="md"
                disabled={loadingMore}
                onClick={() => void fetchLibrary('append', pagination.nextCursor)}
                className="devanagari-safe"
              >
                {loadingMore ? caseCopy.library.loadingMoreBtn : caseCopy.library.loadMoreBtn}
              </Button>
            </div>
          )}
        </div>
      )}

      {isDraftDirty && (
        <Surface level={1} padding="md" className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-1">
              <StatusIndicator
                kind="local_only"
                label={caseCopy.library.localDraftBadge}
              />
              <h2 className="font-mono text-base font-bold text-[var(--citizen-navy)] pt-1">
                {draft.localDraftId}
              </h2>
            </div>
            <Button
              variant="secondary"
              size="md"
              onClick={(e) => {
                onNavigate('conversation');
                openSurface('review', e.currentTarget);
              }}
              className="devanagari-safe"
            >
              <span>{caseCopy.library.inspectDraftBtn}</span>
              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
            </Button>
          </div>
          <p className="text-xs text-[var(--citizen-text-secondary)] devanagari-safe">
            {caseCopy.library.localDraftNote} {attachments.length}.
          </p>
        </Surface>
      )}
    </section>
  );
};
