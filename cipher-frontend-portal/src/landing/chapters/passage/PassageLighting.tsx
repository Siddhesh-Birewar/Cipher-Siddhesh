import React from 'react';
import { motion, MotionValue, useTransform } from 'motion/react';

/**
 * Architectural daylight & directional ivory-brass glow aligned to the
 * vanishing point at (50%, 45.8%) inside the 1440x900 perspective coordinate space.
 * Evolves smoothly from softly shaded entrance -> focused threshold -> open courtyard light.
 */
export const PassageLighting: React.FC<{ progress: MotionValue<number> }> = ({ progress }) => {
  const initialDuskOpacity = useTransform(progress, [0, 0.35], [0.75, 0.2]);
  const thresholdBeamOpacity = useTransform(progress, [0.22, 0.48, 0.72], [0.1, 0.85, 0.25]);
  const horizonOpenOpacity = useTransform(progress, [0.55, 0.85, 1], [0.15, 0.85, 1]);
  const horizonGlowScale = useTransform(progress, [0, 1], [0.85, 1.38]);

  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
      {/* Base warm stone-ivory architectural ground reducing competing lattice lines */}
      <div
        className="absolute inset-0"
        style={{
          background:
            'linear-gradient(180deg, rgba(248,247,243,0.92) 0%, rgba(244,239,228,0.88) 46%, rgba(234,230,222,0.94) 100%)',
        }}
      />

      {/* Soft entrance atmospheric shade (Movement 01) */}
      <motion.div
        style={{ opacity: initialDuskOpacity }}
        className="absolute inset-0"
      >
        <div
          className="h-full w-full"
          style={{
            background:
              'radial-gradient(ellipse 68% 58% at 50% 45.8%, rgba(233,223,205,0.58) 0%, rgba(248,247,243,0.12) 64%, rgba(23,40,62,0.04) 100%)',
          }}
        />
      </motion.div>

      {/* Structured Threshold focus illumination (Movement 02) */}
      <motion.div
        style={{ opacity: thresholdBeamOpacity }}
        className="absolute inset-0"
      >
        <div
          className="h-full w-full"
          style={{
            background:
              'radial-gradient(circle at 50% 45.8%, rgba(246,241,231,0.95) 0%, rgba(228,215,193,0.48) 28%, transparent 62%)',
          }}
        />
      </motion.div>

      {/* Expansive open courtyard radiance (Movement 03 -> Chapter 07) */}
      <motion.div
        style={{ opacity: horizonOpenOpacity, scale: horizonGlowScale }}
        className="absolute inset-0 origin-[50%_45.8%]"
      >
        <div
          className="h-full w-full"
          style={{
            background:
              'radial-gradient(ellipse 74% 64% at 50% 45.8%, #FFFFFF 0%, rgba(248,247,243,0.92) 32%, rgba(246,241,231,0.45) 68%, transparent 100%)',
          }}
        />
      </motion.div>
    </div>
  );
};
