import React, { useEffect, useRef } from 'react';
import { FilePlus2, ImagePlus, Mic } from 'lucide-react';
import { LanguageCode } from '../../types/cipher';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { useContextualSurface } from './ContextualSurfaceContext';

interface AttachmentMenuProps {
  language: LanguageCode;
  anchorRef: React.RefObject<HTMLButtonElement | null>;
}

/**
 * Anchored composer attachment popover.
 * Exposes exactly three supported actions: Add documents, Add photographs, and Record your voice.
 */
export const AttachmentMenu: React.FC<AttachmentMenuProps> = ({
  language,
  anchorRef,
}) => {
  const { activeSurface, openSurface, closeSurface } = useContextualSurface();
  const menuRef = useRef<HTMLDivElement>(null);
  const firstItemRef = useRef<HTMLButtonElement>(null);
  const copy = CITIZEN_COPY[language].surfaces;
  const open = activeSurface === 'attachment-menu';

  useEffect(() => {
    if (!open) return;
    firstItemRef.current?.focus();

    const handleMouseDown = (e: MouseEvent) => {
      const target = e.target as Node;
      if (
        menuRef.current &&
        !menuRef.current.contains(target) &&
        (!anchorRef.current || !anchorRef.current.contains(target))
      ) {
        closeSurface();
      }
    };

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        closeSurface();
        return;
      }
      if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && menuRef.current) {
        e.preventDefault();
        const items = Array.from(
          menuRef.current.querySelectorAll<HTMLButtonElement>('[role="menuitem"]')
        );
        const idx = items.indexOf(document.activeElement as HTMLButtonElement);
        if (idx === -1) {
          items[0]?.focus();
          return;
        }
        const nextIdx =
          e.key === 'ArrowDown'
            ? (idx + 1) % items.length
            : (idx - 1 + items.length) % items.length;
        items[nextIdx]?.focus();
      }
    };

    document.addEventListener('mousedown', handleMouseDown);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleMouseDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [anchorRef, closeSurface, open]);

  if (!open) return null;

  return (
    <div
      ref={menuRef}
      role="menu"
      aria-label={copy.evidenceTitle}
      className="absolute left-0 bottom-[calc(100%+10px)] z-[56] w-[288px] max-w-[calc(100vw-32px)] rounded-[var(--citizen-radius-panel)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border)] shadow-[var(--citizen-panel-shadow)] p-2 citizen-popover-enter origin-bottom-left space-y-0.5"
    >
      <button
        ref={firstItemRef}
        type="button"
        role="menuitem"
        onClick={() => openSurface('evidence', anchorRef.current, { evidenceAcceptHint: 'all' })}
        className="w-full flex items-start gap-3 px-3 py-2.5 min-h-[44px] rounded-[var(--citizen-radius-md)] hover:bg-[var(--citizen-canvas)] transition-colors text-left"
      >
        <FilePlus2 className="w-4 h-4 text-[var(--citizen-brass-text)] shrink-0 mt-0.5" aria-hidden="true" />
        <span className="min-w-0">
          <span className="block text-sm font-semibold text-[var(--citizen-navy)] devanagari-safe">
            {copy.addFilesAction}
          </span>
          <span className="block text-[11px] text-[var(--citizen-text-muted)] leading-snug devanagari-safe">
            {copy.addFilesDesc}
          </span>
        </span>
      </button>

      <button
        type="button"
        role="menuitem"
        onClick={() => openSurface('evidence', anchorRef.current, { evidenceAcceptHint: 'images' })}
        className="w-full flex items-start gap-3 px-3 py-2.5 min-h-[44px] rounded-[var(--citizen-radius-md)] hover:bg-[var(--citizen-canvas)] transition-colors text-left"
      >
        <ImagePlus className="w-4 h-4 text-[var(--citizen-brass-text)] shrink-0 mt-0.5" aria-hidden="true" />
        <span className="min-w-0">
          <span className="block text-sm font-semibold text-[var(--citizen-navy)] devanagari-safe">
            {copy.addImagesAction}
          </span>
          <span className="block text-[11px] text-[var(--citizen-text-muted)] leading-snug devanagari-safe">
            {copy.addImagesDesc}
          </span>
        </span>
      </button>

      <button
        type="button"
        role="menuitem"
        onClick={() => openSurface('voice', anchorRef.current)}
        className="w-full flex items-start gap-3 px-3 py-2.5 min-h-[44px] rounded-[var(--citizen-radius-md)] hover:bg-[var(--citizen-canvas)] transition-colors text-left"
      >
        <Mic className="w-4 h-4 text-[var(--citizen-brass-text)] shrink-0 mt-0.5" aria-hidden="true" />
        <span className="min-w-0">
          <span className="block text-sm font-semibold text-[var(--citizen-navy)] devanagari-safe">
            {copy.recordVoiceAction}
          </span>
          <span className="block text-[11px] text-[var(--citizen-text-muted)] leading-snug devanagari-safe">
            {copy.recordVoiceDesc}
          </span>
        </span>
      </button>
    </div>
  );
};
