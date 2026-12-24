"use client";

import React, { useRef, useState } from "react";
import { AlertCircle, Check, Mic, Send, Square, X } from "lucide-react";
import type { VoiceTranscriptionResponse } from "@/lib/types";

interface VoiceRecorderProps {
  disabled?: boolean;
  onTranscribeAudio: (blob: Blob, filename: string) => Promise<VoiceTranscriptionResponse>;
  onSubmitTranscript: (payload: {
    text: string;
    rawTranscript: string;
    correctedTranscript: string;
    transcriptionLanguage: string;
    provider: string;
    requestId: string;
    audioEvidenceId: string;
  }) => Promise<void>;
}

export function VoiceRecorder({
  disabled,
  onTranscribeAudio,
  onSubmitTranscript,
}: VoiceRecorderProps) {
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [pendingReview, setPendingReview] = useState<VoiceTranscriptionResponse | null>(null);
  const [editedText, setEditedText] = useState("");
  const [error, setError] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);

  async function startRecording() {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        setTranscribing(true);
        try {
          const res = await onTranscribeAudio(blob, "citizen_voice.webm");
          setPendingReview(res);
          setEditedText(res.raw_transcript);
        } catch (err) {
          setError(err instanceof Error ? err.message : "Voice transcription failed.");
        } finally {
          setTranscribing(false);
        }
      };
      mediaRecorderRef.current = recorder;
      recorder.start();
      setRecording(true);
    } catch {
      setError("Microphone access was denied or is unavailable in this browser.");
    }
  }

  function stopRecording() {
    if (mediaRecorderRef.current && recording) {
      mediaRecorderRef.current.stop();
      setRecording(false);
    }
  }

  async function handleConfirmTranscript() {
    if (!pendingReview || !editedText.trim()) return;
    await onSubmitTranscript({
      text: editedText.trim(),
      rawTranscript: pendingReview.raw_transcript,
      correctedTranscript: editedText.trim(),
      transcriptionLanguage: pendingReview.detected_language,
      provider: pendingReview.provider,
      requestId: pendingReview.request_id,
      audioEvidenceId: pendingReview.audio_evidence_id,
    });
    setPendingReview(null);
    setEditedText("");
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2">
        {!recording ? (
          <button
            type="button"
            disabled={disabled || transcribing}
            onClick={startRecording}
            title="Record voice complaint"
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#e8e8ec] bg-[#fafafa] px-3 py-2 text-xs font-medium text-[#141414] transition hover:border-[#4f46e5] disabled:opacity-50"
          >
            <Mic className="h-4 w-4 text-[#f97316]" />
            {transcribing ? "Transcribing..." : "Record Voice"}
          </button>
        ) : (
          <button
            type="button"
            onClick={stopRecording}
            className="inline-flex items-center gap-1.5 rounded-xl bg-red-600 px-3 py-2 text-xs font-semibold text-white"
          >
            <Square className="h-3.5 w-3.5" />
            Stop Recording
          </button>
        )}
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {pendingReview && (
        <div className="rounded-2xl border border-[#c9cce0] bg-[#f8f9ff] p-3.5">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="font-semibold text-[#1b1a33]">
              Review Voice Transcript ({pendingReview.provider})
            </span>
            <span className="text-[#6b6e78]">
              Lang: {pendingReview.detected_language} | Req: {pendingReview.request_id}
            </span>
          </div>
          {pendingReview.uncertain && (
            <p className="mb-2 rounded-lg bg-amber-50 px-2.5 py-1.5 text-[11px] text-amber-800">
              Transcription confidence is uncertain. Please verify or edit the text below before sending.
            </p>
          )}
          <textarea
            rows={2}
            value={editedText}
            onChange={(e) => setEditedText(e.target.value)}
            className="w-full rounded-xl border border-[#e8e8ec] bg-white p-2.5 text-sm text-[#141414]"
          />
          <div className="mt-2 flex items-center justify-end gap-2">
            <button
              type="button"
              onClick={() => {
                setPendingReview(null);
                setEditedText("");
              }}
              className="inline-flex items-center gap-1 rounded-lg border border-[#e8e8ec] bg-white px-2.5 py-1.5 text-xs text-[#4a4d57]"
            >
              <X className="h-3.5 w-3.5" />
              Discard
            </button>
            <button
              type="button"
              onClick={handleConfirmTranscript}
              disabled={!editedText.trim()}
              className="cipher-btn-primary inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-semibold"
            >
              <Check className="h-3.5 w-3.5" />
              <Send className="h-3 w-3" />
              Use Transcript
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
