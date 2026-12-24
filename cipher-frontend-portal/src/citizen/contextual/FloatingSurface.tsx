import React, { useEffect, useId, useRef } from 'react';
import { X } from 'lucide-react';
import { IconButton } from '../components/ui/IconButton';
import { useContextualSurface } from './ContextualSurfaceContext';
import { MobileBottomSheet } from './MobileBottomSheet';

interface FloatingSurfaceProps {
  open: boolean;
  title: string;
  closeLabel: string;
  variant?: 'floating' | 'modal';
  widthClass?: string;
  onClose: () => void;
  children: React.ReactNode;
}

/**
 * Adaptive contextual tool panel:
 * - On desktop (>=768px): non-modal composer-aligned floating panel (`floating`)
 *   or centered document dialog (`modal`).
 * - On mobile (<768px): cleanly adapts into `MobileBottomSheet`.
 */
export const FloatingSurface: React.FC<FloatingSurfaceProps> = ({
  open,
  title,
  closeLabel,
  variant = 'floating',
  widthClass = 'max-w-[500px]',
  onClose,
  children,
}) => {
  const { isMobileViewport } = useContextualSurface();
  const titleId = useId();
  const panelRef = useRef<HTMLDivElement>(null);
  const closeBtnRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open || isMobileViewport) return;
    closeBtnRef.current?.focus();

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onClose();
        return;
      }

      if (variant === 'modal' && e.key === 'Tab' && panelRef.current) {
        const focusable = Array.from(
          panelRef.current.querySelectorAll<HTMLElement>(
            'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
          )
        );
        if (focusable.length === 0) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [isMobileViewport, onClose, open, variant]);

  if (!open) return null;

  if (isMobileViewport) {
    return (
      <MobileBottomSheet
        open={open}
        title={title}
        closeLabel={closeLabel}
        onClose={onClose}
      >
        {children}
      </MobileBottomSheet>
    );
  }

  if (variant === 'modal') {
    return (
      <div
        className="fixed inset-0 z-[60] flex items-center justify-center p-6 bg-[var(--citizen-navy-deep)]/40 citizen-dialog-backdrop"
        onClick={onClose}
      >
        <div
          ref={panelRef}
          role="dialog"
          aria-modal="true"
          aria-labelledby={titleId}
          onClick={(e) => e.stopPropagation()}
          className={`w-full ${widthClass} max-h-[86dvh] flex flex-col rounded-[var(--citizen-radius-panel)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border)] shadow-[var(--citizen-panel-shadow)] citizen-panel-enter`}
        >
          <div className="px-6 py-4 border-b border-[var(--citizen-border)] flex items-center justify-between gap-3 shrink-0">
            <h2 id={titleId} className="font-heading text-lg font-bold text-[var(--citizen-navy)]">
              {title}
            </h2>
            <IconButton
              ref={closeBtnRef}
              variant="subtle"
              aria-label={closeLabel}
              onClick={onClose}
            >
              <X className="w-4 h-4" aria-hidden="true" />
            </IconButton>
          </div>
          <div className="flex-1 min-h-0 overflow-y-auto px-6 py-5">{children}</div>
        </div>
      </div>
    );
  }

  // Non-modal desktop floating panel anchored near the lower conversation center
  return (
    <div className="fixed inset-x-0 bottom-[104px] z-[55] pointer-events-none px-6 flex justify-center lg:pl-[256px]">
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="false"
        aria-labelledby={titleId}
        className={`pointer-events-auto w-full ${widthClass} max-h-[76dvh] flex flex-col rounded-[var(--citizen-radius-panel)] bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border)] shadow-[var(--citizen-panel-shadow)] citizen-panel-enter`}
      >
        <div className="px-5 py-3.5 border-b border-[var(--citizen-border)] flex items-center justify-between gap-3 shrink-0">
          <h2 id={titleId} className="font-heading text-base font-bold text-[var(--citizen-navy)]">
            {title}
          </h2>
          <IconButton
            ref={closeBtnRef}
            variant="subtle"
            aria-label={closeLabel}
            onClick={onClose}
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </IconButton>
        </div>
        <div className="flex-1 min-h-0 overflow-y-auto px-5 py-4">{children}</div>
      </div>
    </div>
  );
};
