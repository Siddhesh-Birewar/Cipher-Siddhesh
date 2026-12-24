import React, { useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  Clock,
  Info,
  Scale,
  Sparkles,
} from 'lucide-react';
import type {
  AdminStatusEvent,
  PredictedMilestone,
  ResolutionTimelinePrediction,
} from './adminTypes';

function fmtHours(hours: number | null | undefined): string {
  if (hours == null || !Number.isFinite(hours)) return '—';
  const abs = Math.abs(hours);
  if (abs < 1) return `${Math.round(abs * 60)}m`;
  if (abs < 24) return `${abs.toFixed(1)}h`;
  return `${(abs / 24).toFixed(1)}d`;
}

function fmtDeltaMs(ms: number): string {
  const mins = Math.max(0, Math.round(ms / 60_000));
  if (mins < 60) return `+${mins}m`;
  const hrs = mins / 60;
  if (hrs < 24) {
    const h = Math.floor(hrs);
    const m = mins % 60;
    return m > 0 ? `+${h}h ${m}m` : `+${h}h`;
  }
  const days = Math.floor(hrs / 24);
  const remH = Math.round(hrs % 24);
  return remH > 0 ? `+${days}d ${remH}h` : `+${days}d`;
}

function fmtDateShort(iso: string | null | undefined): string {
  if (!iso) return 'Timestamp unavailable';
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return 'Timestamp unavailable';
  try {
    return dt.toLocaleString('en-IN', {
      day: '2-digit',
      month: 'short',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return 'Timestamp unavailable';
  }
}

function relativeLabel(ms: PredictedMilestone, elapsedHours: number, isTerminal: boolean): string {
  if (ms.status === 'COMPLETED') return 'Done';
  if (isTerminal) return 'Closed';
  if (ms.target_hours == null) return 'Ref';
  const diff = ms.target_hours - elapsedHours;
  if (diff <= 0) return `${fmtHours(Math.abs(diff))} past`;
  return `in ${fmtHours(diff)}`;
}

function sourceBadge(source: PredictedMilestone['source']): {
  label: string;
  cls: string;
} {
  switch (source) {
    case 'ACTUAL':
      return {
        label: 'Actual Event',
        cls: 'bg-emerald-50 text-emerald-800 border-emerald-200',
      };
    case 'MODEL_DERIVED':
      return {
        label: 'ML Estimate',
        cls: 'bg-indigo-50 text-indigo-800 border-indigo-200',
      };
    case 'STATUTORY_REFERENCE':
      return {
        label: 'Statutory Ref',
        cls: 'bg-[#FBF5EA] text-[#7A5B2B] border-[#B38B52]/40',
      };
    default:
      return {
        label: 'Horizon Cap',
        cls: 'bg-slate-100 text-slate-700 border-slate-300',
      };
  }
}

function nodeStyle(ms: PredictedMilestone, selected: boolean): string {
  const ring = selected ? ' ring-4 ring-[#B38B52]/35 scale-110' : '';
  if (ms.status === 'COMPLETED') {
    return `bg-emerald-600 text-white border-emerald-700 shadow-sm${ring}`;
  }
  if (ms.status === 'EXCEEDED_ESTIMATE') {
    return `bg-amber-500 text-white border-amber-600 shadow-sm${ring}`;
  }
  if (ms.source === 'STATUTORY_REFERENCE') {
    return `bg-[#FBF5EA] text-[#7A5B2B] border-[#B38B52] shadow-xs${ring}`;
  }
  if (ms.source === 'MODEL_DERIVED') {
    return `bg-[#17283E] text-white border-[#17283E] shadow-sm${ring}`;
  }
  return `bg-white text-[#17283E] border-[#17283E]/35${ring}`;
}

export interface HorizontalCaseTimelineProps {
  prediction: ResolutionTimelinePrediction;
}

export const HorizontalCaseTimeline: React.FC<HorizontalCaseTimelineProps> = ({
  prediction,
}) => {
  const milestones = prediction.predicted_milestones;
  const defaultIdx = useMemo(() => {
    const firstActive = milestones.findIndex(
      (m) => m.status === 'EXCEEDED_ESTIMATE' || m.status === 'PROJECTED',
    );
    return firstActive >= 0 ? firstActive : Math.max(0, milestones.length - 1);
  }, [milestones]);

  const [selectedIdx, setSelectedIdx] = useState<number>(defaultIdx);
  const safeIdx = Math.min(selectedIdx, Math.max(0, milestones.length - 1));
  const selectedMs = milestones[safeIdx];

  // Progress bar percentage along milestone track based on elapsed hours vs max milestone hours
  const progressPct = useMemo(() => {
    if (prediction.is_terminal) return 100;
    if (milestones.length <= 1) return 0;
    const hoursList = milestones.map((m) => m.target_hours ?? 0);
    const maxH = Math.max(...hoursList, 1);
    const elapsed = Math.max(0, prediction.elapsed_hours);
    if (elapsed >= maxH) return 100;
    // Piecewise linear across milestone slots so the pin sits visually between the exact surrounding nodes
    for (let i = 0; i < hoursList.length - 1; i++) {
      const h0 = hoursList[i];
      const h1 = hoursList[i + 1];
      if (elapsed >= h0 && elapsed <= h1) {
        const slotW = 100 / (hoursList.length - 1);
        const frac = h1 > h0 ? (elapsed - h0) / (h1 - h0) : 0;
        return Math.min(100, Math.max(0, (i + frac) * slotW));
      }
    }
    return Math.min(100, Math.max(0, (elapsed / maxH) * 100));
  }, [milestones, prediction.elapsed_hours, prediction.is_terminal]);

  return (
    <section className="rounded-2xl border border-[#17283E]/12 bg-white p-5 md:p-6 shadow-xs space-y-5">
      {/* Header + Legend */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <CalendarClock className="h-4 w-4 text-[#B38B52]" />
            <h2 className="text-sm font-bold uppercase tracking-wider text-[#17283E]">
              Case Journey &amp; Predicted Resolution Timeline
            </h2>
          </div>
          <p className="mt-1 text-xs text-[#536170]">
            {prediction.is_terminal
              ? `Case closed in ${fmtHours(prediction.actual_resolution_hours)} total elapsed time.`
              : `Elapsed: ${fmtHours(prediction.elapsed_hours)}${
                  prediction.derived_p50_median_hours != null
                    ? ` · Estimated median completion: ${fmtHours(
                        prediction.derived_p50_median_hours,
                      )} (remaining ~${fmtHours(prediction.remaining_median_hours)})`
                    : ''
                }`}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-1.5 text-[10px] font-semibold">
          <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-emerald-800">
            <span className="h-2 w-2 rounded-full bg-emerald-600" /> Actual
          </span>
          <span className="inline-flex items-center gap-1 rounded-full border border-[#B38B52]/40 bg-[#FBF5EA] px-2.5 py-0.5 text-[#7A5B2B]">
            <span className="h-2 w-2 rounded-full bg-[#B38B52]" /> Statutory Ref
          </span>
          <span className="inline-flex items-center gap-1 rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-indigo-800">
            <span className="h-2 w-2 rounded-full bg-[#17283E]" /> ML Estimate
          </span>
          <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-amber-800">
            <span className="h-2 w-2 rounded-full bg-amber-500" /> Past Window
          </span>
        </div>
      </div>

      {/* Horizontal Track + Live NOW Marker */}
      {milestones.length === 0 ? (
        <div className="rounded-xl border border-dashed border-[#D8D1C5] bg-[#FAF9F6] px-4 py-6 text-center text-xs text-[#697586]">
          No timeline milestones were returned for this case yet. Refresh or check the Prediction &amp; SLA tab for details.
        </div>
      ) : (
      <div className="overflow-x-auto pb-2 pt-3">
        <div className="relative min-w-[740px] px-8 pt-6 pb-2">
          {/* Background track aligned strictly between first and last node centers */}
          <div className="relative mx-auto">
            <div className="absolute left-0 right-0 top-[18px] h-1.5 rounded-full bg-[#EAE6DE]" />
            {/* Elapsed gradient progress bar */}
            <div
              className={`absolute left-0 top-[18px] h-1.5 rounded-full transition-all duration-500 ${
                prediction.is_terminal
                  ? 'bg-emerald-500'
                  : 'bg-gradient-to-r from-emerald-500 via-[#17283E] to-[#B38B52]'
              }`}
              style={{ width: `${progressPct}%` }}
            />
            {/* Live "NOW" pin on track */}
            {!prediction.is_terminal && milestones.length > 1 && (
              <div
                className="pointer-events-none absolute -top-6 z-20 -translate-x-1/2 flex flex-col items-center"
                style={{ left: `${progressPct}%` }}
              >
                <span className="whitespace-nowrap rounded-full bg-[#17283E] px-2 py-0.5 font-mono text-[9px] font-bold uppercase tracking-wider text-white shadow">
                  Now · {fmtHours(prediction.elapsed_hours)}
                </span>
                <span className="mt-0.5 h-2.5 w-0.5 bg-[#17283E]" />
              </div>
            )}

            {/* Milestone nodes */}
            <div className="relative z-10 flex items-start justify-between">
              {milestones.map((ms, idx) => {
                const isSelected = idx === safeIdx;
                const rel = relativeLabel(ms, prediction.elapsed_hours, prediction.is_terminal);
                return (
                  <button
                    key={ms.key}
                    type="button"
                    onClick={() => setSelectedIdx(idx)}
                    className="group flex w-[130px] -mx-4 flex-col items-center text-center focus:outline-none"
                  >
                    <div
                      className={`flex h-9 w-9 items-center justify-center rounded-full border-2 text-xs font-bold transition-all ${nodeStyle(
                        ms,
                        isSelected,
                      )}`}
                    >
                      {ms.status === 'COMPLETED' ? (
                        <CheckCircle2 className="h-4 w-4" />
                      ) : ms.status === 'EXCEEDED_ESTIMATE' ? (
                        <AlertTriangle className="h-4 w-4" />
                      ) : ms.source === 'STATUTORY_REFERENCE' ? (
                        <Scale className="h-4 w-4" />
                      ) : ms.source === 'MODEL_DERIVED' ? (
                        <Sparkles className="h-3.5 w-3.5" />
                      ) : (
                        <Clock className="h-4 w-4" />
                      )}
                    </div>

                    <div className="mt-2.5 space-y-1 px-1">
                      <span
                        className={`inline-block rounded-full px-2 py-0.5 font-mono text-[9px] font-bold uppercase ${
                          ms.status === 'COMPLETED'
                            ? 'bg-emerald-50 text-emerald-800'
                            : ms.status === 'EXCEEDED_ESTIMATE'
                              ? 'bg-amber-50 text-amber-800'
                              : 'bg-slate-100 text-[#536170]'
                        }`}
                      >
                        {rel}
                      </span>
                      <p
                        className={`text-[11px] font-semibold leading-tight transition-colors ${
                          isSelected
                            ? 'text-[#17283E]'
                            : 'text-[#17283E]/80 group-hover:text-[#B38B52]'
                        }`}
                      >
                        {ms.label}
                      </p>
                      <p className="font-mono text-[10px] text-[#697586]">
                        {fmtDateShort(ms.timestamp_utc)}
                      </p>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </div>
      )}

      {/* Interactive Selected Milestone Detail Card */}
      {selectedMs && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#17283E]/10 bg-[#F8F7F3] px-4 py-3 text-xs">
          <div className="space-y-1 min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-[#17283E]">{selectedMs.label}</span>
              <span
                className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                  sourceBadge(selectedMs.source).cls
                }`}
              >
                {sourceBadge(selectedMs.source).label}
              </span>
              <span className="font-mono text-[11px] text-[#536170]">
                {selectedMs.target_hours != null ? `+${fmtHours(selectedMs.target_hours)}` : '—'} ·{' '}
                {fmtDateShort(selectedMs.timestamp_utc)}
              </span>
            </div>
            {selectedMs.note && (
              <p className="text-[11px] text-[#536170]">{selectedMs.note}</p>
            )}
          </div>
          <span className="rounded-lg bg-white border border-[#E8E4DC] px-2.5 py-1 font-mono text-[10px] font-semibold uppercase tracking-wide text-[#17283E]">
            {selectedMs.status.replace('_', ' ')}
          </span>
        </div>
      )}

      {prediction.domain_mapping_note && (
        <div className="flex items-start gap-2 rounded-xl border border-[#B38B52]/30 bg-[#FBF5EA]/60 px-3.5 py-2.5 text-xs text-[#5C4319]">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#B38B52]" />
          <span>{prediction.domain_mapping_note}</span>
        </div>
      )}
    </section>
  );
};

export interface VerticalStatusTimelineProps {
  events: AdminStatusEvent[];
  submittedAt: string;
}

export const VerticalStatusTimeline: React.FC<VerticalStatusTimelineProps> = ({
  events,
  submittedAt,
}) => {
  // Preserve backend newest-first order; deduplicate strictly by immutable event ID.
  // Compute stage-to-stage deltas across valid timestamps only, without re-sorting display order.
  const enriched = useMemo(() => {
    const seenIds = new Set<number>();
    const deduped: AdminStatusEvent[] = [];
    for (const ev of events) {
      if (seenIds.has(ev.id)) continue;
      seenIds.add(ev.id);
      deduped.push(ev);
    }

    const validWithMs = deduped
      .map((ev) => {
        const ms = ev.created_at ? new Date(ev.created_at).getTime() : Number.NaN;
        return { ev, ms };
      })
      .filter((x) => !Number.isNaN(x.ms));

    // Oldest -> newest strictly for calculating step numbers and stage-to-stage durations
    const ascValid = [...validWithMs].sort((a, b) => (a.ms !== b.ms ? a.ms - b.ms : a.ev.id - b.ev.id));
    const submittedMs = new Date(submittedAt).getTime();
    const metaById = new Map<number, { step: number; deltaLabel: string }>();
    ascValid.forEach((entry, i) => {
      const prevMs = i > 0 ? ascValid[i - 1].ms : submittedMs;
      const hasValidPrev = !Number.isNaN(prevMs);
      const deltaMs = hasValidPrev ? Math.max(0, entry.ms - prevMs) : 0;
      metaById.set(entry.ev.id, {
        step: i + 1,
        deltaLabel: !hasValidPrev
          ? '—'
          : i === 0 && deltaMs < 60_000
            ? 'Intake'
            : fmtDeltaMs(deltaMs),
      });
    });

    return deduped.map((ev) => {
      const meta = metaById.get(ev.id);
      const tsStatus =
        ev.timestamp_status ??
        (ev.created_at && !Number.isNaN(new Date(ev.created_at).getTime()) ? 'VALID' : 'MISSING');
      return {
        ...ev,
        step: meta ? meta.step : '?',
        deltaLabel: meta ? meta.deltaLabel : '—',
        timestampStatus: tsStatus,
        isTerminal: ['resolved', 'closed'].includes(ev.to_state.toLowerCase()),
        isEscalated: ev.to_state.toLowerCase() === 'escalated',
      };
    });
  }, [events, submittedAt]);

  return (
    <div className="rounded-xl border border-[#17283E]/10 bg-white p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-[#17283E]">
          <Clock className="h-4 w-4 text-[#B38B52]" />
          Case Status Timeline ({events.length})
        </h3>
        <span className="font-mono text-[10px] uppercase tracking-wider text-[#697586]">
          Latest first · with time-between-stages
        </span>
      </div>

      {enriched.length === 0 ? (
        <div className="rounded-xl border border-dashed border-[#D8D2C5] bg-[#F8F7F3] p-5 text-center text-xs text-[#697586]">
          No status transitions recorded yet. Grievance was submitted on{' '}
          <strong>{fmtDateShort(submittedAt)}</strong>.
        </div>
      ) : (
        <ol className="relative ml-3 space-y-3 border-l-2 border-[#B38B52]/35">
          {enriched.map((ev, idx) => (
            <li key={ev.id} className="ml-5">
              <span
                className={`absolute -left-[9px] flex h-4 w-4 items-center justify-center rounded-full border-2 border-white text-[8px] font-bold shadow-xs ${
                  ev.isTerminal
                    ? 'bg-emerald-600 text-white'
                    : ev.isEscalated
                      ? 'bg-rose-600 text-white'
                      : idx === 0
                        ? 'bg-[#17283E] text-white ring-2 ring-[#B38B52]/40'
                        : 'bg-[#B38B52] text-white'
                }`}
              >
                {ev.step}
              </span>
              <div
                className={`rounded-xl border p-3.5 transition ${
                  idx === 0
                    ? 'border-[#17283E]/20 bg-[#F8F7F3] shadow-xs'
                    : 'border-[#EAE6DE] bg-white'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5 text-xs font-semibold text-[#17283E]">
                    {ev.from_state && (
                      <>
                        <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-medium text-[#536170]">
                          {ev.from_state}
                        </span>
                        <ArrowRight className="h-3 w-3 text-[#B38B52]" />
                      </>
                    )}
                    <span
                      className={`rounded px-2 py-0.5 font-mono text-[10px] font-bold uppercase ${
                        ev.isTerminal
                          ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
                          : ev.isEscalated
                            ? 'bg-rose-50 text-rose-800 border border-rose-200'
                            : 'bg-[#17283E] text-white'
                      }`}
                    >
                      {ev.to_state}
                    </span>
                    <span className="rounded-full bg-[#FBF5EA] border border-[#B38B52]/30 px-2 py-0.5 font-mono text-[9px] font-semibold text-[#7A5B2B]">
                      {ev.deltaLabel}
                    </span>
                  </div>
                  <span className="font-mono text-[10px] text-[#697586]">
                    {ev.timestampStatus === 'INVALID'
                      ? 'Invalid timestamp'
                      : ev.timestampStatus === 'MISSING'
                        ? 'Timestamp unavailable'
                        : fmtDateShort(ev.created_at)}
                  </span>
                </div>
                {ev.reason && (
                  <p className="mt-1.5 text-xs leading-relaxed text-[#536170]">{ev.reason}</p>
                )}
              </div>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
};
