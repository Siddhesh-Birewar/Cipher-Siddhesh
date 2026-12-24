"use client";

import React from "react";
import { ShieldAlert } from "lucide-react";
import type { AdminAnalytics, AdminAnalyticsBucket } from "@/lib/adminTypes";

interface AdminDepartmentAnalyticsProps {
  analytics: AdminAnalytics | null;
  loading: boolean;
  activeDomain: string;
  activeStatus: string;
  activeChannel: string;
  onToggleDomain: (domainKey: string) => void;
  onToggleStatus: (statusKey: string) => void;
  onToggleChannel: (channelKey: string) => void;
}

const DOMAIN_COLORS: Record<string, string> = {
  CYBERCRIME: "#4f46e5",
  ONLINE_FRAUD: "#f97316",
  WOMEN_SAFETY: "#be123c",
  CHILD_SAFETY: "#7c2d12",
  UNCLASSIFIED: "#64748b",
};

const STATUS_COLORS: Record<string, string> = {
  registered: "#2563eb",
  pending: "#d97706",
  triaged: "#4f46e5",
  in_review: "#0284c7",
  under_investigation: "#4338ca",
  clarification_required: "#ea580c",
  escalated: "#dc2626",
  resolved: "#16a34a",
  disputed: "#b45309",
  reopened: "#c2410c",
  closed: "#475569",
};

function BarGroup({
  title,
  subtitle,
  items,
  total,
  activeKey,
  getColor,
  onToggle,
}: {
  title: string;
  subtitle: string;
  items: AdminAnalyticsBucket[];
  total: number;
  activeKey: string;
  getColor: (key: string) => string;
  onToggle?: (key: string) => void;
}) {
  const max = items.reduce((m, i) => Math.max(m, i.count), 0);

  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4">
      <div className="mb-3">
        <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
        <p className="text-xs text-slate-500">{subtitle}</p>
      </div>
      {items.length === 0 ? (
        <p className="rounded-md border border-dashed border-slate-200 px-3 py-5 text-center text-xs text-slate-500">
          No authorized records available.
        </p>
      ) : (
        <div className="space-y-2">
          {items.map((item) => {
            const pct = total > 0 ? Math.round((item.count / total) * 100) : 0;
            const width = max > 0 ? Math.max(4, Math.round((item.count / max) * 100)) : 0;
            const active = activeKey === item.key;
            const clickable = Boolean(onToggle);

            return (
              <button
                key={item.key}
                type="button"
                disabled={!clickable}
                aria-pressed={clickable ? active : undefined}
                onClick={() => onToggle?.(item.key)}
                className={`block w-full rounded-md border px-2.5 py-2 text-left transition ${
                  active
                    ? "border-indigo-600 bg-indigo-50/60 ring-1 ring-indigo-500/40"
                    : clickable
                    ? "border-transparent bg-slate-50/70 hover:border-slate-300 hover:bg-slate-100/80"
                    : "cursor-default border-transparent bg-slate-50/50"
                }`}
              >
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="flex min-w-0 items-center gap-1.5 font-medium text-slate-800">
                    <span className="truncate">{item.label}</span>
                    {item.is_restricted && (
                      <span className="shrink-0 rounded border border-rose-300 bg-rose-50 px-1 py-0.5 text-[10px] font-semibold uppercase text-rose-700">
                        Restricted
                      </span>
                    )}
                  </span>
                  <span className="shrink-0 tabular-nums text-slate-600">
                    <strong className="font-semibold text-slate-900">{item.count}</strong> ({pct}%)
                  </span>
                </div>
                <div className="mt-1.5 h-2 w-full overflow-hidden rounded bg-slate-200">
                  <div
                    className="h-full rounded transition-all"
                    style={{
                      width: `${width}%`,
                      backgroundColor: getColor(item.key),
                    }}
                  />
                </div>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

export function AdminDepartmentAnalytics({
  analytics,
  loading,
  activeDomain,
  activeStatus,
  activeChannel,
  onToggleDomain,
  onToggleStatus,
  onToggleChannel,
}: AdminDepartmentAnalyticsProps) {
  if (loading && !analytics) {
    return (
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {[1, 2, 3].map((n) => (
          <div
            key={n}
            className="h-44 animate-pulse rounded-lg border border-slate-200 bg-slate-100"
          />
        ))}
      </div>
    );
  }

  if (!analytics) {
    return (
      <div className="rounded-lg border border-dashed border-slate-300 bg-white p-6 text-center text-sm text-slate-500">
        Analytics unavailable for the current request scope.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {analytics.restricted_aggregate_note && (
        <div className="flex items-start gap-2.5 rounded-lg border border-amber-300 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
          <p>{analytics.restricted_aggregate_note}</p>
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        <BarGroup
          title="Cases by Domain"
          subtitle="Click a bar to cross-filter the queue."
          items={analytics.by_domain}
          total={analytics.total_grievances}
          activeKey={activeDomain}
          getColor={(k) => DOMAIN_COLORS[k] ?? "#4f46e5"}
          onToggle={onToggleDomain}
        />

        <BarGroup
          title="Cases by Status"
          subtitle="Live lifecycle distribution from public.grievances."
          items={analytics.by_status}
          total={analytics.total_grievances}
          activeKey={activeStatus}
          getColor={(k) => STATUS_COLORS[k] ?? "#334155"}
          onToggle={onToggleStatus}
        />

        <BarGroup
          title="Intake Channels"
          subtitle="Originating channel breakdown."
          items={analytics.by_channel}
          total={analytics.total_grievances}
          activeKey={activeChannel}
          getColor={(k) =>
            k === "telegram"
              ? "#0284c7"
              : k === "gmail"
              ? "#dc2626"
              : "#1b1a33"
          }
          onToggle={onToggleChannel}
        />
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        <BarGroup
          title="Review State"
          subtitle="Human-review requirement flags."
          items={analytics.by_review_state}
          total={analytics.total_grievances}
          activeKey=""
          getColor={(k) => (k === "HUMAN_REVIEW_REQUIRED" ? "#d97706" : "#16a34a")}
        />

        <BarGroup
          title="Policy Master Approval"
          subtitle="public.cipher_policy_master approval distribution."
          items={analytics.by_policy_approval}
          total={analytics.by_policy_approval.reduce((s, x) => s + x.count, 0)}
          activeKey=""
          getColor={(k) => (k === "APPROVED" ? "#16a34a" : "#d97706")}
        />

        <BarGroup
          title="Incident Grouping"
          subtitle={`${analytics.unique_root_incidents} active root incident(s) linked.`}
          items={analytics.by_duplicate_relationship}
          total={analytics.total_grievances}
          activeKey=""
          getColor={(k) =>
            k === "DUPLICATE_SUBMISSION" || k === "SAME_INCIDENT"
              ? "#7c3aed"
              : k === "RELATED_INCIDENT"
              ? "#2563eb"
              : "#64748b"
          }
        />
      </div>

      <p className="text-[11px] text-slate-500">
        SLA configuration coverage: {analytics.sla_configured_subcategories} configured /{" "}
        {analytics.sla_unconfigured_subcategories} unconfigured subcategories in{" "}
        <code>public.cipher_category_master</code>.
      </p>
    </div>
  );
}
