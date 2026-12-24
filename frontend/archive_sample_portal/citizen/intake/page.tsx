"use client";

import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import * as Tabs from "@radix-ui/react-tabs";
import {
  AlertTriangle,
  CheckCircle2,
  Edit3,
  FileText,
  Globe,
  Loader2,
  Mic,
  Paperclip,
  RefreshCw,
  Send,
  ShieldAlert,
  Sparkles,
  Trash2,
  Type,
  X,
} from "lucide-react";

import { CipherMark } from "../../../components/CipherMark";
import { DiagnosticsPanel } from "../../../components/DiagnosticsPanel";
import { VoiceRecorder } from "../../../components/VoiceRecorder";
import {
  createTestSession,
  fetchTestConfig,
  removeTestAttachment,
  resetTestSession,
  saveTestDraft,
  sendTestMessage,
  updateSessionLanguage,
  updateTestFields,
  uploadTestAttachment,
} from "../../../lib/api";
import {
  SAMPLE_SCENARIOS,
  SUPPORTED_LANGUAGES,
  type CipherLanguage,
} from "../../../lib/languages";
import type {
  TestExtractedFields,
  TestPortalConfig,
  TestSessionState,
} from "../../../lib/types";

const STAGES = [
  { id: "start", label: "1. Start" },
  { id: "describe", label: "2. Describe your concern" },
  { id: "details", label: "3. Additional details" },
  { id: "review", label: "4. Review" },
] as const;

export default function CitizenIntakePage() {
  const [config, setConfig] = useState<TestPortalConfig | null>(null);
  const [session, setSession] = useState<TestSessionState | null>(null);
  const [selectedLang, setSelectedLang] = useState<CipherLanguage>(SUPPORTED_LANGUAGES[0]);
  const [largeText, setLargeText] = useState(false);

  const [inputMode, setInputMode] = useState<"type" | "speak">("type");
  const [composerText, setComposerText] = useState("");
  const [sending, setSending] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [showReview, setShowReview] = useState(false);
  const [editingFields, setEditingFields] = useState(false);
  const [draftFields, setDraftFields] = useState<TestExtractedFields | null>(null);
  const [savingDraft, setSavingDraft] = useState(false);

  useEffect(() => {
    fetchTestConfig()
      .then(setConfig)
      .catch(() => {
        // Handled when session creation is attempted
      });
  }, []);

  const handleStartSession = async (lang: CipherLanguage) => {
    setErrorMsg(null);
    setSelectedLang(lang);
    try {
      const created = await createTestSession(lang.englishName, lang.code);
      setSession(created);
      setShowReview(false);
      setEditingFields(false);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not start test session.");
    }
  };

  const handleLanguageChange = async (code: string) => {
    const found = SUPPORTED_LANGUAGES.find((l) => l.code === code);
    if (!found) return;
    setSelectedLang(found);
    if (session) {
      try {
        const updated = await updateSessionLanguage(
          session.session_id,
          found.englishName,
          found.code
        );
        setSession(updated);
      } catch (err) {
        setErrorMsg(err instanceof Error ? err.message : "Failed to switch language.");
      }
    }
  };

  const handleSendText = async () => {
    if (!session) return;
    const clean = composerText.trim();
    if (!clean) return;
    setSending(true);
    setErrorMsg(null);
    try {
      const updated = await sendTestMessage(
        session.session_id,
        clean,
        "typed",
        selectedLang.code
      );
      setSession(updated);
      setComposerText("");
      if (updated.stage === "review") setShowReview(true);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to contact Sarvam LLM.");
    } finally {
      setSending(false);
    }
  };

  const handleConfirmTranscript = async (transcript: string, detectedLanguage: string) => {
    if (!session) return;
    setErrorMsg(null);
    const updated = await sendTestMessage(
      session.session_id,
      transcript,
      "voice_transcript",
      detectedLanguage
    );
    setSession(updated);
    if (updated.stage === "review") setShowReview(true);
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!session || !e.target.files?.length) return;
    const file = e.target.files[0];
    setUploading(true);
    setErrorMsg(null);
    try {
      const updated = await uploadTestAttachment(session.session_id, file);
      setSession(updated);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Attachment upload failed.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const handleRemoveAttachment = async (attachmentId: string) => {
    if (!session) return;
    try {
      const updated = await removeTestAttachment(session.session_id, attachmentId);
      setSession(updated);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not remove attachment.");
    }
  };

  const handleSaveEditedFields = async () => {
    if (!session || !draftFields) return;
    setErrorMsg(null);
    try {
      const updated = await updateTestFields(session.session_id, draftFields);
      setSession(updated);
      setEditingFields(false);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to save edited fields.");
    }
  };

  const handleSaveTestDraft = async () => {
    if (!session) return;
    setSavingDraft(true);
    setErrorMsg(null);
    try {
      const updated = await saveTestDraft(session.session_id);
      setSession(updated);
      setShowReview(true);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to save test draft.");
    } finally {
      setSavingDraft(false);
    }
  };

  const handleResetSession = async () => {
    if (session) {
      await resetTestSession(session.session_id).catch(() => {});
    }
    setSession(null);
    setComposerText("");
    setShowReview(false);
    setEditingFields(false);
    setDraftFields(null);
    setErrorMsg(null);
  };

  const activeStageIndex = !session
    ? 0
    : showReview || session.stage === "review" || session.stage === "saved"
    ? 3
    : session.stage === "details"
    ? 2
    : 1;

  const provenanceBadge = (key: string, value: string | null | undefined) => {
    const prov = session?.field_provenance?.[key];
    const label = value ? prov || "Extracted by AI" : "Not yet provided";
    const style =
      label === "Citizen provided"
        ? "bg-[#8CC152]/15 text-[#3B5E1A] border-[#8CC152]/40"
        : label === "Transcript derived"
        ? "bg-[#DDE3FF] text-[#1B1A33] border-[#A5B4FC]"
        : label === "Extracted by AI"
        ? "bg-[#FB923C]/15 text-[#9A3412] border-[#FB923C]/40"
        : "bg-[#F5F5F7] text-[#6B6E78] border-[#E8E8EC]";
    return (
      <span className={`inline-block rounded-full border px-2 py-0.5 text-[10px] font-medium ${style}`}>
        {label}
      </span>
    );
  };

  return (
    <div className={`min-h-screen cipher-ambient-bg ${largeText ? "text-[17px]" : "text-[15px]"}`}>
      {/* Persistent Top Header */}
      <header className="sticky top-0 z-30 border-b border-[#E8E8EC] bg-white/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-[1200px] flex-wrap items-center justify-between gap-3 px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-3">
            <CipherMark className="h-9 w-9 shrink-0" />
            <div>
              <div className="flex items-center gap-2">
                <span className="font-display text-lg font-medium tracking-tight text-[#1B1A33]">
                  CIPHER
                </span>
                <span className="hidden sm:inline text-[#C9CCE0]">|</span>
                <span className="hidden sm:inline text-sm text-[#4A4D57]">
                  Citizen Grievance Portal
                </span>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-[#FB923C]/50 bg-[#F97316]/10 px-3 py-1 text-xs font-semibold text-[#9A3412]">
              <AlertTriangle className="h-3.5 w-3.5 text-[#F97316]" />
              TEST ENVIRONMENT
            </span>

            <label className="sr-only" htmlFor="header-lang-select">
              Select language
            </label>
            <div className="inline-flex items-center gap-1.5 rounded-full border border-[#E8E8EC] bg-white px-3 py-1">
              <Globe className="h-3.5 w-3.5 text-[#4F46E5]" />
              <select
                id="header-lang-select"
                value={selectedLang.code}
                onChange={(e) => handleLanguageChange(e.target.value)}
                className="bg-transparent text-xs font-medium text-[#141414] focus:outline-none"
              >
                {SUPPORTED_LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.nativeLabel} ({l.englishName})
                  </option>
                ))}
              </select>
            </div>

            <button
              type="button"
              onClick={() => setLargeText((v) => !v)}
              aria-pressed={largeText}
              className="rounded-full border border-[#E8E8EC] bg-white px-3 py-1 text-xs font-medium text-[#4A4D57] hover:bg-[#F5F5F7] focus-visible:outline-2 focus-visible:outline-[#4F46E5]"
            >
              {largeText ? "A-" : "A+"} Text
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-[1200px] px-4 py-8 sm:px-6 space-y-8">
        {/* Safety & Testing-only Notice */}
        <div className="flex items-start gap-3 rounded-2xl border border-[#C9CCE0] bg-[#FFFFFF]/90 px-4 py-3 text-xs text-[#4A4D57] shadow-xs">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#F97316]" />
          <p>
            <strong className="text-[#1B1A33]">Testing environment — This is not an official grievance registration.</strong>{" "}
            Use fictional demonstration details only. Never enter real passwords, OTPs, UPI PINs, CVVs, or sensitive personal credentials.
          </p>
        </div>

        {/* SCREEN 1: Landing & 11-Language Selection */}
        {!session && (
          <motion.section
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35 }}
            className="mx-auto max-w-3xl text-center space-y-8 py-4"
          >
            <div className="space-y-4">
              <p className="inline-flex items-center gap-2 rounded-full border border-[#DDE3FF] bg-[#DDE3FF]/45 px-4 py-1 text-xs font-semibold tracking-widest text-[#1B1A33]">
                CIPHER CITIZEN INTAKE
              </p>
              <h1 className="font-display text-3xl sm:text-5xl font-normal tracking-tight text-[#141414] leading-tight">
                Tell us what happened. We&apos;re here to help.
              </h1>
              <p className="mx-auto max-w-2xl text-base text-[#4A4D57] leading-relaxed">
                Share the details of your concern in your preferred language. You can type or speak,
                and review your information before completing this test submission.
              </p>
            </div>

            <div className="rounded-[32px] border border-[#E8E8EC] bg-white p-6 sm:p-8 shadow-sm cipher-intake-wash text-left space-y-5">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <h2 className="font-display text-lg font-medium text-[#1B1A33]">
                    Choose your preferred language
                  </h2>
                  <p className="text-xs text-[#6B6E78]">
                    All instructions and AI responses will use your selected language.
                  </p>
                </div>
                <div className="h-6 w-6 rounded-full cipher-jaali-bg border border-[#DDE3FF]" aria-hidden="true" />
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3">
                {SUPPORTED_LANGUAGES.map((lang) => {
                  const active = selectedLang.code === lang.code;
                  return (
                    <button
                      key={lang.code}
                      type="button"
                      onClick={() => handleStartSession(lang)}
                      className={`group rounded-2xl border px-4 py-3 text-left transition-all focus-visible:outline-2 focus-visible:outline-[#4F46E5] ${
                        active
                          ? "border-[#4F46E5] bg-[#DDE3FF]/45 shadow-xs"
                          : "border-[#E8E8EC] bg-white hover:border-[#C9CCE0] hover:bg-[#FAFAFA]"
                      }`}
                    >
                      <div className="text-base font-medium text-[#141414]">{lang.nativeLabel}</div>
                      <div className="text-xs text-[#6B6E78]">{lang.englishName}</div>
                    </button>
                  );
                })}
              </div>
            </div>
          </motion.section>
        )}

        {/* SCREEN 2: Active Intake Workspace */}
        {session && (
          <div className="space-y-6">
            {/* 4-Stage Progress Indicator */}
            <nav aria-label="Intake progress" className="rounded-2xl border border-[#E8E8EC] bg-white p-3 sm:px-6">
              <ol className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                {STAGES.map((st, idx) => {
                  const done = idx < activeStageIndex;
                  const current = idx === activeStageIndex;
                  return (
                    <li
                      key={st.id}
                      className={`flex items-center gap-2 rounded-xl px-3 py-2 text-xs font-medium ${
                        current
                          ? "bg-[#1B1A33] text-white"
                          : done
                          ? "bg-[#DDE3FF]/60 text-[#1B1A33]"
                          : "bg-[#FAFAFA] text-[#6B6E78]"
                      }`}
                    >
                      <span>{st.label}</span>
                    </li>
                  );
                })}
              </ol>
            </nav>

            {errorMsg && (
              <div
                role="alert"
                className="flex items-center justify-between gap-3 rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
              >
                <span>{errorMsg}</span>
                <button type="button" onClick={() => setErrorMsg(null)} aria-label="Dismiss error">
                  <X className="h-4 w-4" />
                </button>
              </div>
            )}

            {/* Review Screen OR Two-Column Intake Workspace */}
            {showReview ? (
              <section className="rounded-[24px] border border-[#C9CCE0] bg-white p-6 sm:p-8 shadow-sm space-y-6">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E8E8EC] pb-4">
                  <div>
                    <h2 className="font-display text-2xl font-medium text-[#141414]">
                      Review your grievance information
                    </h2>
                    <p className="text-sm text-[#4A4D57]">
                      Testing environment — This is not an official grievance registration.
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => setShowReview(false)}
                      className="rounded-full border border-[#C9CCE0] px-4 py-2 text-xs font-medium text-[#1B1A33] hover:bg-[#F5F5F7]"
                    >
                      Return to conversation
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setDraftFields({ ...session.extracted_fields });
                        setEditingFields((v) => !v);
                      }}
                      className="inline-flex items-center gap-1.5 rounded-full border border-[#C9CCE0] px-4 py-2 text-xs font-medium text-[#1B1A33] hover:bg-[#F5F5F7]"
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                      {editingFields ? "Cancel editing" : "Edit fields"}
                    </button>
                  </div>
                </div>

                {session.test_reference_id && (
                  <div className="rounded-2xl border border-[#8CC152]/50 bg-[#8CC152]/10 p-5 space-y-1">
                    <div className="flex items-center gap-2 text-sm font-semibold text-[#2E4D12]">
                      <CheckCircle2 className="h-5 w-5 text-[#8CC152]" />
                      Your sample grievance has been saved in the testing environment.
                    </div>
                    <p className="text-xs text-[#4A4D57]">
                      Test Reference ID:{" "}
                      <strong className="font-mono-diag text-[#1B1A33]">{session.test_reference_id}</strong>{" "}
                      (Isolated test draft — not an official CIPHER grievance ID)
                    </p>
                  </div>
                )}

                {editingFields && draftFields ? (
                  <div className="grid gap-4 sm:grid-cols-2">
                    {(
                      [
                        ["citizen_name", "Citizen Name"],
                        ["email", "Email"],
                        ["incident_date", "Incident Date"],
                        ["incident_time", "Incident Time"],
                        ["incident_location", "Incident Location"],
                        ["area", "Area"],
                        ["city", "City"],
                        ["state", "State"],
                      ] as const
                    ).map(([key, label]) => (
                      <div key={key}>
                        <label className="mb-1 block text-xs font-medium text-[#4A4D57]">
                          {label}
                        </label>
                        <input
                          type="text"
                          value={draftFields[key] || ""}
                          onChange={(e) =>
                            setDraftFields({ ...draftFields, [key]: e.target.value || null })
                          }
                          className="w-full rounded-xl border border-[#E8E8EC] bg-[#FAFAFA] px-3 py-2 text-sm focus:border-[#4F46E5] focus:outline-none"
                        />
                      </div>
                    ))}
                    <div className="sm:col-span-2">
                      <label className="mb-1 block text-xs font-medium text-[#4A4D57]">
                        Complaint Description
                      </label>
                      <textarea
                        rows={3}
                        value={draftFields.complaint_description}
                        onChange={(e) =>
                          setDraftFields({ ...draftFields, complaint_description: e.target.value })
                        }
                        className="w-full rounded-xl border border-[#E8E8EC] bg-[#FAFAFA] p-3 text-sm focus:border-[#4F46E5] focus:outline-none"
                      />
                    </div>
                    <div className="sm:col-span-2">
                      <button
                        type="button"
                        onClick={handleSaveEditedFields}
                        className="cipher-btn-primary rounded-full px-6 py-2.5 text-sm font-medium"
                      >
                        Apply field edits
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="grid gap-6 md:grid-cols-2 text-sm">
                    <div className="space-y-2 rounded-2xl border border-[#E8E8EC] bg-[#FAFAFA] p-4">
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-[#6B6E78]">
                        1. Citizen Information
                      </h3>
                      <p>Name: <strong>{session.extracted_fields.citizen_name || "Not provided"}</strong></p>
                      <p>Email: <strong>{session.extracted_fields.email || "Not provided"}</strong></p>
                      <p>Preferred Language: <strong>{session.selected_language}</strong></p>
                    </div>
                    <div className="space-y-2 rounded-2xl border border-[#E8E8EC] bg-[#FAFAFA] p-4">
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-[#6B6E78]">
                        2. Incident Details
                      </h3>
                      <p>Date: <strong>{session.extracted_fields.incident_date || "Not specified"}</strong></p>
                      <p>Time: <strong>{session.extracted_fields.incident_time || "Not specified"}</strong></p>
                      <p>
                        Location:{" "}
                        <strong>
                          {[
                            session.extracted_fields.incident_location,
                            session.extracted_fields.area,
                            session.extracted_fields.city,
                            session.extracted_fields.state,
                          ]
                            .filter(Boolean)
                            .join(", ") || "Not specified"}
                        </strong>
                      </p>
                    </div>
                    <div className="md:col-span-2 space-y-2 rounded-2xl border border-[#E8E8EC] bg-[#FAFAFA] p-4">
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-[#6B6E78]">
                        3. Complaint Description &amp; Classification Proposal
                      </h3>
                      <p className="text-[#141414]">
                        {session.extracted_fields.complaint_description || "No description extracted yet."}
                      </p>
                      <p className="text-xs text-[#4A4D57]">
                        Classification:{" "}
                        {session.taxonomy_configured
                          ? `${session.classification_proposal.domain_id || "—"} / ${
                              session.classification_proposal.group_id || "—"
                            }`
                          : "Awaiting classification configuration"}
                      </p>
                    </div>
                  </div>
                )}

                <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-[#E8E8EC]">
                  <button
                    type="button"
                    disabled={savingDraft}
                    onClick={handleSaveTestDraft}
                    className="cipher-btn-primary inline-flex items-center gap-2 rounded-full px-6 py-3 text-sm font-medium disabled:opacity-50"
                  >
                    {savingDraft && <Loader2 className="h-4 w-4 animate-spin" />}
                    Save Test Draft
                  </button>
                  <button
                    type="button"
                    onClick={handleResetSession}
                    className="inline-flex items-center gap-2 rounded-full border border-[#C9CCE0] bg-white px-5 py-3 text-sm font-medium text-[#1B1A33] hover:bg-[#F5F5F7]"
                  >
                    <RefreshCw className="h-4 w-4" />
                    Reset Test Session
                  </button>
                </div>
              </section>
            ) : (
              <div className="grid gap-6 lg:grid-cols-12 items-start">
                {/* LEFT CARD — Conversation & Attachments */}
                <section className="lg:col-span-7 rounded-[24px] border border-[#E8E8EC] bg-white p-5 sm:p-7 shadow-sm cipher-intake-wash space-y-6">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <h2 className="font-display text-2xl font-normal text-[#141414]">
                        Let&apos;s understand your concern
                      </h2>
                      <p className="mt-1 text-sm text-[#4A4D57]">
                        You can describe your concern in your own words. We may ask a few questions to understand the details clearly.
                      </p>
                    </div>

                    {/* Sample Scenario Loader */}
                    <select
                      aria-label="Load sample test scenario"
                      defaultValue=""
                      onChange={(e) => {
                        const found = SAMPLE_SCENARIOS.find((s) => s.id === e.target.value);
                        if (found) {
                          setInputMode("type");
                          setComposerText(found.narrative);
                        }
                      }}
                      className="rounded-full border border-[#C9CCE0] bg-white px-3.5 py-1.5 text-xs font-medium text-[#1B1A33] focus:outline-none focus:ring-2 focus:ring-[#4F46E5]/30"
                    >
                      <option value="" disabled>
                        Load sample scenario...
                      </option>
                      {SAMPLE_SCENARIOS.map((sc) => (
                        <option key={sc.id} value={sc.id}>
                          {sc.title}
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* Conversation Thread */}
                  <div className="space-y-3 max-h-[340px] overflow-y-auto pr-1">
                    {session.messages.length === 0 ? (
                      <div className="rounded-2xl border border-dashed border-[#C9CCE0] bg-white/70 p-4 text-sm text-[#6B6E78]">
                        Start by typing your concern below or switching to voice input.
                      </div>
                    ) : (
                      session.messages.map((m) => (
                        <div
                          key={m.id}
                          className={`flex ${m.role === "citizen" ? "justify-end" : "justify-start"}`}
                        >
                          <div
                            className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm whitespace-pre-wrap ${
                              m.role === "citizen"
                                ? "bg-[#1B1A33] text-white"
                                : "border border-[#E8E8EC] bg-white text-[#141414] shadow-2xs"
                            }`}
                          >
                            {m.text}
                          </div>
                        </div>
                      ))
                    )}
                  </div>

                  {/* Radix UI Tabs: Type vs Speak */}
                  <Tabs.Root
                    value={inputMode}
                    onValueChange={(v) => setInputMode(v as "type" | "speak")}
                    className="space-y-4"
                  >
                    <Tabs.List className="inline-flex rounded-full border border-[#E8E8EC] bg-[#F5F5F7] p-1">
                      <Tabs.Trigger
                        value="type"
                        className="inline-flex items-center gap-2 rounded-full px-4 py-1.5 text-xs font-medium transition-colors data-[state=active]:bg-white data-[state=active]:text-[#1B1A33] data-[state=active]:shadow-2xs text-[#6B6E78]"
                      >
                        <Type className="h-3.5 w-3.5" />
                        Type your grievance
                      </Tabs.Trigger>
                      <Tabs.Trigger
                        value="speak"
                        className="inline-flex items-center gap-2 rounded-full px-4 py-1.5 text-xs font-medium transition-colors data-[state=active]:bg-white data-[state=active]:text-[#1B1A33] data-[state=active]:shadow-2xs text-[#6B6E78]"
                      >
                        <Mic className="h-3.5 w-3.5" />
                        Speak your grievance
                      </Tabs.Trigger>
                    </Tabs.List>

                    <Tabs.Content value="type" className="space-y-3">
                      <textarea
                        rows={4}
                        maxLength={4000}
                        value={composerText}
                        onChange={(e) => setComposerText(e.target.value)}
                        placeholder="Describe what happened..."
                        className="w-full rounded-xl border border-[#E8E8EC] bg-white p-3.5 text-sm text-[#141414] placeholder:text-[#6B6E78] focus:border-[#4F46E5] focus:outline-none focus:ring-2 focus:ring-[#4F46E5]/20"
                      />
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono-diag text-xs text-[#6B6E78]">
                          {composerText.length} / 4000
                        </span>
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => setComposerText("")}
                            disabled={!composerText || sending}
                            className="rounded-full border border-[#E8E8EC] bg-white px-4 py-2 text-xs font-medium text-[#4A4D57] hover:bg-[#F5F5F7] disabled:opacity-40"
                          >
                            Clear
                          </button>
                          <button
                            type="button"
                            disabled={sending || !composerText.trim()}
                            onClick={handleSendText}
                            className="cipher-btn-primary inline-flex items-center gap-2 rounded-full px-5 py-2 text-sm font-medium disabled:opacity-50"
                          >
                            {sending ? (
                              <Loader2 className="h-4 w-4 animate-spin" />
                            ) : (
                              <Send className="h-4 w-4" />
                            )}
                            {sending ? "Processing with Sarvam AI..." : "Send"}
                          </button>
                        </div>
                      </div>
                    </Tabs.Content>

                    <Tabs.Content value="speak">
                      <VoiceRecorder
                        sessionId={session.session_id}
                        selectedLanguageCode={selectedLang.code}
                        onConfirmTranscript={handleConfirmTranscript}
                      />
                    </Tabs.Content>
                  </Tabs.Root>

                  {/* Attachments (Isolated Local Staging) */}
                  <div className="border-t border-[#E8E8EC] pt-5 space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-medium text-[#141414]">
                          Supporting attachments (locally staged for testing)
                        </h3>
                        <p className="text-xs text-[#6B6E78]">
                          JPG, PNG, PDF, MP3/WAV, MP4, DOC/DOCX (max 15 MB)
                        </p>
                      </div>
                      <label className="cursor-pointer inline-flex items-center gap-2 rounded-full border border-[#C9CCE0] bg-white px-4 py-2 text-xs font-medium text-[#1B1A33] hover:bg-[#F5F5F7]">
                        {uploading ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <Paperclip className="h-3.5 w-3.5 text-[#4F46E5]" />
                        )}
                        Attach file
                        <input
                          type="file"
                          accept=".jpg,.jpeg,.png,.pdf,.mp3,.wav,.mp4,.doc,.docx"
                          onChange={handleFileUpload}
                          className="sr-only"
                        />
                      </label>
                    </div>

                    {session.attachments.length > 0 && (
                      <ul className="space-y-2">
                        {session.attachments.map((att) => (
                          <li
                            key={att.attachment_id}
                            className="flex items-center justify-between gap-2 rounded-xl border border-[#E8E8EC] bg-white px-3.5 py-2 text-xs"
                          >
                            <div className="flex items-center gap-2 min-w-0">
                              <FileText className="h-4 w-4 shrink-0 text-[#4F46E5]" />
                              <span className="truncate font-medium text-[#141414]">
                                {att.filename}
                              </span>
                              <span className="text-[#6B6E78] shrink-0">
                                ({Math.max(1, Math.round(att.size_bytes / 1024))} KB)
                              </span>
                              <span className="rounded-full bg-[#DDE3FF] px-2 py-0.5 text-[10px] text-[#1B1A33]">
                                Locally staged
                              </span>
                            </div>
                            <button
                              type="button"
                              onClick={() => handleRemoveAttachment(att.attachment_id)}
                              aria-label={`Remove ${att.filename}`}
                              className="text-[#6B6E78] hover:text-red-600"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </section>

                {/* RIGHT CARD — What CIPHER has understood */}
                <aside className="lg:col-span-5 rounded-[24px] border border-[#E8E8EC] bg-white p-5 sm:p-6 shadow-sm space-y-5">
                  <div className="flex items-center justify-between gap-2 border-b border-[#E8E8EC] pb-3.5">
                    <div>
                      <h2 className="font-display text-lg font-medium text-[#1B1A33]">
                        What CIPHER has understood
                      </h2>
                      <p className="inline-flex items-center gap-1 text-[11px] text-[#9A3412]">
                        <Sparkles className="h-3 w-3 text-[#F97316]" />
                        AI extracted — citizen review required
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setShowReview(true)}
                      className="rounded-full border border-[#C9CCE0] px-3.5 py-1.5 text-xs font-medium text-[#1B1A33] hover:bg-[#F5F5F7]"
                    >
                      Review &amp; Save
                    </button>
                  </div>

                  {/* Citizen Info */}
                  <div className="space-y-2">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[#6B6E78]">
                      Citizen information
                    </h3>
                    <div className="space-y-1.5 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[#4A4D57]">Name: {session.extracted_fields.citizen_name || "—"}</span>
                        {provenanceBadge("citizen_name", session.extracted_fields.citizen_name)}
                      </div>
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[#4A4D57]">Language: {session.selected_language}</span>
                        <span className="rounded-full border border-[#8CC152]/40 bg-[#8CC152]/15 px-2 py-0.5 text-[10px] text-[#3B5E1A]">
                          Citizen provided
                        </span>
                      </div>
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[#4A4D57]">Email: {session.extracted_fields.email || "—"}</span>
                        {provenanceBadge("email", session.extracted_fields.email)}
                      </div>
                    </div>
                  </div>

                  {/* Incident Info */}
                  <div className="space-y-2 border-t border-[#E8E8EC] pt-4">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[#6B6E78]">
                      Incident information
                    </h3>
                    <div className="space-y-2 text-xs">
                      <div>
                        <div className="flex items-center justify-between gap-2 mb-0.5">
                          <span className="font-medium text-[#4A4D57]">Description</span>
                          {provenanceBadge(
                            "complaint_description",
                            session.extracted_fields.complaint_description
                          )}
                        </div>
                        <p className="rounded-xl bg-[#FAFAFA] p-2.5 text-[#141414]">
                          {session.extracted_fields.complaint_description || "Not yet provided"}
                        </p>
                      </div>
                      {(
                        [
                          ["incident_date", "Date", session.extracted_fields.incident_date],
                          ["incident_time", "Time", session.extracted_fields.incident_time],
                          ["incident_location", "Location", session.extracted_fields.incident_location],
                          ["city", "Area / City", session.extracted_fields.city || session.extracted_fields.area],
                          ["state", "State", session.extracted_fields.state],
                        ] as const
                      ).map(([k, lbl, val]) => (
                        <div key={k} className="flex items-center justify-between gap-2">
                          <span className="text-[#4A4D57]">
                            {lbl}: <strong className="text-[#141414]">{val || "—"}</strong>
                          </span>
                          {provenanceBadge(k, val)}
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Classification Proposal */}
                  <div className="space-y-1.5 border-t border-[#E8E8EC] pt-4 text-xs">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[#6B6E78]">
                      Classification proposal
                    </h3>
                    {session.taxonomy_configured ? (
                      <p className="text-[#141414]">
                        {session.classification_proposal.domain_id || "—"} →{" "}
                        {session.classification_proposal.group_id || "—"} →{" "}
                        {session.classification_proposal.subgroup_id || "Pending"}
                      </p>
                    ) : (
                      <p className="rounded-xl border border-[#E8E8EC] bg-[#FAFAFA] px-3 py-2 text-[#6B6E78]">
                        Awaiting classification configuration
                      </p>
                    )}
                  </div>

                  {/* Missing Fields */}
                  <div className="space-y-1.5 border-t border-[#E8E8EC] pt-4 text-xs">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[#6B6E78]">
                      Information still needed
                    </h3>
                    {session.missing_fields.length > 0 ? (
                      <div className="flex flex-wrap gap-1.5">
                        {session.missing_fields.map((mf) => (
                          <span
                            key={mf}
                            className="rounded-full border border-[#E8E8EC] bg-[#F5F5F7] px-2.5 py-0.5 text-[11px] text-[#4A4D57] break-all max-w-full"
                          >
                            {mf}
                          </span>
                        ))}
                      </div>
                    ) : (
                      <p className="text-[#6B6E78]">No missing fields flagged.</p>
                    )}
                  </div>

                  <div className="border-t border-[#E8E8EC] pt-3 flex justify-end">
                    <button
                      type="button"
                      onClick={handleResetSession}
                      className="inline-flex items-center gap-1.5 text-xs font-medium text-[#6B6E78] hover:text-[#1B1A33]"
                    >
                      <RefreshCw className="h-3.5 w-3.5" />
                      Reset Test Session
                    </button>
                  </div>
                </aside>
              </div>
            )}
          </div>
        )}

        {/* Collapsible Developer & Sarvam Diagnostics Panel */}
        <DiagnosticsPanel config={config} session={session} />
      </main>
    </div>
  );
}
