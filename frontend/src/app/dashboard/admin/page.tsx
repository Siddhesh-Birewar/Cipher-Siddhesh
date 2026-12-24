"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  BarChart3,
  ChevronLeft,
  ChevronRight,
  GitBranch,
  Home,
  Inbox,
  Lock,
  LogOut,
  PanelLeftClose,
  PanelLeftOpen,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldCheck,
  SlidersHorizontal,
} from "lucide-react";
import {
  AdminApiError,
  fetchAdminAnalytics,
  fetchAdminFilterOptions,
  fetchAdminKpis,
  fetchAdminMe,
  fetchAdminQueue,
  getAdminBackendBase,
} from "@/lib/adminApi";
import type {
  AdminAnalytics,
  AdminFilterOptions,
  AdminKpis,
  AdminPrincipal,
  AdminQueueItem,
  AdminQueueResponse,
} from "@/lib/adminTypes";
import { AdminActionsPanel } from "@/components/admin/AdminActionsPanel";
import { AdminDepartmentAnalytics } from "@/components/admin/AdminDepartmentAnalytics";
import { AdminPredictivePanel } from "@/components/admin/AdminPredictivePanel";
import { AdminQuickTriageDrawer } from "@/components/admin/AdminQuickTriageDrawer";

const TOKEN_STORAGE_KEY = "cipher_admin_bearer_token";

export default function AdminDashboardPage() {
  const [token, setToken] = useState<string>("");
  const [tokenInput, setTokenInput] = useState<string>("");
  const [authReady, setAuthReady] = useState(false);

  const [principal, setPrincipal] = useState<AdminPrincipal | null>(null);
  const [authError, setAuthError] = useState<string | null>(null);

  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [analyticsOpen, setAnalyticsOpen] = useState(true);
  const [filtersOpen, setFiltersOpen] = useState(false);

  // Backend-driven filter state
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [domain, setDomain] = useState("");
  const [subcategory, setSubcategory] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [channel, setChannel] = useState("");
  const [slaStatus, setSlaStatus] = useState("");
  const [humanReviewOnly, setHumanReviewOnly] = useState(false);
  const [unassignedOnly, setUnassignedOnly] = useState(false);
  const [emergencyOnly, setEmergencyOnly] = useState(false);
  const [groupedOnly, setGroupedOnly] = useState(false);
  const [periodDays, setPeriodDays] = useState(30);
  const [sortBy, setSortBy] = useState<"created_at" | "grievance_id" | "status" | "domain_id">(
    "created_at"
  );
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);
  const pageSize = 20;

  // Live API data state
  const [kpis, setKpis] = useState<AdminKpis | null>(null);
  const [queue, setQueue] = useState<AdminQueueResponse | null>(null);
  const [analytics, setAnalytics] = useState<AdminAnalytics | null>(null);
  const [filterOpts, setFilterOpts] = useState<AdminFilterOptions | null>(null);
  const [loading, setLoading] = useState(false);
  const [dataError, setDataError] = useState<string | null>(null);
  const [selectedGrievanceId, setSelectedGrievanceId] = useState<string | null>(null);
  const [refreshTick, setRefreshTick] = useState(0);

  const searchTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    const saved = typeof window !== "undefined" ? window.sessionStorage.getItem(TOKEN_STORAGE_KEY) : null;
    if (saved) setToken(saved);
    setAuthReady(true);
  }, []);

  useEffect(() => {
    if (searchTimerRef.current) clearTimeout(searchTimerRef.current);
    searchTimerRef.current = setTimeout(() => {
      setSearch(searchInput.trim());
      setPage(1);
    }, 250);
    return () => {
      if (searchTimerRef.current) clearTimeout(searchTimerRef.current);
    };
  }, [searchInput]);

  // Verify operator principal strictly from backend
  useEffect(() => {
    if (!authReady || !token) {
      setPrincipal(null);
      return;
    }
    const controller = new AbortController();
    setAuthError(null);
    fetchAdminMe(token, controller.signal)
      .then((me) => {
        setPrincipal(me);
        if (typeof window !== "undefined") {
          const wsMap: Record<string, string> = {
            cybercrime: "CYBERCRIME",
            "online-fraud": "ONLINE_FRAUD",
            "women-safety": "WOMEN_SAFETY",
            "child-safety": "CHILD_SAFETY",
          };
          const ws = new URLSearchParams(window.location.search).get("workspace") || "";
          const mapped = wsMap[ws.toLowerCase()];
          if (mapped && me.allowed_domains.includes(mapped)) {
            setDomain(mapped);
          } else if (me.allowed_domains.length === 1) {
            setDomain(me.allowed_domains[0]);
          }
        }
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setPrincipal(null);
        if (err instanceof AdminApiError) {
          setAuthError(`${err.message} (HTTP ${err.status})`);
          if (err.status === 401 || err.status === 403) {
            window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
          }
        } else {
          setAuthError(
            `Unable to reach CIPHER backend at ${getAdminBackendBase()}. Check that the FastAPI server is running.`
          );
        }
      });
    return () => controller.abort();
  }, [authReady, token]);

  // Load filter options once authenticated
  useEffect(() => {
    if (!principal || !token) return;
    const controller = new AbortController();
    fetchAdminFilterOptions(token, controller.signal)
      .then(setFilterOpts)
      .catch(() => {
        if (!controller.signal.aborted) setFilterOpts(null);
      });
    return () => controller.abort();
  }, [principal, token, refreshTick]);

  // Load live KPIs + analytics + queue
  const loadDashboardData = useCallback(
    (signal: AbortSignal) => {
      if (!principal || !token) return;
      setLoading(true);
      setDataError(null);
      Promise.all([
        fetchAdminKpis(token, { domain: domain || undefined, period_days: periodDays }, signal),
        fetchAdminAnalytics(token, { domain: domain || undefined }, signal),
        fetchAdminQueue(
          token,
          {
            search: search || undefined,
            domain: domain || undefined,
            subcategory: subcategory || undefined,
            status: statusFilter || undefined,
            channel: channel || undefined,
            sla_status: slaStatus || undefined,
            human_review_only: humanReviewOnly,
            unassigned_only: unassignedOnly,
            emergency_only: emergencyOnly,
            grouped_only: groupedOnly,
            sort_by: sortBy,
            sort_dir: sortDir,
            page,
            page_size: pageSize,
          },
          signal
        ),
      ])
        .then(([k, a, q]) => {
          if (signal.aborted) return;
          setKpis(k);
          setAnalytics(a);
          setQueue(q);
        })
        .catch((err) => {
          if (signal.aborted) return;
          if (err instanceof AdminApiError) {
            setDataError(`${err.message} (HTTP ${err.status})`);
          } else {
            setDataError(`Data unavailable — unable to connect to ${getAdminBackendBase()}.`);
          }
        })
        .finally(() => {
          if (!signal.aborted) setLoading(false);
        });
    },
    [
      principal,
      token,
      domain,
      periodDays,
      search,
      subcategory,
      statusFilter,
      channel,
      slaStatus,
      humanReviewOnly,
      unassignedOnly,
      emergencyOnly,
      groupedOnly,
      sortBy,
      sortDir,
      page,
    ]
  );

  useEffect(() => {
    if (!principal || !token) return;
    const controller = new AbortController();
    loadDashboardData(controller.signal);
    return () => controller.abort();
  }, [principal, token, loadDashboardData, refreshTick]);

  const hasFilters = Boolean(
    search ||
      domain ||
      subcategory ||
      statusFilter ||
      channel ||
      slaStatus ||
      humanReviewOnly ||
      unassignedOnly ||
      emergencyOnly ||
      groupedOnly
  );

  function resetAllFilters() {
    setSearchInput("");
    setSearch("");
    setDomain("");
    setSubcategory("");
    setStatusFilter("");
    setChannel("");
    setSlaStatus("");
    setHumanReviewOnly(false);
    setUnassignedOnly(false);
    setEmergencyOnly(false);
    setGroupedOnly(false);
    setPage(1);
  }

  function handleSignIn(e: React.FormEvent) {
    e.preventDefault();
    const cleaned = tokenInput.trim();
    if (!cleaned) return;
    window.sessionStorage.setItem(TOKEN_STORAGE_KEY, cleaned);
    setToken(cleaned);
    setTokenInput("");
  }

  function handleSignOut() {
    window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    setToken("");
    setPrincipal(null);
    setKpis(null);
    setQueue(null);
    setAnalytics(null);
    setFilterOpts(null);
    setSelectedGrievanceId(null);
  }

  const availableSubcategories = useMemo(() => {
    if (!filterOpts) return [];
    if (!domain) return filterOpts.subcategories;
    return filterOpts.subcategories.filter((s) => s.domain_id === domain);
  }, [filterOpts, domain]);

  // Unauthenticated gate (Strictly real Supabase Auth Bearer token — zero fictional personas)
  if (!principal) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-100 p-6">
        <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-7 shadow-sm">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#1b1a33] text-white">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-900">
                CIPHER Administrator Sign-In
              </h1>
              <p className="text-xs text-slate-500">
                Verified Supabase Auth operator access required
              </p>
            </div>
          </div>

          <p className="mt-4 text-xs leading-relaxed text-slate-600">
            Administrator access is protected via centralized Supabase Auth with
            server-verified role and domain claims (
            <code className="rounded bg-slate-100 px-1 py-0.5 text-[11px]">
              CYBERCRIME_ADMIN
            </code>
            ,{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5 text-[11px]">
              ONLINE_FRAUD_ADMIN
            </code>
            ,{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5 text-[11px]">
              WOMEN_SAFETY_ADMIN
            </code>
            ,{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5 text-[11px]">
              CHILD_SAFETY_ADMIN
            </code>
            ). Fictional personas are disabled.
          </p>

          <Link
            href="/admin/login"
            className="mt-4 block w-full rounded-md bg-[#1b1a33] px-4 py-2.5 text-center text-xs font-semibold text-white transition hover:bg-indigo-900"
          >
            Go to Administrator Sign-In (/admin/login)
          </Link>

          {authError && (
            <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
              {authError}
            </div>
          )}

          <details className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3">
            <summary className="cursor-pointer text-[11px] font-medium text-slate-600">
              Advanced: Verify existing Supabase JWT manually
            </summary>
            <form onSubmit={handleSignIn} className="mt-3 space-y-2.5">
              <textarea
                id="admin-token-input"
                rows={2}
                value={tokenInput}
                onChange={(e) => setTokenInput(e.target.value)}
                placeholder="eyJhbGciOi..."
                className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 font-mono text-xs text-slate-900 focus:border-indigo-600 focus:outline-none"
              />
              <button
                type="submit"
                className="w-full rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-100"
              >
                Verify Token
              </button>
            </form>
          </details>

          <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-3 text-xs">
            <Link href="/citizen/intake" className="text-indigo-700 hover:underline">
              Open Citizen Portal
            </Link>
            <span className="text-slate-400">Live RBAC / ABAC</span>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen bg-[#f6f6f9] text-slate-900">
      {/* Dark-Navy Collapsible Sidebar */}
      <aside
        className={`flex shrink-0 flex-col bg-[#1b1a33] text-slate-100 transition-all ${
          sidebarOpen ? "w-60" : "w-16"
        }`}
      >
        <div className="flex h-14 items-center justify-between border-b border-white/10 px-4">
          {sidebarOpen && (
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold tracking-wide text-white">CIPHER</p>
              <p className="truncate text-[10px] uppercase tracking-wider text-indigo-300">
                Admin Queue
              </p>
            </div>
          )}
          <button
            type="button"
            onClick={() => setSidebarOpen((v) => !v)}
            aria-label="Toggle navigation sidebar"
            className="rounded p-1 text-slate-300 hover:bg-white/10 hover:text-white"
          >
            {sidebarOpen ? (
              <PanelLeftClose className="h-4 w-4" />
            ) : (
              <PanelLeftOpen className="h-4 w-4" />
            )}
          </button>
        </div>

        <nav className="flex-1 space-y-1 p-2.5 text-xs">
          <Link
            href="/"
            className="flex items-center gap-2.5 rounded-md px-2.5 py-2 text-slate-300 hover:bg-white/10 hover:text-white"
          >
            <Home className="h-4 w-4 shrink-0" />
            {sidebarOpen && <span>CIPHER Home</span>}
          </Link>
          <div className="flex items-center gap-2.5 rounded-md bg-white/15 px-2.5 py-2 font-medium text-white">
            <Inbox className="h-4 w-4 shrink-0" />
            {sidebarOpen && <span>Authorized Queue</span>}
          </div>
          <button
            type="button"
            onClick={() => setAnalyticsOpen((v) => !v)}
            className="flex w-full items-center gap-2.5 rounded-md px-2.5 py-2 text-left text-slate-300 hover:bg-white/10 hover:text-white"
          >
            <BarChart3 className="h-4 w-4 shrink-0" />
            {sidebarOpen && <span>Department Analytics</span>}
          </button>
        </nav>

        <div className="border-t border-white/10 p-3 text-xs">
          {sidebarOpen && (
            <div className="mb-2.5 min-w-0">
              <p className="truncate font-medium text-white">{principal.display_name}</p>
              <p className="truncate text-[11px] text-indigo-200">{principal.email}</p>
              <p className="mt-1 inline-block rounded bg-white/10 px-1.5 py-0.5 text-[10px] uppercase tracking-wider text-indigo-200">
                {principal.profile_label || principal.role}
              </p>
            </div>
          )}
          <button
            type="button"
            onClick={handleSignOut}
            className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-slate-300 hover:bg-white/10 hover:text-white"
          >
            <LogOut className="h-4 w-4 shrink-0" />
            {sidebarOpen && <span>Sign Out</span>}
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Bar */}
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-6 py-3.5">
          <div>
            <h1 className="text-lg font-semibold text-slate-900">
              {principal.profile_label || "Authorized Administrator"} Queue
            </h1>
            <p className="text-xs text-slate-500">
              Scope:{" "}
              <span className="font-medium text-slate-700">
                {principal.allowed_domains.join(", ")}
              </span>
              {principal.sensitive_clearance ? " · Specialist Clearance" : " · Standard Clearance"}
              {principal.is_read_only ? " · Read-Only Auditor" : ""}
              {kpis
                ? ` · Last refreshed ${new Date(kpis.last_refreshed_at).toLocaleTimeString()}`
                : ""}
            </p>
          </div>

          <div className="flex items-center gap-2">
            <select
              aria-label="Workspace domain filter"
              value={domain}
              onChange={(e) => {
                setDomain(e.target.value);
                setSubcategory("");
                setPage(1);
              }}
              className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-800"
            >
              <option value="">All Authorized Domains</option>
              {(filterOpts?.domains ?? []).map((d) => (
                <option key={d.value} value={d.value}>
                  {d.label} {d.count !== null ? `(${d.count})` : ""}
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={() => setRefreshTick((t) => t + 1)}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 space-y-5 p-6">
          {dataError && (
            <div className="flex items-center justify-between rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
              <span>{dataError}</span>
              <button
                type="button"
                onClick={() => setRefreshTick((t) => t + 1)}
                className="font-semibold underline"
              >
                Retry
              </button>
            </div>
          )}

          {/* Live KPI Strip */}
          <section
            aria-label="Live administrator KPIs"
            className="grid grid-cols-2 overflow-hidden rounded-lg border border-slate-200 bg-white lg:grid-cols-6"
          >
            <button
              type="button"
              onClick={resetAllFilters}
              className={`border-b-2 border-r border-slate-200 px-4 py-3 text-left transition hover:bg-slate-50 ${
                !hasFilters ? "border-b-indigo-600 bg-indigo-50/30" : "border-b-transparent"
              }`}
            >
              <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                Open Grievances
              </span>
              <p className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">
                {kpis ? kpis.open_grievances : "—"}
              </p>
              <span className="text-[10px] text-slate-500">
                {kpis ? `${kpis.total_accessible_grievances} total accessible` : "Loading"}
              </span>
            </button>

            <button
              type="button"
              onClick={() => {
                setEmergencyOnly((v) => !v);
                setPage(1);
              }}
              className={`border-b-2 border-r border-slate-200 px-4 py-3 text-left transition hover:bg-slate-50 ${
                emergencyOnly ? "border-b-red-600 bg-red-50/40" : "border-b-transparent"
              }`}
            >
              <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                Emergency Flagged
              </span>
              <p className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">
                {kpis ? kpis.emergency_flagged : "—"}
              </p>
              <span className="text-[10px] text-slate-500">
                {kpis ? kpis.emergency_assessment_status.replace("_", " ") : "Loading"}
              </span>
            </button>

            <button
              type="button"
              onClick={() => {
                setUnassignedOnly((v) => !v);
                setPage(1);
              }}
              className={`border-b-2 border-r border-slate-200 px-4 py-3 text-left transition hover:bg-slate-50 ${
                unassignedOnly ? "border-b-amber-500 bg-amber-50/40" : "border-b-transparent"
              }`}
            >
              <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                Unassigned
              </span>
              <p className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">
                {kpis ? kpis.unassigned_grievances : "—"}
              </p>
              <span className="text-[10px] text-slate-500">No officer/dept set</span>
            </button>

            <button
              type="button"
              onClick={() => {
                setSlaStatus((v) => (v === "AT_RISK_OR_BREACHED" ? "" : "AT_RISK_OR_BREACHED"));
                setPage(1);
              }}
              className={`border-b-2 border-r border-slate-200 px-4 py-3 text-left transition hover:bg-slate-50 ${
                slaStatus === "AT_RISK_OR_BREACHED"
                  ? "border-b-orange-500 bg-orange-50/40"
                  : "border-b-transparent"
              }`}
            >
              <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                SLA Risk / Breached
              </span>
              <p className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">
                {kpis
                  ? kpis.sla_provenance_status === "UNCONFIGURED"
                    ? "N/A"
                    : `${kpis.sla_at_risk} / ${kpis.sla_breached}`
                  : "—"}
              </p>
              <span className="text-[10px] text-slate-500">
                {kpis ? `${kpis.sla_unconfigured_count} unconfigured` : "Loading"}
              </span>
            </button>

            <button
              type="button"
              onClick={() => {
                setHumanReviewOnly((v) => !v);
                setPage(1);
              }}
              className={`border-b-2 border-r border-slate-200 px-4 py-3 text-left transition hover:bg-slate-50 ${
                humanReviewOnly ? "border-b-amber-600 bg-amber-50/40" : "border-b-transparent"
              }`}
            >
              <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                Human Review Req.
              </span>
              <p className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">
                {kpis ? kpis.human_review_required_count : "—"}
              </p>
              <span className="text-[10px] text-slate-500">
                {kpis ? `${kpis.policy_decisions_count} policy decisions` : "Loading"}
              </span>
            </button>

            <div className="px-4 py-3 text-left">
              <div className="flex items-center justify-between gap-1">
                <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                  Resolved ({periodDays}d)
                </span>
                <select
                  aria-label="Resolution period days"
                  value={periodDays}
                  onChange={(e) => setPeriodDays(Number(e.target.value))}
                  className="rounded border border-slate-200 px-1 text-[10px] text-slate-600"
                >
                  <option value={7}>7d</option>
                  <option value={30}>30d</option>
                  <option value={90}>90d</option>
                </select>
              </div>
              <p className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">
                {kpis ? kpis.resolved_in_period : "—"}
              </p>
              <span className="text-[10px] text-slate-500">
                {kpis ? `${kpis.unique_root_incidents} root incident(s)` : "Loading"}
              </span>
            </div>
          </section>

          {/* Toolbar & Filters */}
          <section className="rounded-lg border border-slate-200 bg-white">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-4 py-3">
              <div className="relative min-w-[240px] flex-1 max-w-md">
                <Search className="pointer-events-none absolute left-2.5 top-2 h-4 w-4 text-slate-400" />
                <input
                  type="text"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Search grievance ID, category, channel, location..."
                  className="w-full rounded-md border border-slate-300 py-1.5 pl-8 pr-3 text-xs text-slate-900 focus:border-indigo-600 focus:outline-none"
                />
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => setFiltersOpen((v) => !v)}
                  className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  <SlidersHorizontal className="h-3.5 w-3.5" />
                  Filters
                </button>

                <select
                  aria-label="Sort queue column"
                  value={sortBy}
                  onChange={(e) =>
                    setSortBy(
                      e.target.value as "created_at" | "grievance_id" | "status" | "domain_id"
                    )
                  }
                  className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-700"
                >
                  <option value="created_at">Sort: Submitted Date</option>
                  <option value="grievance_id">Sort: Grievance ID</option>
                  <option value="status">Sort: Status</option>
                  <option value="domain_id">Sort: Domain</option>
                </select>

                <button
                  type="button"
                  onClick={() => setSortDir((d) => (d === "desc" ? "asc" : "desc"))}
                  className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  {sortDir === "desc" ? "Desc" : "Asc"}
                </button>

                {hasFilters && (
                  <button
                    type="button"
                    onClick={resetAllFilters}
                    className="inline-flex items-center gap-1 rounded-md px-2.5 py-1.5 text-xs font-medium text-indigo-700 hover:bg-indigo-50"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Reset
                  </button>
                )}
              </div>
            </div>

            {filtersOpen && (
              <div className="grid gap-3 border-b border-slate-200 bg-slate-50 px-4 py-3 sm:grid-cols-2 lg:grid-cols-5">
                <select
                  aria-label="Subcategory filter"
                  value={subcategory}
                  onChange={(e) => {
                    setSubcategory(e.target.value);
                    setPage(1);
                  }}
                  className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-800"
                >
                  <option value="">All Subcategories</option>
                  {availableSubcategories.map((s) => (
                    <option key={s.value} value={s.value}>
                      {s.value} — {s.label}
                    </option>
                  ))}
                </select>

                <select
                  aria-label="Status filter"
                  value={statusFilter}
                  onChange={(e) => {
                    setStatusFilter(e.target.value);
                    setPage(1);
                  }}
                  className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-800"
                >
                  <option value="">All Statuses</option>
                  {(filterOpts?.statuses ?? []).map((s) => (
                    <option key={s.value} value={s.value}>
                      {s.label} {s.count !== null ? `(${s.count})` : ""}
                    </option>
                  ))}
                </select>

                <select
                  aria-label="Channel filter"
                  value={channel}
                  onChange={(e) => {
                    setChannel(e.target.value);
                    setPage(1);
                  }}
                  className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-800"
                >
                  <option value="">All Channels</option>
                  {(filterOpts?.channels ?? []).map((c) => (
                    <option key={c.value} value={c.value}>
                      {c.label} {c.count !== null ? `(${c.count})` : ""}
                    </option>
                  ))}
                </select>

                <select
                  aria-label="SLA state filter"
                  value={slaStatus}
                  onChange={(e) => {
                    setSlaStatus(e.target.value);
                    setPage(1);
                  }}
                  className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-800"
                >
                  <option value="">All SLA States</option>
                  {(filterOpts?.sla_states ?? []).map((s) => (
                    <option key={s.value} value={s.value}>
                      {s.label}
                    </option>
                  ))}
                </select>

                <label className="flex items-center gap-2 rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-700">
                  <input
                    type="checkbox"
                    checked={groupedOnly}
                    onChange={(e) => {
                      setGroupedOnly(e.target.checked);
                      setPage(1);
                    }}
                  />
                  Grouped / Duplicate Only
                </label>
              </div>
            )}

            {/* Queue Table */}
            <div className="overflow-x-auto">
              <table className="w-full min-w-[920px] border-collapse text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <tr>
                    <th className="px-4 py-2.5">Grievance Ref</th>
                    <th className="px-4 py-2.5">Domain / Category</th>
                    <th className="px-4 py-2.5">Summary & Flags</th>
                    <th className="px-4 py-2.5">Status</th>
                    <th className="px-4 py-2.5">Channel</th>
                    <th className="px-4 py-2.5">SLA / Policy</th>
                    <th className="px-4 py-2.5 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {loading && !queue ? (
                    <tr>
                      <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                        Loading authorized grievances from live database...
                      </td>
                    </tr>
                  ) : !queue || queue.items.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="px-4 py-10 text-center text-slate-500">
                        No authorized grievances match the current filters.
                      </td>
                    </tr>
                  ) : (
                    queue.items.map((item: AdminQueueItem) => (
                      <tr
                        key={item.grievance_id}
                        className={`transition hover:bg-slate-50 ${
                          item.is_emergency ? "bg-red-50/40" : ""
                        }`}
                      >
                        <td className="px-4 py-3 align-top">
                          <div className="font-mono text-[11px] font-semibold text-slate-900">
                            {item.grievance_id}
                          </div>
                          <div className="mt-0.5 text-[10px] text-slate-500">
                            {new Date(item.created_at).toLocaleString()}
                          </div>
                          {item.duplicate_link && (
                            <span className="mt-1 inline-flex items-center gap-1 rounded border border-violet-200 bg-violet-50 px-1.5 py-0.5 text-[10px] font-medium text-violet-800">
                              <GitBranch className="h-2.5 w-2.5" />
                              {item.duplicate_link.relationship_type}
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-3 align-top">
                          <span className="inline-block rounded border border-slate-200 bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-800">
                            {item.primary_domain || "UNCLASSIFIED"}
                          </span>
                          <div className="mt-1 font-medium text-slate-800">{item.category}</div>
                          {item.subcategory_code && (
                            <div className="font-mono text-[10px] text-slate-500">
                              {item.subcategory_code}
                            </div>
                          )}
                        </td>
                        <td className="max-w-xs px-4 py-3 align-top">
                          <p className="line-clamp-2 text-slate-700">
                            {item.summary_status === "AVAILABLE" && item.summary
                              ? item.summary
                              : "Summary unavailable"}
                          </p>
                          <div className="mt-1 flex flex-wrap gap-1">
                            {item.is_emergency && (
                              <span className="inline-flex items-center gap-0.5 rounded bg-red-100 px-1.5 py-0.5 text-[10px] font-semibold text-red-700">
                                <AlertTriangle className="h-2.5 w-2.5" />
                                Emergency
                              </span>
                            )}
                            {item.sensitivity_flag && (
                              <span className="inline-flex items-center gap-0.5 rounded bg-rose-100 px-1.5 py-0.5 text-[10px] font-semibold text-rose-700">
                                <Lock className="h-2.5 w-2.5" />
                                Sensitive
                              </span>
                            )}
                            {item.human_review_required && (
                              <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                                Review Required
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="px-4 py-3 align-top">
                          <span className="rounded border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-800">
                            {item.status_label}
                          </span>
                        </td>
                        <td className="px-4 py-3 align-top text-slate-700">
                          {item.originating_channel}
                          <div className="text-[10px] text-slate-500">{item.language}</div>
                        </td>
                        <td className="px-4 py-3 align-top">
                          <div className="text-[11px] font-medium text-slate-700">
                            {item.sla_status === "UNCONFIGURED"
                              ? "SLA Not Configured"
                              : item.sla_status}
                          </div>
                          <div className="mt-0.5 text-[10px] text-slate-500">
                            Policy: {item.policy_summary?.decision ?? "Not assessed"}
                          </div>
                        </td>
                        <td className="px-4 py-3 text-right align-top">
                          <button
                            type="button"
                            onClick={() => setSelectedGrievanceId(item.grievance_id)}
                            className="rounded-md bg-[#1b1a33] px-2.5 py-1.5 text-[11px] font-semibold text-white transition hover:bg-indigo-900"
                          >
                            Quick Triage
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            {/* Pagination Footer */}
            {queue && (
              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 px-4 py-2.5 text-xs text-slate-600">
                <span>
                  Showing {queue.items.length > 0 ? (queue.page - 1) * queue.page_size + 1 : 0} –{" "}
                  {(queue.page - 1) * queue.page_size + queue.items.length} of {queue.total}
                </span>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    disabled={queue.page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className="inline-flex items-center rounded border border-slate-300 bg-white px-2 py-1 hover:bg-slate-50 disabled:opacity-40"
                  >
                    <ChevronLeft className="h-3.5 w-3.5" />
                    Prev
                  </button>
                  <span className="px-2 tabular-nums">
                    Page {queue.page} / {queue.total_pages}
                  </span>
                  <button
                    type="button"
                    disabled={queue.page >= queue.total_pages}
                    onClick={() => setPage((p) => Math.min(queue.total_pages, p + 1))}
                    className="inline-flex items-center rounded border border-slate-300 bg-white px-2 py-1 hover:bg-slate-50 disabled:opacity-40"
                  >
                    Next
                    <ChevronRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            )}
          </section>

          {/* Predictive Intelligence (Phase 6) */}
          <AdminPredictivePanel token={token} domain={domain} refreshKey={refreshTick} />

          {/* Action Orchestrator & Ops Governance (Phases 7-10) */}
          <AdminActionsPanel token={token} refreshKey={refreshTick} />

          {/* Department Analytics */}
          {analyticsOpen && (
            <section className="space-y-2.5">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-900">Department Analytics</h2>
                <span className="text-[11px] text-slate-500">
                  Live database aggregations · Zero demo figures
                </span>
              </div>
              <AdminDepartmentAnalytics
                analytics={analytics}
                loading={loading}
                activeDomain={domain}
                activeStatus={statusFilter}
                activeChannel={channel}
                onToggleDomain={(k) => {
                  setDomain((prev) => (prev === k ? "" : k));
                  setPage(1);
                }}
                onToggleStatus={(k) => {
                  setStatusFilter((prev) => (prev === k ? "" : k));
                  setPage(1);
                }}
                onToggleChannel={(k) => {
                  setChannel((prev) => (prev === k ? "" : k));
                  setPage(1);
                }}
              />
            </section>
          )}
        </main>
      </div>

      {/* Quick Triage Slide-Over Drawer */}
      <AdminQuickTriageDrawer
        grievanceId={selectedGrievanceId}
        token={token}
        principal={principal}
        onClose={() => setSelectedGrievanceId(null)}
        onActionSuccess={() => setRefreshTick((t) => t + 1)}
      />
    </div>
  );
}
