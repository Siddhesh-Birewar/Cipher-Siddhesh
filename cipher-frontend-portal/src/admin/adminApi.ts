import { isSupabaseConfigured, supabase } from '../citizen/auth/supabaseClient';
import type {
  ActionExecutionItem,
  AdminAnalytics,
  AdminAssignableOptions,
  AdminCaseDashboard,
  AdminCaseDecisionTrace,
  AdminCaseDetail,
  AdminFilterOptions,
  AdminKpis,
  AdminLoginResponse,
  AdminPrincipal,
  AdminQueueQueryParams,
  AdminQueueResponse,
  AdminTriageActionPayload,
  AdminTriageActionResponse,
  AiBriefBackfillResponse,
  AiBriefGenerateResponse,
  AssignmentHistoryItem,
  CaseActionPlan,
  CaseOpsBundle,
  CommunicationContext,
  CommunicationSendPayload,
  CommunicationSendResponse,
  DepartmentListResponse,
  DepartmentRegistryItem,
  GovernanceFlagItem,
  GovernanceFlagListResponse,
  ManagedDepartment,
  ManagedOfficer,
  OfficerRecommendation,
  OperationalReport,
  OpsSummary,
  PredictiveAlertItem,
  PredictiveSummary,
  ResolutionProposalItem,
  SlaConfigItem,
  WorkOrderItem,
} from './adminTypes';

export class AdminApiError extends Error {
  status: number;
  detail: unknown;

  constructor(message: string, status: number, detail: unknown) {
    super(message);
    this.name = 'AdminApiError';
    this.status = status;
    this.detail = detail;
  }
}

async function rawFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(path, {
    ...options,
    cache: 'no-store',
  });
  const text = await res.text();
  let parsed: unknown = null;
  try {
    parsed = text ? JSON.parse(text) : null;
  } catch {
    parsed = text;
  }
  if (!res.ok) {
    const detail = (parsed as { detail?: unknown } | null)?.detail ?? parsed;
    const message =
      typeof detail === 'string' ? detail : `Request failed (HTTP ${res.status})`;
    throw new AdminApiError(message, res.status, detail);
  }
  return parsed as T;
}

const ADMIN_TOKEN_KEY = 'cipher_admin_bearer_token';
const ADMIN_REFRESH_KEY = 'cipher_admin_refresh_token';

interface AdminSessionHandlers {
  onTokenRefreshed?: (nextToken: string) => void;
  onSessionExpired?: () => void;
}

let sessionHandlers: AdminSessionHandlers = {};
let inflightRefresh: Promise<string | null> | null = null;

export function setAdminSessionHandlers(handlers: AdminSessionHandlers): void {
  sessionHandlers = handlers;
}

async function resolveLiveAdminToken(fallbackToken: string): Promise<string> {
  // Always prefer an active explicitly stored local/admin session token before Supabase,
  // so a stale browser Supabase session can never hijack a local-auth admin login.
  if (typeof window !== 'undefined') {
    const stored = window.sessionStorage.getItem(ADMIN_TOKEN_KEY);
    if (stored) return stored;
  }
  if (fallbackToken) return fallbackToken;
  if (isSupabaseConfigured) {
    try {
      const { data } = await supabase.auth.getSession();
      const sbToken = data.session?.access_token;
      if (sbToken) {
        if (typeof window !== 'undefined') {
          window.sessionStorage.setItem(ADMIN_TOKEN_KEY, sbToken);
          if (data.session?.refresh_token) {
            window.sessionStorage.setItem(ADMIN_REFRESH_KEY, data.session.refresh_token);
          }
        }
        return sbToken;
      }
    } catch {
      // fall through
    }
  }
  return fallbackToken;
}

async function refreshAdminTokenOnce(): Promise<string | null> {
  if (inflightRefresh) return inflightRefresh;

  inflightRefresh = (async () => {
    if (!isSupabaseConfigured) return null;
    try {
      const { data, error } = await supabase.auth.refreshSession();
      if (!error && data.session?.access_token) {
        const nextTok = data.session.access_token;
        if (typeof window !== 'undefined') {
          window.sessionStorage.setItem(ADMIN_TOKEN_KEY, nextTok);
          if (data.session.refresh_token) {
            window.sessionStorage.setItem(ADMIN_REFRESH_KEY, data.session.refresh_token);
          }
        }
        sessionHandlers.onTokenRefreshed?.(nextTok);
        return nextTok;
      }

      if (typeof window !== 'undefined') {
        const storedAccess = window.sessionStorage.getItem(ADMIN_TOKEN_KEY);
        const storedRefresh = window.sessionStorage.getItem(ADMIN_REFRESH_KEY);
        if (storedAccess && storedRefresh) {
          const setRes = await supabase.auth.setSession({
            access_token: storedAccess,
            refresh_token: storedRefresh,
          });
          const refreshed = setRes.data.session?.access_token;
          if (refreshed) {
            window.sessionStorage.setItem(ADMIN_TOKEN_KEY, refreshed);
            if (setRes.data.session?.refresh_token) {
              window.sessionStorage.setItem(ADMIN_REFRESH_KEY, setRes.data.session.refresh_token);
            }
            sessionHandlers.onTokenRefreshed?.(refreshed);
            return refreshed;
          }
        }
      }
    } catch {
      return null;
    }
    return null;
  })().finally(() => {
    inflightRefresh = null;
  });

  return inflightRefresh;
}

async function authFetch<T>(
  path: string,
  token: string,
  options: RequestInit = {},
): Promise<T> {
  const activeToken = await resolveLiveAdminToken(token);
  const buildOpts = (tok: string): RequestInit => {
    const headers: Record<string, string> = {
      Authorization: `Bearer ${tok}`,
      ...(options.headers as Record<string, string> | undefined),
    };
    if (options.body && !(options.body instanceof FormData) && !headers['Content-Type']) {
      headers['Content-Type'] = 'application/json';
    }
    return { ...options, headers };
  };

  try {
    return await rawFetch<T>(path, buildOpts(activeToken));
  } catch (err) {
    if (err instanceof AdminApiError && err.status === 401) {
      const freshToken = await refreshAdminTokenOnce();
      if (freshToken && freshToken !== activeToken) {
        try {
          return await rawFetch<T>(path, buildOpts(freshToken));
        } catch (retryErr) {
          if (retryErr instanceof AdminApiError && retryErr.status === 401) {
            sessionHandlers.onSessionExpired?.();
            throw new AdminApiError(
              'Session expired — please sign in again.',
              401,
              retryErr.detail,
            );
          }
          throw retryErr;
        }
      }
      sessionHandlers.onSessionExpired?.();
      throw new AdminApiError('Session expired — please sign in again.', 401, err.detail);
    }
    throw err;
  }
}

export function loginAdmin(payload: {
  email: string;
  password: string;
  expected_domain?: string;
}): Promise<AdminLoginResponse> {
  return rawFetch<AdminLoginResponse>('/api/v1/admin/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function fetchAdminMe(token: string, signal?: AbortSignal): Promise<AdminPrincipal> {
  return authFetch<AdminPrincipal>('/api/v1/admin/me', token, { signal });
}

export function fetchAdminFilterOptions(
  token: string,
  signal?: AbortSignal,
): Promise<AdminFilterOptions> {
  return authFetch<AdminFilterOptions>('/api/v1/admin/filter-options', token, { signal });
}

export function fetchAdminKpis(
  token: string,
  params: { domain?: string; period_days?: number } = {},
  signal?: AbortSignal,
): Promise<AdminKpis> {
  const qs = new URLSearchParams();
  if (params.domain) qs.set('domain', params.domain);
  if (params.period_days) qs.set('period_days', String(params.period_days));
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  return authFetch<AdminKpis>(`/api/v1/admin/kpis${suffix}`, token, { signal });
}

export function fetchAdminQueue(
  token: string,
  params: AdminQueueQueryParams = {},
  signal?: AbortSignal,
): Promise<AdminQueueResponse> {
  const qs = new URLSearchParams();
  if (params.search) qs.set('search', params.search);
  if (params.domain) qs.set('domain', params.domain);
  if (params.subcategory) qs.set('subcategory', params.subcategory);
  if (params.status) qs.set('status', params.status);
  if (params.channel) qs.set('channel', params.channel);
  if (params.sla_status) qs.set('sla_status', params.sla_status);
  if (params.human_review_only) qs.set('human_review_only', 'true');
  if (params.unassigned_only) qs.set('unassigned_only', 'true');
  if (params.emergency_only) qs.set('emergency_only', 'true');
  if (params.grouped_only) qs.set('grouped_only', 'true');
  if (params.needs_attention_only) qs.set('needs_attention_only', 'true');
  if (params.priority_level) qs.set('priority_level', params.priority_level);
  if (params.overdue_only) qs.set('overdue_only', 'true');
  if (params.assigned_to) qs.set('assigned_to', params.assigned_to);
  if (params.queue_view) qs.set('queue_view', params.queue_view);
  if (params.sort_by) qs.set('sort_by', params.sort_by);
  if (params.sort_dir) qs.set('sort_dir', params.sort_dir);
  if (params.page) qs.set('page', String(params.page));
  if (params.page_size) qs.set('page_size', String(params.page_size));
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  return authFetch<AdminQueueResponse>(`/api/v1/admin/queue${suffix}`, token, { signal });
}

export function fetchAdminAnalytics(
  token: string,
  params: { domain?: string } = {},
  signal?: AbortSignal,
): Promise<AdminAnalytics> {
  const qs = new URLSearchParams();
  if (params.domain) qs.set('domain', params.domain);
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  return authFetch<AdminAnalytics>(`/api/v1/admin/analytics${suffix}`, token, { signal });
}

export function fetchAssignableAdmins(
  token: string,
  domain?: string | null,
  signal?: AbortSignal,
): Promise<AdminAssignableOptions> {
  const qs = domain ? `?domain=${encodeURIComponent(domain)}` : '';
  return authFetch<AdminAssignableOptions>(`/api/v1/admin/assignable-admins${qs}`, token, {
    signal,
  });
}

export function fetchAdminCaseDetail(
  token: string,
  grievanceId: string,
  signal?: AbortSignal,
): Promise<AdminCaseDetail> {
  return authFetch<AdminCaseDetail>(
    `/api/v1/admin/cases/${encodeURIComponent(grievanceId)}`,
    token,
    { signal },
  );
}

export function fetchAdminCaseDashboard(
  token: string,
  grievanceId: string,
  signal?: AbortSignal,
  opts?: { activityLimit?: number; activityCursor?: string | null },
): Promise<AdminCaseDashboard> {
  const qs = new URLSearchParams();
  if (opts?.activityLimit != null) qs.set('activity_limit', String(opts.activityLimit));
  if (opts?.activityCursor) qs.set('activity_cursor', opts.activityCursor);
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  return authFetch<AdminCaseDashboard>(
    `/api/v1/admin/cases/${encodeURIComponent(grievanceId)}/dashboard${suffix}`,
    token,
    { signal },
  );
}

export async function openAdminCaseSummaryPdf(
  token: string,
  grievanceId: string,
  download = false,
): Promise<void> {
  const qs = download ? '?download=true' : '';
  const res = await fetch(
    `/api/v1/admin/cases/${encodeURIComponent(grievanceId)}/summary.pdf${qs}`,
    {
      headers: { Authorization: `Bearer ${token}` },
      cache: 'no-store',
    },
  );
  if (!res.ok) {
    throw new AdminApiError(`Unable to generate printable summary (HTTP ${res.status})`, res.status, null);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  if (download) {
    const a = document.createElement('a');
    a.href = url;
    a.download = `CIPHER-${grievanceId}-summary.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
  } else {
    const win = window.open(url, '_blank', 'noopener,noreferrer');
    if (!win) {
      // Fallback to direct download if popup blocked
      const a = document.createElement('a');
      a.href = url;
      a.download = `CIPHER-${grievanceId}-summary.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
    }
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  }
}

export function executeAdminTriageAction(
  token: string,
  grievanceId: string,
  payload: AdminTriageActionPayload,
): Promise<AdminTriageActionResponse> {
  return authFetch<AdminTriageActionResponse>(
    `/api/v1/admin/cases/${encodeURIComponent(grievanceId)}/triage`,
    token,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    },
  );
}

export function fetchPredictiveSummary(
  token: string,
  params: { domain?: string } = {},
  signal?: AbortSignal,
): Promise<PredictiveSummary> {
  const qs = new URLSearchParams();
  if (params.domain) qs.set('domain', params.domain);
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  return authFetch<PredictiveSummary>(
    `/api/v1/predictive-intelligence/summary${suffix}`,
    token,
    { signal },
  );
}

export function fetchOpsSummary(
  token: string,
  signal?: AbortSignal,
): Promise<OpsSummary> {
  return authFetch<OpsSummary>('/api/v1/actions/ops-summary', token, { signal });
}

export function fetchCaseCommunication(
  token: string,
  grievanceId: string,
  signal?: AbortSignal,
): Promise<CommunicationContext> {
  return authFetch<CommunicationContext>(
    `/api/v1/admin/cases/${encodeURIComponent(grievanceId)}/communication`,
    token,
    { signal },
  );
}

export function sendCaseCommunication(
  token: string,
  grievanceId: string,
  payload: CommunicationSendPayload,
): Promise<CommunicationSendResponse> {
  return authFetch<CommunicationSendResponse>(
    `/api/v1/admin/cases/${encodeURIComponent(grievanceId)}/communication/send`,
    token,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    },
  );
}

export function getGovernanceFlags(
  token: string,
  signal?: AbortSignal,
): Promise<GovernanceFlagListResponse> {
  return authFetch<GovernanceFlagListResponse>('/api/v1/admin/governance/flags', token, { signal });
}

export function updateGovernanceFlag(
  token: string,
  nodeName: string,
  isEnabled: boolean,
  reason: string,
  fallbackMode = 'DETERMINISTIC',
): Promise<GovernanceFlagItem> {
  return authFetch<GovernanceFlagItem>(
    `/api/v1/admin/governance/flags/${encodeURIComponent(nodeName)}`,
    token,
    {
      method: 'PATCH',
      body: JSON.stringify({
        is_enabled: isEnabled,
        reason,
        fallback_mode: fallbackMode,
      }),
    },
  );
}

// --- GrievanceAISummaryService API ---
export function generateCaseAiBrief(
  token: string,
  grievanceId: string,
  params: { mode?: 'auto' | 'online' | 'offline'; force_regenerate?: boolean } = {},
): Promise<AiBriefGenerateResponse> {
  const qs = new URLSearchParams();
  if (params.mode) qs.set('mode', params.mode);
  if (params.force_regenerate) qs.set('force_regenerate', 'true');
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  return authFetch<AiBriefGenerateResponse>(
    `/api/v1/admin/cases/${encodeURIComponent(grievanceId)}/ai-brief/generate${suffix}`,
    token,
    { method: 'POST' },
  );
}

export function backfillGenuineAiBriefs(
  token: string,
  params: { limit?: number; mode?: 'auto' | 'online' | 'offline'; dry_run?: boolean } = {},
): Promise<AiBriefBackfillResponse> {
  const qs = new URLSearchParams();
  if (params.limit) qs.set('limit', String(params.limit));
  if (params.mode) qs.set('mode', params.mode);
  if (params.dry_run) qs.set('dry_run', 'true');
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  return authFetch<AiBriefBackfillResponse>(`/api/v1/admin/ai-brief/backfill${suffix}`, token, {
    method: 'POST',
  });
}

// --- DepartmentOfficerManagementService API ---
export function syncVerifiedRegistry(token: string): Promise<{
  departments_synced: number;
  category_rows_mapped: number;
  officers_synced: number;
  note: string | null;
}> {
  return authFetch('/api/v1/actions/ops/sync-verified', token, { method: 'POST' });
}

export function fetchManagedDepartments(
  token: string,
  signal?: AbortSignal,
): Promise<ManagedDepartment[]> {
  return authFetch<ManagedDepartment[]>('/api/v1/actions/ops/departments', token, { signal });
}

export function fetchManagedOfficers(
  token: string,
  signal?: AbortSignal,
): Promise<ManagedOfficer[]> {
  return authFetch<ManagedOfficer[]>('/api/v1/actions/ops/officers', token, { signal });
}

export function updateManagedOfficer(
  token: string,
  officerId: string,
  payload: { is_active?: boolean; capacity_limit?: number; department_code?: string },
): Promise<Record<string, unknown>> {
  return authFetch(`/api/v1/actions/ops/officers/${encodeURIComponent(officerId)}`, token, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export function fetchOfficerRecommendations(
  token: string,
  grievanceId: string,
  signal?: AbortSignal,
): Promise<{ grievance_id: string; recommendations: OfficerRecommendation[] }> {
  return authFetch(`/api/v1/actions/ops/recommendations/${encodeURIComponent(grievanceId)}`, token, {
    signal,
  });
}

export function fetchAssignmentHistory(
  token: string,
  grievanceId: string,
  signal?: AbortSignal,
): Promise<AssignmentHistoryItem[]> {
  return authFetch<AssignmentHistoryItem[]>(
    `/api/v1/actions/ops/assignment-history/${encodeURIComponent(grievanceId)}`,
    token,
    { signal },
  );
}

export function getDepartments(
  token: string,
  signal?: AbortSignal,
): Promise<DepartmentListResponse> {
  return authFetch<DepartmentListResponse>('/api/v1/admin/departments', token, { signal });
}

export function onboardDepartment(
  token: string,
  configJson: string,
  sopPdfs?: File | File[] | null,
): Promise<DepartmentRegistryItem> {
  const form = new FormData();
  form.append('config_json', configJson);
  if (Array.isArray(sopPdfs)) {
    for (const file of sopPdfs) {
      form.append('sop_pdfs', file, file.name);
    }
  } else if (sopPdfs) {
    form.append('sop_pdf', sopPdfs, sopPdfs.name);
  }
  return authFetch<DepartmentRegistryItem>('/api/v1/admin/departments/onboard', token, {
    method: 'POST',
    body: form,
  });
}

export function addDepartmentSops(
  token: string,
  departmentId: string,
  sopFiles: File[],
): Promise<DepartmentRegistryItem> {
  const form = new FormData();
  for (const file of sopFiles) {
    form.append('sop_pdfs', file, file.name);
  }
  return authFetch<DepartmentRegistryItem>(
    `/api/v1/admin/departments/${encodeURIComponent(departmentId)}/sops`,
    token,
    {
      method: 'POST',
      body: form,
    },
  );
}

export function getCaseDecisionTrace(
  token: string,
  grievanceId: string,
  signal?: AbortSignal,
): Promise<AdminCaseDecisionTrace> {
  return authFetch<AdminCaseDecisionTrace>(
    `/api/v1/admin/cases/${encodeURIComponent(grievanceId)}/decision-trace`,
    token,
    { signal },
  );
}

// --- ActionOrchestratorService API ---
export function fetchWorkOrders(
  token: string,
  params: { grievance_id?: string; limit?: number } = {},
  signal?: AbortSignal,
): Promise<WorkOrderItem[]> {
  const qs = new URLSearchParams();
  if (params.grievance_id) qs.set('grievance_id', params.grievance_id);
  if (params.limit) qs.set('limit', String(params.limit));
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  return authFetch<WorkOrderItem[]>(`/api/v1/actions/work-orders${suffix}`, token, { signal });
}

export function createWorkOrder(
  token: string,
  payload: {
    grievance_id: string;
    department_code?: string;
    assigned_officer_id?: string;
    title: string;
    description: string;
    priority: 'P1' | 'P2' | 'P3' | 'P4';
  },
): Promise<Record<string, unknown>> {
  return authFetch('/api/v1/actions/work-orders', token, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function updateWorkOrder(
  token: string,
  workOrderId: string,
  payload: { status?: string; assigned_officer_id?: string; reason: string },
): Promise<Record<string, unknown>> {
  return authFetch(`/api/v1/actions/work-orders/${encodeURIComponent(workOrderId)}`, token, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export function fetchResolutionProposals(
  token: string,
  params: { grievance_id?: string; limit?: number } = {},
  signal?: AbortSignal,
): Promise<ResolutionProposalItem[]> {
  const qs = new URLSearchParams();
  if (params.grievance_id) qs.set('grievance_id', params.grievance_id);
  if (params.limit) qs.set('limit', String(params.limit));
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  return authFetch<ResolutionProposalItem[]>(
    `/api/v1/actions/resolution-proposals${suffix}`,
    token,
    { signal },
  );
}

export function createResolutionProposal(
  token: string,
  payload: { grievance_id: string; outcome_summary: string; proposal_source?: 'OFFICER' | 'AI_SUGGESTION' },
): Promise<Record<string, unknown>> {
  return authFetch('/api/v1/actions/resolution-proposals', token, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function reviewResolutionProposal(
  token: string,
  proposalId: string,
  payload: { decision: 'APPROVED' | 'REJECTED'; reason: string },
): Promise<Record<string, unknown>> {
  return authFetch(
    `/api/v1/actions/resolution-proposals/${encodeURIComponent(proposalId)}/review`,
    token,
    { method: 'POST', body: JSON.stringify(payload) },
  );
}

export function fetchActionExecutions(
  token: string,
  params: { grievance_id?: string; limit?: number } = {},
  signal?: AbortSignal,
): Promise<ActionExecutionItem[]> {
  const qs = new URLSearchParams();
  if (params.grievance_id) qs.set('grievance_id', params.grievance_id);
  if (params.limit) qs.set('limit', String(params.limit));
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  return authFetch<ActionExecutionItem[]>(`/api/v1/actions/executions${suffix}`, token, { signal });
}

export function decideActionExecution(
  token: string,
  actionId: string,
  payload: { mode: 'approve' | 'retry'; reason: string },
): Promise<Record<string, unknown>> {
  return authFetch(`/api/v1/actions/executions/${encodeURIComponent(actionId)}/decision`, token, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

// --- PredictiveSLAPipeline API ---
export function fetchPredictiveAlerts(
  token: string,
  params: { status?: string; limit?: number } = {},
  signal?: AbortSignal,
): Promise<PredictiveAlertItem[]> {
  const qs = new URLSearchParams();
  if (params.status) qs.set('status', params.status);
  if (params.limit) qs.set('limit', String(params.limit));
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  return authFetch<PredictiveAlertItem[]>(`/api/v1/predictive-intelligence/alerts${suffix}`, token, {
    signal,
  });
}

export function acknowledgePredictiveAlert(
  token: string,
  alertId: string,
  payload: { status: 'ACKNOWLEDGED' | 'DISMISSED' | 'RESOLVED'; reason: string },
): Promise<Record<string, unknown>> {
  return authFetch(
    `/api/v1/predictive-intelligence/alerts/${encodeURIComponent(alertId)}/acknowledge`,
    token,
    { method: 'POST', body: JSON.stringify(payload) },
  );
}

export function fetchSlaConfigs(
  token: string,
  signal?: AbortSignal,
): Promise<SlaConfigItem[]> {
  return authFetch<SlaConfigItem[]>('/api/v1/predictive-intelligence/sla-configs', token, { signal });
}

export function seedStatutorySlaConfigs(token: string): Promise<{
  seeded_count: number;
  source: string;
}> {
  return authFetch('/api/v1/predictive-intelligence/sla-configs/seed-statutory', token, {
    method: 'POST',
  });
}

export function evaluateBatchSlas(
  token: string,
  params: { limit?: number; domain?: string } = {},
): Promise<{
  evaluated: number;
  sla_unconfigured: number;
  risk_or_breach_flagged: number;
  alerts_created: number;
  errors: number;
}> {
  const qs = new URLSearchParams();
  if (params.limit) qs.set('limit', String(params.limit));
  if (params.domain) qs.set('domain', params.domain);
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  return authFetch(`/api/v1/predictive-intelligence/evaluate-batch${suffix}`, token, {
    method: 'POST',
  });
}

// --- Single-round-trip Ops Bundle, Action Plan, Bulk Triage & Operational Reporting ---
export function fetchCaseOpsBundle(
  token: string,
  grievanceId: string,
  signal?: AbortSignal,
): Promise<CaseOpsBundle> {
  return authFetch<CaseOpsBundle>(
    `/api/v1/actions/cases/${encodeURIComponent(grievanceId)}/ops-bundle`,
    token,
    { signal },
  );
}

export function fetchCaseActionPlan(
  token: string,
  grievanceId: string,
  signal?: AbortSignal,
): Promise<CaseActionPlan> {
  return authFetch<CaseActionPlan>(
    `/api/v1/actions/cases/${encodeURIComponent(grievanceId)}/action-plan`,
    token,
    { signal },
  );
}

export function createAutoWorkOrder(
  token: string,
  grievanceId: string,
  humanApproved = false,
): Promise<Record<string, unknown>> {
  return authFetch(
    `/api/v1/actions/cases/${encodeURIComponent(grievanceId)}/auto-work-order?human_approved=${humanApproved ? 'true' : 'false'}`,
    token,
    { method: 'POST' },
  );
}

export function bulkTriageQueue(
  token: string,
  payload: {
    grievance_ids: string[];
    action: 'acknowledge_review' | 'update_status' | 'assign_admin';
    new_status?: string;
    assigned_officer?: string;
    assigned_department?: string;
    reason: string;
  },
): Promise<{ requested: number; succeeded: number; failed: number }> {
  return authFetch('/api/v1/admin/queue/bulk-triage', token, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function fetchOperationalReport(
  token: string,
  params: { period_days?: number; domain?: string; refresh?: boolean } = {},
  signal?: AbortSignal,
): Promise<OperationalReport> {
  const qs = new URLSearchParams();
  if (params.period_days) qs.set('period_days', String(params.period_days));
  if (params.domain) qs.set('domain', params.domain);
  if (params.refresh) qs.set('refresh', 'true');
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  return authFetch<OperationalReport>(`/api/v1/admin/reports/operational${suffix}`, token, {
    signal,
  });
}

export function runSlaEscalationCheck(token: string): Promise<{
  checked: number;
  flagged_for_escalation: number;
  escalations_created: number;
}> {
  return authFetch('/api/v1/predictive-intelligence/escalate-overdue', token, { method: 'POST' });
}

// --- HITL-Only Administration Queue (preserved alongside Dynamic Dashboard) ---
export interface AdminHitlTaskItem {
  task_id: string;
  execution_id: string;
  grievance_status?: string | null;
  review_status: string;
  primary_domain: string;
  subcategory: string | null;
  responsible_agent: string;
  reason_summary: string;
  policy_decision_id?: string | null;
  policy_version?: string | null;
  policy_status?: string | null;
  policy_reason_codes?: string[];
  policy_allowed_actions?: string[];
  policy_blocked_actions?: string[];
  policy_required_obligations?: string[];
  classification_reason_codes?: string[];
  classification_confidence?: number | null;
  human_review_required?: boolean;
  sensitive_clearance_required?: boolean;
  actor_has_sensitive_clearance?: boolean;
  recommended_department?: {
    department_code: string;
    department_name: string;
    jurisdiction_scope: string;
  } | null;
  officer_eligibility?: {
    eligible_count: number;
    ineligible_count: number;
    assignment_status: string;
    recommended_officer: {
      officer_id: string;
      display_name: string;
      department_code: string | null;
      sensitive_clearance: boolean;
    } | null;
  } | null;
  existing_work_order?: {
    work_order_id: string;
    department_code: string | null;
    assigned_officer_id: string | null;
    status: string;
    priority: string;
  } | null;
  record_conflict?: boolean;
  record_conflicts?: string[];
  permitted_decisions: string[];
  created_at: string;
  updated_at: string;
  pii_redacted: boolean;
}

export interface AdminHitlTaskListResponse {
  total: number;
  items: AdminHitlTaskItem[];
  allowed_domains: string[];
  pii_redacted: boolean;
}

export interface AdminHitlDecisionResponse {
  confirmed: boolean;
  accepted?: boolean;
  idempotent_replay?: boolean;
  continuation_id?: string | null;
  processing_status?: string | null;
  execution_id: string;
  previous_status: string;
  new_status: string;
  grievance_status?: string | null;
  decision: string;
  decided_by: string;
  decided_at: string;
  policy_decision_id?: string | null;
  policy_status?: string | null;
  work_order_id?: string | null;
  work_order_status?: string | null;
  department_code?: string | null;
  assigned_officer_id?: string | null;
  instruction_applied?: Record<string, unknown> | null;
  resumed?: boolean;
  resumption_status?: string | null;
  resumption_error?: string | null;
}

export async function refreshAdminSession(refreshToken: string): Promise<AdminLoginResponse> {
  return rawFetch<AdminLoginResponse>('/api/v1/admin/auth/refresh', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh_token: refreshToken }),
  });
}

export async function fetchAdminHitlTasks(
  token: string,
  signal?: AbortSignal,
): Promise<AdminHitlTaskListResponse> {
  return rawFetch<AdminHitlTaskListResponse>('/api/v1/admin/hitl/tasks?limit=50', {
    method: 'GET',
    headers: { Authorization: `Bearer ${token}` },
    signal,
  });
}

export async function fetchAdminHitlTaskDetail(
  token: string,
  executionId: string,
  signal?: AbortSignal,
): Promise<AdminHitlTaskItem> {
  return rawFetch<AdminHitlTaskItem>(
    `/api/v1/admin/hitl/tasks/${encodeURIComponent(executionId)}`,
    {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
      signal,
    },
  );
}

export async function submitAdminHitlDecision(
  token: string,
  executionId: string,
  decision: string,
  rationale: string,
): Promise<AdminHitlDecisionResponse> {
  return rawFetch<AdminHitlDecisionResponse>(
    `/api/v1/admin/hitl/tasks/${encodeURIComponent(executionId)}/decision`,
    {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${token}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ decision, rationale }),
    },
  );
}
