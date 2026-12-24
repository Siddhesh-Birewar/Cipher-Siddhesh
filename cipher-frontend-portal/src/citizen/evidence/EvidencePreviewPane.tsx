import React, { useEffect, useState } from 'react';
import { File, FileAudio, FileText, Image as ImageIcon, Video, ZoomIn, ZoomOut, RotateCcw } from 'lucide-react';
import { LocalAttachmentId, LocalEvidenceAttachment } from '../domain/types';
import { isSafePlainTextAttachment } from './evidenceSelectors';

export interface EvidencePreviewLabels {
  zoomInAria: string;
  zoomOutAria: string;
  zoomResetAria: string;
  fitViewLabel: string;
  previewUnavailable: string;
  previewDecodeError: string;
  textPreviewTruncated: string;
  loadingTextPreview: string;
}

interface EvidencePreviewPaneProps {
  attachment: LocalEvidenceAttachment;
  labels: EvidencePreviewLabels;
  readTextPreview: (
    id: LocalAttachmentId
  ) => Promise<{ text: string; truncated: boolean } | null>;
}

/**
 * Lazy safe local media & document preview renderer.
 * Avoids eager decoding, never uses dangerouslySetInnerHTML, and isolates
 * decode errors cleanly behind a metadata-only fallback.
 */
export const EvidencePreviewPane: React.FC<EvidencePreviewPaneProps> = ({
  attachment,
  labels,
  readTextPreview,
}) => {
  const [zoomScale, setZoomScale] = useState(1);
  const [mediaDecodeError, setMediaDecodeError] = useState(false);
  const [textState, setTextState] = useState<{
    loading: boolean;
    text: string;
    truncated: boolean;
    failed: boolean;
  }>({ loading: false, text: '', truncated: false, failed: false });

  const isPlainText = isSafePlainTextAttachment(
    attachment.mimeType,
    attachment.fileName,
    attachment.category
  );

  useEffect(() => {
    setZoomScale(1);
    setMediaDecodeError(false);

    if (!isPlainText) {
      setTextState({ loading: false, text: '', truncated: false, failed: false });
      return;
    }

    let cancelled = false;
    setTextState({ loading: true, text: '', truncated: false, failed: false });
    void readTextPreview(attachment.localAttachmentId).then((res) => {
      if (cancelled) return;
      if (!res) {
        setTextState({ loading: false, text: '', truncated: false, failed: true });
        return;
      }
      setTextState({
        loading: false,
        text: res.text,
        truncated: res.truncated,
        failed: false,
      });
    });

    return () => {
      cancelled = true;
    };
  }, [attachment.localAttachmentId, isPlainText, readTextPreview]);

  if (mediaDecodeError) {
    return (
      <div className="p-6 rounded-[var(--citizen-radius-md)] border border-[var(--citizen-border)] bg-[var(--citizen-canvas)] flex flex-col items-center text-center gap-2">
        <File className="w-6 h-6 text-[var(--citizen-text-muted)]" aria-hidden="true" />
        <p className="text-xs text-[var(--citizen-text-secondary)] devanagari-safe">
          {labels.previewDecodeError}
        </p>
      </div>
    );
  }

  if (attachment.category === 'photo' && attachment.previewUrl) {
    return (
      <div className="rounded-[var(--citizen-radius-md)] border border-[var(--citizen-border)] bg-[var(--citizen-surface-pure)] overflow-hidden">
        <div className="px-3 py-1.5 border-b border-[var(--citizen-border)] bg-[var(--citizen-canvas)] flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[var(--citizen-text-muted)]">
            <ImageIcon className="w-3.5 h-3.5 text-[var(--citizen-navy)]" aria-hidden="true" />
            <span>{Math.round(zoomScale * 100)}%</span>
          </span>
          <div className="flex items-center gap-1">
            <button
              type="button"
              aria-label={labels.zoomOutAria}
              onClick={() => setZoomScale((s) => Math.max(1, Number((s - 0.25).toFixed(2))))}
              disabled={zoomScale <= 1}
              className="inline-flex items-center justify-center min-w-[32px] min-h-[32px] rounded border border-[var(--citizen-border)] bg-[var(--citizen-surface-pure)] text-[var(--citizen-navy)] disabled:opacity-40"
            >
              <ZoomOut className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
            <button
              type="button"
              aria-label={labels.zoomInAria}
              onClick={() => setZoomScale((s) => Math.min(2.5, Number((s + 0.25).toFixed(2))))}
              disabled={zoomScale >= 2.5}
              className="inline-flex items-center justify-center min-w-[32px] min-h-[32px] rounded border border-[var(--citizen-border)] bg-[var(--citizen-surface-pure)] text-[var(--citizen-navy)] disabled:opacity-40"
            >
              <ZoomIn className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
            {zoomScale !== 1 && (
              <button
                type="button"
                aria-label={labels.zoomResetAria}
                onClick={() => setZoomScale(1)}
                className="inline-flex items-center gap-1 px-2 min-h-[32px] rounded border border-[var(--citizen-border)] bg-[var(--citizen-surface-pure)] text-[11px] font-medium text-[var(--citizen-navy)]"
              >
                <RotateCcw className="w-3 h-3" aria-hidden="true" />
                <span>{labels.fitViewLabel}</span>
              </button>
            )}
          </div>
        </div>
        <div className="max-h-64 overflow-auto flex items-center justify-center p-2 bg-[var(--citizen-surface)]">
          <img
            src={attachment.previewUrl}
            alt={attachment.fileName}
            onError={() => setMediaDecodeError(true)}
            style={
              zoomScale > 1
                ? { transform: `scale(${zoomScale})`, transformOrigin: 'center center' }
                : undefined
            }
            className="max-h-56 w-auto max-w-full object-contain transition-transform duration-150"
          />
        </div>
      </div>
    );
  }

  if (attachment.category === 'video' && attachment.previewUrl) {
    return (
      <div className="rounded-[var(--citizen-radius-md)] border border-[var(--citizen-border)] bg-[var(--citizen-navy-deep)] overflow-hidden">
        <video
          src={attachment.previewUrl}
          controls
          playsInline
          preload="metadata"
          onError={() => setMediaDecodeError(true)}
          className="max-h-64 w-full"
        />
      </div>
    );
  }

  if (attachment.category === 'audio' && attachment.previewUrl) {
    return (
      <div className="p-4 rounded-[var(--citizen-radius-md)] border border-[var(--citizen-border)] bg-[var(--citizen-canvas)] space-y-2">
        <div className="flex items-center gap-2 text-xs font-medium text-[var(--citizen-navy)]">
          <FileAudio className="w-4 h-4 text-[var(--citizen-brass-text)]" aria-hidden="true" />
          <span className="truncate">{attachment.fileName}</span>
        </div>
        <audio
          src={attachment.previewUrl}
          controls
          preload="metadata"
          onError={() => setMediaDecodeError(true)}
          className="w-full h-9"
        />
      </div>
    );
  }

  if (isPlainText) {
    return (
      <div className="rounded-[var(--citizen-radius-md)] border border-[var(--citizen-border)] bg-[var(--citizen-surface-pure)] overflow-hidden">
        {textState.loading ? (
          <p className="p-4 text-xs text-[var(--citizen-text-muted)] devanagari-safe">
            {labels.loadingTextPreview}
          </p>
        ) : textState.failed ? (
          <p className="p-4 text-xs text-[var(--citizen-text-muted)] devanagari-safe">
            {labels.previewUnavailable}
          </p>
        ) : (
          <>
            <pre className="p-3.5 max-h-56 overflow-auto text-xs font-mono text-[var(--citizen-navy)] whitespace-pre-wrap break-words leading-relaxed">
              {textState.text}
            </pre>
            {textState.truncated && (
              <p className="px-3.5 py-1.5 border-t border-[var(--citizen-border)] bg-[var(--citizen-canvas)] text-[11px] text-[var(--citizen-text-muted)] devanagari-safe">
                {labels.textPreviewTruncated}
              </p>
            )}
          </>
        )}
      </div>
    );
  }

  const FallbackIcon =
    attachment.category === 'video'
      ? Video
      : attachment.category === 'audio'
      ? FileAudio
      : attachment.category === 'pdf'
      ? FileText
      : File;

  return (
    <div className="p-6 rounded-[var(--citizen-radius-md)] border border-[var(--citizen-border)] bg-[var(--citizen-canvas)] flex flex-col items-center text-center gap-2">
      <FallbackIcon className="w-6 h-6 text-[var(--citizen-text-muted)]" aria-hidden="true" />
      <p className="text-xs text-[var(--citizen-text-secondary)] devanagari-safe">
        {labels.previewUnavailable}
      </p>
    </div>
  );
};
