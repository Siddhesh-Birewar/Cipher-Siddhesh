"use client";

import React, { useRef, useState } from "react";
import {
  CheckCircle2,
  Edit3,
  FileText,
  HelpCircle,
  Lock,
  Paperclip,
  Save,
  ShieldAlert,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import type { PortalDraftSession, StructuredFields } from "@/lib/types";

interface LiveSummaryPanelProps {
  session: PortalDraftSession;
  onEditField: (fieldKey: string, value: string | null) => Promise<void>;
  onUploadFile: (file: File) => Promise<void>;
  onRemoveEvidence: (evidenceId: string) => Promise<void>;
  onOpenReview: () => void;
}

const FIELD_LABELS: Array<{ key: keyof StructuredFields; label: string }> = [
  { key: "complaint_narrative", label: "Complaint Narrative" },
  { key: "incident_date", label: "Incident Date" },
  { key: "incident_time", label: "Approximate Time" },
  { key: "incident_location", label: "Incident Location" },
  { key: "payment_platform", label: "Bank / Payment App" },
  { key: "financial_loss_amount", label: "Financial Loss" },
  { key: "transaction_or_ref_id", label: "Transaction / UTR Ref" },
  { key: "involved_entities", label: "Involved Parties" },
  { key: "platform_name", label: "Online Platform" },
  { key: "impersonated_handle", label: "Impersonated Handle" },
  { key: "affected_account_or_service", label: "Affected Account" },
  { key: "prior_action_taken", label: "Prior Action Taken" },
  { key: "desired_assistance", label: "Desired Assistance" },
];

const PROVENANCE_BADGES: Record<string, { label: string; cls: string }> = {
  citizen_provided: { label: "Citizen", cls: "bg-emerald-50 text-emerald-700" },
  ai_extracted: { label: "AI Proposed", cls: "bg-indigo-50 text-indigo-700" },
  transcript_derived: { label: "Transcript", cls: "bg-amber-50 text-amber-700" },
  document_derived: { label: "Document", cls: "bg-sky-50 text-sky-700" },
  backend_validated: { label: "Verified Account", cls: "bg-slate-100 text-slate-700" },
  unknown: { label: "Unknown", cls: "bg-zinc-100 text-zinc-600" },
};

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function LiveSummaryPanel({
  session,
  onEditField,
  onUploadFile,
  onRemoveEvidence,
  onOpenReview,
}: LiveSummaryPanelProps) {
  const [editingKey, setEditingKey] = useState<string | null>(null);
  const [editValue, setEditValue] = useState("");
  const [savingField, setSavingField] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  async function handleFiles(files: FileList | null) {
    if (!files || files.length === 0) return;
    setUploadError(null);
    setUploading(true);
    try {
      for (const file of Array.from(files)) {
        await onUploadFile(file);
      }
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "File upload failed.");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  return (
    <div className="space-y-4">
      {/* Citizen Profile (Read-Only) */}
      <section className="rounded-3xl border border-[#e8e8ec] bg-white/95 p-4 shadow-sm">
        <div className="mb-2 flex items-center justify-between">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-[#6b6e78]">
            Authenticated Citizen Profile
          </h3>
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
            <Lock className="h-3 w-3" />
            Read-Only
          </span>
        </div>
        <p className="text-sm font-semibold text-[#141414]">{session.profile.full_name}</p>
        <p className="text-xs text-[#4a4d57]">{session.profile.email}</p>
      </section>

      {/* Completeness & Question Ledger */}
      <section className="rounded-3xl border border-[#e8e8ec] bg-white/95 p-4 shadow-sm">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-[#6b6e78]">
            Draft Completeness (v{session.draft_version})
          </h3>
          <span className="rounded-full bg-[#eef0ff] px-2.5 py-0.5 text-[11px] font-semibold text-[#4f46e5]">
            {session.completeness.completeness_status.replaceAll("_", " ")}
          </span>
        </div>
        <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
          <div className="rounded-xl bg-[#fafafa] p-2.5">
            <span className="text-[#6b6e78]">Populated</span>
            <p className="mt-0.5 text-base font-semibold text-[#141414]">
              {session.completeness.populated_fields.length}
            </p>
          </div>
          <div className="rounded-xl bg-[#fafafa] p-2.5">
            <span className="text-[#6b6e78]">Unasked</span>
            <p className="mt-0.5 text-base font-semibold text-[#141414]">
              {session.completeness.remaining_unasked_fields.length}
            </p>
          </div>
          <div className="rounded-xl bg-[#fafafa] p-2.5">
            <span className="text-[#6b6e78]">Unknown</span>
            <p className="mt-0.5 text-base font-semibold text-amber-700">
              {session.completeness.unknown_fields.length}
            </p>
          </div>
          <div className="rounded-xl bg-[#fafafa] p-2.5">
            <span className="text-[#6b6e78]">Needs Review</span>
            <p className="mt-0.5 text-base font-semibold text-[#f97316]">
              {session.completeness.review_required_fields.length}
            </p>
          </div>
        </div>
      </section>

      {/* Live Structured Grievance Fields */}
      <section className="rounded-3xl border border-[#e8e8ec] bg-white/95 p-4 shadow-sm">
        <h3 className="mb-3 text-xs font-semibold uppercase tracking-wide text-[#6b6e78]">
          Extracted Grievance Summary
        </h3>
        <div className="space-y-2.5">
          {FIELD_LABELS.map(({ key, label }) => {
            const val = session.fields[key];
            const prov = session.field_provenance[key] || (val ? "ai_extracted" : "unknown");
            const badge = PROVENANCE_BADGES[prov] || PROVENANCE_BADGES.unknown;
            const ledgerEntry = session.question_ledger.find((q) => q.field_key === key);
            const isEditing = editingKey === key;

            if (!val && !ledgerEntry && key !== "complaint_narrative" && key !== "incident_date" && key !== "incident_location") {
              return null;
            }

            return (
              <div key={key} className="rounded-2xl border border-[#f0f0f4] bg-[#fafafa] p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-[#4a4d57]">{label}</span>
                  <div className="flex items-center gap-1.5">
                    <span className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${badge.cls}`}>
                      {badge.label}
                    </span>
                    {ledgerEntry && ledgerEntry.asked_count > 0 && (
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] text-slate-600">
                        Asked {ledgerEntry.asked_count}x
                      </span>
                    )}
                    {!isEditing && (
                      <button
                        type="button"
                        onClick={() => {
                          setEditingKey(key);
                          setEditValue(val || "");
                        }}
                        title={`Edit ${label}`}
                        className="rounded-lg p-1 text-[#6b6e78] hover:bg-white hover:text-[#141414]"
                      >
                        <Edit3 className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>
                </div>

                {isEditing ? (
                  <div className="mt-2 space-y-2">
                    <textarea
                      rows={key === "complaint_narrative" ? 3 : 1}
                      value={editValue}
                      onChange={(e) => setEditValue(e.target.value)}
                      className="w-full rounded-xl border border-[#c9cce0] bg-white px-2.5 py-1.5 text-xs text-[#141414]"
                    />
                    <div className="flex justify-end gap-1.5">
                      <button
                        type="button"
                        onClick={() => setEditingKey(null)}
                        className="inline-flex items-center gap-1 rounded-lg border border-[#e8e8ec] bg-white px-2 py-1 text-[11px]"
                      >
                        <X className="h-3 w-3" /> Cancel
                      </button>
                      <button
                        type="button"
                        disabled={savingField}
                        onClick={async () => {
                          setSavingField(true);
                          try {
                            await onEditField(key, editValue.trim() || null);
                            setEditingKey(null);
                          } finally {
                            setSavingField(false);
                          }
                        }}
                        className="cipher-btn-primary inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-semibold"
                      >
                        <Save className="h-3 w-3" /> Save
                      </button>
                    </div>
                  </div>
                ) : (
                  <p className="mt-1 text-xs text-[#141414]">
                    {val ? (
                      val
                    ) : (
                      <span className="inline-flex items-center gap-1 italic text-[#6b6e78]">
                        <HelpCircle className="h-3 w-3" />
                        {ledgerEntry?.question_status === "ASKED"
                          ? "Asked once — awaiting reply"
                          : "Not yet provided"}
                      </span>
                    )}
                  </p>
                )}
              </div>
            );
          })}
        </div>
      </section>

      {/* Classification Proposal */}
      <section className="rounded-3xl border border-[#e8e8ec] bg-white/95 p-4 shadow-sm">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-[#6b6e78]">
            Classification Proposal
          </h3>
          <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-medium text-amber-800">
            Requires Review
          </span>
        </div>
        <p className="mt-2 text-sm font-semibold text-[#141414]">
          {session.classification.display_label}
        </p>
        <p className="mt-0.5 text-xs text-[#6b6e78]">
          Status: {session.classification.status} | Group: {session.classification.group_id || "Pending"}
        </p>
        {!session.classification.taxonomy_configured && (
          <p className="mt-1.5 flex items-center gap-1 text-[11px] text-amber-700">
            <ShieldAlert className="h-3.5 w-3.5 shrink-0" />
            Provisional rule-assisted label (official taxonomy files not loaded).
          </p>
        )}
      </section>

      {/* Supporting Evidence Upload */}
      <section className="rounded-3xl border border-[#e8e8ec] bg-white/95 p-4 shadow-sm">
        <div className="mb-2 flex items-center justify-between">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-[#6b6e78]">
            Supporting Evidence ({session.evidence.length})
          </h3>
          <span className="text-[11px] text-[#6b6e78]">Private Vault</span>
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragActive(false);
            handleFiles(e.dataTransfer.files);
          }}
          className={`rounded-2xl border-2 border-dashed p-3.5 text-center transition ${
            dragActive ? "border-[#4f46e5] bg-[#f5f6ff]" : "border-[#e8e8ec] bg-[#fafafa]"
          }`}
        >
          <UploadCloud className="mx-auto h-5 w-5 text-[#4f46e5]" />
          <p className="mt-1 text-xs text-[#4a4d57]">
            Drag & drop PDF, JPG, PNG, DOCX, MP3/WAV, MP4
          </p>
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".pdf,.jpg,.jpeg,.png,.doc,.docx,.mp3,.wav,.mp4"
            onChange={(e) => handleFiles(e.target.files)}
            className="hidden"
          />
          <button
            type="button"
            disabled={uploading}
            onClick={() => fileInputRef.current?.click()}
            className="mt-2 inline-flex items-center gap-1 rounded-xl border border-[#c9cce0] bg-white px-3 py-1.5 text-xs font-medium text-[#141414]"
          >
            <Paperclip className="h-3.5 w-3.5" />
            {uploading ? "Uploading..." : "Attach Documents"}
          </button>
        </div>

        {uploadError && (
          <p className="mt-2 rounded-xl bg-red-50 px-3 py-2 text-xs text-red-700">{uploadError}</p>
        )}

        {session.evidence.length > 0 && (
          <ul className="mt-3 space-y-2">
            {session.evidence.map((ev) => (
              <li
                key={ev.evidence_id}
                className="flex items-center justify-between gap-2 rounded-xl border border-[#f0f0f4] bg-[#fafafa] px-3 py-2 text-xs"
              >
                <div className="min-w-0">
                  <p className="flex items-center gap-1.5 truncate font-medium text-[#141414]">
                    <FileText className="h-3.5 w-3.5 shrink-0 text-[#4f46e5]" />
                    <span className="truncate">{ev.original_filename}</span>
                  </p>
                  <p className="text-[11px] text-[#6b6e78]">
                    {formatBytes(ev.file_size)} • {ev.processing_status} • OCR: {ev.extraction_status}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => onRemoveEvidence(ev.evidence_id)}
                  title="Remove attachment"
                  className="rounded-lg p-1 text-[#6b6e78] hover:bg-white hover:text-red-600"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <button
        type="button"
        onClick={onOpenReview}
        className="cipher-btn-primary flex w-full items-center justify-center gap-2 rounded-2xl px-5 py-3.5 text-sm font-semibold"
      >
        <CheckCircle2 className="h-4 w-4" />
        Review & Submit Grievance
      </button>
    </div>
  );
}
