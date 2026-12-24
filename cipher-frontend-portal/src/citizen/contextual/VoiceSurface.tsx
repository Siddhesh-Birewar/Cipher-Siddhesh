import React, { useCallback, useEffect, useRef, useState } from 'react';
import { motion } from 'motion/react';
import {
  AlertCircle,
  CheckCircle2,
  Mic,
  Pause,
  Play,
  RotateCcw,
  Square,
  Trash2,
} from 'lucide-react';
import { UI_COPY } from '../../data/translations';
import { LanguageCode } from '../../types/cipher';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { Button } from '../components/ui/Button';
import { Checkbox } from '../components/ui/FormFields';
import { StatusIndicator } from '../components/ui/StatusIndicator';
import { InlineNotice } from '../components/ui/Surface';
import {
  CITIZEN_EASE_OUT,
  useCitizenReducedMotion,
} from '../components/motion/motionTokens';
import { useAudioRecorder } from '../hooks/useAudioRecorder';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { useCitizenDraft } from '../state/CitizenDraftContext';
import { VoiceSphere, VoiceSphereState } from './VoiceSphere';

interface VoiceSurfaceProps {
  language: LanguageCode;
  onChangeLanguage: (lang: LanguageCode) => void;
  onClose: () => void;
}

interface WorkspaceBounds {
  left: number;
  top: number;
  width: number;
  height: number;
}

function measureAvailableConversationBounds(): WorkspaceBounds | null {
  if (typeof window === 'undefined') return null;

  const mainEl = document.getElementById('citizen-main-content');
  const colEl =
    (mainEl?.firstElementChild instanceof HTMLElement
      ? mainEl.firstElementChild
      : mainEl) ?? null;

  const colRect = colEl?.getBoundingClientRect();
  const viewportHeight = window.visualViewport?.height ?? window.innerHeight;
  const viewportTop = window.visualViewport?.offsetTop ?? 0;

  const left = colRect ? Math.max(0, colRect.left) : 0;
  const width = colRect ? Math.max(240, colRect.width) : window.innerWidth;
  const top = colRect ? Math.max(viewportTop, colRect.top) : viewportTop + 56;

  // Keep the orb and floating controls strictly above the existing chat composer
  const composerInput = document.getElementById('citizen-unified-composer');
  const composerForm = composerInput?.closest('form');
  const composerRect = composerForm?.getBoundingClientRect();

  const bottomLimit =
    composerRect && composerRect.top > top + 180
      ? Math.min(viewportTop + viewportHeight, composerRect.top - 12)
      : Math.max(top + 200, viewportTop + viewportHeight - 104);

  return {
    left,
    top,
    width,
    height: Math.max(180, bottomLimit - top),
  };
}

/**
 * CIPHER Living Pearl Voice Mode.
 * Non-modal floating experience positioned dynamically within the available conversation space
 * above the chat composer. Zero interaction-blocking backdrop; sidebar, top navigation,
 * conversation history, and composer remain fully interactive at original brightness.
 */
export const VoiceSurface: React.FC<VoiceSurfaceProps> = ({
  language,
  onClose,
}) => {
  const uiCopy = UI_COPY[language];
  const copy = CITIZEN_COPY[language];
  const {
    draft,
    isSendingMessage,
    applyReviewedVoiceTranscript,
    setHasUnsavedVoiceRecording,
    registerRecorderCleanup,
    transcribeVoiceBlob,
  } = useCitizenDraft();

  const [bounds, setBounds] = useState<WorkspaceBounds | null>(() =>
    measureAvailableConversationBounds()
  );
  const [confirmReviewedTranscript, setConfirmReviewedTranscript] = useState(false);
  const [showEditInvalidatedNote, setShowEditInvalidatedNote] = useState(false);
  const [applyMode, setApplyMode] = useState<'statement_only' | 'append'>('statement_only');
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [isCompleting, setIsCompleting] = useState(false);
  const [reviewReady, setReviewReady] = useState(false);
  const [transcribeError, setTranscribeError] = useState<string | null>(null);
  const [discardConfirmOpen, setDiscardConfirmOpen] = useState(false);
  const [isExiting, setIsExiting] = useState(false);

  const {
    status,
    elapsedSeconds,
    supportsPause,
    transcript,
    transcriptOrigin,
    errorMessage,
    audioUrl,
    recordedBlob,
    analyserRef,
    startRecording,
    pauseRecording,
    resumeRecording,
    stopRecording,
    resetRecording,
    updateTranscriptManually,
  } = useAudioRecorder({
    language,
    enableBrowserSpeechAssist: false,
  });

  const autoStartedRef = useRef(false);
  const autoTranscribedBlobRef = useRef<Blob | null>(null);
  const completingTimerRef = useRef<number | null>(null);
  const reduce = useCitizenReducedMotion();
  const hasExistingDescription = draft.description.value.trim() !== '';

  // Continuously adapt floating layout to available conversation area (sidebar collapse,
  // docked document split, responsive breakpoints, and mobile virtual keyboard).
  useEffect(() => {
    const syncBounds = () => {
      const next = measureAvailableConversationBounds();
      if (!next) return;
      setBounds((prev) => {
        if (
          prev &&
          Math.abs(prev.left - next.left) < 1 &&
          Math.abs(prev.top - next.top) < 1 &&
          Math.abs(prev.width - next.width) < 1 &&
          Math.abs(prev.height - next.height) < 1
        ) {
          return prev;
        }
        return next;
      });
    };

    syncBounds();
    const ro = new ResizeObserver(syncBounds);
    const mainEl = document.getElementById('citizen-main-content');
    if (mainEl) {
      ro.observe(mainEl);
      if (mainEl.firstElementChild instanceof HTMLElement) {
        ro.observe(mainEl.firstElementChild);
      }
    }
    const composerForm = document
      .getElementById('citizen-unified-composer')
      ?.closest('form');
    if (composerForm) {
      ro.observe(composerForm);
    }

    window.addEventListener('resize', syncBounds);
    window.visualViewport?.addEventListener('resize', syncBounds);
    window.visualViewport?.addEventListener('scroll', syncBounds);

    return () => {
      ro.disconnect();
      window.removeEventListener('resize', syncBounds);
      window.visualViewport?.removeEventListener('resize', syncBounds);
      window.visualViewport?.removeEventListener('scroll', syncBounds);
    };
  }, []);

  const clearCompletingTimer = useCallback(() => {
    if (completingTimerRef.current !== null) {
      window.clearTimeout(completingTimerRef.current);
      completingTimerRef.current = null;
    }
  }, []);

  // Auto-start listening when voice mode opens
  useEffect(() => {
    if (!autoStartedRef.current && status === 'idle') {
      autoStartedRef.current = true;
      void startRecording();
    }
    return () => {
      autoStartedRef.current = false;
    };
    // Intentionally run once on mount to start capture immediately on user trigger.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    registerRecorderCleanup(resetRecording);
    return () => {
      clearCompletingTimer();
      registerRecorderCleanup(null);
      setHasUnsavedVoiceRecording(false);
    };
  }, [clearCompletingTimer, registerRecorderCleanup, resetRecording, setHasUnsavedVoiceRecording]);

  useEffect(() => {
    const unsaved =
      !isExiting &&
      (status === 'recording' ||
        status === 'paused' ||
        status === 'finalizing' ||
        Boolean(audioUrl) ||
        Boolean(transcript.trim()));
    setHasUnsavedVoiceRecording(unsaved);
  }, [audioUrl, isExiting, setHasUnsavedVoiceRecording, status, transcript]);

  useEffect(() => {
    if (status !== 'review') {
      setConfirmReviewedTranscript(false);
      setShowEditInvalidatedNote(false);
      setReviewReady(false);
      setIsCompleting(false);
      setTranscribeError(null);
      clearCompletingTimer();
      autoTranscribedBlobRef.current = null;
    }
  }, [clearCompletingTimer, status]);

  // Transcribe stopped audio and transition smoothly into editable transcription review
  useEffect(() => {
    if (
      isExiting ||
      status !== 'review' ||
      !recordedBlob ||
      autoTranscribedBlobRef.current === recordedBlob
    ) {
      return;
    }
    autoTranscribedBlobRef.current = recordedBlob;
    let cancelled = false;
    (async () => {
      setIsTranscribing(true);
      setTranscribeError(null);
      setReviewReady(false);
      setIsCompleting(false);
      const res = await transcribeVoiceBlob(recordedBlob, language);
      if (cancelled) return;
      setIsTranscribing(false);

      if (res.ok && res.transcript.trim()) {
        const cleaned = res.transcript.trim();
        updateTranscriptManually(cleaned);
        if (reduce) {
          setReviewReady(true);
        } else {
          setIsCompleting(true);
          clearCompletingTimer();
          completingTimerRef.current = window.setTimeout(() => {
            completingTimerRef.current = null;
            if (!cancelled) {
              setIsCompleting(false);
              setReviewReady(true);
            }
          }, 380);
        }
      } else if (!res.ok) {
        setTranscribeError(res.error);
        setReviewReady(true);
      } else {
        setTranscribeError(
          'No speech detected. Please speak clearly or type your statement below.'
        );
        setReviewReady(true);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [
    clearCompletingTimer,
    isExiting,
    language,
    recordedBlob,
    reduce,
    status,
    transcribeVoiceBlob,
    updateTranscriptManually,
  ]);

  const hasUnsavedAudio =
    status === 'recording' ||
    status === 'paused' ||
    status === 'finalizing' ||
    Boolean(recordedBlob) ||
    Boolean(transcript.trim()) ||
    elapsedSeconds > 0;

  const beginGentleExit = useCallback(() => {
    clearCompletingTimer();
    setDiscardConfirmOpen(false);
    setIsCompleting(false);
    setIsTranscribing(false);
    setTranscribeError(null);
    resetRecording();
    if (reduce || reviewReady) {
      setReviewReady(false);
      onClose();
      return;
    }
    setIsExiting(true);
  }, [clearCompletingTimer, onClose, reduce, resetRecording, reviewReady]);

  const handleExitComplete = useCallback(() => {
    onClose();
  }, [onClose]);

  const requestDiscardOrClose = useCallback(() => {
    if (isExiting) return;
    if (hasUnsavedAudio) {
      setDiscardConfirmOpen(true);
      return;
    }
    beginGentleExit();
  }, [beginGentleExit, hasUnsavedAudio, isExiting]);

  // Escape closes cleanly without trapping keyboard focus away from the underlying portal
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (discardConfirmOpen || isExiting) return;
      if (e.key === 'Escape') {
        e.preventDefault();
        requestDiscardOrClose();
      }
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [discardConfirmOpen, isExiting, requestDiscardOrClose]);

  const formatTime = (secs: number) => {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  };

  const handleApplyToDraft = () => {
    const cleaned = transcript.trim();
    if (!cleaned || !confirmReviewedTranscript) return;
    applyReviewedVoiceTranscript(
      cleaned,
      language,
      hasExistingDescription ? applyMode : 'auto_if_empty'
    );
    resetRecording();
    onClose();
  };

  const handleRecordAgain = () => {
    clearCompletingTimer();
    setReviewReady(false);
    setIsCompleting(false);
    setIsTranscribing(false);
    setTranscribeError(null);
    setConfirmReviewedTranscript(false);
    setShowEditInvalidatedNote(false);
    autoTranscribedBlobRef.current = null;
    resetRecording();
    void startRecording();
  };

  const isProcessingState =
    status === 'finalizing' || isTranscribing || (status === 'review' && !reviewReady);

  const sphereState: VoiceSphereState = isCompleting
    ? 'completed'
    : isProcessingState
    ? 'processing'
    : isSendingMessage
    ? 'responding'
    : status === 'paused'
    ? 'paused'
    : status === 'recording'
    ? 'listening'
    : 'initializing';

  // Screen-reader status announcement (kept sr-only to maintain minimal visual hierarchy)
  const srStatusAnnouncement = isCompleting
    ? copy.voice.statusCompleted
    : isProcessingState
    ? copy.voice.statusProcessing
    : status === 'paused'
    ? copy.surfaces.voicePaused
    : status === 'recording'
    ? copy.voice.statusListening
    : status === 'requesting'
    ? copy.surfaces.voiceRequesting
    : errorMessage || copy.voice.voiceInputLabel;

  const isBusyTransition =
    isExiting ||
    status === 'requesting' ||
    status === 'finalizing' ||
    isTranscribing ||
    isCompleting;

  const containerStyle: React.CSSProperties = bounds
    ? {
        left: `${bounds.left}px`,
        top: `${bounds.top}px`,
        width: `${bounds.width}px`,
        height: `${bounds.height}px`,
      }
    : {
        left: 0,
        right: 0,
        top: '56px',
        bottom: '104px',
      };

  return (
    <>
      {/* Strictly non-modal floating region bounded to the available conversation area above composer */}
      <div
        role="region"
        aria-label={copy.voice.voiceInputLabel}
        style={containerStyle}
        className="fixed z-[65] pointer-events-none flex items-center justify-center px-4 pb-[env(safe-area-inset-bottom)] overflow-visible"
      >
        <span role="status" aria-live="polite" className="sr-only">
          {srStatusAnnouncement}
        </span>

        {!reviewReady ? (
          <div className="flex flex-col items-center justify-center pointer-events-none">
            {/* Central Living Pearl Orb (144px desktop · 132px tablet · 118px mobile) */}
            <VoiceSphere
              state={sphereState}
              analyserRef={analyserRef}
              reducedMotion={reduce}
              exiting={isExiting}
              onExitComplete={handleExitComplete}
              className="w-[118px] h-[118px] sm:w-[132px] sm:h-[132px] md:w-[144px] md:h-[144px]"
            />

            {/* Discreet recording timer immediately below the orb (no unnecessary labels) */}
            <motion.div
              initial={reduce ? false : { opacity: 0 }}
              animate={{ opacity: isExiting ? 0 : 1 }}
              transition={{
                duration: reduce ? 0 : isExiting ? 0.24 : 0.45,
                delay: reduce || isExiting ? 0 : 0.12,
                ease: CITIZEN_EASE_OUT,
              }}
              className="mt-5 sm:mt-6 h-5 flex items-center justify-center pointer-events-none"
            >
              {isProcessingState ? (
                <span className="text-xs font-medium tracking-wide text-[var(--citizen-text-secondary)] devanagari-safe">
                  {copy.voice.statusProcessing}
                </span>
              ) : (
                <span className="font-mono text-xs sm:text-[13px] font-medium tabular-nums tracking-[0.16em] text-[var(--citizen-navy)]/75">
                  {formatTime(elapsedSeconds)}
                </span>
              )}
            </motion.div>

            {/* Three Independent Floating Circular Controls (no enclosing pill or card) */}
            <motion.div
              initial={reduce ? false : { opacity: 0, y: 6, scale: 0.96 }}
              animate={{
                opacity: isExiting ? 0 : 1,
                y: isExiting ? 4 : 0,
                scale: isExiting ? 0.96 : 1,
              }}
              transition={{
                duration: reduce ? 0 : isExiting ? 0.24 : 0.46,
                delay: reduce || isExiting ? 0 : 0.14,
                ease: CITIZEN_EASE_OUT,
              }}
              role="group"
              aria-label={copy.voice.voiceInputLabel}
              className="mt-4 sm:mt-5 flex items-center justify-center gap-4 sm:gap-5 pointer-events-none"
            >
              {/* 1. Pause / Resume — White circular button (46px), dark CIPHER navy icon */}
              {supportsPause && (
                <button
                  type="button"
                  disabled={isExiting || (status !== 'recording' && status !== 'paused')}
                  onClick={() => {
                    if (status === 'recording') pauseRecording();
                    else if (status === 'paused') resumeRecording();
                  }}
                  aria-label={
                    status === 'paused'
                      ? copy.voice.resumeRecordingAria
                      : copy.voice.pauseBtn
                  }
                  title={
                    status === 'paused'
                      ? copy.voice.resumeBtn
                      : copy.voice.pauseBtn
                  }
                  className="pointer-events-auto inline-flex items-center justify-center w-[46px] h-[46px] rounded-full bg-white text-[#17283E] border border-[#E2DDD3] shadow-[0_6px_20px_rgba(23,40,62,0.09)] hover:bg-[#FAF8F4] hover:border-[#D4CBB9] hover:shadow-[0_8px_22px_rgba(23,40,62,0.12)] active:scale-[0.95] disabled:opacity-40 disabled:pointer-events-none transition-all duration-[180ms] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#17283E] focus-visible:ring-offset-2 focus-visible:ring-offset-[var(--citizen-canvas)]"
                >
                  {status === 'paused' ? (
                    <Play className="w-[18px] h-[18px] fill-current translate-x-[1px]" aria-hidden="true" />
                  ) : (
                    <Pause className="w-[18px] h-[18px]" aria-hidden="true" />
                  )}
                </button>
              )}

              {/* 2. Stop & Review — Deep CIPHER navy circular button (54px), crisp white icon */}
              <button
                type="button"
                disabled={isBusyTransition}
                onClick={() => {
                  if (status === 'idle') void startRecording();
                  else if (status === 'recording' || status === 'paused') stopRecording();
                }}
                aria-label={
                  status === 'idle'
                    ? copy.voice.startRecordingAria
                    : copy.voice.stopAndReviewBtn
                }
                title={
                  status === 'idle'
                    ? copy.voice.startRecordingBtn
                    : copy.voice.stopAndReviewBtn
                }
                className="pointer-events-auto inline-flex items-center justify-center w-[54px] h-[54px] rounded-full bg-[#17283E] text-white shadow-[0_10px_26px_rgba(23,40,62,0.22)] hover:bg-[#1F3552] hover:shadow-[0_12px_28px_rgba(23,40,62,0.26)] active:scale-[0.95] disabled:opacity-50 disabled:pointer-events-none transition-all duration-[180ms] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B38B52] focus-visible:ring-offset-2 focus-visible:ring-offset-[var(--citizen-canvas)]"
              >
                {status === 'idle' ? (
                  <Mic className="w-5 h-5" aria-hidden="true" />
                ) : (
                  <Square className="w-[18px] h-[18px] fill-current" aria-hidden="true" />
                )}
              </button>

              {/* 3. Discard — White circular button (46px), muted terracotta/red icon */}
              <button
                type="button"
                disabled={isExiting}
                onClick={requestDiscardOrClose}
                aria-label={copy.voice.discardBtn}
                title={copy.voice.discardBtn}
                className="pointer-events-auto inline-flex items-center justify-center w-[46px] h-[46px] rounded-full bg-white text-[#B24C44] border border-[#E2DDD3] shadow-[0_6px_20px_rgba(23,40,62,0.09)] hover:bg-[#FCF6F5] hover:border-[#E4C3BF] hover:shadow-[0_8px_22px_rgba(23,40,62,0.12)] active:scale-[0.95] disabled:opacity-40 disabled:pointer-events-none transition-all duration-[180ms] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B24C44] focus-visible:ring-offset-2 focus-visible:ring-offset-[var(--citizen-canvas)]"
              >
                <Trash2 className="w-[18px] h-[18px]" aria-hidden="true" />
              </button>
            </motion.div>

            {/* Discreet error notice shown only if a genuine microphone/recording error occurs */}
            {errorMessage && !isExiting && (
              <div className="mt-4 max-w-xs text-left pointer-events-auto">
                <InlineNotice variant="error" role="alert">
                  <span className="text-xs devanagari-safe">{errorMessage}</span>
                </InlineNotice>
              </div>
            )}
          </div>
        ) : (
          <motion.div
            initial={reduce ? false : { opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: reduce ? 0 : 0.32, ease: CITIZEN_EASE_OUT }}
            className="pointer-events-auto w-full max-w-[540px] max-h-full overflow-y-auto rounded-[var(--citizen-radius-panel)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border)] shadow-[var(--citizen-shadow-overlay)] p-5 sm:p-6 space-y-4"
          >
            <div className="flex items-center justify-between gap-3">
              <h2 className="font-heading text-base font-bold text-[var(--citizen-navy)] devanagari-safe">
                {copy.surfaces.voiceListenHeading}
              </h2>
              <div className="flex items-center gap-2 shrink-0">
                <span className="font-mono text-xs tabular-nums text-[var(--citizen-text-muted)]">
                  {formatTime(elapsedSeconds)}
                </span>
                <button
                  type="button"
                  onClick={requestDiscardOrClose}
                  aria-label={copy.voice.discardBtn}
                  className="inline-flex items-center justify-center w-8 h-8 rounded-full text-[var(--citizen-text-secondary)] hover:text-[var(--citizen-navy)] hover:bg-[var(--citizen-canvas)] transition-colors"
                >
                  <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                </button>
              </div>
            </div>

            {audioUrl ? (
              <div className="p-3 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-canvas)] border border-[var(--citizen-border)] space-y-2">
                <span className="text-xs font-semibold text-[var(--citizen-navy)] block devanagari-safe">
                  {copy.voice.recordedAudioHeading} ({formatTime(elapsedSeconds)})
                </span>
                <audio src={audioUrl} controls className="w-full" />
                {recordedBlob && (
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <Button
                      type="button"
                      size="sm"
                      variant="secondary"
                      disabled={isTranscribing}
                      onClick={async () => {
                        setIsTranscribing(true);
                        setTranscribeError(null);
                        const res = await transcribeVoiceBlob(recordedBlob, language);
                        setIsTranscribing(false);
                        if (res.ok && res.transcript.trim()) {
                          updateTranscriptManually(res.transcript.trim());
                        } else if (!res.ok) {
                          setTranscribeError(res.error);
                        } else {
                          setTranscribeError(
                            'No speech detected. Please speak clearly or type your statement below.'
                          );
                        }
                      }}
                    >
                      {isTranscribing ? copy.voice.statusProcessing : 'Transcribe again'}
                    </Button>
                    {transcribeError && (
                      <span className="text-xs text-[var(--citizen-error-text)]">
                        {transcribeError}
                      </span>
                    )}
                  </div>
                )}
              </div>
            ) : (
              <InlineNotice variant="warning" role="status">
                <span className="devanagari-safe">{copy.voice.noPlayableAudio}</span>
              </InlineNotice>
            )}

            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label
                  htmlFor="voice-transcript-editor"
                  className="block font-heading text-xs font-bold text-[var(--citizen-navy)] devanagari-safe"
                >
                  {copy.voice.writtenStatementLabel}
                </label>
                <StatusIndicator
                  kind={
                    transcriptOrigin === 'browser_speech' ||
                    transcriptOrigin === 'citizen_corrected'
                      ? 'unconfirmed'
                      : transcriptOrigin === 'manual'
                      ? 'citizen_provided'
                      : 'idle'
                  }
                  label={
                    transcriptOrigin === 'browser_speech'
                      ? copy.voice.originBrowserSpeech
                      : transcriptOrigin === 'citizen_corrected'
                      ? copy.voice.originCitizenCorrected
                      : transcriptOrigin === 'manual'
                      ? copy.voice.originManual
                      : copy.voice.originNotConfirmed
                  }
                />
              </div>

              <textarea
                id="voice-transcript-editor"
                rows={3}
                value={transcript}
                onChange={(e) => {
                  updateTranscriptManually(e.target.value);
                  if (confirmReviewedTranscript) {
                    setConfirmReviewedTranscript(false);
                    setShowEditInvalidatedNote(true);
                  } else if (!e.target.value.trim()) {
                    setShowEditInvalidatedNote(false);
                  }
                }}
                placeholder={copy.voice.transcriptPlaceholder}
                className="w-full p-3 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border-interactive)] focus:border-[var(--citizen-navy)] focus:outline-none text-base sm:text-sm text-[var(--citizen-text-primary)] devanagari-safe"
              />

              {showEditInvalidatedNote && (
                <p role="status" className="text-xs font-medium text-[var(--citizen-warning-text)] devanagari-safe">
                  {copy.surfaces.voiceEditInvalidatedNote}
                </p>
              )}

              <div className="flex items-start gap-2 text-xs text-[var(--citizen-text-secondary)]">
                <AlertCircle
                  className="w-3.5 h-3.5 text-[var(--citizen-brass-text)] shrink-0 mt-0.5"
                  aria-hidden="true"
                />
                <span className="devanagari-safe">{copy.voice.confirmedOnlyNote}</span>
              </div>

              {hasExistingDescription && transcript.trim() !== '' && (
                <fieldset className="p-3 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-canvas)] border border-[var(--citizen-border)] space-y-1.5">
                  <legend className="text-xs font-semibold text-[var(--citizen-navy)] px-1 devanagari-safe">
                    {copy.voice.existingDescriptionLegend}
                  </legend>
                  <label className="flex items-start gap-2 text-xs text-[var(--citizen-navy)] cursor-pointer">
                    <input
                      type="radio"
                      name="voice-apply-mode"
                      checked={applyMode === 'statement_only'}
                      onChange={() => setApplyMode('statement_only')}
                      className="mt-0.5 accent-[var(--citizen-navy)]"
                    />
                    <span className="devanagari-safe">{copy.voice.applyStatementOnly}</span>
                  </label>
                  <label className="flex items-start gap-2 text-xs text-[var(--citizen-navy)] cursor-pointer">
                    <input
                      type="radio"
                      name="voice-apply-mode"
                      checked={applyMode === 'append'}
                      onChange={() => setApplyMode('append')}
                      className="mt-0.5 accent-[var(--citizen-navy)]"
                    />
                    <span className="devanagari-safe">{copy.voice.applyAppendBelow}</span>
                  </label>
                </fieldset>
              )}

              <div className="p-3 rounded-[var(--citizen-radius-md)] border border-[var(--citizen-warning-border)] bg-[var(--citizen-warning-bg)]/60">
                <Checkbox
                  id="voice-transcript-confirm"
                  checked={confirmReviewedTranscript}
                  disabled={!transcript.trim()}
                  onChange={(e) => {
                    setConfirmReviewedTranscript(e.target.checked);
                    if (e.target.checked) setShowEditInvalidatedNote(false);
                  }}
                  label={<span className="devanagari-safe">{copy.voice.confirmCheckboxLabel}</span>}
                />
              </div>
            </div>

            <div className="flex flex-col-reverse sm:flex-row justify-end gap-2 pt-1">
              <Button variant="secondary" size="md" onClick={handleRecordAgain}>
                <RotateCcw className="w-4 h-4" aria-hidden="true" />
                <span>{uiCopy.recordAgain}</span>
              </Button>
              <Button
                id="voice-transcript-submit"
                variant="primary"
                size="md"
                disabled={!transcript.trim() || !confirmReviewedTranscript}
                onClick={handleApplyToDraft}
              >
                <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
                <span>{uiCopy.useTranscript}</span>
              </Button>
            </div>
          </motion.div>
        )}
      </div>

      <ConfirmDialog
        open={discardConfirmOpen}
        title={copy.voice.discardConfirmTitle}
        description={copy.voice.discardConfirmBody}
        confirmLabel={copy.voice.discardConfirmAction}
        cancelLabel={copy.review.discardDialogCancel}
        tone="danger"
        onConfirm={beginGentleExit}
        onCancel={() => setDiscardConfirmOpen(false)}
      />
    </>
  );
};
