import React, { useLayoutEffect, useState } from 'react';
import { motion } from 'motion/react';
import { CITIZEN_EASE_OUT, useCitizenReducedMotion } from '../components/motion/motionTokens';
import { useLivingDocument } from './LivingDocumentContext';

interface BrassThreadOverlayProps {
  containerRef: React.RefObject<HTMLElement | null>;
}

interface ThreadGeometry {
  triggerId: number;
  width: number;
  height: number;
  path: string;
  endX: number;
  endY: number;
}

/**
 * Lightweight procedural SVG overlay implementing "The Brass Thread — Information
 * Becomes Document" across visible split-workspace anchors, omitting geometry cleanly
 * when offscreen, non-docked, or when reduced motion is enabled.
 */
export const BrassThreadOverlay: React.FC<BrassThreadOverlayProps> = ({ containerRef }) => {
  const { isOpen, canDockSplit, brassThreadTrigger } = useLivingDocument();
  const reduce = useCitizenReducedMotion();
  const [geometry, setGeometry] = useState<ThreadGeometry | null>(null);

  useLayoutEffect(() => {
    if (!isOpen || !canDockSplit || reduce || !brassThreadTrigger || !containerRef.current) {
      setGeometry(null);
      return;
    }

    const container = containerRef.current;
    const containerRect = container.getBoundingClientRect();

    let destEl: HTMLElement | null = null;
    if (brassThreadTrigger.attachmentId && brassThreadTrigger.section === 'evidence') {
      destEl = container.querySelector<HTMLElement>(
        `[data-document-evidence-row="${brassThreadTrigger.attachmentId}"]`
      );
    }
    if (!destEl) {
      destEl = container.querySelector<HTMLElement>(
        `[data-document-section="${brassThreadTrigger.section}"]`
      );
    }
    if (!destEl) {
      setGeometry(null);
      return;
    }

    const destRect = destEl.getBoundingClientRect();
    const destVisible =
      destRect.bottom >= containerRect.top &&
      destRect.top <= containerRect.bottom &&
      destRect.left >= containerRect.left;

    if (!destVisible) {
      setGeometry(null);
      return;
    }

    let sourceEl: HTMLElement | null = null;
    if (brassThreadTrigger.attachmentId) {
      sourceEl = container.querySelector<HTMLElement>(
        `[data-evidence-anchor="${brassThreadTrigger.attachmentId}"]`
      );
    }
    if (!sourceEl && brassThreadTrigger.sourceStatementId) {
      sourceEl = container.querySelector<HTMLElement>(
        `[data-citizen-statement-id="${brassThreadTrigger.sourceStatementId}"]`
      );
    }

    let startX = containerRect.width * 0.45;
    let startY = containerRect.height * 0.55;

    if (sourceEl) {
      const srcRect = sourceEl.getBoundingClientRect();
      const srcVisible =
        srcRect.bottom >= containerRect.top &&
        srcRect.top <= containerRect.bottom;
      if (!srcVisible) {
        setGeometry(null);
        return;
      }
      startX = Math.max(24, srcRect.right - containerRect.left - 8);
      startY = Math.max(24, Math.min(containerRect.height - 24, srcRect.top - containerRect.top + Math.min(36, srcRect.height / 2)));
    } else if (brassThreadTrigger.section === 'evidence') {
      const composer = container.querySelector<HTMLElement>('#citizen-unified-composer');
      if (!composer) {
        setGeometry(null);
        return;
      }
      const compRect = composer.getBoundingClientRect();
      startX = Math.max(24, compRect.right - containerRect.left - 16);
      startY = Math.max(24, compRect.top - containerRect.top + 16);
    } else {
      setGeometry(null);
      return;
    }

    const endX = Math.max(startX + 24, destRect.left - containerRect.left + 2);
    const endY = Math.max(
      24,
      Math.min(containerRect.height - 24, destRect.top - containerRect.top + 22)
    );
    const ctrl1X = startX + (endX - startX) * 0.46;
    const ctrl2X = startX + (endX - startX) * 0.54;
    const path = `M ${startX.toFixed(1)} ${startY.toFixed(1)} C ${ctrl1X.toFixed(
      1
    )} ${startY.toFixed(1)}, ${ctrl2X.toFixed(1)} ${endY.toFixed(1)}, ${endX.toFixed(
      1
    )} ${endY.toFixed(1)}`;

    setGeometry({
      triggerId: brassThreadTrigger.id,
      width: Math.max(1, containerRect.width),
      height: Math.max(1, containerRect.height),
      path,
      endX,
      endY,
    });

    // Clear SVG geometry after one-shot completion or window resize so stale anchors never linger.
    const cleanupTimer = window.setTimeout(() => {
      setGeometry(null);
    }, 760);
    const cancelOnResize = () => setGeometry(null);
    window.addEventListener('resize', cancelOnResize, { passive: true });

    return () => {
      window.clearTimeout(cleanupTimer);
      window.removeEventListener('resize', cancelOnResize);
    };
  }, [brassThreadTrigger, canDockSplit, containerRef, isOpen, reduce]);

  if (!geometry) return null;

  return (
    <svg
      key={geometry.triggerId}
      aria-hidden="true"
      width={geometry.width}
      height={geometry.height}
      viewBox={`0 0 ${geometry.width} ${geometry.height}`}
      className="pointer-events-none absolute inset-0 z-20 overflow-visible"
    >
      <motion.path
        d={geometry.path}
        fill="none"
        stroke="var(--citizen-brass)"
        strokeWidth={1.5}
        strokeLinecap="round"
        strokeLinejoin="round"
        initial={{ pathLength: 0, opacity: 0.9 }}
        animate={{ pathLength: 1, opacity: [0.9, 0.9, 0] }}
        transition={{
          pathLength: { duration: 0.3, ease: CITIZEN_EASE_OUT },
          opacity: { duration: 0.72, times: [0, 0.55, 1], ease: CITIZEN_EASE_OUT },
        }}
      />
      <motion.rect
        x={geometry.endX - 3}
        y={geometry.endY - 3}
        width={6}
        height={6}
        transform={`rotate(45 ${geometry.endX} ${geometry.endY})`}
        fill="var(--citizen-brass)"
        initial={{ opacity: 0, scale: 0.5 }}
        animate={{ opacity: [0, 1, 0], scale: [0.6, 1, 0.8] }}
        transition={{ duration: 0.65, delay: 0.2, ease: CITIZEN_EASE_OUT }}
      />
    </svg>
  );
};
