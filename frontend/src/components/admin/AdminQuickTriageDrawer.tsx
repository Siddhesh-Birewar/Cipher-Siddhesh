"use client";

import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  FileText,
  GitBranch,
  History,
  Lock,
  ShieldCheck,
  X,
} from "lucide-react";
import {
  AdminApiError,
  executeAdminTriageAction,
  fetchAdminCaseDetail,
} from "@/lib/adminApi";
import type { AdminCaseDetail, AdminPrincipal } from "@/lib/adminTypes";

interface AdminQuickTriageDrawerProps {
  grievanceId: string | null;
  token: string;
  principal: AdminPrincipal;
  onClose: () => void;
  onActionSuccess: () => void;
}

const TRANSITION_OPTIONS = [
  { value: "registered", label: "Registered" },
  { value: "pending", label: "Pending Triage" },
  { value: "triaged", label: "Triaged" },
  { value: "in_review", label: "In Review" },
  { value: "under_investigation", label: "Under Investigation" },
  { value: "clarification_required", label: "Clarification Required" },
  { value: "escalated", label: "Escalated" },
  { value: "resolved", label: "Resolved" },
  { value: "disputed", label: "Disputed" },
  { value: "reopened", label: "Reopened" },
  { value: "closed", label: "Closed" },
];

export function AdminQuickTriageDrawer({
  grievanceId,
  token,
  principal,
  onClose,
  onActionSuccess,
}: AdminQuickTriageDrawerProps) {
  const [detail, setDetail] = useState<AdminCaseDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [errorStatus, setErrorStatus] = useState<number | null>(null);

  const [actionType, setActionType] = useState<
    "acknowledge_review" | "update_status" | "record_note"
  >("record_note");
  const [newStatus, setNewStatus] = useState("in_review");
  const [reason, setReason] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    if (!grievanceId) return;
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    setErrorStatus(null);
    setActionMessage(null);
    setActionError(null);
    setReason("");

    fetchAdminCaseDetail(token, grievanceId, controller.signal)
      .then((res) => {
        setDetail(res);
        setNewStatus(res.grievance.status);
        setActionType(
          res.grievance.human_review_required
            ? "acknowledge_review"
            : "record_note"
        );
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        if (err instanceof AdminApiError) {
          setError(err.message);
          setErrorStatus(err.status);
        } else {
          setError("Unable to load grievance details from backend.");
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [grievanceId, token]);

  useEffect(() => {
    if (!grievanceId) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [grievanceId, onClose]);

  if (!grievanceId) return null;

  async function handleSubmitAction(e: React.FormEvent) {
    e.preventDefault();
    if (!grievanceId) return;
    if (reason.trim().length < 3) {
      setActionError("Please enter a concise triage reason (at least 3 characters).");
      return;
    }
    setSubmitting(true);
    setActionError(null);
    setActionMessage(null);
    try {
      const res = await executeAdminTriageAction(token, grievanceId, {
        action: actionType,
        new_status: actionType === "update_status" ? newStatus : undefined,
        reason: reason.trim(),
      });
      setActionMessage(`${res.message} (Recorded by ${res.actor_ref})`);
      setReason("");
      // Refetch detail and notify parent queue/KPIs
      const updated = await fetchAdminCaseDetail(token, grievanceId);
      setDetail(updated);
      onActionSuccess();
    } catch (err) {
      if (err instanceof AdminApiError) {
        setActionError(err.message);
      } else {
        setActionError("Failed to execute triage action.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-[1px]"
      role="dialog"
      aria-modal="true"
      aria-label={`Quick Triage — ${grievanceId}`}
    >
      <div className="flex h-full w-full max-w-xl flex-col border-l border-slate-200 bg-white shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-5 py-3.5">
          <div className="min-w-0">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Quick Triage Drawer
            </p>
            <h2 className="truncate font-mono text-sm font-semibold text-slate-900">
              {grievanceId}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close quick triage drawer"
            className="rounded-md p-1.5 text-slate-500 hover:bg-slate-200 hover:text-slate-900"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto px-5 py-4">
          {loading ? (
            <div className="space-y-3">
              {[1, 2, 3, 4].map((n) => (
                <div key={n} className="h-16 animate-pulse rounded-lg bg-slate-100" />
              ))}
            </div>
          ) : error ? (
            <div className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
              <p className="font-semibold">
                {errorStatus === 404
                  ? "Case Not Found or Restricted"
                  : "Unable to Load Case Detail"}
              </p>
              <p className="mt-1 text-xs">{error}</p>
            </div>
          ) : detail ? (
            <div className="space-y-5">
              {/* Status Badges */}
              <div className="flex flex-wrap items-center gap-1.5">
                {detail.grievance.is_emergency && (
                  <span className="inline-flex items-center gap-1 rounded border border-red-300 bg-red-50 px-2 py-0.5 text-[11px] font-semibold text-red-700">
                    <AlertTriangle className="h-3 w-3" />
                    Emergency ({detail.grievance.emergency_source || "Flagged"})
                  </span>
                )}
                {detail.grievance.sensitivity_flag && (
                  <span className="inline-flex items-center gap-1 rounded border border-rose-300 bg-rose-50 px-2 py-0.5 text-[11px] font-semibold text-rose-700">
                    <Lock className="h-3 w-3" />
                    Sensitive
                  </span>
                )}
                {detail.grievance.human_review_required && (
                  <span className="rounded border border-amber-300 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
                    Human Review Required
                  </span>
                )}
                <span className="rounded border border-slate-200 bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-800">
                  {detail.grievance.primary_domain || "UNCLASSIFIED"}
                </span>
                <span className="rounded border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-800">
                  {detail.grievance.status_label}
                </span>
                <span className="rounded border border-slate-200 bg-white px-2 py-0.5 text-[11px] text-slate-600">
                  SLA:{" "}
                  {detail.grievance.sla_status === "UNCONFIGURED"
                    ? "Not Configured"
                    : detail.grievance.sla_status}
                </span>
              </div>

              {/* Complaint Summary & Narrative */}
              <section className="rounded-lg border border-slate-200 p-3.5">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Grievance Information
                </h3>
                <p className="mt-1 text-sm font-medium text-slate-900">
                  {detail.grievance.category}
                  {detail.grievance.subcategory_code
                    ? ` · ${detail.grievance.subcategory_code}`
                    : ""}
                </p>
                <p className="mt-2 text-xs text-slate-700">
                  {detail.grievance.summary_status === "AVAILABLE" && detail.grievance.summary
                    ? detail.grievance.summary
                    : "AI summary unavailable (not yet assessed)."}
                </p>
                {detail.description ? (
                  <p className="mt-2 rounded bg-slate-50 p-2.5 text-xs leading-relaxed text-slate-700">
                    {detail.description}
                  </p>
                ) : (
                  <p className="mt-2 text-xs italic text-slate-500">
                    Complaint narrative withheld under identity-hiding / restricted clearance policy.
                  </p>
                )}
                <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs">
                  <div>
                    <dt className="text-slate-500">Channel</dt>
                    <dd className="font-medium text-slate-800">
                      {detail.grievance.originating_channel}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Language</dt>
                    <dd className="font-medium text-slate-800">
                      {detail.grievance.language}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Assigned Department</dt>
                    <dd className="font-medium text-slate-800">
                      {detail.grievance.assigned_department || "Unassigned"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Assigned Officer</dt>
                    <dd className="font-medium text-slate-800">
                      {detail.grievance.assigned_officer || "Unassigned"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Complainant</dt>
                    <dd className="font-medium text-slate-800">
                      {detail.citizen_name || detail.citizen_email_masked || "Protected / Unavailable"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Case Memory Corpus</dt>
                    <dd className="font-medium text-slate-800">{detail.case_memory_status}</dd>
                  </div>
                </dl>
              </section>

              {/* Policy Gate Decision */}
              <section className="rounded-lg border border-slate-200 p-3.5">
                <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  Policy Enforcement ({detail.policy_history.length})
                </h3>
                {detail.policy_history.length === 0 ? (
                  <p className="mt-2 text-xs text-slate-500">Not assessed.</p>
                ) : (
                  <div className="mt-2 space-y-2">
                    {detail.policy_history.slice(0, 3).map((p) => (
                      <div
                        key={p.decision_id}
                        className="rounded border border-slate-100 bg-slate-50 p-2.5 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-slate-900">{p.decision}</span>
                          <span className="text-[10px] text-slate-500">
                            {new Date(p.created_at).toLocaleString()}
                          </span>
                        </div>
                        {p.decision_rationale && (
                          <p className="mt-1 text-slate-600">{p.decision_rationale}</p>
                        )}
                        {p.reason_codes.length > 0 && (
                          <div className="mt-1.5 flex flex-wrap gap-1">
                            {p.reason_codes.map((rc) => (
                              <span
                                key={rc}
                                className="rounded bg-white px-1.5 py-0.5 font-mono text-[10px] text-slate-700 ring-1 ring-slate-200"
                              >
                                {rc}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </section>

              {/* Duplicate / Incident Grouping */}
              <section className="rounded-lg border border-slate-200 p-3.5">
                <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <GitBranch className="h-3.5 w-3.5" />
                  Duplicate & Incident Grouping ({detail.match_events.length})
                </h3>
                {detail.grievance.duplicate_link ? (
                  <div className="mt-2 rounded border border-violet-200 bg-violet-50 p-2.5 text-xs text-violet-900">
                    <p className="font-semibold">
                      {detail.grievance.duplicate_link.relationship_type}
                    </p>
                    <p className="mt-0.5 font-mono text-[11px]">
                      Root Incident: {detail.grievance.duplicate_link.root_incident_id}
                    </p>
                    {detail.grievance.duplicate_link.similarity_score !== null && (
                      <p className="mt-0.5 text-[11px]">
                        Similarity: {(detail.grievance.duplicate_link.similarity_score * 100).toFixed(1)}%
                      </p>
                    )}
                  </div>
                ) : (
                  <p className="mt-2 text-xs text-slate-500">No active incident grouping recorded.</p>
                )}
              </section>

              {/* Evidence */}
              <section className="rounded-lg border border-slate-200 p-3.5">
                <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <FileText className="h-3.5 w-3.5" />
                  Evidence Metadata ({detail.evidence.length})
                </h3>
                {detail.evidence.length === 0 ? (
                  <p className="mt-2 text-xs text-slate-500">No attached evidence records.</p>
                ) : (
                  <ul className="mt-2 space-y-1.5 text-xs">
                    {detail.evidence.map((ev) => (
                      <li
                        key={ev.evidence_id}
                        className="flex items-center justify-between rounded bg-slate-50 px-2.5 py-1.5"
                      >
                        <span className="truncate font-medium text-slate-800">
                          {ev.original_filename}
                        </span>
                        <span className="shrink-0 text-[10px] uppercase text-slate-500">
                          {ev.malware_scan_status} · {Math.round(ev.file_size / 1024)} KB
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </section>

              {/* Authorized Triage Actions */}
              <section className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-700">
                  Authorized Triage Action
                </h3>
                {principal.is_read_only || !principal.can_mutate ? (
                  <p className="mt-2 text-xs text-slate-600">
                    Read-only role ({principal.role}). Triage mutations are disabled.
                  </p>
                ) : (
                  <form onSubmit={handleSubmitAction} className="mt-2.5 space-y-3">
                    <div className="flex flex-wrap gap-2">
                      {(
                        [
                          { id: "acknowledge_review", label: "Acknowledge Review" },
                          { id: "update_status", label: "Update Status" },
                          { id: "record_note", label: "Record Note" },
                        ] as const
                      ).map((opt) => (
                        <button
                          key={opt.id}
                          type="button"
                          onClick={() => setActionType(opt.id)}
                          className={`rounded-md border px-2.5 py-1.5 text-xs font-medium transition ${
                            actionType === opt.id
                              ? "border-indigo-600 bg-indigo-600 text-white"
                              : "border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
                          }`}
                        >
                          {opt.label}
                        </button>
                      ))}
                    </div>

                    {actionType === "update_status" && (
                      <div>
                        <label className="block text-[11px] font-medium text-slate-600">
                          Target Status
                        </label>
                        <select
                          value={newStatus}
                          onChange={(e) => setNewStatus(e.target.value)}
                          className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900"
                        >
                          {TRANSITION_OPTIONS.map((o) => (
                            <option key={o.value} value={o.value}>
                              {o.label}
                            </option>
                          ))}
                        </select>
                      </div>
                    )}

                    <div>
                      <label className="block text-[11px] font-medium text-slate-600">
                        Audit Reason / Note
                      </label>
                      <textarea
                        rows={2}
                        value={reason}
                        onChange={(e) => setReason(e.target.value)}
                        placeholder="Describe your triage decision or note..."
                        className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900"
                      />
                    </div>

                    {actionError && (
                      <p className="rounded bg-rose-50 px-2.5 py-1.5 text-xs text-rose-700">
                        {actionError}
                      </p>
                    )}
                    {actionMessage && (
                      <p className="flex items-center gap-1.5 rounded bg-emerald-50 px-2.5 py-1.5 text-xs text-emerald-800">
                        <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                        {actionMessage}
                      </p>
                    )}

                    <button
                      type="submit"
                      disabled={submitting}
                      className="inline-flex items-center justify-center rounded-md bg-[#1b1a33] px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-indigo-900 disabled:opacity-60"
                    >
                      {submitting ? "Persisting..." : "Submit Action (Audited)"}
                    </button>
                  </form>
                )}
              </section>

              {/* Recent Audit History */}
              <section className="rounded-lg border border-slate-200 p-3.5">
                <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <History className="h-3.5 w-3.5" />
                  Recent Audit Events ({detail.recent_audit.length})
                </h3>
                {detail.recent_audit.length === 0 ? (
                  <p className="mt-2 text-xs text-slate-500">No audit events recorded yet.</p>
                ) : (
                  <ul className="mt-2 space-y-1.5 text-xs">
                    {detail.recent_audit.slice(0, 6).map((a) => (
                      <li key={a.id} className="rounded bg-slate-50 px-2.5 py-1.5">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono text-[11px] font-medium text-slate-800">
                            {a.event_type}
                          </span>
                          <span className="text-[10px] text-slate-500">
                            {new Date(a.created_at).toLocaleString()}
                          </span>
                        </div>
                        {a.actor_ref && (
                          <p className="text-[10px] text-slate-500">Actor: {a.actor_ref}</p>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}
