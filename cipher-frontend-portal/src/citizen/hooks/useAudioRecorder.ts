import { useCallback, useEffect, useRef, useState } from 'react';
import { LanguageCode } from '../../types/cipher';

export type TranscriptOrigin = 'none' | 'browser_speech' | 'citizen_corrected' | 'manual';

export type VoiceRecordingStatus =
  | 'idle'
  | 'requesting'
  | 'recording'
  | 'paused'
  | 'finalizing'
  | 'review';

export type VoiceRecorderErrorKind =
  | 'permission_denied'
  | 'unsupported'
  | 'recording_failed'
  | 'empty_recording'
  | 'speech_unavailable'
  | 'speech_failed'
  | null;

interface SpeechRecognitionAlternativeLike {
  transcript: string;
}

interface SpeechRecognitionResultLike {
  isFinal: boolean;
  0: SpeechRecognitionAlternativeLike;
}

interface SpeechRecognitionEventLike {
  resultIndex: number;
  results: ArrayLike<SpeechRecognitionResultLike>;
}

interface SpeechRecognitionErrorEventLike {
  error: string;
}

interface SpeechRecognitionLike {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: SpeechRecognitionErrorEventLike) => void) | null;
  start: () => void;
  stop: () => void;
}

type SpeechRecognitionConstructor = new () => SpeechRecognitionLike;

interface ExtendedWindow extends Window {
  SpeechRecognition?: SpeechRecognitionConstructor;
  webkitSpeechRecognition?: SpeechRecognitionConstructor;
  webkitAudioContext?: typeof AudioContext;
}

const SPEECH_LANG_MAP: Record<LanguageCode, string> = {
  en: 'en-IN',
  hi: 'hi-IN',
  mr: 'mr-IN',
};

function selectSupportedRecorderMimeType(): string | undefined {
  if (typeof MediaRecorder === 'undefined' || typeof MediaRecorder.isTypeSupported !== 'function') {
    return undefined;
  }
  const candidates = [
    'audio/webm;codecs=opus',
    'audio/webm',
    'audio/mp4',
    'audio/ogg;codecs=opus',
  ];
  return candidates.find((mime) => MediaRecorder.isTypeSupported(mime));
}

export function isBrowserSpeechRecognitionSupported(): boolean {
  if (typeof window === 'undefined') return false;
  const win = window as ExtendedWindow;
  return Boolean(win.SpeechRecognition || win.webkitSpeechRecognition);
}

interface UseAudioRecorderOptions {
  language: LanguageCode;
  enableBrowserSpeechAssist: boolean;
}

export function useAudioRecorder({
  language,
  enableBrowserSpeechAssist,
}: UseAudioRecorderOptions) {
  const [status, setStatus] = useState<VoiceRecordingStatus>('idle');
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [transcript, setTranscript] = useState('');
  const [transcriptOrigin, setTranscriptOrigin] = useState<TranscriptOrigin>('none');
  const [errorKind, setErrorKind] = useState<VoiceRecorderErrorKind>(null);
  const [errorMessage, setErrorMessage] = useState('');
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [recordedBlob, setRecordedBlob] = useState<Blob | null>(null);
  const [recordedMimeType, setRecordedMimeType] = useState<string>('audio/webm');

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const audioUrlRef = useRef<string | null>(null);
  const isMountedRef = useRef(true);
  const statusRef = useRef<VoiceRecordingStatus>('idle');
  const committedSpeechRef = useRef('');
  const attemptIdRef = useRef(0);
  const hadBrowserSpeechRef = useRef(false);

  const supportsPause =
    typeof MediaRecorder !== 'undefined' &&
    typeof MediaRecorder.prototype.pause === 'function' &&
    typeof MediaRecorder.prototype.resume === 'function';

  const updateStatus = useCallback((next: VoiceRecordingStatus) => {
    statusRef.current = next;
    setStatus(next);
  }, []);

  const detachAndStopRecorder = useCallback(() => {
    const rec = mediaRecorderRef.current;
    if (!rec) return;
    rec.ondataavailable = null;
    rec.onerror = null;
    rec.onstop = null;
    if (rec.state !== 'inactive') {
      try {
        rec.stop();
      } catch {
        // ignore stop errors when already inactive
      }
    }
    mediaRecorderRef.current = null;
  }, []);

  const revokeCurrentAudioUrl = useCallback(() => {
    if (audioUrlRef.current) {
      URL.revokeObjectURL(audioUrlRef.current);
      audioUrlRef.current = null;
    }
    setAudioUrl(null);
  }, []);

  const stopMediaResources = useCallback(() => {
    if (recognitionRef.current) {
      recognitionRef.current.onresult = null;
      recognitionRef.current.onerror = null;
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore stop errors when already inactive
      }
      recognitionRef.current = null;
    }

    analyserRef.current = null;

    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }

    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
  }, []);

  // Cleanup strictly on unmount so changing audioUrl does not terminate active capture.
  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
      attemptIdRef.current += 1;
      detachAndStopRecorder();
      stopMediaResources();
      if (statusRef.current === 'requesting') {
        statusRef.current = 'idle';
        setStatus('idle');
      }
      if (audioUrlRef.current) {
        URL.revokeObjectURL(audioUrlRef.current);
        audioUrlRef.current = null;
      }
    };
  }, [detachAndStopRecorder, stopMediaResources]);

  useEffect(() => {
    if (status !== 'recording') return;
    const interval = window.setInterval(() => {
      setElapsedSeconds((prev) => prev + 1);
    }, 1000);
    return () => window.clearInterval(interval);
  }, [status]);

  const startBrowserSpeech = useCallback(() => {
    if (!enableBrowserSpeechAssist) return;
    const win = window as ExtendedWindow;
    const SpeechRec = win.SpeechRecognition || win.webkitSpeechRecognition;
    if (!SpeechRec) {
      setErrorKind('speech_unavailable');
      setErrorMessage(
        'Browser speech-to-text assist is not supported in this browser. Your audio is still recording and you can type your statement after stopping.'
      );
      return;
    }

    try {
      const rec = new SpeechRec();
      rec.lang = SPEECH_LANG_MAP[language];
      rec.continuous = true;
      rec.interimResults = true;

      let committed = committedSpeechRef.current;
      rec.onresult = (event) => {
        let interim = '';
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
          const piece = event.results[i][0]?.transcript || '';
          if (event.results[i].isFinal) {
            committed += `${piece} `;
            committedSpeechRef.current = committed;
          } else {
            interim += piece;
          }
        }
        const combined = (committed + interim).trim();
        if (combined) {
          hadBrowserSpeechRef.current = true;
          setTranscript(combined);
          setTranscriptOrigin('browser_speech');
        }
      };

      rec.onerror = (event) => {
        if (event.error === 'not-allowed') {
          setErrorKind('permission_denied');
          setErrorMessage('Microphone permission was denied for browser speech recognition.');
        } else if (event.error !== 'no-speech' && event.error !== 'aborted') {
          setErrorKind('speech_failed');
          setErrorMessage(
            `Browser speech assist encountered an error (${event.error}). Audio recording continues.`
          );
        }
      };

      rec.start();
      recognitionRef.current = rec;
    } catch {
      setErrorKind('speech_failed');
      setErrorMessage(
        'Could not start browser speech assist. Audio recording continues and you can type your statement manually.'
      );
    }
  }, [enableBrowserSpeechAssist, language]);

  const startRecording = useCallback(async () => {
    if (statusRef.current === 'requesting' || statusRef.current === 'recording') {
      return;
    }

    attemptIdRef.current += 1;
    const myAttemptId = attemptIdRef.current;

    setErrorKind(null);
    setErrorMessage('');
    setRecordedBlob(null);
    revokeCurrentAudioUrl();

    if (
      typeof navigator === 'undefined' ||
      !navigator.mediaDevices ||
      !navigator.mediaDevices.getUserMedia ||
      typeof MediaRecorder === 'undefined'
    ) {
      setErrorKind('unsupported');
      setErrorMessage(
        'This browser or context does not support microphone audio capture. Use a supported browser over HTTPS or localhost, or enter your report in text mode.'
      );
      return;
    }

    updateStatus('requesting');

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      // Reject late permission resolution if component unmounted or attempt was superseded/reset.
      if (!isMountedRef.current || attemptIdRef.current !== myAttemptId) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }

      streamRef.current = stream;
      chunksRef.current = [];

      const supportedMime = selectSupportedRecorderMimeType();
      const recorder = supportedMime
        ? new MediaRecorder(stream, { mimeType: supportedMime })
        : new MediaRecorder(stream);
      mediaRecorderRef.current = recorder;

      recorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          chunksRef.current.push(event.data);
        }
      };

      recorder.onerror = () => {
        stopMediaResources();
        if (!isMountedRef.current) return;
        updateStatus('idle');
        setErrorKind('recording_failed');
        setErrorMessage('Audio recording failed unexpectedly. Please try again.');
      };

      recorder.onstop = () => {
        if (!isMountedRef.current || attemptIdRef.current !== myAttemptId) return;
        stopMediaResources();
        const mime = recorder.mimeType || supportedMime || 'audio/webm';
        const blob = new Blob(chunksRef.current, { type: mime });
        if (blob.size === 0) {
          setRecordedBlob(null);
          revokeCurrentAudioUrl();
          setErrorKind('empty_recording');
          setErrorMessage('No audio data was captured. Please check your microphone and try again.');
          updateStatus('idle');
          return;
        }
        setRecordedMimeType(mime);
        setRecordedBlob(blob);
        const nextUrl = URL.createObjectURL(blob);
        if (audioUrlRef.current) {
          URL.revokeObjectURL(audioUrlRef.current);
        }
        audioUrlRef.current = nextUrl;
        setAudioUrl(nextUrl);
        updateStatus('review');
      };

      recorder.start(250);

      try {
        const win = window as ExtendedWindow;
        const AudioCtx = window.AudioContext || win.webkitAudioContext;
        if (AudioCtx) {
          const ctx = new AudioCtx();
          if (ctx.state === 'suspended') {
            void ctx.resume().catch(() => {});
          }
          audioCtxRef.current = ctx;
          const source = ctx.createMediaStreamSource(stream);
          const analyser = ctx.createAnalyser();
          analyser.fftSize = 128;
          analyser.smoothingTimeConstant = 0.82;
          source.connect(analyser);
          analyserRef.current = analyser;
        }
      } catch {
        analyserRef.current = null;
      }

      committedSpeechRef.current = '';
      hadBrowserSpeechRef.current = false;
      setElapsedSeconds(0);
      setTranscript('');
      setTranscriptOrigin('none');
      updateStatus('recording');
      startBrowserSpeech();
    } catch (err: unknown) {
      stopMediaResources();
      if (!isMountedRef.current || attemptIdRef.current !== myAttemptId) return;
      updateStatus('idle');
      const errName = err instanceof Error ? err.name : '';
      if (errName === 'NotAllowedError' || errName === 'PermissionDeniedError') {
        setErrorKind('permission_denied');
        setErrorMessage(
          'Microphone permission was denied. Allow microphone access in browser settings or switch to text drafting.'
        );
      } else if (errName === 'NotReadableError' || errName === 'AbortError') {
        setErrorKind('recording_failed');
        setErrorMessage(
          'The microphone appears busy or could not be opened. Close any other audio app and try again, or switch to text drafting.'
        );
      } else {
        setErrorKind('unsupported');
        setErrorMessage(
          'No accessible microphone was detected. Check your device settings or switch to text drafting.'
        );
      }
    }
  }, [revokeCurrentAudioUrl, startBrowserSpeech, stopMediaResources, updateStatus]);

  const pauseRecording = useCallback(() => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state === 'recording') {
      mediaRecorderRef.current.pause();
    }
    if (recognitionRef.current) {
      recognitionRef.current.onresult = null;
      recognitionRef.current.onerror = null;
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
      recognitionRef.current = null;
    }
    updateStatus('paused');
  }, [updateStatus]);

  const resumeRecording = useCallback(() => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state === 'paused') {
      mediaRecorderRef.current.resume();
    }
    startBrowserSpeech();
    updateStatus('recording');
  }, [startBrowserSpeech, updateStatus]);

  const stopRecording = useCallback(() => {
    const rec = mediaRecorderRef.current;
    if (rec && rec.state !== 'inactive') {
      updateStatus('finalizing');
      try {
        rec.stop();
      } catch {
        stopMediaResources();
        updateStatus('idle');
      }
      return;
    }
    stopMediaResources();
    updateStatus('idle');
  }, [stopMediaResources, updateStatus]);

  const resetRecording = useCallback(() => {
    attemptIdRef.current += 1;
    detachAndStopRecorder();
    stopMediaResources();
    revokeCurrentAudioUrl();
    committedSpeechRef.current = '';
    hadBrowserSpeechRef.current = false;
    setRecordedBlob(null);
    setElapsedSeconds(0);
    setTranscript('');
    setTranscriptOrigin('none');
    setErrorKind(null);
    setErrorMessage('');
    updateStatus('idle');
  }, [detachAndStopRecorder, revokeCurrentAudioUrl, stopMediaResources, updateStatus]);

  const updateTranscriptManually = useCallback((nextText: string) => {
    setTranscript(nextText);
    if (!nextText.trim()) {
      setTranscriptOrigin('none');
      return;
    }
    setTranscriptOrigin(hadBrowserSpeechRef.current ? 'citizen_corrected' : 'manual');
  }, []);

  return {
    status,
    elapsedSeconds,
    supportsPause,
    transcript,
    transcriptOrigin,
    errorKind,
    errorMessage,
    audioUrl,
    recordedBlob,
    recordedMimeType,
    analyserRef,
    startRecording,
    pauseRecording,
    resumeRecording,
    stopRecording,
    resetRecording,
    updateTranscriptManually,
  };
}
