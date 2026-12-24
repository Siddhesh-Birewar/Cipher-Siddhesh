"use client";

import React, { useEffect, useRef, useState } from "react";
import * as Collapsible from "@radix-ui/react-collapsible";
import {
  AlertTriangle,
  ChevronDown,
  Globe,
  LogOut,
  PlusCircle,
  RefreshCw,
  Send,
  Sparkles,
} from "lucide-react";
import { CipherMark } from "@/components/CipherMark";
import { CitizenAuthGate, ModeSelectorGate } from "@/components/AuthAndModeGate";
import { LiveSummaryPanel } from "@/components/LiveSummaryPanel";
import { ReviewModal } from "@/components/ReviewModal";
import { VoiceRecorder } from "@/components/VoiceRecorder";
import {
  ApiError,
  authenticateCitizenSession,
  confirmAndRegister,
  createIntakeSession,
  editDraftField,
  getCitizenProfile,
  getIntakeSession,
  getProcessingModesStatus,
  removeEvidenceFile,
  sendIntakeMessage,
  switchSessionMode,
  transcribeVoice,
  updateCitizenProfile,
  updateSessionLanguage,
  uploadEvidenceFile,
} from "@/lib/api";
import { SUPPORTED_LANGUAGES } from "@/lib/languages";
import type {
  CitizenProfile,
  PortalDraftSession,
  ProcessingMode,
  ProcessingModesStatus,
} from "@/lib/types";

const TOKEN_KEY = "cipher_citizen_session_token";
const CONV_KEY = "cipher_portal_conversation_id";
const HISTORY_KEY_PREFIX = "cipher_portal_history_";

interface SessionHistoryEntry {
  conversation_id: string;
  label: string;
  session_state: string;
  grievance_id: string | null;
  processing_mode: ProcessingMode;
  updated_at: string;
}

export default function CitizenIntakePortalPage() {
  const [selectedLang, setSelectedLang] = useState("English");
  const [token, setToken] = useState<string | null>(null);
  const [profile, setProfile] = useState<CitizenProfile | null>(null);
  const [modesStatus, setModesStatus] = useState<ProcessingModesStatus | null>(null);
  const [session, setSession] = useState<PortalDraftSession | null>(null);
  const [viewMode, setViewMode] = useState<"intake" | "review">("intake");

  const [startingSession, setStartingSession] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);

  const [composerText, setComposerText] = useState("");
  const [sending, setSending] = useState(false);
  const [failedInput, setFailedInput] = useState<{
    text: string;
    error: string;
  } | null>(null);
  const [mobileSummaryOpen, setMobileSummaryOpen] = useState(false);
  const [confirmNewOpen, setConfirmNewOpen] = useState(false);
  const [historyItems, setHistoryItems] = useState<SessionHistoryEntry[]>([]);
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const chatEndRef = useRef<HTMLDivElement | null>(null);

  const isRtl =
    selectedLang.toLowerCase() === "urdu" ||
    session?.selected_language_code === "ur";

  // Hydrate token, profile, mode status, and active session on mount
  useEffect(() => {
    getProcessingModesStatus()
      .then(setModesStatus)
      .catch(() => null);

    const savedToken = window.localStorage.getItem(TOKEN_KEY);
    const savedConv = window.localStorage.getItem(CONV_KEY);
    if (!savedToken) return;

    getCitizenProfile(savedToken)
      .then(async (prof) => {
        setToken(savedToken);
        setProfile(prof);
        setSelectedLang(prof.preferred_language || "English");
        if (savedConv) {
          try {
            const s = await getIntakeSession(savedToken, savedConv);
            setSession(s);
            setSelectedLang(s.selected_language);
          } catch {
            window.localStorage.removeItem(CONV_KEY);
          }
        }
      })
      .catch(() => {
        window.localStorage.removeItem(TOKEN_KEY);
        window.localStorage.removeItem(CONV_KEY);
      });
  }, []);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [session?.messages.length]);

  useEffect(() => {
    if (!profile) {
      setHistoryItems([]);
      return;
    }
    try {
      const raw = window.localStorage.getItem(`${HISTORY_KEY_PREFIX}${profile.citizen_id}`);
      if (raw) setHistoryItems(JSON.parse(raw));
    } catch {
      setHistoryItems([]);
    }
  }, [profile]);

  useEffect(() => {
    if (!profile || !session) return;
    const label =
      (session.fields.complaint_narrative || "").slice(0, 48).trim() ||
      `Grievance (${session.draft_id})`;
    const entry: SessionHistoryEntry = {
      conversation_id: session.conversation_id,
      label,
      session_state: session.session_state || session.state,
      grievance_id: session.grievance_id,
      processing_mode: session.processing_mode,
      updated_at: new Date().toISOString(),
    };
    setHistoryItems((prev) => {
      const next = [entry, ...prev.filter((p) => p.conversation_id !== session.conversation_id)].slice(0, 15);
      try {
        window.localStorage.setItem(`${HISTORY_KEY_PREFIX}${profile.citizen_id}`, JSON.stringify(next));
      } catch {
        // Ignore storage quota errors
      }
      return next;
    });
  }, [profile, session]);

  function handleAuthenticated(newToken: string, newProfile: CitizenProfile) {
    window.localStorage.setItem(TOKEN_KEY, newToken);
    setToken(newToken);
    setProfile(newProfile);
    getProcessingModesStatus().then(setModesStatus).catch(() => null);
  }

  function handleSignOut() {
    window.localStorage.removeItem(TOKEN_KEY);
    window.localStorage.removeItem(CONV_KEY);
    setToken(null);
    setProfile(null);
    setSession(null);
    setViewMode("intake");
  }

  async function handleStartSession(mode: ProcessingMode, consentGiven: boolean) {
    if (!token) return;
    setStartError(null);
    setStartingSession(true);
    try {
      const created = await createIntakeSession(token, {
        processing_mode: mode,
        online_consent_given: consentGiven,
        preferred_language: selectedLang,
      });
      window.localStorage.setItem(CONV_KEY, created.conversation_id);
      setSession(created);
      setViewMode("intake");
    } catch (err) {
      setStartError(err instanceof Error ? err.message : "Failed to start session.");
    } finally {
      setStartingSession(false);
    }
  }

  async function handleLanguageChange(langEnglish: string) {
    setSelectedLang(langEnglish);
    if (token && session) {
      const updated = await updateSessionLanguage(token, session.conversation_id, langEnglish);
      setSession(updated);
    }
  }

  async function handleSendText(textToSend?: string) {
    const body = (textToSend ?? composerText).trim();
    if (!token || !session || !body) return;
    setSending(true);
    setFailedInput(null);
    try {
      const updated = await sendIntakeMessage(token, session.conversation_id, {
        message_text: body,
        input_type: "text",
      });
      setSession(updated);
      if (!textToSend) setComposerText("");
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : "Selected AI provider could not process your message.";
      setFailedInput({ text: body, error: msg });
    } finally {
      setSending(false);
    }
  }

  async function handleSwitchProvider(targetMode: ProcessingMode) {
    if (!token || !session) return;
    if (targetMode === "online") {
      const ok = window.confirm(
        "Switching to Online Mode sends your complaint text and audio to Sarvam AI via the CIPHER backend. Do you consent?"
      );
      if (!ok) return;
    }
    const updated = await switchSessionMode(token, session.conversation_id, {
      processing_mode: targetMode,
      online_consent_given: targetMode === "online",
    });
    setSession(updated);
    if (failedInput) {
      await handleSendText(failedInput.text);
    }
  }

  const currentStage = !profile
    ? 1
    : !session
    ? 2
    : viewMode === "review" || session.grievance_id
    ? 4
    : 3;

  return (
    <div
      dir={isRtl ? "rtl" : "ltr"}
      className="cipher-ambient-bg min-h-screen pb-12"
    >
      {/* Top Bar */}
      <header className="sticky top-0 z-30 border-b border-[#e8e8ec]/80 bg-white/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <CipherMark className="h-9 w-9" />
            <div>
              <h1 className="font-display text-base font-bold tracking-tight text-[#141414] sm:text-lg">
                CIPHER Citizen Grievance Portal
              </h1>
              <p className="text-[11px] text-[#6b6e78]">
                Multilingual Conversational Intake • One-Time Follow-Up Engine
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div className="flex items-center gap-1.5 rounded-xl border border-[#e8e8ec] bg-[#fafafa] px-2.5 py-1.5">
              <Globe className="h-3.5 w-3.5 text-[#4f46e5]" />
              <select
                aria-label="Select intake language"
                value={selectedLang}
                onChange={(e) => handleLanguageChange(e.target.value)}
                className="bg-transparent text-xs font-medium text-[#141414] outline-none"
              >
                {SUPPORTED_LANGUAGES.map((lang) => (
                  <option key={lang.code} value={lang.englishName}>
                    {lang.nativeLabel} ({lang.englishName})
                  </option>
                ))}
              </select>
            </div>

            {session && (
              <>
                <button
                  type="button"
                  onClick={() => setSidebarOpen((v) => !v)}
                  className="inline-flex items-center gap-1 rounded-xl border border-[#e8e8ec] bg-white px-3 py-1.5 text-xs font-medium text-[#141414] hover:border-[#4f46e5]"
                >
                  History ({historyItems.length})
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmNewOpen(true)}
                  className="inline-flex items-center gap-1 rounded-xl border border-[#e8e8ec] bg-white px-3 py-1.5 text-xs font-medium text-[#141414] hover:border-[#4f46e5]"
                >
                  <PlusCircle className="h-3.5 w-3.5 text-[#f97316]" />
                  New Grievance
                </button>
              </>
            )}

            {profile && (
              <button
                type="button"
                onClick={handleSignOut}
                className="inline-flex items-center gap-1 rounded-xl border border-[#e8e8ec] bg-white px-3 py-1.5 text-xs font-medium text-[#4a4d57] hover:text-red-600"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign Out
              </button>
            )}
          </div>
        </div>

        {/* Progress Indicator */}
        <div className="border-t border-[#f0f0f4] bg-[#fafafa]/80">
          <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-1.5 px-4 py-2 text-xs sm:gap-2 sm:px-6">
            {[
              { step: 1, label: "1. Authenticate" },
              { step: 2, label: "2. AI Mode" },
              { step: 3, label: "3. Intake & Evidence" },
              { step: 4, label: "4. Review & Submit" },
            ].map((item) => (
              <span
                key={item.step}
                className={`whitespace-nowrap rounded-full px-3 py-1 font-medium ${
                  currentStage === item.step
                    ? "bg-[#1b1a33] text-white"
                    : currentStage > item.step
                    ? "bg-emerald-50 text-emerald-700"
                    : "bg-white text-[#6b6e78]"
                }`}
              >
                {item.label}
              </span>
            ))}
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="cipher-jaali-bg mx-auto max-w-7xl px-4 pt-6 sm:px-6">
        {!profile || !token ? (
          <CitizenAuthGate
            selectedLanguage={selectedLang}
            onAuthenticated={handleAuthenticated}
            authenticateFn={authenticateCitizenSession}
          />
        ) : !session ? (
          <ModeSelectorGate
            profile={profile}
            modesStatus={modesStatus}
            onFixProfileName={async (name) => {
              const updated = await updateCitizenProfile(token, { full_name: name });
              setProfile(updated);
            }}
            onStartSession={handleStartSession}
            starting={startingSession}
            error={startError}
          />
        ) : viewMode === "review" ? (
          <ReviewModal
            session={session}
            onBackToConversation={() => setViewMode("intake")}
            onConfirmSubmit={async () => {
              const res = await confirmAndRegister(token, session.conversation_id);
              setSession(res.session);
              return res;
            }}
          />
        ) : (
          <div className="grid gap-6 lg:grid-cols-12">
            {sidebarOpen && historyItems.length > 0 && (
              <aside className="rounded-3xl border border-[#e8e8ec] bg-white p-4 shadow-sm lg:col-span-12">
                <div className="mb-2 flex items-center justify-between">
                  <h2 className="text-xs font-semibold uppercase tracking-wide text-[#6b6e78]">
                    Your Grievance Sessions
                  </h2>
                  <button
                    type="button"
                    onClick={() => setSidebarOpen(false)}
                    className="text-xs text-[#4f46e5] hover:underline"
                  >
                    Close
                  </button>
                </div>
                <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                  {historyItems.map((h) => (
                    <button
                      key={h.conversation_id}
                      type="button"
                      onClick={async () => {
                        try {
                          const loaded = await getIntakeSession(token, h.conversation_id);
                          window.localStorage.setItem(CONV_KEY, loaded.conversation_id);
                          setSession(loaded);
                          setViewMode("intake");
                          setSidebarOpen(false);
                        } catch {
                          // Session unavailable
                        }
                      }}
                      className={`rounded-2xl border p-3 text-left text-xs transition ${
                        h.conversation_id === session.conversation_id
                          ? "border-[#4f46e5] bg-[#eef0ff]/50"
                          : "border-[#e8e8ec] bg-[#fafafa] hover:border-[#4f46e5]"
                      }`}
                    >
                      <p className="truncate font-semibold text-[#141414]">{h.label}</p>
                      <p className="mt-1 text-[11px] text-[#6b6e78]">
                        {h.grievance_id ? `Registered: ${h.grievance_id}` : `State: ${h.session_state}`} •{" "}
                        {h.processing_mode === "online" ? "Online (Sarvam)" : "Local AI"}
                      </p>
                    </button>
                  ))}
                </div>
              </aside>
            )}
            {/* Left: Conversational Intake */}
            <div className="space-y-4 lg:col-span-7">
              {/* Mobile Collapsible Summary */}
              <div className="lg:hidden">
                <Collapsible.Root
                  open={mobileSummaryOpen}
                  onOpenChange={setMobileSummaryOpen}
                >
                  <Collapsible.Trigger asChild>
                    <button
                      type="button"
                      className="flex w-full items-center justify-between rounded-2xl border border-[#e8e8ec] bg-white px-4 py-3 text-xs font-semibold text-[#141414]"
                    >
                      <span>
                        Live Grievance Summary ({session.completeness.populated_fields.length}{" "}
                        fields • {session.evidence.length} files)
                      </span>
                      <ChevronDown
                        className={`h-4 w-4 transition ${
                          mobileSummaryOpen ? "rotate-180" : ""
                        }`}
                      />
                    </button>
                  </Collapsible.Trigger>
                  <Collapsible.Content className="mt-3">
                    <LiveSummaryPanel
                      session={session}
                      onEditField={async (k, v) => {
                        setSession(await editDraftField(token, session.conversation_id, k, v));
                      }}
                      onUploadFile={async (f) => {
                        setSession(await uploadEvidenceFile(token, session.conversation_id, f));
                      }}
                      onRemoveEvidence={async (id) => {
                        setSession(await removeEvidenceFile(token, session.conversation_id, id));
                      }}
                      onOpenReview={() => setViewMode("review")}
                    />
                  </Collapsible.Content>
                </Collapsible.Root>
              </div>

              {/* Chat Thread */}
              <div className="cipher-intake-wash flex min-h-[440px] flex-col justify-between rounded-3xl border border-[#e8e8ec] p-4 shadow-sm sm:p-6">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-[#e8e8ec]/70 pb-3 text-xs">
                  <span className="inline-flex items-center gap-1.5 font-semibold text-[#1b1a33]">
                    <Sparkles className="h-4 w-4 text-[#f97316]" />
                    Mode:{" "}
                    {session.processing_mode === "online"
                      ? "Online (Sarvam AI)"
                      : "Offline (Ollama Qwen3 8B + Whisper Small)"}
                  </span>
                  <span className="text-[#6b6e78]">
                    Draft: {session.draft_id}
                  </span>
                </div>

                <div className="max-h-[420px] flex-1 space-y-3 overflow-y-auto pr-1">
                  {session.messages.map((m) => (
                    <div
                      key={m.message_id}
                      className={`flex ${
                        m.role === "citizen" ? "justify-end" : "justify-start"
                      }`}
                    >
                      <div
                        className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                          m.role === "citizen"
                            ? "bg-[#1b1a33] text-white"
                            : "border border-[#e8e8ec] bg-white text-[#141414]"
                        }`}
                      >
                        <p className="whitespace-pre-wrap">{m.original_text}</p>
                        {m.input_type === "voice" && m.transcription_provider && (
                          <p className="mt-1.5 text-[10px] opacity-75">
                            Voice ({m.transcription_provider})
                          </p>
                        )}
                      </div>
                    </div>
                  ))}
                  <div ref={chatEndRef} />
                </div>

                {/* Provider Failure / Retry Banner (No Silent Fallback) */}
                {failedInput && (
                  <div className="mt-3 rounded-2xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-800">
                    <div className="flex items-start gap-2">
                      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                      <div className="flex-1">
                        <p className="font-semibold">
                          Selected AI provider unavailable — your input was preserved.
                        </p>
                        <p className="mt-0.5">{failedInput.error}</p>
                        <div className="mt-2 flex flex-wrap gap-2">
                          <button
                            type="button"
                            onClick={() => handleSendText(failedInput.text)}
                            className="inline-flex items-center gap-1 rounded-lg bg-red-700 px-3 py-1 font-semibold text-white"
                          >
                            <RefreshCw className="h-3 w-3" /> Retry
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              handleSwitchProvider(
                                session.processing_mode === "offline" ? "online" : "offline"
                              )
                            }
                            className="rounded-lg border border-red-300 bg-white px-3 py-1 font-medium text-red-800"
                          >
                            Switch to{" "}
                            {session.processing_mode === "offline"
                              ? "Online (Sarvam AI)"
                              : "Offline (Local Qwen3 8B)"}
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                )}

                {/* Composer */}
                <div className="mt-4 space-y-2.5 border-t border-[#e8e8ec]/70 pt-3">
                  <VoiceRecorder
                    disabled={sending || Boolean(session.grievance_id)}
                    onTranscribeAudio={(blob, name) =>
                      transcribeVoice(token, session.conversation_id, blob, name)
                    }
                    onSubmitTranscript={async (payload) => {
                      setSending(true);
                      try {
                        const updated = await sendIntakeMessage(token, session.conversation_id, {
                          message_text: payload.text,
                          input_type: "voice",
                          raw_transcript: payload.rawTranscript,
                          corrected_transcript: payload.correctedTranscript,
                          transcription_language: payload.transcriptionLanguage,
                          transcription_provider: payload.provider,
                          stt_request_id: payload.requestId,
                          audio_evidence_id: payload.audioEvidenceId,
                        });
                        setSession(updated);
                      } finally {
                        setSending(false);
                      }
                    }}
                  />

                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      handleSendText();
                    }}
                    className="flex gap-2"
                  >
                    <textarea
                      rows={2}
                      disabled={sending || Boolean(session.grievance_id)}
                      value={composerText}
                      onChange={(e) => setComposerText(e.target.value)}
                      placeholder="Describe what happened in your own words (date, time, amount, location, or reply)..."
                      className="flex-1 resize-none rounded-2xl border border-[#e8e8ec] bg-white px-4 py-2.5 text-sm text-[#141414] outline-none focus:border-[#4f46e5]"
                    />
                    <button
                      type="submit"
                      disabled={sending || !composerText.trim() || Boolean(session.grievance_id)}
                      className="cipher-btn-primary inline-flex items-center justify-center rounded-2xl px-4 py-2.5 text-sm font-semibold disabled:opacity-50"
                    >
                      <Send className="h-4 w-4" />
                    </button>
                  </form>
                </div>
              </div>
            </div>

            {/* Right: Persistent Live Summary Panel (Desktop) */}
            <div className="hidden lg:col-span-5 lg:block">
              <LiveSummaryPanel
                session={session}
                onEditField={async (k, v) => {
                  setSession(await editDraftField(token, session.conversation_id, k, v));
                }}
                onUploadFile={async (f) => {
                  setSession(await uploadEvidenceFile(token, session.conversation_id, f));
                }}
                onRemoveEvidence={async (id) => {
                  setSession(await removeEvidenceFile(token, session.conversation_id, id));
                }}
                onOpenReview={() => setViewMode("review")}
              />
            </div>
          </div>
        )}
      </main>

      {/* Start New Grievance Confirmation Dialog */}
      {confirmNewOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="max-w-md rounded-3xl bg-white p-6 shadow-xl">
            <h3 className="font-display text-lg font-semibold text-[#141414]">
              Start a New Grievance?
            </h3>
            <p className="mt-2 text-sm text-[#4a4d57]">
              Your current draft ({session?.draft_id}) and uploaded evidence will be preserved safely in the database.
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setConfirmNewOpen(false)}
                className="rounded-xl border border-[#e8e8ec] px-4 py-2 text-xs font-medium"
              >
                Keep Current Draft
              </button>
              <button
                type="button"
                onClick={() => {
                  window.localStorage.removeItem(CONV_KEY);
                  setSession(null);
                  setViewMode("intake");
                  setConfirmNewOpen(false);
                }}
                className="cipher-btn-primary rounded-xl px-4 py-2 text-xs font-semibold"
              >
                Start New Grievance
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
