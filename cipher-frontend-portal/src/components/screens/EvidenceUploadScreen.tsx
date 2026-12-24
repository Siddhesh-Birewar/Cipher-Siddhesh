import React, { useRef, useState } from 'react';
import {
  UploadCloud,
  Image as ImageIcon,
  Video,
  FileAudio,
  FileText,
  File,
  Trash2,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  ShieldCheck,
  History,
  FileCheck2,
  Sparkles,
  ArrowRight,
  ArrowLeft,
  Info,
  Replace,
} from 'lucide-react';
import { EvidenceCategory, EvidenceItem, LanguageCode, ReportStep } from '../../types/cipher';
import { UI_COPY } from '../../data/translations';

interface EvidenceUploadScreenProps {
  language: LanguageCode;
  evidenceItems: EvidenceItem[];
  onAddFiles: (files: FileList) => string | null;
  onReplaceItem: (id: string, file: File) => string | null;
  onSimulateUploadState: (preset: 'progress' | 'complete' | 'error') => void;
  onRetryItem: (id: string) => void;
  onRemoveItem: (id: string) => void;
  onUpdateDescription: (id: string, desc: string) => void;
  onNavigateStep: (step: ReportStep) => void;
}

export const EvidenceUploadScreen: React.FC<EvidenceUploadScreenProps> = ({
  language,
  evidenceItems,
  onAddFiles,
  onReplaceItem,
  onSimulateUploadState,
  onRetryItem,
  onRemoveItem,
  onUpdateDescription,
  onNavigateStep,
}) => {
  const copy = UI_COPY[language];
  const fileInputRef = useRef<HTMLInputElement>(null);
  const replaceInputRef = useRef<HTMLInputElement>(null);
  const [replaceTargetId, setReplaceTargetId] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  const formatSummary = 'JPG, PNG, MP4, MOV, MP3, WAV, PDF, DOC/DOCX, TXT · Up to 50 MB per file';

  const getCategoryIcon = (category: EvidenceCategory) => {
    switch (category) {
      case 'photo':
        return <ImageIcon className="w-5 h-5 text-[#17283E]" />;
      case 'video':
        return <Video className="w-5 h-5 text-[#17283E]" />;
      case 'audio':
        return <FileAudio className="w-5 h-5 text-[#B38B52]" />;
      case 'pdf':
        return <FileText className="w-5 h-5 text-[#17283E]" />;
      default:
        return <File className="w-5 h-5 text-[#697586]" />;
    }
  };

  const handleFilesSelected = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const err = onAddFiles(files);
    setValidationError(err);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    handleFilesSelected(e.dataTransfer.files);
  };

  return (
    <section
      aria-labelledby="evidence-upload-heading"
      className="max-w-[1240px] mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-10"
    >
      {/* Hidden input for Replace action */}
      <input
        ref={replaceInputRef}
        type="file"
        accept="image/*,video/*,audio/*,.pdf,.doc,.docx,.txt"
        className="sr-only"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f && replaceTargetId) {
            const err = onReplaceItem(replaceTargetId, f);
            setValidationError(err);
          }
          setReplaceTargetId(null);
          e.target.value = '';
        }}
      />

      {/* Header */}
      <div className="max-w-2xl mb-7">
        <h1
          id="evidence-upload-heading"
          className="font-heading text-[26px] sm:text-[32px] font-bold text-[#17283E] devanagari-safe"
        >
          {copy.evidenceHeading}
        </h1>
        <p className="mt-2 text-[15px] text-[#697586] leading-relaxed devanagari-safe">
          {copy.evidenceSubheading}
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left 8 Columns: Drag-and-Drop Zone + Uploaded File Cards */}
        <div className="lg:col-span-8 space-y-6">
          {validationError && (
            <div
              role="alert"
              className="p-4 rounded-2xl bg-[#FCF3F2] border border-[#B94B47]/40 flex items-start justify-between gap-3 text-xs sm:text-sm text-[#B94B47]"
            >
              <div className="flex items-start gap-2.5">
                <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{validationError}</span>
              </div>
              <button
                type="button"
                onClick={() => setValidationError(null)}
                className="font-semibold underline shrink-0"
              >
                Dismiss
              </button>
            </div>
          )}

          {/* Large Drag-and-Drop Upload Zone */}
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            className={`rounded-2xl border-2 border-dashed p-7 sm:p-9 text-center transition-all bg-white ${
              isDragging
                ? 'border-[#B38B52] bg-[#F6F1E7]/60'
                : 'border-[#E8E4DC] hover:border-[#B38B52]/70'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept="image/*,video/*,audio/*,.pdf,.doc,.docx,.txt"
              onChange={(e) => {
                handleFilesSelected(e.target.files);
                e.target.value = '';
              }}
              className="sr-only"
              id="cipher-evidence-file-input"
            />

            <div className="w-14 h-14 rounded-2xl bg-[#F8F7F3] border border-[#E8E4DC] mx-auto flex items-center justify-center text-[#17283E]">
              <UploadCloud className="w-6 h-6 text-[#B38B52]" />
            </div>

            <h2 className="mt-4 font-heading text-lg font-bold text-[#17283E]">
              Drag and drop files here, or browse from your device
            </h2>
            <p className="mt-1.5 text-xs sm:text-sm text-[#697586]">
              {formatSummary}
            </p>

            <div className="mt-5 flex justify-center">
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="px-6 min-h-[44px] rounded-xl bg-[#17283E] hover:bg-[#1F3552] text-white text-sm font-semibold transition-colors"
              >
                Choose Files
              </button>
            </div>
          </div>

          {/* Uploaded File Preview Cards */}
          <div className="space-y-3.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-heading text-base font-bold text-[#17283E]">
                Attached Files ({evidenceItems.length})
              </h3>
              <span className="text-xs text-[#697586]">
                Optional — you can also add files later in Case Workspace.
              </span>
            </div>

            {evidenceItems.length > 0 && (
              evidenceItems.map((item) => (
                <div
                  key={item.id}
                  className={`p-4 sm:p-5 rounded-2xl bg-white border transition-colors ${
                    item.status === 'error'
                      ? 'border-[#B94B47]/60 bg-[#FCF3F2]/30'
                      : 'border-[#E8E4DC]'
                  }`}
                >
                  <div className="flex items-start gap-3.5">
                    <div className="w-12 h-12 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] flex items-center justify-center shrink-0">
                      {getCategoryIcon(item.category)}
                    </div>

                    <div className="flex-1 min-w-0">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="min-w-0">
                          <h4 className="font-heading text-sm font-bold text-[#17283E] truncate">
                            {item.name}
                          </h4>
                          <div className="mt-0.5 flex flex-wrap items-center gap-2 font-mono text-[11px] text-[#697586]">
                            <span>{item.mimeLabel}</span>
                            <span>•</span>
                            <span>{item.sizeLabel}</span>
                            <span>•</span>
                            <span>{item.uploadedAt}</span>
                          </div>
                        </div>

                        {/* Status Badge + Replace + Remove */}
                        <div className="flex items-center gap-1.5">
                          {item.status === 'complete' && (
                            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-[#EDF6F4] text-[#287B69]">
                              <CheckCircle2 className="w-3.5 h-3.5" />
                              Staged (Unverified)
                            </span>
                          )}
                          {item.status === 'uploading' && (
                            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-[#FBF5EA] text-[#946615]">
                              <span className="w-2 h-2 rounded-full bg-[#C58A25] animate-ping" />
                              Uploading {item.progress}%
                            </span>
                          )}
                          {item.status === 'error' && (
                            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-[#FCF3F2] text-[#B94B47]">
                              <AlertTriangle className="w-3.5 h-3.5" />
                              Upload failed
                            </span>
                          )}

                          <button
                            type="button"
                            onClick={() => {
                              setReplaceTargetId(item.id);
                              replaceInputRef.current?.click();
                            }}
                            aria-label={`Replace ${item.name}`}
                            title="Replace file"
                            className="inline-flex items-center justify-center w-9 h-9 rounded-lg text-[#697586] hover:text-[#17283E] hover:bg-[#F8F7F3] transition-colors"
                          >
                            <Replace className="w-4 h-4" />
                          </button>

                          <button
                            type="button"
                            onClick={() => onRemoveItem(item.id)}
                            aria-label={`Remove ${item.name}`}
                            title="Remove file"
                            className="inline-flex items-center justify-center w-9 h-9 rounded-lg text-[#697586] hover:text-[#B94B47] hover:bg-[#FCF3F2] transition-colors"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      </div>

                      {/* Inline Media Preview (Image / Video / Audio) */}
                      {item.previewUrl && item.category === 'photo' && (
                        <div className="mt-3 overflow-hidden rounded-xl border border-[#E8E4DC] bg-[#F8F7F3]">
                          <img
                            src={item.previewUrl}
                            alt={item.name}
                            className="max-h-56 w-full object-contain bg-[#F8F7F3]"
                          />
                        </div>
                      )}
                      {item.previewUrl && item.category === 'video' && (
                        <div className="mt-3 overflow-hidden rounded-xl border border-[#E8E4DC] bg-[#17283E]">
                          <video src={item.previewUrl} controls className="max-h-56 w-full" />
                        </div>
                      )}
                      {item.previewUrl && item.category === 'audio' && (
                        <div className="mt-3 rounded-xl border border-[#E8E4DC] bg-[#F8F7F3] p-2.5">
                          <audio src={item.previewUrl} controls className="w-full h-9" />
                        </div>
                      )}

                      {/* Progress Bar */}
                      {item.status === 'uploading' && (
                        <div className="mt-3 w-full h-1.5 rounded-full bg-[#EAE6DE] overflow-hidden">
                          <div
                            className="h-full bg-[#B38B52] transition-all duration-300"
                            style={{ width: `${item.progress}%` }}
                          />
                        </div>
                      )}

                      {/* Error Message + Retry */}
                      {item.status === 'error' && (
                        <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 p-2.5 rounded-xl bg-[#FCF3F2] border border-[#B94B47]/25 text-xs text-[#B94B47]">
                          <span>
                            {item.errorMessage ||
                              'Network interruption while staging file.'}
                          </span>
                          <button
                            type="button"
                            onClick={() => onRetryItem(item.id)}
                            className="inline-flex items-center gap-1 font-semibold underline underline-offset-2"
                          >
                            <RefreshCw className="w-3.5 h-3.5" />
                            Retry upload
                          </button>
                        </div>
                      )}

                      {/* Optional Citizen Description Field */}
                      {item.status === 'complete' && (
                        <div className="mt-3.5 space-y-2.5">
                          <div>
                            <label
                              htmlFor={`desc-${item.id}`}
                              className="block text-xs font-medium text-[#697586] mb-1"
                            >
                              Evidence description (in your own words)
                            </label>
                            <input
                              id={`desc-${item.id}`}
                              type="text"
                              value={item.citizenDescription}
                              onChange={(e) =>
                                onUpdateDescription(item.id, e.target.value)
                              }
                              placeholder="e.g., Retail tax invoice showing handset serial & IMEI number"
                              className="w-full min-h-[40px] px-3 py-1.5 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] focus:bg-white focus:border-[#17283E] focus:outline-none text-sm text-[#17283E]"
                            />
                          </div>

                          {item.aiSuggestedSummary && (
                            <div className="p-2.5 rounded-xl bg-[#F6F1E7]/70 border border-[#B38B52]/30 flex items-start gap-2 text-xs text-[#17283E]">
                              <Sparkles className="w-3.5 h-3.5 text-[#B38B52] shrink-0 mt-0.5" />
                              <div>
                                <span className="font-semibold text-[#8A6836]">
                                  AI Extraction Suggestion (Unverified):{' '}
                                </span>
                                <span className="text-[#697586]">
                                  {item.aiSuggestedSummary}
                                </span>
                              </div>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>

          {/* Bottom Navigation Bar */}
          <div className="pt-4 flex flex-col-reverse sm:flex-row items-stretch sm:items-center justify-between gap-3">
            <button
              type="button"
              onClick={() => onNavigateStep('ai-chat')}
              className="inline-flex items-center justify-center gap-2 px-5 min-h-[48px] rounded-xl bg-white hover:bg-[#F8F7F3] border border-[#E8E4DC] text-sm font-semibold text-[#17283E]"
            >
              <ArrowLeft className="w-4 h-4" />
              <span>Back to AI Conversation</span>
            </button>

            <button
              type="button"
              onClick={() => onNavigateStep('review-report')}
              className="inline-flex items-center justify-center gap-2 px-6 min-h-[48px] rounded-xl bg-[#17283E] hover:bg-[#1F3552] text-white text-sm font-semibold transition-colors devanagari-safe"
            >
              <span>{copy.reviewCta}</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Right 4 Columns: Clean Safeguards & AI Transparency Card */}
        <aside className="lg:col-span-4 lg:sticky lg:top-[96px]">
          <div className="bg-white rounded-2xl border border-[#E8E4DC] p-5 sm:p-6 space-y-5">
            <div>
              <h2 className="font-heading text-base font-bold text-[#17283E]">
                Evidence Handling & Safeguards
              </h2>
              <p className="mt-1 text-xs sm:text-sm text-[#697586] leading-relaxed">
                Your files are preserved in original form and remain private to your report.
              </p>
            </div>

            <div className="space-y-3.5 pt-4 border-t border-[#E8E4DC]">
              <div className="flex items-start gap-3">
                <div className="w-8 h-8 rounded-lg bg-[#EDF6F4] text-[#287B69] flex items-center justify-center shrink-0">
                  <FileCheck2 className="w-4 h-4" />
                </div>
                <div>
                  <p className="text-sm font-semibold text-[#17283E]">Original files preserved</p>
                  <p className="text-xs text-[#697586]">
                    Never altered, cropped, or overwritten.
                  </p>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <div className="w-8 h-8 rounded-lg bg-[#EDF6F4] text-[#287B69] flex items-center justify-center shrink-0">
                  <ShieldCheck className="w-4 h-4" />
                </div>
                <div>
                  <p className="text-sm font-semibold text-[#17283E]">Private until submission</p>
                  <p className="text-xs text-[#697586]">
                    Shared only after you review and confirm your grievance.
                  </p>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <div className="w-8 h-8 rounded-lg bg-[#EDF6F4] text-[#287B69] flex items-center justify-center shrink-0">
                  <History className="w-4 h-4" />
                </div>
                <div>
                  <p className="text-sm font-semibold text-[#17283E]">Timestamped receipt</p>
                  <p className="text-xs text-[#697586]">
                    Upload log recorded with your acknowledgement.
                  </p>
                </div>
              </div>
            </div>

            <div className="p-3.5 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] flex items-start gap-2.5">
              <Info className="w-4 h-4 text-[#B38B52] shrink-0 mt-0.5" />
              <p className="text-xs text-[#697586] leading-relaxed">
                Uploading a file does not verify its metadata or authenticity. Any AI-extracted text or descriptions are unverified suggestions.
              </p>
            </div>
          </div>
        </aside>
      </div>
    </section>
  );
};
