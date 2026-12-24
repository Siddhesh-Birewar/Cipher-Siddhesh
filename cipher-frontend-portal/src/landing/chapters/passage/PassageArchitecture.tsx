import React from 'react';
import { motion, MotionValue, useTransform } from 'motion/react';
import corridorPlateImg from '../../../assets/landing/passage-corridor-plate.webp';
import horizonReliefPlateImg from '../../../assets/landing/horizon-relief-plate.webp';
import { ArchitecturalFrame, type FrameStation } from './ArchitecturalFrame';
import { GoldenThread } from './GoldenThread';

// Back-to-front ordering ensures near limestone arches overlap outer piers of distant ones
const STATIONS_BACK_TO_FRONT: FrameStation[] = [
  { id: 'f7', zWorld: 8.35 },
  { id: 'f6', zWorld: 6.45 },
  { id: 'f5', zWorld: 4.85 },
  { id: 'f4-threshold', zWorld: 3.65, isThreshold: true },
  { id: 'f3', zWorld: 2.68 },
  { id: 'f2', zWorld: 1.78 },
  { id: 'f1', zWorld: 0.94 },
];

const FLOOR_JOINTS = [1.2, 2.0, 2.9, 3.65, 4.7, 6.0, 7.6];

const FloorJointLine: React.FC<{ zWorld: number; cameraZ: MotionValue<number> }> = ({
  zWorld,
  cameraZ,
}) => {
  const focal = 1.48;
  const yPos = useTransform(cameraZ, (cz) => {
    const zRel = Math.max(0.26, zWorld - cz);
    return 412 + 488 * (focal / zRel);
  });
  const opacity = useTransform(cameraZ, (cz) => {
    const zRel = zWorld - cz;
    if (zRel < 0.34 || zRel > 7.8) return 0;
    return Math.min(0.42, 0.12 + (1 / zRel) * 0.22);
  });

  return (
    <motion.line
      x1="0"
      x2="1440"
      y1={yPos}
      y2={yPos}
      stroke="#8A6836"
      strokeWidth="0.95"
      style={{ opacity }}
    />
  );
};

/**
 * Hybrid Architectural Corridor (Phase 2.2H — R04, R10, R11):
 * Combines our sunlit limestone colonnade photography plate (`passage-corridor-plate.webp`)
 * + `horizon-relief-plate.webp` emerging through the center doorway with dynamic 2D
 * perspective arches and an embedded bronze-silk floor inlay.
 */
export const PassageArchitecture: React.FC<{ progress: MotionValue<number> }> = ({
  progress,
}) => {
  // Smooth continuous forward dolly along Z pushing cleanly through the final threshold into Ch07
  const cameraZ = useTransform(progress, [0, 0.84, 1], [0.04, 4.7, 6.4]);

  // Subtle architectural stone corridor parallax scale & exit blend as threshold opens wide
  const corridorScale = useTransform(progress, [0, 0.82, 1], [1.0, 1.32, 1.56]);
  const corridorOpacity = useTransform(progress, [0, 0.56, 0.88, 1], [0.68, 0.72, 0.22, 0.04]);

  // Shared Horizon Relief (identical asset to Chapter 07!) expands smoothly inside the central opening
  const horizonOpacity = useTransform(progress, [0, 0.38, 0.78, 1], [0.22, 0.65, 0.96, 1]);
  const horizonScale = useTransform(progress, [0, 0.65, 1], [0.92, 0.98, 1.0]);

  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
      {/* Shared Destination Vista (identical limestone relief plate as Ch07 opening!) */}
      <motion.div
        style={{ opacity: horizonOpacity, scale: horizonScale }}
        className="absolute inset-0 origin-[50%_46%]"
      >
        <img
          src={horizonReliefPlateImg}
          alt=""
          className="h-full w-full object-cover object-center"
        />
        <div
          className="absolute inset-0"
          style={{
            background:
              'linear-gradient(180deg, rgba(250,247,239,0.55) 0%, rgba(250,247,239,0.12) 45%, rgba(248,247,243,0.18) 100%)',
          }}
        />
      </motion.div>

      {/* Directional Sunlit Limestone Colonnade Plate moving smoothly as visitor walks down gallery */}
      <motion.div
        style={{ scale: corridorScale, opacity: corridorOpacity }}
        className="absolute inset-0 origin-[50%_46%]"
      >
        <img
          src={corridorPlateImg}
          alt=""
          className="h-full w-full object-cover object-center mix-blend-multiply"
        />
      </motion.div>

      {/* Dynamic Mathematical 2D Perspective Arch Frames & Embedded Bronze Floor Inlay */}
      <svg
        viewBox="0 0 1440 900"
        preserveAspectRatio="xMidYMid slice"
        className="absolute inset-0 h-full w-full"
      >
        <defs>
          <linearGradient id="passage-floor-grad-v3" x1="0" y1="412" x2="0" y2="900" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#FAF7EF" stopOpacity="0.12" />
            <stop offset="52%" stopColor="#EAE6DE" stopOpacity="0.34" />
            <stop offset="100%" stopColor="#D8CBB2" stopOpacity="0.52" />
          </linearGradient>

          <linearGradient id="passage-wall-left-v3" x1="0" y1="412" x2="720" y2="412" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#D8CBB2" stopOpacity="0.46" />
            <stop offset="100%" stopColor="#F4EFE6" stopOpacity="0" />
          </linearGradient>

          <linearGradient id="passage-wall-right-v3" x1="1440" y1="412" x2="720" y2="412" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#FAF7EF" stopOpacity="0.48" />
            <stop offset="100%" stopColor="#F8F7F3" stopOpacity="0" />
          </linearGradient>

          <linearGradient id="passage-top-seam-fade" x1="0" y1="0" x2="0" y2="170" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#F8F7F3" stopOpacity="1" />
            <stop offset="52%" stopColor="#F8F7F3" stopOpacity="0.58" />
            <stop offset="100%" stopColor="#F8F7F3" stopOpacity="0" />
          </linearGradient>

          <linearGradient id="passage-bottom-seam-fade" x1="0" y1="680" x2="0" y2="900" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#F8F7F3" stopOpacity="0" />
            <stop offset="56%" stopColor="#F8F7F3" stopOpacity="0.64" />
            <stop offset="100%" stopColor="#F8F7F3" stopOpacity="1" />
          </linearGradient>
        </defs>

        <polygon points="0,0 720,412 0,900" fill="url(#passage-wall-left-v3)" />
        <polygon points="1440,0 720,412 1440,900" fill="url(#passage-wall-right-v3)" />
        <polygon points="0,900 720,412 1440,900" fill="url(#passage-floor-grad-v3)" />

        {/* Subtle floor perspective sightlines */}
        <g stroke="#8A6836" strokeOpacity="0.18" strokeWidth="1">
          <line x1="250" y1="900" x2="720" y2="412" />
          <line x1="1190" y1="900" x2="720" y2="412" />
        </g>

        {FLOOR_JOINTS.map((z) => (
          <FloorJointLine key={z} zWorld={z} cameraZ={cameraZ} />
        ))}

        {/* Back-to-Front Perspective Civic Limestone Piers centered cleanly at VP (720, 412) */}
        <g transform="translate(720 412)">
          {STATIONS_BACK_TO_FRONT.map((station) => (
            <ArchitecturalFrame
              key={station.id}
              station={station}
              cameraZ={cameraZ}
              baseOpacityMax={0.9}
            />
          ))}
        </g>

        {/* Smooth #F8F7F3 mist dissolve across top 170px and bottom 220px so Ch05->Ch06 and Ch06->Ch07 seams blend invisibly */}
        <rect x="0" y="0" width="1440" height="170" fill="url(#passage-top-seam-fade)" />
        <rect x="0" y="680" width="1440" height="225" fill="url(#passage-bottom-seam-fade)" />

        {/* Embedded Brass Floor Inlay (rendered OVER seam dissolve so centered gold line flows unbroken into Ch07) */}
        <GoldenThread progress={progress} />
      </svg>
    </div>
  );
};
