import React, { useEffect, useMemo, useRef } from 'react';
import { motion } from 'motion/react';
import { LanguageCode } from '../../../types/cipher';
import { CITIZEN_EASE_OUT, useCitizenReducedMotion } from '../../components/motion/motionTokens';
import { OperationalStatePanel } from '../../components/OperationalStatePanel';
import { Button } from '../../components/ui/Button';
import { StatusIndicator } from '../../components/ui/StatusIndicator';
import { InlineNotice } from '../../components/ui/Surface';
import { CITIZEN_COPY } from '../../i18n/citizenCopy';
import { deduplicateCaseEvents } from '../caseSelectors';
import { CaseEvent, CaseResourceState } from '../caseTypes';

interface GoldenJourneyProps {
  caseReference: string;
  language: LanguageCode;
  eventsState: CaseResourceState<CaseEvent[]>;
  variant?: 'sidebar' | 'full';
  hasMoreEvents?: boolean;
  loadingMore?: boolean;
  revealedCaseKeysRef?: React.MutableRefObject<Set<string>>;
  onLoadMore?: () => void;
  onRetry?: () => void;
}

function formatEventTimestamp(iso: string, language: LanguageCode): string {
  if (!iso || !iso.trim()) return 'Timestamp unavailable';
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return 'Timestamp unavailable';
  const locale = language === 'hi' ? 'hi-IN' : language === 'mr' ? 'mr-IN' : 'en-IN';
  try {
    return dt.toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' });
  } catch {
    return 'Timestamp unavailable';
  }
}

/**
 * Procedural Golden Journey timeline rendering exclusively genuine backend-confirmed
 * case lifecycle events (`CaseEvent[]`). Remembers rendered event IDs per case so
 * initial reveal plays once (~850ms), genuine new-tail events extend (~450ms),
 * historical pagination inserts statically, reduced motion stays completely static,
 * and unavailable backends remain dormant without synthetic steps or projections.
 */
export const GoldenJourney: React.FC<GoldenJourneyProps> = ({
  caseReference,
  language,
  eventsState,
  variant = 'full',
  hasMoreEvents = false,
  loadingMore = false,
  revealedCaseKeysRef,
  onLoadMore,
  onRetry,
}) => {
  const copy = CITIZEN_COPY[language].cases;
  const reduce = useCitizenReducedMotion();

  const knownCaseRef = useRef<string | null>(null);
  const revealedCaseRef = useRef(
    revealedCaseKeysRef ? revealedCaseKeysRef.current.has(caseReference) : false
  );
  const knownIdsRef = useRef<Set<string>>(new Set());
  const lastTailIdRef = useRef<string | null>(null);

  if (knownCaseRef.current !== caseReference) {
    knownCaseRef.current = caseReference;
    revealedCaseRef.current = revealedCaseKeysRef
      ? revealedCaseKeysRef.current.has(caseReference)
      : false;
    knownIdsRef.current = new Set();
    lastTailIdRef.current = null;
  }

  const loadedEvents = useMemo(() => {
    if (
      eventsState.status === 'available' ||
      eventsState.status === 'refreshing' ||
      eventsState.status === 'stale'
    ) {
      return deduplicateCaseEvents(eventsState.data);
    }
    return null;
  }, [eventsState]);

  const animationPlan = useMemo(() => {
    if (!loadedEvents || loadedEvents.length === 0 || reduce) {
      return { initialReveal: false, newTailIds: new Set<string>() };
    }

    if (!revealedCaseRef.current) {
      return { initialReveal: true, newTailIds: new Set<string>() };
    }

    // Detect genuine new-tail extensions after initial reveal; historical prepends stay static.
    const prevTailId = lastTailIdRef.current;
    const prevTailIdx = prevTailId
      ? loadedEvents.findIndex((ev) => ev.eventId === prevTailId)
      : -1;
    const newTailIds = new Set<string>();
    if (prevTailIdx >= 0 && prevTailIdx < loadedEvents.length - 1) {
      for (let i = prevTailIdx + 1; i < loadedEvents.length; i += 1) {
        if (!knownIdsRef.current.has(loadedEvents[i].eventId)) {
          newTailIds.add(loadedEvents[i].eventId);
        }
      }
    }

    return { initialReveal: false, newTailIds };
  }, [loadedEvents, reduce]);

  useEffect(() => {
    if (!loadedEvents || loadedEvents.length === 0) return;
    revealedCaseRef.current = true;
    revealedCaseKeysRef?.current.add(caseReference);
    loadedEvents.forEach((ev) => knownIdsRef.current.add(ev.eventId));
    lastTailIdRef.current = loadedEvents[loadedEvents.length - 1].eventId;
  }, [caseReference, loadedEvents, revealedCaseKeysRef]);

  return (
    <section aria-labelledby={`golden-journey-heading-${variant}`} className="space-y-4">
      <div className="space-y-1">
        <span className="citizen-eyebrow block text-[10px] devanagari-safe">
          {copy.journey.eyebrow}
        </span>
        <h3
          id={`golden-journey-heading-${variant}`}
          className="font-heading text-base sm:text-lg font-bold text-[var(--citizen-navy)] devanagari-safe"
        >
          {copy.journey.heading}
        </h3>
        <p className="text-xs text-[var(--citizen-text-muted)] devanagari-safe">
          {copy.journey.subtitle}
        </p>
      </div>

      {(eventsState.status === 'idle' || eventsState.status === 'loading') && (
        <OperationalStatePanel
          kind="loading"
          title={copy.journey.loadingTitle}
          description={copy.journey.loadingBody}
        />
      )}

      {eventsState.status === 'unavailable' && (
        <OperationalStatePanel
          kind="unavailable"
          title={copy.journey.unavailableTitle}
          description={eventsState.reason}
        />
      )}

      {eventsState.status === 'unauthenticated' && (
        <OperationalStatePanel
          kind="unauthenticated"
          title={copy.states.unauthenticatedTitle}
          description={eventsState.message}
        />
      )}

      {eventsState.status === 'forbidden' && (
        <OperationalStatePanel
          kind="forbidden"
          title={copy.states.forbiddenTitle}
          description={eventsState.message}
        />
      )}

      {eventsState.status === 'error' && (
        <OperationalStatePanel
          kind="error"
          title={copy.journey.errorTitle}
          description={eventsState.error.message}
          actionLabel={onRetry ? copy.workspace.retryBtn : undefined}
          onAction={onRetry}
        />
      )}

      {eventsState.status === 'empty' && (
        <OperationalStatePanel
          kind="empty"
          title={copy.journey.emptyTitle}
          description={eventsState.message}
        />
      )}

      {loadedEvents !== null && loadedEvents.length > 0 && (
        <div className="space-y-3">
          {eventsState.status === 'stale' && (
            <InlineNotice variant="warning" className="devanagari-safe">
              {eventsState.staleReason}
            </InlineNotice>
          )}

          {hasMoreEvents && onLoadMore && (
            <div>
              <Button
                variant="secondary"
                size="sm"
                disabled={loadingMore}
                onClick={onLoadMore}
                className="devanagari-safe"
              >
                {loadingMore ? copy.journey.loadingMoreBtn : copy.journey.loadOlderBtn}
              </Button>
            </div>
          )}

          <div className="relative pl-6">
            {/* Procedural vertical brass architectural thread */}
            <svg
              aria-hidden="true"
              className="pointer-events-none absolute left-[7px] top-2 bottom-2 w-[2px] h-[calc(100%-1rem)] overflow-visible"
              preserveAspectRatio="none"
              viewBox="0 0 2 100"
            >
              <motion.line
                x1="1"
                y1="0"
                x2="1"
                y2="100"
                stroke="var(--citizen-brass)"
                strokeWidth="1.5"
                vectorEffect="non-scaling-stroke"
                initial={animationPlan.initialReveal ? { pathLength: 0, opacity: 0.4 } : false}
                animate={{ pathLength: 1, opacity: 0.85 }}
                transition={{
                  duration: animationPlan.initialReveal ? 0.85 : 0.45,
                  ease: CITIZEN_EASE_OUT,
                }}
              />
            </svg>

            <ol className="space-y-5">
              {loadedEvents.map((ev, index) => {
                const isLatest = index === loadedEvents.length - 1;
                const isNewTail = animationPlan.newTailIds.has(ev.eventId);
                const animateRow = animationPlan.initialReveal || isNewTail;
                const delay = animationPlan.initialReveal ? Math.min(index * 0.08, 0.48) : 0;
                const duration = animationPlan.initialReveal ? 0.36 : 0.45;

                return (
                  <motion.li
                    key={ev.eventId}
                    initial={animateRow ? { opacity: 0, y: 6 } : false}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: reduce ? 0 : duration, delay, ease: CITIZEN_EASE_OUT }}
                    className="relative"
                  >
                    {/* Brass architectural diamond node */}
                    <span
                      aria-hidden="true"
                      className={`absolute -left-[22px] top-1.5 w-2.5 h-2.5 rotate-45 border transition-colors ${
                        isLatest
                          ? 'bg-[var(--citizen-brass)] border-[var(--citizen-navy)]'
                          : 'bg-[var(--citizen-surface-pure)] border-[var(--citizen-brass)]'
                      }`}
                    />

                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-sm font-semibold text-[var(--citizen-navy)] leading-snug">
                          {ev.title}
                        </p>
                        <StatusIndicator
                          kind={ev.provenance === 'backend_confirmed' ? 'info' : 'local_only'}
                          label={
                            ev.provenance === 'backend_confirmed'
                              ? copy.journey.officialEventBadge
                              : copy.journey.citizenProvidedBadge
                          }
                        />
                      </div>

                      <time
                        dateTime={ev.timestamp}
                        className="block font-mono text-[11px] text-[var(--citizen-text-muted)]"
                      >
                        {formatEventTimestamp(ev.timestamp, language)}
                      </time>

                      {ev.detail && (variant === 'full' || isLatest) && (
                        <p className="text-xs text-[var(--citizen-text-secondary)] leading-relaxed pt-0.5">
                          {ev.detail}
                        </p>
                      )}
                    </div>
                  </motion.li>
                );
              })}
            </ol>
          </div>
        </div>
      )}
    </section>
  );
};
