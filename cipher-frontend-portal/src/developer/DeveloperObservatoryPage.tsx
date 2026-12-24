import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { SiteArchitecturalCanvas } from '../components/SiteArchitecturalCanvas';
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Cpu,
  Database,
  ExternalLink,
  Eye,
  Filter,
  History,
  LayoutDashboard,
  List,
  LogOut,
  Pause,
  Play,
  Radio,
  RefreshCw,
  RotateCcw,
  Search,
  Server,
  ShieldAlert,
  ShieldCheck,
  SkipBack,
  SkipForward,
  XCircle,
} from 'lucide-react';
import { CipherLogoMark } from '../components/BrandMark';
import {
  fetchDeveloperHealth,
  fetchExecutionArtifacts,
  fetchExecutionDetail,
  fetchExecutions,
  logoutDeveloper,
  subscribeExecutionStream,
} from './developerApi';
import { JsonInspectorPanel } from './JsonInspectorPanel';
import type {
  ArtifactTabPayload,
  DeveloperHealthResponse,
  DeveloperSession,
  ExecutionEvent,
  ExecutionListResponse,
  ExecutionRunDetail,
  PipelineStageSummary,
  StreamConnectionState,
} from './developerTypes';

type NavSection = 'overview' | 'executions' | 'inspect' | 'health';

export interface DeveloperObservatoryPageProps {
  session: DeveloperSession;
  initialExecutionId?: string;
  onSelectExecutionRoute: (executionId: string | null) => void;
  onLoggedOut: () => void;
  onReturnToLanding: () => void;
}

const STATUS_STYLE: Record<string, string> = {
  COMPLETED: 'bg-[#ECF6F3] text-[#1E6354] border-[#B7DCD2]',
  OK: 'bg-[#ECF6F3] text-[#1E6354] border-[#B7DCD2]',
  RUNNING: 'bg-[#FDF4DE] text-[#8A6836] border-[#EAD3A0]',
  WAITING: 'bg-[#F3F1EC] text-[#5C6778] border-[#DFDBD2]',
  SKIPPED: 'bg-[#F3F1EC] text-[#5C6778] border-[#DFDBD2]',
  NOT_APPLICABLE: 'bg-[#F3F1EC] text-[#4F5D71] border-[#D8D3C9]',
  UNCONFIGURED: 'bg-[#FBF3E4] text-[#8A6836] border-[#E7D0A4]',
  AWAITING_HUMAN: 'bg-[#EEF2F7] text-[#1F3552] border-[#C6D1E0]',
  AWAITING_REVIEW: 'bg-[#EEF2F7] text-[#1F3552] border-[#C6D1E0]',
  OUT_OF_SCOPE: 'bg-[#F3F1EC] text-[#4F5D71] border-[#D8D3C9]',
  DEGRADED: 'bg-[#FDF0E7] text-[#9A4E1C] border-[#ECC8AF]',
  BLOCKED: 'bg-[#FCF3F2] text-[#8B2F2B] border-[#E7C6C4]',
  FAILED: 'bg-[#FCF3F2] text-[#8B2F2B] border-[#E7C6C4]',
  UNAVAILABLE: 'bg-[#FCF3F2] text-[#8B2F2B] border-[#E7C6C4]',
};

function StatusBadge({ status }: { status: string }) {
  const key = (status || 'WAITING').toUpperCase();
  const cls = STATUS_STYLE[key] || STATUS_STYLE.WAITING;
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full border font-mono text-[10.5px] font-medium tracking-[0.06em] whitespace-nowrap ${cls}`}
    >
      {key.replace(/_/g, ' ')}
    </span>
  );
}

function StageIcon({ status }: { status: string }) {
  const key = (status || '').toUpperCase();
  if (key === 'COMPLETED') return <CheckCircle2 className="w-4 h-4 text-[#287B69]" />;
  if (key === 'FAILED' || key === 'BLOCKED') return <XCircle className="w-4 h-4 text-[#B94B47]" />;
  if (key === 'DEGRADED') return <AlertTriangle className="w-4 h-4 text-[#C58A25]" />;
  if (key === 'RUNNING') return <Radio className="w-4 h-4 text-[#B38B52] animate-pulse" />;
  return <Clock className="w-4 h-4 text-[#8E98A6]" />;
}

function formatTime(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

function formatDateTime(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

export const DeveloperObservatoryPage: React.FC<DeveloperObservatoryPageProps> = ({
  session,
  initialExecutionId,
  onSelectExecutionRoute,
  onLoggedOut,
  onReturnToLanding,
}) => {
  const [section, setSection] = useState<NavSection>(
    initialExecutionId ? 'inspect' : 'overview',
  );
  const [listData, setListData] = useState<ExecutionListResponse | null>(null);
  const [health, setHealth] = useState<DeveloperHealthResponse | null>(null);
  const [loadingList, setLoadingList] = useState(false);
  const [loadingHealth, setLoadingHealth] = useState(false);
  const [listError, setListError] = useState<string | null>(null);

  // Filters
  const [searchId, setSearchId] = useState('');
  const [filterDomain, setFilterDomain] = useState('');
  const [filterStatus, setFilterStatus] = useState('');
  const [filterLanguage, setFilterLanguage] = useState('');
  const [filterMode, setFilterMode] = useState('');
  const [offset, setOffset] = useState(0);

  // Active execution inspection
  const [selectedId, setSelectedId] = useState<string | null>(initialExecutionId || null);
  const [detail, setDetail] = useState<ExecutionRunDetail | null>(null);
  const [artifacts, setArtifacts] = useState<ArtifactTabPayload[]>([]);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [selectedStage, setSelectedStage] = useState<string | null>(null);
  const [expandedEventIds, setExpandedEventIds] = useState<Record<string, boolean>>({});

  // Connection & Replay state
  const [connState, setConnState] = useState<StreamConnectionState>('HISTORICAL VIEW');
  const [replayMode, setReplayMode] = useState(false);
  const [replayPlaying, setReplayPlaying] = useState(false);
  const [replayCursor, setReplayCursor] = useState(0);
  const [replaySpeed, setReplaySpeed] = useState(1);
  const replayTimerRef = useRef<number | null>(null);
  const detailReqIdRef = useRef(0);

  const loadExecutions = useCallback(async () => {
    setLoadingList(true);
    setListError(null);
    try {
      const res = await fetchExecutions({
        execution_id: searchId || undefined,
        domain: filterDomain || undefined,
        status: filterStatus || undefined,
        language: filterLanguage || undefined,
        provider: filterMode || undefined,
        limit: 20,
        offset,
      });
      setListData(res);
    } catch (err) {
      setListError(err instanceof Error ? err.message : 'Failed to load executions.');
    } finally {
      setLoadingList(false);
    }
  }, [searchId, filterDomain, filterStatus, filterLanguage, filterMode, offset]);

  const loadHealth = useCallback(async () => {
    setLoadingHealth(true);
    try {
      const res = await fetchDeveloperHealth();
      setHealth(res);
    } catch {
      // keep prior state
    } finally {
      setLoadingHealth(false);
    }
  }, []);

  const loadExecutionDetail = useCallback(async (execId: string) => {
    const reqId = ++detailReqIdRef.current;
    setLoadingDetail(true);
    setDetailError(null);
    try {
      const [det, art] = await Promise.all([
        fetchExecutionDetail(execId),
        fetchExecutionArtifacts(execId),
      ]);
      if (reqId !== detailReqIdRef.current) return;
      setDetail(det);
      setArtifacts(art.artifacts);
      setReplayCursor(det.events.length);
      if (det.stages.length > 0) {
        const firstActive = det.stages.find((s) => s.event_count > 0) ?? det.stages[0];
        setSelectedStage(firstActive.stage);
      }
      setConnState(det.run.status === 'RUNNING' ? 'RECONNECTING' : 'HISTORICAL VIEW');
    } catch (err) {
      if (reqId !== detailReqIdRef.current) return;
      setDetailError(err instanceof Error ? err.message : 'Unable to load execution detail.');
      setDetail(null);
      setArtifacts([]);
    } finally {
      if (reqId === detailReqIdRef.current) {
        setLoadingDetail(false);
      }
    }
  }, []);

  // Sync hash-route execution ID changes (including navigating from System Health or between traces)
  useEffect(() => {
    if (initialExecutionId) {
      setSelectedId(initialExecutionId);
      setSection('inspect');
      setSelectedStage(null);
      setExpandedEventIds({});
      setReplayMode(false);
      setReplayPlaying(false);
    } else if (selectedId && section === 'inspect') {
      setSelectedId(null);
      setDetail(null);
      setArtifacts([]);
      setSection('overview');
    }
  }, [initialExecutionId]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    void loadExecutions();
  }, [loadExecutions]);

  useEffect(() => {
    void loadHealth();
  }, [loadHealth]);

  useEffect(() => {
    if (selectedId) {
      void loadExecutionDetail(selectedId);
    }
  }, [selectedId, loadExecutionDetail]);

  // Live SSE subscription when inspecting an active (non-replay) execution
  useEffect(() => {
    if (!detail || replayMode || section !== 'inspect') return;
    if (detail.run.status !== 'RUNNING') {
      setConnState('HISTORICAL VIEW');
      return;
    }
    const maxSeq = detail.events.reduce((acc, e) => Math.max(acc, e.sequence_no), 0);
    const unsubscribe = subscribeExecutionStream(detail.run.execution_id, maxSeq, {
      onConnectionChange: (st) => setConnState(st),
      onEvent: (evt: ExecutionEvent) => {
        setDetail((prev) => {
          if (!prev || prev.run.execution_id !== evt.execution_id) return prev;
          if (prev.events.some((e) => e.sequence_no === evt.sequence_no)) return prev;
          const nextEvents = [...prev.events, evt].sort((a, b) => a.sequence_no - b.sequence_no);
          return { ...prev, events: nextEvents };
        });
        void fetchExecutionArtifacts(detail.run.execution_id)
          .then((res) => setArtifacts(res.artifacts))
          .catch(() => {});
      },
      onRunStatus: (st) => {
        setDetail((prev) => {
          if (!prev || prev.run.execution_id !== st.execution_id) return prev;
          return {
            ...prev,
            run: {
              ...prev.run,
              status: st.status,
              grievance_id: st.grievance_id ?? prev.run.grievance_id,
            },
          };
        });
      },
    });
    return unsubscribe;
  }, [detail?.run.execution_id, detail?.run.status, replayMode, section]);

  // Read-only Replay timer (purely client-side over persisted events)
  useEffect(() => {
    if (!replayMode || !replayPlaying || !detail) {
      if (replayTimerRef.current !== null) {
        window.clearInterval(replayTimerRef.current);
        replayTimerRef.current = null;
      }
      return;
    }
    const total = detail.events.length;
    if (replayCursor >= total) {
      setReplayPlaying(false);
      return;
    }
    const intervalMs = Math.max(250, Math.round(900 / replaySpeed));
    replayTimerRef.current = window.setInterval(() => {
      setReplayCursor((c) => {
        if (c + 1 >= total) {
          setReplayPlaying(false);
          return total;
        }
        return c + 1;
      });
    }, intervalMs);
    return () => {
      if (replayTimerRef.current !== null) {
        window.clearInterval(replayTimerRef.current);
        replayTimerRef.current = null;
      }
    };
  }, [replayMode, replayPlaying, replaySpeed, replayCursor, detail]);

  const visibleEvents = useMemo(() => {
    if (!detail) return [];
    if (!replayMode) return detail.events;
    return detail.events.slice(0, replayCursor);
  }, [detail, replayMode, replayCursor]);

  const displayedStages: PipelineStageSummary[] = useMemo(() => {
    if (!detail) return [];
    if (!replayMode) return detail.stages;
    const byStage = new Map<string, ExecutionEvent[]>();
    for (const evt of visibleEvents) {
      const arr = byStage.get(evt.stage) || [];
      arr.push(evt);
      byStage.set(evt.stage, arr);
    }
    return detail.stages.map((st) => {
      const evts = byStage.get(st.stage) || [];
      if (evts.length === 0) {
        return { ...st, status: 'WAITING', event_count: 0, duration_ms: null };
      }
      const last = evts[evts.length - 1];
      return {
        ...st,
        status: last.status,
        event_count: evts.length,
        duration_ms: last.duration_ms,
        provider_name: last.provider_name,
        model_name: last.model_name,
      };
    });
  }, [detail, replayMode, visibleEvents]);

  const openExecution = (execId: string) => {
    setReplayMode(false);
    setReplayPlaying(false);
    setSelectedId(execId);
    setSelectedStage(null);
    setSection('inspect');
    onSelectExecutionRoute(execId);
  };

  const handleLogout = async () => {
    try {
      await logoutDeveloper(session.csrf_token);
    } catch {
      // clear view regardless
    }
    onLoggedOut();
  };

  const activeStageObj = displayedStages.find((s) => s.stage === selectedStage) ?? null;
  const activeStageEvents = visibleEvents.filter((e) => e.stage === selectedStage);

  const badgeTone =
    connState === 'LIVE'
      ? 'bg-[#ECF6F3] text-[#1E6354] border-[#B7DCD2]'
      : connState === 'RECONNECTING'
      ? 'bg-[#FDF4DE] text-[#8A6836] border-[#EAD3A0]'
      : connState === 'DISCONNECTED'
      ? 'bg-[#FCF3F2] text-[#8B2F2B] border-[#E7C6C4]'
      : connState === 'REPLAY'
      ? 'bg-[#FBF3E4] text-[#8A6836] border-[#D8BD91]'
      : 'bg-[#F3F1EC] text-[#4F5D71] border-[#D8D3C9]';

  const effectiveConnLabel = replayMode ? 'REPLAY' : connState;

  return (
    <div className="min-h-screen bg-[#F8F7F3] text-[#17283E] flex">
      {/* Persistent Navy Sidebar */}
      <aside className="hidden lg:flex w-[256px] shrink-0 flex-col bg-[#17283E] text-white border-r border-[#1F3552]">
        <div className="px-5 h-[72px] flex items-center gap-2.5 border-b border-white/10">
          <CipherLogoMark size={32} />
          <div className="min-w-0">
            <p className="font-brand text-[16px] font-extrabold tracking-[0.14em] leading-none">
              CIPHER
            </p>
            <p className="font-mono text-[10px] uppercase tracking-[0.15em] text-[#D8BD91] mt-1">
              Developer Observatory
            </p>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {(
            [
              { id: 'overview', label: 'Overview', icon: LayoutDashboard },
              { id: 'executions', label: 'Executions', icon: List },
              { id: 'inspect', label: 'Trace Inspector', icon: Activity },
              { id: 'health', label: 'System Health', icon: Server },
            ] as const
          ).map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setSection(id)}
              className={`w-full flex items-center gap-3 px-3.5 h-10 rounded-xl text-[13.5px] font-medium transition-colors ${
                section === id
                  ? 'bg-white/12 text-white border border-white/15'
                  : 'text-[#C6D1E0] hover:bg-white/6 hover:text-white'
              }`}
            >
              <Icon className="w-4 h-4 text-[#D8BD91]" />
              {label}
            </button>
          ))}
        </nav>

        <div className="p-4 border-t border-white/10 space-y-3">
          <div className="rounded-xl bg-white/6 border border-white/10 p-3 text-[11.5px] text-[#C6D1E0]">
            <p className="inline-flex items-center gap-1.5 text-[#D8BD91] font-mono text-[10px] uppercase tracking-[0.12em]">
              <Eye className="w-3.5 h-3.5" /> Read-Only Role
            </p>
            <p className="mt-1 font-medium text-white truncate">{session.username}</p>
            <p className="text-[10.5px] text-[#9BA9BE] mt-0.5">
              Zero mutation or admin access
            </p>
          </div>
          <button
            type="button"
            onClick={onReturnToLanding}
            className="w-full h-9 rounded-xl border border-white/15 hover:bg-white/8 text-[12.5px] text-[#D8DEE9] inline-flex items-center justify-center gap-2 transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Return to Landing
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="relative flex-1 min-w-0 flex flex-col overflow-x-clip">
        <SiteArchitecturalCanvas mode="supporting" />
        {/* Top Bar */}
        <header className="sticky top-0 z-30 h-[72px] bg-transparent border-0 shadow-none backdrop-blur-none px-4 sm:px-7 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="lg:hidden flex items-center gap-2">
              <CipherLogoMark size={28} />
            </div>
            <div className="min-w-0">
              <h1 className="font-display text-[15px] sm:text-[19px] font-bold tracking-tight text-[#17283E] truncate">
                {section === 'overview' && 'Execution Overview'}
                {section === 'executions' && 'Persisted Execution Runs'}
                {section === 'inspect' && 'MASTER Execution Trace'}
                {section === 'health' && 'Runtime & Infrastructure Health'}
              </h1>
              <p className="hidden sm:block text-[11.5px] text-[#697586]">
                Real backend event stream · Server-side redaction active
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <span
              className={`hidden sm:inline-flex items-center gap-1.5 px-2.5 h-7 rounded-full border font-mono text-[10.5px] tracking-[0.08em] ${badgeTone}`}
            >
              {effectiveConnLabel === 'LIVE' && (
                <span className="w-1.5 h-1.5 rounded-full bg-[#287B69] animate-pulse" />
              )}
              {effectiveConnLabel}
            </span>
            <button
              type="button"
              onClick={() => {
                void loadExecutions();
                void loadHealth();
                if (selectedId) void loadExecutionDetail(selectedId);
              }}
              className="inline-flex items-center gap-1.5 px-3 h-9 rounded-xl border border-[#DCD6C9] bg-white hover:bg-[#F6F1E7] text-[12.5px] font-medium text-[#17283E]"
              title="Refresh data"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Refresh</span>
            </button>
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 px-3 h-9 rounded-xl bg-[#17283E] hover:bg-[#1F3552] text-white text-[12.5px] font-medium whitespace-nowrap shrink-0"
            >
              <LogOut className="w-3.5 h-3.5 text-[#D8BD91] shrink-0" />
              Sign Out
            </button>
          </div>
        </header>

        {/* Mobile section tabs */}
        <div className="lg:hidden border-b border-[#E8E4DC] bg-white px-4 py-2 flex gap-1.5 overflow-x-auto">
          {(['overview', 'executions', 'inspect', 'health'] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setSection(tab)}
              className={`px-3 py-1.5 rounded-lg text-[12px] font-medium capitalize whitespace-nowrap ${
                section === tab ? 'bg-[#17283E] text-white' : 'bg-[#F8F7F3] text-[#4F5D71]'
              }`}
            >
              {tab}
            </button>
          ))}
        </div>

        <main className="relative z-10 flex-1 p-4 sm:p-7 max-w-[1440px] w-full mx-auto space-y-6">
          {/* OVERVIEW */}
          {(section === 'overview' || section === 'executions') && (
            <>
              {section === 'overview' && (
                <div className="grid grid-cols-2 lg:grid-cols-5 gap-3.5">
                  {[
                    { label: 'Total Executions', value: listData?.stats.total ?? '—', tone: 'text-[#17283E]' },
                    { label: 'Running Now', value: listData?.stats.running ?? '—', tone: 'text-[#8A6836]' },
                    { label: 'Resolved / Completed', value: listData?.stats.completed ?? '—', tone: 'text-[#287B69]' },
                    { label: 'Approved / Rejected', value: listData?.stats ? `${listData.stats.approved_by_human ?? 0} / ${listData.stats.rejected_by_human ?? 0}` : '—', tone: 'text-[#1E6354]' },
                    { label: 'Failed / Degraded', value: listData?.stats.failed_or_degraded ?? '—', tone: 'text-[#B94B47]' },
                    { label: 'Awaiting Human', value: listData?.stats.awaiting_human_or_review ?? '—', tone: 'text-[#1F3552]' },
                    { label: 'Awaiting Citizen', value: listData?.stats.awaiting_citizen ?? '—', tone: 'text-[#8A6836]' },
                  ].map((card) => (
                    <div
                      key={card.label}
                      className="rounded-2xl border border-[#E8E4DC] bg-white p-4 shadow-[0_6px_20px_rgba(23,40,62,0.03)]"
                    >
                      <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-[#697586]">
                        {card.label}
                      </p>
                      <p className={`mt-2 font-display text-[26px] font-bold tracking-tight ${card.tone}`}>
                        {card.value}
                      </p>
                    </div>
                  ))}
                </div>
              )}

              {/* Compact Health Strip on Overview */}
              {section === 'overview' && health && (
                <div className="rounded-2xl border border-[#E8E4DC] bg-white p-4">
                  <div className="flex items-center justify-between mb-3">
                    <p className="font-mono text-[10.5px] uppercase tracking-[0.15em] text-[#8A6836]">
                      Live Component Readiness
                    </p>
                    <StatusBadge status={health.overall_status} />
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
                    {health.components.map((comp) => (
                      <div
                        key={comp.component}
                        className="rounded-xl border border-[#ECE7DD] bg-[#FBF9F4] px-3.5 py-2.5 flex items-start justify-between gap-2"
                      >
                        <div className="min-w-0">
                          <p className="text-[12.5px] font-semibold text-[#17283E] capitalize">
                            {comp.component.replace(/_/g, ' ')}
                          </p>
                          <p className="text-[11.5px] text-[#697586] truncate">{comp.detail}</p>
                        </div>
                        <StatusBadge status={comp.status} />
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Filter Bar & Executions Table */}
              <div className="rounded-2xl border border-[#E8E4DC] bg-white overflow-hidden">
                <div className="p-4 border-b border-[#E8E4DC] bg-[#FBF9F4] flex flex-wrap items-center gap-2.5">
                  <div className="relative flex-1 min-w-[210px]">
                    <Search className="w-4 h-4 text-[#8E98A6] absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type="text"
                      value={searchId}
                      onChange={(e) => {
                        setOffset(0);
                        setSearchId(e.target.value);
                      }}
                      placeholder="Search execution_id, grievance_id, conversation_id..."
                      className="w-full h-9 pl-9 pr-3 rounded-xl border border-[#DCD6C9] bg-white text-[13px] text-[#17283E] placeholder:text-[#8E98A6] focus:outline-none focus:border-[#B38B52]"
                    />
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Filter className="w-3.5 h-3.5 text-[#8A6836]" />
                    <select
                      value={filterDomain}
                      onChange={(e) => {
                        setOffset(0);
                        setFilterDomain(e.target.value);
                      }}
                      className="h-9 px-2.5 rounded-xl border border-[#DCD6C9] bg-white text-[12.5px] text-[#17283E]"
                    >
                      <option value="">All Domains</option>
                      <option value="CYBERCRIME">CYBERCRIME</option>
                      <option value="ONLINE_FRAUD">ONLINE_FRAUD</option>
                      <option value="WOMEN_SAFETY">WOMEN_SAFETY</option>
                      <option value="CHILD_SAFETY">CHILD_SAFETY</option>
                    </select>
                    <select
                      value={filterStatus}
                      onChange={(e) => {
                        setOffset(0);
                        setFilterStatus(e.target.value);
                      }}
                      className="h-9 px-2.5 rounded-xl border border-[#DCD6C9] bg-white text-[12.5px] text-[#17283E]"
                    >
                      <option value="">All Statuses</option>
                      <option value="RUNNING">RUNNING</option>
                      <option value="AWAITING_REVIEW">AWAITING_REVIEW</option>
                      <option value="AWAITING_HUMAN">AWAITING_HUMAN</option>
                      <option value="COMPLETED">COMPLETED</option>
                      <option value="APPROVED_BY_HUMAN">APPROVED_BY_HUMAN</option>
                      <option value="REJECTED_BY_HUMAN">REJECTED_BY_HUMAN</option>
                      <option value="AWAITING_HUMAN">AWAITING_HUMAN</option>
                      <option value="CLARIFICATION_REQUIRED">CLARIFICATION_REQUIRED</option>
                      <option value="DEGRADED">DEGRADED</option>
                      <option value="FAILED">FAILED</option>
                      <option value="OUT_OF_SCOPE">OUT_OF_SCOPE</option>
                    </select>
                    <input
                      type="text"
                      value={filterLanguage}
                      onChange={(e) => {
                        setOffset(0);
                        setFilterLanguage(e.target.value);
                      }}
                      placeholder="Language"
                      className="w-28 h-9 px-2.5 rounded-xl border border-[#DCD6C9] bg-white text-[12.5px] text-[#17283E]"
                    />
                    <select
                      value={filterMode}
                      onChange={(e) => {
                        setOffset(0);
                        setFilterMode(e.target.value);
                      }}
                      className="h-9 px-2.5 rounded-xl border border-[#DCD6C9] bg-white text-[12.5px] text-[#17283E]"
                    >
                      <option value="">All Providers</option>
                      <option value="Sarvam">Sarvam (Online)</option>
                      <option value="Ollama">Ollama (Offline)</option>
                    </select>
                  </div>
                </div>

                {listError && (
                  <div className="p-4 text-[13px] text-[#8B2F2B] bg-[#FCF3F2] border-b border-[#E7C6C4]">
                    {listError}
                  </div>
                )}

                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-[#E8E4DC] bg-[#F8F7F3] font-mono text-[10.5px] uppercase tracking-[0.12em] text-[#5C6778]">
                        <th className="px-4 py-3">Execution / Grievance</th>
                        <th className="px-4 py-3">Domain</th>
                        <th className="px-4 py-3">Language</th>
                        <th className="px-4 py-3">Runtime</th>
                        <th className="px-4 py-3">Status</th>
                        <th className="px-4 py-3">Events</th>
                        <th className="px-4 py-3">Updated</th>
                        <th className="px-4 py-3" />
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#EFECE4] text-[13px]">
                      {loadingList && !listData ? (
                        <tr>
                          <td colSpan={8} className="px-4 py-10 text-center text-[#697586]">
                            Loading execution records...
                          </td>
                        </tr>
                      ) : !listData || listData.items.length === 0 ? (
                        <tr>
                          <td colSpan={8} className="px-4 py-10 text-center text-[#697586]">
                            No persisted executions match the current filters. Submit a grievance
                            through the Citizen Portal to generate a live MASTER trace.
                          </td>
                        </tr>
                      ) : (
                        listData.items.map((row) => (
                          <tr
                            key={row.execution_id}
                            onClick={() => openExecution(row.execution_id)}
                            className="hover:bg-[#FBF8F1] cursor-pointer transition-colors"
                          >
                            <td className="px-4 py-3">
                              <p className="font-mono text-[12px] font-semibold text-[#17283E]">
                                {row.execution_id}
                              </p>
                              <p className="text-[11.5px] text-[#697586]">
                                {row.grievance_id || row.conversation_id || 'Unregistered draft'}
                              </p>
                            </td>
                            <td className="px-4 py-3">
                              <span className="text-[12.5px] font-medium text-[#17283E]">
                                {row.primary_domain || 'Pending'}
                              </span>
                              {row.is_restricted_domain && (
                                <span className="ml-1.5 inline-flex items-center px-1.5 py-0.5 rounded bg-[#FCF3F2] text-[#8B2F2B] font-mono text-[9.5px]">
                                  REDACTED
                                </span>
                              )}
                            </td>
                            <td className="px-4 py-3 text-[12px] text-[#4F5D71]">
                              {row.detected_language && row.preferred_language && row.detected_language !== row.preferred_language
                                ? `${row.detected_language} → ${row.preferred_language}`
                                : row.preferred_language || row.detected_language || '—'}
                            </td>
                            <td className="px-4 py-3 text-[12px] text-[#4F5D71]">
                              {row.provider_name ? (
                                <>
                                  <p className="font-medium text-[#17283E]">{row.provider_name}</p>
                                  <p className="font-mono text-[10.5px] text-[#697586]">
                                    {row.model_name || row.runtime_mode || ''}
                                  </p>
                                </>
                              ) : (
                                row.runtime_mode || '—'
                              )}
                            </td>
                            <td className="px-4 py-3">
                              <StatusBadge status={row.status} />
                            </td>
                            <td className="px-4 py-3 font-mono text-[12px] text-[#17283E]">
                              {row.event_count}
                            </td>
                            <td className="px-4 py-3 text-[11.5px] text-[#697586] whitespace-nowrap">
                              {formatDateTime(row.updated_at)}
                            </td>
                            <td className="px-4 py-3 text-right">
                              <span className="text-[12px] font-medium text-[#8A6836]">Inspect →</span>
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>

                {listData && listData.total > listData.limit && (
                  <div className="px-4 py-3 border-t border-[#E8E4DC] flex items-center justify-between text-[12.5px] text-[#4F5D71]">
                    <span>
                      Showing {offset + 1}–{Math.min(offset + listData.items.length, listData.total)}{' '}
                      of {listData.total}
                    </span>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={offset === 0}
                        onClick={() => setOffset(Math.max(0, offset - 20))}
                        className="px-3 h-8 rounded-lg border border-[#DCD6C9] bg-white disabled:opacity-40"
                      >
                        Prev
                      </button>
                      <button
                        type="button"
                        disabled={offset + 20 >= listData.total}
                        onClick={() => setOffset(offset + 20)}
                        className="px-3 h-8 rounded-lg border border-[#DCD6C9] bg-white disabled:opacity-40"
                      >
                        Next
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </>
          )}

          {/* TRACE INSPECTOR */}
          {section === 'inspect' && (
            <>
              {!selectedId ? (
                <div className="rounded-2xl border border-[#E8E4DC] bg-white p-10 text-center">
                  <Activity className="w-8 h-8 text-[#B38B52] mx-auto mb-3" />
                  <h2 className="font-display text-[18px] font-bold text-[#17283E]">
                    Select an Execution to Inspect
                  </h2>
                  <p className="mt-1 text-[13.5px] text-[#697586] max-w-md mx-auto">
                    Choose any live or historical run from the Executions list to observe its
                    pipeline stages, redacted JSON artifacts, and decision explanations.
                  </p>
                  <button
                    type="button"
                    onClick={() => setSection('executions')}
                    className="mt-4 px-4 h-10 rounded-xl bg-[#17283E] text-white text-[13px] font-semibold"
                  >
                    Browse Executions
                  </button>
                </div>
              ) : loadingDetail && !detail ? (
                <div className="rounded-2xl border border-[#E8E4DC] bg-white p-10 text-center text-[#697586]">
                  Loading execution trace...
                </div>
              ) : detailError ? (
                <div className="rounded-2xl border border-[#E7C6C4] bg-[#FCF3F2] p-6 text-[#8B2F2B]">
                  {detailError}
                </div>
              ) : detail ? (
                <div className="space-y-5">
                  {/* Replay banner (visually distinct from LIVE) */}
                  {replayMode && (
                    <div className="rounded-2xl border border-[#D8BD91] bg-[#FBF3E4] px-4 py-3 flex flex-wrap items-center justify-between gap-3">
                      <div className="flex items-center gap-2.5 text-[#6D5023]">
                        <History className="w-4 h-4 shrink-0" />
                        <span className="font-mono text-[11px] uppercase tracking-[0.14em] font-bold">
                          Read-Only Replay Mode
                        </span>
                        <span className="text-[12.5px]">
                          Replaying persisted events ({replayCursor} / {detail.events.length}) — zero
                          AI or database mutations.
                        </span>
                      </div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => {
                            setReplayPlaying(false);
                            setReplayCursor(0);
                          }}
                          className="p-1.5 rounded-lg border border-[#D8BD91] bg-white hover:bg-[#F6F1E7]"
                          title="Reset replay"
                        >
                          <RotateCcw className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setReplayPlaying(false);
                            setReplayCursor((c) => Math.max(0, c - 1));
                          }}
                          className="p-1.5 rounded-lg border border-[#D8BD91] bg-white hover:bg-[#F6F1E7]"
                          title="Step back"
                        >
                          <SkipBack className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            if (replayCursor >= detail.events.length) setReplayCursor(0);
                            setReplayPlaying((p) => !p);
                          }}
                          className="inline-flex items-center gap-1 px-3 h-8 rounded-lg bg-[#17283E] text-white text-[12px] font-medium"
                        >
                          {replayPlaying ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
                          {replayPlaying ? 'Pause' : 'Play'}
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setReplayPlaying(false);
                            setReplayCursor((c) => Math.min(detail.events.length, c + 1));
                          }}
                          className="p-1.5 rounded-lg border border-[#D8BD91] bg-white hover:bg-[#F6F1E7]"
                          title="Step forward"
                        >
                          <SkipForward className="w-3.5 h-3.5" />
                        </button>
                        <select
                          value={replaySpeed}
                          onChange={(e) => setReplaySpeed(Number(e.target.value))}
                          className="h-8 px-2 rounded-lg border border-[#D8BD91] bg-white text-[12px]"
                        >
                          <option value={0.5}>0.5x</option>
                          <option value={1}>1x</option>
                          <option value={2}>2x</option>
                          <option value={4}>4x</option>
                        </select>
                      </div>
                    </div>
                  )}

                  {/* Run Header */}
                  <div className="rounded-2xl border border-[#E8E4DC] bg-white p-5 flex flex-wrap items-start justify-between gap-4">
                    <div className="space-y-1.5 min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          onClick={() => setSection('executions')}
                          className="text-[12px] font-medium text-[#8A6836] hover:underline"
                        >
                          ← All Executions
                        </button>
                        <StatusBadge status={detail.run.status} />
                        {detail.run.is_restricted_domain && (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full border border-[#E7C6C4] bg-[#FCF3F2] font-mono text-[10px] text-[#8B2F2B]">
                            <ShieldAlert className="w-3 h-3" /> RESTRICTED REDACTION
                          </span>
                        )}
                      </div>
                      <h2 className="font-mono text-[18px] font-bold text-[#17283E] break-all">
                        {detail.run.execution_id}
                      </h2>
                      <div className="flex flex-wrap gap-x-5 gap-y-1 text-[12.5px] text-[#4F5D71]">
                        <span>
                          Grievance:{' '}
                          <strong className="font-mono text-[#17283E]">
                            {detail.run.grievance_id || 'Unregistered Draft'}
                          </strong>
                        </span>
                        <span>
                          Domain:{' '}
                          <strong className="text-[#17283E]">
                            {detail.run.primary_domain || 'Pending'}
                          </strong>
                        </span>
                        <span>
                          Language:{' '}
                          <strong className="text-[#17283E]">
                            {detail.run.detected_language || '—'} →{' '}
                            {detail.run.preferred_language || '—'}
                          </strong>
                        </span>
                        <span>
                          Runtime:{' '}
                          <strong className="text-[#17283E]">
                            {detail.run.provider_name
                              ? `${detail.run.provider_name} (${detail.run.model_name || detail.run.runtime_mode || ''})`
                              : detail.run.runtime_mode || '—'}
                          </strong>
                        </span>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          setReplayPlaying(false);
                          if (!replayMode) {
                            setReplayCursor(0);
                            setReplayMode(true);
                          } else {
                            setReplayMode(false);
                            setReplayCursor(detail.events.length);
                          }
                        }}
                        className={`inline-flex items-center gap-1.5 px-3.5 h-9 rounded-xl border text-[12.5px] font-medium transition-colors ${
                          replayMode
                            ? 'bg-[#17283E] text-white border-[#17283E]'
                            : 'bg-[#FBF8F1] text-[#17283E] border-[#D8BD91] hover:bg-[#F3EBDC]'
                        }`}
                      >
                        <History className="w-3.5 h-3.5" />
                        {replayMode ? 'Exit Replay' : 'Replay Execution'}
                      </button>
                    </div>
                  </div>

                  {/* Structured Governance & HITL Summary (3-col desktop to avoid mid-word wrapping) */}
                  {detail.governance_summary && (
                    <div className="rounded-2xl border border-[#E8E4DC] bg-white p-5">
                      <p className="font-mono text-[10.5px] uppercase tracking-[0.16em] text-[#8A6836] mb-3">
                        Governance, Policy & HITL Summary
                      </p>
                      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-[12px]">
                        <div className="rounded-xl border border-[#ECE7DD] bg-[#FBF9F4] p-3 min-w-0">
                          <p className="text-[10.5px] text-[#697586]">Policy Decision</p>
                          <p
                            className="font-mono font-semibold text-[#17283E] truncate mt-0.5"
                            title={detail.governance_summary.policy_status || 'UNAVAILABLE'}
                          >
                            {detail.governance_summary.policy_status || 'UNAVAILABLE'}
                          </p>
                          {detail.governance_summary.policy_decision_id && (
                            <p
                              className="font-mono text-[10.5px] text-[#697586] truncate mt-0.5"
                              title={detail.governance_summary.policy_decision_id}
                            >
                              {detail.governance_summary.policy_decision_id}
                            </p>
                          )}
                        </div>
                        <div className="rounded-xl border border-[#ECE7DD] bg-[#FBF9F4] p-3 min-w-0">
                          <p className="text-[10.5px] text-[#697586]">Confidence</p>
                          <p className="font-mono font-semibold text-[#17283E] mt-0.5">
                            {typeof detail.governance_summary.classification_confidence === 'number'
                              ? `${(detail.governance_summary.classification_confidence * 100).toFixed(1)}%`
                              : '—'}
                          </p>
                          {detail.governance_summary.last_hitl_decision && (
                            <p
                              className="font-mono text-[10.5px] text-[#697586] truncate mt-0.5"
                              title={detail.governance_summary.last_hitl_decision}
                            >
                              {detail.governance_summary.last_hitl_decision}
                            </p>
                          )}
                        </div>
                        <div className="rounded-xl border border-[#ECE7DD] bg-[#FBF9F4] p-3 min-w-0">
                          <p className="text-[10.5px] text-[#697586]">Grievance Status</p>
                          <p
                            className="font-mono font-semibold text-[#17283E] truncate mt-0.5"
                            title={detail.governance_summary.grievance_status || '—'}
                          >
                            {detail.governance_summary.grievance_status || '—'}
                          </p>
                        </div>
                        <div className="rounded-xl border border-[#ECE7DD] bg-[#FBF9F4] p-3 min-w-0">
                          <p className="text-[10.5px] text-[#697586]">Department</p>
                          <p
                            className="font-mono font-semibold text-[#17283E] truncate mt-0.5"
                            title={detail.governance_summary.recommended_department || '—'}
                          >
                            {detail.governance_summary.recommended_department || '—'}
                          </p>
                        </div>
                        <div className="rounded-xl border border-[#ECE7DD] bg-[#FBF9F4] p-3 min-w-0">
                          <p className="text-[10.5px] text-[#697586]">Assigned Officer</p>
                          <p
                            className="font-mono font-semibold text-[#17283E] truncate mt-0.5"
                            title={detail.governance_summary.assigned_officer_id || '—'}
                          >
                            {detail.governance_summary.assigned_officer_id || '—'}
                          </p>
                        </div>
                        <div className="rounded-xl border border-[#ECE7DD] bg-[#FBF9F4] p-3 min-w-0">
                          <p className="text-[10.5px] text-[#697586]">Work Order</p>
                          <p
                            className="font-mono font-semibold text-[#17283E] truncate mt-0.5"
                            title={detail.governance_summary.work_order_id || 'NONE'}
                          >
                            {detail.governance_summary.work_order_id || 'NONE'}
                          </p>
                          {detail.governance_summary.work_order_status && (
                            <p className="font-mono text-[10.5px] text-[#1D5E50] mt-0.5">
                              {detail.governance_summary.work_order_status}
                            </p>
                          )}
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Connected MASTER Pipeline Stepper */}
                  <div className="rounded-2xl border border-[#E8E4DC] bg-white p-5">
                    <p className="font-mono text-[10.5px] uppercase tracking-[0.16em] text-[#8A6836] mb-3.5">
                      MASTER Pipeline Trace (click any stage to inspect)
                    </p>
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5">
                      {displayedStages.map((st, idx) => {
                        const isSelected = selectedStage === st.stage;
                        return (
                          <button
                            key={st.stage}
                            type="button"
                            onClick={() => setSelectedStage(st.stage)}
                            className={`text-left rounded-xl border p-3 transition-all min-w-0 overflow-hidden ${
                              isSelected
                                ? 'border-[#B38B52] bg-[#FBF8F1] ring-2 ring-[#B38B52]/20'
                                : 'border-[#E8E4DC] bg-white hover:bg-[#F8F7F3]'
                            }`}
                          >
                            <div className="flex items-center justify-between gap-2 mb-1.5">
                              <span className="font-mono text-[10px] text-[#8E98A6]">
                                {String(idx + 1).padStart(2, '0')}
                              </span>
                              <StageIcon status={st.status} />
                            </div>
                            <p className="text-[12.5px] font-semibold text-[#17283E] leading-snug break-words">
                              {st.label}
                            </p>
                            <div className="mt-2 flex flex-wrap items-center justify-between gap-x-1.5 gap-y-1">
                              <StatusBadge status={st.status} />
                              {st.duration_ms !== null && st.duration_ms !== undefined && (
                                <span className="font-mono text-[10px] text-[#697586] whitespace-nowrap">
                                  {st.duration_ms}ms
                                </span>
                              )}
                            </div>
                          </button>
                        );
                      })}
                    </div>

                    {activeStageObj && (
                      <div className="mt-4 pt-4 border-t border-[#EFECE4] grid grid-cols-1 lg:grid-cols-3 gap-4">
                        <div className="lg:col-span-2 space-y-2">
                          <div className="flex flex-wrap items-center gap-2">
                            <h3 className="text-[14px] font-bold text-[#17283E]">
                              {activeStageObj.label}
                            </h3>
                            <StatusBadge status={activeStageObj.status} />
                            {activeStageObj.provider_name && (
                              <span className="font-mono text-[11px] text-[#697586]">
                                {activeStageObj.provider_name}
                                {activeStageObj.model_name ? ` · ${activeStageObj.model_name}` : ''}
                              </span>
                            )}
                          </div>
                          <p className="text-[13px] text-[#4F5D71] leading-relaxed">
                            {activeStageObj.explanation ||
                              (activeStageObj.event_count === 0
                                ? 'This stage has not executed yet for this run.'
                                : `Recorded ${activeStageObj.event_count} event(s).`)}
                          </p>
                          {activeStageObj.error_detail && (
                            <p className="text-[12px] font-mono text-[#8B2F2B] bg-[#FCF3F2] border border-[#E7C6C4] rounded-lg px-3 py-2">
                              {activeStageObj.error_detail}
                            </p>
                          )}
                        </div>
                        <div className="rounded-xl border border-[#ECE7DD] bg-[#FBF9F4] p-3 text-[12px] space-y-1">
                          <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-[#8A6836]">
                            Stage Telemetry
                          </p>
                          <p>Agent: <strong className="text-[#17283E]">{activeStageObj.agent_name || '—'}</strong></p>
                          <p>Events: <strong className="font-mono">{activeStageEvents.length}</strong></p>
                          <p>Started: <span className="font-mono">{formatTime(activeStageObj.started_at)}</span></p>
                          <p>Completed: <span className="font-mono">{formatTime(activeStageObj.completed_at)}</span></p>
                        </div>
                      </div>
                    )}
                  </div>

                  {/* Dedicated JSON Inspector */}
                  <JsonInspectorPanel
                    artifacts={artifacts}
                    isRestrictedDomain={detail.run.is_restricted_domain}
                  />

                  {/* Decision Explanation + Trace Metadata */}
                  <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
                    <div className="lg:col-span-2 rounded-2xl border border-[#E8E4DC] bg-white p-5">
                      <p className="font-mono text-[10.5px] uppercase tracking-[0.16em] text-[#8A6836] mb-3">
                        Decision Explanation Panel
                      </p>
                      {detail.explanations.length === 0 ? (
                        <p className="text-[13px] text-[#697586]">
                          No agent decision explanations recorded yet.
                        </p>
                      ) : (
                        <div className="space-y-3">
                          {detail.explanations.map((exp) => (
                            <div
                              key={exp.stage}
                              className="rounded-xl border border-[#ECE7DD] bg-[#FBF9F4] p-3.5"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
                                <span className="text-[13px] font-semibold text-[#17283E]">
                                  {exp.title}
                                </span>
                                <StatusBadge status={exp.status} />
                              </div>
                              <p className="text-[12.5px] text-[#4F5D71] leading-relaxed">
                                {exp.summary}
                              </p>
                              {exp.details.length > 0 && (
                                <ul className="mt-2 space-y-0.5 text-[11.5px] text-[#5C6778]">
                                  {exp.details.map((d, i) => (
                                    <li key={i} className="font-mono">
                                      · {d}
                                    </li>
                                  ))}
                                </ul>
                              )}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    <div className="rounded-2xl border border-[#E8E4DC] bg-white p-5 space-y-3 h-fit">
                      <p className="font-mono text-[10.5px] uppercase tracking-[0.16em] text-[#8A6836]">
                        Trace & Correlation IDs
                      </p>
                      <div className="space-y-2 text-[12px]">
                        {[
                          { label: 'execution_id', val: detail.trace.execution_id },
                          { label: 'trace_id', val: detail.trace.trace_id || '—' },
                          { label: 'conversation_id', val: detail.trace.conversation_id || '—' },
                          { label: 'grievance_id', val: detail.trace.grievance_id || 'Unregistered' },
                        ].map((item) => (
                          <div key={item.label} className="rounded-lg bg-[#F8F7F3] px-3 py-2 border border-[#ECE7DD]">
                            <p className="font-mono text-[10px] uppercase text-[#697586]">{item.label}</p>
                            <p className="font-mono text-[12px] text-[#17283E] break-all mt-0.5">{item.val}</p>
                          </div>
                        ))}
                      </div>
                      <div className="pt-2 border-t border-[#ECE7DD] text-[12px]">
                        <p className="text-[#697586]">
                          LangSmith Tracing:{' '}
                          <strong className="text-[#17283E]">
                            {detail.trace.langsmith_enabled
                              ? detail.trace.langsmith_project || 'Enabled'
                              : 'Not configured'}
                          </strong>
                        </p>
                        {detail.trace.langsmith_url && (
                          <a
                            href={detail.trace.langsmith_url}
                            target="_blank"
                            rel="noreferrer"
                            className="mt-2 inline-flex items-center gap-1.5 text-[#8A6836] font-medium hover:underline"
                          >
                            Open LangSmith <ExternalLink className="w-3.5 h-3.5" />
                          </a>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* Chronological Event Log */}
                  <div className="rounded-2xl border border-[#E8E4DC] bg-white overflow-hidden">
                    <div className="px-5 py-3.5 border-b border-[#E8E4DC] bg-[#FBF9F4] flex items-center justify-between">
                      <p className="font-mono text-[10.5px] uppercase tracking-[0.16em] text-[#8A6836]">
                        Chronological Append-Only Event Log ({visibleEvents.length} events)
                      </p>
                      <span className="font-mono text-[10.5px] text-[#697586]">
                        Ordered by sequence_no ASC
                      </span>
                    </div>
                    <div className="divide-y divide-[#EFECE4]">
                      {visibleEvents.map((evt) => {
                        const open = Boolean(expandedEventIds[evt.event_id]);
                        return (
                          <div key={evt.event_id} className="text-[12.5px]">
                            <button
                              type="button"
                              onClick={() =>
                                setExpandedEventIds((m) => ({ ...m, [evt.event_id]: !m[evt.event_id] }))
                              }
                              className="w-full text-left px-4 py-2.5 hover:bg-[#FBF8F1] flex flex-wrap items-center gap-2.5"
                            >
                              {open ? (
                                <ChevronDown className="w-3.5 h-3.5 text-[#8A6836]" />
                              ) : (
                                <ChevronRight className="w-3.5 h-3.5 text-[#8A6836]" />
                              )}
                              <span className="font-mono text-[11px] font-bold text-[#8A6836] w-8">
                                #{evt.sequence_no}
                              </span>
                              <span className="font-mono text-[11px] text-[#697586]">
                                {formatTime(evt.created_at)}
                              </span>
                              <span className="font-semibold text-[#17283E]">{evt.event_type}</span>
                              <span className="text-[#4F5D71] font-mono text-[11px]">
                                ({evt.agent_name})
                              </span>
                              <StatusBadge status={evt.status} />
                              {evt.duration_ms !== null && evt.duration_ms !== undefined && (
                                <span className="font-mono text-[11px] text-[#697586] ml-auto">
                                  {evt.duration_ms} ms
                                </span>
                              )}
                            </button>
                            {open && (
                              <div className="px-6 py-3 bg-[#FBFBF9] border-t border-[#EFECE4] space-y-2">
                                {evt.error_detail && (
                                  <p className="font-mono text-[11.5px] text-[#8B2F2B]">
                                    Error: {evt.error_detail}
                                  </p>
                                )}
                                <pre className="font-mono text-[11px] leading-relaxed text-[#17283E] whitespace-pre-wrap break-words max-h-[260px] overflow-auto">
                                  {JSON.stringify(
                                    {
                                      provider: evt.provider_name,
                                      model: evt.model_name,
                                      runtime_mode: evt.runtime_mode,
                                      input: evt.sanitized_input,
                                      output: evt.sanitized_output,
                                    },
                                    null,
                                    2,
                                  )}
                                </pre>
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                </div>
              ) : null}
            </>
          )}

          {/* SYSTEM HEALTH */}
          {section === 'health' && (
            <div className="space-y-4">
              <div className="rounded-2xl border border-[#E8E4DC] bg-white p-5 flex items-center justify-between">
                <div>
                  <p className="font-mono text-[10.5px] uppercase tracking-[0.16em] text-[#8A6836]">
                    Live Infrastructure Diagnostics
                  </p>
                  <p className="text-[13.5px] text-[#4F5D71] mt-0.5">
                    Measured directly from PostgreSQL, Ollama, OPA v1, and backend configuration.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => void loadHealth()}
                  disabled={loadingHealth}
                  className="inline-flex items-center gap-1.5 px-3.5 h-9 rounded-xl border border-[#DCD6C9] bg-[#FBF8F1] hover:bg-[#F3EBDC] text-[12.5px] font-medium"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${loadingHealth ? 'animate-spin' : ''}`} />
                  Re-check
                </button>
              </div>

              {health && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {health.components.map((comp) => {
                    const Icon =
                      comp.component === 'database'
                        ? Database
                        : comp.component === 'ollama'
                        ? Cpu
                        : comp.component === 'opa'
                        ? ShieldCheck
                        : Server;
                    return (
                      <div
                        key={comp.component}
                        className="rounded-2xl border border-[#E8E4DC] bg-white p-5 space-y-3"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="flex items-center gap-2.5">
                            <div className="w-9 h-9 rounded-xl bg-[#F6F1E7] text-[#17283E] flex items-center justify-center">
                              <Icon className="w-4 h-4 text-[#8A6836]" />
                            </div>
                            <div>
                              <h3 className="text-[14px] font-bold text-[#17283E] capitalize">
                                {comp.component.replace(/_/g, ' ')}
                              </h3>
                              <p className="text-[12px] text-[#697586]">{comp.detail}</p>
                            </div>
                          </div>
                          <StatusBadge status={comp.status} />
                        </div>
                        {Object.keys(comp.metrics || {}).length > 0 && (
                          <pre className="rounded-xl bg-[#FBF9F4] border border-[#ECE7DD] p-3 font-mono text-[11px] text-[#17283E] overflow-auto max-h-[180px]">
                            {JSON.stringify(comp.metrics, null, 2)}
                          </pre>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}
        </main>
      </div>
    </div>
  );
};
