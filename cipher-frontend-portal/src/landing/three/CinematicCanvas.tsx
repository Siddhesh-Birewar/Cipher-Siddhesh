import React from 'react';
import { StudioCanvas } from './common';
import { CinematicFingerprint } from './CinematicFingerprint';
import type { LandingChoreographyState } from '../choreography';

interface Props {
  active: boolean;
  mobile: boolean;
  onReady: () => void;
  onContextLost?: () => void;
  onContextRestored?: () => void;
  choreographyRef: React.MutableRefObject<LandingChoreographyState>;
}

export default function CinematicCanvas({
  active,
  mobile,
  onReady,
  onContextLost,
  onContextRestored,
  choreographyRef,
}: Props) {
  return (
    <StudioCanvas
      active={active}
      mobile={mobile}
      soft
      onReady={onReady}
      onContextLost={onContextLost}
      onContextRestored={onContextRestored}
      camera={{ position: [0, 0, 7.55], fov: 31 }}
      shadow={false}
      extent={4.4}
    >
      <CinematicFingerprint choreographyRef={choreographyRef} />
    </StudioCanvas>
  );
}
