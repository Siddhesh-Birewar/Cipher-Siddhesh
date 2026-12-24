import React, { useRef } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { FingerprintSculpture, type SculptState } from './fingerprint';
import { clamp01, damp, easeOut, usePointer } from './common';
import type { LandingChoreographyState } from '../choreography';

interface Props {
  choreographyRef: React.MutableRefObject<LandingChoreographyState>;
}

const HERO_FOV = 31;
const TAN_HALF_FOV = Math.tan((HERO_FOV * Math.PI) / 360);
const HERO_CAM_Z = 7.55;

export const CinematicFingerprint: React.FC<Props> = ({ choreographyRef }) => {
  const { camera } = useThree();
  const group = useRef<THREE.Group>(null);
  const born = useRef<number | null>(null);
  const snapped = useRef(false);
  const spreadVal = useRef(0);
  const travelX = useRef(0);
  const travelY = useRef(0);
  const mobile = choreographyRef.current.mobile;

  const state = useRef<SculptState>({
    rise: 1,
    tierRise: [1, 1, 1],
    tierSpread: 0,
    glow: 0.34,
    focusTier: null,
  });

  const pointer = usePointer();

  useFrame((s, dt) => {
    const g = group.current;
    if (!g) return;
    const t = s.clock.elapsedTime;
    if (born.current === null) born.current = t;
    const since = t - born.current;

    const ch = choreographyRef.current;
    const pose = ch.pose;
    const detach = ch.heroDetach;
    const isMob = ch.mobile;
    const { viewportW, viewportH, anchorX, anchorY, anchorH } = ch.heroAnchor;
    const vw = Math.max(320, viewportW);
    const vh = Math.max(480, viewportH);

    // 1. Exact initial hero stage anchor (tracks DOM scroll while detach < 1)
    const heroWorldH = 2 * HERO_CAM_Z * TAN_HALF_FOV;
    const heroWorldW = heroWorldH * (vw / vh);
    const ndcX = (anchorX / vw) * 2 - 1;
    const effectiveAnchorY = anchorY + ch.heroTopPx;
    const ndcY = 1 - (effectiveAnchorY / vh) * 2;
    const heroWorldX = ndcX * (heroWorldW / 2);
    const heroWorldY = ndcY * (heroWorldH / 2);
    const heroScale = (isMob ? 0.84 : 1.02) * (anchorH / vh);

    // 2. Consistent viewport-proportional scale across travel & conclusion keyframes (prevents 768px laptop clipping O01)
    const poseWorldH = 2 * pose.cameraZ * TAN_HALF_FOV;
    const travelBaseScale = isMob
      ? (poseWorldH * 0.29) / 3.35
      : (poseWorldH * 0.45) / 3.35;
    const poseScale = travelBaseScale * pose.scaleMul;

    // 3. Full emblem ridge identity active from frame 1 (zero partial/broken reveal)
    state.current.rise = 1;
    state.current.tierRise = [1, 1, 1];
    state.current.focusTier = null;

    spreadVal.current = damp(spreadVal.current, pose.tierSpread, 6.5, dt);
    state.current.tierSpread = spreadVal.current;

    const introGlow = 0.28 + 0.1 * easeOut(since / 0.8);
    state.current.glow = clamp01(Math.max(introGlow, pose.glow));

    // 4. Camera & world-space choreography (max ~2.5-3.5 deg restrained pointer tilt)
    const ptrX = isMob ? 0 : pointer.current.x;
    const ptrY = isMob ? 0 : pointer.current.y;
    const targetCamZ = pose.cameraZ;
    const targetCamX = ptrX * 0.04;
    const targetCamY = ptrY * 0.024;

    const breathFloat = Math.sin(t * 0.48) * 0.011;
    const breathY = Math.sin(t * 0.42) * 0.01;
    const breathX = Math.cos(t * 0.34) * 0.005;

    const targetRotY = pose.rotY + breathY + ptrX * 0.055;
    const targetRotX = pose.rotX + breathX - ptrY * 0.035;
    const targetRotZ = pose.rotZ;

    const footerWorldLift =
      ch.chapterIndex >= 7 && ch.footerLiftPx > 0
        ? (ch.footerLiftPx / vh) * poseWorldH
        : 0;

    if (!snapped.current) {
      snapped.current = true;
      travelX.current = pose.x;
      travelY.current = pose.y;
      camera.position.set(targetCamX, targetCamY, targetCamZ);
      camera.lookAt(0, 0, 0);
      g.position.set(
        THREE.MathUtils.lerp(heroWorldX, travelX.current, detach),
        THREE.MathUtils.lerp(heroWorldY, travelY.current + footerWorldLift, detach) + breathFloat,
        pose.depthZ
      );
      g.scale.setScalar(THREE.MathUtils.lerp(heroScale, poseScale, detach));
      g.rotation.set(targetRotX, targetRotY, targetRotZ);
    } else {
      camera.position.z = damp(camera.position.z, targetCamZ, 5.5, dt);
      camera.position.x = damp(camera.position.x, targetCamX, 5.5, dt);
      camera.position.y = damp(camera.position.y, targetCamY, 5.5, dt);
      camera.lookAt(0, 0, 0);

      travelX.current = damp(travelX.current, pose.x, 7.5, dt);
      travelY.current = damp(travelY.current, pose.y, 7.5, dt);
      g.position.x = THREE.MathUtils.lerp(heroWorldX, travelX.current, detach);
      g.position.y =
        THREE.MathUtils.lerp(heroWorldY, travelY.current, detach) + footerWorldLift + breathFloat;
      g.position.z = damp(g.position.z, pose.depthZ, 7.5, dt);
      g.scale.setScalar(damp(g.scale.x, THREE.MathUtils.lerp(heroScale, poseScale, detach), 7.5, dt));
      g.rotation.y = damp(g.rotation.y, targetRotY, 5.5, dt);
      g.rotation.x = damp(g.rotation.x, targetRotX, 5.5, dt);
      g.rotation.z = damp(g.rotation.z, targetRotZ, 5.5, dt);
    }
  });

  return (
    <group ref={group} scale={0.5}>
      <FingerprintSculpture
        detail={mobile ? 'low' : 'high'}
        state={state}
        mode="medallion"
        architectural
      />
    </group>
  );
};
