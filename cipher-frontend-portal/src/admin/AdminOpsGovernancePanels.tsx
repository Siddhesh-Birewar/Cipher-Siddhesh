import React, { useCallback, useEffect, useState } from 'react';
import {
  acknowledgePredictiveAlert,
  backfillGenuineAiBriefs,
  evaluateBatchSlas,
  fetchManagedDepartments,
  fetchManagedOfficers,
  fetchPredictiveAlerts,
  fetchSlaConfigs,
  fetchWorkOrders,
  seedStatutorySlaConfigs,
  syncVerifiedRegistry,
  updateManagedOfficer,
} from './adminApi';
import type {
  ManagedDepartment,
  ManagedOfficer,
  PredictiveAlertItem,
  SlaConfigItem,
  WorkOrderItem,
} from './adminTypes';

export interface AdminPredictiveControlsProps {
  token: string;
  isDistrictAdmin: boolean;
  canMutate: boolean;
  domain?: string;
  onOpenCase?: (grievanceId: string) => void;
  onRefreshParent: () => void;
}

export const AdminPredictiveControls: React.FC<AdminPredictiveControlsProps> = ({
  token,
  isDistrictAdmin,
  canMutate,
  domain,
  onOpenCase,
  onRefreshParent,
}) => {
  const [configs, setConfigs] = useState<SlaConfigItem[]>([]);
  const [alerts, setAlerts] = useState<PredictiveAlertItem[]>([]);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [cfgs, al] = await Promise.all([
        fetchSlaConfigs(token),
        fetchPredictiveAlerts(token, { status: 'GENERATED', limit: 20 }),
      ]);
      setConfigs(cfgs);
      setAlerts(al);
    } catch {
      // Non-blocking secondary panel
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleSeedSlas() {
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const res = await seedStatutorySlaConfigs(token);
      setMsg(`Loaded ${res.seeded_count} statutory SLA rules from ${res.source}.`);
      await load();
      onRefreshParent();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Failed to seed statutory SLAs.');
    } finally {
      setBusy(false);
    }
  }

  async function handleEvaluateBatch() {
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const res = await evaluateBatchSlas(token, { limit: 50, domain });
      setMsg(
        `Evaluated ${res.evaluated} active case(s): ${res.risk_or_breach_flagged} at risk/breached, ${res.alerts_created} new alert(s).`,
      );
      await load();
      onRefreshParent();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'SLA evaluation failed.');
    } finally {
      setBusy(false);
    }
  }

  async function handleAckAlert(aid: string, status: 'ACKNOWLEDGED' | 'DISMISSED') {
    setBusy(true);
    setErr(null);
    try {
      await acknowledgePredictiveAlert(token, aid, {
        status,
        reason: `Officer marked SLA alert as ${status}.`,
      });
      await load();
      onRefreshParent();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Unable to update alert.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3 pt-2 border-t border-[#EAE6DE] text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-[11px] font-semibold text-[#536170]">
          {configs.length} approved statutory SLA rule(s) · {alerts.length} active alert(s)
        </span>
        <div className="flex flex-wrap gap-2">
          {isDistrictAdmin && (
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleSeedSlas()}
              className="rounded-lg border border-[#B38B52]/50 bg-[#FBF5EA] px-2.5 py-1 text-[11px] font-semibold text-[#7A5B2B] hover:bg-[#F3E7D1] disabled:opacity-50"
            >
              Load Statutory SLAs
            </button>
          )}
          {canMutate && (
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleEvaluateBatch()}
              className="rounded-lg bg-[#17283E] px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-[#223956] disabled:opacity-50"
            >
              {busy ? 'Evaluating...' : 'Evaluate Active SLAs'}
            </button>
          )}
        </div>
      </div>
      {err && <p className="rounded border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-rose-800">{err}</p>}
      {msg && <p className="rounded border border-emerald-200 bg-emerald-50 px-2.5 py-1.5 text-emerald-800">{msg}</p>}

      {alerts.length > 0 && (
        <div className="space-y-1.5">
          {alerts.slice(0, 6).map((a) => (
            <div
              key={a.alert_id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] px-3 py-2"
            >
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="rounded bg-rose-100 px-1.5 py-0.5 text-[10px] font-bold text-rose-800">
                    {a.severity}
                  </span>
                  <span className="font-mono text-[11px] font-semibold text-[#17283E]">
                    {a.alert_type}
                  </span>
                  {a.grievance_id && onOpenCase && (
                    <button
                      type="button"
                      onClick={() => onOpenCase(a.grievance_id!)}
                      className="font-mono text-[11px] text-[#B38B52] underline"
                    >
                      {a.grievance_id}
                    </button>
                  )}
                </div>
                <p className="text-[10px] text-[#536170] mt-0.5">
                  {String(a.evidence?.explanation || a.reason_codes.join(', ') || 'SLA threshold triggered')}
                </p>
              </div>
              {canMutate && (
                <div className="flex gap-1.5">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleAckAlert(a.alert_id, 'ACKNOWLEDGED')}
                    className="rounded border border-[#17283E]/20 bg-white px-2 py-0.5 text-[10px] font-semibold text-[#17283E]"
                  >
                    Acknowledge
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleAckAlert(a.alert_id, 'DISMISSED')}
                    className="rounded border border-[#E8E4DC] bg-white px-2 py-0.5 text-[10px] text-[#697586]"
                  >
                    Dismiss
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export interface AdminOpsControlsProps {
  token: string;
  isDistrictAdmin: boolean;
  onOpenCase?: (grievanceId: string) => void;
  onRefreshParent: () => void;
}

export const AdminOpsControls: React.FC<AdminOpsControlsProps> = ({
  token,
  isDistrictAdmin,
  onOpenCase,
  onRefreshParent,
}) => {
  const [depts, setDepts] = useState<ManagedDepartment[]>([]);
  const [officers, setOfficers] = useState<ManagedOfficer[]>([]);
  const [workOrders, setWorkOrders] = useState<WorkOrderItem[]>([]);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [d, o, w] = await Promise.all([
        fetchManagedDepartments(token),
        fetchManagedOfficers(token),
        fetchWorkOrders(token, { limit: 10 }),
      ]);
      setDepts(d);
      setOfficers(o);
      setWorkOrders(w);
    } catch {
      // Non-blocking
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleSyncRegistry() {
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const res = await syncVerifiedRegistry(token);
      setMsg(
        `Synced ${res.departments_synced} departments (${res.category_rows_mapped} categories mapped) and ${res.officers_synced} verified officer(s).`,
      );
      await load();
      onRefreshParent();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Registry sync failed.');
    } finally {
      setBusy(false);
    }
  }

  async function handleBackfillAi() {
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const res = await backfillGenuineAiBriefs(token, { limit: 5, mode: 'auto' });
      setMsg(
        `AI Brief backfill: ${res.processed} completed, ${res.review_required} review-required, ${res.failed} failed (${res.eligible} genuine eligible remaining).`,
      );
      onRefreshParent();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'AI brief backfill failed.');
    } finally {
      setBusy(false);
    }
  }

  async function handleToggleOfficer(off: ManagedOfficer) {
    setBusy(true);
    setErr(null);
    try {
      await updateManagedOfficer(token, off.officer_id, { is_active: !off.is_active });
      await load();
      onRefreshParent();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Failed to update officer status.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3 pt-2 border-t border-[#EAE6DE] text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-[11px] font-semibold text-[#536170]">
          {depts.length} dept(s) · {officers.length} officer(s) · {workOrders.length} recent work order(s)
        </span>
        {isDistrictAdmin && (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleSyncRegistry()}
              className="rounded-lg bg-[#17283E] px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-[#223956] disabled:opacity-50"
            >
              Sync Verified Depts &amp; Officers
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleBackfillAi()}
              className="rounded-lg border border-[#B38B52]/50 bg-[#FBF5EA] px-2.5 py-1 text-[11px] font-semibold text-[#7A5B2B] hover:bg-[#F3E7D1] disabled:opacity-50"
            >
              {busy ? 'Running...' : 'Backfill 5 Genuine AI Briefs'}
            </button>
          </div>
        )}
      </div>

      {err && <p className="rounded border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-rose-800">{err}</p>}
      {msg && <p className="rounded border border-emerald-200 bg-emerald-50 px-2.5 py-1.5 text-emerald-800">{msg}</p>}

      {officers.length > 0 && (
        <div className="grid gap-2 sm:grid-cols-2">
          {officers.map((o) => (
            <div
              key={o.officer_id}
              className="flex items-center justify-between gap-2 rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] px-3 py-2"
            >
              <div className="min-w-0">
                <p className="font-semibold text-[#17283E] truncate">{o.display_name}</p>
                <p className="font-mono text-[10px] text-[#697586]">
                  {o.department_code || 'MULTI'} · Load {o.active_caseload}/{o.capacity_limit}
                </p>
              </div>
              {isDistrictAdmin && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handleToggleOfficer(o)}
                  className={`rounded px-2 py-0.5 text-[10px] font-semibold border ${
                    o.is_active
                      ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                      : 'border-slate-300 bg-slate-100 text-slate-600'
                  }`}
                >
                  {o.is_active ? 'Active' : 'Inactive'}
                </button>
              )}
            </div>
          ))}
        </div>
      )}

      {workOrders.length > 0 && (
        <div className="space-y-1">
          <p className="text-[10px] font-bold uppercase tracking-wider text-[#697586]">Recent Work Orders</p>
          {workOrders.slice(0, 4).map((w) => (
            <div key={w.work_order_id} className="flex items-center justify-between gap-2 rounded border border-[#E8E4DC] bg-white px-2.5 py-1.5 text-[11px]">
              <span className="truncate font-medium text-[#17283E]">{w.title}</span>
              <div className="flex shrink-0 items-center gap-2">
                {onOpenCase && (
                  <button
                    type="button"
                    onClick={() => onOpenCase(w.grievance_id)}
                    className="font-mono text-[10px] text-[#B38B52] underline"
                  >
                    {w.grievance_id}
                  </button>
                )}
                <span className="font-mono text-[10px] text-[#697586]">{w.status}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
