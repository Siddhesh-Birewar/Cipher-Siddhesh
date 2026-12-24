"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Cloud,
  Cpu,
  Lock,
  MailCheck,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import type {
  CitizenProfile,
  ProcessingMode,
  ProcessingModesStatus,
} from "@/lib/types";

interface AuthGateProps {
  selectedLanguage: string;
  onAuthenticated: (token: string, profile: CitizenProfile) => void;
  authenticateFn: (payload: {
    full_name: string | null;
    email: string;
    email_verified: boolean;
    preferred_language: string;
  }) => Promise<{ session_token: string; profile: CitizenProfile }>;
}

export function CitizenAuthGate({
  selectedLanguage,
  onAuthenticated,
  authenticateFn,
}: AuthGateProps) {
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await authenticateFn({
        full_name: fullName.trim() || null,
        email: email.trim(),
        email_verified: true,
        preferred_language: selectedLanguage,
      });
      onAuthenticated(res.session_token, res.profile);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-xl rounded-3xl border border-[#e8e8ec] bg-white/95 p-6 shadow-sm sm:p-8">
      <div className="mb-5 flex items-center gap-3">
        <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#eef0ff] text-[#4f46e5]">
          <ShieldCheck className="h-6 w-6" />
        </div>
        <div>
          <h2 className="font-display text-xl font-semibold text-[#141414]">
            Verify Your Citizen Account
          </h2>
          <p className="text-sm text-[#6b6e78]">
            Your name and email will be linked automatically and never asked again.
          </p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label
            htmlFor="auth-full-name"
            className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-[#4a4d57]"
          >
            Full Name (from Google / Citizen Account)
          </label>
          <input
            id="auth-full-name"
            type="text"
            required
            placeholder="e.g. Aarav Sharma"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className="w-full rounded-xl border border-[#e8e8ec] bg-[#fafafa] px-4 py-2.5 text-sm text-[#141414] outline-none focus:border-[#4f46e5] focus:bg-white"
          />
        </div>

        <div>
          <label
            htmlFor="auth-email"
            className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-[#4a4d57]"
          >
            Authenticated Gmail / Email Address
          </label>
          <input
            id="auth-email"
            type="email"
            required
            placeholder="e.g. citizen@gmail.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-xl border border-[#e8e8ec] bg-[#fafafa] px-4 py-2.5 text-sm text-[#141414] outline-none focus:border-[#4f46e5] focus:bg-white"
          />
        </div>

        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={loading}
          className="cipher-btn-primary flex w-full items-center justify-center gap-2 rounded-xl px-5 py-3 text-sm font-semibold disabled:opacity-60"
        >
          <UserCheck className="h-4 w-4" />
          {loading ? "Verifying Account..." : "Continue with Verified Account"}
        </button>
      </form>
    </div>
  );
}

interface ModeSelectorProps {
  profile: CitizenProfile;
  modesStatus: ProcessingModesStatus | null;
  onFixProfileName: (fullName: string) => Promise<void>;
  onStartSession: (mode: ProcessingMode, consentGiven: boolean) => Promise<void>;
  starting: boolean;
  error: string | null;
}

export function ModeSelectorGate({
  profile,
  modesStatus,
  onFixProfileName,
  onStartSession,
  starting,
  error,
}: ModeSelectorProps) {
  const [selectedMode, setSelectedMode] = useState<ProcessingMode>(
    modesStatus?.offline.available ? "offline" : "online"
  );
  const [onlineConsent, setOnlineConsent] = useState(false);
  const [fixName, setFixName] = useState("");
  const [fixingProfile, setFixingProfile] = useState(false);

  if (!profile.profile_complete) {
    return (
      <div className="mx-auto max-w-xl rounded-3xl border border-amber-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="mb-4 flex items-center gap-3 text-amber-700">
          <AlertTriangle className="h-6 w-6" />
          <h2 className="font-display text-lg font-semibold">
            Account Profile Incomplete
          </h2>
        </div>
        <p className="mb-4 text-sm text-[#4a4d57]">{profile.profile_issue}</p>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!fixName.trim()) return;
            setFixingProfile(true);
            try {
              await onFixProfileName(fixName.trim());
            } finally {
              setFixingProfile(false);
            }
          }}
          className="space-y-3"
        >
          <input
            type="text"
            required
            placeholder="Update account full name"
            value={fixName}
            onChange={(e) => setFixName(e.target.value)}
            className="w-full rounded-xl border border-[#e8e8ec] px-4 py-2.5 text-sm"
          />
          <button
            type="submit"
            disabled={fixingProfile}
            className="cipher-btn-primary rounded-xl px-4 py-2.5 text-sm font-semibold"
          >
            {fixingProfile ? "Saving Profile..." : "Update Account Profile"}
          </button>
        </form>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      {/* Verified Account Card */}
      <div className="rounded-3xl border border-[#e8e8ec] bg-white/95 p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-[#6b6e78]">
              Your Account Information (Auto-Populated & Read-Only)
            </p>
            <div className="mt-1.5 flex flex-wrap items-center gap-4 text-sm text-[#141414]">
              <span className="font-semibold">{profile.full_name}</span>
              <span className="flex items-center gap-1.5 text-[#4a4d57]">
                <MailCheck className="h-4 w-4 text-emerald-600" />
                {profile.email}
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
                <CheckCircle2 className="h-3.5 w-3.5" />
                {profile.email_verified ? "Verified Account" : "Unverified Email"}
              </span>
            </div>
          </div>
          <span className="inline-flex items-center gap-1 text-xs text-[#6b6e78]">
            <Lock className="h-3.5 w-3.5" />
            ID: {profile.citizen_id}
          </span>
        </div>
      </div>

      {/* Processing Mode Cards */}
      <div className="rounded-3xl border border-[#e8e8ec] bg-white/95 p-6 shadow-sm">
        <h2 className="font-display text-lg font-semibold text-[#141414]">
          Choose AI Processing Mode
        </h2>
        <p className="mt-1 text-sm text-[#6b6e78]">
          Select how your voice and complaint text are processed during this session. CIPHER never switches providers silently.
        </p>

        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          {/* OFFLINE */}
          <button
            type="button"
            onClick={() => setSelectedMode("offline")}
            className={`rounded-2xl border p-4 text-left transition ${
              selectedMode === "offline"
                ? "border-[#4f46e5] bg-[#f5f6ff] ring-2 ring-[#4f46e5]/20"
                : "border-[#e8e8ec] bg-[#fafafa] hover:border-[#c9cce0]"
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-2 font-semibold text-[#141414]">
                <Cpu className="h-4 w-4 text-[#4f46e5]" />
                Offline Mode (Local)
              </span>
              <span
                className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                  modesStatus?.offline.available
                    ? "bg-emerald-100 text-emerald-700"
                    : "bg-amber-100 text-amber-800"
                }`}
              >
                {modesStatus?.offline.available ? "Ready" : "Check Local"}
              </span>
            </div>
            <p className="mt-2 text-xs text-[#4a4d57]">
              faster-whisper Small + Ollama Qwen3 8B on local CIPHER server.
            </p>
            {modesStatus?.offline.unavailable_reason && (
              <p className="mt-2 text-[11px] text-amber-700">
                {modesStatus.offline.unavailable_reason}
              </p>
            )}
          </button>

          {/* ONLINE */}
          <button
            type="button"
            onClick={() => setSelectedMode("online")}
            className={`rounded-2xl border p-4 text-left transition ${
              selectedMode === "online"
                ? "border-[#f97316] bg-[#fff7ed] ring-2 ring-[#f97316]/20"
                : "border-[#e8e8ec] bg-[#fafafa] hover:border-[#c9cce0]"
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-2 font-semibold text-[#141414]">
                <Cloud className="h-4 w-4 text-[#f97316]" />
                Online Mode (Sarvam AI)
              </span>
              <span
                className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                  modesStatus?.online.available
                    ? "bg-emerald-100 text-emerald-700"
                    : "bg-red-100 text-red-700"
                }`}
              >
                {modesStatus?.online.available ? "Ready" : "Unavailable"}
              </span>
            </div>
            <p className="mt-2 text-xs text-[#4a4d57]">
              Sarvam Speech-to-Text + Sarvam LLM via CIPHER backend.
            </p>
            {modesStatus?.online.unavailable_reason && (
              <p className="mt-2 text-[11px] text-red-700">
                {modesStatus.online.unavailable_reason}
              </p>
            )}
          </button>
        </div>

        {selectedMode === "online" && (
          <label className="mt-4 flex items-start gap-2.5 rounded-2xl border border-amber-200 bg-amber-50/70 p-3.5 text-xs text-[#4a4d57]">
            <input
              type="checkbox"
              checked={onlineConsent}
              onChange={(e) => setOnlineConsent(e.target.checked)}
              className="mt-0.5 h-4 w-4 accent-[#f97316]"
            />
            <span>
              <strong>Consent Required:</strong>{" "}
              {modesStatus?.online.disclosure ||
                "I consent to transmitting my complaint text and voice recordings to Sarvam AI via the CIPHER backend for transcription and structuring."}
            </span>
          </label>
        )}

        {error && (
          <div className="mt-4 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
            {error}
          </div>
        )}

        <div className="mt-5 flex justify-end">
          <button
            type="button"
            disabled={starting || (selectedMode === "online" && !onlineConsent)}
            onClick={() => onStartSession(selectedMode, onlineConsent)}
            className="cipher-btn-primary rounded-xl px-6 py-3 text-sm font-semibold disabled:opacity-50"
          >
            {starting ? "Starting Intake Session..." : "Start Grievance Intake"}
          </button>
        </div>
      </div>
    </div>
  );
}
