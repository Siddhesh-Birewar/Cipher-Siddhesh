import React, { useState, useEffect, useRef } from 'react';
import {
  Mic,
  Pause,
  Play,
  Square,
  RotateCcw,
  CheckCircle2,
  Volume2,
  MessageCircle,
  ShieldCheck,
  AlertCircle,
  AlertTriangle,
  Lock,
} from 'lucide-react';
import { LanguageCode, ReportStep } from '../../types/cipher';
import { LANGUAGES, UI_COPY } from '../../data/translations';

interface VoiceReportingScreenProps {
  language: LanguageCode;
  onChangeLanguage: (lang: LanguageCode) => void;
  onApplyTranscript: (transcript: string, languageUsed: LanguageCode) => void;
  onNavigateStep: (step: ReportStep) => void;
}

type VoiceState = 'idle' | 'requesting' | 'recording' | 'paused' | 'review';
type MicErrorKind = 'permission-denied' | 'unsupported' | 'transcription-unavailable' | 'transcription-failed' | null;

const SPEECH_LANG_MAP: Record<LanguageCode, string> = {
  en: 'en-IN',
  hi: 'hi-IN',
  mr: 'mr-IN',
};

export const VoiceReportingScreen: React.FC<VoiceReportingScreenProps> = ({
  language,
  onChangeLanguage,
  onApplyTranscript,
  onNavigateStep,
}) => {
  const copy = UI_COPY[language];
  const [voiceState, setVoiceState] = useState<VoiceState>('idle');
  const [seconds, setSeconds] = useState(0);
  const [transcriptText, setTranscriptText] = useState('');
  const [micError, setMicError] = useState<MicErrorKind>(null);
  const [micErrorDetail, setMicErrorDetail] = useState<string>('');
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [isPlayingReview, setIsPlayingReview] = useState(false);
  const [playbackProgress, setPlaybackProgress] = useState(0);
  const [liveLevels, setLiveLevels] = useState<number[]>(() => new Array(22).fill(12));
  const [isDemoPreview, setIsDemoPreview] = useState(false);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const recognitionRef = useRef<any>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const rafRef = useRef<number>(0);
  const audioElRef = useRef<HTMLAudioElement | null>(null);

  const currentLang = LANGUAGES.find((l) => l.code === language) || LANGUAGES[0];
  const fullSample = copy.voiceSampleTranscript;

  const stopMediaResources = () => {
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
      recognitionRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
  };

  useEffect(() => {
    return () => {
      stopMediaResources();
      if (audioUrl) URL.revokeObjectURL(audioUrl);
    };
  }, [audioUrl]);

  // Recording timer
  useEffect(() => {
    if (voiceState !== 'recording') return;
    const interval = setInterval(() => {
      setSeconds((prev) => prev + 1);
    }, 1000);
    return () => clearInterval(interval);
  }, [voiceState]);

  // Real audio playback or fallback timer for demo preview
  useEffect(() => {
    if (!isPlayingReview) return;
    if (audioUrl && audioElRef.current) {
      const el = audioElRef.current;
      const onTime = () => {
        if (el.duration && Number.isFinite(el.duration)) {
          setPlaybackProgress(Math.min(100, (el.currentTime / el.duration) * 100));
        }
      };
      const onEnded = () => {
        setIsPlayingReview(false);
        setPlaybackProgress(0);
      };
      el.addEventListener('timeupdate', onTime);
      el.addEventListener('ended', onEnded);
      el.play().catch(() => setIsPlayingReview(false));
      return () => {
        el.pause();
        el.removeEventListener('timeupdate', onTime);
        el.removeEventListener('ended', onEnded);
      };
    }

    const interval = setInterval(() => {
      setPlaybackProgress((prev) => {
        if (prev >= 100) {
          setIsPlayingReview(false);
          return 0;
        }
        return prev + 10;
      });
    }, 350);
    return () => clearInterval(interval);
  }, [isPlayingReview, audioUrl]);

  const formatTime = (secs: number) => {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  };

  const startLiveSpeechRecognition = () => {
    const SpeechRec =
      (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      setMicError('transcription-unavailable');
      setMicErrorDetail(
        'Live speech-to-text is not supported in this browser. Your audio is still being recorded—you can type or edit your statement after stopping.'
      );
      return;
    }

    try {
      const rec = new SpeechRec();
      rec.lang = SPEECH_LANG_MAP[language];
      rec.continuous = true;
      rec.interimResults = true;

      let committed = '';
      rec.onresult = (event: any) => {
        let interim = '';
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const piece = event.results[i][0].transcript;
          if (event.results[i].isFinal) committed += `${piece} `;
          else interim += piece;
        }
        setTranscriptText((committed + interim).trim());
      };

      rec.onerror = (event: any) => {
        if (event.error === 'not-allowed') {
          setMicError('permission-denied');
          setMicErrorDetail('Microphone permission was denied for speech recognition.');
        } else if (event.error !== 'no-speech' && event.error !== 'aborted') {
          setMicError('transcription-failed');
          setMicErrorDetail(
            `Live transcription encountered an error (${event.error}). Audio recording continues—you can edit your statement manually.`
          );
        }
      };

      rec.start();
      recognitionRef.current = rec;
    } catch {
      setMicError('transcription-failed');
      setMicErrorDetail('Could not start live transcription. You can type or edit your statement after recording.');
    }
  };

  const handleStartRecording = async () => {
    setMicError(null);
    setMicErrorDetail('');
    setIsDemoPreview(false);
    setIsPlayingReview(false);
    if (audioUrl) {
      URL.revokeObjectURL(audioUrl);
      setAudioUrl(null);
    }

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setMicError('unsupported');
      setMicErrorDetail(
        'Your browser does not support microphone audio capture (MediaDevices API). Please use a modern browser over HTTPS/localhost, switch to AI Chat, or try the offline demo preview below.'
      );
      return;
    }

    setVoiceState('requesting');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      chunksRef.current = [];

      const recorder = new MediaRecorder(stream);
      mediaRecorderRef.current = recorder;
      recorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) chunksRef.current.push(e.data);
      };
      recorder.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || 'audio/webm' });
        const url = URL.createObjectURL(blob);
        setAudioUrl(url);
      };
      recorder.start(250);

      // Audio analyser for live waveform
      try {
        const AudioCtx = window.AudioContext || (window as any).webkitAudioContext;
        const ctx = new AudioCtx();
        audioCtxRef.current = ctx;
        const source = ctx.createMediaStreamSource(stream);
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 64;
        source.connect(analyser);
        const data = new Uint8Array(analyser.frequencyBinCount);

        const tick = () => {
          analyser.getByteFrequencyData(data);
          const bars = Array.from({ length: 22 }, (_, i) => {
            const v = data[i % data.length] || 0;
            return Math.max(8, Math.min(56, Math.round((v / 255) * 52) + 8));
          });
          setLiveLevels(bars);
          rafRef.current = requestAnimationFrame(tick);
        };
        tick();
      } catch {
        // Fallback static waveform heights if Web Audio API fails
      }

      setSeconds(0);
      setTranscriptText('');
      setVoiceState('recording');
      startLiveSpeechRecognition();
    } catch (err: any) {
      stopMediaResources();
      setVoiceState('idle');
      const name = err?.name || '';
      if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
        setMicError('permission-denied');
        setMicErrorDetail(
          'Microphone access was denied. Please allow microphone permissions in your browser settings to record, or switch to AI Chat to type your statement.'
        );
      } else {
        setMicError('unsupported');
        setMicErrorDetail(
          'No accessible microphone was detected on this device. You can switch to AI Chat or preview the offline demo sample below.'
        );
      }
    }
  };

  const handlePauseRecording = () => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state === 'recording') {
      mediaRecorderRef.current.pause();
    }
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
    }
    setVoiceState('paused');
  };

  const handleResumeRecording = () => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state === 'paused') {
      mediaRecorderRef.current.resume();
    }
    startLiveSpeechRecognition();
    setVoiceState('recording');
  };

  const handleStopRecording = () => {
    setIsPlayingReview(false);
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      mediaRecorderRef.current.stop();
    }
    stopMediaResources();
    setVoiceState('review');
  };

  const handleRetake = () => {
    setIsPlayingReview(false);
    setPlaybackProgress(0);
    setSeconds(0);
    setTranscriptText('');
    setMicError(null);
    setMicErrorDetail('');
    setIsDemoPreview(false);
    if (audioUrl) {
      URL.revokeObjectURL(audioUrl);
      setAudioUrl(null);
    }
    stopMediaResources();
    setVoiceState('idle');
  };

  const handleConfirmTranscript = () => {
    if (!transcriptText.trim()) return;
    onApplyTranscript(transcriptText.trim(), language);
  };

  return (
    <section
      aria-labelledby="voice-report-heading"
      className="max-w-[920px] mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-10"
    >
      {/* Top Header & Switch to Chat Link */}
      <div className="flex flex-wrap items-start justify-between gap-4 mb-6">
        <div>
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#EAE6DE]/80 text-xs font-semibold text-[#17283E]">
            Voice-First Multilingual Intake
          </span>
          <h1
            id="voice-report-heading"
            className="mt-3 font-heading text-[26px] sm:text-[32px] font-bold text-[#17283E] devanagari-safe"
          >
            {copy.voiceHeading}
          </h1>
          <p className="mt-1 text-[15px] text-[#697586] devanagari-safe">{copy.voicePrompt}</p>
        </div>

        <button
          type="button"
          onClick={() => onNavigateStep('ai-chat')}
          className="inline-flex items-center gap-2 px-4 min-h-[44px] rounded-xl bg-white border border-[#E8E4DC] hover:border-[#B38B52] text-xs font-semibold text-[#17283E] transition-colors"
        >
          <MessageCircle className="w-4 h-4 text-[#B38B52]" />
          <span>Switch to AI Chat (Draft preserved)</span>
        </button>
      </div>

      {/* Consent & Privacy Information */}
      <div className="mb-5 p-4 rounded-2xl bg-white border border-[#E8E4DC] flex items-start gap-3">
        <Lock className="w-4 h-4 text-[#287B69] shrink-0 mt-0.5" />
        <p className="text-xs sm:text-[13px] text-[#697586] leading-relaxed">
          <strong className="text-[#17283E] font-semibold">Voice Consent & Privacy:</strong>{' '}
          By tapping Start Recording, you consent to local microphone capture for drafting your grievance. Audio and transcripts remain private to your draft until you review and confirm submission.
        </p>
      </div>

      {/* Clear Error Banner for Denied Permission / Unsupported Browser / Failed Transcription */}
      {micError && (
        <div
          role="alert"
          className="mb-5 p-4 rounded-2xl bg-[#FCF3F2] border border-[#B94B47]/40 flex items-start gap-3"
        >
          <AlertTriangle className="w-5 h-5 text-[#B94B47] shrink-0 mt-0.5" />
          <div className="text-xs sm:text-sm text-[#17283E] space-y-1">
            <p className="font-semibold text-[#B94B47]">
              {micError === 'permission-denied' && 'Microphone Permission Denied'}
              {micError === 'unsupported' && 'Microphone Capture Not Supported'}
              {micError === 'transcription-unavailable' && 'Live Speech-to-Text Unavailable'}
              {micError === 'transcription-failed' && 'Live Transcription Interrupted'}
            </p>
            <p className="text-[#697586] leading-relaxed">{micErrorDetail}</p>
          </div>
        </div>
      )}

      {/* Main Voice Studio Card */}
      <div className="bg-white rounded-2xl border border-[#E8E4DC] shadow-[0_6px_24px_rgba(23,40,62,0.04)] p-6 sm:p-8">
        {/* Language Selector Pills: English | हिन्दी | मराठी */}
        <div className="flex flex-col sm:flex-row items-center justify-between gap-4 pb-6 border-b border-[#E8E4DC]">
          <div className="flex items-center gap-2 text-xs font-medium text-[#697586]">
            <span>Selected speaking language:</span>
            <strong className="text-[#17283E] font-semibold devanagari-safe">
              {currentLang.nativeLabel}
            </strong>
          </div>

          <div
            role="radiogroup"
            aria-label="Voice reporting language"
            className="inline-flex items-center bg-[#F8F7F3] border border-[#E8E4DC] rounded-xl p-1 gap-1"
          >
            {LANGUAGES.map((lang) => {
              const active = lang.code === language;
              return (
                <button
                  key={lang.code}
                  type="button"
                  role="radio"
                  aria-checked={active}
                  onClick={() => {
                    onChangeLanguage(lang.code);
                    if (voiceState === 'review' && isDemoPreview) {
                      setTranscriptText(UI_COPY[lang.code].voiceSampleTranscript);
                    }
                  }}
                  className={`px-4 min-h-[40px] rounded-lg text-sm font-medium transition-all devanagari-safe ${
                    active
                      ? 'bg-white text-[#17283E] font-semibold border border-[#B38B52]/50 shadow-2xs'
                      : 'text-[#697586] hover:text-[#17283E]'
                  }`}
                >
                  {lang.nativeLabel}
                </button>
              );
            })}
          </div>
        </div>

        {/* Central Recording Stage */}
        <div className="py-8 flex flex-col items-center text-center">
          {/* Status Pill */}
          <div className="mb-6">
            {voiceState === 'idle' && (
              <span className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-[#F8F7F3] border border-[#E8E4DC] text-xs font-medium text-[#697586]">
                <span className="w-2 h-2 rounded-full bg-[#697586]" />
                Microphone idle • Ready when you are
              </span>
            )}
            {voiceState === 'requesting' && (
              <span className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-[#FBF5EA] border border-[#C58A25]/40 text-xs font-semibold text-[#946615]">
                Requesting microphone permission…
              </span>
            )}
            {voiceState === 'recording' && (
              <span className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-[#F6F1E7] border border-[#B38B52] text-xs font-semibold text-[#17283E]">
                <span className="w-2 h-2 rounded-full bg-[#B94B47] animate-pulse" />
                Recording in {currentLang.nativeLabel} • Speak naturally
              </span>
            )}
            {voiceState === 'paused' && (
              <span className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-[#FBF5EA] border border-[#C58A25]/40 text-xs font-semibold text-[#946615]">
                <span className="w-2 h-2 rounded-full bg-[#C58A25]" />
                Recording paused
              </span>
            )}
            {voiceState === 'review' && (
              <span className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-[#EDF6F4] border border-[#287B69]/30 text-xs font-semibold text-[#287B69]">
                <CheckCircle2 className="w-3.5 h-3.5" />
                {isDemoPreview
                  ? 'Offline demo sample loaded • Citizen review required'
                  : 'Recording complete • Citizen review required'}
              </span>
            )}
          </div>

          {/* Large Central Tactile Microphone Button */}
          <div className="relative flex items-center justify-center my-2">
            {voiceState === 'recording' && (
              <span
                className="absolute w-28 h-28 rounded-full bg-[#F6F1E7] border border-[#B38B52]/50"
                aria-hidden="true"
              />
            )}

            <button
              type="button"
              disabled={voiceState === 'requesting'}
              onClick={() => {
                if (voiceState === 'idle') handleStartRecording();
                else if (voiceState === 'recording') handleStopRecording();
                else if (voiceState === 'paused') handleResumeRecording();
                else handleStartRecording();
              }}
              aria-label={
                voiceState === 'recording'
                  ? 'Stop voice recording'
                  : 'Start voice recording'
              }
              className={`relative z-10 w-24 h-24 rounded-full flex items-center justify-center transition-all shadow-[0_10px_28px_rgba(23,40,62,0.14)] ${
                voiceState === 'recording'
                  ? 'bg-[#B38B52] hover:bg-[#9E7842] text-white'
                  : 'bg-[#17283E] hover:bg-[#1F3552] text-white'
              }`}
            >
              {voiceState === 'recording' ? (
                <Square className="w-7 h-7 fill-current" />
              ) : (
                <Mic className="w-9 h-9" />
              )}
            </button>
          </div>

          {/* Recording Duration Timer */}
          <div className="mt-5 font-mono text-2xl font-semibold text-[#17283E] tracking-wider">
            {formatTime(seconds)}
          </div>
          <p className="mt-1 text-xs text-[#697586]">
            {voiceState === 'idle' &&
              'Tap the microphone to start speaking, or load the offline demo sample below.'}
            {voiceState === 'recording' &&
              'Include where and approximately when the incident occurred, if known.'}
            {voiceState === 'paused' &&
              'Take your time. Resume whenever you are ready or stop to review.'}
            {voiceState === 'review' &&
              'Listen back or edit any word in your statement below.'}
          </p>

          {/* Audio Waveform Visualization */}
          <div
            aria-hidden="true"
            className="mt-6 h-16 w-full max-w-md px-6 rounded-2xl bg-[#F8F7F3] border border-[#E8E4DC] flex items-center justify-center gap-1.5"
          >
            {liveLevels.map((h, idx) => (
              <span
                key={idx}
                style={{
                  height: voiceState === 'idle' ? '10px' : `${h}px`,
                }}
                className={`w-1.5 rounded-full transition-all duration-150 ${
                  voiceState === 'recording'
                    ? idx % 3 === 0
                      ? 'bg-[#B38B52]'
                      : 'bg-[#17283E]'
                    : voiceState === 'paused'
                    ? 'bg-[#C58A25]/60'
                    : voiceState === 'review'
                    ? 'bg-[#287B69]/65'
                    : 'bg-[#E8E4DC]'
                }`}
              />
            ))}
          </div>

          {/* Transport Controls */}
          <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
            {voiceState === 'idle' && (
              <>
                <button
                  type="button"
                  onClick={handleStartRecording}
                  className="inline-flex items-center gap-2 px-5 min-h-[44px] rounded-xl bg-[#17283E] hover:bg-[#1F3552] text-white text-sm font-semibold"
                >
                  <Mic className="w-4 h-4" />
                  <span>Start Recording</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setMicError(null);
                    setIsDemoPreview(true);
                    setSeconds(16);
                    setTranscriptText(fullSample);
                    setVoiceState('review');
                  }}
                  className="inline-flex items-center gap-2 px-4 min-h-[44px] rounded-xl bg-[#F8F7F3] hover:bg-[#EAE6DE] border border-[#E8E4DC] text-xs font-semibold text-[#17283E]"
                >
                  <span>Try Offline Demo Sample</span>
                </button>
              </>
            )}

            {voiceState === 'recording' && (
              <>
                <button
                  type="button"
                  onClick={handlePauseRecording}
                  className="inline-flex items-center gap-2 px-4 min-h-[44px] rounded-xl bg-white hover:bg-[#F8F7F3] border border-[#E8E4DC] text-sm font-semibold text-[#17283E]"
                >
                  <Pause className="w-4 h-4" />
                  <span>Pause</span>
                </button>
                <button
                  type="button"
                  onClick={handleStopRecording}
                  className="inline-flex items-center gap-2 px-5 min-h-[44px] rounded-xl bg-[#17283E] hover:bg-[#1F3552] text-white text-sm font-semibold"
                >
                  <Square className="w-3.5 h-3.5 fill-current" />
                  <span>Stop & Review</span>
                </button>
              </>
            )}

            {voiceState === 'paused' && (
              <>
                <button
                  type="button"
                  onClick={handleResumeRecording}
                  className="inline-flex items-center gap-2 px-4 min-h-[44px] rounded-xl bg-[#F6F1E7] border border-[#B38B52] text-sm font-semibold text-[#17283E]"
                >
                  <Play className="w-4 h-4 fill-current" />
                  <span>Resume</span>
                </button>
                <button
                  type="button"
                  onClick={handleStopRecording}
                  className="inline-flex items-center gap-2 px-5 min-h-[44px] rounded-xl bg-[#17283E] text-white text-sm font-semibold"
                >
                  <Square className="w-3.5 h-3.5 fill-current" />
                  <span>Stop & Review</span>
                </button>
                <button
                  type="button"
                  onClick={handleRetake}
                  className="inline-flex items-center gap-2 px-4 min-h-[44px] rounded-xl bg-white border border-[#E8E4DC] text-sm font-medium text-[#697586] hover:text-[#17283E]"
                >
                  <RotateCcw className="w-4 h-4" />
                  <span>Retake</span>
                </button>
              </>
            )}
          </div>
        </div>

        {/* Live Streaming Transcript (during Recording / Pause) */}
        {(voiceState === 'recording' || voiceState === 'paused') && (
          <div className="mt-2 p-5 rounded-2xl bg-[#F8F7F3] border border-[#E8E4DC]">
            <div className="flex items-center justify-between text-xs font-semibold text-[#697586] mb-2">
              <span>Live Transcript ({currentLang.nativeLabel})</span>
              <span className="font-mono text-[11px]">
                {voiceState === 'recording' ? 'Listening…' : 'Paused'}
              </span>
            </div>
            <p className="text-[15px] text-[#17283E] leading-relaxed devanagari-safe">
              {transcriptText || 'Speak clearly near your microphone…'}
              {voiceState === 'recording' && (
                <span className="inline-block w-1.5 h-4 ml-1 align-middle bg-[#B38B52] animate-pulse" />
              )}
            </p>
          </div>
        )}

        {/* Post-Recording Citizen Review & Editable Transcript Stage */}
        {voiceState === 'review' && (
          <div className="mt-2 pt-6 border-t border-[#E8E4DC] space-y-5">
            {audioUrl && <audio ref={audioElRef} src={audioUrl} className="sr-only" />}

            {/* Review Recording Audio Playback Bar */}
            <div className="p-4 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-3 flex-1 min-w-[220px]">
                <button
                  type="button"
                  onClick={() => setIsPlayingReview((p) => !p)}
                  aria-label={isPlayingReview ? 'Pause playback' : 'Review recording playback'}
                  className="w-11 h-11 rounded-xl bg-white border border-[#E8E4DC] hover:border-[#17283E] text-[#17283E] flex items-center justify-center shrink-0"
                >
                  {isPlayingReview ? (
                    <Pause className="w-4 h-4" />
                  ) : (
                    <Volume2 className="w-4 h-4 text-[#B38B52]" />
                  )}
                </button>
                <div className="flex-1">
                  <div className="flex items-center justify-between text-xs font-medium text-[#17283E] mb-1.5">
                    <span>{audioUrl ? 'Recorded audio playback' : 'Offline demo playback'}</span>
                    <span className="font-mono text-[11px] text-[#697586]">
                      {formatTime(seconds)} • {currentLang.nativeLabel}
                    </span>
                  </div>
                  <div className="h-1.5 w-full rounded-full bg-[#EAE6DE] overflow-hidden">
                    <div
                      className="h-full bg-[#B38B52] transition-all duration-200"
                      style={{ width: `${isPlayingReview ? playbackProgress : 100}%` }}
                    />
                  </div>
                </div>
              </div>
            </div>

            {/* Editable Transcript Area */}
            <div>
              <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                <label
                  htmlFor="voice-transcript-editor"
                  className="font-heading text-sm font-bold text-[#17283E]"
                >
                  Review & Edit Transcribed Statement
                </label>
                <span className="text-xs text-[#697586]">
                  Editable before continuing
                </span>
              </div>
              <textarea
                id="voice-transcript-editor"
                rows={4}
                value={transcriptText}
                onChange={(e) => setTranscriptText(e.target.value)}
                placeholder="Type or edit your incident statement here…"
                className="w-full p-4 rounded-xl bg-white border border-[#17283E]/30 focus:border-[#17283E] focus:outline-none text-[15px] text-[#17283E] leading-relaxed devanagari-safe"
              />
              {!transcriptText.trim() && (
                <p role="alert" className="mt-2 text-xs font-medium text-[#B94B47]">
                  No speech was transcribed. Please type your statement above or retake the recording.
                </p>
              )}
              <div className="mt-2.5 flex items-start gap-2 text-xs text-[#697586]">
                <AlertCircle className="w-4 h-4 text-[#B38B52] shrink-0 mt-0.5" />
                <p>
                  Please verify names, places, and times in the text above. Your statement will only update your incident report after you click{' '}
                  <strong className="text-[#17283E]">{copy.useTranscript}</strong>.
                </p>
              </div>
            </div>

            {/* Primary & Secondary CTAs */}
            <div className="flex flex-col-reverse sm:flex-row items-stretch sm:items-center justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={handleRetake}
                className="inline-flex items-center justify-center gap-2 px-5 min-h-[48px] rounded-xl bg-white hover:bg-[#F8F7F3] border border-[#E8E4DC] text-sm font-semibold text-[#17283E] transition-colors devanagari-safe"
              >
                <RotateCcw className="w-4 h-4" />
                <span>{copy.recordAgain}</span>
              </button>

              <button
                type="button"
                disabled={!transcriptText.trim()}
                onClick={handleConfirmTranscript}
                className="inline-flex items-center justify-center gap-2 px-6 min-h-[48px] rounded-xl bg-[#17283E] hover:bg-[#1F3552] disabled:bg-[#EAE6DE] disabled:text-[#697586] text-white text-sm font-semibold transition-colors devanagari-safe"
              >
                <CheckCircle2 className="w-4 h-4" />
                <span>{copy.useTranscript}</span>
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Subtle Assurance Footer */}
      <div className="mt-5 flex items-center gap-2 text-xs text-[#697586] px-1">
        <ShieldCheck className="w-4 h-4 text-[#287B69] shrink-0" />
        <span>
          Audio recordings remain private to your draft until you confirm and submit your grievance.
        </span>
      </div>
    </section>
  );
};
