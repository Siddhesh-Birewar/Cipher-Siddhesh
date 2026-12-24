import React from 'react';
import { motion, MotionValue, useTransform } from 'motion/react';

/**
 * Warm ivory & sandstone illumination for THE UNBROKEN THREAD.
 * Softens competing diamond lattice contrast cleanly and draws focal warmth
 * gently downward toward the central ribbon handoff into Chapter 06.
 */
export const ThreadLighting: React.FC<{ progress: MotionValue<number> }> = ({ progress }) => {
  const detailsAmbientOpacity = useTransform(progress, [0, 0.36, 0.6], [0.85, 0.4, 0.15]);
  const weaveFocusOpacity = useTransform(progress, [0.26, 0.5, 0.78], [0.1, 0.85, 0.2]);
  const ribbonGlowOpacity = useTransform(progress, [0.58, 0.85, 1], [0.1, 0.8, 0.95]);
  const glowTranslateY = useTransform(progress, [0, 1], ['-6%', '10%']);

  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
      {/* Base warm ivory architectural veil keeping background lattice quiet behind silk strands */}
      <div
        className="absolute inset-0"
        style={{
          background:
            'linear-gradient(180deg, rgba(248,247,243,0.92) 0%, rgba(244,239,228,0.89) 52%, rgba(248,247,243,0.94) 100%)',
        }}
      />

      {/* Movement 01 — Soft wide parchment ambient sheen */}
      <motion.div style={{ opacity: detailsAmbientOpacity }} className="absolute inset-0">
        <div
          className="h-full w-full"
          style={{
            background:
              'radial-gradient(ellipse 78% 60% at 50% 42%, rgba(246,241,231,0.75) 0%, rgba(233,223,205,0.28) 65%, transparent 100%)',
          }}
        />
      </motion.div>

      {/* Movement 02 — Centered directional focus along woven silk band */}
      <motion.div
        style={{ opacity: weaveFocusOpacity, y: glowTranslateY }}
        className="absolute inset-0"
      >
        <div
          className="h-full w-full"
          style={{
            background:
              'radial-gradient(ellipse 46% 64% at 50% 50%, rgba(228,215,193,0.52) 0%, rgba(246,241,231,0.3) 55%, transparent 100%)',
          }}
        />
      </motion.div>

      {/* Movement 03 — Quiet luminous center channel preparing Chapter 06 entrance */}
      <motion.div style={{ opacity: ribbonGlowOpacity }} className="absolute inset-0">
        <div
          className="h-full w-full"
          style={{
            background:
              'radial-gradient(ellipse 40% 72% at 50% 68%, rgba(255,253,247,0.92) 0%, rgba(246,241,231,0.42) 55%, transparent 100%)',
          }}
        />
      </motion.div>
    </div>
  );
};
