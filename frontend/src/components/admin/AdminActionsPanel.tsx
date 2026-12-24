"use client";

import React, { useEffect, useState } from "react";
import { Bell, Building2, CheckSquare, ClipboardList, Users } from "lucide-react";

const ADMIN_BACKEND_BASE =
  process.env.NEXT_PUBLIC_CIPHER_BACKEND_BASE?.replace(/\/$/, "") ||
  "http://127.0.0.1:8443";

interface OpsSummary {
  configured_departments: number;
  configured_officers: number;
  work_orders_count: number;
  resolution_proposals_count: number;
  executed_actions_count: number;
  pending_human_approvals: number;
  open_disputes_count: number;
  notification_outbox_count: number;
  department_configuration_status: string;
  officer_configuration_status: string;
  external_delivery_mode: string;
  actor_scope_role: string;
}

export function AdminActionsPanel({
  token,
  refreshKey,
}: {
  token: string;
  refreshKey: number;
}) {
  const [ops, setOps] = useState<OpsSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    fetch(`${ADMIN_BACKEND_BASE}/api/v1/actions/ops-summary`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
      signal: controller.signal,
    })
      .then(async (res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return (await res.json()) as OpsSummary;
      })
      .then((data) => {
        setError(null);
        setOps(data);
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          setError(err instanceof Error ? err.message : "Unavailable");
        }
      });
    return () => controller.abort();
  }, [token, refreshKey]);

  return (
    <section className="space-y-3 rounded-lg border border-slate-200 bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2">
          <CheckSquare className="h-4 w-4 text-indigo-700" />
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Action Orchestrator & Operational Governance (Phases 7–10)
            </h2>
            <p className="text-[11px] text-slate-500">
              Policy-gated execution, work orders, human approvals, disputes & simulated outbox
            </p>
          </div>
        </div>
        {ops && (
          <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-600">
            Delivery: {ops.external_delivery_mode}
          </span>
        )}
      </div>

      {error ? (
        <div className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
          Action Orchestrator summary unavailable ({error}).
        </div>
      ) : !ops ? (
        <div className="grid gap-3 md:grid-cols-4">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="h-16 animate-pulse rounded-md bg-slate-100" />
          ))}
        </div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
            <div className="flex items-center justify-between text-[11px] font-medium text-slate-500">
              <span>Departments / Officers</span>
              <Building2 className="h-3.5 w-3.5 text-slate-500" />
            </div>
            <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900">
              {ops.configured_departments} / {ops.configured_officers}
            </p>
            <p className="text-[10px] text-slate-500">
              {ops.department_configuration_status} · {ops.officer_configuration_status}
            </p>
          </div>

          <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
            <div className="flex items-center justify-between text-[11px] font-medium text-slate-500">
              <span>Executed / Pending Approval</span>
              <Users className="h-3.5 w-3.5 text-indigo-600" />
            </div>
            <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900">
              {ops.executed_actions_count} / {ops.pending_human_approvals}
            </p>
            <p className="text-[10px] text-slate-500">Policy-gated executions</p>
          </div>

          <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
            <div className="flex items-center justify-between text-[11px] font-medium text-slate-500">
              <span>Work Orders / Disputes</span>
              <ClipboardList className="h-3.5 w-3.5 text-amber-600" />
            </div>
            <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900">
              {ops.work_orders_count} / {ops.open_disputes_count}
            </p>
            <p className="text-[10px] text-slate-500">
              {ops.resolution_proposals_count} resolution proposal(s)
            </p>
          </div>

          <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
            <div className="flex items-center justify-between text-[11px] font-medium text-slate-500">
              <span>Notification Outbox</span>
              <Bell className="h-3.5 w-3.5 text-emerald-600" />
            </div>
            <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900">
              {ops.notification_outbox_count}
            </p>
            <p className="text-[10px] text-slate-500">Local simulated delivery only</p>
          </div>
        </div>
      )}
    </section>
  );
}
