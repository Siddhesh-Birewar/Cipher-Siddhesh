"use client";

import React, { useState } from "react";
import { AlertTriangle, ArrowLeft, CheckCircle2, FileCheck2, ShieldCheck } from "lucide-react";
import type { PortalDraftSession, RegistrationResponse } from "@/lib/types";

interface ReviewModalProps {
  session: PortalDraftSession;
  onBackToConversation: () => void;
  onConfirmSubmit: () => Promise<RegistrationResponse>;
}

export function ReviewModal({
  session,
  onBackToConversation,
  onConfirmSubmit,
}: ReviewModalProps) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [registered, setRegistered] = useState<RegistrationResponse | null>(null);

  const unresolvedEvidence = session.evidence.filter((ev) => {
    const st = (ev.extraction_status || ev.processing_status || "").toUpperCase();
    return ["PENDING", "QUEUED", "PROCESSING"].includes(st);
  });
  const barrierBlocked = unresolvedEvidence.length > 0;

  async function handleConfirm() {
    setError(null);
    setSubmitting(true);
    try {
      const res = await onConfirmSubmit();
      setRegistered(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  }

  if (registered) {
    return (
      <div className="mx-auto max-w-2xl rounded-3xl border border-emerald-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="flex items-center gap-3 text-emerald-700">
          <CheckCircle2 className="h-8 w-8" />
          <div>
            <h2 className="font-display text-xl font-semibold">
              Grievance Officially Registered
            </h2>
            <p className="text-sm text-[#4a4d57]">
              Your grievance has been recorded and dispatched to the CIPHER orchestrator.
            </p>
          </div>
        </div>
        <div className="mt-5 rounded-2xl border border-emerald-100 bg-emerald-50/70 p-4 text-sm">
          <p>
            <strong>Official Grievance ID:</strong>{" "}
            <span className="font-mono-diag font-semibold text-[#141414]">
              {registered.grievance_id}
            </span>
          </p>
          <p className="mt-1 text-xs text-[#4a4d57]">
            Draft ID: {registered.draft_id} • Conversation ID: {registered.conversation_id}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl rounded-3xl border border-[#e8e8ec] bg-white p-6 shadow-sm sm:p-8">
      <div className="mb-5 flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#eef0ff] text-[#4f46e5]">
            <FileCheck2 className="h-5 w-5" />
          </div>
          <div>
            <h2 className="font-display text-xl font-semibold text-[#141414]">
              Review Your Grievance Draft
            </h2>
            <p className="text-xs text-[#6b6e78]">
              Draft {session.draft_id} • Status: {session.completeness.completeness_status.replaceAll("_", " ")}
            </p>
          </div>
        </div>
      </div>

      {/* Identity */}
      <div className="mb-4 rounded-2xl border border-[#e8e8ec] bg-[#fafafa] p-4 text-sm">
        <p className="text-xs font-semibold uppercase tracking-wide text-[#6b6e78]">
          Verified Citizen Identity
        </p>
        <p className="mt-1 font-semibold text-[#141414]">
          {session.profile.full_name} ({session.profile.email})
        </p>
      </div>

      {/* Narrative & Fields */}
      <div className="mb-4 space-y-2 rounded-2xl border border-[#e8e8ec] bg-[#fafafa] p-4 text-sm">
        <p className="text-xs font-semibold uppercase tracking-wide text-[#6b6e78]">
          Normalized English Grievance
        </p>
        <p className="text-[#141414]">
          {session.fields.complaint_narrative || "No narrative recorded yet."}
        </p>
        {session.selected_language && session.selected_language !== "English" && (
          <div className="mt-2 rounded-xl border border-[#e2e4f0] bg-white p-3 text-xs text-[#2b2d38]">
            <p className="font-semibold text-[#4f46e5]">
              Citizen Communication Summary ({session.selected_language})
            </p>
            <p className="mt-1">
              {session.citizen_summary ||
                `Draft prepared for ${session.selected_language}. Please review the normalized English details above before confirming.`}
            </p>
          </div>
        )}
        <div className="mt-3 grid gap-2 text-xs sm:grid-cols-2">
          <div>
            <strong>Incident Date:</strong> {session.fields.incident_date || "Not provided"}
          </div>
          <div>
            <strong>Incident Time:</strong> {session.fields.incident_time || "Not provided"}
          </div>
          <div>
            <strong>Location:</strong> {session.fields.incident_location || "Not provided"}
          </div>
          <div>
            <strong>Bank / Platform:</strong>{" "}
            {session.fields.payment_platform || session.fields.platform_name || "Not provided"}
          </div>
          <div>
            <strong>Financial Loss:</strong> {session.fields.financial_loss_amount || "Not applicable"}
          </div>
          <div>
            <strong>Classification Proposal:</strong> {session.classification.display_label} (
            {session.classification.status})
          </div>
        </div>
      </div>

      {/* Missing / Unknown indicators */}
      {session.completeness.review_required_fields.length > 0 && (
        <div className="mb-4 flex items-start gap-2.5 rounded-2xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
          <div>
            <strong>Incomplete / Unknown Fields Flagged for Human Review:</strong>{" "}
            {session.completeness.review_required_fields.join(", ")}
          </div>
        </div>
      )}

      {/* Evidence */}
      <div className="mb-5 rounded-2xl border border-[#e8e8ec] bg-[#fafafa] p-4 text-xs">
        <p className="font-semibold uppercase tracking-wide text-[#6b6e78]">
          Attached Evidence ({session.evidence.length})
        </p>
        {session.evidence.length === 0 ? (
          <p className="mt-1 text-[#6b6e78]">No documents attached.</p>
        ) : (
          <ul className="mt-1.5 list-disc pl-4 text-[#141414]">
            {session.evidence.map((ev) => (
              <li key={ev.evidence_id}>
                {ev.original_filename} — Artifact Status:{" "}
                <span className="font-semibold">{ev.extraction_status || ev.processing_status}</span>
              </li>
            ))}
          </ul>
        )}
      </div>

      {barrierBlocked && (
        <div className="mb-4 flex items-start gap-2.5 rounded-2xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
          <div>
            <strong>Evidence Processing In Progress:</strong> {unresolvedEvidence.length} attachment(s) are still pending or processing. Official submission is enabled once all artifacts resolve.
          </div>
        </div>
      )}

      <p className="mb-4 text-[11px] text-[#6b6e78]">
        Note: A CIPHER grievance reference is not an official police FIR.
      </p>

      {error && (
        <div className="mb-4 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          type="button"
          onClick={onBackToConversation}
          className="inline-flex items-center gap-1.5 rounded-xl border border-[#e8e8ec] bg-white px-4 py-2.5 text-sm font-medium text-[#141414]"
        >
          <ArrowLeft className="h-4 w-4" />
          Return to Conversation & Edit
        </button>

        <button
          type="button"
          disabled={submitting || barrierBlocked || !session.fields.complaint_narrative}
          onClick={handleConfirm}
          className="cipher-btn-primary inline-flex items-center gap-2 rounded-xl px-6 py-2.5 text-sm font-semibold disabled:opacity-50"
        >
          <ShieldCheck className="h-4 w-4" />
          {submitting ? "Registering..." : "Confirm & Submit Grievance"}
        </button>
      </div>
    </div>
  );
}
