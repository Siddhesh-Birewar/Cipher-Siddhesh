import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  ExternalLink,
  Lock,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Unlock,
} from 'lucide-react';

interface CentralSession {
  observer_username: string;
  observer_role: string;
  central_admin_authenticated: boolean;
  central_admin_email: string | null;
  central_admin_role: string | null;
  sensitive_clearance: boolean;
  allowed_domains: string[];
}

interface CentralQueueItem {
  execution_id: string;
  grievance_id: string | null;
  citizen_safe_summary: string;
  domain: string;
  subcategory: string | null;
  department: string;
  priority: string;
  confidence: number | null;
  execution_status: string;
  grievance_status: string | null;
  policy_status: string;
  policy_version: string | null;
  policy_review_reason: string;
  sensitive_domain: boolean;
  duplicate_group_ref: string | null;
  sla_risk: string;
  assigned_officer: string | null;
  work_order_id: string | null;
  permitted_actions: string[];
  updated_at: string;
}

const ACTION_LABELS: Record<string, string> = {
  APPROVE_PROPOSED_ACTION: 'Approve',
  REJECT_PROPOSED_ACTION: 'Reject',
  REQUEST_CLARIFICATION: 'Request Clarification',
  REQUEST_REEVALUATION: 'Request Reevaluation',
  ESCALATE: 'Escalate',
};

export interface CentralOperationsReviewPageProps {
  onOpenExecutionTrace: (executionId: string) => void;
}

export const CentralOperationsReviewPage: React.FC<CentralOperationsReviewPageProps> = ({
  onOpenExecutionTrace,
}) => {
  const [session, setSession] = useState<CentralSession | null>(null);
  const [items, setItems] = useState<CentralQueueItem[]>([]);
  const [slaCount, setSlaCount] = useState<number>(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [domainFilter, setDomainFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  // Separate cross_department_admin login state
  const [showAuth, setShowAuth] = useState(false);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [authError, setAuthError] = useState<string | null>(null);
  const [authBusy, setAuthBusy] = useState(false);

  // Action modal state
  const [activeCase, setActiveCase] = useState<CentralQueueItem | null>(null);
  const [selectedAction, setSelectedAction] = useState('');
  const [rationale, setRationale] = useState('');
  const [actionMsg, setActionMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      if (domainFilter) qs.set('domain', domainFilter);
      if (statusFilter) qs.set('status', statusFilter);
      const [sRes, qRes] = await Promise.all([
        fetch('/api/v1/developer/central-review/session', { credentials: 'include' }),
        fetch(`/api/v1/developer/central-review/queue?${qs.toString()}`, { credentials: 'include' }),
      ]);
      if (sRes.ok) setSession((await sRes.json()) as CentralSession);
      if (!qRes.ok) throw new Error(`Central review queue returned HTTP ${qRes.status}`);
      const qJson = (await qRes.json()) as { items: CentralQueueItem[]; sla_configs_approved: number };
      setItems(qJson.items || []);
      setSlaCount(qJson.sla_configs_approved || 0);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load central review queue.');
    } finally {
      setLoading(false);
    }
  }, [domainFilter, statusFilter]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthBusy(true);
    setAuthError(null);
    try {
      const res = await fetch('/api/v1/developer/central-review/auth/login', {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
        throw new Error(body.detail || `Login failed (${res.status})`);
      }
      setPassword('');
      setShowAuth(false);
      await loadAll();
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : 'Authentication failed.');
    } finally {
      setAuthBusy(false);
    }
  };

  const handleLogout = async () => {
    await fetch('/api/v1/developer/central-review/auth/logout', {
      method: 'POST',
      credentials: 'include',
    });
    await loadAll();
  };

  const handleSubmitDecision = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeCase || !selectedAction || rationale.trim().length < 3) return;
    setSubmitting(true);
    setActionMsg(null);
    try {
      const res = await fetch(
        `/api/v1/developer/central-review/cases/${encodeURIComponent(activeCase.execution_id)}/decision`,
        {
          method: 'POST',
          credentials: 'include',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ decision: selectedAction, rationale: rationale.trim() }),
        },
      );
      const body = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(body.detail || `Decision failed (HTTP ${res.status})`);
      }
      setActionMsg({
        ok: true,
        text: `Recorded ${selectedAction} for ${activeCase.grievance_id || activeCase.execution_id}. Status: ${body.new_status || body.execution_status || 'updated'}.`,
      });
      setActiveCase(null);
      setRationale('');
      setSelectedAction('');
      await loadAll();
    } catch (err) {
      setActionMsg({
        ok: false,
        text: err instanceof Error ? err.message : 'Unable to record decision.',
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="p-6 sm:p-8 max-w-[1360px] mx-auto space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#E8E4DC] pb-5">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-[0.16em] text-[#8A6836]">
            Central Operations Review
          </p>
          <h1 className="font-heading text-[24px] font-bold text-[#17283E] mt-1">
            Cross-Department Case Queue
          </h1>
          <p className="text-[13.5px] text-[#697586] mt-1">
            Read-only for <code className="font-mono text-[12px]">DEVELOPER_OBSERVER_READONLY</code>.
            Mutations require a separately authenticated{' '}
            <code className="font-mono text-[12px]">cross_department_admin</code> session.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {session?.central_admin_authenticated ? (
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg border border-[#CFE5DF] bg-[#EDF6F4] text-[12px] text-[#1F5E50]">
              <Unlock className="w-3.5 h-3.5" />
              <span className="font-mono">
                {session.central_admin_email} ({session.central_admin_role})
                {session.sensitive_clearance ? ' · Sensitive Cleared' : ''}
              </span>
              <button
                type="button"
                onClick={() => void handleLogout()}
                className="underline ml-1 hover:text-[#17283E]"
              >
                Lock
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => setShowAuth((v) => !v)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#EAD6B0] bg-[#FBF5EA] text-[#9A6816] text-[12.5px] font-medium hover:bg-[#F6ECDA]"
            >
              <Lock className="w-3.5 h-3.5" />
              Unlock Admin Actions
            </button>
          )}
          <button
            type="button"
            onClick={() => void loadAll()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#17283E] hover:bg-[#1F3552] text-white text-[12.5px] font-medium"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {slaCount === 0 && (
        <div className="rounded-xl border border-[#EAD6B0] bg-[#FBF5EA] px-4 py-2.5 text-[12.5px] text-[#7A5312] flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>
            <strong>SLA Risk:</strong> <code>predictive_sla_configs</code> contains 0 approved records.
            Risk scores are honestly reported as <code>UNCONFIGURED_NO_SLA_DATA</code> rather than fabricated.
          </span>
        </div>
      )}

      {showAuth && !session?.central_admin_authenticated && (
        <form
          onSubmit={(e) => void handleLogin(e)}
          className="rounded-xl border border-[#E8E4DC] bg-white p-4 flex flex-wrap items-end gap-3"
        >
          <div className="space-y-1">
            <label htmlFor="cadm-email" className="block font-mono text-[10.5px] uppercase text-[#697586]">
              Authorized Admin Email
            </label>
            <input
              id="cadm-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="px-3 py-1.5 rounded-lg border border-[#E8E4DC] text-[13px] w-64"
              placeholder="admin@cipher.local"
            />
          </div>
          <div className="space-y-1">
            <label htmlFor="cadm-pw" className="block font-mono text-[10.5px] uppercase text-[#697586]">
              Password
            </label>
            <input
              id="cadm-pw"
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="px-3 py-1.5 rounded-lg border border-[#E8E4DC] text-[13px] w-52"
            />
          </div>
          <button
            type="submit"
            disabled={authBusy}
            className="px-4 py-1.5 rounded-lg bg-[#17283E] text-white text-[13px] font-medium disabled:opacity-60"
          >
            {authBusy ? 'Verifying…' : 'Authenticate'}
          </button>
          {authError && <p className="text-[12px] text-[#B94B47] w-full">{authError}</p>}
        </form>
      )}

      {actionMsg && (
        <div
          className={`rounded-xl border px-4 py-2.5 text-[13px] ${
            actionMsg.ok
              ? 'border-[#CFE5DF] bg-[#EDF6F4] text-[#1F5E50]'
              : 'border-[#EAC9C7] bg-[#FCF3F2] text-[#8B2F2B]'
          }`}
        >
          {actionMsg.text}
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-[#EAC9C7] bg-[#FCF3F2] px-4 py-3 text-[13px] text-[#8B2F2B]">
          {error}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <select
          value={domainFilter}
          onChange={(e) => setDomainFilter(e.target.value)}
          className="px-3 py-1.5 rounded-lg border border-[#E8E4DC] bg-white text-[12.5px] text-[#17283E]"
        >
          <option value="">All Domains</option>
          <option value="CYBERCRIME">Cybercrime</option>
          <option value="ONLINE_FRAUD">Online Fraud</option>
          <option value="WOMEN_SAFETY">Women Safety (Restricted)</option>
          <option value="CHILD_SAFETY">Child Safety (Restricted)</option>
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-1.5 rounded-lg border border-[#E8E4DC] bg-white text-[12.5px] text-[#17283E]"
        >
          <option value="">All Statuses</option>
          <option value="AWAITING_HUMAN">Awaiting Human</option>
          <option value="CLARIFICATION_REQUIRED">Clarification Required</option>
          <option value="APPROVED_BY_HUMAN">Approved</option>
          <option value="REJECTED_BY_HUMAN">Rejected</option>
          <option value="COMPLETED">Completed</option>
        </select>
        <span className="font-mono text-[11.5px] text-[#697586]">{items.length} case(s)</span>
      </div>

      <div className="rounded-xl border border-[#E8E4DC] bg-white overflow-x-auto">
        <table className="w-full text-left text-[12.5px] min-w-[980px]">
          <thead className="bg-[#FAF8F4] border-b border-[#E8E4DC] font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#697586]">
            <tr>
              <th className="px-3.5 py-2.5">Grievance / Exec</th>
              <th className="px-3.5 py-2.5">Domain &amp; Summary</th>
              <th className="px-3.5 py-2.5">Dept / Officer</th>
              <th className="px-3.5 py-2.5">Conf / Priority</th>
              <th className="px-3.5 py-2.5">Policy &amp; Reason</th>
              <th className="px-3.5 py-2.5">Dup / SLA</th>
              <th className="px-3.5 py-2.5">Status</th>
              <th className="px-3.5 py-2.5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#F0ECE4]">
            {loading && items.length === 0 ? (
              <tr>
                <td colSpan={8} className="px-4 py-8 text-center text-[#697586]">
                  Loading central review queue...
                </td>
              </tr>
            ) : items.length === 0 ? (
              <tr>
                <td colSpan={8} className="px-4 py-8 text-center text-[#697586]">
                  No matching cases found.
                </td>
              </tr>
            ) : (
              items.map((item) => (
                <tr key={item.execution_id} className="hover:bg-[#FCFBF8] align-top">
                  <td className="px-3.5 py-3 font-mono text-[11.5px]">
                    <div className="font-semibold text-[#17283E]">{item.grievance_id || '—'}</div>
                    <button
                      type="button"
                      onClick={() => onOpenExecutionTrace(item.execution_id)}
                      className="text-[10.5px] text-[#8A6836] hover:underline inline-flex items-center gap-1 mt-0.5"
                    >
                      {item.execution_id} <ExternalLink className="w-3 h-3" />
                    </button>
                  </td>
                  <td className="px-3.5 py-3 max-w-[260px]">
                    <div className="flex items-center gap-1.5">
                      {item.sensitive_domain ? (
                        <ShieldAlert className="w-3.5 h-3.5 text-[#B94B47] shrink-0" />
                      ) : (
                        <ShieldCheck className="w-3.5 h-3.5 text-[#287B69] shrink-0" />
                      )}
                      <span className="font-medium text-[#17283E]">{item.domain}</span>
                    </div>
                    <p className="text-[11.5px] text-[#697586] mt-0.5">{item.citizen_safe_summary}</p>
                  </td>
                  <td className="px-3.5 py-3 font-mono text-[11px]">
                    <div className="text-[#17283E]">{item.department}</div>
                    <div className="text-[#697586]">{item.assigned_officer || 'Unassigned'}</div>
                    {item.work_order_id && (
                      <div className="text-[#287B69] mt-0.5">{item.work_order_id}</div>
                    )}
                  </td>
                  <td className="px-3.5 py-3 font-mono text-[11px]">
                    <div>{item.confidence != null ? `${Math.round(item.confidence * 100)}%` : 'N/A'}</div>
                    <div className="text-[#697586]">{item.priority}</div>
                  </td>
                  <td className="px-3.5 py-3 max-w-[200px]">
                    <div className="font-mono text-[11px] font-medium text-[#17283E]">
                      {item.policy_status}
                    </div>
                    <p className="text-[11px] text-[#697586] mt-0.5 break-words">
                      {item.policy_review_reason}
                    </p>
                  </td>
                  <td className="px-3.5 py-3 font-mono text-[10.5px]">
                    <div>Dup: {item.duplicate_group_ref || 'None'}</div>
                    <div className="text-[#8A6836] mt-0.5">
                      SLA: {item.sla_risk === 'UNCONFIGURED_NO_SLA_DATA' ? 'Unconfigured' : item.sla_risk}
                    </div>
                  </td>
                  <td className="px-3.5 py-3">
                    <span className="inline-flex px-2 py-0.5 rounded-md border border-[#E3DFD6] bg-[#F8F7F3] font-mono text-[10.5px] font-medium text-[#17283E]">
                      {item.execution_status}
                    </span>
                  </td>
                  <td className="px-3.5 py-3 text-right">
                    {item.permitted_actions.length > 0 ? (
                      <button
                        type="button"
                        onClick={() => {
                          setActiveCase(item);
                          setSelectedAction(item.permitted_actions[0]);
                          setRationale('');
                        }}
                        className="px-2.5 py-1 rounded-lg bg-[#17283E] text-white text-[11.5px] font-medium hover:bg-[#1F3552]"
                      >
                        Review
                      </button>
                    ) : (
                      <span className="font-mono text-[10.5px] text-[#8B95A5]">Read-only</span>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {activeCase && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <form
            onSubmit={(e) => void handleSubmitDecision(e)}
            className="w-full max-w-lg rounded-2xl border border-[#E8E4DC] bg-white p-6 space-y-4 shadow-xl"
          >
            <div>
              <p className="font-mono text-[10.5px] uppercase tracking-[0.12em] text-[#8A6836]">
                Authorized Central Decision
              </p>
              <h2 className="font-heading text-[18px] font-bold text-[#17283E]">
                {activeCase.grievance_id || activeCase.execution_id}
              </h2>
              <p className="text-[12px] text-[#697586] mt-0.5">{activeCase.citizen_safe_summary}</p>
            </div>
            <div className="space-y-1">
              <label htmlFor="central-action" className="block font-mono text-[10.5px] uppercase text-[#697586]">
                Permitted Action
              </label>
              <select
                id="central-action"
                value={selectedAction}
                onChange={(e) => setSelectedAction(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-[#E8E4DC] text-[13px]"
              >
                {activeCase.permitted_actions.map((act) => (
                  <option key={act} value={act}>
                    {ACTION_LABELS[act] || act}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-1">
              <label htmlFor="central-rationale" className="block font-mono text-[10.5px] uppercase text-[#697586]">
                Decision Rationale (audited)
              </label>
              <textarea
                id="central-rationale"
                required
                minLength={3}
                maxLength={500}
                rows={3}
                value={rationale}
                onChange={(e) => setRationale(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-[#E8E4DC] text-[13px]"
                placeholder="Provide clear, factual rationale for the audit log..."
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setActiveCase(null)}
                className="px-3.5 py-1.5 rounded-lg border border-[#E8E4DC] text-[13px] text-[#17283E]"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting || rationale.trim().length < 3}
                className="px-4 py-1.5 rounded-lg bg-[#17283E] text-white text-[13px] font-medium disabled:opacity-60"
              >
                {submitting ? 'Submitting…' : 'Submit Decision'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
