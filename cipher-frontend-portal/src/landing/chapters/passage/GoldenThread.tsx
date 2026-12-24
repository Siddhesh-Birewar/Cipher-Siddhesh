import React from 'react';
import { motion, MotionValue, useTransform } from 'motion/react';

/**
 * Recessed architectural antique-brass floor inlay laid flush down the center limestone aisle
 * from y=900 toward the sunlit destination threshold (720, 412) and continuing seamlessly
 * forward toward Chapter 07's open terrain path.
 */
export const GoldenThread: React.FC<{ progress: MotionValue<number> }> = ({ progress }) => {
  const pulseY = useTransform(
    progress,
    [0, 0.28, 0.45, 0.62, 0.85, 1],
    [872, 660, 560, 520, 442, 418]
  );
  const pulseHalfWidth = useTransform(pulseY, [412, 900], [1.8, 6.2]);
  const pulseHalfLen = useTransform(pulseY, [412, 900], [16, 66]);

  const pulseD = useTransform(
    [pulseY, pulseHalfWidth, pulseHalfLen],
    ([y, w, len]: number[]) => {
      const yTop = Math.max(412, y - len);
      const yBot = Math.min(900, y + len);
      const wTop = Math.max(0.9, w * ((yTop - 412) / 488 + 0.14));
      const wBot = Math.max(1.3, w * ((yBot - 412) / 488 + 0.14));
      return `M ${(720 - wTop).toFixed(2)} ${yTop.toFixed(1)} L ${(720 + wTop).toFixed(2)} ${yTop.toFixed(
        1
      )} L ${(720 + wBot).toFixed(2)} ${yBot.toFixed(1)} L ${(720 - wBot).toFixed(2)} ${yBot.toFixed(1)} Z`;
    }
  );

  // Foreground exit needle descending seamlessly into Chapter 07's open horizon terrain
  const exitOpacity = useTransform(progress, [0.74, 0.9, 1], [0.45, 0.95, 1]);

  return (
    <g aria-hidden="true">
      <defs>
        <linearGradient id="golden-inlay-ribbon-v2" x1="0" y1="900" x2="0" y2="412" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#8A6836" stopOpacity="0.98" />
          <stop offset="48%" stopColor="#B38B52" stopOpacity="0.95" />
          <stop offset="86%" stopColor="#D8BD91" stopOpacity="0.82" />
          <stop offset="100%" stopColor="#F6F1E7" stopOpacity="0.32" />
        </linearGradient>

        <linearGradient id="golden-inlay-groove-v2" x1="0" y1="900" x2="0" y2="412" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#6D5026" stopOpacity="0.34" />
          <stop offset="65%" stopColor="#A8895E" stopOpacity="0.22" />
          <stop offset="100%" stopColor="#F8F7F3" stopOpacity="0" />
        </linearGradient>
      </defs>

      {/* Recessed perspective floor runner tapering cleanly into seam needle without bottom stump */}
      <path d="M 718 412 L 722 412 L 729 880 L 720 900 L 711 880 Z" fill="url(#golden-inlay-groove-v2)" />

      {/* Perspective-tapered solid brass floor strip */}
      <path d="M 719.2 412 L 720.8 412 L 725.2 882 L 721.8 900 L 718.2 900 L 714.8 882 Z" fill="url(#golden-inlay-ribbon-v2)" />

      {/* Flush warm ivory specular center hairline */}
      <line x1="720" y1="414" x2="720" y2="900" stroke="#FFFDF7" strokeOpacity="0.68" strokeWidth="1.05" />

      {/* Gliding directional highlight reflecting overhead light */}
      <motion.path d={pulseD} fill="#FFFDF7" fillOpacity="0.82" />

      {/* Foreground handoff needle aligned directly to Chapter 07 entry at x=720 */}
      <motion.g style={{ opacity: exitOpacity }}>
        <line x1="720" y1="862" x2="720" y2="900" stroke="#8A6836" strokeWidth="3.6" />
        <line x1="720" y1="862" x2="720" y2="900" stroke="#FFFDF7" strokeOpacity="0.68" strokeWidth="1.1" />
      </motion.g>
    </g>
  );
};
