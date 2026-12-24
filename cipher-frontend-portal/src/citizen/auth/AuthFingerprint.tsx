import React, { Component, Suspense, useEffect, useRef, useState } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { useReducedMotion } from 'motion/react';
import { StudioCanvas } from '../../landing/three/common';
import { FingerprintSculpture, type SculptState } from '../../landing/three/fingerprint';

interface SceneProps {
  paused: boolean;
  compact: boolean;
}

/**
 * Reuses the exact 3D `FingerprintSculpture` medallion component from the landing page
 * (`src/landing/three/fingerprint.tsx`) with quiet ambient breathing suited for login.
 */
const AuthFingerprintScene: React.FC<SceneProps> = ({ paused, compact }) => {
  const groupRef = useRef<THREE.Group>(null);
  const state = useRef<SculptState>({
    rise: 1,
    tierRise: [1, 1, 1],
    tierSpread: 0,
    glow: 0.34,
    focusTier: null,
  });

  useFrame((s) => {
    const g = groupRef.current;
    if (!g || paused) return;
    const t = s.clock.elapsedTime;
    const breathFloat = Math.sin(t * 0.48) * 0.018;
    const breathY = Math.sin(t * 0.42) * 0.04;
    const breathX = Math.cos(t * 0.34) * 0.022;

    g.position.y = breathFloat;
    g.rotation.y = breathY;
    g.rotation.x = breathX;
    state.current.glow = 0.28 + (Math.sin(t * 0.45) * 0.5 + 0.5) * 0.1;
  });

  return (
    <group ref={groupRef} scale={compact ? 0.96 : 1.0}>
      <FingerprintSculpture
        detail={compact ? 'low' : 'high'}
        state={state}
        mode="medallion"
        architectural
      />
    </group>
  );
};

class CanvasErrorBoundary extends Component<
  { fallback: React.ReactNode; children: React.ReactNode },
  { hasError: boolean }
> {
  state = { hasError: false };
  static getDerivedStateFromError() {
    return { hasError: true };
  }
  render() {
    if (this.state.hasError) return this.props.fallback;
    return this.props.children;
  }
}

export interface AuthFingerprintProps {
  compact?: boolean;
  className?: string;
}

export const AuthFingerprint: React.FC<AuthFingerprintProps> = ({
  compact = false,
  className = '',
}) => {
  const prefersReducedMotion = Boolean(useReducedMotion());
  const [hidden, setHidden] = useState<boolean>(() =>
    typeof document !== 'undefined' ? document.hidden : false
  );
  const [contextLost, setContextLost] = useState(false);

  useEffect(() => {
    const onVisibility = () => setHidden(document.hidden);
    document.addEventListener('visibilitychange', onVisibility);
    return () => document.removeEventListener('visibilitychange', onVisibility);
  }, []);

  const paused = prefersReducedMotion || hidden;

  const fallbackMark = (
    <div
      aria-hidden="true"
      className="w-full h-full rounded-full border border-[var(--citizen-brass)]/25 bg-[radial-gradient(circle,rgba(199,169,114,0.16)_0%,transparent_70%)]"
    />
  );

  return (
    <div
      aria-hidden="true"
      className={`relative select-none pointer-events-none ${className}`}
    >
      {/* Subtle localized atmospheric radial illumination behind the 3D fingerprint */}
      <div
        className="absolute inset-0 -z-10 scale-125 rounded-full"
        style={{
          background:
            'radial-gradient(circle at 50% 50%, rgba(255,252,244,0.72) 0%, rgba(216,189,145,0.16) 42%, transparent 72%)',
        }}
      />

      {contextLost ? (
        fallbackMark
      ) : (
        <CanvasErrorBoundary fallback={fallbackMark}>
          <Suspense fallback={fallbackMark}>
            <StudioCanvas
              active={!paused}
              mobile={compact}
              soft
              onContextLost={() => setContextLost(true)}
              onContextRestored={() => setContextLost(false)}
              camera={{ position: [0, 0, compact ? 7.4 : 7.15], fov: 31 }}
              shadow={false}
              extent={4.4}
            >
              <AuthFingerprintScene paused={paused} compact={compact} />
            </StudioCanvas>
          </Suspense>
        </CanvasErrorBoundary>
      )}
    </div>
  );
};
