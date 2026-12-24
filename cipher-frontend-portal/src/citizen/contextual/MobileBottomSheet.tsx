import React, { useEffect, useId, useRef } from 'react';
import { X } from 'lucide-react';
import { IconButton } from '../components/ui/IconButton';

interface MobileBottomSheetProps {
  open: boolean;
  title: string;
  closeLabel: string;
  onClose: () => void;
  children: React.ReactNode;
}

/**
 * Accessible mobile bottom sheet (<768px) with safe-area bottom spacing,
 * clean close button, Escape dismissal, and modal focus containment.
 */
export const MobileBottomSheet: React.FC<MobileBottomSheetProps> = ({
  open,
  title,
  closeLabel,
  onClose,
  children,
}) => {
  const titleId = useId();
  const sheetRef = useRef<HTMLDivElement>(null);
  const closeBtnRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    closeBtnRef.current?.focus();

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onClose();
        return;
      }

      if (e.key === 'Tab' && sheetRef.current) {
        const focusable = Array.from(
          sheetRef.current.querySelectorAll<HTMLElement>(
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
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-[60] flex items-end justify-center bg-[var(--citizen-navy-deep)]/40 citizen-dialog-backdrop"
      onClick={onClose}
    >
      <div
        ref={sheetRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onClick={(e) => e.stopPropagation()}
        className="w-full max-h-[86dvh] flex flex-col rounded-t-[var(--citizen-radius-sheet)] bg-[var(--citizen-surface-pure)] border-t border-x border-[var(--citizen-border)] shadow-[var(--citizen-panel-shadow)] citizen-sheet-enter"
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

        <div className="flex-1 min-h-0 overflow-y-auto px-5 py-4 pb-[calc(1.25rem+env(safe-area-inset-bottom))]">
          {children}
        </div>
      </div>
    </div>
  );
};
