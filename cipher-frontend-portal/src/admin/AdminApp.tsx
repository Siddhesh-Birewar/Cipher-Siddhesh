import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  LogOut,
  RefreshCw,
  ShieldCheck,
  X,
} from 'lucide-react';
import {
  AdminApiError,
  fetchAdminHitlTaskDetail,
  fetchAdminHitlTasks,
  fetchAdminMe,
  refreshAdminSession,
  submitAdminHitlDecision,
  type AdminHitlDecisionResponse,
  type AdminHitlTaskItem,
} from './adminApi';
import { AdminCaseDashboardPage } from './AdminCaseDashboardPage';
import { AdminDashboardPage } from './AdminDashboardPage';
import { AdminHitlInbox, type AdminHitlTask } from './AdminHitlInbox';
import { AdminLoginPage } from './AdminLoginPage';
import { SiteArchitecturalCanvas } from '../components/SiteArchitecturalCanvas';
import type { AdminLoginResponse, AdminPrincipal } from './adminTypes';

const TOKEN_KEY = 'cipher_admin_bearer_token';
const REFRESH_KEY = 'cipher_admin_refresh_token';

export interface AdminAppProps {
  subPath: string;
  onNavigateAdmin: (subPath: string) => void;
  onReturnToLanding: () => void;
  onOpenCitizenPortal: () => void;
}

function parseQueryParam(subPath: string, key: string): string | undefined {
  const qIdx = subPath.indexOf('?');
  if (qIdx < 0) return undefined;
  const params = new URLSearchParams(subPath.slice(qIdx + 1));
  return params.get(key) || undefined;
}

const DECISION_LABELS: Record<string, { label: string; style: string; help: string }> = {
  REQUEST_REEVALUATION: {
    label: 'Request Re-evaluation',
    style: 'bg-[#17283E] hover:bg-[#1F3552] text-white border-[#17283E]',
    help: 'Resumes the same MASTER execution with your decision as authoritative input.',
  },
  APPROVE_PROPOSED_ACTION: {
    label: 'Approve Proposed Action',
    style: 'bg-[#EDF6F4] hover:bg-[#DDEFE9] text-[#1D5E50] border-[#BBDCD3]',
    help: 'Approves only when policy and evidence support the proposed action.',
  },
  REJECT_PROPOSED_ACTION: {
    label: 'Reject Proposed Action',
    style: 'bg-[#FCF3F2] hover:bg-[#F7E4E2] text-[#8B2F2B] border-[#EAC9C7]',
    help: 'Rejects the proposed action without creating work orders or overriding OPA.',
  },
  REQUEST_CLARIFICATION: {
    label: 'Request Clarification',
    style: 'bg-[#F0F4F8] hover:bg-[#E2EAF2] text-[#17283E] border-[#C5D3E2]',
    help: 'Keeps the case in clarification review without creating work orders.',
  },
  ESCALATE: {
    label: 'Escalate',
    style: 'bg-[#FBF5EA] hover:bg-[#F5EBD6] text-[#8A5A10] border-[#EAD6B0]',
    help: 'Escalates the task for senior authorized human review.',
  },
};

const AdminApp: React.FC<AdminAppProps> = ({
  subPath,
  onNavigateAdmin,
  onReturnToLanding,
  onOpenCitizenPortal,
}) => {
  const [token, setToken] = useState<string>(() => {
    if (typeof window === 'undefined') return '';
    return window.sessionStorage.getItem(TOKEN_KEY) || '';
  });
  const [principal, setPrincipal] = useState<AdminPrincipal | null>(null);
  const [checking, setChecking] = useState<boolean>(() => Boolean(token));

  const [hitlItems, setHitlItems] = useState<AdminHitlTaskItem[]>([]);
  const [loadingTasks, setLoadingTasks] = useState(false);
  const [tasksError, setTasksError] = useState<string | null>(null);

  const [selectedExecId, setSelectedExecId] = useState<string | null>(null);
  const [selectedDetail, setSelectedDetail] = useState<AdminHitlTaskItem | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [rationale, setRationale] = useState('');
  const [submittingDecision, setSubmittingDecision] = useState<string | null>(null);
  const [decisionResult, setDecisionResult] = useState<AdminHitlDecisionResponse | null>(null);
  const [decisionError, setDecisionError] = useState<string | null>(null);

  const isLoginRoute = subPath.startsWith('/login');
  const isHitlRoute = subPath.startsWith('/hitl');
  const caseRouteMatch = subPath.match(/^\/cases\/([^/?#]+)/);
  const activeCaseId = caseRouteMatch ? decodeURIComponent(caseRouteMatch[1]) : null;
  const initialDomain = parseQueryParam(subPath, 'domain');

  const tryRefreshOrSignOut = useCallback(async (): Promise<string | null> => {
    const rt =
      typeof window !== 'undefined' ? window.sessionStorage.getItem(REFRESH_KEY) || '' : '';
    if (!rt) {
      window.sessionStorage.removeItem(TOKEN_KEY);
      window.sessionStorage.removeItem(REFRESH_KEY);
      setPrincipal(null);
      setToken('');
      return null;
    }
    try {
      const refreshed = await refreshAdminSession(rt);
      window.sessionStorage.setItem(TOKEN_KEY, refreshed.access_token);
      if (refreshed.refresh_token) {
        window.sessionStorage.setItem(REFRESH_KEY, refreshed.refresh_token);
      }
      setToken(refreshed.access_token);
      setPrincipal(refreshed.principal);
      return refreshed.access_token;
    } catch {
      window.sessionStorage.removeItem(TOKEN_KEY);
      window.sessionStorage.removeItem(REFRESH_KEY);
      setPrincipal(null);
      setToken('');
      return null;
    }
  }, []);

  const loadTasks = useCallback(
    async (authToken: string, signal?: AbortSignal) => {
      setLoadingTasks(true);
      try {
        const res = await fetchAdminHitlTasks(authToken, signal);
        setHitlItems(res.items || []);
        setTasksError(null);
      } catch (err) {
        if (signal?.aborted) return;
        if (err instanceof AdminApiError && err.status === 401) {
          const fresh = await tryRefreshOrSignOut();
          if (fresh) {
            try {
              const retryRes = await fetchAdminHitlTasks(fresh, signal);
              setHitlItems(retryRes.items || []);
              setTasksError(null);
              return;
            } catch (retryErr) {
              setTasksError(retryErr instanceof Error ? retryErr.message : 'Unable to load HITL queue.');
              return;
            }
          }
          setTasksError('Administrator session expired. Please sign in again.');
          return;
        }
        setTasksError(err instanceof Error ? err.message : 'Unable to load HITL queue.');
      } finally {
        if (!signal?.aborted) setLoadingTasks(false);
      }
    },
    [tryRefreshOrSignOut],
  );

  useEffect(() => {
    if (!token) {
      setPrincipal(null);
      setChecking(false);
      return;
    }
    const controller = new AbortController();
    fetchAdminMe(token, controller.signal)
      .then((me) => {
        setPrincipal(me);
        if (isLoginRoute) {
          onNavigateAdmin(initialDomain === 'HITL' ? '/hitl' : `/dashboard${initialDomain ? `?domain=${encodeURIComponent(initialDomain)}` : ''}`);
        }
      })
      .catch(async (err) => {
        if (controller.signal.aborted) return;
        if (err instanceof AdminApiError && err.status === 401) {
          const fresh = await tryRefreshOrSignOut();
          if (fresh && isLoginRoute) {
            onNavigateAdmin(initialDomain === 'HITL' ? '/hitl' : '/dashboard');
          }
          return;
        }
        setPrincipal(null);
        if (err instanceof AdminApiError && err.status === 403) {
          window.sessionStorage.removeItem(TOKEN_KEY);
          window.sessionStorage.removeItem(REFRESH_KEY);
          setToken('');
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setChecking(false);
      });
    return () => controller.abort();
  }, [token, isLoginRoute, onNavigateAdmin, tryRefreshOrSignOut]);

  useEffect(() => {
    if (!principal || !token) return;
    const controller = new AbortController();
    void loadTasks(token, controller.signal);
    return () => controller.abort();
  }, [principal, token, loadTasks]);

  const openDetailReview = useCallback(
    async (executionId: string) => {
      setSelectedExecId(executionId);
      setSelectedDetail(null);
      setDecisionResult(null);
      setDecisionError(null);
      setRationale('');
      setLoadingDetail(true);
      try {
        const detail = await fetchAdminHitlTaskDetail(token, executionId);
        setSelectedDetail(detail);
      } catch (err) {
        setDecisionError(err instanceof Error ? err.message : 'Failed to load task details.');
      } finally {
        setLoadingDetail(false);
      }
    },
    [token],
  );

  const handleDecision = useCallback(
    async (executionId: string, decisionKey: string) => {
      if (submittingDecision) return;
      setSubmittingDecision(decisionKey);
      setDecisionError(null);
      try {
        const res = await submitAdminHitlDecision(token, executionId, decisionKey, rationale);
        setDecisionResult(res);
        setSelectedDetail((prev) =>
          prev ? { ...prev, review_status: res.resumption_status || res.new_status } : prev,
        );
        await loadTasks(token);
      } catch (err) {
        setDecisionError(err instanceof Error ? err.message : 'Decision submission failed.');
      } finally {
        setSubmittingDecision(null);
      }
    },
    [token, rationale, submittingDecision, loadTasks],
  );

  const inboxTasks = useMemo<AdminHitlTask[]>(
    () =>
      hitlItems.map((item) => ({
        id: item.execution_id,
        title: `${item.task_id} · ${item.primary_domain}${item.subcategory ? ` / ${item.subcategory}` : ''}`,
        summary: `${item.review_status} · ${item.reason_summary} (${item.execution_id}) · PII redacted.`,
        primaryLabel: 'Review Options',
        secondaryLabel: 'Escalate',
        permittedCount: item.permitted_decisions.length,
      })),
    [hitlItems],
  );

  function handleAuthenticated(res: AdminLoginResponse, selectedPortal: string) {
    window.sessionStorage.setItem(TOKEN_KEY, res.access_token);
    if (res.refresh_token) {
      window.sessionStorage.setItem(REFRESH_KEY, res.refresh_token);
    }
    setToken(res.access_token);
    setPrincipal(res.principal);
    if (selectedPortal === 'HITL') {
      onNavigateAdmin('/hitl');
    } else if (selectedPortal && selectedPortal !== 'DISTRICT') {
      onNavigateAdmin(`/dashboard?domain=${encodeURIComponent(selectedPortal)}`);
    } else {
      onNavigateAdmin('/dashboard');
    }
  }

  function handleManualToken(rawToken: string) {
    window.sessionStorage.setItem(TOKEN_KEY, rawToken);
    setChecking(true);
    setToken(rawToken);
  }

  function handleSignOut() {
    window.sessionStorage.removeItem(TOKEN_KEY);
    window.sessionStorage.removeItem(REFRESH_KEY);
    setToken('');
    setPrincipal(null);
    setHitlItems([]);
    setSelectedExecId(null);
    setSelectedDetail(null);
    onNavigateAdmin('/login');
  }

  if (checking) {
    return (
      <div className="relative min-h-screen flex items-center justify-center text-sm text-[#17283E]">
        <SiteArchitecturalCanvas mode="welcome" fixed />
        <span className="relative z-10">Verifying administrator session...</span>
      </div>
    );
  }

  if (!principal || !token) {
    return (
      <AdminLoginPage
        initialDomain={initialDomain}
        onAuthenticated={handleAuthenticated}
        onManualToken={handleManualToken}
        onReturnToLanding={onReturnToLanding}
        onOpenCitizenPortal={onOpenCitizenPortal}
      />
    );
  }

  if (!isHitlRoute && activeCaseId) {
    return (
      <div className="min-h-screen flex flex-col">
        <div className="bg-[#0B1726] text-white px-6 py-2 flex items-center justify-between border-b border-[#1E334D] text-[12px]">
          <span className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-[#C9A86A]">
            Case Workspace · {activeCaseId}
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => onNavigateAdmin('/dashboard')}
              className="px-3 py-1 rounded border border-[#355170] text-[#CBD5E1] hover:bg-[#1B314A]"
            >
              Department Dashboard
            </button>
            <button
              type="button"
              onClick={() => onNavigateAdmin('/hitl')}
              className="px-3 py-1 rounded border border-[#355170] text-[#CBD5E1] hover:bg-[#1B314A]"
            >
              HITL Inbox ({hitlItems.length})
            </button>
          </div>
        </div>
        <div className="flex-1">
          <AdminCaseDashboardPage
            token={token}
            principal={principal}
            grievanceId={activeCaseId}
            workspaceSlug={initialDomain ? initialDomain.toLowerCase().replace(/_/g, '-') : principal.workspace_slug}
            backLabel="Back to Department Dashboard"
            onBack={() => onNavigateAdmin('/dashboard')}
            onNavigateCase={(nextId) => onNavigateAdmin(`/cases/${encodeURIComponent(nextId)}`)}
          />
        </div>
      </div>
    );
  }

  if (!isHitlRoute) {
    return (
      <div className="min-h-screen flex flex-col">
        <div className="bg-[#0B1726] text-white px-6 py-2 flex items-center justify-between border-b border-[#1E334D] text-[12px]">
          <span className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-[#C9A86A]">
            Department Administration · {initialDomain || 'ALL AUTHORIZED DOMAINS'}
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => onNavigateAdmin('/dashboard')}
              className="px-3 py-1 rounded bg-[#1E3550] text-white font-medium"
            >
              Department Dashboard
            </button>
            <button
              type="button"
              onClick={() => onNavigateAdmin('/hitl')}
              className="px-3 py-1 rounded border border-[#355170] text-[#CBD5E1] hover:bg-[#1B314A]"
            >
              HITL Inbox ({hitlItems.length})
            </button>
          </div>
        </div>
        <div className="flex-1">
          <AdminDashboardPage
            token={token}
            principal={principal}
            initialWorkspace={initialDomain}
            onOpenCase={(gid) => onNavigateAdmin(`/cases/${encodeURIComponent(gid)}`)}
            onSignOut={() => handleSignOut()}
            onReturnToLanding={onReturnToLanding}
          />
        </div>
      </div>
    );
  }

  return (
    <div className="relative min-h-screen text-[#17283E] flex flex-col">
      <SiteArchitecturalCanvas mode="supporting" fixed />
      {/* Administrator HITL-Only Header */}
      <header className="relative z-10 bg-[#102033] text-white px-6 py-4 flex flex-wrap items-center justify-between gap-4 border-b border-[#1E334D]">
        <div>
          <p className="font-mono text-[10.5px] uppercase tracking-[0.18em] text-[#C9A86A]">
            CIPHER · HITL Administration Workspace
          </p>
          <h1 className="font-heading text-[20px] font-bold mt-0.5">
            Sanitized Human-in-the-Loop Review Queue
          </h1>
          <p className="text-[12px] text-[#9FB2C8] mt-0.5">
            {principal.display_name} ({principal.email}) · PII &amp; Grievance Records Restricted
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => onNavigateAdmin('/dashboard')}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#355170] hover:bg-[#1B314A] text-[12px] font-medium"
          >
            Department Dashboard
          </button>
          <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#163047] border border-[#244460] text-[11.5px] font-mono text-[#7DD3C0]">
            <ShieldCheck className="w-3.5 h-3.5" /> HITL-Only Scope
          </span>
          <button
            type="button"
            onClick={() => void loadTasks(token)}
            disabled={loadingTasks}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#1E3550] hover:bg-[#274363] text-[12px] font-medium"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loadingTasks ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          <button
            type="button"
            onClick={handleSignOut}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#355170] hover:bg-[#1B314A] text-[12px] font-medium"
          >
            <LogOut className="w-3.5 h-3.5" />
            Sign Out
          </button>
        </div>
      </header>

      <main className="relative z-10 flex-1 max-w-[1280px] w-full mx-auto p-6 sm:p-8 space-y-6">
        {tasksError && (
          <div
            role="alert"
            className="rounded-xl border border-[#EAC9C7] bg-[#FCF3F2] px-4 py-3 text-[13px] text-[#8B2F2B] flex items-center gap-2"
          >
            <AlertTriangle className="w-4 h-4 shrink-0" />
            {tasksError}
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-[13px] text-[#5B6777]">
            Pending authorized HITL tasks: <strong className="text-[#17283E]">{hitlItems.length}</strong>
          </p>
          <p className="font-mono text-[11px] text-[#697586]">
            Route: #/admin/hitl · Endpoints: /api/v1/admin/hitl/*
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className={selectedExecId ? 'lg:col-span-7' : 'lg:col-span-12'}>
            {loadingTasks && hitlItems.length === 0 ? (
              <div className="rounded-xl border border-[#E8E4DC] bg-white p-8 text-center text-sm text-[#697586]">
                Loading sanitized HITL review queue...
              </div>
            ) : inboxTasks.length === 0 ? (
              <div className="rounded-xl border border-[#E8E4DC] bg-white p-8 text-center text-sm text-[#697586]">
                No HITL tasks currently require administrator review.
              </div>
            ) : (
              <AdminHitlInbox
                tasks={inboxTasks}
                onSubmitDecision={async (taskId) => {
                  await openDetailReview(taskId);
                  return false;
                }}
                onOpenDetailReview={(taskId) => void openDetailReview(taskId)}
              />
            )}
          </div>

          {selectedExecId && (
            <aside className="lg:col-span-5 rounded-2xl border border-[#E8E4DC] bg-white p-5 space-y-4 shadow-sm">
              <div className="flex items-start justify-between gap-3 border-b border-[#ECE7DD] pb-3">
                <div>
                  <p className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-[#8A6836]">
                    Sanitized HITL Review Panel
                  </p>
                  <h2 className="font-heading text-[16px] font-bold text-[#17283E] mt-0.5">
                    {selectedDetail?.task_id || `hitl-${selectedExecId.slice(0, 12)}`}
                  </h2>
                  <p className="font-mono text-[11px] text-[#697586]">{selectedExecId}</p>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setSelectedExecId(null);
                    setSelectedDetail(null);
                    setDecisionResult(null);
                    setDecisionError(null);
                  }}
                  aria-label="Close review panel"
                  className="p-1.5 rounded-lg hover:bg-[#F3F1EC] text-[#5B6777]"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              {loadingDetail ? (
                <p className="text-[13px] text-[#697586]">Loading sanitized task context...</p>
              ) : selectedDetail ? (
                <div className="space-y-4">
                  <div className="rounded-lg bg-[#F8F7F3] border border-[#ECE7DD] p-3.5 text-[12.5px] space-y-1.5">
                    <div className="flex justify-between gap-2">
                      <span className="text-[#697586]">Status</span>
                      <span className="font-mono font-semibold text-[#17283E]">
                        {selectedDetail.review_status}
                      </span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="text-[#697586]">Domain</span>
                      <span className="font-medium text-[#17283E]">
                        {selectedDetail.primary_domain}
                        {selectedDetail.subcategory ? ` / ${selectedDetail.subcategory}` : ''}
                      </span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="text-[#697586]">Policy Status</span>
                      <span className="font-mono font-semibold text-[#17283E]">
                        {selectedDetail.policy_status || 'MISSING_POLICY_DECISION'}
                      </span>
                    </div>
                    {selectedDetail.policy_decision_id && (
                      <div className="flex justify-between gap-2">
                        <span className="text-[#697586]">Policy Decision ID</span>
                        <span className="font-mono text-[11px] text-[#17283E]">
                          {selectedDetail.policy_decision_id}
                        </span>
                      </div>
                    )}
                    {typeof selectedDetail.classification_confidence === 'number' && (
                      <div className="flex justify-between gap-2">
                        <span className="text-[#697586]">Confidence</span>
                        <span className="font-mono text-[#17283E]">
                          {(selectedDetail.classification_confidence * 100).toFixed(1)}%
                        </span>
                      </div>
                    )}
                    <div className="flex justify-between gap-2">
                      <span className="text-[#697586]">Human Review Required</span>
                      <span className="font-mono text-[#8A5A10]">
                        {selectedDetail.human_review_required ? 'true' : 'false'}
                      </span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="text-[#697586]">Sensitive Clearance</span>
                      <span className="font-mono text-[#17283E]">
                        {selectedDetail.sensitive_clearance_required
                          ? selectedDetail.actor_has_sensitive_clearance
                            ? 'REQUIRED (VERIFIED)'
                            : 'REQUIRED (MISSING)'
                          : 'STANDARD'}
                      </span>
                    </div>
                    {selectedDetail.recommended_department && (
                      <div className="flex justify-between gap-2">
                        <span className="text-[#697586]">Recommended Dept</span>
                        <span className="font-medium text-right text-[#17283E]">
                          {selectedDetail.recommended_department.department_code}
                        </span>
                      </div>
                    )}
                    {selectedDetail.officer_eligibility && (
                      <div className="flex justify-between gap-2">
                        <span className="text-[#697586]">Officer Eligibility</span>
                        <span className="font-mono text-[11px] text-[#17283E]">
                          {selectedDetail.officer_eligibility.eligible_count} eligible
                          {selectedDetail.officer_eligibility.recommended_officer
                            ? ` (${selectedDetail.officer_eligibility.recommended_officer.officer_id})`
                            : ''}
                        </span>
                      </div>
                    )}
                    {selectedDetail.existing_work_order && (
                      <div className="flex justify-between gap-2">
                        <span className="text-[#697586]">Work Order</span>
                        <span className="font-mono text-[11px] text-[#1D5E50]">
                          {selectedDetail.existing_work_order.work_order_id} ({selectedDetail.existing_work_order.status})
                        </span>
                      </div>
                    )}
                    {selectedDetail.policy_allowed_actions &&
                      selectedDetail.policy_allowed_actions.length > 0 && (
                        <div className="pt-1.5 border-t border-[#ECE7DD]">
                          <p className="text-[11px] text-[#697586] mb-1">Allowed Actions</p>
                          <p className="font-mono text-[10.5px] text-[#17283E] break-words">
                            {selectedDetail.policy_allowed_actions.join(', ')}
                          </p>
                        </div>
                      )}
                    {selectedDetail.record_conflict && selectedDetail.record_conflicts && (
                      <div className="pt-1.5 border-t border-[#EAC9C7] text-[#8B2F2B]">
                        <p className="text-[11px] font-semibold">Record Conflict Detected</p>
                        <p className="font-mono text-[10.5px] break-words">
                          {selectedDetail.record_conflicts.join(', ')}
                        </p>
                      </div>
                    )}
                    {selectedDetail.classification_reason_codes &&
                      selectedDetail.classification_reason_codes.length > 0 && (
                        <div className="pt-1.5 border-t border-[#ECE7DD]">
                          <p className="text-[11px] text-[#697586] mb-1">Reason Codes</p>
                          <p className="font-mono text-[10.5px] text-[#17283E] break-words">
                            {selectedDetail.classification_reason_codes.join(', ')}
                          </p>
                        </div>
                      )}
                    <div className="pt-1.5 border-t border-[#ECE7DD]">
                      <p className="text-[11px] text-[#697586] mb-0.5">Reason Summary</p>
                      <p className="text-[#17283E]">{selectedDetail.reason_summary}</p>
                    </div>
                  </div>

                  <div>
                    <label
                      htmlFor="hitl-rationale"
                      className="block text-[12px] font-medium text-[#17283E] mb-1.5"
                    >
                      Administrator Rationale
                    </label>
                    <textarea
                      id="hitl-rationale"
                      value={rationale}
                      onChange={(e) => setRationale(e.target.value)}
                      rows={3}
                      placeholder="Document the concise operational reason for your decision..."
                      className="w-full rounded-lg border border-[#DCD6C9] bg-white px-3 py-2 text-[12.5px] text-[#17283E] focus:outline-none focus:ring-2 focus:ring-[#17283E]/20"
                    />
                  </div>

                  <div className="space-y-2">
                    <p className="text-[11.5px] font-mono uppercase tracking-[0.12em] text-[#697586]">
                      Permitted Decisions
                    </p>
                    {(selectedDetail.permitted_decisions || []).map((dec) => {
                      const meta = DECISION_LABELS[dec] || {
                        label: dec,
                        style: 'bg-white border-[#E8E4DC] text-[#17283E]',
                        help: '',
                      };
                      const isBusy = submittingDecision === dec;
                      return (
                        <button
                          key={dec}
                          type="button"
                          disabled={Boolean(submittingDecision)}
                          onClick={() => void handleDecision(selectedDetail.execution_id, dec)}
                          className={`w-full text-left rounded-lg border px-3.5 py-2.5 transition-colors disabled:opacity-60 ${meta.style}`}
                        >
                          <p className="text-[13px] font-semibold">
                            {isBusy ? 'Submitting…' : meta.label}
                          </p>
                          {meta.help && <p className="text-[11px] opacity-80 mt-0.5">{meta.help}</p>}
                        </button>
                      );
                    })}
                  </div>

                  {decisionError && (
                    <div
                      role="alert"
                      className="rounded-lg border border-[#EAC9C7] bg-[#FCF3F2] px-3 py-2 text-[12px] text-[#8B2F2B]"
                    >
                      {decisionError}
                    </div>
                  )}

                  {decisionResult && (
                    <div className="rounded-lg border border-[#CFE5DF] bg-[#EDF6F4] px-3.5 py-3 text-[12px] text-[#1D5E50] space-y-1">
                      <div className="flex items-center gap-1.5 font-semibold">
                        <CheckCircle2 className="w-4 h-4" />
                        {decisionResult.processing_status === 'QUEUED' || decisionResult.accepted
                          ? 'Decision recorded — MASTER processing'
                          : `Decision Confirmed (${decisionResult.decision})`}
                      </div>
                      <p className="font-mono text-[10.5px]">
                        {decisionResult.previous_status} → {decisionResult.new_status}
                        {decisionResult.idempotent_replay ? ' (idempotent replay)' : ''}
                      </p>
                      {decisionResult.grievance_status && (
                        <p className="font-mono text-[10.5px]">
                          Grievance status: {decisionResult.grievance_status}
                        </p>
                      )}
                      {decisionResult.work_order_id && (
                        <p className="font-mono text-[10.5px]">
                          Work Order: {decisionResult.work_order_id}
                          {decisionResult.department_code ? ` · ${decisionResult.department_code}` : ''}
                          {decisionResult.assigned_officer_id ? ` · ${decisionResult.assigned_officer_id}` : ''}
                        </p>
                      )}
                      {decisionResult.continuation_id && (
                        <p className="font-mono text-[10.5px]">
                          Continuation ID: {decisionResult.continuation_id} ({decisionResult.processing_status || 'QUEUED'})
                        </p>
                      )}
                      {decisionResult.resumed !== undefined && (
                        <p className="font-mono text-[10.5px]">
                          MASTER resumed: {decisionResult.resumed ? 'true' : 'false'}
                          {decisionResult.resumption_status
                            ? ` (${decisionResult.resumption_status})`
                            : ''}
                          {decisionResult.resumption_error
                            ? ` · error: ${decisionResult.resumption_error}`
                            : ''}
                        </p>
                      )}
                    </div>
                  )}
                </div>
              ) : null}
            </aside>
          )}
        </div>
      </main>
    </div>
  );
};

export default AdminApp;
