import React from 'react';
import { FileCheck2, Mic, Paperclip, Reply } from 'lucide-react';
import { CipherLogoMark } from '../../components/BrandMark';
import { ContextualActionHint, IntakeMessage } from '../domain/types';

interface AssistantMessageProps {
  message: IntakeMessage;
  animateArrival?: boolean;
  onTriggerActionHint?: (hint: ContextualActionHint) => void;
}

/**
 * Renders genuine backend-originated assistant messages using plain safe text only
 * alongside the exact original `CipherLogoMark` emblem and closed-allowlist action hints.
 * Never executes HTML or inserts scripted replies.
 */
export const AssistantMessage: React.FC<AssistantMessageProps> = ({
  message,
  animateArrival = false,
  onTriggerActionHint,
}) => {
  const getHintIcon = (kind: ContextualActionHint['kind']) => {
    switch (kind) {
      case 'attach_document':
        return <Paperclip className="w-3.5 h-3.5 text-[var(--citizen-brass-text)]" aria-hidden="true" />;
      case 'record_voice':
        return <Mic className="w-3.5 h-3.5 text-[var(--citizen-brass-text)]" aria-hidden="true" />;
      case 'open_review':
        return <FileCheck2 className="w-3.5 h-3.5 text-[var(--citizen-brass-text)]" aria-hidden="true" />;
      default:
        return <Reply className="w-3.5 h-3.5 text-[var(--citizen-brass-text)]" aria-hidden="true" />;
    }
  };

  return (
    <div className={`flex items-start gap-3.5 ${animateArrival ? 'citizen-message-enter' : ''}`}>
      <div className="pt-0.5 shrink-0">
        <CipherLogoMark size={26} />
      </div>
      <article
        aria-label="CIPHER response"
        className="flex-1 min-w-0 max-w-[88%] space-y-2.5 pt-0.5"
      >
        <div className="flex items-center gap-2 text-xs font-semibold text-[var(--citizen-navy)]">
          <span className="font-brand tracking-wider">CIPHER</span>
          {message.timestamp && (
            <span className="font-mono text-[11px] font-normal text-[var(--citizen-text-muted)]">
              {message.timestamp}
            </span>
          )}
        </div>
        <p className="text-[15px] leading-[1.7] text-[var(--citizen-navy)] whitespace-pre-wrap break-words devanagari-safe">
          {message.text}
        </p>

        {message.actionHints && message.actionHints.length > 0 && onTriggerActionHint && (
          <div className="flex flex-wrap gap-2 pt-1">
            {message.actionHints.map((hint) => (
              <button
                key={`${hint.kind}-${hint.label}`}
                type="button"
                onClick={() => onTriggerActionHint(hint)}
                className="inline-flex items-center gap-1.5 px-3 min-h-[38px] rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border-strong)] hover:border-[var(--citizen-navy)] text-xs font-semibold text-[var(--citizen-navy)] transition-colors devanagari-safe"
              >
                {getHintIcon(hint.kind)}
                <span>{hint.label}</span>
              </button>
            ))}
          </div>
        )}
      </article>
    </div>
  );
};
