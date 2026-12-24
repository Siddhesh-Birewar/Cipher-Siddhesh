import React, { useEffect, useRef } from 'react';
import { ArrowUp, Mic, Plus } from 'lucide-react';
import { LanguageCode } from '../../types/cipher';
import { AttachmentMenu } from '../contextual/AttachmentMenu';
import { useContextualSurface } from '../contextual/ContextualSurfaceContext';
import { getUncommittedComposerAttachments } from '../evidence/evidenceSelectors';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { useCitizenDraft } from '../state/CitizenDraftContext';
import { useCitizenServices } from '../state/CitizenServicesContext';
import { ConversationAttachment } from './ConversationAttachment';
import { ProcessingModeSelector } from './ProcessingModeSelector';

interface ConversationComposerProps {
  value: string;
  onChange: (next: string) => void;
  onSubmit: (text: string) => Promise<void> | void;
  language: LanguageCode;
  isSubmitting: boolean;
  isWelcome?: boolean;
}

/**
 * Single primary unified composer shared across Welcome and Active Conversation.
 * Exact left-to-right arrangement:
 *   [ + ] [ Online/Offline ] [ Flexible input area ] [ Send ]
 * Maintains textarea DOM identity, autosize behavior, IME composition safety,
 * staged attachment chips, and contextual attachment/voice triggers.
 */
export const ConversationComposer: React.FC<ConversationComposerProps> = ({
  value,
  onChange,
  onSubmit,
  language,
  isSubmitting,
  isWelcome = false,
}) => {
  const { capabilities } = useCitizenServices();
  const { attachments, removeEvidenceFile } = useCitizenDraft();
  const { activeSurface, openSurface, closeSurface } = useContextualSurface();

  const copy = CITIZEN_COPY[language].composer;
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const attachBtnRef = useRef<HTMLButtonElement>(null);
  const voiceBtnRef = useRef<HTMLButtonElement>(null);
  const isComposingRef = useRef(false);
  const justSubmittedByEnterRef = useRef(false);

  const uncommittedAttachments = getUncommittedComposerAttachments(attachments);
  const canSend = value.trim().length > 0 && !isSubmitting;

  // Natural textarea autosize capped at 200px before internal scroll
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    const isSmallScreen = typeof window !== 'undefined' && window.innerWidth < 640;
    const floorHeight = isWelcome && !isSmallScreen ? 44 : 40;
    el.style.height = 'auto';
    const nextHeight = Math.min(200, Math.max(floorHeight, el.scrollHeight));
    el.style.height = `${nextHeight}px`;
  }, [isWelcome, value]);

  const triggerSubmit = () => {
    const trimmed = value.trim();
    if (!trimmed || isSubmitting) return;
    void onSubmit(trimmed);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.nativeEvent.isComposing || isComposingRef.current) return;
    if (e.key === 'Enter' && !e.shiftKey) {
      // Preserve normal multiline Enter on mobile/touch-only viewports; submit on desktop Enter
      const isTouchOnly =
        typeof window !== 'undefined' &&
        window.matchMedia('(hover: none) and (pointer: coarse)').matches;
      if (!isTouchOnly) {
        e.preventDefault();
        justSubmittedByEnterRef.current = true;
        window.setTimeout(() => {
          justSubmittedByEnterRef.current = false;
        }, 80);
        triggerSubmit();
      }
    }
  };

  const handleKeyUp = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      justSubmittedByEnterRef.current = false;
    }
  };

  const handleTextChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const next = e.target.value;
    if (justSubmittedByEnterRef.current && next.replace(/\r?\n/g, '') === '') {
      e.target.value = '';
      onChange('');
      return;
    }
    onChange(next);
  };

  return (
    <div className="relative w-full max-w-[840px] 2xl:max-w-[880px] mx-auto">
      <form
        onSubmit={(e) => {
          e.preventDefault();
          triggerSubmit();
        }}
        className="relative rounded-[20px] sm:rounded-[var(--citizen-radius-composer)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border-interactive)] focus-within:border-[var(--citizen-navy)] focus-within:ring-[3px] focus-within:ring-[var(--citizen-brass)]/40 shadow-[var(--citizen-composer-shadow)] focus-within:shadow-[var(--citizen-composer-focus-shadow)] px-2.5 py-2.5 sm:px-3.5 sm:py-3.5 transition-[border-color,box-shadow] duration-[160ms]"
      >
        {uncommittedAttachments.length > 0 && (
          <div className="mb-2.5 pb-2.5 border-b border-[var(--citizen-border)] flex flex-wrap gap-2 px-1">
            {uncommittedAttachments.map((att) => (
              <ConversationAttachment
                key={att.localAttachmentId}
                attachment={att}
                language={language}
                onInspect={(id, el) =>
                  openSurface('evidence', el, { selectedAttachmentId: id })
                }
                onRemove={removeEvidenceFile}
              />
            ))}
          </div>
        )}

        <div className="flex items-end gap-1.5 sm:gap-2.5">
          {/* 1. + Attachment button */}
          <div className="relative shrink-0">
            <button
              ref={attachBtnRef}
              type="button"
              aria-label={copy.addAttachmentAria}
              aria-expanded={activeSurface === 'attachment-menu'}
              aria-haspopup="menu"
              onClick={() => {
                if (activeSurface === 'attachment-menu') {
                  closeSurface();
                } else {
                  openSurface('attachment-menu', attachBtnRef.current);
                }
              }}
              className="inline-flex items-center justify-center w-10 h-10 sm:w-11 sm:h-11 rounded-[12px] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border-strong)] hover:border-[var(--citizen-navy)] text-[var(--citizen-navy)] transition-colors"
            >
              <Plus className="w-4 h-4" aria-hidden="true" />
            </button>

            <AttachmentMenu language={language} anchorRef={attachBtnRef} />
          </div>

          {/* 2. Integrated Online/Offline model selector */}
          <ProcessingModeSelector language={language} />

          {/* 3. Flexible input area */}
          <label htmlFor="citizen-unified-composer" className="sr-only">
            {copy.inputLabel}
          </label>
          <textarea
            ref={textareaRef}
            id="citizen-unified-composer"
            rows={1}
            value={value}
            onChange={handleTextChange}
            onKeyDown={handleKeyDown}
            onKeyUp={handleKeyUp}
            onCompositionStart={() => {
              isComposingRef.current = true;
            }}
            onCompositionEnd={() => {
              isComposingRef.current = false;
            }}
            placeholder={copy.placeholder}
            className={`citizen-composer-input flex-1 min-w-0 max-h-[200px] bg-transparent border-0 resize-none px-1.5 sm:px-2 py-2 sm:py-2.5 text-[15px] sm:text-[16px] text-[var(--citizen-navy)] placeholder:text-[var(--citizen-text-muted)] leading-[1.5] devanagari-safe ${
              value.length === 0 ? 'overflow-hidden' : ''
            } ${isWelcome ? 'min-h-[40px] sm:min-h-[44px]' : 'min-h-[40px]'}`}
          />

          {/* 4. Right actions — Voice (desktop) & Send button */}
          <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
            <button
              ref={voiceBtnRef}
              type="button"
              aria-label={copy.voiceAria}
              aria-expanded={activeSurface === 'voice'}
              onClick={() => openSurface('voice', voiceBtnRef.current)}
              className="hidden sm:inline-flex items-center justify-center w-11 h-11 rounded-[12px] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border-strong)] hover:border-[var(--citizen-navy)] text-[var(--citizen-navy)] transition-colors"
            >
              <Mic className="w-4 h-4 text-[var(--citizen-brass-text)]" aria-hidden="true" />
            </button>

            <button
              type="submit"
              disabled={!canSend}
              aria-label={
                capabilities.intake.available ? copy.sendOnlineAria : copy.sendLocalAria
              }
              className="inline-flex items-center justify-center w-10 h-10 sm:w-11 sm:h-11 rounded-[12px] bg-[var(--citizen-navy)] hover:bg-[var(--citizen-navy-hover)] active:bg-[var(--citizen-navy-deep)] disabled:bg-[var(--citizen-disabled-bg)] disabled:text-[var(--citizen-disabled-text)] text-white transition-colors disabled:cursor-not-allowed"
            >
              <ArrowUp className="w-4 h-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      </form>
    </div>
  );
};
