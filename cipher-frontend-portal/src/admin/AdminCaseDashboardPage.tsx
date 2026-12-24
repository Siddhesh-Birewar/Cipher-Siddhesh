import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Activity,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Download,
  FileText,
  GitBranch,
  History,
  Lock,
  MessageSquare,
  Printer,
  RefreshCw,
  Scale,
  Shield,
  Sparkles,
  TrendingUp,
  UserCheck,
} from 'lucide-react';
import {
  executeAdminTriageAction,
  fetchAdminCaseDashboard,
  fetchAdminQueue,
  fetchOfficerRecommendations,
  generateCaseAiBrief,
  openAdminCaseSummaryPdf,
} from './adminApi';
import { AdminCommunicateModal } from './AdminCommunicateModal';
import { CaseAiBriefCard } from './CaseAiBriefCard';
import { CaseOperationsPanel } from './CaseOperationsPanel';
import { HorizontalCaseTimeline, VerticalStatusTimeline } from './CaseTimelineSection';
import { CaseWorkflowStrip } from './CaseWorkflowStrip';
import { SiteArchitecturalCanvas } from '../components/SiteArchitecturalCanvas';
import type {
  AdminCaseDashboard,
  AdminPrincipal,
  OfficerRecommendation,
} from './adminTypes';

export interface AdminCaseDashboardPageProps {
  token: string;
  principal: AdminPrincipal;
  grievanceId: string;
  workspaceSlug?: string;
  queueGrievanceIds?: string[];
  backLabel: string;
  onNavigateCase?: (nextGrievanceId: string) => void;
  onBack: () => void;
}

const WORKSPACE_SLUG_TO_DOMAIN: Record<string, string | undefined> = {
  district: undefined,
  cybercrime: 'CYBERCRIME',
  'online-fraud': 'ONLINE_FRAUD',
  'women-safety': 'WOMEN_SAFETY',
  'child-safety': 'CHILD_SAFETY',
};

type TabKey = 'overview' | 'review' | 'duplicates' | 'prediction' | 'activity' | 'operations';

const STATUS_OPTIONS = [
  { value: 'registered', label: 'Registered' },
  { value: 'pending', label: 'Pending Triage' },
  { value: 'triaged', label: 'Triaged' },
  { value: 'in_review', label: 'In Review' },
  { value: 'under_investigation', label: 'Under Investigation' },
  { value: 'clarification_required', label: 'Clarification Required' },
  { value: 'escalated', label: 'Escalated' },
  { value: 'resolved', label: 'Resolved' },
  { value: 'disputed', label: 'Disputed' },
  { value: 'reopened', label: 'Reopened' },
  { value: 'closed', label: 'Closed' },
];

const STATUS_BADGE: Record<string, string> = {
  registered: 'bg-sky-50 text-sky-800 border-sky-200',
  pending: 'bg-slate-50 text-slate-700 border-slate-200',
  triaged: 'bg-indigo-50 text-indigo-800 border-indigo-200',
  in_review: 'bg-amber-50 text-amber-800 border-amber-200',
  under_investigation: 'bg-cyan-50 text-cyan-800 border-cyan-200',
  clarification_required: 'bg-orange-50 text-orange-800 border-orange-200',
  escalated: 'bg-rose-50 text-rose-800 border-rose-200',
  resolved: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  disputed: 'bg-purple-50 text-purple-800 border-purple-200',
  reopened: 'bg-yellow-50 text-yellow-800 border-yellow-200',
  closed: 'bg-slate-100 text-slate-700 border-slate-300',
};

const PRIORITY_BADGE: Record<string, string> = {
  P1: 'bg-rose-50 text-rose-800 border-rose-300',
  P2: 'bg-amber-50 text-amber-800 border-amber-300',
  P3: 'bg-sky-50 text-sky-800 border-sky-200',
  P4: 'bg-slate-100 text-slate-700 border-slate-300',
};

function fmtHours(hours: number | null | undefined): string {
  if (hours == null || !Number.isFinite(hours)) return '—';
  if (hours < 24) return `${hours.toFixed(1)}h`;
  const days = hours / 24;
  return `${days.toFixed(1)}d (${Math.round(hours)}h)`;
}

function fmtPct(prob: number | null | undefined): string {
  if (prob == null || !Number.isFinite(prob)) return '—';
  return `${(prob * 100).toFixed(1)}%`;
}

function fmtDate(iso: string | null | undefined): string {
  if (!iso) return 'Timestamp unavailable';
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return 'Timestamp unavailable';
  try {
    return dt.toLocaleString('en-IN', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return 'Timestamp unavailable';
  }
}

function fmtBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export const AdminCaseDashboardPage: React.FC<AdminCaseDashboardPageProps> = ({
  token,
  principal,
  grievanceId,
  workspaceSlug,
  queueGrievanceIds,
  backLabel,
  onNavigateCase,
  onBack,
}) => {
  const [data, setData] = useState<AdminCaseDashboard | null>(null);
  const [fetchedQueueIds, setFetchedQueueIds] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<TabKey>('overview');
  const [expandedAuditId, setExpandedAuditId] = useState<string | null>(null);

  // Action panel state
  const [actionType, setActionType] = useState<
    'acknowledge_review' | 'assign_admin' | 'update_status' | 'record_note'
  >('acknowledge_review');
  const [newStatus, setNewStatus] = useState('in_review');
  const [assignedOfficer, setAssignedOfficer] = useState('');
  const [assignedDepartment, setAssignedDepartment] = useState('');
  const [reason, setReason] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [printingPdf, setPrintingPdf] = useState(false);
  const [communicateOpen, setCommunicateOpen] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);
  const [generatingBrief, setGeneratingBrief] = useState(false);
  const [generateBriefError, setGenerateBriefError] = useState<string | null>(null);
  const [officerRecs, setOfficerRecs] = useState<OfficerRecommendation[]>([]);
  const [jumpHighlight, setJumpHighlight] = useState(false);
  const tabsSectionRef = useRef<HTMLDivElement | null>(null);
  const jumpTimerRef = useRef<number | null>(null);

  const jumpToTab = useCallback(
    (
      tab: TabKey,
      suggestedAction?: 'acknowledge_review' | 'assign_admin' | 'update_status' | 'record_note',
    ) => {
      setActiveTab(tab);
      if (suggestedAction) {
        const allowAssign = data?.detail.allowed_triage_actions.includes('assign_admin') ?? false;
        const allowMutate = principal.can_mutate && !principal.is_read_only;
        if (allowMutate && (suggestedAction !== 'assign_admin' || allowAssign)) {
          setActionType(suggestedAction);
          setActionError(null);
          setActionSuccess(null);
        }
      }
      setJumpHighlight(true);
      if (jumpTimerRef.current != null) window.clearTimeout(jumpTimerRef.current);
      jumpTimerRef.current = window.setTimeout(() => setJumpHighlight(false), 1600);
      window.requestAnimationFrame(() => {
        tabsSectionRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    },
    [data, principal.can_mutate, principal.is_read_only],
  );

  useEffect(() => {
    return () => {
      if (jumpTimerRef.current != null) window.clearTimeout(jumpTimerRef.current);
    };
  }, []);

  const [loadingMoreActivity, setLoadingMoreActivity] = useState(false);

  const loadOlderActivity = useCallback(async () => {
    const cursor = data?.activity_pagination?.next_cursor;
    if (!cursor || loadingMoreActivity) return;
    setLoadingMoreActivity(true);
    try {
      const more = await fetchAdminCaseDashboard(token, grievanceId, undefined, {
        activityLimit: data?.activity_pagination?.limit ?? 80,
        activityCursor: cursor,
      });
      setData((prev) => {
        if (!prev) return more;
        // Deduplicate strictly by immutable event ID while preserving backend newest-first order.
        const seen = new Set(prev.activity_feed.map((a) => a.id));
        const appended = more.activity_feed.filter((a) => !seen.has(a.id));
        return {
          ...prev,
          activity_feed: [...prev.activity_feed, ...appended],
          activity_pagination: more.activity_pagination ?? null,
        };
      });
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Unable to load older activity.');
    } finally {
      setLoadingMoreActivity(false);
    }
  }, [data?.activity_pagination, loadingMoreActivity, token, grievanceId]);

  const loadDashboard = useCallback(
    (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      fetchAdminCaseDashboard(token, grievanceId, signal)
        .then((res) => {
          setData(res);
          setNewStatus(res.detail.grievance.status);
          setAssignedOfficer(res.detail.grievance.assigned_officer || '');
          setAssignedDepartment(res.detail.grievance.assigned_department || '');
        })
        .catch((err) => {
          if (signal?.aborted) return;
          setError(err instanceof Error ? err.message : 'Unable to load case dashboard.');
        })
        .finally(() => {
          if (!signal?.aborted) setLoading(false);
        });
    },
    [token, grievanceId],
  );

  useEffect(() => {
    setData(null);
    setActiveTab('overview');
    setExpandedAuditId(null);
    setActionType('acknowledge_review');
    setCommunicateOpen(false);
    setReason('');
    setActionError(null);
    setActionSuccess(null);
    if (typeof window !== 'undefined') {
      window.scrollTo({ top: 0, behavior: 'auto' });
    }
    const controller = new AbortController();
    loadDashboard(controller.signal);
    return () => controller.abort();
  }, [grievanceId, loadDashboard]);

  // Fallback queue fetch so Next Grievance arrow works even on direct link or page refresh
  useEffect(() => {
    if (
      queueGrievanceIds &&
      queueGrievanceIds.length > 0 &&
      queueGrievanceIds.includes(grievanceId)
    ) {
      return;
    }
    const controller = new AbortController();
    const dom = workspaceSlug ? WORKSPACE_SLUG_TO_DOMAIN[workspaceSlug] : undefined;
    fetchAdminQueue(
      token,
      { domain: dom, queue_view: 'active', page: 1, page_size: 100 },
      controller.signal,
    )
      .then((res) => {
        if (!controller.signal.aborted) {
          setFetchedQueueIds(res.items.map((i) => i.grievance_id));
        }
      })
      .catch(() => {
        // Non-blocking: case workspace remains usable even if queue nav lookup fails
      });
    return () => controller.abort();
  }, [token, grievanceId, workspaceSlug, queueGrievanceIds]);

  const orderedQueueIds =
    queueGrievanceIds && queueGrievanceIds.includes(grievanceId)
      ? queueGrievanceIds
      : fetchedQueueIds;
  const currentQueueIdx = orderedQueueIds.indexOf(grievanceId);
  const prevGrievanceId =
    currentQueueIdx > 0 ? orderedQueueIds[currentQueueIdx - 1] : null;
  const nextGrievanceId =
    currentQueueIdx >= 0 && currentQueueIdx < orderedQueueIds.length - 1
      ? orderedQueueIds[currentQueueIdx + 1]
      : null;

  async function handleActionSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!data) return;
    if (reason.trim().length < 3) {
      setActionError('Please enter at least 3 characters describing your action or audit reason.');
      return;
    }
    if (
      actionType === 'update_status' &&
      ['resolved', 'closed', 'escalated'].includes(newStatus.toLowerCase()) &&
      !window.confirm(
        `Confirm changing grievance ${grievanceId} status to "${newStatus.toUpperCase()}"? This will be permanently audited.`,
      )
    ) {
      return;
    }
    setSubmitting(true);
    setActionError(null);
    setActionSuccess(null);
    try {
      const resp = await executeAdminTriageAction(token, grievanceId, {
        action: actionType,
        new_status: actionType === 'update_status' ? newStatus : undefined,
        assigned_officer: actionType === 'assign_admin' ? assignedOfficer || '' : undefined,
        assigned_department:
          actionType === 'assign_admin' ? assignedDepartment || undefined : undefined,
        reason: reason.trim(),
      });
      setActionSuccess(resp.message);
      setReason('');
      setNewStatus(resp.status);
      setAssignedOfficer(resp.assigned_officer || '');
      setAssignedDepartment(resp.assigned_department || '');
      setData((prev) =>
        prev
          ? {
              ...prev,
              detail: {
                ...prev.detail,
                grievance: {
                  ...prev.detail.grievance,
                  status: resp.status,
                  human_review_required: resp.human_review_required,
                  assigned_officer: resp.assigned_officer ?? null,
                  assigned_officer_label: resp.assigned_officer_label ?? null,
                  assigned_department: resp.assigned_department ?? null,
                },
              },
            }
          : prev,
      );
      loadDashboard();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Action failed.');
    } finally {
      setSubmitting(false);
    }
  }

  async function handleGenerateAiBrief(
    mode: 'auto' | 'online' | 'offline',
    forceRegenerate: boolean,
  ) {
    setGeneratingBrief(true);
    setGenerateBriefError(null);
    try {
      const res = await generateCaseAiBrief(token, grievanceId, {
        mode,
        force_regenerate: forceRegenerate,
      });
      if (res.status === 'FAILED') {
        setGenerateBriefError(res.error || 'AI brief generation failed.');
      } else {
        loadDashboard();
      }
    } catch (err) {
      setGenerateBriefError(err instanceof Error ? err.message : 'Unable to generate AI brief.');
    } finally {
      setGeneratingBrief(false);
    }
  }

  useEffect(() => {
    if (actionType !== 'assign_admin' || !principal.can_mutate || principal.role === 'auditor') return;
    if (principal.role !== 'admin' && principal.role !== 'district_admin') return;
    const controller = new AbortController();
    fetchOfficerRecommendations(token, grievanceId, controller.signal)
      .then((res) => {
        if (!controller.signal.aborted) setOfficerRecs(res.recommendations || []);
      })
      .catch(() => {
        if (!controller.signal.aborted) setOfficerRecs([]);
      });
    return () => controller.abort();
  }, [token, grievanceId, actionType, principal.can_mutate, principal.role]);

  if (loading && !data) {
    return (
      <div className="relative min-h-screen p-6 md:p-10">
        <SiteArchitecturalCanvas mode="supporting" fixed />
        <div className="relative z-10 max-w-7xl mx-auto space-y-5">
          <button
            onClick={onBack}
            className="inline-flex items-center gap-2 text-xs font-semibold text-[#17283E] hover:text-[#B38B52]"
          >
            <ArrowLeft className="w-4 h-4" /> Back to {backLabel}
          </button>
          <div className="bg-white border border-[#17283E]/10 rounded-xl p-8 space-y-4">
            <div className="h-7 w-72 bg-slate-200 rounded animate-pulse" />
            <div className="h-4 w-96 bg-slate-100 rounded animate-pulse" />
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4 pt-4">
              {[1, 2, 3, 4].map((i) => (
                <div key={i} className="h-24 bg-slate-100 rounded-lg animate-pulse" />
              ))}
            </div>
            <p className="text-xs text-[#17283E]/60 pt-2">
              Loading live grievance details, status timeline, and v2_1 prediction curve...
            </p>
          </div>
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="relative min-h-screen p-6 md:p-10">
        <SiteArchitecturalCanvas mode="supporting" fixed />
        <div className="relative z-10 max-w-3xl mx-auto bg-white border border-rose-200 rounded-xl p-8 space-y-4">
          <button
            onClick={onBack}
            className="inline-flex items-center gap-2 text-xs font-semibold text-[#17283E] hover:text-[#B38B52]"
          >
            <ArrowLeft className="w-4 h-4" /> Back to {backLabel}
          </button>
          <h2 className="text-lg font-serif text-rose-900">Unable to Open Case Dashboard</h2>
          <p className="text-sm text-rose-800">{error || 'Case not found.'}</p>
          <button
            onClick={() => loadDashboard()}
            className="px-4 py-2 rounded-lg bg-[#17283E] text-white text-xs font-semibold hover:bg-[#223956]"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  const {
    detail,
    resolution_prediction: pred,
    predictive_intelligence: pi,
    completeness,
    assignable_admins: assignable,
  } = data;
  const g = detail.grievance;
  const canMutate = principal.can_mutate && !principal.is_read_only;
  const canAssignAdmin =
    canMutate && (principal.role === 'district_admin' || principal.role === 'admin');
  const h168 = pred.horizon_estimates.find((h) => h.horizon_hours === 168);
  const h72 = pred.horizon_estimates.find((h) => h.horizon_hours === 72);
  const h24 = pred.horizon_estimates.find((h) => h.horizon_hours === 24);
  const statusCls =
    STATUS_BADGE[g.status.toLowerCase()] || 'bg-slate-100 text-slate-800 border-slate-300';
  const prioCode = pi?.priority_assessment?.recommended_priority || g.priority || null;
  const prioCls = prioCode
    ? PRIORITY_BADGE[prioCode] || 'bg-slate-100 text-slate-800 border-slate-300'
    : 'bg-slate-50 text-slate-600 border-slate-200';

  return (
    <div className="relative min-h-screen text-[#17283E]">
      <SiteArchitecturalCanvas mode="supporting" fixed />
      {/* Sticky Top Header */}
      <header className="sticky top-0 z-20 bg-[#F8F7F3]/88 backdrop-blur border-b border-[#17283E]/10">
        <div className="max-w-7xl mx-auto px-4 md:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={onBack}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#17283E]/15 bg-white text-xs font-semibold text-[#17283E] hover:border-[#B38B52] hover:text-[#B38B52] transition"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">{backLabel}</span>
            </button>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-sm md:text-base font-bold tracking-tight text-[#17283E]">
                  {g.grievance_id}
                </span>
                <span className="px-2 py-0.5 rounded text-[11px] font-semibold bg-[#17283E]/5 border border-[#17283E]/15">
                  {g.primary_domain || 'UNCLASSIFIED'}
                </span>
                <span className={`px-2 py-0.5 rounded text-[11px] font-semibold border ${statusCls}`}>
                  {g.status_label}
                </span>
                {g.is_emergency && (
                  <span className="px-2 py-0.5 rounded text-[11px] font-semibold bg-rose-600 text-white">
                    Emergency
                  </span>
                )}
                {g.sensitivity_flag && (
                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-semibold bg-rose-50 text-rose-800 border border-rose-200">
                    <Lock className="w-3 h-3" /> Sensitive
                  </span>
                )}
                {g.human_review_required && (
                  <span className="px-2 py-0.5 rounded text-[11px] font-semibold bg-amber-50 text-amber-800 border border-amber-200">
                    Human Review Required
                  </span>
                )}
              </div>
              <p className="text-[11px] text-[#17283E]/65 truncate mt-0.5">
                {g.category} · Submitted {fmtDate(g.created_at)} · Channel: {g.originating_channel} ·{' '}
                {g.assigned_officer_label
                  ? `Assigned: ${g.assigned_officer_label}`
                  : 'Unassigned'}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setCommunicateOpen(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#17283E] bg-[#17283E] text-xs font-semibold text-white hover:bg-[#223956]"
            >
              <MessageSquare className="w-3.5 h-3.5" />
              Communicate
            </button>
            <button
              type="button"
              disabled={printingPdf}
              onClick={() => {
                setPrintingPdf(true);
                void openAdminCaseSummaryPdf(token, grievanceId, false)
                  .catch((e) => setActionError(e instanceof Error ? e.message : 'PDF failed.'))
                  .finally(() => setPrintingPdf(false));
              }}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#B38B52]/40 bg-[#FBF5EA] text-xs font-semibold text-[#7A5B2B] hover:bg-[#F3E7D1] disabled:opacity-60"
            >
              <Printer className="w-3.5 h-3.5" />
              {printingPdf ? 'Generating...' : 'Printable Summary'}
            </button>
            <button
              type="button"
              disabled={printingPdf}
              title="Download A4 PDF Summary"
              onClick={() => {
                setPrintingPdf(true);
                void openAdminCaseSummaryPdf(token, grievanceId, true)
                  .catch((e) => setActionError(e instanceof Error ? e.message : 'PDF failed.'))
                  .finally(() => setPrintingPdf(false));
              }}
              className="inline-flex items-center justify-center p-1.5 rounded-lg border border-[#17283E]/15 bg-white text-[#17283E] hover:bg-slate-50 disabled:opacity-60"
            >
              <Download className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={() => loadDashboard()}
              disabled={loading}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#17283E]/15 bg-white text-xs font-semibold hover:bg-slate-50 disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
          </div>
        </div>
      </header>

      <main className="relative z-10 max-w-7xl mx-auto px-4 md:px-6 py-6 pb-24 space-y-5">
        {/* PHASE 2: AI Case Brief — ALWAYS FIRST (clearly separates AI vs Verified Record) */}
        <CaseAiBriefCard
          detail={detail}
          aiBrief={data.ai_brief}
          predictiveIntel={pi}
          relatedMembers={data.related_incident_members}
          canGenerate={canMutate}
          generating={generatingBrief}
          generateError={generateBriefError}
          onGenerateBrief={(mode, force) => void handleGenerateAiBrief(mode, force)}
          onJumpToTab={jumpToTab}
        />

        {/* Non-blocking 7-stage Guided Handling Workflow */}
        <CaseWorkflowStrip
          detail={detail}
          hasAiBrief={data.ai_brief.available}
          onJumpToTab={(t) => jumpToTab(t)}
        />

        {/* Case Journey & Predicted Resolution Timeline */}
        <HorizontalCaseTimeline prediction={pred} />

        {/* 4 Key KPI Cards */}
        <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-white border border-[#17283E]/10 rounded-xl p-4">
            <p className="text-[10px] uppercase tracking-wider font-semibold text-[#17283E]/55">
              {pred.is_terminal ? 'Actual Resolution Time' : 'Elapsed Time'}
            </p>
            <p className="text-2xl font-serif font-semibold text-[#17283E] mt-1">
              {pred.is_terminal && pred.actual_resolution_hours != null
                ? fmtHours(pred.actual_resolution_hours)
                : fmtHours(pred.elapsed_hours)}
            </p>
            <p className="text-[11px] text-[#17283E]/60 mt-1">
              {pred.is_terminal && pred.resolved_at_utc
                ? `Closed ${fmtDate(pred.resolved_at_utc)}`
                : `Mode: ${pred.mode} · ${detail.status_events.length} status event(s)`}
            </p>
          </div>

          <div className="bg-white border border-[#17283E]/10 rounded-xl p-4">
            <p className="text-[10px] uppercase tracking-wider font-semibold text-[#17283E]/55">
              Predicted Median (P50)
            </p>
            <p className="text-2xl font-serif font-semibold text-[#17283E] mt-1">
              {pred.derived_p50_median_hours != null
                ? fmtHours(pred.derived_p50_median_hours)
                : pred.availability === 'COMPLETED_TERMINAL'
                  ? 'Completed'
                  : pred.availability === 'SAFEGUARDING_RESTRICTED'
                    ? 'Restricted'
                    : 'Withheld'}
            </p>
            <p className="text-[11px] text-[#17283E]/60 mt-1">
              {pred.derived_p25_hours != null
                ? `P25: ${fmtHours(pred.derived_p25_hours)} · P75: ${
                    pred.derived_p75_hours != null ? fmtHours(pred.derived_p75_hours) : '>168h'
                  }`
                : pred.availability === 'SAFEGUARDING_RESTRICTED'
                  ? 'Excluded by safeguarding policy'
                  : pred.remaining_median_hours != null
                    ? `Est. remaining: ${fmtHours(pred.remaining_median_hours)}`
                    : 'No extrapolated date promised'}
            </p>
          </div>

          <div className="bg-white border border-[#17283E]/10 rounded-xl p-4">
            <p className="text-[10px] uppercase tracking-wider font-semibold text-[#17283E]/55">
              7-Day Completion Chance
            </p>
            <p className="text-2xl font-serif font-semibold text-[#17283E] mt-1">
              {h168?.substantive_resolution_prob != null
                ? fmtPct(h168.substantive_resolution_prob)
                : pred.statutory_benchmarks?.police_pendency_all_india_pct != null
                  ? `${pred.statutory_benchmarks.police_pendency_all_india_pct}%`
                  : '—'}
            </p>
            <p className="text-[11px] text-[#17283E]/60 mt-1">
              {h168?.substantive_resolution_prob != null
                ? `24h: ${fmtPct(h24?.substantive_resolution_prob)} · 72h: ${fmtPct(
                    h72?.substantive_resolution_prob,
                  )}`
                : pred.statutory_benchmarks?.police_pendency_all_india_pct != null
                  ? 'NCRB All-India Police Pendency ref.'
                  : 'Outside calibrated survival horizon'}
            </p>
          </div>

          <div className="bg-white border border-[#17283E]/10 rounded-xl p-4">
            <p className="text-[10px] uppercase tracking-wider font-semibold text-[#17283E]/55">
              Priority & SLA Risk
            </p>
            <div className="flex items-center gap-2 mt-1.5">
              <span className={`px-2.5 py-0.5 rounded border text-sm font-bold ${prioCls}`}>
                {prioCode || 'UNASSESSED'}
              </span>
              <span className="text-xs font-semibold text-[#17283E]/80">
                {pi?.sla_risk?.risk_state === 'SLA_UNCONFIGURED' || g.sla_status === 'UNCONFIGURED'
                  ? 'Awaiting SLA target'
                  : pi?.sla_risk?.risk_state === 'NOT_APPLICABLE' || g.sla_status === 'NOT_APPLICABLE'
                    ? 'Closed / N/A'
                    : (pi?.sla_risk?.risk_state || g.sla_status).replace(/_/g, ' ')}
              </span>
            </div>
            <p className="text-[11px] text-[#17283E]/60 mt-1.5">
              {pi?.sla_risk?.risk_state === 'SLA_UNCONFIGURED'
                ? 'No approved department target yet'
                : pi?.priority_assessment?.confidence != null
                  ? `Confidence ${Math.round(pi.priority_assessment.confidence * 100)}%`
                  : 'Rule-engine evaluation'}
            </p>
          </div>
        </section>

        {/* Main 2-Column Workspace */}
        <div
          ref={tabsSectionRef}
          className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start scroll-mt-24"
        >
          {/* Left 8 Columns: Tabbed Deep Case Intelligence */}
          <div className="lg:col-span-8 space-y-4">
            <nav
              className={`flex flex-wrap gap-1.5 bg-white border rounded-xl p-1.5 transition-shadow duration-300 ${
                jumpHighlight
                  ? 'border-[#B38B52] ring-2 ring-[#B38B52]/35 shadow-sm'
                  : 'border-[#17283E]/10'
              }`}
            >
              {(
                [
                  { id: 'overview', label: 'Overview & Timeline', icon: Activity },
                  { id: 'review', label: 'Human Review', icon: Shield },
                  {
                    id: 'duplicates',
                    label: `Related (${Math.max(0, data.related_incident_members.length - (g.duplicate_link ? 1 : 0)) || detail.match_events.length})`,
                    icon: GitBranch,
                  },
                  { id: 'prediction', label: 'Prediction & SLA', icon: TrendingUp },
                  { id: 'activity', label: `Activity (${data.activity_feed.length})`, icon: History },
                  { id: 'operations', label: 'Operations', icon: UserCheck },
                ] as const
              ).map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setActiveTab(id)}
                  className={`flex-1 min-w-[116px] inline-flex items-center justify-center gap-1.5 px-2.5 py-2 rounded-lg text-[11px] font-semibold transition ${
                    activeTab === id
                      ? 'bg-[#17283E] text-white shadow-xs'
                      : 'text-[#17283E]/75 hover:bg-[#F8F7F3]'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  {label}
                </button>
              ))}
            </nav>

            {/* TAB 1: OVERVIEW & TIMELINE */}
            {activeTab === 'overview' && (
              <div className="space-y-4">
                <div className="bg-white border border-[#17283E]/10 rounded-xl p-5 space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold text-[#17283E] flex items-center gap-2">
                      <FileText className="w-4 h-4 text-[#B38B52]" /> Complaint Summary & Narrative
                    </h3>
                    <span className="text-[11px] font-mono text-[#17283E]/55">
                      {g.language} · {detail.taxonomy_version || 'taxonomy v1'}
                    </span>
                  </div>
                  {g.summary && (
                    <p className="text-sm font-medium text-[#17283E] bg-[#F8F7F3] border border-[#17283E]/10 rounded-lg p-3">
                      {g.summary}
                    </p>
                  )}
                  <p className="text-sm text-[#17283E]/85 whitespace-pre-wrap leading-relaxed">
                    {detail.description || 'Narrative masked under identity-protection policy.'}
                  </p>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-3 pt-2 border-t border-[#17283E]/10 text-xs">
                    <div>
                      <span className="text-[#17283E]/55 block">Complainant</span>
                      <span className="font-medium">{detail.citizen_name || 'Protected / N/A'}</span>
                    </div>
                    <div>
                      <span className="text-[#17283E]/55 block">Email (Masked)</span>
                      <span className="font-mono">{detail.citizen_email_masked || 'Protected'}</span>
                    </div>
                    <div>
                      <span className="text-[#17283E]/55 block">Location</span>
                      <span className="font-medium">{g.location || 'Not Provided'}</span>
                    </div>
                    <div>
                      <span className="text-[#17283E]/55 block">Subcategory</span>
                      <span className="font-mono text-[11px]">{g.subcategory_code || '—'}</span>
                    </div>
                  </div>
                </div>

                <VerticalStatusTimeline
                  events={detail.status_events}
                  submittedAt={g.created_at}
                />

                {/* Case Completeness & Readiness Checklist */}
                <div className="bg-white border border-[#17283E]/10 rounded-xl p-5 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold text-[#17283E] flex items-center gap-2">
                      <CheckCircle2 className="w-4 h-4 text-[#B38B52]" /> Case Completeness &
                      Readiness ({completeness.passed_count}/{completeness.total_count})
                    </h3>
                    {completeness.ncrp_readiness_status !== 'NOT_APPLICABLE' && (
                      <span
                        className={`px-2 py-0.5 rounded border text-[11px] font-semibold ${
                          completeness.ncrp_readiness_status === 'READY_FOR_MANUAL_FILING'
                            ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                            : 'bg-amber-50 text-amber-800 border-amber-200'
                        }`}
                      >
                        NCRP:{' '}
                        {completeness.ncrp_readiness_status === 'READY_FOR_MANUAL_FILING'
                          ? 'Ready for Manual Filing'
                          : 'Missing Required Fields'}
                      </span>
                    )}
                  </div>
                  <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-[#17283E] transition-all"
                      style={{ width: `${completeness.score_pct}%` }}
                    />
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 pt-1">
                    {completeness.items.map((ci) => (
                      <div
                        key={ci.key}
                        className={`rounded-lg border p-2.5 text-xs ${
                          ci.passed
                            ? 'bg-emerald-50/40 border-emerald-200'
                            : 'bg-amber-50/40 border-amber-200'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2 font-semibold">
                          <span>{ci.label}</span>
                          <span className={ci.passed ? 'text-emerald-700' : 'text-amber-700'}>
                            {ci.status_label}
                          </span>
                        </div>
                        <p className="text-[11px] text-[#17283E]/65 mt-0.5">{ci.detail}</p>
                      </div>
                    ))}
                  </div>
                  {detail.missing_fields.length > 0 && (
                    <div className="pt-2 border-t border-[#17283E]/10">
                      <span className="text-[11px] font-semibold text-amber-800">
                        AI Missing Fields:{' '}
                      </span>
                      <span className="text-[11px] text-[#17283E]/75">
                        {detail.missing_fields.join(', ')}
                      </span>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* TAB 2: PREDICTION & SLA */}
            {activeTab === 'prediction' && (
              <div className="space-y-4">
                {/* Plain-English Estimate Notice */}
                <div className="bg-[#FBF5EA] border border-[#B38B52]/35 text-[#5C4319] rounded-xl px-4 py-3 text-xs flex items-start gap-2.5">
                  <Sparkles className="w-4 h-4 text-[#B38B52] shrink-0 mt-0.5" />
                  <div>
                    <span className="font-semibold">Estimated Forecast (Not a Guaranteed Deadline): </span>
                    Timelines below are guidance estimates calibrated from benchmark research data.
                    Formal SLA breach tracking activates once department targets are configured.
                  </div>
                </div>

                {/* Horizon Completion Probability Curves */}
                {pred.horizon_estimates.length > 0 && (
                  <div className="bg-white border border-[#17283E]/10 rounded-xl p-5 space-y-4">
                    <h3 className="text-sm font-semibold text-[#17283E]">
                      Estimated Resolution Probability by Horizon
                    </h3>
                    <div className="space-y-3">
                      {pred.horizon_estimates.map((h) => {
                        const pct =
                          h.substantive_resolution_prob != null
                            ? Math.round(h.substantive_resolution_prob * 1000) / 10
                            : null;
                        const overallPct =
                          h.overall_closure_prob != null
                            ? Math.round(h.overall_closure_prob * 1000) / 10
                            : null;
                        return (
                          <div key={h.horizon_hours} className="space-y-1">
                            <div className="flex items-center justify-between text-xs">
                              <span className="font-semibold text-[#17283E]">{h.label}</span>
                              {h.supported && pct != null ? (
                                <span className="font-mono text-[11px] text-[#17283E]/80">
                                  Substantive: <strong>{pct}%</strong>
                                  {overallPct != null ? ` · Any closure: ${overallPct}%` : ''}
                                </span>
                              ) : (
                                <span className="text-[11px] text-[#17283E]/50 italic">
                                  Withheld (exceeds {pred.max_supported_horizon_hours || 168}h
                                  horizon)
                                </span>
                              )}
                            </div>
                            <div className="w-full h-3 bg-slate-100 rounded-full overflow-hidden">
                              {h.supported && pct != null && (
                                <div
                                  className="h-full bg-gradient-to-r from-[#17283E] to-[#B38B52] rounded-full transition-all"
                                  style={{ width: `${Math.min(100, Math.max(0, pct))}%` }}
                                />
                              )}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                {/* Collapsible Technical Model Details (preserves 100% of statistical intelligence) */}
                {(pred.competing_causes.length > 0 ||
                  pred.uncertainty_intervals.length > 0 ||
                  pred.disclosures.length > 0) && (
                  <details className="rounded-xl border border-[#17283E]/12 bg-white">
                    <summary className="cursor-pointer select-none px-5 py-3.5 text-xs font-semibold text-[#17283E] flex items-center justify-between hover:bg-[#F8F7F3] rounded-xl">
                      <span>Technical Model Details &amp; Provenance</span>
                      <span className="font-mono text-[10px] text-[#697586]">
                        {pred.model_version || 'v2_1'} · Expand
                      </span>
                    </summary>
                    <div className="border-t border-[#EAE6DE] p-5 space-y-4">
                      {pred.disclosures.length > 0 && (
                        <div className="rounded-lg bg-[#17283E] text-[#F8F7F3] p-3.5 space-y-1">
                          <p className="font-mono text-[10px] uppercase tracking-wider text-[#E5D4B8]">
                            {pred.source_type}
                          </p>
                          <ul className="text-[11px] text-[#F8F7F3]/85 list-disc pl-4 space-y-0.5">
                            {pred.disclosures.map((d, i) => (
                              <li key={i}>{d}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {pred.competing_causes.length > 0 && (
                        <div className="space-y-2">
                          <h4 className="text-xs font-semibold text-[#17283E]">
                            Competing-Risk Cumulative Incidence (CIF)
                          </h4>
                          <div className="overflow-x-auto">
                            <table className="w-full text-xs">
                              <thead>
                                <tr className="border-b border-[#17283E]/10 text-left text-[#17283E]/60">
                                  <th className="py-2 pr-3 font-semibold">Outcome Cause</th>
                                  <th className="py-2 px-3 font-semibold text-right">24h</th>
                                  <th className="py-2 px-3 font-semibold text-right">72h (3d)</th>
                                  <th className="py-2 pl-3 font-semibold text-right">168h (7d)</th>
                                </tr>
                              </thead>
                              <tbody>
                                {pred.competing_causes.map((c) => (
                                  <tr key={c.cause} className="border-b border-[#17283E]/5">
                                    <td className="py-2 pr-3 font-medium">{c.label}</td>
                                    <td className="py-2 px-3 font-mono text-right">{fmtPct(c.prob_24h)}</td>
                                    <td className="py-2 px-3 font-mono text-right">{fmtPct(c.prob_72h)}</td>
                                    <td className="py-2 pl-3 font-mono text-right font-semibold">
                                      {fmtPct(c.prob_168h)}
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        </div>
                      )}

                      {pred.uncertainty_intervals.length > 0 && (
                        <div className="space-y-2">
                          <h4 className="text-xs font-semibold text-[#17283E]">
                            Calibrated Prediction Intervals
                          </h4>
                          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                            {pred.uncertainty_intervals.map((iv) => (
                              <div
                                key={iv.interval_label}
                                className="rounded-lg border border-[#17283E]/10 bg-[#F8F7F3] p-3 text-xs space-y-1"
                              >
                                <div className="flex items-center justify-between font-semibold">
                                  <span>{iv.interval_label.toUpperCase()}</span>
                                  <span className="text-[10px] font-mono text-[#17283E]/60">
                                    Nominal {Math.round(iv.nominal_coverage * 100)}%
                                  </span>
                                </div>
                                {iv.available ? (
                                  <p className="font-mono text-sm">
                                    {fmtHours(iv.lower_hours)} — {fmtHours(iv.upper_hours)}
                                  </p>
                                ) : (
                                  <p className="text-[11px] text-amber-800">
                                    Suppressed: {iv.unavailable_reason || 'UNAVAILABLE'}
                                  </p>
                                )}
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  </details>
                )}

                {/* NCRB & Statutory Reference Benchmarks */}
                {pred.statutory_benchmarks && (
                  <div className="bg-white border border-[#17283E]/10 rounded-xl p-5 space-y-3">
                    <h3 className="text-sm font-semibold text-[#17283E]">
                      NCRB Regional Priors & Statutory Reference Benchmarks
                    </h3>
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                      <div className="bg-[#F8F7F3] rounded-lg p-3">
                        <span className="text-[#17283E]/55 block">All-India Pendency</span>
                        <span className="font-mono font-semibold text-base">
                          {pred.statutory_benchmarks.police_pendency_all_india_pct != null
                            ? `${pred.statutory_benchmarks.police_pendency_all_india_pct}%`
                            : '—'}
                        </span>
                      </div>
                      <div className="bg-[#F8F7F3] rounded-lg p-3">
                        <span className="text-[#17283E]/55 block">Metro Pendency</span>
                        <span className="font-mono font-semibold text-base">
                          {pred.statutory_benchmarks.police_pendency_metro_pct != null
                            ? `${pred.statutory_benchmarks.police_pendency_metro_pct}%`
                            : '—'}
                        </span>
                      </div>
                      <div className="bg-[#F8F7F3] rounded-lg p-3">
                        <span className="text-[#17283E]/55 block">
                          State ({pred.statutory_benchmarks.matched_state || 'N/A'})
                        </span>
                        <span className="font-mono font-semibold text-base">
                          {pred.statutory_benchmarks.state_police_pendency_pct != null
                            ? `${pred.statutory_benchmarks.state_police_pendency_pct}%`
                            : '—'}
                        </span>
                      </div>
                      <div className="bg-[#F8F7F3] rounded-lg p-3">
                        <span className="text-[#17283E]/55 block">Recovery Rate</span>
                        <span className="font-mono font-semibold text-base">
                          {pred.statutory_benchmarks.recovery_rate_pct != null
                            ? `${pred.statutory_benchmarks.recovery_rate_pct}%`
                            : '—'}
                        </span>
                      </div>
                    </div>
                  </div>
                )}

                {/* Phase 6 Rule-Engine Priority & SLA Risk */}
                {pi && (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="bg-white border border-[#17283E]/10 rounded-xl p-4 space-y-2 text-xs">
                      <div className="flex items-center justify-between">
                        <h4 className="font-semibold text-[#17283E]">Priority Assessment</h4>
                        <span className={`px-2 py-0.5 rounded border font-bold ${prioCls}`}>
                          {pi.priority_assessment.recommended_priority}
                        </span>
                      </div>
                      <p className="text-[#17283E]/80">{pi.priority_assessment.explanation}</p>
                      <p className="text-[11px] text-[#17283E]/55">
                        Distinct affected: {pi.priority_assessment.distinct_affected_grievances} ·
                        Duplicates ignored: {pi.priority_assessment.duplicate_submissions_ignored}
                      </p>
                      <div className="flex flex-wrap gap-1 pt-1">
                        {pi.priority_assessment.reason_codes.map((rc) => (
                          <span
                            key={rc}
                            className="px-1.5 py-0.5 rounded bg-slate-100 text-slate-700 font-mono text-[10px]"
                          >
                            {rc}
                          </span>
                        ))}
                      </div>
                    </div>

                    <div className="bg-white border border-[#17283E]/10 rounded-xl p-4 space-y-2 text-xs">
                      <div className="flex items-center justify-between">
                        <h4 className="font-semibold text-[#17283E]">SLA Risk &amp; Local Baseline</h4>
                        <span className="px-2 py-0.5 rounded bg-slate-100 text-[10px] font-semibold">
                          {pi.sla_risk.risk_state === 'SLA_UNCONFIGURED'
                            ? 'Awaiting SLA target'
                            : pi.sla_risk.risk_state.replace(/_/g, ' ')}
                        </span>
                      </div>
                      <p className="text-[#17283E]/80">{pi.sla_risk.explanation}</p>
                      <div className="pt-2 border-t border-[#17283E]/10 text-[11px] text-[#17283E]/70">
                        <strong>Local Historical Baseline:</strong>{' '}
                        {pi.resolution_time.capability_status === 'INSUFFICIENT_DATA'
                          ? 'Gathering completed cases'
                          : pi.resolution_time.capability_status}{' '}
                        ({pi.resolution_time.sample_size_completed}/
                        {pi.resolution_time.min_required_sample_size} completed)
                      </div>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* TAB 2: HUMAN REVIEW & RESPONSIBLE AI */}
            {activeTab === 'review' && (
              <div className="space-y-4">
                <div
                  className={`rounded-xl border p-5 space-y-3 ${
                    g.human_review_required || g.sensitivity_flag
                      ? 'border-amber-300 bg-amber-50/70'
                      : 'border-emerald-200 bg-emerald-50/40'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold text-[#17283E] flex items-center gap-2">
                      <Shield className="w-4 h-4 text-[#B38B52]" />
                      {g.human_review_required
                        ? 'Mandatory Human Review Active'
                        : 'Human Review Status: Standard / Verified'}
                    </h3>
                    <span className="rounded-full bg-white border border-[#17283E]/15 px-2.5 py-0.5 text-[10px] font-semibold uppercase text-[#17283E]">
                      Precedent Corpus:{' '}
                      {detail.case_memory_status === 'NO_CORPUS_AVAILABLE'
                        ? 'None connected yet'
                        : detail.case_memory_status === 'ACCESS_RESTRICTED'
                          ? 'Restricted scope'
                          : 'Connected'}
                    </span>
                  </div>
                  <p className="text-xs text-[#17283E]/85 leading-relaxed">
                    {g.human_review_required
                      ? 'Automated progression is paused so an authorized officer can inspect sensitivity flags, policy rules, and confidence before taking action. CIPHER never auto-rejects complaints, never closes sensitive cases automatically, and never treats AI outputs as verified legal facts.'
                      : 'No active mandatory hold is blocking administrative review. All AI outputs remain advisory until verified by an authorized officer.'}
                  </p>
                  <div className="grid gap-2.5 sm:grid-cols-3 text-xs pt-1">
                    <div className="rounded-lg bg-white border border-[#E8E4DC] p-3">
                      <span className="text-[#697586] block text-[10px] uppercase font-semibold">
                        Identity Protection
                      </span>
                      <span className="font-semibold text-[#17283E]">
                        {g.identity_hiding ? 'Masking Required' : 'Standard Visibility'}
                      </span>
                    </div>
                    <div className="rounded-lg bg-white border border-[#E8E4DC] p-3">
                      <span className="text-[#697586] block text-[10px] uppercase font-semibold">
                        AI Confidence
                      </span>
                      <span className="font-mono font-semibold text-[#17283E]">
                        {g.ai_confidence != null ? `${Math.round(g.ai_confidence * 100)}%` : 'Not recorded'}
                      </span>
                    </div>
                    <div className="rounded-lg bg-white border border-[#E8E4DC] p-3">
                      <span className="text-[#697586] block text-[10px] uppercase font-semibold">
                        Guardrail Rule
                      </span>
                      <span className="font-semibold text-[#17283E]">
                        {g.policy_reason_code ? g.policy_reason_code.replace(/_/g, ' ') : 'None triggered'}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Dedicated Related Cases (Case Memory) Section */}
                <div className="rounded-xl border border-[#E8E4DC] bg-white p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold text-[#17283E]">Related Cases (Case Memory)</h3>
                    <span className="text-[10px] font-semibold uppercase text-[#697586]">
                      Advisory Historical Similarity Only
                    </span>
                  </div>
                  {detail.case_memory_status === 'ACCESS_RESTRICTED' ? (
                    <p className="text-xs text-[#697586]">
                      Restricted scope — Case Memory details require authorized specialist clearance.
                    </p>
                  ) : detail.case_memory_status === 'NO_CORPUS_AVAILABLE' ? (
                    <p className="text-xs text-[#697586]">
                      No Case Memory corpus is connected for this domain yet.
                    </p>
                  ) : !detail.related_cases || detail.related_cases.length === 0 ? (
                    <p className="text-xs text-[#697586]">
                      No related historical cases retrieved for this execution yet.
                    </p>
                  ) : (
                    <div className="space-y-2">
                      {detail.related_cases.map((rc) => (
                        <div
                          key={rc.case_id}
                          className="rounded-lg border border-[#E8E4DC] bg-[#FAF8F4] p-3 text-xs space-y-1"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-mono font-semibold text-[#17283E]">
                              {rc.source_record_id || rc.case_id}
                            </span>
                            <div className="flex flex-wrap items-center gap-2 text-[10px] font-semibold uppercase text-[#697586]">
                              {rc.domain && <span>{rc.domain}</span>}
                              {rc.subcategory && <span>/ {rc.subcategory}</span>}
                              {rc.jurisdiction && <span>· {rc.jurisdiction}</span>}
                              {rc.similarity_score != null && (
                                <span className="font-mono text-[#17283E]">
                                  {Math.round(rc.similarity_score * 100)}% match
                                </span>
                              )}
                            </div>
                          </div>
                          {rc.summary && (
                            <p className="text-[#17283E]/85 leading-relaxed">{rc.summary}</p>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Policy Decision History */}
                <div className="bg-white border border-[#17283E]/10 rounded-xl p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold text-[#17283E] flex items-center gap-2">
                      <Scale className="w-4 h-4 text-[#B38B52]" /> Policy &amp; Safety Decisions (
                      {detail.policy_history.length})
                    </h3>
                    <span className="rounded-full bg-indigo-50 border border-indigo-200 px-2 py-0.5 text-[10px] font-semibold text-indigo-800">
                      POLICY_ENGINE (AI/OPA)
                    </span>
                  </div>
                  {detail.policy_history.length === 0 ? (
                    <p className="text-xs text-[#697586]">No policy decisions recorded yet.</p>
                  ) : (
                    <div className="space-y-3">
                      {detail.policy_history.map((pd) => (
                        <div
                          key={pd.decision_id}
                          className="rounded-lg border border-[#17283E]/10 bg-[#F8F7F3] p-3.5 text-xs space-y-2"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-semibold text-[#17283E]">
                              {pd.decision.replace(/_/g, ' ')}
                            </span>
                            <span className="font-mono text-[11px] text-[#697586]">
                              {fmtDate(pd.created_at)}
                            </span>
                          </div>
                          {pd.decision_rationale && (
                            <p className="text-[#17283E]/85">{pd.decision_rationale}</p>
                          )}
                          <div className="flex flex-wrap gap-1.5">
                            {pd.reason_codes.map((code) => (
                              <span
                                key={code}
                                className="px-2 py-0.5 rounded bg-white border border-[#17283E]/15 font-mono text-[10px]"
                              >
                                {code}
                              </span>
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Non-Negotiable Responsible AI Guarantees */}
                <div className="rounded-xl border border-[#17283E]/10 bg-[#F8F7F3] p-4 text-[11px] text-[#536170] space-y-1">
                  <p className="font-semibold text-[#17283E]">Responsible AI Guardrails Active</p>
                  <p>
                    No automated rejections · No AI legal liability determinations · No auto-closure
                    of sensitive cases · Category Master enforced · Protected PII masked for
                    non-cleared roles.
                  </p>
                </div>
              </div>
            )}

            {/* TAB 3: DUPLICATE & RELATED INCIDENT WORKSPACE */}
            {activeTab === 'duplicates' && (
              <div className="space-y-4">
                <div className="bg-white border border-[#17283E]/10 rounded-xl p-5 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold text-[#17283E] flex items-center gap-2">
                      <GitBranch className="w-4 h-4 text-[#B38B52]" /> Related Incident Grouping
                    </h3>
                    <span className="rounded-full bg-[#FBF5EA] border border-[#B38B52]/35 px-2.5 py-0.5 text-[10px] font-semibold text-[#7A5B2B]">
                      Human review required before consolidation
                    </span>
                  </div>
                  <p className="text-xs text-[#536170]">
                    Every individual grievance ID, citizen tracking number, status, and notification
                    history is preserved independently. Related complaints are never silently merged
                    or discarded.
                  </p>

                  {g.duplicate_link ? (
                    <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-3.5 text-xs space-y-1">
                      <p className="font-semibold text-amber-900">
                        Root Incident: <span className="font-mono">{g.duplicate_link.root_incident_id}</span>
                      </p>
                      <p className="text-[11px] text-amber-800">
                        Relationship: <strong>{g.duplicate_link.relationship_type.replace(/_/g, ' ')}</strong>
                        {g.duplicate_link.confidence != null
                          ? ` · Confidence ${Math.round(g.duplicate_link.confidence * 100)}%`
                          : ''}
                        {g.duplicate_link.human_approval_status
                          ? ` · Approval: ${g.duplicate_link.human_approval_status}`
                          : ''}
                      </p>
                    </div>
                  ) : (
                    <p className="text-xs text-[#697586] bg-[#F8F7F3] rounded-lg p-3">
                      This grievance is not currently linked to an active root incident cluster.
                    </p>
                  )}

                  {data.related_incident_members.length > 0 && (
                    <div className="overflow-x-auto pt-1">
                      <table className="w-full text-xs">
                        <thead>
                          <tr className="border-b border-[#E8E4DC] text-left text-[#697586]">
                            <th className="py-2 pr-3 font-semibold">Grievance ID</th>
                            <th className="py-2 px-3 font-semibold">Relationship</th>
                            <th className="py-2 px-3 font-semibold">Similarity</th>
                            <th className="py-2 px-3 font-semibold">Status</th>
                            <th className="py-2 pl-3 font-semibold">Submitted</th>
                          </tr>
                        </thead>
                        <tbody>
                          {data.related_incident_members.map((m) => (
                            <tr
                              key={m.grievance_id}
                              className={`border-b border-[#EAE6DE] ${m.is_current ? 'bg-[#FBF5EA]/60 font-semibold' : ''}`}
                            >
                              <td className="py-2 pr-3 font-mono text-[11px]">
                                {m.grievance_id} {m.is_current ? '(current)' : ''}
                              </td>
                              <td className="py-2 px-3">{m.relationship_type.replace(/_/g, ' ')}</td>
                              <td className="py-2 px-3 font-mono">
                                {m.similarity_score != null
                                  ? `${(m.similarity_score * 100).toFixed(1)}%`
                                  : '—'}
                              </td>
                              <td className="py-2 px-3">{m.status}</td>
                              <td className="py-2 pl-3 text-[11px]">{fmtDate(m.created_at)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>

                <div className="bg-white border border-[#17283E]/10 rounded-xl p-5 space-y-3">
                  <h3 className="text-sm font-semibold text-[#17283E]">
                    Duplicate Detection Match Events ({detail.match_events.length})
                  </h3>
                  {detail.match_events.length === 0 ? (
                    <p className="text-xs text-[#697586]">No match events recorded.</p>
                  ) : (
                    <div className="space-y-2.5">
                      {detail.match_events.map((me) => (
                        <div
                          key={me.match_event_id}
                          className="rounded-lg border border-[#EAE6DE] bg-[#F8F7F3] p-3 text-xs space-y-1"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2 font-semibold">
                            <span>
                              {me.relationship_type.replace(/_/g, ' ')} ({me.decision_status})
                            </span>
                            <span className="font-mono text-[11px] text-[#697586]">
                              {fmtDate(me.created_at)}
                            </span>
                          </div>
                          {me.explanation && <p className="text-[#536170]">{me.explanation}</p>}
                          <p className="font-mono text-[10px] text-[#697586]">
                            AI Model: {me.embedding_model || 'N/A'} · Actor: {me.audit_actor || 'AI_SYSTEM'}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* TAB 5: UNIFIED ACTIVITY HISTORY & EVIDENCE */}
            {activeTab === 'activity' && (
              <div className="space-y-4">
                <div className="bg-white border border-[#17283E]/10 rounded-xl p-5 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold text-[#17283E] flex items-center gap-2">
                      <History className="w-4 h-4 text-[#B38B52]" /> Unified Case Activity Feed (
                      {data.activity_feed.length})
                    </h3>
                    <div className="flex items-center gap-1.5 text-[10px] font-semibold">
                      <span className="rounded bg-indigo-50 text-indigo-800 border border-indigo-200 px-2 py-0.5">
                        AI_SYSTEM
                      </span>
                      <span className="rounded bg-emerald-50 text-emerald-800 border border-emerald-200 px-2 py-0.5">
                        HUMAN_ADMIN
                      </span>
                    </div>
                  </div>
                  {data.activity_feed.length === 0 ? (
                    <p className="text-xs text-[#697586]">No activity recorded yet.</p>
                  ) : (
                    <div className="space-y-2">
                      {(() => {
                        // Deduplicate strictly by immutable event ID while preserving backend order.
                        const seen = new Set<string>();
                        return data.activity_feed.filter((a) => {
                          if (seen.has(a.id)) return false;
                          seen.add(a.id);
                          return true;
                        });
                      })().map((act) => (
                        <div
                          key={act.id}
                          className="rounded-lg border border-[#EAE6DE] bg-[#F8F7F3] p-3 text-xs space-y-1"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span
                                className={`rounded border px-1.5 py-0.5 font-mono text-[9px] font-bold uppercase ${
                                  act.actor_kind === 'AI_SYSTEM'
                                    ? 'bg-indigo-50 text-indigo-800 border-indigo-200'
                                    : act.actor_kind === 'HUMAN_ADMIN'
                                      ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                                      : act.actor_kind === 'CITIZEN'
                                        ? 'bg-[#FBF5EA] text-[#7A5B2B] border-[#B38B52]/35'
                                        : 'bg-slate-100 text-slate-700 border-slate-300'
                                }`}
                              >
                                {act.actor_kind}
                              </span>
                              <span className="font-semibold text-[#17283E]">{act.title}</span>
                              {(act.timestamp_status === 'MISSING' || act.timestamp_status === 'INVALID') && (
                                <span className="rounded bg-amber-50 border border-amber-200 px-1.5 py-0.5 font-mono text-[9px] font-semibold text-amber-800">
                                  {act.timestamp_status === 'INVALID' ? 'Invalid timestamp' : 'No timestamp'}
                                </span>
                              )}
                            </div>
                            <span className="font-mono text-[10px] text-[#697586]">
                              {act.timestamp_status === 'INVALID'
                                ? 'Invalid timestamp'
                                : act.timestamp_status === 'MISSING'
                                  ? 'Timestamp unavailable'
                                  : fmtDate(act.timestamp)}
                            </span>
                          </div>
                          {act.summary && <p className="text-[11px] text-[#536170]">{act.summary}</p>}
                          <div className="flex items-center justify-between">
                            <span className="text-[10px] text-[#697586]">
                              Actor: {act.actor_label} · {act.category}
                            </span>
                            {Object.keys(act.metadata || {}).length > 0 && (
                              <button
                                type="button"
                                onClick={() =>
                                  setExpandedAuditId(expandedAuditId === act.id ? null : act.id)
                                }
                                className="text-[10px] font-semibold text-[#B38B52] hover:underline"
                              >
                                {expandedAuditId === act.id ? 'Hide Technical JSON' : 'Technical Details'}
                              </button>
                            )}
                          </div>
                          {expandedAuditId === act.id && (
                            <pre className="mt-2 p-2 rounded bg-[#17283E] text-[#F8F7F3] text-[10px] overflow-x-auto">
                              {JSON.stringify(act.metadata, null, 2)}
                            </pre>
                          )}
                        </div>
                      ))}
                      {data.activity_pagination?.has_more && (
                        <div className="pt-2 flex justify-center">
                          <button
                            type="button"
                            disabled={loadingMoreActivity}
                            onClick={() => void loadOlderActivity()}
                            className="px-4 py-1.5 rounded-lg border border-[#17283E]/20 bg-white text-xs font-semibold text-[#17283E] hover:bg-[#F8F7F3] disabled:opacity-60"
                          >
                            {loadingMoreActivity ? 'Loading older activity…' : 'Load older activity'}
                          </button>
                        </div>
                      )}
                    </div>
                  )}
                </div>

                <div className="bg-white border border-[#17283E]/10 rounded-xl p-5 space-y-3">
                  <h3 className="text-sm font-semibold text-[#17283E]">
                    Evidence Metadata ({detail.evidence.length})
                  </h3>
                  {detail.evidence.length === 0 ? (
                    <p className="text-xs text-[#697586]">No evidence records uploaded.</p>
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="w-full text-xs">
                        <thead>
                          <tr className="border-b border-[#E8E4DC] text-left text-[#697586]">
                            <th className="py-2 pr-3 font-semibold">Filename</th>
                            <th className="py-2 px-3 font-semibold">Type</th>
                            <th className="py-2 px-3 font-semibold">Size</th>
                            <th className="py-2 px-3 font-semibold">Scan</th>
                            <th className="py-2 pl-3 font-semibold">Uploaded</th>
                          </tr>
                        </thead>
                        <tbody>
                          {detail.evidence.map((ev) => (
                            <tr key={ev.evidence_id} className="border-b border-[#EAE6DE]">
                              <td className="py-2 pr-3 font-medium">{ev.original_filename}</td>
                              <td className="py-2 px-3 font-mono text-[11px]">
                                {ev.evidence_type}
                              </td>
                              <td className="py-2 px-3 font-mono">{fmtBytes(ev.file_size)}</td>
                              <td className="py-2 px-3">{ev.malware_scan_status}</td>
                              <td className="py-2 pl-3 text-[11px]">{fmtDate(ev.uploaded_at)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* TAB 6: LAZY-LOADED OPERATIONS (work orders, proposals, executions, action plan) */}
            {activeTab === 'operations' && (
              <CaseOperationsPanel
                token={token}
                grievanceId={grievanceId}
                canMutate={canMutate}
                onChanged={() => loadDashboard()}
              />
            )}
          </div>

          {/* Right 4 Columns: Persistent Authorized Triage Action Panel */}
          <aside className="lg:col-span-4 lg:sticky lg:top-20 space-y-4">
            <div className="bg-white border border-[#17283E]/15 rounded-xl p-5 space-y-4 shadow-xs">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-bold uppercase tracking-wider text-[#17283E] flex items-center gap-1.5">
                  <UserCheck className="w-4 h-4 text-[#B38B52]" /> Authorized Case Actions
                </h3>
              </div>

              {!canMutate ? (
                <p className="text-xs text-[#17283E]/70 bg-[#F8F7F3] rounded-lg p-3">
                  Your account ({principal.role}) has read-only access to this workspace.
                </p>
              ) : (
                <form onSubmit={handleActionSubmit} className="space-y-3">
                  <div
                    className={`grid gap-1.5 ${
                      canAssignAdmin ? 'grid-cols-2' : 'grid-cols-3'
                    }`}
                  >
                    {(
                      [
                        { id: 'acknowledge_review' as const, label: 'Acknowledge' },
                        ...(canAssignAdmin
                          ? [{ id: 'assign_admin' as const, label: 'Assign Admin' }]
                          : []),
                        { id: 'update_status' as const, label: 'Update Status' },
                        { id: 'record_note' as const, label: 'Record Note' },
                      ]
                    ).map((btn) => (
                      <button
                        key={btn.id}
                        type="button"
                        onClick={() => {
                          setActionType(btn.id);
                          setActionError(null);
                          setActionSuccess(null);
                        }}
                        className={`px-2.5 py-2 rounded-lg text-xs font-semibold border transition ${
                          actionType === btn.id
                            ? 'bg-[#17283E] text-white border-[#17283E]'
                            : 'bg-white text-[#17283E] border-[#17283E]/15 hover:bg-[#F8F7F3]'
                        }`}
                      >
                        {btn.label}
                      </button>
                    ))}
                  </div>

                  {canAssignAdmin && actionType === 'assign_admin' && (
                    <div className="space-y-2.5">
                      {officerRecs.length > 0 && (
                        <div className="rounded-lg border border-[#B38B52]/35 bg-[#FBF5EA] p-2.5 text-[10px]">
                          <p className="font-bold uppercase tracking-wider text-[#7A5B2B]">
                            Workload-Aware Recommendation
                          </p>
                          <button
                            type="button"
                            onClick={() => {
                              setAssignedOfficer(officerRecs[0].identity_ref || officerRecs[0].officer_id);
                              if (officerRecs[0].department_code) {
                                setAssignedDepartment(officerRecs[0].department_code);
                              }
                            }}
                            className="mt-1 text-left font-semibold text-[#17283E] underline decoration-[#B38B52] hover:text-[#B38B52]"
                          >
                            {officerRecs[0].display_name} ({officerRecs[0].active_caseload}/{officerRecs[0].capacity_limit})
                          </button>
                          <p className="text-[#5C4319] mt-0.5">{officerRecs[0].reason}</p>
                        </div>
                      )}
                      <div>
                        <label className="block text-[11px] font-semibold text-[#17283E] mb-1">
                          Assign to Grievance Admin / Officer
                        </label>
                        <select
                          value={assignedOfficer}
                          onChange={(e) => setAssignedOfficer(e.target.value)}
                          className="w-full rounded-lg border border-[#17283E]/20 bg-white px-3 py-2 text-xs"
                        >
                          <option value="">Unassigned (clear current assignment)</option>
                          {assignable.admins.map((a) => (
                            <option key={a.identifier} value={a.identifier}>
                              {a.is_domain_match ? '★ ' : ''}
                              {a.display_name} — {a.role}
                            </option>
                          ))}
                        </select>
                      </div>
                      {assignable.departments.length > 0 && (
                        <div>
                          <label className="block text-[11px] font-semibold text-[#17283E] mb-1">
                            Department (Optional)
                          </label>
                          <select
                            value={assignedDepartment}
                            onChange={(e) => setAssignedDepartment(e.target.value)}
                            className="w-full rounded-lg border border-[#17283E]/20 bg-white px-3 py-2 text-xs"
                          >
                            <option value="">Keep / Unset</option>
                            {assignable.departments.map((d) => (
                              <option key={d.value} value={d.value}>
                                {d.label}
                              </option>
                            ))}
                          </select>
                        </div>
                      )}
                    </div>
                  )}

                  {actionType === 'update_status' && (
                    <div>
                      <label className="block text-[11px] font-semibold text-[#17283E] mb-1">
                        New Grievance Status
                      </label>
                      <select
                        value={newStatus}
                        onChange={(e) => setNewStatus(e.target.value)}
                        className="w-full rounded-lg border border-[#17283E]/20 bg-white px-3 py-2 text-xs"
                      >
                        {STATUS_OPTIONS.map((opt) => (
                          <option key={opt.value} value={opt.value}>
                            {opt.label}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}

                  <div>
                    <label className="block text-[11px] font-semibold text-[#17283E] mb-1">
                      Audit Reason / Note
                    </label>
                    <textarea
                      value={reason}
                      onChange={(e) => setReason(e.target.value)}
                      rows={3}
                      placeholder="Describe your review decision, handoff note, or status update..."
                      className="w-full rounded-lg border border-[#17283E]/20 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-[#B38B52]/40"
                    />
                  </div>

                  {actionError && (
                    <p className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-lg p-2">
                      {actionError}
                    </p>
                  )}
                  {actionSuccess && (
                    <p className="text-xs text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-lg p-2">
                      {actionSuccess}
                    </p>
                  )}

                  <button
                    type="submit"
                    disabled={submitting}
                    className="w-full py-2.5 rounded-lg bg-[#17283E] text-white text-xs font-semibold hover:bg-[#223956] disabled:opacity-60 transition"
                  >
                    {submitting ? 'Saving & Recording Audit...' : 'Submit Audited Action'}
                  </button>
                  {!canAssignAdmin && (
                    <p className="text-[10px] text-[#697586] text-center">
                      Assignment restricted to District Admin
                    </p>
                  )}
                </form>
              )}
            </div>
          </aside>
        </div>
      </main>

      <AdminCommunicateModal
        grievanceId={communicateOpen ? grievanceId : null}
        token={token}
        onClose={() => setCommunicateOpen(false)}
        onSent={() => loadDashboard()}
      />

      {onNavigateCase && orderedQueueIds.length > 0 && currentQueueIdx >= 0 && (
        <div
          className="fixed bottom-5 right-5 z-40 flex items-center gap-1.5 rounded-full border border-[#17283E]/15 bg-white/95 p-1.5 shadow-lg backdrop-blur-xs"
          role="navigation"
          aria-label="Queue grievance navigation"
        >
          <button
            type="button"
            disabled={!prevGrievanceId}
            onClick={() => prevGrievanceId && onNavigateCase(prevGrievanceId)}
            title={prevGrievanceId ? `Previous grievance: ${prevGrievanceId}` : 'First grievance in list'}
            aria-label="Previous grievance"
            className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-[#E8E4DC] bg-[#F8F7F3] text-[#17283E] transition hover:border-[#B38B52] hover:bg-white disabled:cursor-not-allowed disabled:opacity-40"
          >
            <ArrowLeft className="h-4 w-4" />
          </button>
          <span className="px-2 font-mono text-[11px] font-semibold text-[#536170] tabular-nums">
            {currentQueueIdx + 1} / {orderedQueueIds.length}
          </span>
          <button
            type="button"
            disabled={!nextGrievanceId}
            onClick={() => nextGrievanceId && onNavigateCase(nextGrievanceId)}
            title={nextGrievanceId ? `Next grievance: ${nextGrievanceId}` : 'Last grievance in list'}
            aria-label="Next grievance"
            className="inline-flex h-9 items-center gap-1.5 rounded-full bg-[#17283E] px-3.5 text-xs font-semibold text-white transition hover:bg-[#223956] disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-600"
          >
            <span>{nextGrievanceId ? 'Next Grievance' : 'End of Queue'}</span>
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      )}
    </div>
  );
};
