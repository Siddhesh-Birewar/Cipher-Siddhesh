import React, { Suspense, useEffect, useLayoutEffect, useRef } from 'react';
import * as THREE from 'three';
import { Canvas, useThree, type ThreeElements } from '@react-three/fiber';
import { ContactShadows, Environment, Lightformer } from '@react-three/drei';

/** Sculpted in light — shared palette. Champagne gold is deliberately desaturated. */
export const C = {
  gold: '#CDB898',
  goldDeep: '#A8895E',
  goldSoft: '#E4D7C1',
  ivory: '#F3EEE5',
  sand: '#E9DFCD',
  sandDeep: '#D8CBB2',
  paper: '#FBF9F4',
  navy: '#17283E',
  navyCeramic: '#1C2D43',
  teal: '#287B69',
};

export const damp = THREE.MathUtils.damp;
export const smooth = (v: number, a: number, b: number) => THREE.MathUtils.smoothstep(v, a, b);
export const clamp01 = (v: number) => THREE.MathUtils.clamp(v, 0, 1);
export const easeOut = (v: number) => 1 - Math.pow(1 - clamp01(v), 3);

/** Physically based material library shared by every scene. */
export const mats = {
  brushedGold: (extra: THREE.MeshPhysicalMaterialParameters = {}) =>
    new THREE.MeshPhysicalMaterial({
      color: C.gold,
      metalness: 1,
      roughness: 0.34,
      anisotropy: 0.7,
      clearcoat: 0.2,
      clearcoatRoughness: 0.4,
      ...extra,
    }),
  polishedGold: (extra: THREE.MeshPhysicalMaterialParameters = {}) =>
    new THREE.MeshPhysicalMaterial({ color: C.gold, metalness: 1, roughness: 0.2, clearcoat: 0.5, clearcoatRoughness: 0.2, ...extra }),
  navyCeramic: (extra: THREE.MeshPhysicalMaterialParameters = {}) =>
    new THREE.MeshPhysicalMaterial({ color: C.navyCeramic, metalness: 0, roughness: 0.34, clearcoat: 1, clearcoatRoughness: 0.12, ...extra }),
  ivory: (extra: THREE.MeshStandardMaterialParameters = {}) => new THREE.MeshStandardMaterial({ color: C.ivory, roughness: 0.8, ...extra }),
  sandstone: (extra: THREE.MeshStandardMaterialParameters = {}) => new THREE.MeshStandardMaterial({ color: C.sand, roughness: 0.92, ...extra }),
  paper: () => new THREE.MeshStandardMaterial({ color: C.paper, roughness: 0.88 }),
  glass: (mobile: boolean, extra: THREE.MeshPhysicalMaterialParameters = {}) =>
    mobile
      ? new THREE.MeshPhysicalMaterial({ color: '#FFFFFF', transparent: true, opacity: 0.32, roughness: 0.08, clearcoat: 1, ...extra })
      : new THREE.MeshPhysicalMaterial({
          color: '#FFFFFF',
          transmission: 1,
          thickness: 0.6,
          roughness: 0.07,
          ior: 1.45,
          clearcoat: 1,
          clearcoatRoughness: 0.05,
          attenuationColor: new THREE.Color('#EFE5D4'),
          attenuationDistance: 3,
          ...extra,
        }),
};

/** Window-level pointer so canvases can stay pointer-events: none; resets smoothly on leave. */
export function usePointer() {
  const ref = useRef({ x: 0, y: 0 });
  useEffect(() => {
    const onMove = (e: PointerEvent) => {
      ref.current.x = (e.clientX / window.innerWidth) * 2 - 1;
      ref.current.y = -((e.clientY / window.innerHeight) * 2 - 1);
    };
    const onReset = () => {
      ref.current.x = 0;
      ref.current.y = 0;
    };
    window.addEventListener('pointermove', onMove, { passive: true });
    document.addEventListener('mouseleave', onReset);
    window.addEventListener('blur', onReset);
    return () => {
      window.removeEventListener('pointermove', onMove);
      document.removeEventListener('mouseleave', onReset);
      window.removeEventListener('blur', onReset);
    };
  }, []);
  return ref;
}

/** Every mesh beneath the group casts and receives shadows. */
export const Shadowed: React.FC<{ children: React.ReactNode } & ThreeElements['group']> = ({ children, ...props }) => {
  const ref = useRef<THREE.Group>(null);
  useLayoutEffect(() => {
    ref.current?.traverse((o) => {
      if ((o as THREE.Mesh).isMesh) {
        o.castShadow = true;
        o.receiveShadow = true;
      }
    });
  });
  return (
    <group ref={ref} {...props}>
      {children}
    </group>
  );
};

/** Reveal a tube along its length (TubeGeometry indices are ordered along the path). */
export function setTubeReveal(geo: THREE.BufferGeometry, t: number) {
  const total = geo.index ? geo.index.count : 0;
  geo.setDrawRange(0, Math.floor((total * clamp01(t)) / 6) * 6);
}

interface ShadowSpec {
  y: number;
  scale: number;
  opacity?: number;
}

const Studio: React.FC<{ mobile: boolean; shadow: ShadowSpec | false; extent: number; soft?: boolean }> = ({
  mobile,
  shadow,
  extent,
  soft = false,
}) => (
  <>
    <ambientLight intensity={soft ? 0.65 : 0.42} color="#FFF8EE" />
    {/* Large soft key light with real shadows */}
    <directionalLight
      position={[4.5, 7, 6]}
      intensity={soft ? 1.25 : 1.55}
      color="#FFF6E8"
      castShadow={!mobile}
      shadow-mapSize={[2048, 2048]}
      shadow-bias={-0.0002}
      shadow-normalBias={0.02}
      shadow-radius={soft ? 8 : 6}
      shadow-camera-left={-extent}
      shadow-camera-right={extent}
      shadow-camera-top={extent}
      shadow-camera-bottom={-extent}
      shadow-camera-near={0.5}
      shadow-camera-far={30}
    />
    {/* Gentle fill and a subtle rim */}
    <directionalLight position={[-6, 2, 4]} intensity={soft ? 0.58 : 0.38} color="#F2F4F8" />
    <directionalLight position={[0, 4, -7]} intensity={soft ? 0.62 : 0.9} color="#FFF3E0" />
    <Environment resolution={mobile ? 64 : 256} frames={1}>
      <Lightformer form="rect" intensity={soft ? 1.8 : 2.6} color="#FFF8EE" position={[0, 5, 6]} scale={[12, 5, 1]} target={[0, 0, 0]} />
      <Lightformer form="rect" intensity={soft ? 1.2 : 1.1} color="#F6EFE2" position={[-7, 1, 2]} scale={[4, 8, 1]} target={[0, 0, 0]} />
      <Lightformer form="rect" intensity={soft ? 1.15 : 1.4} color="#FFFFFF" position={[7, 2, 1]} scale={[3, 8, 1]} target={[0, 0, 0]} />
      <Lightformer form="rect" intensity={soft ? 0.65 : 0.8} color="#FFF2DC" position={[0, 2, -8]} scale={[10, 2, 1]} target={[0, 0, 0]} />
      <Lightformer form="rect" intensity={soft ? 0.55 : 0.35} color={soft ? '#EAE4D8' : '#2A3B52'} position={[0, -5, 0]} scale={[12, 12, 1]} target={[0, 0, 0]} />
    </Environment>
    {shadow && (
      <ContactShadows
        position={[0, shadow.y, 0]}
        scale={shadow.scale}
        opacity={shadow.opacity ?? 0.34}
        blur={soft ? 2.8 : 2.4}
        far={6}
        resolution={mobile ? 256 : 512}
        color="#3D3426"
      />
    )}
  </>
);

interface StudioCanvasProps {
  active: boolean;
  mobile: boolean;
  camera: { position: [number, number, number]; fov: number };
  lookAt?: [number, number, number];
  shadow?: ShadowSpec | false;
  /** Half-size of the key light's shadow frustum. */
  extent?: number;
  /** Balanced exhibition lighting without harsh metallic reflections. */
  soft?: boolean;
  /** Fires once after the first WebGL frame has rendered. */
  onReady?: () => void;
  /** Fires if the active WebGL context is lost or restored. */
  onContextLost?: () => void;
  onContextRestored?: () => void;
  children: React.ReactNode;
}

const ContextLossWatcher: React.FC<{
  onContextLost?: () => void;
  onContextRestored?: () => void;
}> = ({ onContextLost, onContextRestored }) => {
  const gl = useThree((s) => s.gl);
  useEffect(() => {
    const dom = gl.domElement;
    const handleLost = (e: Event) => {
      e.preventDefault();
      onContextLost?.();
    };
    const handleRestored = () => {
      onContextRestored?.();
    };
    dom.addEventListener('webglcontextlost', handleLost);
    dom.addEventListener('webglcontextrestored', handleRestored);
    return () => {
      dom.removeEventListener('webglcontextlost', handleLost);
      dom.removeEventListener('webglcontextrestored', handleRestored);
    };
  }, [gl, onContextLost, onContextRestored]);
  return null;
};

const ReadyNotifier: React.FC<{ onReady?: () => void }> = ({ onReady }) => {
  const fired = useRef(false);
  useEffect(() => {
    if (!onReady || fired.current) return;
    let raf2 = 0;
    const raf1 = requestAnimationFrame(() => {
      raf2 = requestAnimationFrame(() => {
        if (!fired.current) {
          fired.current = true;
          onReady();
        }
      });
    });
    return () => {
      cancelAnimationFrame(raf1);
      if (raf2) cancelAnimationFrame(raf2);
    };
  }, [onReady]);
  return null;
};

export const StudioCanvas: React.FC<StudioCanvasProps> = ({
  active,
  mobile,
  camera,
  lookAt,
  shadow = false,
  extent = 4,
  soft = false,
  onReady,
  onContextLost,
  onContextRestored,
  children,
}) => (
  <Canvas
    frameloop={active ? 'always' : 'never'}
    dpr={mobile ? [1, 1.3] : [1, 1.75]}
    shadows={mobile ? false : { type: THREE.PCFShadowMap }}
    gl={{ antialias: true, alpha: true, powerPreference: 'high-performance' }}
    camera={{ position: camera.position, fov: camera.fov, near: 0.1, far: 100 }}
    resize={{ offsetSize: true }}
    onCreated={({ camera: cam, gl }) => {
      if (lookAt) cam.lookAt(...lookAt);
      gl.toneMappingExposure = soft ? 0.98 : 1.02;
    }}
    style={{ pointerEvents: 'none' }}
  >
    <Studio mobile={mobile} shadow={shadow} extent={extent} soft={soft} />
    <ReadyNotifier onReady={onReady} />
    <ContextLossWatcher onContextLost={onContextLost} onContextRestored={onContextRestored} />
    <Suspense fallback={null}>{children}</Suspense>
  </Canvas>
);

/** Small extruded 2D shape helpers for engraved icons and emblems. */
export const shapeRect = (x: number, y: number, w: number, h: number) => {
  const s = new THREE.Shape();
  s.moveTo(x, y);
  s.lineTo(x + w, y);
  s.lineTo(x + w, y + h);
  s.lineTo(x, y + h);
  s.closePath();
  return s;
};
export const shapeRing = (r1: number, r2: number, cx = 0, cy = 0) => {
  const s = new THREE.Shape();
  s.absarc(cx, cy, r2, 0, Math.PI * 2, false);
  const h = new THREE.Path();
  h.absarc(cx, cy, r1, 0, Math.PI * 2, true);
  s.holes.push(h);
  return s;
};
export const shieldShape = (w = 0.5, h = 0.6) => {
  const s = new THREE.Shape();
  s.moveTo(0, h / 2);
  s.quadraticCurveTo(w * 0.28, h * 0.44, w / 2, h * 0.38);
  s.lineTo(w / 2, h * 0.02);
  s.quadraticCurveTo(w * 0.44, -h * 0.32, 0, -h / 2);
  s.quadraticCurveTo(-w * 0.44, -h * 0.32, -w / 2, h * 0.02);
  s.lineTo(-w / 2, h * 0.38);
  s.quadraticCurveTo(-w * 0.28, h * 0.44, 0, h / 2);
  return s;
};
export const checkShape = (sc = 1) => {
  const s = new THREE.Shape();
  const p: [number, number][] = [[-0.5, 0.02], [-0.32, 0.2], [-0.12, 0.0], [0.34, 0.46], [0.52, 0.28], [-0.12, -0.36]];
  s.moveTo(p[0][0] * sc, p[0][1] * sc);
  p.slice(1).forEach(([x, y]) => s.lineTo(x * sc, y * sc));
  s.closePath();
  return s;
};
