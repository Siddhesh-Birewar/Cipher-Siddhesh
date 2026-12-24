"use client";

import React, { useState } from "react";
import * as Collapsible from "@radix-ui/react-collapsible";
import { Activity, ChevronDown, Loader2, Terminal } from "lucide-react";
import { testSarvamConnection } from "../lib/api";
import type { TestPortalConfig, TestSessionState } from "../lib/types";

interface DiagnosticsPanelProps {
  config: TestPortalConfig | null;
  session: TestSessionState | null;
}

export function DiagnosticsPanel({ config, session }: DiagnosticsPanelProps) {
  const [open, setOpen] = useState(false);
  const [testing, setTesting] = useState(false);
  const [probeResult, setProbeResult] = useState<{
    llm: Record<string, unknown>;
    stt: Record<string, unknown>;
  } | null>(null);
  const [probeError, setProbeError] = useState<string | null>(null);

  const handleTestSarvam = async () => {
    setTesting(true);
    setProbeError(null);
    try {
      const res = await testSarvamConnection();
      setProbeResult(res);
    } catch (err) {
      setProbeError(err instanceof Error ? err.message : "Failed to test Sarvam connection.");
    } finally {
      setTesting(false);
    }
  };

  const sttDiag = session?.last_stt_diag || probeResult?.stt || null;
  const llmDiag = session?.last_llm_diag || probeResult?.llm || null;

  return (
    <Collapsible.Root
      open={open}
      onOpenChange={setOpen}
      className="rounded-2xl border border-[#C9CCE0] bg-[#FFFFFF]/90 shadow-sm"
    >
      <Collapsible.Trigger asChild>
        <button
          type="button"
          className="flex w-full items-center justify-between px-5 py-3.5 text-left hover:bg-[#FAFAFA] rounded-2xl focus-visible:outline-2 focus-visible:outline-[#4F46E5]"
        >
          <span className="inline-flex items-center gap-2.5 text-sm font-medium text-[#1B1A33]">
            <Terminal className="h-4 w-4 text-[#4F46E5]" />
            Developer &amp; Sarvam API Diagnostics
            <span className="rounded-full bg-[#DDE3FF] px-2.5 py-0.5 font-mono-diag text-[11px] text-[#1B1A33]">
              DEV ONLY
            </span>
          </span>
          <ChevronDown
            className={`h-4 w-4 text-[#6B6E78] transition-transform ${open ? "rotate-180" : ""}`}
          />
        </button>
      </Collapsible.Trigger>

      <Collapsible.Content className="border-t border-[#E8E8EC] p-5 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <span className="rounded-full border border-[#E8E8EC] bg-[#FAFAFA] px-3 py-1 font-mono-diag">
              STT: {config?.stt_configured ? "Configured" : "Missing"} ({config?.stt_model || "—"})
            </span>
            <span className="rounded-full border border-[#E8E8EC] bg-[#FAFAFA] px-3 py-1 font-mono-diag">
              LLM: {config?.llm_configured ? "Configured" : "Missing"} ({config?.llm_model || "—"} /{" "}
              {config?.llm_api_version || "—"})
            </span>
          </div>
          <button
            type="button"
            disabled={testing}
            onClick={handleTestSarvam}
            className="inline-flex items-center gap-2 rounded-full border border-[#C9CCE0] bg-white px-4 py-1.5 text-xs font-medium text-[#1B1A33] hover:bg-[#F5F5F7] disabled:opacity-50"
          >
            {testing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Activity className="h-3.5 w-3.5 text-[#4F46E5]" />}
            Test Sarvam Connection
          </button>
        </div>

        {probeError && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 font-mono-diag">
            {probeError}
          </div>
        )}

        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-xl border border-[#E8E8EC] bg-[#FAFAFA] p-3.5">
            <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-[#4A4D57]">
              STT Execution Details
            </h4>
            <pre className="font-mono-diag text-[11px] leading-relaxed text-[#141414] overflow-x-auto">
              {sttDiag ? JSON.stringify(sttDiag, null, 2) : "No STT call recorded yet."}
            </pre>
          </div>
          <div className="rounded-xl border border-[#E8E8EC] bg-[#FAFAFA] p-3.5">
            <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-[#4A4D57]">
              LLM Execution Details
            </h4>
            <pre className="font-mono-diag text-[11px] leading-relaxed text-[#141414] overflow-x-auto">
              {llmDiag ? JSON.stringify(llmDiag, null, 2) : "No LLM call recorded yet."}
            </pre>
          </div>
        </div>

        <div className="rounded-xl border border-[#E8E8EC] bg-[#FAFAFA] p-3.5">
          <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-[#4A4D57]">
            Conversation Event Timeline
          </h4>
          {session?.events?.length ? (
            <ul className="space-y-1 font-mono-diag text-[11px] text-[#4A4D57] max-h-44 overflow-y-auto">
              {session.events.map((ev, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="text-[#6B6E78] shrink-0">
                    {new Date(ev.timestamp).toLocaleTimeString()}
                  </span>
                  <span>—</span>
                  <span className={ev.kind === "error" ? "text-red-600" : "text-[#141414]"}>
                    {ev.label}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="font-mono-diag text-[11px] text-[#6B6E78]">No session events yet.</p>
          )}
        </div>
      </Collapsible.Content>
    </Collapsible.Root>
  );
}
