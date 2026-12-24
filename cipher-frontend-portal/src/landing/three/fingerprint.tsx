import React, { useMemo, useRef } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { mats } from './common';

/**
 * The CIPHER fingerprint — one sculpture reused across the whole experience.
 * Ridges are level sets of a warped flow field: loops around a core, flowing
 * near-horizontal ridges below, with organic islands, breaks and variable height.
 */
export const FP = { RX: 1.35, RY: 1.65, DOME: 0.14 };
export type FPDetail = 'high' | 'low';

export const surfaceZ = (x: number, y: number) =>
  FP.DOME * Math.sqrt(Math.max(0, 1 - (x / FP.RX) ** 2 - (y / FP.RY) ** 2));

function field(x: number, y: number) {
  const dx = x - 0.05;
  const dy = y - 0.2;
  const s = dy < 0 ? Math.exp(-3 * dy * dy) : 1;
  let f = Math.hypot(dx * s, dy / 1.18);
  f += 0.022 * Math.sin(7.1 * x + 3.3 * y) + 0.017 * Math.sin(5.3 * y - 8.7 * x + 1.3) + 0.011 * Math.sin(11 * x - 6 * y + 0.4);
  return f;
}

/** Marching squares with exact edge stitching → polylines for one contour level. */
function contour(level: number, vals: Float32Array, nx: number, ny: number, x0: number, y0: number, step: number) {
  const P = new Map<number, THREE.Vector2>();
  const adj = new Map<number, number[]>();
  const V = (i: number, j: number) => vals[j * nx + i];
  const kH = (i: number, j: number) => (j * nx + i) * 2;
  const kV = (i: number, j: number) => (j * nx + i) * 2 + 1;
  const pt = (key: number, ax: number, ay: number, av: number, bx: number, by: number, bv: number) => {
    if (!P.has(key)) {
      const t = (level - av) / (bv - av);
      P.set(key, new THREE.Vector2(ax + (bx - ax) * t, ay + (by - ay) * t));
    }
    return key;
  };
  const link = (a: number, b: number) => {
    if (!adj.has(a)) adj.set(a, []);
    if (!adj.has(b)) adj.set(b, []);
    adj.get(a)!.push(b);
    adj.get(b)!.push(a);
  };
  for (let j = 0; j < ny - 1; j++) {
    for (let i = 0; i < nx - 1; i++) {
      const v0 = V(i, j), v1 = V(i + 1, j), v2 = V(i + 1, j + 1), v3 = V(i, j + 1);
      const b0 = v0 > level, b1 = v1 > level, b2 = v2 > level, b3 = v3 > level;
      if (b0 === b1 && b1 === b2 && b2 === b3) continue;
      const xA = x0 + i * step, xB = xA + step, yA = y0 + j * step, yB = yA + step;
      const e = [
        b0 !== b1 ? pt(kH(i, j), xA, yA, v0, xB, yA, v1) : -1,
        b1 !== b2 ? pt(kV(i + 1, j), xB, yA, v1, xB, yB, v2) : -1,
        b3 !== b2 ? pt(kH(i, j + 1), xA, yB, v3, xB, yB, v2) : -1,
        b0 !== b3 ? pt(kV(i, j), xA, yA, v0, xA, yB, v3) : -1,
      ];
      const cross = e.filter((k) => k >= 0);
      if (cross.length === 2) link(cross[0], cross[1]);
      else if (cross.length === 4) {
        const centre = (v0 + v1 + v2 + v3) / 4 > level;
        if (centre === b0) {
          link(e[0], e[1]);
          link(e[2], e[3]);
        } else {
          link(e[3], e[0]);
          link(e[1], e[2]);
        }
      }
    }
  }
  const seen = new Set<number>();
  const lines: THREE.Vector2[][] = [];
  const walk = (start: number) => {
    const line = [P.get(start)!];
    seen.add(start);
    let prev = -1;
    let cur = start;
    for (;;) {
      const nb = adj.get(cur)!.find((n) => n !== prev && !seen.has(n));
      if (nb === undefined) break;
      line.push(P.get(nb)!);
      seen.add(nb);
      prev = cur;
      cur = nb;
    }
    return line;
  };
  for (const [k, n] of adj) if (n.length === 1 && !seen.has(k)) lines.push(walk(k));
  for (const k of adj.keys()) if (!seen.has(k)) lines.push(walk(k));
  return lines;
}

const hash = (n: number) => {
  const s = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return s - Math.floor(s);
};

const cache = new Map<FPDetail, THREE.BufferGeometry>();
const tierCache = new Map<FPDetail, [THREE.BufferGeometry, THREE.BufferGeometry, THREE.BufferGeometry]>();
const tickCache = new Map<number, THREE.BufferGeometry>();

function buildTickGeometry(count = 24) {
  const hit = tickCache.get(count);
  if (hit) return hit;
  const parts: THREE.BufferGeometry[] = [];
  for (let i = 0; i < count; i++) {
    const a = (i / count) * Math.PI * 2;
    const major = i % 6 === 0;
    const box = new THREE.BoxGeometry(major ? 0.014 : 0.008, major ? 0.055 : 0.032, 0.012);
    box.rotateZ(a + Math.PI / 2);
    box.translate(
      Math.cos(a) * (FP.RX + 0.062),
      Math.sin(a) * (FP.RY + 0.062),
      -0.025
    );
    parts.push(box);
  }
  const merged = mergeGeometries(parts, false)!;
  parts.forEach((p) => p.dispose());
  tickCache.set(count, merged);
  return merged;
}

function buildRidgeTiers(detail: FPDetail): [THREE.BufferGeometry, THREE.BufferGeometry, THREE.BufferGeometry] {
  const hit = tierCache.get(detail);
  if (hit) return hit;
  const high = detail === 'high';
  const N = high ? 170 : 90;
  const gap = high ? 0.082 : 0.118;
  const baseR = high ? 0.021 : 0.03;
  const radial = high ? 8 : 5;
  const step = (FP.RY * 2) / (N - 1);
  const nx = Math.ceil((FP.RX * 2) / step) + 1;
  const x0 = -FP.RX;
  const y0 = -FP.RY;
  const vals = new Float32Array(nx * N);
  for (let j = 0; j < N; j++) for (let i = 0; i < nx; i++) vals[j * nx + i] = field(x0 + i * step, y0 + j * step);

  const inside = (p: THREE.Vector2) => (p.x / FP.RX) ** 2 + (p.y / FP.RY) ** 2 < 0.9;
  const tierGeos: [THREE.BufferGeometry[], THREE.BufferGeometry[], THREE.BufferGeometry[]] = [[], [], []];
  let id = 0;

  for (let level = 0.07; level < 2.1; level += gap) {
    const tierIdx = level < 0.56 ? 0 : level < 1.15 ? 1 : 2;
    for (const line of contour(level, vals, nx, N, x0, y0, step)) {
      // Clip to the sculpted pad.
      const pieces: THREE.Vector2[][] = [];
      let cur: THREE.Vector2[] = [];
      for (const p of line) {
        if (inside(p)) cur.push(p);
        else if (cur.length) {
          pieces.push(cur);
          cur = [];
        }
      }
      if (cur.length) pieces.push(cur);

      for (const piece of pieces) {
        let len = 0;
        for (let k = 1; k < piece.length; k++) len += piece[k].distanceTo(piece[k - 1]);
        if (len < 0.14 || piece.length < 4) continue;
        id++;
        const tierBoost = tierIdx === 0 ? 0.008 : tierIdx === 1 ? 0.004 : 0;
        const lift = 0.004 + tierBoost + hash(id) * 0.012;
        const r = baseR * (0.82 + hash(id + 99) * 0.36);
        const pts = piece
          .filter((_, k) => k % 2 === 0 || k === piece.length - 1)
          .map((p) => new THREE.Vector3(p.x, p.y, surfaceZ(p.x, p.y) + lift));
        if (pts.length < 3) continue;
        const curve = new THREE.CatmullRomCurve3(pts, false, 'centripetal');
        const tube = new THREE.TubeGeometry(curve, Math.max(8, Math.floor(len * (high ? 70 : 36))), r, radial, false);
        tube.setAttribute('aPhase', new THREE.Float32BufferAttribute(new Array(tube.attributes.position.count).fill(hash(id + 7)), 1));
        tierGeos[tierIdx].push(tube);
        // Rounded ridge endings.
        for (const end of [pts[0], pts[pts.length - 1]]) {
          const cap = new THREE.SphereGeometry(r, radial, Math.max(3, radial / 2));
          cap.translate(end.x, end.y, end.z);
          cap.setAttribute('aPhase', new THREE.Float32BufferAttribute(new Array(cap.attributes.position.count).fill(-1), 1));
          tierGeos[tierIdx].push(cap);
        }
      }
    }
  }

  const merged = tierGeos.map((g) => {
    const m = mergeGeometries(g, false)!;
    g.forEach((item) => item.dispose());
    return m;
  }) as [THREE.BufferGeometry, THREE.BufferGeometry, THREE.BufferGeometry];
  tierCache.set(detail, merged);
  return merged;
}

export function getRidgeGeometry(detail: FPDetail) {
  const hit = cache.get(detail);
  if (hit) return hit;
  const tiers = buildRidgeTiers(detail);
  const merged = mergeGeometries(tiers, false)!;
  cache.set(detail, merged);
  return merged;
}

/** Brushed champagne-brass with a subtle band of light that travels along selected ridges. */
export function makeRidgeMaterial(opts: {
  color?: string;
  metalness?: number;
  roughness?: number;
  clearcoat?: number;
  clearcoatRoughness?: number;
  anisotropy?: number;
  pulseColor?: [number, number, number];
  cacheKey?: string;
} = {}) {
  const {
    color = '#B38B52',
    metalness = 0.78,
    roughness = 0.36,
    clearcoat = 0.18,
    clearcoatRoughness = 0.42,
    anisotropy = 0.65,
    pulseColor = [0.98, 0.89, 0.7],
    cacheKey = 'cipher-ridge-v2',
  } = opts;

  const m = new THREE.MeshPhysicalMaterial({
    color,
    metalness,
    roughness,
    anisotropy,
    clearcoat,
    clearcoatRoughness,
  });
  const u = { uTime: { value: 0 }, uGlow: { value: 0 }, uBoost: { value: 0 } };
  m.onBeforeCompile = (s) => {
    s.uniforms.uTime = u.uTime;
    s.uniforms.uGlow = u.uGlow;
    s.uniforms.uBoost = u.uBoost;
    s.vertexShader = s.vertexShader
      .replace('#include <common>', '#include <common>\nattribute float aPhase;\nvarying float vPhase;\nvarying float vAlong;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvPhase = aPhase;\nvAlong = uv.x;');
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float uTime;\nuniform float uGlow;\nuniform float uBoost;\nvarying float vPhase;\nvarying float vAlong;')
      .replace(
        '#include <emissivemap_fragment>',
        `#include <emissivemap_fragment>
        vec3 pCol = vec3(${pulseColor[0].toFixed(2)}, ${pulseColor[1].toFixed(2)}, ${pulseColor[2].toFixed(2)});
        if (vPhase >= 0.34) {
          float head = fract(uTime * 0.1 + vPhase);
          float d = head - vAlong;
          float band = (1.0 - smoothstep(0.0, 0.16, d)) * step(0.0, d);
          totalEmissiveRadiance += pCol * band * uGlow;
        }
        totalEmissiveRadiance += pCol * uBoost;`
      );
  };
  m.customProgramCacheKey = () => cacheKey;
  m.userData.u = u;
  return m;
}

export interface SculptState {
  /** 0 -> ridges initial state, 1 -> fully raised. */
  rise: number;
  /** Optional staggered per-tier rise [core, mid, outer] in 0..1. */
  tierRise?: [number, number, number];
  /** Optional scroll/mode-driven Z relief separation between tiers (0..1). */
  tierSpread?: number;
  /** Strength of the travelling light. */
  glow: number;
  /** Optional selected stratum (0 | 1 | 2 | null) for material focus. */
  focusTier?: number | null;
}

function buildOpenDatumFrame() {
  const parts: THREE.BufferGeometry[] = [];
  const spine = new THREE.CylinderGeometry(0.011, 0.011, FP.RY * 2.02, 10);
  parts.push(spine);
  const cross = new THREE.CylinderGeometry(0.007, 0.007, FP.RX * 1.9, 8);
  cross.rotateZ(Math.PI / 2);
  parts.push(cross);
  const merged = mergeGeometries(parts, false)!;
  parts.forEach((p) => p.dispose());
  return merged;
}

export const FingerprintSculpture: React.FC<{
  detail: FPDetail;
  state: React.MutableRefObject<SculptState>;
  base?: boolean;
  architectural?: boolean;
  mode?: 'medallion' | 'open';
}> = ({ detail, state, base = true, architectural = false, mode = 'medallion' }) => {
  const isOpen = mode === 'open';
  const useTiers = architectural || isOpen;
  const singleGeo = useMemo(() => (useTiers ? null : getRidgeGeometry(detail)), [detail, useTiers]);
  const tierGeos = useMemo(() => (useTiers ? buildRidgeTiers(detail) : null), [detail, useTiers]);
  const ridgeMat = useMemo(() => makeRidgeMaterial(), []);

  const emblemTierMats = useMemo(
    () =>
      !isOpen && architectural
        ? [0, 1, 2].map(() =>
            makeRidgeMaterial({
              color: '#17283E',
              metalness: 0.12,
              roughness: 0.44,
              anisotropy: 0.25,
              clearcoat: 0.24,
              clearcoatRoughness: 0.36,
              pulseColor: [0.88, 0.75, 0.5],
              cacheKey: 'cipher-emblem-navy',
            })
          )
        : null,
    [isOpen, architectural]
  );

  const tierMats = useMemo(
    () =>
      isOpen
        ? [
            // Tier 0: Refined brushed antique brass (Citizen Voice / Core Identity)
            makeRidgeMaterial({
              color: '#B38B52',
              metalness: 0.72,
              roughness: 0.38,
              anisotropy: 0.75,
              clearcoat: 0.14,
              pulseColor: [0.98, 0.9, 0.72],
              cacheKey: 'cipher-open-core',
            }),
            // Tier 1: Matte institutional navy ceramic (Preserved Evidence & Context)
            makeRidgeMaterial({
              color: '#17283E',
              metalness: 0.04,
              roughness: 0.56,
              anisotropy: 0,
              clearcoat: 0.18,
              clearcoatRoughness: 0.45,
              pulseColor: [0.78, 0.66, 0.46],
              cacheKey: 'cipher-open-mid',
            }),
            // Tier 2: Warm sandstone-bronze with deep teal review response (Authorised Routing)
            makeRidgeMaterial({
              color: '#C5AD87',
              metalness: 0.28,
              roughness: 0.52,
              anisotropy: 0.3,
              clearcoat: 0.1,
              pulseColor: [0.22, 0.58, 0.5],
              cacheKey: 'cipher-open-outer',
            }),
          ]
        : null,
    [isOpen]
  );

  const ridges = useRef<THREE.Mesh>(null);
  const backingRef = useRef<THREE.Group>(null);
  const bezelRef = useRef<THREE.Group>(null);
  const ivoryCoreRef = useRef<THREE.Group>(null);
  const tierRefs = [useRef<THREE.Mesh>(null), useRef<THREE.Mesh>(null), useRef<THREE.Mesh>(null)];
  const datumRings = [useRef<THREE.Mesh>(null), useRef<THREE.Mesh>(null), useRef<THREE.Mesh>(null)];
  const seg = detail === 'high' ? 128 : 64;
  const ticks = useMemo(() => (architectural && !isOpen ? buildTickGeometry(24) : null), [architectural, isOpen]);
  const openFrameGeo = useMemo(() => (isOpen ? buildOpenDatumFrame() : null), [isOpen]);
  const g = useMemo(
    () => ({
      plinth: new THREE.CylinderGeometry(1, 1, 0.11, seg).rotateX(Math.PI / 2).scale(FP.RX + 0.2, FP.RY + 0.2, 1),
      plate: new THREE.CylinderGeometry(1, 1, 0.1, seg).rotateX(Math.PI / 2).scale(FP.RX + 0.12, FP.RY + 0.12, 1),
      pad: new THREE.CylinderGeometry(1, 1, 0.1, seg).rotateX(Math.PI / 2).scale(FP.RX, FP.RY, 1),
      dome: new THREE.SphereGeometry(1, seg, seg / 3, 0, Math.PI * 2, 0, Math.PI / 2).rotateX(Math.PI / 2).scale(FP.RX, FP.RY, FP.DOME),
      rim: new THREE.TorusGeometry(1, 0.011, 8, seg * 2).scale(FP.RX + 0.004, FP.RY + 0.004, 1),
      plateRim: new THREE.TorusGeometry(1, 0.013, 8, seg * 2).scale(FP.RX + 0.12, FP.RY + 0.12, 1),
      outerRim: new THREE.TorusGeometry(1, 0.009, 8, seg * 2).scale(FP.RX + 0.2, FP.RY + 0.2, 1),
      hairlineOuter: new THREE.TorusGeometry(1, 0.0055, 8, seg * 2, Math.PI * 1.48).rotateZ(0.42).scale(FP.RX + 0.11, FP.RY + 0.11, 1),
      hairlineMid: new THREE.TorusGeometry(1, 0.0048, 8, seg * 2, Math.PI * 1.32).rotateZ(-1.9).scale(FP.RX * 0.72, FP.RY * 0.72, 1),
      hairlineCore: new THREE.TorusGeometry(1, 0.0042, 8, seg * 2, Math.PI * 1.18).rotateZ(0.68).scale(FP.RX * 0.44, FP.RY * 0.44, 1),
      ivoryArcLeft: new THREE.TorusGeometry(1, 0.012, 8, 64, Math.PI * 0.42).rotateZ(2.25).scale(FP.RX + 0.18, FP.RY + 0.18, 1),
      ivoryArcRight: new THREE.TorusGeometry(1, 0.012, 8, 64, Math.PI * 0.42).rotateZ(-0.9).scale(FP.RX + 0.18, FP.RY + 0.18, 1),
    }),
    [seg]
  );
  const m = useMemo(
    () => ({
      ivory: mats.ivory({ color: '#F4EFE6', roughness: 0.78 }),
      ivoryBracket: mats.ivory({ color: '#EAE3D5', roughness: 0.72 }),
      sand: mats.sandstone({ color: '#E9DFCD', roughness: 0.9 }),
      navy: mats.navyCeramic({ roughness: 0.56, clearcoat: 0.18 }),
      gold: mats.brushedGold({ roughness: 0.38, metalness: 0.72 }),
      goldDeep: mats.brushedGold({ color: '#B38B52', roughness: 0.44, metalness: 0.6 }),
    }),
    []
  );

  useFrame((s, dt) => {
    const { rise, tierRise, tierSpread = 0, glow, focusTier = null } = state.current;
    if (isOpen && tierRefs[0].current && tierRefs[1].current && tierRefs[2].current && tierMats) {
      const tr = tierRise ?? [rise, rise, rise];
      const baseZ = [0.07, 0.0, -0.05];
      const spreadZ = [0.85, 0.05, -0.78];
      for (let i = 0; i < 3; i++) {
        const mesh = tierRefs[i].current!;
        const isFocused = focusTier === i;
        const focusBoost = isFocused ? 0.14 : focusTier !== null ? -0.03 : 0;
        const targetZ = baseZ[i] + tierSpread * spreadZ[i] + focusBoost - 0.12 * (1 - tr[i]);
        const targetScale = 0.9 + 0.1 * tr[i] + (isFocused ? 0.022 : 0);
        mesh.position.z = THREE.MathUtils.damp(mesh.position.z, targetZ, 6.5, dt);
        mesh.scale.setScalar(THREE.MathUtils.damp(mesh.scale.x, targetScale, 6.5, dt));
        tierMats[i].userData.u.uTime.value = s.clock.elapsedTime;
        tierMats[i].userData.u.uGlow.value = glow * (isFocused ? 1.35 : 0.75);
        tierMats[i].userData.u.uBoost.value = THREE.MathUtils.damp(
          tierMats[i].userData.u.uBoost.value,
          isFocused ? 0.14 : 0,
          6,
          dt
        );
      }
      // Match each stratum's floating datum calibration ring to its separated Z-plane
      if (datumRings[0].current) {
        datumRings[0].current.position.z = THREE.MathUtils.damp(
          datumRings[0].current.position.z,
          -0.03 + tierSpread * (spreadZ[2] + 0.02),
          6.5,
          dt
        );
      }
      if (datumRings[1].current) {
        datumRings[1].current.position.z = THREE.MathUtils.damp(
          datumRings[1].current.position.z,
          0.01 + tierSpread * (spreadZ[1] - 0.02),
          6.5,
          dt
        );
      }
      if (datumRings[2].current) {
        datumRings[2].current.position.z = THREE.MathUtils.damp(
          datumRings[2].current.position.z,
          0.05 + tierSpread * (spreadZ[0] - 0.04),
          6.5,
          dt
        );
      }
    } else if (architectural && tierRefs[0].current && tierRefs[1].current && tierRefs[2].current && emblemTierMats) {
      const tr = tierRise ?? [rise, rise, rise];
      const spreadZ = [0.64, 0.42, 0.22];

      if (backingRef.current) {
        backingRef.current.position.z = THREE.MathUtils.damp(
          backingRef.current.position.z,
          -0.58 * tierSpread,
          6.5,
          dt
        );
      }
      if (bezelRef.current) {
        bezelRef.current.position.z = THREE.MathUtils.damp(
          bezelRef.current.position.z,
          -0.24 * tierSpread,
          6.5,
          dt
        );
      }
      if (ivoryCoreRef.current) {
        ivoryCoreRef.current.position.z = THREE.MathUtils.damp(
          ivoryCoreRef.current.position.z,
          -0.04 * tierSpread,
          6.5,
          dt
        );
      }

      for (let i = 0; i < 3; i++) {
        const mesh = tierRefs[i].current!;
        const isFocused = focusTier === i;
        const focusBoost = isFocused ? 0.06 : focusTier !== null ? -0.015 : 0;
        const targetZ = -0.06 * (1 - tr[i]) + tierSpread * spreadZ[i] + focusBoost;
        mesh.position.z = THREE.MathUtils.damp(mesh.position.z, targetZ, 6.5, dt);
        emblemTierMats[i].userData.u.uTime.value = s.clock.elapsedTime;
        emblemTierMats[i].userData.u.uGlow.value = glow * (isFocused ? 1.25 : 0.72);
        emblemTierMats[i].userData.u.uBoost.value = THREE.MathUtils.damp(
          emblemTierMats[i].userData.u.uBoost.value,
          isFocused ? 0.12 : 0,
          6,
          dt
        );
      }
    } else if (ridges.current) {
      ridges.current.position.z = -0.06 * (1 - rise);
      ridgeMat.userData.u.uTime.value = s.clock.elapsedTime;
      ridgeMat.userData.u.uGlow.value = glow * 0.85;
    }
  });

  if (isOpen && tierGeos && tierMats) {
    return (
      <group>
        {/* Minimal open-air architectural datum spine & calibration arcs (no enclosed medallion) */}
        <group position={[0, 0, -0.32]}>
          {openFrameGeo && <mesh geometry={openFrameGeo} material={m.ivoryBracket} />}
          <mesh geometry={g.ivoryArcLeft} material={m.navy} />
          <mesh geometry={g.ivoryArcRight} material={m.ivoryBracket} />
        </group>
        <mesh ref={datumRings[0]} geometry={g.hairlineOuter} material={m.goldDeep} position={[0, 0, -0.03]} />
        <mesh ref={datumRings[1]} geometry={g.hairlineMid} material={m.navy} position={[0, 0, 0.01]} />
        <mesh ref={datumRings[2]} geometry={g.hairlineCore} material={m.gold} position={[0, 0, 0.05]} />

        {/* Three open, independently layered spatial fingerprint strata */}
        <mesh ref={tierRefs[0]} geometry={tierGeos[0]} material={tierMats[0]} castShadow receiveShadow />
        <mesh ref={tierRefs[1]} geometry={tierGeos[1]} material={tierMats[1]} castShadow receiveShadow />
        <mesh ref={tierRefs[2]} geometry={tierGeos[2]} material={tierMats[2]} castShadow receiveShadow />
      </group>
    );
  }

  if (architectural && tierGeos && emblemTierMats) {
    return (
      <group>
        {base && (
          <>
            <group ref={backingRef}>
              <mesh geometry={g.plinth} material={m.sand} position={[0, 0, -0.175]} castShadow receiveShadow />
              <mesh geometry={g.plate} material={m.navy} position={[0, 0, -0.11]} castShadow receiveShadow />
            </group>
            <group ref={bezelRef}>
              <mesh geometry={g.outerRim} material={m.goldDeep} position={[0, 0, -0.12]} />
              {ticks && <mesh geometry={ticks} material={m.goldDeep} />}
              <mesh geometry={g.plateRim} material={m.gold} position={[0, 0, -0.06]} />
            </group>
            <group ref={ivoryCoreRef}>
              <mesh geometry={g.pad} material={m.ivory} position={[0, 0, -0.05]} castShadow receiveShadow />
              <mesh geometry={g.dome} material={m.ivory} receiveShadow castShadow />
              <mesh geometry={g.rim} material={m.gold} />
            </group>
          </>
        )}
        <mesh ref={tierRefs[0]} geometry={tierGeos[0]} material={emblemTierMats[0]} castShadow receiveShadow />
        <mesh ref={tierRefs[1]} geometry={tierGeos[1]} material={emblemTierMats[1]} castShadow receiveShadow />
        <mesh ref={tierRefs[2]} geometry={tierGeos[2]} material={emblemTierMats[2]} castShadow receiveShadow />
      </group>
    );
  }

  return (
    <group>
      {base && (
        <>
          <mesh geometry={g.plate} material={m.navy} position={[0, 0, -0.11]} castShadow receiveShadow />
          <mesh geometry={g.plateRim} material={m.gold} position={[0, 0, -0.06]} />
          <mesh geometry={g.pad} material={m.ivory} position={[0, 0, -0.05]} castShadow receiveShadow />
          <mesh geometry={g.dome} material={m.ivory} receiveShadow castShadow />
          <mesh geometry={g.rim} material={m.gold} />
        </>
      )}
      {singleGeo && <mesh ref={ridges} geometry={singleGeo} material={ridgeMat} castShadow receiveShadow />}
    </group>
  );
};
