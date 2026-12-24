import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  CheckSquare,
  ChevronLeft,
  ChevronRight,
  GitBranch,
  Home,
  Inbox,
  Lock,
  LogOut,
  MessageSquare,
  PanelLeftClose,
  PanelLeftOpen,
  Printer,
  RefreshCw,
  RotateCcw,
  Search,
  Shield,
  SlidersHorizontal,
} from 'lucide-react';
import { CipherLogoMark } from '../components/BrandMark';
import { SiteArchitecturalCanvas } from '../components/SiteArchitecturalCanvas';
import {
  AdminApiError,
  fetchAdminAnalytics,
  fetchAdminFilterOptions,
  fetchAdminKpis,
  fetchAdminQueue,
  fetchOpsSummary,
  fetchPredictiveSummary,
  openAdminCaseSummaryPdf,
  bulkTriageQueue,
  fetchOperationalReport,
  runSlaEscalationCheck,
} from './adminApi';
import { AdminCommunicateModal } from './AdminCommunicateModal';
import { AdminGovernancePanel } from './AdminGovernancePanel';
import { AdminOpsControls, AdminPredictiveControls } from './AdminOpsGovernancePanels';
import { AdminQuickTriageDrawer } from './AdminQuickTriageDrawer';
import type {
  AdminAnalytics,
  AdminAnalyticsBucket,
  AdminFilterOptions,
  AdminKpis,
  AdminPrincipal,
  AdminQueueItem,
  AdminQueueResponse,
  OpsSummary,
  PredictiveSummary,
} from './adminTypes';

export interface AdminDashboardPageProps {
  token: string;
  principal: AdminPrincipal;
  initialWorkspace?: string;
  onSelectWorkspace?: (slug: string) => void;
  onOpenCase?: (grievanceId: string, orderedIds?: string[]) => void;
  sessionExpired?: boolean;
  onSignOut: (targetDomain?: string) => void;
  onReturnToLanding: () => void;
}

const WORKSPACE_TO_DOMAIN: Record<string, string> = {
  cybercrime: 'CYBERCRIME',
  'online-fraud': 'ONLINE_FRAUD',
  'women-safety': 'WOMEN_SAFETY',
  'child-safety': 'CHILD_SAFETY',
};

const DOMAIN_TO_WORKSPACE: Record<string, string> = {
  CYBERCRIME: 'cybercrime',
  ONLINE_FRAUD: 'online-fraud',
  WOMEN_SAFETY: 'women-safety',
  CHILD_SAFETY: 'child-safety',
};

const DOMAIN_PORTAL_LABELS: Record<string, string> = {
  CYBERCRIME: 'Cybercrime Administrator',
  ONLINE_FRAUD: 'Online Fraud Administrator',
  WOMEN_SAFETY: 'Women Safety Administrator',
  CHILD_SAFETY: 'Child Safety Administrator',
};

const DOMAIN_COLOR: Record<string, string> = {
  CYBERCRIME: '#17283E',
  ONLINE_FRAUD: '#B38B52',
  WOMEN_SAFETY: '#B94B47',
  CHILD_SAFETY: '#7D5D2E',
  UNCLASSIFIED: '#697586',
};

const DOMAIN_DISPLAY: Record<string, string> = {
  CYBERCRIME: 'Cybercrime',
  ONLINE_FRAUD: 'Online Fraud',
  WOMEN_SAFETY: 'Women Safety',
  CHILD_SAFETY: 'Child Safety',
};

function formatQueueDomain(item: AdminQueueItem): string {
  if (item.primary_domain && DOMAIN_DISPLAY[item.primary_domain]) {
    return DOMAIN_DISPLAY[item.primary_domain];
  }
  if (item.primary_domain) {
    return item.primary_domain.replace(/_/g, ' ');
  }
  return item.category || 'Pending Review';
}

function formatDuplicateChip(relType: string): string {
  const norm = relType.trim().toUpperCase();
  if (norm === 'DUPLICATE_SUBMISSION') return 'Duplicate Submission';
  if (norm === 'SAME_INCIDENT' || norm === 'RELATED_INCIDENT') return 'Related Incident';
  return norm.replace(/_/g, ' ');
}

function formatPolicyChip(decision?: string): string {
  if (!decision) return 'Not assessed';
  const map: Record<string, string> = {
    APPROVED: 'Approved',
    HUMAN_REVIEW_REQUIRED: 'Human Review Required',
    DENIED: 'Denied',
    POLICY_EVALUATION_FAILED: 'Policy Check Pending',
    UNCONFIGURED_POLICY: 'Not Configured',
  };
  return map[decision] || decision.replace(/_/g, ' ');
}

function formatQueueSla(item: AdminQueueItem): string {
  const st = item.status.trim().toLowerCase();
  const isTerminal = st === 'resolved' || st === 'closed';
  if (item.sla_status === 'UNCONFIGURED' || item.sla_status === 'NOT_APPLICABLE') {
    return isTerminal ? 'Closed / Not Applicable' : 'SLA Not Configured';
  }
  if (item.sla_status === 'ON_TRACK') return 'On Track';
  if (item.sla_status === 'AT_RISK') return 'At Risk';
  if (item.sla_status === 'BREACHED') return 'Breached';
  return item.sla_status;
}

const AnalyticsBars: React.FC<{
  title: string;
  subtitle: string;
  items: AdminAnalyticsBucket[];
  total: number;
  activeKey?: string;
  onToggle?: (key: string) => void;
  colorFn?: (key: string) => string;
}> = ({ title, subtitle, items, total, activeKey, onToggle, colorFn }) => {
  const max = items.reduce((m, i) => Math.max(m, i.count), 0);
  return (
    <div className="rounded-xl border border-[#E8E4DC] bg-white p-4">
      <h3 className="font-brand text-sm font-semibold text-[#17283E]">{title}</h3>
      <p className="text-[11px] text-[#697586]">{subtitle}</p>
      {items.length === 0 ? (
        <p className="mt-3 rounded-lg border border-dashed border-[#E8E4DC] py-5 text-center text-xs text-[#697586]">
          No authorized records available.
        </p>
      ) : (
        <div className="mt-3 space-y-2">
          {items.map((item) => {
            const pct = total > 0 ? Math.round((item.count / total) * 100) : 0;
            const w = max > 0 ? Math.max(4, Math.round((item.count / max) * 100)) : 0;
            const isAct = Boolean(activeKey && activeKey === item.key);
            return (
              <button
                key={item.key}
                type="button"
                disabled={!onToggle}
                onClick={() => onToggle?.(item.key)}
                className={`block w-full rounded-lg border px-2.5 py-2 text-left transition-colors ${
                  isAct
                    ? 'border-[#17283E] bg-[#F6F1E7] ring-1 ring-[#B38B52]/50'
                    : onToggle
                    ? 'border-transparent bg-[#F8F7F3] hover:border-[#E8E4DC]'
                    : 'cursor-default border-transparent bg-[#F8F7F3]'
                }`}
              >
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="truncate font-medium text-[#17283E]">{item.label}</span>
                  <span className="shrink-0 font-mono text-[11px] tabular-nums text-[#697586]">
                    <strong className="font-semibold text-[#17283E]">{item.count}</strong> ({pct}%)
                  </span>
                </div>
                <div className="mt-1.5 h-2 w-full overflow-hidden rounded bg-[#EAE6DE]">
                  <div
                    className="h-full rounded transition-all"
                    style={{
                      width: `${w}%`,
                      backgroundColor: colorFn ? colorFn(item.key) : '#17283E',
                    }}
                  />
                </div>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
};

export const AdminDashboardPage: React.FC<AdminDashboardPageProps> = ({
  token,
  principal,
  initialWorkspace,
  onSelectWorkspace,
  onOpenCase,
  sessionExpired = false,
  onSignOut,
  onReturnToLanding,
}) => {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [governanceOpen, setGovernanceOpen] = useState(false);
  const [activeNav, setActiveNav] = useState<
    'queue' | 'predictive' | 'ops' | 'analytics' | 'governance'
  >('queue');

  const [domain, setDomain] = useState<string>(() => {
    let ws = (initialWorkspace || '').toLowerCase();
    if (!ws && typeof window !== 'undefined' && window.location.hash.includes('workspace=')) {
      const q = window.location.hash.split('?')[1] || '';
      ws = (new URLSearchParams(q).get('workspace') || '').toLowerCase();
    }
    const mapped = WORKSPACE_TO_DOMAIN[ws];
    if (mapped && principal.allowed_domains.includes(mapped)) return mapped;
    return principal.allowed_domains.length === 1 ? principal.allowed_domains[0] : '';
  });

  useEffect(() => {
    const ws = (initialWorkspace || '').toLowerCase();
    const mapped = WORKSPACE_TO_DOMAIN[ws];
    if (mapped && principal.allowed_domains.includes(mapped)) {
      setDomain(mapped);
      setSubcategory('');
      setPage(1);
    } else if (ws === 'district' && principal.allowed_domains.length > 1) {
      setDomain('');
      setSubcategory('');
      setPage(1);
    }
  }, [initialWorkspace, principal.allowed_domains]);
  const [searchInput, setSearchInput] = useState(() => {
    try {
      return window.localStorage.getItem(`cipher_admin_search_${principal.subject}`) || '';
    } catch {
      return '';
    }
  });
  const [search, setSearch] = useState(() => {
    try {
      return window.localStorage.getItem(`cipher_admin_search_${principal.subject}`) || '';
    } catch {
      return '';
    }
  });
  const [subcategory, setSubcategory] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [channel, setChannel] = useState('');
  const [slaStatus, setSlaStatus] = useState('');
  const [humanReviewOnly, setHumanReviewOnly] = useState(false);
  const [unassignedOnly, setUnassignedOnly] = useState(false);
  const [emergencyOnly, setEmergencyOnly] = useState(false);
  const [groupedOnly, setGroupedOnly] = useState(false);
  const [needsAttentionOnly, setNeedsAttentionOnly] = useState(false);
  const [priorityLevel, setPriorityLevel] = useState('');
  const [overdueOnly, setOverdueOnly] = useState(false);
  const [assignedToMe, setAssignedToMe] = useState(false);
  const [queueView, setQueueView] = useState<'active' | 'resolved'>('active');
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [bulkBusy, setBulkBusy] = useState(false);
  const [bulkMsg, setBulkMsg] = useState<string | null>(null);
  const [reportData, setReportData] = useState<import('./adminTypes').OperationalReport | null>(null);
  const [reportExpanded, setReportExpanded] = useState(false);

  useEffect(() => {
    try {
      window.localStorage.setItem(`cipher_admin_search_${principal.subject}`, searchInput);
    } catch {
      // ignore storage quota errors
    }
  }, [searchInput, principal.subject]);
  const [periodDays, setPeriodDays] = useState(30);
  const [sortBy, setSortBy] = useState<'priority' | 'created_at' | 'grievance_id' | 'status' | 'domain_id'>(
    'priority',
  );
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [page, setPage] = useState(1);

  const [kpis, setKpis] = useState<AdminKpis | null>(null);
  const [queue, setQueue] = useState<AdminQueueResponse | null>(null);
  const [analytics, setAnalytics] = useState<AdminAnalytics | null>(null);
  const [filterOpts, setFilterOpts] = useState<AdminFilterOptions | null>(null);
  const [predictive, setPredictive] = useState<PredictiveSummary | null>(null);
  const [ops, setOps] = useState<OpsSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [queueLoading, setQueueLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [authError401, setAuthError401] = useState(false);
  const [selectedGrievanceId, setSelectedGrievanceId] = useState<string | null>(null);
  const [communicateGrievanceId, setCommunicateGrievanceId] = useState<string | null>(null);
  const [printingId, setPrintingId] = useState<string | null>(null);
  const [predictiveExpanded, setPredictiveExpanded] = useState(false);
  const [opsExpanded, setOpsExpanded] = useState(false);
  const [refreshTick, setRefreshTick] = useState(0);

  async function handlePrintSummary(gid: string) {
    setPrintingId(gid);
    try {
      await openAdminCaseSummaryPdf(token, gid, false);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to generate printable summary PDF.');
    } finally {
      setPrintingId(null);
    }
  }

  const searchTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const scrollToSection = useCallback(
    (navKey: 'queue' | 'predictive' | 'ops' | 'analytics', elementId: string) => {
      setActiveNav(navKey);
      const el = document.getElementById(elementId);
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    },
    [],
  );

  useEffect(() => {
    if (searchTimerRef.current) clearTimeout(searchTimerRef.current);
    searchTimerRef.current = setTimeout(() => {
      setSearch(searchInput.trim());
      setPage(1);
    }, 250);
    return () => {
      if (searchTimerRef.current) clearTimeout(searchTimerRef.current);
    };
  }, [searchInput]);

  useEffect(() => {
    const controller = new AbortController();
    fetchAdminFilterOptions(token, controller.signal)
      .then(setFilterOpts)
      .catch(() => {
        if (!controller.signal.aborted) setFilterOpts(null);
      });
    fetchOpsSummary(token, controller.signal)
      .then(setOps)
      .catch(() => {
        if (!controller.signal.aborted) setOps(null);
      });
    return () => controller.abort();
  }, [token, refreshTick]);

  useEffect(() => {
    const controller = new AbortController();
    fetchPredictiveSummary(token, { domain: domain || undefined }, controller.signal)
      .then(setPredictive)
      .catch(() => {
        if (!controller.signal.aborted) setPredictive(null);
      });
    return () => controller.abort();
  }, [token, domain, refreshTick]);

  useEffect(() => {
    const controller = new AbortController();
    fetchAdminKpis(token, { domain: domain || undefined, period_days: periodDays }, controller.signal)
      .then(setKpis)
      .catch(() => {});
    fetchAdminAnalytics(token, { domain: domain || undefined }, controller.signal)
      .then(setAnalytics)
      .catch(() => {});
    return () => controller.abort();
  }, [token, domain, periodDays, refreshTick]);

  const loadAll = useCallback(
    (signal: AbortSignal) => {
      setLoading(true);
      setError(null);
      fetchAdminQueue(
        token,
        {
          search: search || undefined,
          domain: domain || undefined,
          subcategory: subcategory || undefined,
          status: statusFilter || undefined,
          channel: channel || undefined,
          sla_status: slaStatus || undefined,
          human_review_only: humanReviewOnly,
          unassigned_only: unassignedOnly,
          emergency_only: emergencyOnly,
          grouped_only: groupedOnly,
          needs_attention_only: needsAttentionOnly,
          priority_level: priorityLevel || undefined,
          overdue_only: overdueOnly,
          assigned_to: assignedToMe ? 'me' : undefined,
          queue_view: queueView,
          sort_by: sortBy,
          sort_dir: sortDir,
          page,
          page_size: 20,
        },
        signal,
      )
        .then((q) => {
          if (signal.aborted) return;
          setQueue(q);
          setAuthError401(false);
        })
        .catch((err) => {
          if (signal.aborted) return;
          if (err instanceof AdminApiError && err.status === 401) {
            setAuthError401(true);
            setError('Session expired — please sign in again.');
          } else {
            setError(
              err instanceof AdminApiError
                ? `${err.message} (HTTP ${err.status})`
                : 'Unable to load live CIPHER metrics.',
            );
          }
        })
        .finally(() => {
          if (!signal.aborted) setLoading(false);
        });
    },
    [token, domain, periodDays],
  );

  useEffect(() => {
    const controller = new AbortController();
    loadAll(controller.signal);
    return () => controller.abort();
  }, [loadAll, refreshTick]);

  // Queue-only fetch (re-runs on filter/KPI/search/pagination clicks without re-fetching analytics/KPIs)
  const loadQueueOnly = useCallback(
    (signal: AbortSignal) => {
      setQueueLoading(true);
      fetchAdminQueue(
        token,
        {
          search: search || undefined,
          domain: domain || undefined,
          subcategory: subcategory || undefined,
          status: statusFilter || undefined,
          channel: channel || undefined,
          sla_status: slaStatus || undefined,
          human_review_only: humanReviewOnly,
          unassigned_only: unassignedOnly,
          emergency_only: emergencyOnly,
          grouped_only: groupedOnly,
          sort_by: sortBy,
          sort_dir: sortDir,
          page,
          page_size: 20,
        },
        signal,
      )
        .then((q) => {
          if (signal.aborted) return;
          setQueue(q);
        })
        .catch((err) => {
          if (signal.aborted) return;
          if (err instanceof AdminApiError && err.status === 401) {
            setAuthError401(true);
            setError('Session expired — please sign in again.');
          } else {
            setError(
              err instanceof AdminApiError
                ? `${err.message} (HTTP ${err.status})`
                : 'Unable to load grievance queue.',
            );
          }
        })
        .finally(() => {
          if (!signal.aborted) setQueueLoading(false);
        });
    },
    [
      token,
      domain,
      search,
      subcategory,
      statusFilter,
      channel,
      slaStatus,
      humanReviewOnly,
      unassignedOnly,
      emergencyOnly,
      groupedOnly,
      needsAttentionOnly,
      priorityLevel,
      overdueOnly,
      assignedToMe,
      queueView,
      sortBy,
      sortDir,
      page,
    ],
  );

  useEffect(() => {
    if (!reportExpanded) return;
    const controller = new AbortController();
    fetchOperationalReport(token, { period_days: periodDays, domain: domain || undefined }, controller.signal)
      .then(setReportData)
      .catch(() => {});
    return () => controller.abort();
  }, [reportExpanded, token, periodDays, domain, refreshTick]);

  useEffect(() => {
    const controller = new AbortController();
    loadQueueOnly(controller.signal);
    return () => controller.abort();
  }, [loadQueueOnly, refreshTick]);

  const hasFilters = Boolean(
    search ||
      domain ||
      subcategory ||
      statusFilter ||
      channel ||
      slaStatus ||
      humanReviewOnly ||
      unassignedOnly ||
      emergencyOnly ||
      groupedOnly ||
      needsAttentionOnly ||
      assignedToMe ||
      queueView === 'resolved',
  );

  function resetFilters() {
    setSearchInput('');
    setSearch('');
    setDomain(principal.allowed_domains.length === 1 ? principal.allowed_domains[0] : '');
    setSubcategory('');
    setStatusFilter('');
    setChannel('');
    setSlaStatus('');
    setHumanReviewOnly(false);
    setUnassignedOnly(false);
    setEmergencyOnly(false);
    setGroupedOnly(false);
    setNeedsAttentionOnly(false);
    setPriorityLevel('');
    setOverdueOnly(false);
    setAssignedToMe(false);
    setQueueView('active');
    setSelectedIds([]);
    setPage(1);
  }

  // Real priority ranking for "My Work / Priority Queue" (NEVER ranked by submission volume)
  const priorityItems = useMemo(() => {
    const items = (queue?.items ?? []).filter(
      (i) => !['resolved', 'closed'].includes(i.status.toLowerCase()),
    );
    const score = (i: AdminQueueItem): number => {
      let s = 0;
      if (i.is_emergency) s += 100;
      if (i.status.toLowerCase() === 'escalated') s += 50;
      if (i.sla_status === 'BREACHED') s += 45;
      else if (i.sla_status === 'AT_RISK') s += 35;
      if (i.human_review_required) s += 30;
      if (i.sensitivity_flag) s += 20;
      if (i.duplicate_link) s += 10;
      if (!i.assigned_officer && !i.assigned_department) s += 5;
      return s;
    };
    return [...items]
      .filter((i) => i.needs_attention || score(i) >= 10)
      .sort((a, b) => score(b) - score(a) || new Date(a.created_at).getTime() - new Date(b.created_at).getTime())
      .slice(0, 4);
  }, [queue]);

  const greetingText = useMemo(() => {
    const h = new Date().getHours();
    if (h < 12) return 'Good morning';
    if (h < 17) return 'Good afternoon';
    return 'Good evening';
  }, []);

  const availableSubcategories = useMemo(() => {
    if (!filterOpts) return [];
    if (!domain) return filterOpts.subcategories;
    return filterOpts.subcategories.filter((s) => s.domain_id === domain);
  }, [filterOpts, domain]);

  return (
    <div className="relative flex min-h-screen text-[#17283E]">
      <SiteArchitecturalCanvas mode="supporting" fixed />
      {/* Deep Navy Sidebar */}
      <aside
        className={`relative z-10 flex shrink-0 flex-col bg-[#17283E] text-white transition-all ${
          sidebarOpen ? 'w-64' : 'w-16'
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-white/10 px-4">
          {sidebarOpen && (
            <div className="flex items-center gap-2.5 min-w-0">
              <CipherLogoMark size={30} />
              <div className="min-w-0">
                <p className="font-brand truncate text-sm font-extrabold tracking-[0.12em]">
                  CIPHER
                </p>
                <p className="font-mono text-[9px] uppercase tracking-[0.14em] text-[#D8BD91]">
                  Admin Console
                </p>
              </div>
            </div>
          )}
          <button
            type="button"
            onClick={() => setSidebarOpen((v) => !v)}
            aria-label="Toggle sidebar"
            className="rounded-lg p-1.5 text-white/75 hover:bg-white/10 hover:text-white"
          >
            {sidebarOpen ? <PanelLeftClose className="h-4 w-4" /> : <PanelLeftOpen className="h-4 w-4" />}
          </button>
        </div>

        <nav className="flex-1 space-y-1 p-3 text-xs">
          <button
            type="button"
            onClick={onReturnToLanding}
            className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-white/75 hover:bg-white/10 hover:text-white"
          >
            <Home className="h-4 w-4 shrink-0" />
            {sidebarOpen && <span>Public Home</span>}
          </button>
          <button
            type="button"
            onClick={() => scrollToSection('queue', 'queue-section')}
            className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left transition ${
              activeNav === 'queue'
                ? 'bg-white/15 font-medium text-white'
                : 'text-white/75 hover:bg-white/10 hover:text-white'
            }`}
          >
            <Inbox className="h-4 w-4 shrink-0 text-[#D8BD91]" />
            {sidebarOpen && <span>Authorized Queue</span>}
          </button>
          <button
            type="button"
            onClick={() => scrollToSection('predictive', 'predictive-section')}
            className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left transition ${
              activeNav === 'predictive'
                ? 'bg-white/15 font-medium text-white'
                : 'text-white/75 hover:bg-white/10 hover:text-white'
            }`}
          >
            <Activity className="h-4 w-4 shrink-0" />
            {sidebarOpen && <span>Predictive Intelligence</span>}
          </button>
          <button
            type="button"
            onClick={() => scrollToSection('ops', 'ops-section')}
            className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left transition ${
              activeNav === 'ops'
                ? 'bg-white/15 font-medium text-white'
                : 'text-white/75 hover:bg-white/10 hover:text-white'
            }`}
          >
            <CheckSquare className="h-4 w-4 shrink-0" />
            {sidebarOpen && <span>Action Orchestrator</span>}
          </button>
          <button
            type="button"
            onClick={() => scrollToSection('analytics', 'analytics-section')}
            className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left transition ${
              activeNav === 'analytics'
                ? 'bg-white/15 font-medium text-white'
                : 'text-white/75 hover:bg-white/10 hover:text-white'
            }`}
          >
            <BarChart3 className="h-4 w-4 shrink-0" />
            {sidebarOpen && <span>Department Analytics</span>}
          </button>
          <button
            type="button"
            onClick={() => {
              setGovernanceOpen(true);
              setActiveNav('governance');
              window.scrollTo({ top: 0, behavior: 'smooth' });
            }}
            className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left transition ${
              activeNav === 'governance' && governanceOpen
                ? 'bg-white/15 font-medium text-white'
                : 'text-white/75 hover:bg-white/10 hover:text-white'
            }`}
          >
            <Shield className="h-4 w-4 shrink-0 text-[#D8BD91]" />
            {sidebarOpen && <span>Governance & SOPs</span>}
          </button>

          {sidebarOpen && principal.allowed_domains.length > 1 && (
            <div className="pt-4">
              <p className="px-3 pb-1.5 font-mono text-[9.5px] uppercase tracking-[0.14em] text-white/45">
                Admin Portals
              </p>
              <button
                type="button"
                onClick={() => {
                  setDomain('');
                  setSubcategory('');
                  setPage(1);
                  onSelectWorkspace?.('district');
                }}
                className={`flex w-full items-center gap-2 rounded-lg px-3 py-1.5 text-left transition ${
                  !domain ? 'bg-[#B38B52]/25 text-[#F6F1E7]' : 'text-white/70 hover:bg-white/10 hover:text-white'
                }`}
              >
                <span className="truncate">District Admin (All)</span>
              </button>
              {principal.allowed_domains.map((dom) => {
                const slug = DOMAIN_TO_WORKSPACE[dom];
                if (!slug) return null;
                const active = domain === dom;
                return (
                  <button
                    key={dom}
                    type="button"
                    onClick={() => {
                      setDomain(dom);
                      setSubcategory('');
                      setPage(1);
                      onSelectWorkspace?.(slug);
                    }}
                    className={`flex w-full items-center gap-2 rounded-lg px-3 py-1.5 text-left transition ${
                      active ? 'bg-[#B38B52]/25 text-[#F6F1E7]' : 'text-white/70 hover:bg-white/10 hover:text-white'
                    }`}
                  >
                    <span className="truncate">{DOMAIN_PORTAL_LABELS[dom] || dom}</span>
                  </button>
                );
              })}
            </div>
          )}
        </nav>

        <div className="border-t border-white/10 p-3.5 text-xs">
          {sidebarOpen && (
            <div className="mb-3 space-y-1">
              <p className="truncate font-semibold text-white">{principal.display_name}</p>
              <p className="truncate text-[11px] text-white/70">{principal.email}</p>
              <span className="inline-block rounded bg-[#B38B52]/25 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-[#F6F1E7]">
                {principal.profile_label || principal.role}
              </span>
            </div>
          )}
          <button
            type="button"
            onClick={() => onSignOut(domain || undefined)}
            className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-white/75 hover:bg-white/10 hover:text-white"
          >
            <LogOut className="h-4 w-4 shrink-0" />
            {sidebarOpen && <span>Sign Out</span>}
          </button>
        </div>
      </aside>

      {/* Main Warm Ivory Canvas */}
      <div className="relative z-10 flex min-w-0 flex-1 flex-col">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E8E4DC] bg-white/90 backdrop-blur-sm px-6 py-4">
          <div>
            <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-[#B38B52]">
              {greetingText}, {principal.display_name} ·{' '}
              {domain ? (DOMAIN_PORTAL_LABELS[domain] || domain) : 'All Authorized Domains'}
            </p>
            <h1 className="font-brand text-xl font-bold text-[#17283E]">
              {domain
                ? `${DOMAIN_PORTAL_LABELS[domain] || domain} Portal`
                : `${principal.profile_label || 'Authorized Administrator'} Workspace`}
            </h1>
          </div>

          <div className="flex items-center gap-2">
            {principal.allowed_domains.length > 1 && (
              <select
                aria-label="Workspace domain filter"
                value={domain}
                onChange={(e) => {
                  const next = e.target.value;
                  setDomain(next);
                  setSubcategory('');
                  setPage(1);
                  onSelectWorkspace?.(next ? DOMAIN_TO_WORKSPACE[next] || 'district' : 'district');
                }}
                className="rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] px-3 py-1.5 text-xs text-[#17283E]"
              >
                <option value="">All Authorized Domains</option>
                {(filterOpts?.domains ?? []).map((d) => (
                  <option key={d.value} value={d.value}>
                    {d.label} {d.count !== null ? `(${d.count})` : ''}
                  </option>
                ))}
              </select>
            )}
            <button
              type="button"
              onClick={() => setGovernanceOpen((v) => !v)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                governanceOpen
                  ? 'border-[#17283E] bg-[#17283E] text-white'
                  : 'border-[#E8E4DC] bg-white text-[#17283E] hover:bg-[#EAE6DE]/50'
              }`}
            >
              <Shield className="h-3.5 w-3.5" />
              Governance & Onboarding
            </button>
            <button
              type="button"
              onClick={() => setRefreshTick((t) => t + 1)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#E8E4DC] bg-white px-3 py-1.5 text-xs font-medium text-[#17283E] hover:bg-[#EAE6DE]/50"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${loading || queueLoading ? 'animate-spin' : ''}`}
              />
              Refresh
            </button>
          </div>
        </header>

        <main className="relative z-10 mx-auto w-full max-w-[1440px] flex-1 space-y-5 p-6">
          {(sessionExpired || authError401) && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#B94B47]/40 bg-[#FCF3F2] px-4 py-3 text-xs text-[#B94B47]">
              <span className="font-semibold">
                Session expired — please sign in again.
              </span>
              <button
                type="button"
                onClick={() => onSignOut()}
                className="rounded-lg bg-[#B94B47] px-3 py-1 text-[11px] font-semibold text-white hover:bg-[#9C3B37]"
              >
                Sign In Again
              </button>
            </div>
          )}
          {governanceOpen && (
            <AdminGovernancePanel
              token={token}
              principal={principal}
              onClose={() => setGovernanceOpen(false)}
              onSignOut={onSignOut}
            />
          )}
          {error && !sessionExpired && !authError401 && (
            <div className="flex items-center justify-between rounded-xl border border-[#B94B47]/30 bg-[#FCF3F2] px-4 py-3 text-xs text-[#B94B47]">
              <span>{error}</span>
              <button
                type="button"
                onClick={() => setRefreshTick((t) => t + 1)}
                className="font-semibold underline"
              >
                Retry
              </button>
            </div>
          )}

          {/* 6 Live KPI Cards */}
          <section className="grid grid-cols-2 overflow-hidden rounded-xl border border-[#E8E4DC] bg-white lg:grid-cols-6">
            <button
              type="button"
              onClick={resetFilters}
              className={`border-b-2 border-r border-[#E8E4DC] px-4 py-3.5 text-left transition hover:bg-[#F8F7F3] ${
                !hasFilters ? 'border-b-[#17283E] bg-[#F6F1E7]/50' : 'border-b-transparent'
              }`}
            >
              <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#697586]">
                Open Grievances
              </span>
              <p className="mt-1 font-brand text-2xl font-bold tabular-nums text-[#17283E]">
                {kpis ? kpis.open_grievances : '—'}
              </p>
              <span className="text-[10px] text-[#697586]">
                {kpis ? `${kpis.total_accessible_grievances} accessible` : 'Loading'}
              </span>
            </button>

            <button
              type="button"
              onClick={() => {
                setEmergencyOnly((v) => !v);
                setPage(1);
              }}
              className={`border-b-2 border-r border-[#E8E4DC] px-4 py-3.5 text-left transition hover:bg-[#F8F7F3] ${
                emergencyOnly ? 'border-b-[#B94B47] bg-[#FCF3F2]' : 'border-b-transparent'
              }`}
            >
              <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#697586]">
                Emergency Flagged
              </span>
              <p className="mt-1 font-brand text-2xl font-bold tabular-nums text-[#17283E]">
                {kpis ? kpis.emergency_flagged : '—'}
              </p>
              <span className="text-[10px] text-[#697586]">
                {kpis ? kpis.emergency_assessment_status.replace('_', ' ') : 'Loading'}
              </span>
            </button>

            <button
              type="button"
              onClick={() => {
                setUnassignedOnly((v) => !v);
                setPage(1);
              }}
              className={`border-b-2 border-r border-[#E8E4DC] px-4 py-3.5 text-left transition hover:bg-[#F8F7F3] ${
                unassignedOnly ? 'border-b-[#C58A25] bg-[#FBF5EA]' : 'border-b-transparent'
              }`}
            >
              <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#697586]">
                Unassigned
              </span>
              <p className="mt-1 font-brand text-2xl font-bold tabular-nums text-[#17283E]">
                {kpis ? kpis.unassigned_grievances : '—'}
              </p>
              <span className="text-[10px] text-[#697586]">Open, no dept/officer set</span>
            </button>

            <button
              type="button"
              onClick={() => {
                setSlaStatus((v) => (v === 'AT_RISK_OR_BREACHED' ? '' : 'AT_RISK_OR_BREACHED'));
                setPage(1);
              }}
              className={`border-b-2 border-r border-[#E8E4DC] px-4 py-3.5 text-left transition hover:bg-[#F8F7F3] ${
                slaStatus === 'AT_RISK_OR_BREACHED'
                  ? 'border-b-[#C58A25] bg-[#FBF5EA]'
                  : 'border-b-transparent'
              }`}
            >
              <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#697586]">
                SLA Risk / Breach
              </span>
              <p className="mt-1 font-brand text-2xl font-bold tabular-nums text-[#17283E]">
                {kpis
                  ? kpis.sla_provenance_status === 'UNCONFIGURED'
                    ? 'N/A'
                    : `${kpis.sla_at_risk} / ${kpis.sla_breached}`
                  : '—'}
              </p>
              <span className="text-[10px] text-[#697586]">
                {kpis ? `${kpis.sla_unconfigured_count} unconfigured` : 'Loading'}
              </span>
            </button>

            <button
              type="button"
              onClick={() => {
                setHumanReviewOnly((v) => !v);
                setPage(1);
              }}
              className={`border-b-2 border-r border-[#E8E4DC] px-4 py-3.5 text-left transition hover:bg-[#F8F7F3] ${
                humanReviewOnly ? 'border-b-[#B38B52] bg-[#F6F1E7]' : 'border-b-transparent'
              }`}
            >
              <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#697586]">
                Human Review
              </span>
              <p className="mt-1 font-brand text-2xl font-bold tabular-nums text-[#17283E]">
                {kpis ? kpis.human_review_required_count : '—'}
              </p>
              <span className="text-[10px] text-[#697586]">
                {kpis ? `${kpis.policy_decisions_count} policy decisions` : 'Loading'}
              </span>
            </button>

            <div className="px-4 py-3.5 text-left">
              <div className="flex items-center justify-between">
                <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#697586]">
                  Resolved ({periodDays}d)
                </span>
                <select
                  aria-label="Period days"
                  value={periodDays}
                  onChange={(e) => setPeriodDays(Number(e.target.value))}
                  className="rounded border border-[#E8E4DC] bg-[#F8F7F3] px-1 text-[10px] text-[#17283E]"
                >
                  <option value={7}>7d</option>
                  <option value={30}>30d</option>
                  <option value={90}>90d</option>
                </select>
              </div>
              <p className="mt-1 font-brand text-2xl font-bold tabular-nums text-[#17283E]">
                {kpis ? kpis.resolved_in_period : '—'}
              </p>
              <span className="text-[10px] text-[#697586]">
                {kpis ? `${kpis.unique_root_incidents} root incident(s)` : 'Loading'}
              </span>
            </div>
          </section>

          {/* Prominent My Work / Priority Queue (only real high-priority cases, never volume-based) */}
          {queueView === 'active' && priorityItems.length > 0 && (
            <section className="rounded-xl border border-[#17283E]/12 bg-white p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-brand text-sm font-bold text-[#17283E]">
                    My Work — Priority Queue
                  </h2>
                  <p className="text-[11px] text-[#697586]">
                    Top active cases ranked by urgency, policy restrictions, human-review status, and SLA state.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setNeedsAttentionOnly(true);
                    setPage(1);
                  }}
                  className="text-[11px] font-semibold text-[#B38B52] hover:underline"
                >
                  Filter All Needs Attention
                </button>
              </div>
              <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
                {priorityItems.map((pi) => {
                  const recAction = pi.human_review_required
                    ? 'Complete human review'
                    : !pi.assigned_officer && !pi.assigned_department
                      ? 'Assign responsible owner'
                      : pi.duplicate_link
                        ? 'Inspect related cluster'
                        : 'Update status & notify citizen';
                  return (
                    <div
                      key={pi.grievance_id}
                      className={`flex flex-col justify-between rounded-xl border p-3.5 text-xs space-y-2.5 ${
                        pi.is_emergency
                          ? 'border-[#B94B47]/35 bg-[#FCF3F2]/55'
                          : 'border-[#E8E4DC] bg-[#F8F7F3]'
                      }`}
                    >
                      <div className="space-y-1.5">
                        <div className="flex flex-col items-start gap-1">
                          <span
                            className={`shrink-0 rounded px-1.5 py-0.5 text-[9px] font-bold uppercase ${
                              pi.summary_status === 'AVAILABLE'
                                ? 'bg-indigo-50 text-indigo-800 border border-indigo-200'
                                : 'bg-white text-[#536170] border border-[#E8E4DC]'
                            }`}
                          >
                            {pi.summary_status === 'AVAILABLE' ? 'AI Summary' : 'Intake Record'}
                          </span>
                          <span
                            title={pi.grievance_id}
                            className="font-mono text-[10.5px] font-bold text-[#17283E] break-all leading-tight"
                          >
                            {pi.grievance_id}
                          </span>
                        </div>
                        <p className="text-[11px] font-medium text-[#17283E] line-clamp-2">
                          {pi.summary || pi.category}
                        </p>
                        <div className="flex flex-wrap gap-1">
                          {(pi.attention_reasons || []).slice(0, 3).map((r) => (
                            <span
                              key={r}
                              className="rounded bg-white border border-[#E8E4DC] px-1.5 py-0.5 text-[9px] font-semibold text-[#7A5B2B]"
                            >
                              {r}
                            </span>
                          ))}
                        </div>
                        <p className="text-[10px] text-[#536170]">
                          <strong>Next action:</strong> {recAction}
                        </p>
                      </div>
                      <div className="flex items-center gap-1.5 pt-1">
                        <button
                          type="button"
                          onClick={() =>
                            onOpenCase?.(
                              pi.grievance_id,
                              priorityItems.map((p) => p.grievance_id),
                            )
                          }
                          className="flex-1 rounded-lg bg-[#17283E] px-2.5 py-1.5 text-[10px] font-semibold text-white hover:bg-[#223956]"
                        >
                          Open Case
                        </button>
                        <button
                          type="button"
                          onClick={() => setCommunicateGrievanceId(pi.grievance_id)}
                          className="rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-1.5 text-[10px] font-semibold text-[#17283E] hover:border-[#B38B52]"
                        >
                          Message
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>
          )}

          {/* Intuitive Operational Queue Filter Pills */}
          <div className="flex flex-wrap items-center gap-1.5">
            {(
              [
                {
                  key: 'all',
                  label: `All Active${queue ? ` (${queue.active_count})` : ''}`,
                  active:
                    queueView === 'active' &&
                    !needsAttentionOnly &&
                    !humanReviewOnly &&
                    !priorityLevel &&
                    !overdueOnly &&
                    slaStatus !== 'AT_RISK_OR_BREACHED' &&
                    !unassignedOnly &&
                    statusFilter !== 'escalated',
                  onClick: () => {
                    setQueueView('active');
                    setNeedsAttentionOnly(false);
                    setHumanReviewOnly(false);
                    setPriorityLevel('');
                    setOverdueOnly(false);
                    setSlaStatus('');
                    setUnassignedOnly(false);
                    setStatusFilter('');
                    setPage(1);
                  },
                },
                {
                  key: 'critical',
                  label: 'Critical',
                  active: priorityLevel === 'CRITICAL',
                  onClick: () => {
                    setQueueView('active');
                    setPriorityLevel((v) => (v === 'CRITICAL' ? '' : 'CRITICAL'));
                    setPage(1);
                  },
                },
                {
                  key: 'high',
                  label: 'High Priority',
                  active: priorityLevel === 'HIGH',
                  onClick: () => {
                    setQueueView('active');
                    setPriorityLevel((v) => (v === 'HIGH' ? '' : 'HIGH'));
                    setPage(1);
                  },
                },
                {
                  key: 'overdue',
                  label: 'Overdue',
                  active: overdueOnly,
                  onClick: () => {
                    setQueueView('active');
                    setOverdueOnly((v) => !v);
                    setPage(1);
                  },
                },
                {
                  key: 'attention',
                  label: 'Needs Attention',
                  active: needsAttentionOnly,
                  onClick: () => {
                    setQueueView('active');
                    setNeedsAttentionOnly((v) => !v);
                    setPage(1);
                  },
                },
                {
                  key: 'hr',
                  label: 'Human Review',
                  active: humanReviewOnly,
                  onClick: () => {
                    setQueueView('active');
                    setHumanReviewOnly((v) => !v);
                    setPage(1);
                  },
                },
                {
                  key: 'sla',
                  label: 'SLA At Risk',
                  active: slaStatus === 'AT_RISK_OR_BREACHED',
                  onClick: () => {
                    setQueueView('active');
                    setSlaStatus((v) => (v === 'AT_RISK_OR_BREACHED' ? '' : 'AT_RISK_OR_BREACHED'));
                    setPage(1);
                  },
                },
                {
                  key: 'unassigned',
                  label: 'Unassigned',
                  active: unassignedOnly,
                  onClick: () => {
                    setQueueView('active');
                    setUnassignedOnly((v) => !v);
                    setPage(1);
                  },
                },
                {
                  key: 'escalated',
                  label: 'Escalated',
                  active: statusFilter === 'escalated',
                  onClick: () => {
                    setQueueView('active');
                    setStatusFilter((v) => (v === 'escalated' ? '' : 'escalated'));
                    setPage(1);
                  },
                },
              ] as const
            ).map((pill) => (
              <button
                key={pill.key}
                type="button"
                onClick={pill.onClick}
                className={`rounded-full border px-3 py-1 text-[11px] font-semibold transition ${
                  pill.active
                    ? 'border-[#17283E] bg-[#17283E] text-white'
                    : 'border-[#E8E4DC] bg-white text-[#536170] hover:bg-[#F6F1E7] hover:text-[#17283E]'
                }`}
              >
                {pill.label}
              </button>
            ))}
          </div>

          {/* Queue Table */}
          <section
            id="queue-section"
            className="rounded-xl border border-[#E8E4DC] bg-white overflow-hidden"
          >
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E8E4DC] px-4 py-3">
              <div className="relative min-w-[240px] flex-1 max-w-md">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-[#697586]" />
                <input
                  type="text"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Search grievance ID, category, channel, location..."
                  className="w-full rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] py-2 pl-8 pr-3 text-xs text-[#17283E] focus:border-[#17283E] focus:bg-white focus:outline-none"
                />
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {queueLoading && queue && (
                  <span className="inline-flex items-center gap-1.5 rounded-lg border border-[#E8E4DC] bg-[#F6F1E7] px-2.5 py-1 text-[11px] font-medium text-[#7D5D2E]">
                    <RefreshCw className="h-3 w-3 animate-spin" />
                    Updating queue...
                  </span>
                )}
                <button
                  type="button"
                  onClick={() => {
                    setQueueView((v) => (v === 'resolved' ? 'active' : 'resolved'));
                    setStatusFilter('');
                    setPage(1);
                  }}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                    queueView === 'resolved'
                      ? 'border-emerald-700 bg-emerald-700 text-white'
                      : 'border-[#E8E4DC] bg-white text-[#17283E] hover:bg-[#F8F7F3]'
                  }`}
                >
                  Resolved Cases
                  {queue != null && (
                    <span
                      className={`rounded-full px-1.5 py-0.5 font-mono text-[10px] font-semibold ${
                        queueView === 'resolved'
                          ? 'bg-white/20 text-white'
                          : 'bg-[#F6F1E7] text-[#7D5D2E]'
                      }`}
                    >
                      {queue.resolved_count}
                    </span>
                  )}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setAssignedToMe((v) => !v);
                    setPage(1);
                  }}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                    assignedToMe
                      ? 'border-[#17283E] bg-[#17283E] text-white'
                      : 'border-[#E8E4DC] bg-white text-[#17283E] hover:bg-[#F8F7F3]'
                  }`}
                >
                  Assigned to Me
                </button>
                <button
                  type="button"
                  onClick={() => setFiltersOpen((v) => !v)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[#E8E4DC] bg-white px-3 py-1.5 text-xs font-medium text-[#17283E] hover:bg-[#F8F7F3]"
                >
                  <SlidersHorizontal className="h-3.5 w-3.5 text-[#B38B52]" />
                  Filters
                </button>
                <select
                  aria-label="Sort column"
                  value={sortBy}
                  onChange={(e) =>
                    setSortBy(
                      e.target.value as 'priority' | 'created_at' | 'grievance_id' | 'status' | 'domain_id',
                    )
                  }
                  className="rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-1.5 text-xs text-[#17283E]"
                >
                  <option value="priority">Sort: Operational Priority</option>
                  <option value="created_at">Sort: Submitted Date</option>
                  <option value="grievance_id">Sort: Grievance ID</option>
                  <option value="status">Sort: Status</option>
                  <option value="domain_id">Sort: Domain</option>
                </select>
                <button
                  type="button"
                  onClick={() => setSortDir((d) => (d === 'desc' ? 'asc' : 'desc'))}
                  className="rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-1.5 text-xs font-medium text-[#17283E] hover:bg-[#F8F7F3]"
                >
                  {sortDir === 'desc' ? 'Desc' : 'Asc'}
                </button>
                {hasFilters && (
                  <button
                    type="button"
                    onClick={resetFilters}
                    className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium text-[#7D5D2E] hover:bg-[#F6F1E7]"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Reset
                  </button>
                )}
              </div>
            </div>

            {filtersOpen && (
              <div className="grid gap-3 border-b border-[#E8E4DC] bg-[#F8F7F3] px-4 py-3 sm:grid-cols-2 lg:grid-cols-5">
                <select
                  value={subcategory}
                  onChange={(e) => {
                    setSubcategory(e.target.value);
                    setPage(1);
                  }}
                  className="rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-1.5 text-xs text-[#17283E]"
                >
                  <option value="">All Subcategories</option>
                  {availableSubcategories.map((s) => (
                    <option key={s.value} value={s.value}>
                      {s.value} — {s.label}
                    </option>
                  ))}
                </select>
                <select
                  value={statusFilter}
                  onChange={(e) => {
                    const next = e.target.value;
                    setStatusFilter(next);
                    if (next === 'resolved' || next === 'closed') {
                      setQueueView('resolved');
                    } else if (next) {
                      setQueueView('active');
                    }
                    setPage(1);
                  }}
                  className="rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-1.5 text-xs text-[#17283E]"
                >
                  <option value="">All Statuses</option>
                  {(filterOpts?.statuses ?? []).map((s) => (
                    <option key={s.value} value={s.value}>
                      {s.label} {s.count !== null ? `(${s.count})` : ''}
                    </option>
                  ))}
                </select>
                <select
                  value={channel}
                  onChange={(e) => {
                    setChannel(e.target.value);
                    setPage(1);
                  }}
                  className="rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-1.5 text-xs text-[#17283E]"
                >
                  <option value="">All Channels</option>
                  {(filterOpts?.channels ?? []).map((c) => (
                    <option key={c.value} value={c.value}>
                      {c.label} {c.count !== null ? `(${c.count})` : ''}
                    </option>
                  ))}
                </select>
                <select
                  value={slaStatus}
                  onChange={(e) => {
                    setSlaStatus(e.target.value);
                    setPage(1);
                  }}
                  className="rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-1.5 text-xs text-[#17283E]"
                >
                  <option value="">All SLA States</option>
                  {(filterOpts?.sla_states ?? []).map((s) => (
                    <option key={s.value} value={s.value}>
                      {s.label}
                    </option>
                  ))}
                </select>
                <label className="flex items-center gap-2 rounded-lg border border-[#E8E4DC] bg-white px-3 py-1.5 text-xs text-[#17283E]">
                  <input
                    type="checkbox"
                    checked={groupedOnly}
                    onChange={(e) => {
                      setGroupedOnly(e.target.checked);
                      setPage(1);
                    }}
                  />
                  Grouped / Duplicate Only
                </label>
              </div>
            )}

            {queueView === 'resolved' && (
              <div className="flex items-center justify-between border-b border-emerald-200 bg-emerald-50/70 px-4 py-2 text-xs text-emerald-900">
                <span>
                  Showing <strong>Resolved & Closed Cases</strong> ({queue?.total ?? 0}) — removed
                  from the active queue.
                </span>
                <button
                  type="button"
                  onClick={() => {
                    setQueueView('active');
                    setStatusFilter('');
                    setPage(1);
                  }}
                  className="font-semibold underline hover:text-emerald-700"
                >
                  Back to Active Queue ({queue?.active_count ?? 0})
                </button>
              </div>
            )}

            {selectedIds.length > 0 && principal.can_mutate && !principal.is_read_only && (
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#B38B52]/30 bg-[#FBF5EA] px-4 py-2 text-xs">
                <span className="font-semibold text-[#7A5B2B]">
                  {selectedIds.length} case(s) selected
                </span>
                <div className="flex flex-wrap gap-1.5">
                  <button
                    type="button"
                    disabled={bulkBusy}
                    onClick={() => {
                      if (!window.confirm(`Acknowledge human review for ${selectedIds.length} selected case(s)?`)) return;
                      setBulkBusy(true);
                      setBulkMsg(null);
                      void bulkTriageQueue(token, {
                        grievance_ids: selectedIds,
                        action: 'acknowledge_review',
                        reason: 'Bulk human review acknowledgement from operational queue.',
                      })
                        .then((res) => {
                          setBulkMsg(`Bulk acknowledge: ${res.succeeded} succeeded, ${res.failed} failed.`);
                          setSelectedIds([]);
                          setRefreshTick((t) => t + 1);
                        })
                        .finally(() => setBulkBusy(false));
                    }}
                    className="rounded-lg bg-[#17283E] px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-[#223956] disabled:opacity-50"
                  >
                    Bulk Acknowledge
                  </button>
                  <button
                    type="button"
                    disabled={bulkBusy}
                    onClick={() => {
                      if (!window.confirm(`Move ${selectedIds.length} selected case(s) to In Review?`)) return;
                      setBulkBusy(true);
                      setBulkMsg(null);
                      void bulkTriageQueue(token, {
                        grievance_ids: selectedIds,
                        action: 'update_status',
                        new_status: 'in_review',
                        reason: 'Bulk status update to in_review.',
                      })
                        .then((res) => {
                          setBulkMsg(`Bulk update: ${res.succeeded} succeeded, ${res.failed} failed.`);
                          setSelectedIds([]);
                          setRefreshTick((t) => t + 1);
                        })
                        .finally(() => setBulkBusy(false));
                    }}
                    className="rounded-lg border border-[#17283E]/25 bg-white px-2.5 py-1 text-[11px] font-semibold text-[#17283E] hover:bg-[#F8F7F3] disabled:opacity-50"
                  >
                    Mark In Review
                  </button>
                  <button
                    type="button"
                    onClick={() => setSelectedIds([])}
                    className="rounded-lg px-2 py-1 text-[11px] text-[#697586] hover:underline"
                  >
                    Clear
                  </button>
                </div>
              </div>
            )}
            {bulkMsg && (
              <div className="border-b border-emerald-200 bg-emerald-50 px-4 py-1.5 text-[11px] font-medium text-emerald-800">
                {bulkMsg}
              </div>
            )}

            <div className="overflow-x-auto">
              <table className="w-full min-w-[840px] border-collapse text-left text-xs">
                <thead className="border-b border-[#E8E4DC] bg-[#F8F7F3] font-mono text-[10px] font-semibold uppercase tracking-wider text-[#697586]">
                  <tr>
                    <th className="w-8 px-2 py-2.5">
                      <input
                        type="checkbox"
                        aria-label="Select all visible cases"
                        checked={Boolean(queue && queue.items.length > 0 && queue.items.every((i) => selectedIds.includes(i.grievance_id)))}
                        onChange={(e) => {
                          if (!queue) return;
                          setSelectedIds(e.target.checked ? queue.items.map((i) => i.grievance_id) : []);
                        }}
                      />
                    </th>
                    <th className="px-3 py-2.5">Grievance Ref</th>
                    <th className="px-2.5 py-2.5">Domain / Category</th>
                    <th className="px-2.5 py-2.5">Summary &amp; Flags</th>
                    <th className="px-2.5 py-2.5">Status</th>
                    <th className="px-2.5 py-2.5">Channel</th>
                    <th className="px-2.5 py-2.5">SLA / Policy</th>
                    <th className="px-2.5 py-2.5 text-right">Action</th>
                  </tr>
                </thead>
                <tbody
                  className={`divide-y divide-[#EAE6DE] transition-opacity ${
                    queueLoading && queue ? 'opacity-60' : ''
                  }`}
                >
                  {queueLoading && !queue ? (
                    <tr>
                      <td colSpan={8} className="px-4 py-8 text-center text-[#697586]">
                        Loading authorized grievances from live database...
                      </td>
                    </tr>
                  ) : !queue || queue.items.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="px-4 py-10 text-center text-[#697586]">
                        No authorized grievances match the current filters.
                      </td>
                    </tr>
                  ) : (
                    queue.items.map((item: AdminQueueItem) => {
                      const normStatus = item.status.trim().toLowerCase();
                      const isTerminal = normStatus === 'resolved' || normStatus === 'closed';
                      const snippet =
                        item.summary_status === 'AVAILABLE' && item.summary
                          ? item.summary
                          : item.description_snippet ||
                            (item.identity_hiding
                              ? 'Details protected under safeguarding privacy.'
                              : 'No narrative recorded.');
                      return (
                      <tr
                        key={item.grievance_id}
                        onClick={() =>
                          onOpenCase?.(
                            item.grievance_id,
                            queue.items.map((q) => q.grievance_id),
                          )
                        }
                        className={`cursor-pointer transition-colors hover:bg-[#F8F7F3] ${
                          item.is_emergency && !isTerminal ? 'bg-[#FCF3F2]/70' : ''
                        }`}
                      >
                        <td
                          className="w-8 px-2 py-2.5 align-top"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <input
                            type="checkbox"
                            aria-label={`Select ${item.grievance_id}`}
                            checked={selectedIds.includes(item.grievance_id)}
                            onChange={(e) => {
                              setSelectedIds((prev) =>
                                e.target.checked
                                  ? [...new Set([...prev, item.grievance_id])]
                                  : prev.filter((id) => id !== item.grievance_id),
                              );
                            }}
                          />
                        </td>
                        <td className="px-2.5 py-2.5 align-top">
                          <div className="flex flex-wrap items-center gap-1">
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                onOpenCase?.(
                                  item.grievance_id,
                                  queue.items.map((q) => q.grievance_id),
                                );
                              }}
                              className="font-mono text-[11px] font-semibold text-[#17283E] underline decoration-[#B38B52]/50 underline-offset-2 hover:text-[#B38B52]"
                            >
                              {item.grievance_id}
                            </button>
                            {item.priority_level && (
                              <span
                                title={(item.priority_reasons || []).join(' · ')}
                                className={`rounded px-1.5 py-0.5 font-mono text-[9px] font-bold ${
                                  item.priority_level === 'CRITICAL'
                                    ? 'bg-rose-100 text-rose-800 border border-rose-200'
                                    : item.priority_level === 'HIGH'
                                      ? 'bg-amber-100 text-amber-900 border border-amber-200'
                                      : 'bg-slate-100 text-slate-700 border border-slate-200'
                                }`}
                              >
                                {item.priority_level} {item.priority_score != null ? Math.round(item.priority_score) : ''}
                              </span>
                            )}
                          </div>
                          <div className="mt-0.5 font-mono text-[10px] text-[#697586]">
                            {new Date(item.created_at).toLocaleString()}
                          </div>
                          {item.duplicate_link && (
                            <span className="mt-1 inline-flex items-center gap-1 rounded border border-[#B38B52]/35 bg-[#F6F1E7] px-1.5 py-0.5 text-[10px] font-medium text-[#7D5D2E]">
                              <GitBranch className="h-2.5 w-2.5" />
                              {formatDuplicateChip(item.duplicate_link.relationship_type)}
                            </span>
                          )}
                        </td>
                        <td className="px-2.5 py-2.5 align-top">
                          <span className="inline-block rounded border border-[#E8E4DC] bg-[#F8F7F3] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#17283E]">
                            {formatQueueDomain(item)}
                          </span>
                          <div className="mt-1 font-medium text-[#17283E]">{item.category}</div>
                        </td>
                        <td className="max-w-[200px] px-2.5 py-2.5 align-top">
                          <p className="line-clamp-2 text-[#536170]">{snippet}</p>
                          <div className="mt-1 flex flex-wrap gap-1">
                            {item.is_emergency && !isTerminal && (
                              <span className="inline-flex items-center gap-0.5 rounded bg-[#FCF3F2] px-1.5 py-0.5 text-[10px] font-semibold text-[#B94B47] border border-[#B94B47]/30">
                                <AlertTriangle className="h-2.5 w-2.5" />
                                Critical
                              </span>
                            )}
                            {item.sensitivity_flag && (
                              <span className="inline-flex items-center gap-0.5 rounded bg-[#FCF3F2] px-1.5 py-0.5 text-[10px] font-semibold text-[#B94B47] border border-[#B94B47]/30">
                                <Lock className="h-2.5 w-2.5" />
                                Sensitive
                              </span>
                            )}
                            {item.human_review_required && !isTerminal && (
                              <span className="rounded bg-[#FBF5EA] border border-[#C58A25]/35 px-1.5 py-0.5 text-[10px] font-semibold text-[#9A6A17]">
                                Review Required
                              </span>
                            )}
                            {(item.assigned_officer_label || item.assigned_officer) && (
                              <span className="rounded border border-[#17283E]/25 bg-[#F2F5F9] px-1.5 py-0.5 text-[10px] font-semibold text-[#17283E]">
                                Assigned: {item.assigned_officer_label || item.assigned_officer}
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="px-2.5 py-2.5 align-top">
                          <span className="rounded border border-[#287B69]/30 bg-[#EDF6F4] px-2 py-0.5 text-[11px] font-medium text-[#287B69]">
                            {item.status_label}
                          </span>
                        </td>
                        <td className="px-2.5 py-2.5 align-top text-[#536170]">
                          {item.originating_channel.replace(/_/g, ' ')}
                          <div className="text-[10px] text-[#697586]">{item.language}</div>
                        </td>
                        <td className="px-2.5 py-2.5 align-top">
                          <div className="text-[11px] font-medium text-[#17283E]">
                            {formatQueueSla(item)}
                          </div>
                          <div className="mt-0.5 text-[10px] text-[#697586]">
                            Policy: {formatPolicyChip(item.policy_summary?.decision)}
                          </div>
                          {item.policy_reason_code && (
                            <div className="mt-0.5 truncate max-w-[140px] text-[9px] font-mono text-[#7A5B2B]">
                              {item.policy_reason_code}
                            </div>
                          )}
                          {item.ai_confidence != null && (
                            <div className="mt-0.5 text-[9px] font-mono text-indigo-700">
                              AI Conf: {Math.round(item.ai_confidence * 100)}%
                            </div>
                          )}
                        </td>
                        <td
                          className="px-3 py-3 text-right align-top"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <div className="grid grid-cols-2 gap-1 w-[176px] ml-auto">
                            <button
                              type="button"
                              onClick={() => setCommunicateGrievanceId(item.grievance_id)}
                              className="inline-flex items-center justify-center gap-1 rounded-lg border border-[#17283E] bg-[#17283E] px-2 py-1 text-[10px] font-semibold text-white hover:bg-[#1F3552]"
                            >
                              <MessageSquare className="h-3 w-3 shrink-0" />
                              Communicate
                            </button>
                            <button
                              type="button"
                              onClick={() => setSelectedGrievanceId(item.grievance_id)}
                              className="rounded-lg bg-[#223956] px-2 py-1 text-[10px] font-semibold text-white hover:bg-[#17283E]"
                            >
                              Quick Triage
                            </button>
                            <button
                              type="button"
                              onClick={() => void handlePrintSummary(item.grievance_id)}
                              disabled={printingId === item.grievance_id}
                              title="Open Printable A4 PDF Summary"
                              className="inline-flex items-center justify-center gap-1 rounded-lg border border-[#B38B52]/40 bg-[#FBF5EA] px-2 py-1 text-[10px] font-semibold text-[#7A5B2B] hover:bg-[#F3E7D1] disabled:opacity-60"
                            >
                              <Printer className="h-3 w-3 shrink-0" />
                              {printingId === item.grievance_id ? 'PDF...' : 'Summary'}
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                onOpenCase?.(
                                  item.grievance_id,
                                  queue.items.map((q) => q.grievance_id),
                                )
                              }
                              className="rounded-lg border border-[#17283E]/25 bg-white px-2 py-1 text-[10px] font-semibold text-[#17283E] hover:border-[#B38B52] hover:text-[#B38B52]"
                            >
                              Open Case
                            </button>
                          </div>
                        </td>
                      </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>

            {queue && (
              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#E8E4DC] bg-[#F8F7F3] px-4 py-2.5 text-xs text-[#697586]">
                <span className="font-mono text-[11px]">
                  Showing {queue.items.length > 0 ? (queue.page - 1) * queue.page_size + 1 : 0} –{' '}
                  {(queue.page - 1) * queue.page_size + queue.items.length} of {queue.total}
                </span>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    disabled={queue.page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className="inline-flex items-center rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-1 hover:bg-[#EAE6DE]/40 disabled:opacity-40"
                  >
                    <ChevronLeft className="h-3.5 w-3.5" />
                    Prev
                  </button>
                  <span className="px-2 font-mono text-[11px] tabular-nums text-[#17283E]">
                    {queue.page} / {queue.total_pages}
                  </span>
                  <button
                    type="button"
                    disabled={queue.page >= queue.total_pages}
                    onClick={() => setPage((p) => Math.min(queue.total_pages, p + 1))}
                    className="inline-flex items-center rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-1 hover:bg-[#EAE6DE]/40 disabled:opacity-40"
                  >
                    Next
                    <ChevronRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            )}
          </section>

          {/* Predictive Intelligence Section (Collapsible Summary Strip — full metrics preserved) */}
          <section
            id="predictive-section"
            className="rounded-xl border border-[#E8E4DC] bg-white p-4 space-y-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-3">
                <div>
                  <h2 className="font-brand text-sm font-semibold text-[#17283E]">
                    Predictive Intelligence
                  </h2>
                  {predictive && (
                    <p className="text-[11px] text-[#697586]">
                      {predictive.actual_breached_count} breached ·{' '}
                      {predictive.predicted_at_risk_count} at risk ·{' '}
                      {predictive.completed_grievances_count} completed ·{' '}
                      {predictive.sla_unconfigured_count} awaiting SLA target
                    </p>
                  )}
                </div>
              </div>
              <button
                type="button"
                onClick={() => setPredictiveExpanded((v) => !v)}
                className="rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] px-3 py-1.5 text-[11px] font-semibold text-[#17283E] hover:bg-[#EAE6DE]/60"
              >
                {predictiveExpanded ? 'Hide Details' : 'Expand Signals'}
              </button>
            </div>
            {predictiveExpanded && (
              <div className="space-y-3 border-t border-[#EAE6DE] pt-3">
                {predictive ? (
                  <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
                    <div className="rounded-xl border border-[#E8E4DC] bg-[#F8F7F3] p-3.5">
                      <p className="text-[#697586]">SLA Breached</p>
                      <p className="mt-1 font-brand text-xl font-bold text-[#17283E]">
                        {predictive.sla_unconfigured_count === predictive.total_authorized_grievances &&
                        predictive.total_authorized_grievances > 0
                          ? 'Pending SLA'
                          : predictive.actual_breached_count}
                      </p>
                      <p className="text-[10px] text-[#697586]">
                        {predictive.sla_unconfigured_count} awaiting approved target
                      </p>
                    </div>
                    <div className="rounded-xl border border-[#E8E4DC] bg-[#F8F7F3] p-3.5">
                      <p className="text-[#697586]">At Risk / Imminent</p>
                      <p className="mt-1 font-brand text-xl font-bold text-[#17283E]">
                        {predictive.predicted_at_risk_count} / {predictive.predicted_imminent_count}
                      </p>
                      <p className="text-[10px] text-[#697586]">
                        {predictive.active_alerts_count} active alert(s)
                      </p>
                    </div>
                    <div className="rounded-xl border border-[#E8E4DC] bg-[#F8F7F3] p-3.5">
                      <p className="text-[#697586]">Resolution-Time Baseline</p>
                      <p className="mt-1 text-xs font-semibold text-[#17283E]">
                        {predictive.resolution_model_status === 'INSUFFICIENT_DATA'
                          ? 'Gathering Completed Cases'
                          : predictive.resolution_model_status}
                      </p>
                      <p className="text-[10px] text-[#697586]">
                        {predictive.completed_grievances_count} verified completed
                      </p>
                    </div>
                    <div className="rounded-xl border border-[#E8E4DC] bg-[#F8F7F3] p-3.5">
                      <p className="text-[#697586]">Department Bottlenecks</p>
                      <p className="mt-1 text-xs font-semibold text-[#17283E]">
                        {predictive.bottlenecks.capability_status === 'INSUFFICIENT_DATA'
                          ? 'Awaiting Department Setup'
                          : predictive.bottlenecks.capability_status}
                      </p>
                      <p className="text-[10px] text-[#697586]">
                        {predictive.bottlenecks.department_unconfigured_subcategories} unconfigured subcategories
                      </p>
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-[#697586]">Predictive summary unavailable.</p>
                )}
                <AdminPredictiveControls
                  token={token}
                  isDistrictAdmin={principal.role === 'admin' || principal.role === 'district_admin'}
                  canMutate={principal.can_mutate && !principal.is_read_only}
                  domain={domain || undefined}
                  onOpenCase={(gid) => onOpenCase?.(gid)}
                  onRefreshParent={() => setRefreshTick((t) => t + 1)}
                />
              </div>
            )}
          </section>

          {/* Action Orchestrator Section (Compact when unconfigured — full metrics preserved) */}
          <section
            id="ops-section"
            className="rounded-xl border border-[#E8E4DC] bg-white p-4 space-y-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="font-brand text-sm font-semibold text-[#17283E]">
                  Operations &amp; Routing Governance
                </h2>
                <p className="text-[11px] text-[#697586]">
                  {ops
                    ? ops.configured_departments === 0 &&
                      ops.configured_officers === 0 &&
                      ops.work_orders_count === 0
                      ? `Setup pending — ${ops.configured_departments} departments, ${ops.configured_officers} officers configured · Local-only notifications`
                      : `${ops.configured_departments} departments · ${ops.executed_actions_count} executed · ${ops.pending_human_approvals} pending approval`
                    : 'Loading operations summary...'}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setOpsExpanded((v) => !v)}
                className="rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] px-3 py-1.5 text-[11px] font-semibold text-[#17283E] hover:bg-[#EAE6DE]/60"
              >
                {opsExpanded ? 'Hide Details' : 'Show Details'}
              </button>
            </div>
            {opsExpanded && (
              <div className="space-y-3 border-t border-[#EAE6DE] pt-3">
                {ops ? (
                  <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
                    <div className="rounded-xl border border-[#E8E4DC] bg-[#F8F7F3] p-3.5">
                      <p className="text-[#697586]">Departments / Officers</p>
                      <p className="mt-1 font-brand text-xl font-bold text-[#17283E]">
                        {ops.configured_departments} / {ops.configured_officers}
                      </p>
                      <p className="text-[10px] text-[#697586]">
                        {ops.department_configuration_status === 'UNCONFIGURED'
                          ? 'Awaiting setup'
                          : ops.department_configuration_status}
                      </p>
                    </div>
                    <div className="rounded-xl border border-[#E8E4DC] bg-[#F8F7F3] p-3.5">
                      <p className="text-[#697586]">Executed / Pending Approval</p>
                      <p className="mt-1 font-brand text-xl font-bold text-[#17283E]">
                        {ops.executed_actions_count} / {ops.pending_human_approvals}
                      </p>
                      <p className="text-[10px] text-[#697586]">Policy-gated executions</p>
                    </div>
                    <div className="rounded-xl border border-[#E8E4DC] bg-[#F8F7F3] p-3.5">
                      <p className="text-[#697586]">Work Orders / Open Disputes</p>
                      <p className="mt-1 font-brand text-xl font-bold text-[#17283E]">
                        {ops.work_orders_count} / {ops.open_disputes_count}
                      </p>
                      <p className="text-[10px] text-[#697586]">
                        {ops.resolution_proposals_count} proposal(s)
                      </p>
                    </div>
                    <div className="rounded-xl border border-[#E8E4DC] bg-[#F8F7F3] p-3.5">
                      <p className="text-[#697586]">Notification Outbox</p>
                      <p className="mt-1 font-brand text-xl font-bold text-[#17283E]">
                        {ops.notification_outbox_count}
                      </p>
                      <p className="text-[10px] text-[#697586]">{ops.external_delivery_mode}</p>
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-[#697586]">Operations summary unavailable.</p>
                )}
                <AdminOpsControls
                  token={token}
                  isDistrictAdmin={principal.role === 'admin' || principal.role === 'district_admin'}
                  onOpenCase={(gid) => onOpenCase?.(gid)}
                  onRefreshParent={() => setRefreshTick((t) => t + 1)}
                />
              </div>
            )}
          </section>

          {/* Operational Intelligence Report (Cached, Live DB Aggregations) */}
          <section id="reports-section" className="rounded-xl border border-[#E8E4DC] bg-white p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="font-brand text-sm font-semibold text-[#17283E]">
                  Operational Intelligence Report ({periodDays}d)
                </h2>
                <p className="text-[11px] text-[#697586]">
                  Cached DB aggregations: critical cases, SLA breaches, geographic hotspots &amp; actionable insights.
                </p>
              </div>
              <div className="flex items-center gap-2">
                {principal.can_mutate && !principal.is_read_only && (
                  <button
                    type="button"
                    onClick={() => {
                      void runSlaEscalationCheck(token).then((r) => {
                        setBulkMsg(`SLA escalation check: ${r.flagged_for_escalation} flagged, ${r.escalations_created} alert(s) created.`);
                        setRefreshTick((t) => t + 1);
                      });
                    }}
                    className="rounded-lg border border-[#B38B52]/40 bg-[#FBF5EA] px-2.5 py-1.5 text-[11px] font-semibold text-[#7A5B2B] hover:bg-[#F3E7D1]"
                  >
                    Run Escalation Check
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setReportExpanded((v) => !v)}
                  className="rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] px-3 py-1.5 text-[11px] font-semibold text-[#17283E] hover:bg-[#EAE6DE]/60"
                >
                  {reportExpanded ? 'Hide Report' : 'View Report'}
                </button>
              </div>
            </div>
            {reportExpanded && (
              reportData ? (
                <div className="space-y-3 border-t border-[#EAE6DE] pt-3 text-xs">
                  <div className="grid gap-2.5 sm:grid-cols-3 lg:grid-cols-6">
                    {[
                      { label: 'New', val: reportData.metrics.new_grievances },
                      { label: 'Critical', val: reportData.metrics.critical_cases },
                      { label: 'High Priority', val: reportData.metrics.high_priority_cases },
                      { label: 'Overdue', val: reportData.metrics.overdue_cases },
                      { label: 'Unassigned', val: reportData.metrics.unassigned_cases },
                      { label: 'Completed', val: reportData.metrics.completed_resolutions },
                    ].map((m) => (
                      <div key={m.label} className="rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] p-2.5">
                        <p className="text-[10px] uppercase text-[#697586]">{m.label}</p>
                        <p className="font-brand text-lg font-bold text-[#17283E] tabular-nums">{m.val}</p>
                      </div>
                    ))}
                  </div>
                  <div className="rounded-lg border border-[#B38B52]/30 bg-[#FBF5EA] p-3">
                    <p className="text-[10px] font-bold uppercase tracking-wider text-[#7A5B2B] mb-1">
                      Actionable Insights
                    </p>
                    <ul className="list-disc pl-4 space-y-0.5 text-[11px] text-[#5C4319]">
                      {reportData.actionable_insights.map((ins, i) => (
                        <li key={i}>{ins}</li>
                      ))}
                    </ul>
                  </div>
                  {reportData.geographic_hotspots.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                      <span className="font-semibold text-[#536170]">Hotspots:</span>
                      {reportData.geographic_hotspots.map((g) => (
                        <span key={g.location} className="rounded-full border border-[#E8E4DC] bg-[#F8F7F3] px-2 py-0.5">
                          {g.location} ({g.count})
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <p className="border-t border-[#EAE6DE] pt-3 text-xs text-[#697586]">Loading report...</p>
              )
            )}
          </section>

          {/* Department Analytics */}
          <section id="analytics-section" className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-brand text-base font-semibold text-[#17283E]">
                Department Analytics
              </h2>
              <span className="font-mono text-[10px] text-[#697586]">
                Live DB aggregations · Zero demo figures
              </span>
            </div>
            {analytics ? (
              <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                <AnalyticsBars
                  title="Cases by Domain"
                  subtitle="Click a bar to cross-filter the queue."
                  items={analytics.by_domain}
                  total={analytics.total_grievances}
                  activeKey={domain}
                  colorFn={(k) => DOMAIN_COLOR[k] ?? '#17283E'}
                  onToggle={(k) => {
                    setDomain((prev) => (prev === k ? '' : k));
                    setPage(1);
                  }}
                />
                <AnalyticsBars
                  title="Cases by Status"
                  subtitle="Lifecycle distribution from public.grievances."
                  items={analytics.by_status}
                  total={analytics.total_grievances}
                  activeKey={statusFilter}
                  colorFn={() => '#287B69'}
                  onToggle={(k) => {
                    setStatusFilter((prev) => (prev === k ? '' : k));
                    setPage(1);
                  }}
                />
                <AnalyticsBars
                  title="Intake Channels"
                  subtitle="Originating channel breakdown."
                  items={analytics.by_channel}
                  total={analytics.total_grievances}
                  activeKey={channel}
                  colorFn={() => '#B38B52'}
                  onToggle={(k) => {
                    setChannel((prev) => (prev === k ? '' : k));
                    setPage(1);
                  }}
                />
              </div>
            ) : (
              <p className="text-xs text-[#697586]">Analytics unavailable.</p>
            )}
          </section>
        </main>
      </div>

      <AdminQuickTriageDrawer
        grievanceId={selectedGrievanceId}
        token={token}
        principal={principal}
        onClose={() => setSelectedGrievanceId(null)}
        onActionSuccess={() => setRefreshTick((t) => t + 1)}
        onOpenFullDashboard={(gid) => {
          setSelectedGrievanceId(null);
          onOpenCase?.(
            gid,
            queue?.items.map((q) => q.grievance_id),
          );
        }}
      />

      <AdminCommunicateModal
        grievanceId={communicateGrievanceId}
        token={token}
        onClose={() => setCommunicateGrievanceId(null)}
        onSent={() => setRefreshTick((t) => t + 1)}
      />
    </div>
  );
};
