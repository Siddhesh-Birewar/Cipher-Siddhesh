"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  FileText,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { getAdminBackendBase } from "@/lib/adminApi";

const CITIZEN_TOKEN_KEY = "cipher_citizen_session_token";

interface CitizenGrievanceRow {
  grievance_id: string;
  conversation_id: string;
  status: string;
  category: string;
  location: string;
  description?: string;
  created_at: string;
}

interface CitizenUpdateRow {
  outbox_id: string;
  grievance_id: string;
  channel: string;
  status: string;
  created_at: string;
  payload?: Record<string, unknown>;
}

export default function CitizenDashboardPage() {
  const [token, setToken] = useState("");
  const [tokenDraft, setTokenDraft] = useState("");
  const [grievances, setGrievances] = useState<CitizenGrievanceRow[]>([]);
  const [updates, setUpdates] = useState<CitizenUpdateRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeDisputeGid, setActiveDisputeGid] = useState<string | null>(null);
  const [reviewDecision, setReviewDecision] = useState<"CONFIRM" | "DISPUTE">("DISPUTE");
  const [reviewReason, setReviewReason] = useState("");
  const [reviewMsg, setReviewMsg] = useState<string | null>(null);
  const [reviewErr, setReviewErr] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const backendBase = getAdminBackendBase();

  useEffect(() => {
    const saved =
      typeof window !== "undefined"
        ? window.sessionStorage.getItem(CITIZEN_TOKEN_KEY)
        : null;
    if (saved) setToken(saved);
  }, []);

  const loadData = useCallback(async (activeToken: string) => {
    if (!activeToken) return;
    setLoading(true);
    setError(null);
    try {
      const [gRes, uRes] = await Promise.all([
        fetch(`${backendBase}/api/v1/intake/grievances`, {
          headers: { Authorization: `Bearer ${activeToken}` },
          cache: "no-store",
        }),
        fetch(`${backendBase}/api/v1/intake/updates`, {
          headers: { Authorization: `Bearer ${activeToken}` },
          cache: "no-store",
        }),
      ]);
      if (!gRes.ok) {
        throw new Error(`Unable to load grievances (HTTP ${gRes.status}).`);
      }
      const gJson = (await gRes.json()) as { grievances?: CitizenGrievanceRow[] };
      setGrievances(gJson.grievances ?? []);
      if (uRes.ok) {
        const uJson = (await uRes.json()) as { updates?: CitizenUpdateRow[] };
        setUpdates(uJson.updates ?? []);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load citizen records.");
    } finally {
      setLoading(false);
    }
  }, [backendBase]);

  useEffect(() => {
    if (token) void loadData(token);
  }, [token, loadData]);

  async function handleSubmitReview(e: React.FormEvent) {
    e.preventDefault();
    if (!activeDisputeGid || !token) return;
    if (reviewReason.trim().length < 3) {
      setReviewErr("Please enter a brief reason (at least 3 characters).");
      return;
    }
    setSubmitting(true);
    setReviewErr(null);
    setReviewMsg(null);
    try {
      const res = await fetch(`${backendBase}/api/v1/actions/citizen/resolution-review`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          grievance_id: activeDisputeGid,
          decision: reviewDecision,
          reason: reviewReason.trim(),
          idempotency_key: `${activeDisputeGid}-${reviewDecision}-${Date.now()}`,
        }),
      });
      const data = (await res.json().catch(() => ({}))) as { detail?: string; status?: string };
      if (!res.ok) {
        throw new Error(data.detail || `Request failed (HTTP ${res.status})`);
      }
      setReviewMsg(
        reviewDecision === "DISPUTE"
          ? `Dispute recorded for ${activeDisputeGid}. Status updated to '${data.status ?? "disputed"}'.`
          : `Resolution confirmation recorded for ${activeDisputeGid}.`
      );
      setReviewReason("");
      await loadData(token);
    } catch (err) {
      setReviewErr(err instanceof Error ? err.message : "Unable to submit review.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#f6f6f9] text-[#141414]">
      <header className="border-b border-slate-200 bg-white px-6 py-4">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Link
              href="/"
              className="rounded-md p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
              aria-label="Back to CIPHER home"
            >
              <ArrowLeft className="h-4 w-4" />
            </Link>
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#1b1a33] text-white">
              <ShieldCheck className="h-4 w-4" />
            </div>
            <div>
              <h1 className="text-sm font-semibold text-slate-900">
                My Grievances & Resolution Feedback
              </h1>
              <p className="text-[11px] text-slate-500">
                Citizen-safe tracking · Authenticated ownership required
              </p>
            </div>
          </div>
          <Link
            href="/citizen/intake"
            className="rounded-md bg-[#1b1a33] px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-900"
          >
            New Grievance
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-5xl space-y-6 px-6 py-8">
        {!token ? (
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-sm font-semibold text-slate-900">
              Sign In to View Your Grievances
            </h2>
            <p className="mt-1 text-xs text-slate-600">
              Paste your authenticated citizen session token or start from{" "}
              <Link href="/citizen/intake" className="font-medium text-indigo-700 underline">
                Citizen Intake
              </Link>{" "}
              to authenticate your account.
            </p>
            <form
              className="mt-4 flex flex-col gap-2 sm:flex-row"
              onSubmit={(e) => {
                e.preventDefault();
                const cleaned = tokenDraft.trim();
                if (!cleaned) return;
                window.sessionStorage.setItem(CITIZEN_TOKEN_KEY, cleaned);
                setToken(cleaned);
                setTokenDraft("");
              }}
            >
              <input
                type="password"
                value={tokenDraft}
                onChange={(e) => setTokenDraft(e.target.value)}
                placeholder="Citizen session token..."
                className="flex-1 rounded-md border border-slate-300 px-3 py-2 text-xs"
              />
              <button
                type="submit"
                className="rounded-md bg-[#1b1a33] px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-900"
              >
                Load My Cases
              </button>
            </form>
          </div>
        ) : (
          <>
            <div className="flex items-center justify-between">
              <p className="text-xs text-slate-600">
                Showing only grievances owned by your verified citizen account.
              </p>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => void loadData(token)}
                  className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
                  Refresh
                </button>
                <button
                  type="button"
                  onClick={() => {
                    window.sessionStorage.removeItem(CITIZEN_TOKEN_KEY);
                    setToken("");
                    setGrievances([]);
                    setUpdates([]);
                  }}
                  className="rounded-md px-2.5 py-1.5 text-xs font-medium text-slate-500 hover:text-slate-900"
                >
                  Sign Out
                </button>
              </div>
            </div>

            {error && (
              <div className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
                <AlertCircle className="h-4 w-4 shrink-0" />
                {error}
              </div>
            )}

            <section className="rounded-xl border border-slate-200 bg-white">
              <div className="border-b border-slate-100 px-5 py-3.5">
                <h2 className="text-sm font-semibold text-slate-900">
                  Submitted Grievances ({grievances.length})
                </h2>
              </div>
              {grievances.length === 0 ? (
                <div className="px-5 py-10 text-center text-xs text-slate-500">
                  No submitted grievances found for this citizen account yet.
                </div>
              ) : (
                <ul className="divide-y divide-slate-100">
                  {grievances.map((g) => (
                    <li key={g.grievance_id} className="space-y-3 px-5 py-4">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <div className="flex items-center gap-2">
                            <FileText className="h-4 w-4 text-indigo-700" />
                            <span className="font-mono text-xs font-semibold text-slate-900">
                              {g.grievance_id}
                            </span>
                            <span className="rounded border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[10px] font-semibold uppercase text-indigo-800">
                              {g.status}
                            </span>
                          </div>
                          <p className="mt-1 text-xs font-medium text-slate-700">
                            {g.category} · {g.location}
                          </p>
                          <p className="mt-0.5 text-[11px] text-slate-500">
                            Submitted {new Date(g.created_at).toLocaleString()}
                          </p>
                        </div>
                        <button
                          type="button"
                          onClick={() => {
                            setActiveDisputeGid(
                              activeDisputeGid === g.grievance_id ? null : g.grievance_id
                            );
                            setReviewMsg(null);
                            setReviewErr(null);
                          }}
                          className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-50"
                        >
                          Confirm / Dispute
                        </button>
                      </div>

                      {activeDisputeGid === g.grievance_id && (
                        <form
                          onSubmit={handleSubmitReview}
                          className="space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-4"
                        >
                          <div className="flex gap-2">
                            <button
                              type="button"
                              onClick={() => setReviewDecision("CONFIRM")}
                              className={`rounded-md border px-3 py-1.5 text-xs font-medium ${
                                reviewDecision === "CONFIRM"
                                  ? "border-emerald-600 bg-emerald-600 text-white"
                                  : "border-slate-300 bg-white text-slate-700"
                              }`}
                            >
                              Confirm Resolution
                            </button>
                            <button
                              type="button"
                              onClick={() => setReviewDecision("DISPUTE")}
                              className={`rounded-md border px-3 py-1.5 text-xs font-medium ${
                                reviewDecision === "DISPUTE"
                                  ? "border-amber-600 bg-amber-600 text-white"
                                  : "border-slate-300 bg-white text-slate-700"
                              }`}
                            >
                              Dispute & Reopen
                            </button>
                          </div>
                          <textarea
                            rows={2}
                            value={reviewReason}
                            onChange={(e) => setReviewReason(e.target.value)}
                            placeholder="Explain your confirmation or reason for disputing..."
                            className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-xs"
                          />
                          {reviewErr && (
                            <p className="text-xs text-rose-700">{reviewErr}</p>
                          )}
                          {reviewMsg && (
                            <p className="flex items-center gap-1.5 text-xs text-emerald-700">
                              <CheckCircle2 className="h-3.5 w-3.5" />
                              {reviewMsg}
                            </p>
                          )}
                          <button
                            type="submit"
                            disabled={submitting}
                            className="rounded-md bg-[#1b1a33] px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-900 disabled:opacity-60"
                          >
                            {submitting ? "Submitting..." : "Submit Feedback"}
                          </button>
                        </form>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-5">
              <h2 className="text-sm font-semibold text-slate-900">
                Status Updates ({updates.length})
              </h2>
              {updates.length === 0 ? (
                <p className="mt-2 text-xs text-slate-500">No citizen updates recorded yet.</p>
              ) : (
                <ul className="mt-3 space-y-2 text-xs">
                  {updates.map((u) => (
                    <li
                      key={u.outbox_id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-slate-50 px-3 py-2"
                    >
                      <span className="font-mono text-[11px] text-slate-800">
                        {u.grievance_id}
                      </span>
                      <span className="text-[11px] text-slate-600">
                        {u.channel} · {u.status}
                      </span>
                      <span className="text-[10px] text-slate-500">
                        {new Date(u.created_at).toLocaleString()}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </>
        )}
      </main>
    </div>
  );
}
