export interface DeveloperSession {
  authenticated: boolean;
  username: string;
  role: 'developer_observer_readonly';
  expires_at: string;
  csrf_token: string;
}

export interface PipelineStageSummary {
  stage: string;
  label: string;
  status: string;
  agent_name?: string | null;
  event_count: number;
  duration_ms?: number | null;
  provider_name?: string | null;
  model_name?: string | null;
  runtime_mode?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
  error_detail?: string | null;
  explanation?: string | null;
}

export interface ExecutionEvent {
  event_id: string;
  execution_id: string;
  grievance_id?: string | null;
  sequence_no: number;
  created_at: string;
  stage: string;
  agent_name: string;
  event_type: string;
  status: string;
  duration_ms?: number | null;
  provider_name?: string | null;
  model_name?: string | null;
  runtime_mode?: string | null;
  sanitized_input?: unknown;
  sanitized_output?: unknown;
  metadata: Record<string, unknown>;
  error_detail?: string | null;
}

export interface ExecutionRunSummary {
  execution_id: string;
  grievance_id?: string | null;
  conversation_id?: string | null;
  trace_id?: string | null;
  channel: string;
  status: string;
  primary_domain?: string | null;
  subcategory?: string | null;
  detected_language?: string | null;
  preferred_language?: string | null;
  runtime_mode?: string | null;
  provider_name?: string | null;
  model_name?: string | null;
  is_restricted_domain: boolean;
  event_count: number;
  created_at: string;
  updated_at: string;
  completed_at?: string | null;
}

export interface ExecutionStatsSummary {
  total: number;
  running: number;
  completed: number;
  approved_by_human?: number;
  rejected_by_human?: number;
  awaiting_citizen?: number;
  failed_or_degraded: number;
  awaiting_human_or_review: number;
}

export interface ExecutionListResponse {
  items: ExecutionRunSummary[];
  total: number;
  limit: number;
  offset: number;
  stats: ExecutionStatsSummary;
}

export interface ExecutionTraceInfo {
  execution_id: string;
  grievance_id?: string | null;
  conversation_id?: string | null;
  trace_id?: string | null;
  langsmith_enabled: boolean;
  langsmith_project?: string | null;
  langsmith_url?: string | null;
}

export interface DecisionExplanationItem {
  stage: string;
  title: string;
  status: string;
  summary: string;
  details: string[];
}

export interface GovernanceHitlSummary {
  grievance_status?: string | null;
  policy_decision_id?: string | null;
  policy_status?: string | null;
  policy_version?: string | null;
  policy_reason_codes?: string[];
  classification_confidence?: number | null;
  recommended_department?: string | null;
  assigned_officer_id?: string | null;
  work_order_id?: string | null;
  work_order_status?: string | null;
  last_hitl_decision?: string | null;
  decided_by?: string | null;
}

export interface ExecutionRunDetail {
  run: ExecutionRunSummary;
  metadata: Record<string, unknown>;
  governance_summary?: GovernanceHitlSummary | null;
  stages: PipelineStageSummary[];
  explanations: DecisionExplanationItem[];
  trace: ExecutionTraceInfo;
  events: ExecutionEvent[];
  available_artifacts: string[];
}

export interface ArtifactTabPayload {
  key: string;
  label: string;
  stage: string;
  event_type: string;
  sequence_no: number;
  created_at: string;
  provider_name?: string | null;
  model_name?: string | null;
  runtime_mode?: string | null;
  redaction_applied: boolean;
  redacted_fields: string[];
  truncated: boolean;
  data: unknown;
}

export interface ExecutionArtifactsResponse {
  execution_id: string;
  grievance_id?: string | null;
  is_restricted_domain: boolean;
  artifacts: ArtifactTabPayload[];
}

export interface ComponentHealthStatus {
  component: string;
  status: 'OK' | 'DEGRADED' | 'UNAVAILABLE' | 'UNCONFIGURED';
  detail: string;
  metrics: Record<string, unknown>;
}

export interface DeveloperHealthResponse {
  checked_at: string;
  overall_status: 'OK' | 'DEGRADED';
  components: ComponentHealthStatus[];
}

export type StreamConnectionState =
  | 'LIVE'
  | 'RECONNECTING'
  | 'DISCONNECTED'
  | 'HISTORICAL VIEW'
  | 'REPLAY';
