import React from 'react';
import { motion, MotionValue, useTransform } from 'motion/react';

export interface FrameStation {
  id: string;
  zWorld: number;
  isThreshold?: boolean;
}

// Vast outer wall mask extends cleanly past 4K edges at any Z-distance so NO floating outer box border ever appears
const OUTER_WALL = 'M -2400 -1600 H 2400 V 1600 H -2400 Z';
const INNER_ARCH =
  'M -390 492 L -390 -212 L -332 -284 L -215 -320 L 215 -320 L 332 -284 L 390 -212 L 390 492 Z';
const SURROUND_PATH = `${OUTER_WALL} ${INNER_ARCH}`;

// Directional stone reveal jambs catching upper-left sunlight differently on left (shaded) vs right (sunlit) reveal
const LEFT_REVEAL_JAMB =
  'M -390 492 L -390 -212 L -332 -284 L -215 -320 L 0 -320 L 0 -300 L -206 -300 L -314 -266 L -364 -202 L -364 492 Z';
const RIGHT_REVEAL_JAMB =
  'M 0 -320 L 215 -320 L 332 -284 L 390 -212 L 390 492 L 364 492 L 364 -202 L 314 -266 L 206 -300 L 0 -300 Z';

// Subtle diagonal cast-light trapezoid onto sandstone floor beneath each arch
const FLOOR_CAST_BAND =
  'M -364 492 L 364 492 L 420 518 L -320 518 Z';

const BRASS_INLAY_ARCH =
  'M -414 486 L -414 -222 L -348 -298 L -224 -338 L 224 -338 L 348 -298 L 414 -222 L 414 486';

const THRESHOLD_CROWN_INLAY =
  'M -440 486 L -440 -234 L -366 -318 L -234 -362 L 234 -362 L 366 -318 L 440 -234 L 440 486';

/**
 * Perspective-projected limestone & sandstone portal frame with upper-left directional
 * daylight modeling (shaded left reveal vs sunlit right reveal, soffit overhang, floor cast band).
 */
export const ArchitecturalFrame: React.FC<{
  station: FrameStation;
  cameraZ: MotionValue<number>;
  baseOpacityMax?: number;
}> = ({ station, cameraZ, baseOpacityMax = 0.96 }) => {
  const focal = 1.48;

  const scale = useTransform(cameraZ, (cz) => {
    const zRel = Math.max(0.26, station.zWorld - cz);
    return Math.min(5.2, focal / zRel);
  });

  const opacity = useTransform(cameraZ, (cz) => {
    const zRel = station.zWorld - cz;
    if (zRel <= 0.3) return 0;
    if (zRel < 0.85) return ((zRel - 0.3) / 0.55) * baseOpacityMax;
    if (zRel > 7.9) return 0.14;
    if (zRel > 2.4) {
      const t = (zRel - 2.4) / 5.5;
      return baseOpacityMax * (1 - t * 0.72);
    }
    return baseOpacityMax;
  });

  const isT = Boolean(station.isThreshold);

  return (
    <motion.g style={{ scale, opacity }}>
      {/* Subtle translucent architectural veil framing piers cleanly over corridor photography */}
      <path
        d={SURROUND_PATH}
        fillRule="evenodd"
        fill={isT ? '#EBE1CF' : '#F2ECE1'}
        fillOpacity={isT ? 0.42 : 0.28}
      />

      {/* Shaded left & upper-left reveal jamb (subtle cool shadow tone) */}
      <path
        d={LEFT_REVEAL_JAMB}
        fill={isT ? '#C2AE8E' : '#CEC2AE'}
        fillOpacity={0.96}
      />

      {/* Sunlit right inner reveal jamb (catching upper-left light source) */}
      <path
        d={RIGHT_REVEAL_JAMB}
        fill={isT ? '#FBF6ED' : '#F8F3EB'}
        fillOpacity={0.98}
      />

      {/* Directional architectural cast shadow across limestone floor at base */}
      <path d={FLOOR_CAST_BAND} fill="#17283E" fillOpacity={isT ? 0.065 : 0.04} />

      {/* Inner & outer structural stone bevel seams */}
      <path
        d={INNER_ARCH}
        fill="none"
        stroke="#17283E"
        strokeOpacity={isT ? 0.28 : 0.14}
        strokeWidth={isT ? 1.5 : 1}
        vectorEffect="non-scaling-stroke"
      />

      {/* Recessed inlaid antique brass archivolt */}
      <path
        d={BRASS_INLAY_ARCH}
        fill="none"
        stroke="#8A6836"
        strokeOpacity={isT ? 0.85 : 0.55}
        strokeWidth={isT ? 2.2 : 1.3}
        vectorEffect="non-scaling-stroke"
      />
      <path
        d={BRASS_INLAY_ARCH}
        fill="none"
        stroke="#F6F1E7"
        strokeOpacity={isT ? 0.65 : 0.38}
        strokeWidth={0.7}
        vectorEffect="non-scaling-stroke"
      />

      {/* Fluted architectural stone pilasters */}
      <g stroke="#17283E" strokeOpacity={isT ? 0.12 : 0.065} vectorEffect="non-scaling-stroke">
        <line x1="-510" y1="-310" x2="-510" y2="472" strokeWidth="1" />
        <line x1="-470" y1="-275" x2="-470" y2="472" strokeWidth="1" />
        <line x1="470" y1="-275" x2="470" y2="472" strokeWidth="1" />
        <line x1="510" y1="-310" x2="510" y2="472" strokeWidth="1" />
      </g>

      {/* Sovereign Threshold keystone and plinth trim */}
      {isT && (
        <g>
          <path
            d={THRESHOLD_CROWN_INLAY}
            fill="none"
            stroke="#17283E"
            strokeOpacity="0.22"
            strokeWidth="1.2"
            vectorEffect="non-scaling-stroke"
          />
          <rect
            x="-28"
            y="-362"
            width="56"
            height="24"
            fill="#FAF6EC"
            stroke="#B38B52"
            strokeWidth="1.2"
            vectorEffect="non-scaling-stroke"
          />
          <line x1="-575" y1="448" x2="-390" y2="448" stroke="#8A6836" strokeWidth="1.6" vectorEffect="non-scaling-stroke" />
          <line x1="390" y1="448" x2="575" y2="448" stroke="#8A6836" strokeWidth="1.6" vectorEffect="non-scaling-stroke" />
        </g>
      )}
    </motion.g>
  );
};
