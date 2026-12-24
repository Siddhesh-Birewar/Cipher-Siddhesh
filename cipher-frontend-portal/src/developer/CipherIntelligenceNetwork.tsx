import React, { useMemo, useState } from 'react';
import {
  Bell,
  Brain,
  CheckCircle2,
  Database,
  ExternalLink,
  FileCheck2,
  GitBranch,
  Languages,
  MessageSquare,
  Network,
  Route,
  Scale,
  SearchCheck,
  ShieldAlert,
  Sparkles,
  TrendingUp,
  UserCheck,
  User,
} from 'lucide-react';
import { CodeBlock } from '../components/affectui/code-block-clean';

export interface MasterAgentNode {
  id: string;
  node_type: 'agent';
  name: string;
  role: string;
  stage: string;
  lead: true;
  status: string;
  active_execution_count: number;
  awaiting_human_count: number;
  total_recent_runs: number;
  provider_name: string | null;
  model_name: string | null;
  last_execution_id: string | null;
  last_seen: string | null;
  invocation_reason: string | null;
}

export interface CipherToolNode {
  id: string;
  node_type: 'tool';
  name: string;
  stage: string;
  role: string;
  status: string;
  invocation_count: number;
  event_count: number;
  status_breakdown: Record<string, number>;
  last_seen: string | null;
  avg_duration_ms: number | null;
  provider_name: string | null;
  model_name: string | null;
  last_execution_id: string | null;
  invocation_reason: string | null;
}

export interface HitlGateNode {
  id: string;
  node_type: 'hitl';
  name: string;
  detail: string;
  status: string;
  pending_count: number;
}

export interface InfraDependency {
  id: string;
  node_type: 'infrastructure';
  name: string;
  detail: string;
  status: string;
}

export type SignalKind = 'call' | 'answer' | 'needs_you' | 'failed';

export interface LiveToolSignal {
  kind: SignalKind;
  eventType: string;
  status: string;
  executionId: string;
  grievanceId?: string | null;
  durationMs?: number | null;
  timestamp: string;
  expiresAt?: number;
}

export interface LiveStreamEventItem {
  event_id: string;
  execution_id: string;
  grievance_id?: string | null;
  sequence_no: number;
  stage: string;
  agent_name: string;
  tool_id?: string;
  event_type: string;
  status: string;
  duration_ms?: number | null;
  timestamp: string;
}

export interface ParallelOperation {
  peer_node_id: string;
  overlap_ms: number;
  window_start: string;
  window_end: string;
}

export interface ExecutionNodeDetail {
  node_id: string;
  name: string;
  node_type: 'agent' | 'tool' | 'hitl' | 'input';
  status: string;
  assigned_task: string;
  langgraph_nodes: string[];
  event_count: number;
  invocation_reason: string;
  sanitized_input: unknown;
  selected_tool: string | null;
  tool_selection_explanation: string;
  parallel_operations: ParallelOperation[];
  evidence_references: string[];
  validated_result: unknown;
  duration_ms: number | null;
  retries: number;
  errors: string[];
  started_at: string | null;
  completed_at: string | null;
  provider_name: string | null;
  model_name: string | null;
  events: LiveStreamEventItem[];
}

export interface ParallelPair {
  left_node_id: string;
  right_node_id: string;
  left_invocation_id: string;
  right_invocation_id: string;
  overlap_ms: number;
  window_start: string;
  window_end: string;
}

export interface CipherIntelligenceNetworkProps {
  master: MasterAgentNode;
  tools: CipherToolNode[];
  hitlGate: HitlGateNode;
  infrastructure: InfraDependency[];
  liveSignals?: Record<string, LiveToolSignal>;
  recentEvents?: LiveStreamEventItem[];
  callsPerMin?: number;
  sseState?: 'LIVE' | 'RECONNECTING' | 'DISCONNECTED';
  selectedExecutionId?: string | null;
  executionNodeDetails?: Record<string, ExecutionNodeDetail>;
  parallelPairs?: ParallelPair[];
  onOpenExecutionTrace: (executionId: string) => void;
}

const SIGNAL_COLORS: Record<SignalKind, string> = {
  call: '#3B82F6',      // Blue: Call
  answer: '#22C55E',    // Green: Answer
  needs_you: '#F59E0B', // Amber: Needs you
  failed: '#EF4444',    // Red: Failed
};

function statusToSignalKind(status: string): SignalKind | null {
  const s = (status || '').toUpperCase();
  if (s === 'RUNNING' || s === 'RETRYING' || s === 'QUEUED') return 'call';
  if (s === 'AWAITING_HUMAN' || s === 'HUMAN_REVIEW' || s === 'REVIEW_REQUIRED' || s === 'BLOCKED') {
    return 'needs_you';
  }
  if (s === 'FAILED' || s === 'UNAVAILABLE' || s === 'ERROR') return 'failed';
  return null;
}

function statusDotColor(status: string): string {
  const s = (status || '').toUpperCase();
  if (s === 'RUNNING' || s === 'RETRYING' || s === 'QUEUED' || s === 'PENDING') return SIGNAL_COLORS.call;
  if (s === 'COMPLETED' || s === 'READY') return SIGNAL_COLORS.answer;
  if (s === 'AWAITING_HUMAN' || s === 'HUMAN_REVIEW' || s === 'REVIEW_REQUIRED' || s === 'BLOCKED' || s === 'AWAITING_CITIZEN' || s === 'CLARIFICATION_REQUIRED') {
    return SIGNAL_COLORS.needs_you;
  }
  if (s === 'FAILED' || s === 'UNAVAILABLE') return SIGNAL_COLORS.failed;
  return '#64748B';
}

/** Orthogonal stepped path with rounded 90-degree corners (affectUI Agent Graph style) */
function orthogonalPath(x1: number, y1: number, x2: number, y2: number, reverse = false): string {
  const sx = reverse ? x2 : x1;
  const sy = reverse ? y2 : y1;
  const ex = reverse ? x1 : x2;
  const ey = reverse ? y1 : y2;

  const dx = ex - sx;
  const dy = ey - sy;
  if (Math.abs(dx) < 4 || Math.abs(dy) < 4) {
    return `M ${sx} ${sy} L ${ex} ${ey}`;
  }

  // Step horizontally first if wider than tall, else vertically first
  const r = Math.min(10, Math.abs(dx) / 2, Math.abs(dy) / 2);
  if (Math.abs(dx) >= Math.abs(dy)) {
    const midX = sx + dx * 0.5;
    const dirX = dx > 0 ? 1 : -1;
    const dirY = dy > 0 ? 1 : -1;
    return [
      `M ${sx} ${sy}`,
      `L ${midX - dirX * r} ${sy}`,
      `Q ${midX} ${sy} ${midX} ${sy + dirY * r}`,
      `L ${midX} ${ey - dirY * r}`,
      `Q ${midX} ${ey} ${midX + dirX * r} ${ey}`,
      `L ${ex} ${ey}`,
    ].join(' ');
  } else {
    const midY = sy + dy * 0.5;
    const dirX = dx > 0 ? 1 : -1;
    const dirY = dy > 0 ? 1 : -1;
    return [
      `M ${sx} ${sy}`,
      `L ${sx} ${midY - dirY * r}`,
      `Q ${sx} ${midY} ${sx + dirX * r} ${midY}`,
      `L ${ex - dirX * r} ${midY}`,
      `Q ${ex} ${midY} ${ex} ${midY + dirY * r}`,
      `L ${ex} ${ey}`,
    ].join(' ');
  }
}

function ToolGlyph({ toolId, color }: { toolId: string; color: string }) {
  const props = { size: 17, color, strokeWidth: 1.9 };
  switch (toolId) {
    case 'citizen_intake':
      return <MessageSquare {...props} />;
    case 'evidence_storage':
      return <FileCheck2 {...props} />;
    case 'language_processing':
      return <Languages {...props} />;
    case 'classification':
      return <Sparkles {...props} />;
    case 'case_memory':
      return <Database {...props} />;
    case 'policy_opa':
      return <Scale {...props} />;
    case 'duplicate_detection':
      return <SearchCheck {...props} />;
    case 'predictive_intelligence':
      return <TrendingUp {...props} />;
    case 'department_routing':
      return <Route {...props} />;
    case 'officer_assignment':
      return <UserCheck {...props} />;
    case 'notification_dispatch':
      return <Bell {...props} />;
    default:
      return <CheckCircle2 {...props} />;
  }
}

// Structured orthogonal coordinates inside 980x560 canvas (MASTER centered at 490, 275)
const NODE_LAYOUT: Record<string, { x: number; y: number; shortLabel: string }> = {
  citizen_intake: { x: 265, y: 155, shortLabel: 'Citizen Intake' },
  language_processing: { x: 115, y: 235, shortLabel: 'Language' },
  evidence_storage: { x: 115, y: 345, shortLabel: 'Evidence' },
  classification: { x: 490, y: 95, shortLabel: 'Classification' },
  case_memory: { x: 715, y: 155, shortLabel: 'Case Memory' },
  policy_opa: { x: 865, y: 235, shortLabel: 'OPA Policy' },
  duplicate_detection: { x: 310, y: 390, shortLabel: 'Duplicate Check' },
  predictive_intelligence: { x: 180, y: 465, shortLabel: 'Predictive' },
  department_routing: { x: 670, y: 390, shortLabel: 'Dept Routing' },
  officer_assignment: { x: 865, y: 345, shortLabel: 'Officer Assign' },
  notification_dispatch: { x: 790, y: 465, shortLabel: 'Notifications' },
};

export const CipherIntelligenceNetwork: React.FC<CipherIntelligenceNetworkProps> = ({
  master,
  tools,
  hitlGate,
  infrastructure,
  liveSignals = {},
  recentEvents = [],
  callsPerMin = 0,
  sseState = 'DISCONNECTED',
  selectedExecutionId = null,
  executionNodeDetails,
  parallelPairs = [],
  onOpenExecutionTrace,
}) => {
  const [view, setView] = useState<'radial' | 'pipeline'>('radial');
  const [selectedId, setSelectedId] = useState<string>('master');

  const selectedTool = useMemo(
    () => tools.find((t) => t.id === selectedId) || null,
    [tools, selectedId],
  );
  const selectedExecDetail = executionNodeDetails ? executionNodeDetails[selectedId] || null : null;
  const isMasterSelected = selectedId === 'master';
  const isHitlSelected = selectedId === 'hitl_gate';

  const cx = 490;
  const cy = 275;
  const citizenPos = { x: 265, y: 65 };
  const hitlPos = { x: 490, y: 465 };

  const positionedTools = useMemo(() => {
    const count = Math.max(1, tools.length);
    return tools.map((tool, i) => {
      const preset = NODE_LAYOUT[tool.id];
      if (preset) {
        return { tool, x: preset.x, y: preset.y, shortLabel: preset.shortLabel };
      }
      const angle = (2 * Math.PI * i) / count - Math.PI / 2;
      return {
        tool,
        x: cx + 330 * Math.cos(angle),
        y: cy + 190 * Math.sin(angle),
        shortLabel: tool.name,
      };
    });
  }, [tools]);

  const masterSignal = statusToSignalKind(master.status);
  const hitlActive =
    hitlGate.pending_count > 0 ||
    statusToSignalKind(hitlGate.status) === 'needs_you' ||
    Boolean(liveSignals.hitl_gate?.kind === 'needs_you');

  return (
    <div className="space-y-4">
      <div className="rounded-2xl border border-[#1E293B] bg-[#0F141B] text-white overflow-hidden shadow-sm">
        {/* affectUI-style Header Bar */}
        <div className="px-5 py-3.5 border-b border-[#1E293B] flex flex-wrap items-center justify-between gap-3 bg-[#111720]">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-lg bg-[#162233] border border-[#243447] flex items-center justify-center">
              <Network className="w-4 h-4 text-[#3B82F6]" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-[13.5px] font-semibold text-white tracking-tight">
                  Agent graph
                </span>
                <span
                  className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-mono border ${
                    sseState === 'LIVE'
                      ? 'bg-[#0F291E] text-[#4ADE80] border-[#1F4E37]'
                      : sseState === 'RECONNECTING'
                      ? 'bg-[#2A2010] text-[#FBBF24] border-[#4D3B1A]'
                      : 'bg-[#1B2330] text-[#94A3B8] border-[#2C3748]'
                  }`}
                >
                  <span
                    className={`w-1.5 h-1.5 rounded-full ${
                      sseState === 'LIVE'
                        ? 'bg-[#22C55E] animate-pulse'
                        : sseState === 'RECONNECTING'
                        ? 'bg-[#F59E0B]'
                        : 'bg-[#64748B]'
                    }`}
                  />
                  {sseState === 'LIVE' ? 'LIVE STREAM' : sseState}
                </span>
              </div>
              <p className="text-[11px] text-[#8B9BB0] mt-0.5">
                Single autonomous <strong className="text-[#E2E8F0]">MASTER</strong> orchestrator ·{' '}
                {master.model_name || 'qwen3:8b'}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-4">
            <div className="flex items-center gap-4 text-[12px] text-[#8B9BB0] font-mono">
              <span>
                <strong className="text-white font-semibold">1</strong> agent
              </span>
              <span>
                <strong className="text-white font-semibold">{tools.length}</strong> tools
              </span>
              <span>
                <strong className="text-white font-semibold">{callsPerMin}</strong> calls/min
              </span>
              <span>
                <strong className="text-[#3B82F6] font-semibold">
                  {master.active_execution_count}
                </strong>{' '}
                active
              </span>
            </div>

            <div className="flex items-center gap-1 bg-[#0B0F15] p-1 rounded-lg border border-[#1E293B]">
              <button
                type="button"
                onClick={() => setView('radial')}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[11.5px] font-medium transition-colors ${
                  view === 'radial'
                    ? 'bg-[#1E293B] text-white'
                    : 'text-[#8B9BB0] hover:text-white'
                }`}
              >
                <Network className="w-3.5 h-3.5" /> Graph
              </button>
              <button
                type="button"
                onClick={() => setView('pipeline')}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[11.5px] font-medium transition-colors ${
                  view === 'pipeline'
                    ? 'bg-[#1E293B] text-white'
                    : 'text-[#8B9BB0] hover:text-white'
                }`}
              >
                <GitBranch className="w-3.5 h-3.5" /> Pipeline
              </button>
            </div>
          </div>
        </div>

        {/* Canvas area */}
        <div
          className="relative"
          style={{
            backgroundImage:
              'radial-gradient(rgba(148, 163, 184, 0.14) 1px, transparent 1px)',
            backgroundSize: '20px 20px',
          }}
        >
          {view === 'radial' ? (
            <div className="relative">
              <svg
                viewBox="0 0 980 555"
                className="w-full h-auto block max-h-[555px]"
                role="img"
                aria-label="Live CIPHER Agent Graph with central MASTER node and 11 tools"
              >
                <defs>
                  <filter id="cipher-glow-blue" x="-40%" y="-40%" width="180%" height="180%">
                    <feGaussianBlur stdDeviation="5" result="blur" />
                    <feMerge>
                      <feMergeNode in="blur" />
                      <feMergeNode in="SourceGraphic" />
                    </feMerge>
                  </filter>
                  <filter id="cipher-glow-green" x="-40%" y="-40%" width="180%" height="180%">
                    <feGaussianBlur stdDeviation="4" result="blur" />
                    <feMerge>
                      <feMergeNode in="blur" />
                      <feMergeNode in="SourceGraphic" />
                    </feMerge>
                  </filter>
                  <filter id="cipher-glow-amber" x="-40%" y="-40%" width="180%" height="180%">
                    <feGaussianBlur stdDeviation="4" result="blur" />
                    <feMerge>
                      <feMergeNode in="blur" />
                      <feMergeNode in="SourceGraphic" />
                    </feMerge>
                  </filter>
                </defs>

                {/* Citizen -> MASTER orthogonal edge */}
                {(() => {
                  const citizenPath = orthogonalPath(citizenPos.x, citizenPos.y, cx, cy);
                  const citizenActive = masterSignal === 'call';
                  return (
                    <g>
                      <path
                        d={citizenPath}
                        fill="none"
                        stroke={citizenActive ? SIGNAL_COLORS.call : '#263244'}
                        strokeWidth={citizenActive ? 2 : 1.3}
                        strokeOpacity={citizenActive ? 0.9 : 0.75}
                      />
                      {citizenActive && (
                        <circle
                          r="4"
                          fill={SIGNAL_COLORS.call}
                          filter="url(#cipher-glow-blue)"
                        >
                          <animateMotion dur="1.8s" repeatCount="indefinite" path={citizenPath} />
                        </circle>
                      )}
                    </g>
                  );
                })()}

                {/* MASTER -> HITL Gate orthogonal edge */}
                {(() => {
                  const hitlPath = orthogonalPath(cx, cy, hitlPos.x, hitlPos.y);
                  return (
                    <g>
                      <path
                        d={hitlPath}
                        fill="none"
                        stroke={hitlActive ? SIGNAL_COLORS.needs_you : '#263244'}
                        strokeWidth={hitlActive ? 2.2 : 1.3}
                        strokeOpacity={hitlActive ? 0.95 : 0.7}
                      />
                      {hitlActive && (
                        <circle
                          r="4.2"
                          fill={SIGNAL_COLORS.needs_you}
                          filter="url(#cipher-glow-amber)"
                        >
                          <animateMotion dur="1.8s" repeatCount="indefinite" path={hitlPath} />
                        </circle>
                      )}
                    </g>
                  );
                })()}

                {/* Orthogonal connections from MASTER to each of the 11 Tools */}
                {positionedTools.map(({ tool, x, y }) => {
                  const live = liveSignals[tool.id];
                  const derivedKind = live?.kind || statusToSignalKind(tool.status);
                  const isReturn = derivedKind === 'answer';
                  const d = orthogonalPath(cx, cy, x, y, isReturn);
                  const selected = selectedId === tool.id;
                  const stroke = derivedKind
                    ? SIGNAL_COLORS[derivedKind]
                    : selected
                    ? '#C9A86A'
                    : '#263244';
                  const animateParticle =
                    derivedKind === 'call' || derivedKind === 'answer' || derivedKind === 'needs_you';

                  return (
                    <g key={`edge-${tool.id}`}>
                      <path
                        d={d}
                        fill="none"
                        stroke={stroke}
                        strokeWidth={derivedKind || selected ? 2.1 : 1.3}
                        strokeOpacity={derivedKind || selected ? 0.95 : 0.75}
                      />
                      {animateParticle && (
                        <circle
                          r="4.2"
                          fill={stroke}
                          filter={
                            derivedKind === 'answer'
                              ? 'url(#cipher-glow-green)'
                              : derivedKind === 'needs_you'
                              ? 'url(#cipher-glow-amber)'
                              : 'url(#cipher-glow-blue)'
                          }
                        >
                          <animateMotion dur="1.4s" repeatCount="indefinite" path={d} />
                        </circle>
                      )}
                    </g>
                  );
                })}

                {/* Citizen (You) Input Node */}
                <g transform={`translate(${citizenPos.x}, ${citizenPos.y})`}>
                  <rect
                    x={-22}
                    y={-22}
                    width={44}
                    height={44}
                    rx={12}
                    fill="#F8FAFC"
                    stroke="#CBD5E1"
                    strokeWidth={1.5}
                  />
                  <foreignObject x={-12} y={-12} width={24} height={24}>
                    <div className="w-6 h-6 flex items-center justify-center text-[#0F172A]">
                      <User size={16} strokeWidth={2.2} />
                    </div>
                  </foreignObject>
                  <text
                    x={0}
                    y={-30}
                    textAnchor="middle"
                    fill="#E2E8F0"
                    fontSize="11.5"
                    fontWeight="600"
                    fontFamily="Inter, sans-serif"
                  >
                    Citizen
                  </text>
                </g>

                {/* Central MASTER Node (ONLY autonomous agent, affectUI concentric squircle style) */}
                <g
                  transform={`translate(${cx}, ${cy})`}
                  onClick={() => setSelectedId('master')}
                  style={{ cursor: 'pointer' }}
                >
                  {/* Ambient radial aura when MASTER is running */}
                  {masterSignal && (
                    <circle
                      r={62}
                      fill={SIGNAL_COLORS[masterSignal]}
                      fillOpacity={0.14}
                      filter="url(#cipher-glow-blue)"
                    />
                  )}
                  {/* Outer concentric squircle */}
                  <rect
                    x={-44}
                    y={-44}
                    width={88}
                    height={88}
                    rx={20}
                    fill="#141C26"
                    fillOpacity={0.85}
                    stroke={
                      masterSignal
                        ? SIGNAL_COLORS[masterSignal]
                        : isMasterSelected
                        ? '#C9A86A'
                        : '#273549'
                    }
                    strokeOpacity={masterSignal || isMasterSelected ? 0.55 : 0.6}
                    strokeWidth={1.4}
                  />
                  {/* Inner squircle */}
                  <rect
                    x={-34}
                    y={-34}
                    width={68}
                    height={68}
                    rx={15}
                    fill="#1A2433"
                    stroke={
                      masterSignal
                        ? SIGNAL_COLORS[masterSignal]
                        : isMasterSelected
                        ? '#C9A86A'
                        : '#334155'
                    }
                    strokeWidth={masterSignal || isMasterSelected ? 2 : 1.3}
                  />
                  <foreignObject x={-14} y={-14} width={28} height={28}>
                    <div className="w-7 h-7 flex items-center justify-center">
                      <Brain
                        size={22}
                        color={
                          masterSignal
                            ? SIGNAL_COLORS[masterSignal]
                            : '#E89B6C'
                        }
                        strokeWidth={1.9}
                      />
                    </div>
                  </foreignObject>
                  <text
                    x={0}
                    y={58}
                    textAnchor="middle"
                    fill="#FFFFFF"
                    fontSize="12.5"
                    fontWeight="700"
                    fontFamily="Manrope, sans-serif"
                  >
                    MASTER
                  </text>
                  <text
                    x={0}
                    y={72}
                    textAnchor="middle"
                    fill="#94A3B8"
                    fontSize="10"
                    fontFamily="IBM Plex Mono, monospace"
                  >
                    {master.model_name || 'qwen3:8b'} · {master.status}
                  </text>
                </g>

                {/* HITL Gate Node */}
                <g
                  transform={`translate(${hitlPos.x}, ${hitlPos.y})`}
                  onClick={() => setSelectedId('hitl_gate')}
                  style={{ cursor: 'pointer' }}
                >
                  <rect
                    x={-28}
                    y={-28}
                    width={56}
                    height={56}
                    rx={14}
                    fill="#151D28"
                    stroke={
                      hitlActive
                        ? SIGNAL_COLORS.needs_you
                        : isHitlSelected
                        ? '#C9A86A'
                        : '#2A3649'
                    }
                    strokeWidth={hitlActive || isHitlSelected ? 2 : 1.2}
                  />
                  <foreignObject x={-12} y={-12} width={24} height={24}>
                    <div className="w-6 h-6 flex items-center justify-center">
                      <ShieldAlert
                        size={18}
                        color={hitlActive ? SIGNAL_COLORS.needs_you : '#94A3B8'}
                      />
                    </div>
                  </foreignObject>
                  <text
                    x={0}
                    y={42}
                    textAnchor="middle"
                    fill="#E2E8F0"
                    fontSize="11"
                    fontWeight="600"
                    fontFamily="Inter, sans-serif"
                  >
                    HITL Gate
                  </text>
                  <text
                    x={0}
                    y={55}
                    textAnchor="middle"
                    fill={hitlActive ? SIGNAL_COLORS.needs_you : '#64748B'}
                    fontSize="9.5"
                    fontFamily="IBM Plex Mono, monospace"
                  >
                    {hitlGate.pending_count} pending
                  </text>
                </g>

                {/* 11 CIPHER Tool Nodes (affectUI squircle style) */}
                {positionedTools.map(({ tool, x, y, shortLabel }) => {
                  const selected = selectedId === tool.id;
                  const live = liveSignals[tool.id];
                  const kind = live?.kind || statusToSignalKind(tool.status);
                  const completedStatic =
                    !kind && tool.status.toUpperCase() === 'COMPLETED';
                  const skippedStatic =
                    !kind &&
                    (tool.status.toUpperCase() === 'NOT_INVOKED' ||
                      tool.status.toUpperCase() === 'NOT_APPLICABLE' ||
                      tool.status.toUpperCase() === 'SKIPPED');
                  const ringColor = kind
                    ? SIGNAL_COLORS[kind]
                    : selected
                    ? '#C9A86A'
                    : completedStatic
                    ? '#2A4E43'
                    : skippedStatic
                    ? '#3B4657'
                    : '#273549';
                  const iconColor = kind
                    ? SIGNAL_COLORS[kind]
                    : completedStatic
                    ? '#4ADE80'
                    : skippedStatic
                    ? '#64748B'
                    : '#94A3B8';

                  return (
                    <g
                      key={tool.id}
                      transform={`translate(${x}, ${y})`}
                      onClick={() => setSelectedId(tool.id)}
                      style={{ cursor: 'pointer' }}
                    >
                      {/* Outer concentric halo when active or selected */}
                      {(kind || selected) && (
                        <rect
                          x={-30}
                          y={-30}
                          width={60}
                          height={60}
                          rx={15}
                          fill="none"
                          stroke={ringColor}
                          strokeOpacity={0.35}
                          strokeWidth={1.5}
                        />
                      )}
                      {/* Main squircle card */}
                      <rect
                        x={-23}
                        y={-23}
                        width={46}
                        height={46}
                        rx={12}
                        fill={skippedStatic ? '#121821' : '#161E29'}
                        stroke={ringColor}
                        strokeDasharray={skippedStatic ? '4 3' : undefined}
                        strokeWidth={kind || selected ? 1.9 : 1.2}
                      />
                      <foreignObject x={-12} y={-12} width={24} height={24}>
                        <div className="w-6 h-6 flex items-center justify-center">
                          <ToolGlyph toolId={tool.id} color={iconColor} />
                        </div>
                      </foreignObject>
                      {/* Tool label */}
                      <text
                        x={0}
                        y={37}
                        textAnchor="middle"
                        fill="#E2E8F0"
                        fontSize="11"
                        fontWeight="600"
                        fontFamily="Inter, sans-serif"
                      >
                        {shortLabel}
                      </text>
                      <text
                        x={0}
                        y={50}
                        textAnchor="middle"
                        fill={kind ? ringColor : '#64748B'}
                        fontSize="9"
                        fontFamily="IBM Plex Mono, monospace"
                      >
                        {live
                          ? live.kind === 'call'
                            ? 'CALL'
                            : live.kind === 'answer'
                            ? 'ANSWER'
                            : live.kind === 'needs_you'
                            ? 'NEEDS YOU'
                            : 'FAILED'
                          : tool.status}
                      </text>
                    </g>
                  );
                })}
              </svg>

              {/* Bottom affectUI Legend */}
              <div className="px-5 py-3 border-t border-[#1E293B] bg-[#0D1218] flex flex-wrap items-center justify-center gap-6 text-[11.5px] text-[#94A3B8]">
                <span className="inline-flex items-center gap-2">
                  <span className="w-3.5 h-0.5 rounded-full bg-[#3B82F6]" />
                  Call
                </span>
                <span className="inline-flex items-center gap-2">
                  <span className="w-3.5 h-0.5 rounded-full bg-[#22C55E]" />
                  Answer
                </span>
                <span className="inline-flex items-center gap-2">
                  <span className="w-3.5 h-0.5 rounded-full bg-[#F59E0B]" />
                  Needs you
                </span>
                <span className="inline-flex items-center gap-2">
                  <span className="w-3.5 h-0.5 rounded-full bg-[#EF4444]" />
                  Failed
                </span>
              </div>
            </div>
          ) : (
            /* Read-only Pipeline View */
            <div className="p-6 overflow-x-auto">
              <div className="min-w-[820px] grid grid-cols-5 gap-4 items-center">
                <div className="space-y-2">
                  <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-[#8CA3BD]">
                    Input Triggers
                  </p>
                  <div className="rounded-lg border border-[#28415E] bg-[#15273B] p-3 text-[12px]">
                    <p className="font-semibold text-white">Citizen Submission</p>
                    <p className="font-mono text-[10px] text-[#8CA3BD] mt-0.5">INPUT</p>
                  </div>
                  <div className="rounded-lg border border-[#28415E] bg-[#15273B] p-3 text-[12px]">
                    <p className="font-semibold text-white">Evidence Arrival</p>
                    <p className="font-mono text-[10px] text-[#8CA3BD] mt-0.5">INPUT</p>
                  </div>
                </div>

                <div className="space-y-2">
                  <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-[#C9A86A]">
                    Sole Agent
                  </p>
                  <button
                    type="button"
                    onClick={() => setSelectedId('master')}
                    className={`w-full text-left rounded-xl border-2 p-4 transition-colors ${
                      isMasterSelected
                        ? 'border-[#C9A86A] bg-[#1D3550]'
                        : masterSignal === 'call'
                        ? 'border-[#3B82F6] bg-[#172A40]'
                        : 'border-[#2BB5A0] bg-[#172A40]'
                    }`}
                  >
                    <p className="font-mono text-[10px] text-[#C9A86A] tracking-[0.14em]">
                      AGENT · LEAD
                    </p>
                    <p className="font-heading text-[18px] font-bold text-white mt-0.5">
                      MASTER
                    </p>
                    <p className="text-[11px] text-[#9FB2C8] mt-1">
                      Autonomous AI Agent &amp; Orchestrator
                    </p>
                    <p className="font-mono text-[10.5px] text-[#3B82F6] mt-2">
                      {master.status} · {master.active_execution_count} active
                    </p>
                  </button>
                </div>

                <div className="col-span-2 space-y-2">
                  <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-[#8CA3BD]">
                    Tools Invoked by MASTER ({tools.length})
                  </p>
                  <div className="grid grid-cols-2 gap-2">
                    {tools.map((tool) => {
                      const live = liveSignals[tool.id];
                      const dot = live ? SIGNAL_COLORS[live.kind] : statusDotColor(tool.status);
                      return (
                        <button
                          key={tool.id}
                          type="button"
                          onClick={() => setSelectedId(tool.id)}
                          className={`text-left rounded-lg border px-3 py-2 transition-colors ${
                            selectedId === tool.id
                              ? 'border-[#C9A86A] bg-[#1E3652]'
                              : live
                              ? 'border-[#3B82F6] bg-[#15273B]'
                              : 'border-[#28415E] bg-[#15273B] hover:border-[#496A8E]'
                          }`}
                        >
                          <div className="flex items-center gap-1.5">
                            <span
                              className="w-2 h-2 rounded-full shrink-0"
                              style={{ backgroundColor: dot }}
                            />
                            <span className="text-[11.5px] font-medium text-white truncate">
                              {tool.name}
                            </span>
                          </div>
                          <p className="font-mono text-[9.5px] text-[#8CA3BD] mt-0.5">
                            TOOL · {live ? live.status : tool.status}
                          </p>
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="space-y-2">
                  <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-[#8CA3BD]">
                    Gates &amp; Outcome
                  </p>
                  <button
                    type="button"
                    onClick={() => setSelectedId('hitl_gate')}
                    className={`w-full text-left rounded-lg border p-3 transition-colors ${
                      isHitlSelected
                        ? 'border-[#C9A86A] bg-[#2D2A1E]'
                        : 'border-[#5D4C2B] bg-[#1F242C]'
                    }`}
                  >
                    <div className="flex items-center gap-1.5 text-[#E3BE7A]">
                      <ShieldAlert className="w-3.5 h-3.5" />
                      <span className="text-[12px] font-semibold">HITL Gate</span>
                    </div>
                    <p className="font-mono text-[9.5px] text-[#B7A683] mt-1">
                      HUMAN DECISION · {hitlGate.pending_count} pending
                    </p>
                  </button>
                  <div className="rounded-lg border border-[#28415E] bg-[#15273B] p-3 text-[12px]">
                    <p className="font-semibold text-white">Workflow Outcome</p>
                    <p className="font-mono text-[10px] text-[#8CA3BD] mt-0.5">OUTPUT</p>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Live Execution Event Ticker (real backend events) */}
      {recentEvents.length > 0 && (
        <div className="rounded-xl border border-[#E8E4DC] bg-white p-4">
          <div className="flex items-center justify-between mb-2.5">
            <p className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-[#697586]">
              Live Execution Event Stream (latest {Math.min(recentEvents.length, 6)})
            </p>
            <span className="font-mono text-[10.5px] text-[#287B69]">
              {sseState === 'LIVE' ? 'SSE Connected' : 'Synced'}
            </span>
          </div>
          <div className="space-y-1.5">
            {(() => {
              const seen = new Set<string>();
              const uniqueEvents: Array<{ ev: LiveStreamEventItem; key: string }> = [];
              for (let idx = 0; idx < recentEvents.length; idx++) {
                const ev = recentEvents[idx];
                const stableKey = ev.event_id
                  ? String(ev.event_id)
                  : `${ev.execution_id}:${ev.event_type || ''}:${ev.stage || ''}:${idx}`;
                if (seen.has(stableKey)) continue;
                seen.add(stableKey);
                uniqueEvents.push({ ev, key: stableKey });
                if (uniqueEvents.length >= 6) break;
              }
              return uniqueEvents.map(({ ev, key }) => (
              <button
                key={key}
                type="button"
                onClick={() => onOpenExecutionTrace(ev.execution_id)}
                className="w-full text-left flex flex-wrap items-center justify-between gap-2 px-3 py-1.5 rounded-lg bg-[#F8F7F3] hover:bg-[#F1EDE4] border border-[#ECE7DD] text-[12px] transition-colors"
              >
                <div className="flex items-center gap-2 min-w-0">
                  <span
                    className="w-2 h-2 rounded-full shrink-0"
                    style={{ backgroundColor: statusDotColor(ev.status) }}
                  />
                  <span className="font-mono text-[11px] font-semibold text-[#17283E] truncate">
                    {ev.stage}
                  </span>
                  <span className="text-[#5B6777] truncate">{ev.event_type}</span>
                </div>
                <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5 font-mono text-[10.5px] text-[#697586] shrink-0">
                  {ev.grievance_id && (
                    <span className="text-[#17283E] font-medium">{ev.grievance_id}</span>
                  )}
                  <span>{ev.execution_id}</span>
                  {ev.duration_ms != null && <span>{ev.duration_ms}ms</span>}
                  <span>{ev.status}</span>
                </div>
              </button>
              ));
            })()}
          </div>
        </div>
      )}

      {/* Synchronized Interactive Node Inspector */}
      <div className="rounded-xl border border-[#E8E4DC] bg-white p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-[#8A6836]">
              {isMasterSelected
                ? 'Selected Node · Autonomous Agent'
                : isHitlSelected
                ? 'Selected Node · Human Intervention Gate'
                : 'Selected Node · Tool'}
              {selectedExecutionId ? ` · ${selectedExecutionId}` : ''}
            </p>
            <h2 className="font-heading text-[18px] font-bold text-[#17283E] flex items-center gap-2">
              {selectedExecDetail
                ? selectedExecDetail.name
                : isMasterSelected
                ? 'MASTER — Autonomous AI Agent & Orchestrator'
                : isHitlSelected
                ? hitlGate.name
                : selectedTool?.name}
              {selectedExecDetail && (
                <span className="inline-flex items-center px-2 py-0.5 rounded-md border border-[#E3DFD6] bg-[#F8F7F3] font-mono text-[11px] font-semibold text-[#17283E]">
                  {selectedExecDetail.status}
                </span>
              )}
            </h2>
          </div>
          {(selectedExecutionId || (isMasterSelected ? master.last_execution_id : selectedTool?.last_execution_id)) && (
            <button
              type="button"
              onClick={() =>
                onOpenExecutionTrace(
                  (selectedExecutionId ||
                    (isMasterSelected
                      ? master.last_execution_id
                      : selectedTool?.last_execution_id))!,
                )
              }
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#17283E] text-white text-[12px] font-medium"
            >
              Inspect Execution Trace <ExternalLink className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        {parallelPairs.length > 0 && (
          <div className="rounded-lg border border-[#CFE5DF] bg-[#EDF6F4] px-3.5 py-2 text-[12px] text-[#1F5E50]">
            <strong className="font-semibold">Genuine parallel overlap detected:</strong>{' '}
            {parallelPairs
              .map((p) => `${p.left_node_id} ∥ ${p.right_node_id} (${p.overlap_ms}ms)`)
              .join(' · ')}
          </div>
        )}

        {selectedExecDetail ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 text-[12.5px]">
            <div className="rounded-lg border border-[#ECE7DD] bg-[#FBF9F5] p-3">
              <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-[#697586]">Assigned Task</p>
              <p className="text-[#17283E] mt-1">{selectedExecDetail.assigned_task}</p>
            </div>
            <div className="rounded-lg border border-[#ECE7DD] bg-[#FBF9F5] p-3">
              <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-[#697586]">Reason for Invocation</p>
              <p className="text-[#17283E] mt-1">{selectedExecDetail.invocation_reason || 'Not recorded'}</p>
            </div>
            <div className="rounded-lg border border-[#ECE7DD] bg-[#FBF9F5] p-3">
              <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-[#697586]">Tool Selection &amp; LangGraph Mapping</p>
              <p className="text-[#17283E] mt-1">{selectedExecDetail.tool_selection_explanation}</p>
              <p className="font-mono text-[10.5px] text-[#697586] mt-1">
                LangGraph nodes:{' '}
                {selectedExecDetail.langgraph_nodes.length > 0
                  ? selectedExecDetail.langgraph_nodes.join(', ')
                  : 'None (direct tool/service)'}
              </p>
            </div>
            <div className="rounded-lg border border-[#ECE7DD] bg-[#FBF9F5] p-3">
              <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-[#697586]">Timing, Retries &amp; Events</p>
              <p className="text-[#17283E] mt-1 font-mono text-[11.5px]">
                Duration: {selectedExecDetail.duration_ms != null ? `${selectedExecDetail.duration_ms} ms` : 'Not recorded'}
                {' · '}Retries: {selectedExecDetail.retries}
                {' · '}Events: {selectedExecDetail.event_count}
              </p>
              {selectedExecDetail.started_at && (
                <p className="font-mono text-[10.5px] text-[#697586] mt-1 truncate">
                  Started: {selectedExecDetail.started_at}
                </p>
              )}
            </div>
            <div className="rounded-lg border border-[#ECE7DD] bg-[#FBF9F5] p-3">
              <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-[#697586]">Parallel Operations</p>
              <p className="text-[#17283E] mt-1">
                {selectedExecDetail.parallel_operations.length > 0
                  ? selectedExecDetail.parallel_operations
                      .map((p) => `${p.peer_node_id} (${p.overlap_ms}ms overlap)`)
                      .join(', ')
                  : 'None observed (sequential or single invocation)'}
              </p>
            </div>
            <div className="rounded-lg border border-[#ECE7DD] bg-[#FBF9F5] p-3">
              <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-[#697586]">Evidence References &amp; Errors</p>
              <p className="text-[#17283E] mt-1">
                Evidence:{' '}
                {selectedExecDetail.evidence_references.length > 0
                  ? selectedExecDetail.evidence_references.join(', ')
                  : 'None recorded'}
              </p>
              {selectedExecDetail.errors.length > 0 && (
                <p className="text-[#B94B47] font-mono text-[11px] mt-1">
                  Errors: {selectedExecDetail.errors.join(' | ')}
                </p>
              )}
            </div>
          </div>
        ) : null}

        <details className="rounded-lg border border-[#ECE7DD] bg-[#FAF8F4] px-3.5 py-2.5">
          <summary className="cursor-pointer font-mono text-[11px] font-medium text-[#5B6777] hover:text-[#17283E]">
            Technical Inspector — Sanitized JSON Payload (collapsed by default)
          </summary>
          <div className="mt-3">
            <CodeBlock
              language="json"
              filename={`${selectedId}.inspector.json`}
              code={JSON.stringify(
                selectedExecDetail ||
                  (isMasterSelected
                    ? {
                        ...master,
                        invocation_reason: master.invocation_reason || 'Reason not recorded',
                      }
                    : isHitlSelected
                    ? hitlGate
                    : selectedTool
                    ? {
                        ...selectedTool,
                        live_signal: liveSignals[selectedTool.id] || null,
                        invocation_reason: selectedTool.invocation_reason || 'Reason not recorded',
                      }
                    : {}),
                null,
                2,
              )}
            />
          </div>
        </details>
      </div>

      {/* Infrastructure dependencies (separate from MASTER & tools) */}
      <div className="rounded-xl border border-[#E8E4DC] bg-white p-4">
        <p className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-[#697586] mb-3">
          Infrastructure Dependencies (not autonomous agents or tools)
        </p>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          {infrastructure.map((dep) => (
            <div key={dep.id} className="rounded-lg border border-[#ECE7DD] bg-[#F8F7F3] p-3">
              <div className="flex items-center justify-between gap-2">
                <p className="text-[12.5px] font-semibold text-[#17283E] truncate">{dep.name}</p>
                <span
                  className="w-2 h-2 rounded-full shrink-0"
                  style={{ backgroundColor: statusDotColor(dep.status) }}
                />
              </div>
              <p className="text-[11px] text-[#697586] mt-0.5 truncate">{dep.detail}</p>
              <p className="font-mono text-[10px] text-[#8A6836] mt-1">{dep.status}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
