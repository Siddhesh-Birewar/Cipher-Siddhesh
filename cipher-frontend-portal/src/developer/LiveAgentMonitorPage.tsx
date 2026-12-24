import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Cpu,
  Database,
  ExternalLink,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Wifi,
  WifiOff,
} from 'lucide-react';
import '../components/affectui/cipher-affectui-theme.css';
import { CodeBlock } from '../components/affectui/code-block-clean';
import { DecisionInbox, type Decision } from '../components/affectui/decision-inbox-clean';
import {
  FilterMenu,
  type FilterGroup,
  type FilterValue,
} from '../components/affectui/filter-menu-clean';
import { ThinkingLoader } from '../components/affectui/thinking-loader-clean';
import {
  CipherIntelligenceNetwork,
  type CipherToolNode,
  type ExecutionNodeDetail,
  type HitlGateNode,
  type InfraDependency,
  type LiveStreamEventItem,
  type LiveToolSignal,
  type MasterAgentNode,
  type ParallelPair,
  type SignalKind,
} from './CipherIntelligenceNetwork';

interface ExecutionOption {
  execution_id: string;
  grievance_id: string | null;
  status: string;
  primary_domain: string | null;
  updated_at: string;
}

interface ExecutionGraphResponse {
  execution_id: string;
  grievance_id: string | null;
  run_status: string;
  primary_domain: string | null;
  provider_name: string | null;
  model_name: string | null;
  is_restricted_domain: boolean;
  total_events: number;
  parallel_pairs: ParallelPair[];
  parallel_detected: boolean;
  nodes: Record<string, ExecutionNodeDetail>;
}

function readExecIdFromHash(): string {
  if (typeof window === 'undefined') return '';
  const hash = window.location.hash || '';
  const qIdx = hash.indexOf('?');
  if (qIdx < 0) return '';
  const params = new URLSearchParams(hash.slice(qIdx + 1));
  return params.get('execution_id') || '';
}

function writeExecIdToHash(execId: string): void {
  if (typeof window === 'undefined') return;
  const hash = window.location.hash || '#/developer/agents';
  const base = hash.includes('?') ? hash.slice(0, hash.indexOf('?')) : hash;
  const params = new URLSearchParams(hash.includes('?') ? hash.slice(hash.indexOf('?') + 1) : '');
  if (execId) {
    params.set('execution_id', execId);
  } else {
    params.delete('execution_id');
  }
  const next = params.toString() ? `${base}?${params.toString()}` : base;
  if (window.location.hash !== next) {
    window.history.replaceState(null, '', next);
  }
}
import {
  ToolCallCard,
  type ToolCallStatus,
} from '../components/affectui/tool-call-card-clean';

export interface LiveAgentRecord {
  id: string;
  name: string;
  stage: string;
  role: string;
  status: string;
  event_count: number;
  status_breakdown: Record<string, number>;
  last_seen: string | null;
  avg_duration_ms: number | null;
  provider_name: string | null;
  model_name: string | null;
  last_execution_id: string | null;
}

export interface LiveAgentsResponse {
  captured_at: string;
  ai_provider: string;
  offline_only: boolean;
  sarvam_enabled: boolean;
  active_execution_count?: number;
  autonomous_agent_count?: number;
  calls_per_min?: number;
  master_agent?: MasterAgentNode;
  tools?: CipherToolNode[];
  latest_events?: LiveStreamEventItem[];
  hitl_gate?: HitlGateNode;
  infrastructure_dependencies?: InfraDependency[];
  case_memory: {
    backend: string;
    ready: boolean;
    documents: number;
    embeddings: number;
  };
  agents: LiveAgentRecord[];
  recent_runs: Array<{
    execution_id: string;
    status: string;
    primary_domain: string | null;
    channel: string;
    provider_name: string | null;
    model_name: string | null;
    updated_at: string;
  }>;
}

export interface HitlQueueItem {
  task_id: string;
  execution_id: string;
  review_status: string;
  primary_domain: string;
  subcategory: string | null;
  channel: string;
  responsible_agent: string;
  reason_summary: string;
  permitted_decisions: string[];
  created_at: string;
  updated_at: string;
  pii_redacted: boolean;
}

function mapToolCallStatus(status: string): ToolCallStatus {
  const s = (status || '').toUpperCase();
  if (s === 'RUNNING') return 'running';
  if (s === 'FAILED' || s === 'UNAVAILABLE') return 'error';
  return 'success';
}

function statusBadgeStyle(status: string): string {
  const s = (status || '').toUpperCase();
  if (s === 'COMPLETED') return 'bg-[#EDF6F4] text-[#287B69] border-[#CFE5DF]';
  if (s === 'RUNNING') return 'bg-[#F6F1E7] text-[#8A6836] border-[#E5D7BF]';
  if (s === 'AWAITING_HUMAN' || s === 'HUMAN_REVIEW' || s === 'BLOCKED') {
    return 'bg-[#FBF5EA] text-[#9A6816] border-[#EAD6B0]';
  }
  if (s === 'FAILED' || s === 'UNAVAILABLE') {
    return 'bg-[#FCF3F2] text-[#B94B47] border-[#EAC9C7]';
  }
  return 'bg-[#F3F1EC] text-[#5B6777] border-[#E3DFD6]';
}

const DOMAIN_FILTER_OPTIONS = [
  { id: 'CYBERCRIME', label: 'Cybercrime' },
  { id: 'ONLINE_FRAUD', label: 'Online Fraud' },
  { id: 'WOMEN_SAFETY', label: 'Women Safety (Restricted)' },
  { id: 'CHILD_SAFETY', label: 'Child Safety' },
];

const TIME_RANGE_OPTIONS = [
  { id: '1h', label: 'Last 1 hour' },
  { id: '24h', label: 'Last 24 hours' },
  { id: '7d', label: 'Last 7 days' },
  { id: 'all', label: 'All time' },
];

export interface LiveAgentMonitorPageProps {
  mode: 'agents' | 'hitl';
  onOpenExecutionTrace: (executionId: string) => void;
}

export const LiveAgentMonitorPage: React.FC<LiveAgentMonitorPageProps> = ({
  mode,
  onOpenExecutionTrace,
}) => {
  const [agentsData, setAgentsData] = useState<LiveAgentsResponse | null>(null);
  const [hitlItems, setHitlItems] = useState<HitlQueueItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<string | null>(null);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [selectedAgentId, setSelectedAgentId] = useState<string | null>(null);
  const [filters, setFilters] = useState<FilterValue>({});
  const [showFilters, setShowFilters] = useState(false);
  const [sseState, setSseState] = useState<'LIVE' | 'RECONNECTING' | 'DISCONNECTED'>('DISCONNECTED');
  const [liveSignals, setLiveSignals] = useState<Record<string, LiveToolSignal>>({});
  const [recentEvents, setRecentEvents] = useState<LiveStreamEventItem[]>([]);
  const [executionOptions, setExecutionOptions] = useState<ExecutionOption[]>([]);
  const [execSearch, setExecSearch] = useState('');
  const [selectedExecutionId, setSelectedExecutionId] = useState<string>(() => readExecIdFromHash());
  const selectedExecRef = useRef<string>(selectedExecutionId);
  selectedExecRef.current = selectedExecutionId;
  const [execGraph, setExecGraph] = useState<ExecutionGraphResponse | null>(null);

  const handleSelectExecution = useCallback((execId: string) => {
    selectedExecRef.current = execId;
    setSelectedExecutionId(execId);
    writeExecIdToHash(execId);
    setLiveSignals({});
    setRecentEvents([]);
    setExecGraph(null);
  }, []);

  const loadExecutionGraph = useCallback(async (execId: string) => {
    if (!execId) {
      if (!selectedExecRef.current) setExecGraph(null);
      return;
    }
    try {
      const res = await fetch(`/api/v1/developer/executions/${encodeURIComponent(execId)}/graph`, {
        credentials: 'include',
      });
      if (res.status === 401 || res.status === 403) return;
      if (!res.ok) return;
      const g = (await res.json()) as ExecutionGraphResponse;
      // Ignore stale responses if the user switched executions while this request was in flight
      if (g.execution_id === execId && selectedExecRef.current === execId) {
        setExecGraph(g);
        const seen = new Set<string>();
        const allEvs: LiveStreamEventItem[] = [];
        for (const n of Object.values(g.nodes || {})) {
          for (const ev of n.events || []) {
            if (ev.event_id && seen.has(ev.event_id)) continue;
            if (ev.event_id) seen.add(ev.event_id);
            allEvs.push({ ...ev, timestamp: (ev as { created_at?: string }).created_at || ev.timestamp || '' });
          }
        }
        allEvs.sort((a, b) => {
          const seqDiff = (b.sequence_no || 0) - (a.sequence_no || 0);
          if (seqDiff !== 0) return seqDiff;
          return (b.timestamp || '').localeCompare(a.timestamp || '');
        });
        setRecentEvents(allEvs.slice(0, 20));
      }
    } catch {
      // keep previous snapshot on transient fetch error
    }
  }, []);

  const loadData = useCallback(async () => {
    try {
      const [agentsRes, hitlRes, execsRes] = await Promise.all([
        fetch('/api/v1/developer/agents', { credentials: 'include' }),
        fetch('/api/v1/developer/hitl-queue', { credentials: 'include' }),
        fetch('/api/v1/developer/executions?limit=50', { credentials: 'include' }),
      ]);
      if (agentsRes.status === 401 || agentsRes.status === 403 || hitlRes.status === 401 || hitlRes.status === 403) {
        setAutoRefresh(false);
        setSseState('DISCONNECTED');
        setError('Developer session expired or unauthorized. Please sign in again.');
        return;
      }
      if (!agentsRes.ok) throw new Error(`Agent telemetry returned HTTP ${agentsRes.status}`);
      if (!hitlRes.ok) throw new Error(`HITL queue returned HTTP ${hitlRes.status}`);
      const aJson = (await agentsRes.json()) as LiveAgentsResponse;
      const hJson = (await hitlRes.json()) as { items: HitlQueueItem[] };
      setAgentsData(aJson);
      setHitlItems(hJson.items || []);
      if (execsRes.ok) {
        const eJson = (await execsRes.json()) as { items?: ExecutionOption[] };
        const items = Array.isArray(eJson.items) ? eJson.items : [];
        setExecutionOptions(items);
        if (!selectedExecutionId && items.length > 0) {
          setSelectedExecutionId(items[0].execution_id);
          writeExecIdToHash(items[0].execution_id);
        }
      }
      if (!selectedExecutionId && aJson.latest_events && aJson.latest_events.length > 0) {
        setRecentEvents((prev) => {
          const seen = new Set<string>();
          const merged: LiveStreamEventItem[] = [];
          for (const ev of [...prev, ...aJson.latest_events!]) {
            if (!seen.has(ev.event_id)) {
              seen.add(ev.event_id);
              merged.push(ev);
            }
          }
          return merged.slice(0, 20);
        });
      }
      setLastUpdated(new Date().toLocaleTimeString());
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Telemetry stream interrupted.');
    } finally {
      setLoading(false);
    }
  }, [selectedExecutionId]);

  useEffect(() => {
    void loadExecutionGraph(selectedExecutionId);
  }, [selectedExecutionId, loadExecutionGraph]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useEffect(() => {
    if (!autoRefresh) return;
    const id = window.setInterval(() => {
      if (typeof document !== 'undefined' && document.hidden) return;
      void loadData();
    }, 30000);
    return () => window.clearInterval(id);
  }, [autoRefresh, loadData]);

  // Real-time SSE subscription to /api/v1/developer/agents/stream
  useEffect(() => {
    if (!autoRefresh || mode !== 'agents') {
      setSseState('DISCONNECTED');
      return;
    }

    let closed = false;
    let source: EventSource | null = null;
    let refreshTimer: number | null = null;

    const mapEventKind = (status: string, eventType: string): SignalKind => {
      const s = (status || '').toUpperCase();
      const et = (eventType || '').toLowerCase();
      if (s === 'FAILED' || s === 'ERROR' || s === 'UNAVAILABLE' || et.includes('failed')) {
        return 'failed';
      }
      if (s === 'AWAITING_HUMAN' || s === 'HUMAN_REVIEW' || s === 'BLOCKED' || et.includes('hitl')) {
        return 'needs_you';
      }
      if (s === 'COMPLETED' || s === 'SUCCESS' || et.includes('completed')) {
        return 'answer';
      }
      return 'call';
    };

    const connect = () => {
      if (closed) return;
      let hasOpenedOnce = false;
      source = new EventSource('/api/v1/developer/agents/stream', { withCredentials: true });
      source.onopen = () => {
        if (closed) return;
        setSseState('LIVE');
        // On automatic reconnect after an interruption, catch up missed events from PG16
        if (hasOpenedOnce) {
          void loadData();
          if (selectedExecRef.current) void loadExecutionGraph(selectedExecRef.current);
        }
        hasOpenedOnce = true;
      };
      source.addEventListener('telemetry', () => {
        if (!closed) setSseState('LIVE');
      });
      source.addEventListener('execution_event', (raw) => {
        if (closed) return;
        try {
          const ev = JSON.parse((raw as MessageEvent).data) as LiveStreamEventItem;
          // Never mix events from a different execution when pinned to one execution
          const pinnedExecId = selectedExecRef.current;
          if (pinnedExecId && ev.execution_id !== pinnedExecId) return;
          const targetKey = ev.tool_id || ev.stage || ev.agent_name;
          const kind = mapEventKind(ev.status, ev.event_type);
          const now = Date.now();
          setLiveSignals((prev) => ({
            ...prev,
            [targetKey]: {
              kind,
              eventType: ev.event_type,
              status: ev.status,
              executionId: ev.execution_id,
              grievanceId: ev.grievance_id,
              durationMs: ev.duration_ms,
              timestamp: ev.timestamp,
              expiresAt: kind === 'answer' ? now + 6000 : undefined,
            },
          }));
          setRecentEvents((prev) => {
            if (prev.some((x) => x.event_id === ev.event_id)) return prev;
            const merged = [ev, ...prev];
            merged.sort((a, b) => {
              const seqDiff = (b.sequence_no || 0) - (a.sequence_no || 0);
              if (seqDiff !== 0) return seqDiff;
              return (b.timestamp || '').localeCompare(a.timestamp || '');
            });
            return merged.slice(0, 20);
          });
          if (refreshTimer !== null) window.clearTimeout(refreshTimer);
          refreshTimer = window.setTimeout(() => {
            void loadData();
            if (selectedExecRef.current) void loadExecutionGraph(selectedExecRef.current);
          }, 500);
        } catch {
          // ignore malformed SSE chunk
        }
      });
      source.onerror = () => {
        if (!closed) setSseState('RECONNECTING');
      };
    };

    connect();

    // Expire transient 'answer' return-pulse animations after 6s
    const expiryTimer = window.setInterval(() => {
      const now = Date.now();
      setLiveSignals((prev) => {
        let changed = false;
        const next: Record<string, LiveToolSignal> = {};
        for (const [k, sig] of Object.entries(prev)) {
          if (sig.expiresAt && sig.expiresAt <= now) {
            changed = true;
          } else {
            next[k] = sig;
          }
        }
        return changed ? next : prev;
      });
    }, 1000);

    return () => {
      closed = true;
      if (refreshTimer !== null) window.clearTimeout(refreshTimer);
      window.clearInterval(expiryTimer);
      source?.close();
    };
  }, [autoRefresh, mode, loadData, selectedExecutionId, loadExecutionGraph]);

  const filterGroups = useMemo<FilterGroup[]>(() => {
    const agentOptions = (agentsData?.agents || []).map((a) => ({
      id: a.id,
      label: a.name,
    }));
    return [
      { id: 'agent', label: 'Agent', options: agentOptions, chipPrefix: 'Agent: ' },
      {
        id: 'status',
        label: 'Execution status',
        chipPrefix: 'Status: ',
        options: [
          { id: 'NOT_INVOKED', label: 'NOT INVOKED' },
          { id: 'NOT_APPLICABLE', label: 'NOT_APPLICABLE' },
          { id: 'IDLE', label: 'IDLE' },
          { id: 'RUNNING', label: 'RUNNING' },
          { id: 'COMPLETED', label: 'COMPLETED' },
          { id: 'AWAITING_HUMAN', label: 'AWAITING_HUMAN' },
          { id: 'BLOCKED', label: 'BLOCKED' },
          { id: 'FAILED', label: 'FAILED' },
          { id: 'UNAVAILABLE', label: 'UNAVAILABLE' },
        ],
      },
      { id: 'domain', label: 'CIPHER domain', options: DOMAIN_FILTER_OPTIONS, chipPrefix: 'Domain: ' },
      { id: 'time_range', label: 'Time range', options: TIME_RANGE_OPTIONS, chipPrefix: 'Range: ' },
    ];
  }, [agentsData]);

  const filteredAgents = useMemo(() => {
    const list = agentsData?.agents || [];
    const pickedAgents = filters.agent || [];
    const pickedStatuses = filters.status || [];
    return list.filter((a) => {
      if (pickedAgents.length > 0 && !pickedAgents.includes(a.id)) return false;
      if (pickedStatuses.length > 0 && !pickedStatuses.includes(a.status.toUpperCase())) {
        return false;
      }
      return true;
    });
  }, [agentsData, filters]);

  const runningAgents = useMemo(
    () => (agentsData?.agents || []).filter((a) => a.status.toUpperCase() === 'RUNNING'),
    [agentsData],
  );

  const selectedAgent = useMemo(
    () => (agentsData?.agents || []).find((a) => a.id === selectedAgentId) || null,
    [agentsData, selectedAgentId],
  );

  const hitlDecisions = useMemo<Decision[]>(
    () =>
      hitlItems.map((item) => ({
        id: item.task_id,
        title: `${item.primary_domain} · ${item.review_status} (${item.task_id})`,
        detail: `${item.reason_summary} Responsible agent: ${item.responsible_agent}. PII redacted.`,
        primary: 'Inspect Trace',
        secondary: 'Refresh Queue',
      })),
    [hitlItems],
  );

  if (loading && !agentsData) {
    return (
      <div className="p-8 text-sm text-[#697586]">
        Loading genuine CIPHER agent telemetry...
      </div>
    );
  }

  return (
    <div className="p-6 sm:p-8 max-w-[1360px] mx-auto space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#E8E4DC] pb-5">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-[0.16em] text-[#8A6836]">
            {mode === 'hitl' ? 'Human-in-the-Loop Escalation Queue' : 'CIPHER Intelligence Network'}
          </p>
          <h1 className="font-heading text-[24px] font-bold text-[#17283E] mt-1">
            {mode === 'hitl' ? 'HITL Review Requests (Sanitized)' : 'MASTER Orchestrator & Registered Tools'}
          </h1>
          <p className="text-[13.5px] text-[#697586] mt-1">
            {mode === 'hitl'
              ? 'Backend-confirmed sanitized review queue. Developers inspect traces read-only; authorized admins resolve decisions in Administrator Portal.'
              : 'One autonomous AI agent (MASTER) coordinating verified CIPHER tools, backed by live telemetry.'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {runningAgents.length > 0 && (
            <ThinkingLoader
              phases={runningAgents.map((a) => `${a.name} (${a.stage})`)}
              phase={0}
              done={false}
              size="sm"
            />
          )}
          <span
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-[12px] font-medium ${
              error || sseState === 'RECONNECTING'
                ? 'bg-[#FCF3F2] text-[#B94B47] border-[#EAC9C7]'
                : 'bg-[#EDF6F4] text-[#287B69] border-[#CFE5DF]'
            }`}
          >
            {error || sseState === 'RECONNECTING' ? <WifiOff className="w-3.5 h-3.5" /> : <Wifi className="w-3.5 h-3.5" />}
            {error
              ? 'Reconnecting'
              : autoRefresh
                ? sseState === 'LIVE'
                  ? 'Live (SSE)'
                  : sseState === 'RECONNECTING'
                    ? 'Reconnecting...'
                    : 'Live (30s poll)'
                : 'Paused'}
          </span>
          {mode === 'agents' && (
            <button
              type="button"
              onClick={() => setShowFilters((v) => !v)}
              className="px-3 py-1.5 rounded-lg border border-[#E8E4DC] bg-white hover:bg-[#F6F1E7] text-[12.5px] font-medium text-[#17283E]"
            >
              {showFilters ? 'Hide Filters' : 'Filters'}
            </button>
          )}
          <button
            type="button"
            onClick={() => setAutoRefresh((v) => !v)}
            className="px-3 py-1.5 rounded-lg border border-[#E8E4DC] bg-white hover:bg-[#F6F1E7] text-[12.5px] font-medium text-[#17283E]"
          >
            {autoRefresh ? 'Pause' : 'Resume'}
          </button>
          <button
            type="button"
            onClick={() => void loadData()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#17283E] hover:bg-[#1F3552] text-white text-[12.5px] font-medium"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-[#EAC9C7] bg-[#FCF3F2] px-4 py-3 text-[13px] text-[#8B2F2B] flex items-center justify-between gap-3"
        >
          <span className="inline-flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            {error}
          </span>
          {lastUpdated && (
            <span className="font-mono text-[11px]">Last good update: {lastUpdated}</span>
          )}
        </div>
      )}

      {mode === 'hitl' ? (
        <div className="space-y-4">
          <div className="flex items-center justify-between text-[12.5px] text-[#697586]">
            <span>Sanitized escalations linked to underlying agent executions.</span>
            <span className="font-mono text-[11px] text-[#287B69] inline-flex items-center gap-1">
              <ShieldCheck className="w-3.5 h-3.5" /> PII Redacted · Read-Only Mirror
            </span>
          </div>
          <DecisionInbox
            decisions={hitlDecisions}
            emptyMessage="No executions currently require administrator human-in-the-loop review."
            onDecide={async (decision, answer) => {
              const matched = hitlItems.find((h) => h.task_id === decision.id);
              if (answer === 'primary' && matched) {
                onOpenExecutionTrace(matched.execution_id);
                return false;
              }
              await loadData();
              return false;
            }}
          />
        </div>
      ) : (
        <>
          {showFilters && (
            <div className="max-w-[380px]">
              <FilterMenu
                title="Monitor Filters"
                groups={filterGroups}
                value={filters}
                onChange={setFilters}
                defaultOpen={['status']}
              />
            </div>
          )}

          {mode === 'agents' && executionOptions.length > 0 && (
            <div className="rounded-xl border border-[#E8E4DC] bg-white p-3.5 flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2.5 min-w-0 flex-1">
                <label htmlFor="exec-selector" className="font-mono text-[10.5px] uppercase tracking-[0.12em] text-[#8A6836] shrink-0">
                  Bound Execution
                </label>
                <input
                  type="search"
                  value={execSearch}
                  onChange={(e) => setExecSearch(e.target.value)}
                  placeholder="Filter by grievance or exec ID..."
                  className="px-2.5 py-1.5 rounded-lg border border-[#E8E4DC] bg-[#FAF8F4] text-[12px] text-[#17283E] w-52 focus:outline-none focus:border-[#8A6836]"
                />
                <select
                  id="exec-selector"
                  value={selectedExecutionId}
                  onChange={(e) => handleSelectExecution(e.target.value)}
                  className="px-3 py-1.5 rounded-lg border border-[#E8E4DC] bg-white text-[12.5px] font-mono text-[#17283E] min-w-[260px] max-w-full"
                >
                  {executionOptions
                    .filter((opt) => {
                      const q = execSearch.trim().toLowerCase();
                      if (!q) return true;
                      return (
                        opt.execution_id.toLowerCase().includes(q) ||
                        (opt.grievance_id || '').toLowerCase().includes(q) ||
                        (opt.primary_domain || '').toLowerCase().includes(q) ||
                        opt.status.toLowerCase().includes(q)
                      );
                    })
                    .map((opt) => (
                      <option key={opt.execution_id} value={opt.execution_id}>
                        {opt.grievance_id || opt.execution_id} · {opt.status} ({opt.primary_domain || 'UNCLASSIFIED'})
                      </option>
                    ))}
                </select>
              </div>
              {execGraph && (
                <div className="flex items-center gap-3 text-[11.5px] font-mono text-[#697586]">
                  <span>{execGraph.total_events} events</span>
                  <span>{execGraph.parallel_detected ? `${execGraph.parallel_pairs.length} parallel overlap` : 'sequential'}</span>
                  <button
                    type="button"
                    onClick={() => onOpenExecutionTrace(execGraph.execution_id)}
                    className="text-[#17283E] underline hover:text-[#8A6836]"
                  >
                    Open Trace
                  </button>
                </div>
              )}
            </div>
          )}

          {agentsData?.master_agent && agentsData.tools && agentsData.hitl_gate && (
            <CipherIntelligenceNetwork
              master={
                execGraph?.nodes?.master
                  ? {
                      ...agentsData.master_agent,
                      status: execGraph.nodes.master.status,
                      last_execution_id: execGraph.execution_id,
                      invocation_reason: execGraph.nodes.master.invocation_reason,
                    }
                  : agentsData.master_agent
              }
              tools={
                execGraph?.nodes
                  ? agentsData.tools.map((t) => {
                      const bound = execGraph.nodes[t.id];
                      if (!bound) return t;
                      return {
                        ...t,
                        status: bound.status,
                        event_count: bound.event_count,
                        avg_duration_ms: bound.duration_ms,
                        last_execution_id: execGraph.execution_id,
                        last_seen: bound.completed_at || bound.started_at,
                        invocation_reason: bound.invocation_reason,
                      };
                    })
                  : agentsData.tools
              }
              hitlGate={
                execGraph?.nodes?.hitl_gate
                  ? {
                      ...agentsData.hitl_gate,
                      status: execGraph.nodes.hitl_gate.status,
                    }
                  : agentsData.hitl_gate
              }
              infrastructure={agentsData.infrastructure_dependencies || []}
              liveSignals={liveSignals}
              recentEvents={recentEvents}
              callsPerMin={agentsData.calls_per_min ?? 0}
              sseState={sseState}
              selectedExecutionId={execGraph?.execution_id || selectedExecutionId || null}
              executionNodeDetails={execGraph?.nodes}
              parallelPairs={execGraph?.parallel_pairs || []}
              onOpenExecutionTrace={onOpenExecutionTrace}
            />
          )}

          {/* affectUI ToolCallCard list backed by real registered CIPHER agent telemetry */}
          <div className="space-y-3">
            {filteredAgents.map((agent) => {
              const tcStatus = mapToolCallStatus(agent.status);
              const isNonBinaryState =
                agent.status === 'IDLE' ||
                agent.status === 'AWAITING_HUMAN' ||
                agent.status === 'BLOCKED';
              return (
                <div key={agent.id} className="space-y-1">
                  {isNonBinaryState && (
                    <div className="flex items-center justify-between px-1">
                      <span
                        className={`inline-block px-2 py-0.5 rounded-md border text-[10px] font-mono font-medium ${statusBadgeStyle(
                          agent.status,
                        )}`}
                      >
                        {agent.status}
                      </span>
                      <button
                        type="button"
                        onClick={() =>
                          setSelectedAgentId((prev) => (prev === agent.id ? null : agent.id))
                        }
                        className="text-[11.5px] font-medium text-[#697586] hover:text-[#17283E]"
                      >
                        {selectedAgentId === agent.id ? 'Hide JSON' : 'Inspect JSON'}
                      </button>
                    </div>
                  )}
                  <ToolCallCard
                    name={agent.id}
                    summary={`${agent.name} · ${agent.role}`}
                    status={tcStatus}
                    duration={agent.avg_duration_ms ?? undefined}
                    args={{
                      stage: agent.stage,
                      provider: agent.provider_name,
                      model: agent.model_name,
                    }}
                    result={{
                      status: agent.status,
                      event_count: agent.event_count,
                      status_breakdown: agent.status_breakdown,
                      last_seen: agent.last_seen,
                      last_execution_id: agent.last_execution_id,
                    }}
                  />
                </div>
              );
            })}
          </div>

          {selectedAgent && (
            <div className="rounded-xl border border-[#E8E4DC] bg-white p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-mono text-[11px] uppercase tracking-[0.12em] text-[#8A6836]">
                    Sanitized Technical Payload
                  </p>
                  <h2 className="font-heading text-[18px] font-bold text-[#17283E]">
                    {selectedAgent.name}
                  </h2>
                </div>
                {selectedAgent.last_execution_id && (
                  <button
                    type="button"
                    onClick={() => onOpenExecutionTrace(selectedAgent.last_execution_id!)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#17283E] text-white text-[12.5px] font-medium"
                  >
                    Open Full Trace <ExternalLink className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
              <CodeBlock
                language="json"
                filename={`${selectedAgent.id}.telemetry.json`}
                code={JSON.stringify(selectedAgent, null, 2)}
              />
            </div>
          )}

          {agentsData && (
            <div className="rounded-xl border border-[#E8E4DC] bg-white p-5 space-y-3">
              <p className="font-mono text-[11px] uppercase tracking-[0.12em] text-[#8A6836]">
                Runtime Configuration Snapshot (Sanitized)
              </p>
              <CodeBlock
                language="json"
                filename="runtime-status.json"
                code={JSON.stringify(
                  {
                    captured_at: agentsData.captured_at,
                    ai_provider: agentsData.ai_provider,
                    offline_only: agentsData.offline_only,
                    sarvam_enabled: agentsData.sarvam_enabled,
                    case_memory: agentsData.case_memory,
                  },
                  null,
                  2,
                )}
              />
            </div>
          )}
        </>
      )}
    </div>
  );
};
