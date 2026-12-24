"use client";

import React, { useEffect, useState } from "react";
import { Activity, AlertTriangle, Clock, GitBranch, Info } from "lucide-react";

const ADMIN_BACKEND_BASE =
  process.env.NEXT_PUBLIC_CIPHER_BACKEND_BASE?.replace(/\/$/, "") ||
  "http://127.0.0.1:8443";

interface PredictiveSummary {
  total_authorized_grievances: number;
  sla_risk_counts: Record<string, number>;
  actual_breached_count: number;
  predicted_at_risk_count: number;
  predicted_imminent_count: number;
  sla_unconfigured_count: number;
  completed_grievances_count: number;
  resolution_model_status: string;
  active_alerts_count: number;
  persisted_assessments_count: number;
  last_evaluated_at: string;
  ai_generated_disclaimer: string;
  recurrence: {
    capability_status: string;
    total_root_incidents_observed: number;
    total_grouped_grievances: number;
    duplicate_submissions_count: number;
    explanation: string;
    findings: Array<{
      pattern_key: string;
      domain_id: string;
      relationship_type: string;
      distinct_root_incidents: number;
      total_linked_grievances: number;
      explanation: string;
    }>;
  };
  bottlenecks: {
    capability_status: string;
    department_configured_subcategories: number;
    department_unconfigured_subcategories: number;
    explanation: string;
  };
}

export function AdminPredictivePanel({
  token,
  domain,
  refreshKey,
}: {
  token: string;
  domain: string;
  refreshKey: number;
}) {
  const [summary, setSummary] = useState<PredictiveSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    const qs = domain ? `?domain=${encodeURIComponent(domain)}` : "";
    fetch(`${ADMIN_BACKEND_BASE}/api/v1/predictive-intelligence/summary${qs}`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
      signal: controller.signal,
    })
      .then(async (res) => {
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        return (await res.json()) as PredictiveSummary;
      })
      .then((data) => {
        setError(null);
        setSummary(data);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setError(err instanceof Error ? err.message : "Unable to load predictive summary.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [token, domain, refreshKey]);

  return (
    <section className="space-y-3 rounded-lg border border-slate-200 bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2">
          <Activity className="h-4 w-4 text-indigo-700" />
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Predictive Intelligence (Phase 6)
            </h2>
            <p className="text-[11px] text-slate-500">
              Proactive SLA risk, recurrence patterns, resolution-model readiness & bottlenecks
            </p>
          </div>
        </div>
        {summary && (
          <span className="text-[10px] text-slate-500">
            Last evaluated: {new Date(summary.last_evaluated_at).toLocaleTimeString()}
          </span>
        )}
      </div>

      {loading && !summary ? (
        <div className="grid gap-3 md:grid-cols-4">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="h-20 animate-pulse rounded-md bg-slate-100" />
          ))}
        </div>
      ) : error ? (
        <div className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
          Predictive Intelligence unavailable ({error}).
        </div>
      ) : summary ? (
        <div className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
              <div className="flex items-center justify-between text-[11px] font-medium text-slate-500">
                <span>Actual SLA Breached</span>
                <AlertTriangle className="h-3.5 w-3.5 text-red-600" />
              </div>
              <p className="mt-1 text-xl font-semibold tabular-nums text-slate-900">
                {summary.sla_unconfigured_count === summary.total_authorized_grievances &&
                summary.total_authorized_grievances > 0
                  ? "Unconfigured"
                  : summary.actual_breached_count}
              </p>
              <p className="text-[10px] text-slate-500">
                {summary.sla_unconfigured_count} unconfigured SLA(s)
              </p>
            </div>

            <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
              <div className="flex items-center justify-between text-[11px] font-medium text-slate-500">
                <span>Predicted Risk / Imminent</span>
                <Clock className="h-3.5 w-3.5 text-amber-600" />
              </div>
              <p className="mt-1 text-xl font-semibold tabular-nums text-slate-900">
                {summary.predicted_at_risk_count} / {summary.predicted_imminent_count}
              </p>
              <p className="text-[10px] text-slate-500">
                {summary.active_alerts_count} active alert(s) queued
              </p>
            </div>

            <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
              <div className="flex items-center justify-between text-[11px] font-medium text-slate-500">
                <span>Resolution-Time Model</span>
                <Info className="h-3.5 w-3.5 text-slate-500" />
              </div>
              <p className="mt-1 text-sm font-semibold text-slate-800">
                {summary.resolution_model_status}
              </p>
              <p className="text-[10px] text-slate-500">
                {summary.completed_grievances_count} verified completed record(s)
              </p>
            </div>

            <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
              <div className="flex items-center justify-between text-[11px] font-medium text-slate-500">
                <span>Recurrence Patterns</span>
                <GitBranch className="h-3.5 w-3.5 text-violet-600" />
              </div>
              <p className="mt-1 text-xl font-semibold tabular-nums text-slate-900">
                {summary.recurrence.findings.length}
              </p>
              <p className="text-[10px] text-slate-500">
                {summary.recurrence.total_root_incidents_observed} root incident(s) in scope
              </p>
            </div>
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            <div className="rounded-md border border-slate-200 p-3 text-xs">
              <p className="font-semibold text-slate-800">Recurrence Intelligence</p>
              <p className="mt-1 text-slate-600">{summary.recurrence.explanation}</p>
            </div>
            <div className="rounded-md border border-slate-200 p-3 text-xs">
              <p className="font-semibold text-slate-800">
                Departmental Bottlenecks ({summary.bottlenecks.capability_status})
              </p>
              <p className="mt-1 text-slate-600">{summary.bottlenecks.explanation}</p>
            </div>
          </div>

          <p className="text-[10px] italic text-slate-500">{summary.ai_generated_disclaimer}</p>
        </div>
      ) : null}
    </section>
  );
}
