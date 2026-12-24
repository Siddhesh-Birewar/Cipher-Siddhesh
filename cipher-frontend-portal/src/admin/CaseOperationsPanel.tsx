import React, { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, ClipboardList, Play, RefreshCw, ShieldAlert } from 'lucide-react';
import {
  createAutoWorkOrder,
  createResolutionProposal,
  createWorkOrder,
  decideActionExecution,
  fetchCaseActionPlan,
  fetchCaseOpsBundle,
  reviewResolutionProposal,
  updateWorkOrder,
} from './adminApi';
import type {
  ActionExecutionItem,
  AssignmentHistoryItem,
  CaseActionPlan,
  ManagedDepartment,
  ManagedOfficer,
  ResolutionProposalItem,
  WorkOrderItem,
} from './adminTypes';

export interface CaseOperationsPanelProps {
  token: string;
  grievanceId: string;
  canMutate: boolean;
  onChanged?: () => void;
}

export const CaseOperationsPanel: React.FC<CaseOperationsPanelProps> = ({
  token,
  grievanceId,
  canMutate,
  onChanged,
}) => {
  const [workOrders, setWorkOrders] = useState<WorkOrderItem[]>([]);
  const [proposals, setProposals] = useState<ResolutionProposalItem[]>([]);
  const [executions, setExecutions] = useState<ActionExecutionItem[]>([]);
  const [assignHistory, setAssignHistory] = useState<AssignmentHistoryItem[]>([]);
  const [departments, setDepartments] = useState<ManagedDepartment[]>([]);
  const [officers, setOfficers] = useState<ManagedOfficer[]>([]);
  const [actionPlan, setActionPlan] = useState<CaseActionPlan | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [woTitle, setWoTitle] = useState('');
  const [woDesc, setWoDesc] = useState('');
  const [woPriority, setWoPriority] = useState<'P1' | 'P2' | 'P3' | 'P4'>('P2');
  const [woDept, setWoDept] = useState('');
  const [woOfficer, setWoOfficer] = useState('');
  const [showWoForm, setShowWoForm] = useState(false);

  const [propSummary, setPropSummary] = useState('');
  const [showPropForm, setShowPropForm] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      // Single-round-trip ops bundle (replaces 6 parallel DB calls) + policy-aware action plan
      const [bundle, plan] = await Promise.all([
        fetchCaseOpsBundle(token, grievanceId),
        fetchCaseActionPlan(token, grievanceId),
      ]);
      setWorkOrders(bundle.work_orders);
      setProposals(bundle.proposals);
      setExecutions(bundle.executions);
      setAssignHistory(bundle.assignment_history);
      setDepartments(bundle.departments);
      setOfficers(bundle.officers.filter((o) => o.is_active && o.approval_status === 'APPROVED'));
      setActionPlan(plan);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load operational records.');
    } finally {
      setLoading(false);
    }
  }, [token, grievanceId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleCreateWo(e: React.FormEvent) {
    e.preventDefault();
    if (woTitle.trim().length < 3 || woDesc.trim().length < 3) {
      setError('Work order title and description must be at least 3 characters.');
      return;
    }
    setBusy(true);
    setError(null);
    setMsg(null);
    try {
      await createWorkOrder(token, {
        grievance_id: grievanceId,
        department_code: woDept || undefined,
        assigned_officer_id: woOfficer || undefined,
        title: woTitle.trim(),
        description: woDesc.trim(),
        priority: woPriority,
      });
      setWoTitle('');
      setWoDesc('');
      setShowWoForm(false);
      setMsg('Work order created and recorded in audit trail.');
      await loadAll();
      onChanged?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create work order.');
    } finally {
      setBusy(false);
    }
  }

  async function handleAdvanceWo(woId: string, status: string) {
    setBusy(true);
    setError(null);
    setMsg(null);
    try {
      await updateWorkOrder(token, woId, {
        status,
        reason: `Officer updated work order status to ${status}.`,
      });
      setMsg(`Work order ${woId} updated to ${status}.`);
      await loadAll();
      onChanged?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update work order.');
    } finally {
      setBusy(false);
    }
  }

  async function handleCreateProp(e: React.FormEvent) {
    e.preventDefault();
    if (propSummary.trim().length < 5) {
      setError('Proposal summary must be at least 5 characters.');
      return;
    }
    setBusy(true);
    setError(null);
    setMsg(null);
    try {
      await createResolutionProposal(token, {
        grievance_id: grievanceId,
        outcome_summary: propSummary.trim(),
        proposal_source: 'OFFICER',
      });
      setPropSummary('');
      setShowPropForm(false);
      setMsg('Resolution proposal submitted for human approval.');
      await loadAll();
      onChanged?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create proposal.');
    } finally {
      setBusy(false);
    }
  }

  async function handleReviewProp(pid: string, decision: 'APPROVED' | 'REJECTED') {
    setBusy(true);
    setError(null);
    setMsg(null);
    try {
      await reviewResolutionProposal(token, pid, {
        decision,
        reason: `Officer marked proposal ${decision}.`,
      });
      setMsg(`Proposal ${pid} ${decision.toLowerCase()}.`);
      await loadAll();
      onChanged?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to review proposal.');
    } finally {
      setBusy(false);
    }
  }

  async function handleDecideExec(aid: string, mode: 'approve' | 'retry') {
    setBusy(true);
    setError(null);
    setMsg(null);
    try {
      await decideActionExecution(token, aid, {
        mode,
        reason: mode === 'approve' ? 'Explicit human approval granted.' : 'Manual retry requested.',
      });
      setMsg(`Action ${aid} ${mode} processed.`);
      await loadAll();
      onChanged?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : `Failed to ${mode} execution.`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
          {error}
        </div>
      )}
      {msg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
          {msg}
        </div>
      )}

      {/* Recommended Action Plan & Evidence Checklist */}
      {actionPlan && (
        <div className="rounded-xl border border-[#B38B52]/35 bg-[#FBF5EA] p-4 space-y-2.5 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h4 className="font-bold uppercase tracking-wider text-[#7A5B2B]">
              Recommended Action Plan &amp; Evidence Checklist
            </h4>
            {canMutate && (
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  setBusy(true);
                  setError(null);
                  setMsg(null);
                  void createAutoWorkOrder(token, grievanceId, false)
                    .then((res) => {
                      setMsg(String(res.message || `Work order ${String(res.work_order_id || res.status || 'processed')}`));
                      return loadAll();
                    })
                    .catch((e) => setError(e instanceof Error ? e.message : 'Auto work order failed.'))
                    .finally(() => setBusy(false));
                }}
                className="rounded-lg bg-[#17283E] px-2.5 py-1 text-[10px] font-semibold text-white hover:bg-[#223956] disabled:opacity-50"
              >
                Auto-Create Work Order
              </button>
            )}
          </div>
          <ul className="list-disc pl-4 space-y-1 text-[#5C4319]">
            {actionPlan.evidence_checklist.map((c, idx) => (
              <li key={idx}>{c}</li>
            ))}
          </ul>
          <p className="text-[10px] text-[#7A5B2B]/90">{actionPlan.note}</p>
        </div>
      )}

      {/* Work Orders */}
      <div className="rounded-xl border border-[#17283E]/10 bg-white p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h4 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#17283E]">
            <ClipboardList className="h-3.5 w-3.5 text-[#B38B52]" />
            Work Orders ({workOrders.length})
          </h4>
          {canMutate && (
            <button
              type="button"
              onClick={() => setShowWoForm((v) => !v)}
              className="rounded-lg border border-[#17283E]/20 bg-[#F8F7F3] px-2.5 py-1 text-[11px] font-semibold text-[#17283E] hover:border-[#B38B52]"
            >
              {showWoForm ? 'Cancel' : '+ Create Work Order'}
            </button>
          )}
        </div>

        {showWoForm && (
          <form onSubmit={handleCreateWo} className="space-y-2 rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] p-3 text-xs">
            <input
              value={woTitle}
              onChange={(e) => setWoTitle(e.target.value)}
              placeholder="Work order title (e.g., Verify bank transaction log)"
              className="w-full rounded border border-[#17283E]/20 bg-white px-2.5 py-1.5"
            />
            <textarea
              value={woDesc}
              onChange={(e) => setWoDesc(e.target.value)}
              rows={2}
              placeholder="Actionable instructions for assigned department/officer..."
              className="w-full rounded border border-[#17283E]/20 bg-white px-2.5 py-1.5"
            />
            <div className="grid gap-2 sm:grid-cols-3">
              <select
                value={woPriority}
                onChange={(e) => setWoPriority(e.target.value as 'P1' | 'P2' | 'P3' | 'P4')}
                className="rounded border border-[#17283E]/20 bg-white px-2 py-1.5"
              >
                <option value="P1">P1 — Critical</option>
                <option value="P2">P2 — High</option>
                <option value="P3">P3 — Standard</option>
                <option value="P4">P4 — Low</option>
              </select>
              <select
                value={woDept}
                onChange={(e) => setWoDept(e.target.value)}
                className="rounded border border-[#17283E]/20 bg-white px-2 py-1.5"
              >
                <option value="">Department (Optional)</option>
                {departments.map((d) => (
                  <option key={d.department_code} value={d.department_code}>
                    {d.department_name}
                  </option>
                ))}
              </select>
              <select
                value={woOfficer}
                onChange={(e) => setWoOfficer(e.target.value)}
                className="rounded border border-[#17283E]/20 bg-white px-2 py-1.5"
              >
                <option value="">Officer (Optional)</option>
                {officers.map((o) => (
                  <option key={o.officer_id} value={o.officer_id}>
                    {o.display_name} ({o.active_caseload}/{o.capacity_limit})
                  </option>
                ))}
              </select>
            </div>
            <button
              type="submit"
              disabled={busy}
              className="rounded-lg bg-[#17283E] px-3 py-1.5 text-[11px] font-semibold text-white disabled:opacity-50"
            >
              {busy ? 'Creating...' : 'Save Work Order'}
            </button>
          </form>
        )}

        {loading ? (
          <p className="text-xs text-[#697586]">Loading work orders...</p>
        ) : workOrders.length === 0 ? (
          <p className="text-xs text-[#697586]">No work orders created for this grievance yet.</p>
        ) : (
          <div className="space-y-2">
            {workOrders.map((wo) => (
              <div key={wo.work_order_id} className="rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] p-3 text-xs space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-[#17283E]">{wo.title}</span>
                  <span className="rounded bg-white border border-[#E8E4DC] px-2 py-0.5 font-mono text-[10px]">
                    {wo.priority} · {wo.status}
                  </span>
                </div>
                <p className="text-[#536170]">{wo.description}</p>
                <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] text-[#697586]">
                  <span className="font-mono">
                    {wo.department_code || 'No dept'} · {wo.assigned_officer_id || 'Unassigned'}
                  </span>
                  {canMutate && wo.status !== 'COMPLETED' && wo.status !== 'CANCELLED' && (
                    <div className="flex gap-1.5">
                      {wo.status === 'OPEN' && (
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void handleAdvanceWo(wo.work_order_id, 'IN_PROGRESS')}
                          className="rounded border border-[#17283E]/20 bg-white px-2 py-0.5 font-semibold text-[#17283E] hover:border-[#B38B52]"
                        >
                          Start
                        </button>
                      )}
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void handleAdvanceWo(wo.work_order_id, 'COMPLETED')}
                        className="rounded border border-emerald-300 bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-800"
                      >
                        Complete
                      </button>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Resolution Proposals */}
      <div className="rounded-xl border border-[#17283E]/10 bg-white p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h4 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#17283E]">
            <CheckCircle2 className="h-3.5 w-3.5 text-[#B38B52]" />
            Resolution Proposals ({proposals.length})
          </h4>
          {canMutate && (
            <button
              type="button"
              onClick={() => setShowPropForm((v) => !v)}
              className="rounded-lg border border-[#17283E]/20 bg-[#F8F7F3] px-2.5 py-1 text-[11px] font-semibold text-[#17283E] hover:border-[#B38B52]"
            >
              {showPropForm ? 'Cancel' : '+ Propose Resolution'}
            </button>
          )}
        </div>
        {showPropForm && (
          <form onSubmit={handleCreateProp} className="space-y-2 rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] p-3 text-xs">
            <textarea
              value={propSummary}
              onChange={(e) => setPropSummary(e.target.value)}
              rows={2}
              placeholder="Describe the proposed resolution outcome for supervisory approval..."
              className="w-full rounded border border-[#17283E]/20 bg-white px-2.5 py-1.5"
            />
            <button
              type="submit"
              disabled={busy}
              className="rounded-lg bg-[#17283E] px-3 py-1.5 text-[11px] font-semibold text-white disabled:opacity-50"
            >
              Submit Proposal
            </button>
          </form>
        )}
        {proposals.length === 0 ? (
          <p className="text-xs text-[#697586]">No resolution proposals submitted yet.</p>
        ) : (
          <div className="space-y-2">
            {proposals.map((p) => (
              <div key={p.proposal_id} className="rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] p-3 text-xs space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono text-[10px] text-[#697586]">{p.proposal_id} · {p.proposal_source}</span>
                  <span className="rounded bg-white border border-[#E8E4DC] px-2 py-0.5 text-[10px] font-semibold">
                    {p.approval_status}
                  </span>
                </div>
                <p className="text-[#17283E]">{p.outcome_summary}</p>
                {canMutate && p.approval_status === 'PENDING_HUMAN_APPROVAL' && (
                  <div className="flex gap-2 pt-1">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleReviewProp(p.proposal_id, 'APPROVED')}
                      className="rounded border border-emerald-300 bg-emerald-50 px-2.5 py-0.5 text-[10px] font-semibold text-emerald-800"
                    >
                      Approve
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleReviewProp(p.proposal_id, 'REJECTED')}
                      className="rounded border border-rose-300 bg-rose-50 px-2.5 py-0.5 text-[10px] font-semibold text-rose-800"
                    >
                      Reject
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Action Executions */}
      <div className="rounded-xl border border-[#17283E]/10 bg-white p-4 space-y-2.5">
        <h4 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#17283E]">
          <ShieldAlert className="h-3.5 w-3.5 text-[#B38B52]" />
          Orchestrator Executions ({executions.length})
        </h4>
        {executions.length === 0 ? (
          <p className="text-xs text-[#697586]">No policy-gated executions recorded for this grievance.</p>
        ) : (
          <div className="space-y-1.5">
            {executions.slice(0, 8).map((ex) => (
              <div key={ex.action_id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] px-3 py-2 text-[11px]">
                <div>
                  <span className="font-mono font-semibold text-[#17283E]">{ex.action_type}</span>
                  <span className="ml-2 text-[#697586]">{ex.actor_id}</span>
                  {ex.error_message && <p className="text-[10px] text-rose-700">{ex.error_message}</p>}
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="rounded bg-white border border-[#E8E4DC] px-1.5 py-0.5 font-mono text-[10px]">
                    {ex.status}
                  </span>
                  {canMutate && ex.status === 'REQUIRES_HUMAN_APPROVAL' && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleDecideExec(ex.action_id, 'approve')}
                      className="inline-flex items-center gap-0.5 rounded bg-[#17283E] px-2 py-0.5 text-[10px] font-semibold text-white"
                    >
                      <Play className="h-2.5 w-2.5" /> Approve
                    </button>
                  )}
                  {canMutate && (ex.status === 'FAILED' || ex.status === 'RETRY_PENDING') && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleDecideExec(ex.action_id, 'retry')}
                      className="inline-flex items-center gap-0.5 rounded border border-[#B38B52] bg-[#FBF5EA] px-2 py-0.5 text-[10px] font-semibold text-[#7A5B2B]"
                    >
                      <RefreshCw className="h-2.5 w-2.5" /> Retry
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Assignment History */}
      {assignHistory.length > 0 && (
        <div className="rounded-xl border border-[#17283E]/10 bg-white p-4 space-y-2">
          <h4 className="text-xs font-bold uppercase tracking-wider text-[#17283E]">
            Assignment History ({assignHistory.length})
          </h4>
          <div className="space-y-1.5 text-[11px]">
            {assignHistory.map((h, i) => (
              <div key={i} className="rounded border border-[#E8E4DC] bg-[#F8F7F3] px-3 py-1.5">
                <span className="font-medium text-[#17283E]">
                  {h.from_officer || 'Unassigned'} → {h.to_officer || 'Unassigned'}
                </span>
                {h.to_department && <span className="ml-1.5 font-mono text-[10px] text-[#697586]">({h.to_department})</span>}
                <span className="block text-[10px] text-[#697586]">
                  By {h.actor_ref} · {h.reason || 'Assignment update'}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
