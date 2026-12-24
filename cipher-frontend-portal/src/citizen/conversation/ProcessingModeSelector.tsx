import React, { useEffect, useRef, useState } from 'react';
import { ChevronsUpDown, Cloud, Cpu } from 'lucide-react';
import { LanguageCode } from '../../types/cipher';
import { useCitizenReducedMotion } from '../components/motion/motionTokens';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import type { PortalProcessingMode } from '../services/live/portalApiClient';
import { useCitizenDraft } from '../state/CitizenDraftContext';

interface ProcessingModeSelectorProps {
  language: LanguageCode;
}

/**
 * Compact integrated Online/Offline processing-mode toggle seated immediately
 * to the right of the composer `+` button. Uses a procedural 400ms vertical
 * rolling animation tied directly to real processing-mode state with zero
 * layout shift and honest availability enforcement.
 */
export const ProcessingModeSelector: React.FC<ProcessingModeSelectorProps> = ({
  language,
}) => {
  const { processingMode, capabilitiesDetail, setProcessingModeChoice } = useCitizenDraft();
  const reduce = useCitizenReducedMotion();
  const copy = CITIZEN_COPY[language].composer;

  const [isSwitching, setIsSwitching] = useState(false);
  const [isRolling, setIsRolling] = useState(false);
  const switchLockRef = useRef(false);
  const prevModeRef = useRef<PortalProcessingMode>(processingMode);
  const rollTimerRef = useRef<number | null>(null);

  const onlineAvailable = capabilitiesDetail?.online.available ?? true;
  const offlineAvailable = capabilitiesDetail?.offline.available ?? false;
  const targetMode: PortalProcessingMode = processingMode === 'online' ? 'offline' : 'online';
  const targetAvailable = targetMode === 'online' ? onlineAvailable : offlineAvailable;
  const isDisabled = !targetAvailable || isSwitching;

  // Trigger a restrained 400ms brass highlight whenever the real mode changes
  useEffect(() => {
    if (prevModeRef.current === processingMode) return;
    prevModeRef.current = processingMode;
    if (reduce) return;
    setIsRolling(true);
    if (rollTimerRef.current !== null) {
      window.clearTimeout(rollTimerRef.current);
    }
    rollTimerRef.current = window.setTimeout(() => {
      setIsRolling(false);
      rollTimerRef.current = null;
    }, 400);
  }, [processingMode, reduce]);

  useEffect(() => {
    return () => {
      if (rollTimerRef.current !== null) {
        window.clearTimeout(rollTimerRef.current);
      }
    };
  }, []);

  const ariaLabel =
    processingMode === 'online'
      ? offlineAvailable
        ? copy.switchToOfflineAria
        : copy.offlineModeUnavailableAria
      : onlineAvailable
      ? copy.switchToOnlineAria
      : copy.onlineModeUnavailableAria;

  const handleToggle = async () => {
    if (switchLockRef.current || !targetAvailable) return;
    switchLockRef.current = true;
    setIsSwitching(true);
    try {
      await setProcessingModeChoice(targetMode, targetMode === 'online');
    } finally {
      switchLockRef.current = false;
      setIsSwitching(false);
    }
  };

  return (
    <button
      type="button"
      onClick={() => void handleToggle()}
      disabled={isDisabled}
      aria-label={ariaLabel}
      aria-pressed={processingMode === 'offline'}
      aria-busy={isSwitching || undefined}
      title={ariaLabel}
      className={`inline-flex items-center justify-between gap-1 h-10 sm:h-11 px-2 sm:px-2.5 min-w-[92px] sm:min-w-[104px] rounded-[12px] border text-[12px] sm:text-[12.5px] font-semibold shrink-0 select-none ${
        reduce
          ? 'transition-none'
          : 'transition-[border-color,background-color,color] duration-[400ms] ease-[cubic-bezier(0.22,1,0.36,1)]'
      } ${
        isRolling
          ? 'border-[var(--citizen-brass)] bg-[var(--citizen-brass-subtle)]/75 text-[var(--citizen-navy)]'
          : 'border-[var(--citizen-border-strong)] bg-[var(--citizen-surface-pure)] text-[var(--citizen-navy)] hover:border-[var(--citizen-navy)] hover:bg-[var(--citizen-canvas)]'
      } ${
        !targetAvailable
          ? 'opacity-70 cursor-not-allowed hover:border-[var(--citizen-border-strong)] hover:bg-[var(--citizen-surface-pure)]'
          : 'cursor-pointer'
      } focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--citizen-focus-ring)] focus-visible:ring-offset-1`}
    >
      <span className="relative block h-[20px] flex-1 min-w-0 overflow-hidden" aria-hidden="true">
        <span
          className="flex flex-col will-change-transform"
          style={{
            transform: processingMode === 'online' ? 'translateY(0px)' : 'translateY(-20px)',
            transition: reduce
              ? 'none'
              : 'transform 400ms cubic-bezier(0.22, 1, 0.36, 1)',
          }}
        >
          <span className="h-[20px] flex items-center gap-1.5 whitespace-nowrap leading-none">
            <Cloud className="w-3.5 h-3.5 text-[var(--citizen-brass-text)] shrink-0" />
            <span className="devanagari-safe">{copy.modeOnlineLabel}</span>
          </span>
          <span className="h-[20px] flex items-center gap-1.5 whitespace-nowrap leading-none">
            <Cpu className="w-3.5 h-3.5 text-[var(--citizen-brass-text)] shrink-0" />
            <span className="devanagari-safe">{copy.modeOfflineLabel}</span>
          </span>
        </span>
      </span>

      <ChevronsUpDown
        className="w-3 h-3 text-[var(--citizen-text-muted)] shrink-0"
        aria-hidden="true"
      />
    </button>
  );
};
