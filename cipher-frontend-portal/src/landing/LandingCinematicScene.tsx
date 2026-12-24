import React, { Component, Suspense, useEffect, useState } from 'react';
import { MotionValue, motion, useMotionValueEvent, useReducedMotion, useTransform } from 'motion/react';
import { useIsDesktop } from './primitives';
import { SiteArchitecturalCanvas } from '../components/SiteArchitecturalCanvas';
import { CinematicCanvas } from './three/lazy';
import type { LandingChoreographyState } from './choreography';

let webglSupport: boolean | null = null;
export function hasWebGLSupport() {
  if (webglSupport !== null) return webglSupport;
  try {
    const canvas = document.createElement('canvas');
    webglSupport = Boolean(canvas.getContext('webgl2') || canvas.getContext('webgl'));
  } catch {
    webglSupport = false;
  }
  return webglSupport;
}

class PersistentSceneBoundary extends Component<
  { onFail: () => void; children: React.ReactNode },
  { failed: boolean }
> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  componentDidCatch() {
    this.props.onFail();
  }
  render() {
    return this.state.failed ? null : this.props.children;
  }
}

interface LandingCinematicSceneProps {
  choreographyRef: React.MutableRefObject<LandingChoreographyState>;
  scrollProgressMV: MotionValue<number>;
  bgToneMV: MotionValue<number>;
  sceneOpacityMV: MotionValue<number>;
  onReady: () => void;
  onUnavailable: () => void;
}

/**
 * Layer 1 (environmental ivory/warm-stone ground + living architectural diamond lattice)
 * Layer 2 (single persistent 3D CIPHER sculpture spanning Hero & Conclusion).
 * Fixed behind Layer 3 foreground chapters, unmounts cleanly when leaving LandingPage.
 */
export const LandingCinematicScene: React.FC<LandingCinematicSceneProps> = ({
  choreographyRef,
  scrollProgressMV,
  bgToneMV,
  sceneOpacityMV,
  onReady,
  onUnavailable,
}) => {
  const reduce = Boolean(useReducedMotion());
  const desktop = useIsDesktop();
  const use3D = !reduce && hasWebGLSupport();
  const [active, setActive] = useState(use3D);
  const [canvasReady, setCanvasReady] = useState(false);
  const [contextLost, setContextLost] = useState(false);
  const [hiddenTab, setHiddenTab] = useState(
    typeof document !== 'undefined' ? document.hidden : false
  );

  const handleCanvasReady = React.useCallback(() => {
    setContextLost(false);
    setCanvasReady(true);
    onReady();
  }, [onReady]);

  const handleContextLost = React.useCallback(() => {
    setContextLost(true);
    setCanvasReady(false);
    onUnavailable();
  }, [onUnavailable]);

  const handleContextRestored = React.useCallback(() => {
    setContextLost(false);
    setCanvasReady(true);
    onReady();
  }, [onReady]);

  useEffect(() => {
    if (!use3D) onUnavailable();
  }, [use3D, onUnavailable]);

  useEffect(() => {
    const onVisibility = () => setHiddenTab(document.hidden);
    document.addEventListener('visibilitychange', onVisibility);
    return () => document.removeEventListener('visibilitychange', onVisibility);
  }, []);

  // Keep WebGL context mounted and only pause rendering when opacity is negligible or tab hidden
  useMotionValueEvent(sceneOpacityMV, 'change', (v) => {
    const shouldRender = use3D && v > 0.015;
    setActive((prev) => (prev === shouldRender ? prev : shouldRender));
  });

  void scrollProgressMV;
  void bgToneMV;
  const canvasVisibilityOpacity = useTransform(sceneOpacityMV, (v) => (canvasReady ? v : 0));

  return (
    <>
      {/* Layer 1: Unified site-wide architectural canvas (ivory-to-stone ground + 56px antique-brass lattice + shimmer + depth) */}
      <SiteArchitecturalCanvas mode="welcome" fixed />

      {/* Layer 2: Single persistent 3D CIPHER fingerprint sculpture */}
      {use3D && (
        <motion.div
          aria-hidden="true"
          style={{ opacity: canvasReady && !contextLost ? canvasVisibilityOpacity : 0 }}
          className="pointer-events-none fixed inset-0 z-10"
        >
          <div className="h-full w-full">
            <PersistentSceneBoundary onFail={onUnavailable}>
              <Suspense fallback={null}>
                <CinematicCanvas
                  active={active && !hiddenTab && !contextLost}
                  mobile={!desktop}
                  onReady={handleCanvasReady}
                  onContextLost={handleContextLost}
                  onContextRestored={handleContextRestored}
                  choreographyRef={choreographyRef}
                />
              </Suspense>
            </PersistentSceneBoundary>
          </div>
        </motion.div>
      )}
    </>
  );
};
