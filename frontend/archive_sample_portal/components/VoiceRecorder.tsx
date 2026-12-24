"use client";

import React, { useEffect, useRef, useState } from "react";
import { Check, Loader2, Mic, RotateCcw, Square, Send } from "lucide-react";
import { transcribeAudio } from "../lib/api";
import type { TestSessionState } from "../lib/types";

type VoiceStatus =
  | "Ready to record"
  | "Recording..."
  | "Transcribing with Sarvam AI..."
  | "Transcript ready"
  | "Please review your transcript";

interface VoiceRecorderProps {
  sessionId: string;
  selectedLanguageCode: string;
  disabled?: boolean;
  onSessionRefresh?: (updated?: TestSessionState) => void;
  onConfirmTranscript: (transcript: string, detectedLanguage: string) => Promise<void>;
}

export function VoiceRecorder({
  sessionId,
  selectedLanguageCode,
  disabled = false,
  onConfirmTranscript,
}: VoiceRecorderProps) {
  const [status, setStatus] = useState<VoiceStatus>("Ready to record");
  const [durationSec, setDurationSec] = useState(0);
  const [audioBlob, setAudioBlob] = useState<Blob | null>(null);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [transcript, setTranscript] = useState("");
  const [detectedLang, setDetectedLang] = useState("");
  const [sttRequestId, setSttRequestId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
      if (audioUrl) URL.revokeObjectURL(audioUrl);
    };
  }, [audioUrl]);

  const startRecording = async () => {
    setError(null);
    if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      setError("Audio recording is not supported in this browser.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      recorder.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        if (blob.size === 0) {
          setError("Recorded audio was empty. Please try again.");
          setStatus("Ready to record");
          return;
        }
        if (audioUrl) URL.revokeObjectURL(audioUrl);
        setAudioBlob(blob);
        setAudioUrl(URL.createObjectURL(blob));
        setStatus("Ready to record");
      };
      mediaRecorderRef.current = recorder;
      recorder.start();
      setDurationSec(0);
      setTranscript("");
      setStatus("Recording...");
      timerRef.current = setInterval(() => {
        setDurationSec((prev) => prev + 1);
      }, 1000);
    } catch {
      setError("Microphone permission was denied or no microphone is available.");
    }
  };

  const stopRecording = () => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    mediaRecorderRef.current?.stop();
  };

  const handleTranscribe = async () => {
    if (!audioBlob) return;
    setError(null);
    setStatus("Transcribing with Sarvam AI...");
    try {
      const res = await transcribeAudio(sessionId, audioBlob, selectedLanguageCode || "unknown");
      setTranscript(res.result.transcript || "");
      setDetectedLang(res.result.language_code || "unknown");
      setSttRequestId(res.result.request_id || "");
      setStatus("Please review your transcript");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sarvam STT failed.");
      setStatus("Ready to record");
    }
  };

  const handleConfirm = async () => {
    const clean = transcript.trim();
    if (!clean) {
      setError("Transcript is empty. Please edit or re-record.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await onConfirmTranscript(clean, detectedLang);
      setAudioBlob(null);
      if (audioUrl) URL.revokeObjectURL(audioUrl);
      setAudioUrl(null);
      setTranscript("");
      setSttRequestId("");
      setStatus("Ready to record");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit transcript.");
    } finally {
      setSubmitting(false);
    }
  };

  const formatDuration = (sec: number) => {
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  };

  return (
    <div className="rounded-2xl border border-[#E8E8EC] bg-[#FAFAFA] p-4 sm:p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="inline-flex items-center gap-2 text-sm font-medium text-[#141414]">
          <span
            className={`h-2.5 w-2.5 rounded-full ${
              status === "Recording..."
                ? "bg-[#F97316] animate-pulse"
                : status === "Transcribing with Sarvam AI..."
                ? "bg-[#4F46E5] animate-pulse"
                : "bg-[#8CC152]"
            }`}
          />
          {status}
        </span>
        <span className="font-mono-diag text-xs text-[#6B6E78]">
          {formatDuration(durationSec)}
        </span>
      </div>

      {/* Animated waveform while recording */}
      {status === "Recording..." && (
        <div
          className="flex h-10 items-center justify-center gap-1 rounded-xl bg-white border border-[#E8E8EC] px-4"
          aria-hidden="true"
        >
          {Array.from({ length: 18 }).map((_, i) => (
            <span
              key={i}
              className="w-1 rounded-full bg-[#4F46E5]/70 animate-pulse"
              style={{
                height: `${28 + ((i * 19) % 55)}%`,
                animationDelay: `${i * 75}ms`,
              }}
            />
          ))}
        </div>
      )}

      {/* Primary recording controls */}
      <div className="flex flex-wrap items-center gap-3">
        {status !== "Recording..." ? (
          <button
            type="button"
            disabled={disabled || status === "Transcribing with Sarvam AI..."}
            onClick={startRecording}
            className="cipher-btn-primary inline-flex items-center gap-2 rounded-full px-5 py-2.5 text-sm font-medium disabled:opacity-50"
          >
            <Mic className="h-4 w-4" />
            Start recording
          </button>
        ) : (
          <button
            type="button"
            onClick={stopRecording}
            className="inline-flex items-center gap-2 rounded-full bg-[#F97316] px-5 py-2.5 text-sm font-medium text-white hover:bg-[#EA580C] focus-visible:outline-2 focus-visible:outline-[#4F46E5]"
          >
            <Square className="h-4 w-4" />
            Stop recording
          </button>
        )}

        {audioBlob && status !== "Recording..." && (
          <button
            type="button"
            disabled={status === "Transcribing with Sarvam AI..."}
            onClick={handleTranscribe}
            className="inline-flex items-center gap-2 rounded-full border border-[#C9CCE0] bg-white px-5 py-2.5 text-sm font-medium text-[#1B1A33] hover:bg-[#F5F5F7] disabled:opacity-50"
          >
            {status === "Transcribing with Sarvam AI..." ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Check className="h-4 w-4 text-[#4F46E5]" />
            )}
            Submit recording for transcription
          </button>
        )}
      </div>

      {/* Audio playback */}
      {audioUrl && (
        <div className="rounded-xl border border-[#E8E8EC] bg-white p-3">
          <p className="mb-1.5 text-xs font-medium text-[#4A4D57]">
            Recorded audio preview (preserved in test session)
          </p>
          <audio controls src={audioUrl} className="w-full h-9" />
        </div>
      )}

      {/* Editable transcript review */}
      {(status === "Transcript ready" || status === "Please review your transcript") && (
        <div className="space-y-3 rounded-xl border border-[#C9CCE0] bg-white p-4">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#4A4D57]">
            <span>
              Detected language:{" "}
              <strong className="font-mono-diag text-[#1B1A33]">{detectedLang || "unknown"}</strong>
            </span>
            {sttRequestId && (
              <span className="font-mono-diag text-[#6B6E78]">STT ID: {sttRequestId}</span>
            )}
          </div>
          <label className="block text-xs font-medium text-[#4A4D57]" htmlFor="voice-transcript-edit">
            Review or edit transcript before sending to CIPHER AI:
          </label>
          <textarea
            id="voice-transcript-edit"
            rows={3}
            value={transcript}
            onChange={(e) => setTranscript(e.target.value)}
            className="w-full rounded-xl border border-[#E8E8EC] bg-[#FAFAFA] p-3 text-sm text-[#141414] focus:border-[#4F46E5] focus:outline-none focus:ring-2 focus:ring-[#4F46E5]/20"
          />
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={submitting || !transcript.trim()}
              onClick={handleConfirm}
              className="cipher-btn-primary inline-flex items-center gap-2 rounded-full px-5 py-2 text-sm font-medium disabled:opacity-50"
            >
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
              Confirm & send transcript
            </button>
            <button
              type="button"
              onClick={() => {
                setTranscript("");
                setStatus("Ready to record");
              }}
              className="inline-flex items-center gap-1.5 rounded-full border border-[#E8E8EC] px-4 py-2 text-xs font-medium text-[#4A4D57] hover:bg-[#F5F5F7]"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Discard transcript
            </button>
          </div>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700"
        >
          {error}
        </div>
      )}
    </div>
  );
}
