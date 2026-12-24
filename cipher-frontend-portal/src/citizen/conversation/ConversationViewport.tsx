import React, { useEffect, useRef, useState } from 'react';
import { ArrowDown } from 'lucide-react';
import { LanguageCode } from '../../types/cipher';
import {
  ContextualActionHint,
  IntakeMessage,
  LocalEvidenceAttachment,
  ServiceError,
} from '../domain/types';
import { getAttachmentsForStatement } from '../evidence/evidenceSelectors';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { AssistantMessage } from './AssistantMessage';
import { CitizenMessage } from './CitizenMessage';
import { ConversationNotice } from './ConversationNotice';

interface ConversationViewportProps {
  messages: IntakeMessage[];
  attachments?: LocalEvidenceAttachment[];
  language: LanguageCode;
  intakeAvailable: boolean;
  intakeError: ServiceError | null;
  onDismissError: () => void;
  onOpenReview: () => void;
  onTriggerActionHint?: (hint: ContextualActionHint) => void;
}

export const ConversationViewport: React.FC<ConversationViewportProps> = ({
  messages,
  attachments = [],
  language,
  intakeAvailable,
  intakeError,
  onDismissError,
  onOpenReview,
  onTriggerActionHint,
}) => {
  const scrollRef = useRef<HTMLDivElement>(null);
  const prevCountRef = useRef(messages.length);
  const pinnedToBottomRef = useRef(true);
  const [showJumpButton, setShowJumpButton] = useState(false);

  const copy = CITIZEN_COPY[language].conversation;

  const handleScroll = () => {
    const el = scrollRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    const nearBottom = distanceFromBottom < 120;
    pinnedToBottomRef.current = nearBottom;
    setShowJumpButton(!nearBottom && messages.length > 0);
  };

  useEffect(() => {
    const el = scrollRef.current;
    const grew = messages.length > prevCountRef.current;
    prevCountRef.current = messages.length;
    if (!el || !grew) return;

    if (pinnedToBottomRef.current) {
      el.scrollTop = el.scrollHeight;
    } else {
      setShowJumpButton(true);
    }
  }, [messages.length]);

  const jumpToBottom = () => {
    const el = scrollRef.current;
    if (!el) return;
    el.scrollTop = el.scrollHeight;
    pinnedToBottomRef.current = true;
    setShowJumpButton(false);
  };

  return (
    <div className="relative flex-1 min-h-0 flex flex-col">
      <div
        ref={scrollRef}
        onScroll={handleScroll}
        role="log"
        aria-live="polite"
        aria-label={copy.conversationLogAria}
        className="flex-1 min-h-0 overflow-y-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8"
      >
        <div className="max-w-[840px] 2xl:max-w-[880px] mx-auto space-y-5">
          {messages.map((msg, idx) => {
            const isNewest = idx === messages.length - 1;
            if (msg.sender === 'citizen') {
              const linked = getAttachmentsForStatement(attachments, msg);
              return (
                <CitizenMessage
                  key={msg.id}
                  message={msg}
                  language={language}
                  linkedAttachments={linked}
                  animateArrival={isNewest}
                />
              );
            }
            return (
              <AssistantMessage
                key={msg.id}
                message={msg}
                animateArrival={isNewest}
                onTriggerActionHint={onTriggerActionHint}
              />
            );
          })}

          <ConversationNotice
            language={language}
            intakeAvailable={intakeAvailable}
            intakeError={intakeError}
            onDismissError={onDismissError}
            onOpenReview={onOpenReview}
          />
        </div>
      </div>

      {showJumpButton && (
        <div className="pointer-events-none absolute inset-x-0 bottom-3 flex justify-center">
          <button
            type="button"
            onClick={jumpToBottom}
            className="pointer-events-auto inline-flex items-center gap-1.5 px-3.5 min-h-[36px] rounded-full bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border-strong)] shadow-[var(--citizen-shadow-soft)] text-xs font-semibold text-[var(--citizen-navy)] hover:bg-[var(--citizen-stone)] transition-colors"
          >
            <ArrowDown className="w-3.5 h-3.5" aria-hidden="true" />
            <span className="devanagari-safe">{copy.scrollToLatest}</span>
          </button>
        </div>
      )}
    </div>
  );
};
