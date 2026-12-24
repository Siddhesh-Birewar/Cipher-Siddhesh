import React, { useEffect, useRef } from 'react';

export type VoiceSphereState =
  | 'initializing'
  | 'listening'
  | 'paused'
  | 'processing'
  | 'responding'
  | 'completed';

interface VoiceSphereProps {
  state: VoiceSphereState;
  analyserRef: React.RefObject<AnalyserNode | null>;
  reducedMotion: boolean;
  exiting?: boolean;
  onExitComplete?: () => void;
  className?: string;
}

const VERTEX_SHADER_SOURCE = `
  attribute vec2 a_position;
  varying vec2 v_uv;
  void main() {
    v_uv = a_position * 0.5 + 0.5;
    gl_Position = vec4(a_position, 0.0, 1.0);
  }
`;

// CIPHER Living Pearl Fragment Shader:
// Silky, low-frequency liquid pearl-white (#F7F4EC) and champagne-gold (#D6B875) fluid fields
// with three coordinated systems:
//   A. Fluid colour morphing (macro-scale 2-octave domain warping — zero marble/cloudy grain)
//   B. Organic breathing (subtle internal luminosity & depth modulation)
//   C. Moving internal illumination (soft drifting warm highlights across pearl & gold regions)
// Zero rings, borders, orbiting elements, metallic chrome, or whole-sphere rotation.
const FRAGMENT_SHADER_SOURCE = `
  precision highp float;

  varying vec2 v_uv;
  uniform float u_flowTime;
  uniform float u_illumTime;
  uniform float u_breath;
  uniform float u_warp;
  uniform float u_energy;
  uniform float u_opacity;
  uniform float u_processing;
  uniform float u_responding;

  float hash21(vec2 p) {
    p = fract(p * vec2(127.1, 311.7));
    p += dot(p, p + 34.23);
    return fract(p.x * p.y);
  }

  float smoothNoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    // Quintic C2 interpolation for completely seamless, non-grainy liquid contours
    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);

    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));

    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
  }

  // Silky 2-octave macro fluid noise (deliberately avoids high-frequency cloudy/marble grit)
  float liquidField(vec2 p) {
    float n = 0.68 * smoothNoise(p);
    n += 0.32 * smoothNoise(p * 1.85 + vec2(11.3, 27.1));
    return n;
  }

  void main() {
    // Fixed crisp anti-aliased circular silhouette
    vec2 p = (v_uv * 2.0 - 1.0) / 0.96;
    float r = length(p);
    float mask = 1.0 - smoothstep(0.976, 1.0, r);
    if (mask <= 0.001) {
      gl_FragColor = vec4(0.0);
      return;
    }

    // Smooth hemispherical surface normal for soft dimensional depth
    float z = sqrt(max(0.0, 1.0 - dot(p, p)));
    vec3 normal = normalize(vec3(p * 0.94, z));

    // Gently project coordinates onto spherical dome (no rigid rotation of the sphere)
    vec2 st = p * (1.06 + (1.0 - z) * 0.32) + vec2(1.35, 0.85);
    float t = u_flowTime;

    // ─── System A: Continuous Fluid Colour Morphing ───
    // Broad organic currents where champagne gold and pearl white smoothly displace each other
    vec2 flowA = vec2(
      liquidField(st + vec2(t * 0.22, -t * 0.17)),
      liquidField(st + vec2(4.2, 2.9) + vec2(-t * 0.19, t * 0.24))
    );

    vec2 flowB = vec2(
      liquidField(st + u_warp * (flowA - 0.5) + vec2(1.8, 6.4) + vec2(t * 0.16, t * 0.13)),
      liquidField(st + u_warp * (flowA - 0.5) + vec2(7.1, 3.6) + vec2(-t * 0.14, -t * 0.18))
    );

    float macroField = liquidField(st + u_warp * (flowB - 0.5));
    float counterWave = liquidField(st * 0.92 - u_warp * 0.55 * (flowA - 0.5) + vec2(-t * 0.12, t * 0.15));

    // Crisp Pure White & Champagne Gold Palette (White dominant, ivory replaced with white)
    vec3 primaryPearl  = vec3(1.000, 1.000, 1.000); // #FFFFFF pure white
    vec3 warmIvory     = vec3(1.000, 1.000, 1.000); // #FFFFFF pure white (replaces ivory)
    vec3 champagneGold = vec3(0.839, 0.722, 0.459); // #D6B875 champagne gold
    vec3 paleGold      = vec3(0.914, 0.835, 0.647); // #E9D5A5 pale gold
    vec3 warmHighlight = vec3(1.000, 1.000, 1.000); // #FFFFFF crisp white highlight
    vec3 softShadow    = vec3(0.845, 0.838, 0.828); // Soft neutral grey

    // Keep pearl white visually dominant (~55–65%) with unmistakable flowing gold currents
    float ivoryMix = smoothstep(0.26, 0.64, macroField);
    float goldRegion = smoothstep(0.46, 0.78, macroField * 0.68 + flowB.x * 0.40);
    float paleGoldFlow = smoothstep(0.36, 0.72, counterWave * 0.62 + flowB.y * 0.44);
    float pearlSweep = smoothstep(0.50, 0.84, liquidField(st * 1.10 + (flowA - 0.5) * 1.25 - vec2(t * 0.13, -t * 0.10)));

    vec3 col = mix(primaryPearl, warmIvory, ivoryMix * 0.82);
    col = mix(col, paleGold, paleGoldFlow * 0.68);
    col = mix(col, champagneGold, goldRegion * 0.88);
    // Pearl white continuously displaces gold along smooth fluid crests
    col = mix(col, primaryPearl, pearlSweep * 0.56 * (1.0 - u_processing * 0.28));

    // ─── System C: Moving Internal Illumination ───
    // Soft luminous focal point drifting organically across the upper interior (Lissajous path)
    float it = u_illumTime;
    vec3 movingLightDir = normalize(vec3(
      -0.28 + sin(it * 0.53) * 0.34,
       0.34 + cos(it * 0.37) * 0.28,
       0.84
    ));
    float movingDiffuse = pow(clamp(dot(normal, movingLightDir), 0.0, 1.0), 3.2);
    float movingGlint = pow(clamp(dot(normal, normalize(movingLightDir + vec3(0.0, 0.0, 1.0))), 0.0, 1.0), 9.5);

    // Pearl regions receive soft luminous cream reflections; gold regions get warm champagne glow
    float illumStrength = 0.24 + u_breath * 0.07 + u_energy * 0.16 + u_responding * (0.14 + 0.08 * sin(it * 2.1));
    illumStrength *= (1.0 - u_processing * 0.28);
    vec3 regionHighlight = mix(warmHighlight, mix(paleGold, warmHighlight, 0.55), goldRegion);
    col = mix(col, regionHighlight, movingDiffuse * illumStrength);
    col = mix(col, warmHighlight, movingGlint * (0.30 + u_energy * 0.14 + u_breath * 0.05));

    // ─── Dimensional Pearl Depth & Natural Diffusion ───
    // 1. Fixed calm studio top-left key light for grounded 3D form
    vec3 studioKey = normalize(vec3(-0.36, 0.46, 0.81));
    float keyWrap = pow(clamp(0.5 + 0.5 * dot(normal, studioKey), 0.0, 1.0), 1.28);

    // 2. Soft warm neutral-grey lower-right shading (subtle breathing depth variation)
    float depthAmt = (1.0 - keyWrap) * (0.44 - u_breath * 0.04);
    col = mix(col, col * softShadow, depthAmt);

    // 3. Soft warm-ivory bounce light from bright CIPHER architectural surface below
    vec3 bounceDir = normalize(vec3(0.32, -0.66, 0.68));
    float bounce = pow(clamp(dot(normal, bounceDir), 0.0, 1.0), 2.1);
    col = mix(col, warmIvory, bounce * 0.34);

    // 4. Gentle subsurface rim diffusion so the pearl feels softly translucent
    float fresnel = pow(1.0 - z, 2.4);
    col = mix(col, mix(primaryPearl, warmHighlight, 0.45), fresnel * 0.22);

    // ─── System B: Gentle Internal Breathing Luminosity ───
    col = mix(col, warmHighlight, clamp(u_breath * 0.065, 0.0, 0.09));

    float outAlpha = mask * u_opacity;
    gl_FragColor = vec4(col * outAlpha, outAlpha);
  }
`;

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

function clamp01(v: number): number {
  return Math.max(0, Math.min(1, v));
}

function easeOutCubic(t: number): number {
  const c = clamp01(t);
  return 1 - Math.pow(1 - c, 3);
}

function compileShader(
  gl: WebGLRenderingContext,
  type: number,
  source: string
): WebGLShader | null {
  const shader = gl.createShader(type);
  if (!shader) return null;
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    gl.deleteShader(shader);
    return null;
  }
  return shader;
}

function initWebGLProgram(gl: WebGLRenderingContext): {
  program: WebGLProgram;
  buffer: WebGLBuffer;
  uniforms: {
    flowTime: WebGLUniformLocation | null;
    illumTime: WebGLUniformLocation | null;
    breath: WebGLUniformLocation | null;
    warp: WebGLUniformLocation | null;
    energy: WebGLUniformLocation | null;
    opacity: WebGLUniformLocation | null;
    processing: WebGLUniformLocation | null;
    responding: WebGLUniformLocation | null;
  };
} | null {
  const vs = compileShader(gl, gl.VERTEX_SHADER, VERTEX_SHADER_SOURCE);
  const fs = compileShader(gl, gl.FRAGMENT_SHADER, FRAGMENT_SHADER_SOURCE);
  if (!vs || !fs) {
    if (vs) gl.deleteShader(vs);
    if (fs) gl.deleteShader(fs);
    return null;
  }

  const program = gl.createProgram();
  if (!program) {
    gl.deleteShader(vs);
    gl.deleteShader(fs);
    return null;
  }

  gl.attachShader(program, vs);
  gl.attachShader(program, fs);
  gl.linkProgram(program);
  gl.deleteShader(vs);
  gl.deleteShader(fs);

  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    gl.deleteProgram(program);
    return null;
  }

  const buffer = gl.createBuffer();
  if (!buffer) {
    gl.deleteProgram(program);
    return null;
  }

  gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
  gl.bufferData(
    gl.ARRAY_BUFFER,
    new Float32Array([-1, -1, 1, -1, -1, 1, -1, 1, 1, -1, 1, 1]),
    gl.STATIC_DRAW
  );

  const posLoc = gl.getAttribLocation(program, 'a_position');
  gl.enableVertexAttribArray(posLoc);
  gl.vertexAttribPointer(posLoc, 2, gl.FLOAT, false, 0, 0);

  return {
    program,
    buffer,
    uniforms: {
      flowTime: gl.getUniformLocation(program, 'u_flowTime'),
      illumTime: gl.getUniformLocation(program, 'u_illumTime'),
      breath: gl.getUniformLocation(program, 'u_breath'),
      warp: gl.getUniformLocation(program, 'u_warp'),
      energy: gl.getUniformLocation(program, 'u_energy'),
      opacity: gl.getUniformLocation(program, 'u_opacity'),
      processing: gl.getUniformLocation(program, 'u_processing'),
      responding: gl.getUniformLocation(program, 'u_responding'),
    },
  };
}

/**
 * Elegant 2D Canvas fallback rendered only if WebGL is unavailable or context is lost.
 * Uses the exact Living Pearl palette with a smooth circular silhouette and zero rings.
 */
function drawFallbackLivingPearl(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  flowTime: number,
  energy: number,
  opacity: number
) {
  const cx = width / 2;
  const cy = height / 2;
  const r = Math.min(width, height) * 0.48;
  if (r <= 1) return;

  ctx.clearRect(0, 0, width, height);
  ctx.save();
  ctx.globalAlpha = opacity;
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, Math.PI * 2);
  ctx.clip();

  const base = ctx.createRadialGradient(
    cx - r * 0.28,
    cy - r * 0.34,
    r * 0.06,
    cx,
    cy,
    r * 1.05
  );
  base.addColorStop(0, '#FFFFFF');
  base.addColorStop(0.48, '#FFFFFF');
  base.addColorStop(0.80, '#F5F4F1');
  base.addColorStop(1, '#DCDAD6');
  ctx.fillStyle = base;
  ctx.fillRect(cx - r - 2, cy - r - 2, r * 2 + 4, r * 2 + 4);

  const drift = 0.38 + energy * 0.24;
  const lobes = [
    {
      x: cx + Math.sin(flowTime * 0.62) * r * drift,
      y: cy + Math.cos(flowTime * 0.54) * r * drift,
      rad: r * 0.84,
      c0: 'rgba(214, 184, 117, 0.76)', // #D6B875
      c1: 'rgba(214, 184, 117, 0)',
    },
    {
      x: cx + Math.cos(flowTime * 0.49 + 1.9) * r * drift,
      y: cy + Math.sin(flowTime * 0.58 + 0.8) * r * drift,
      rad: r * 0.76,
      c0: 'rgba(233, 213, 165, 0.68)', // #E9D5A5
      c1: 'rgba(233, 213, 165, 0)',
    },
    {
      x: cx + Math.sin(flowTime * 0.44 + 3.6) * r * (drift * 0.75),
      y: cy + Math.cos(flowTime * 0.47 + 2.4) * r * (drift * 0.75),
      rad: r * 0.68,
      c0: 'rgba(255, 255, 255, 0.92)', // #FFFFFF
      c1: 'rgba(255, 255, 255, 0)',
    },
  ];

  for (let i = 0; i < lobes.length; i += 1) {
    const l = lobes[i];
    const grad = ctx.createRadialGradient(l.x, l.y, 0, l.x, l.y, l.rad);
    grad.addColorStop(0, l.c0);
    grad.addColorStop(1, l.c1);
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.arc(l.x, l.y, l.rad, 0, Math.PI * 2);
    ctx.fill();
  }

  ctx.restore();
}

const ENTRANCE_DURATION_SEC = 0.56; // 560ms fade-and-scale materialisation (within 450–650 ms)
const EXIT_DURATION_SEC = 0.32; // 320ms gentle fade-and-settle exit

/**
 * CIPHER Living Pearl Voice Orb.
 * GPU-accelerated WebGL procedural fluid-gradient orb with coordinated fluid morphing,
 * subtle organic breathing, moving internal illumination, soft floating shadow,
 * genuine AnalyserNode audio reactivity, page-visibility throttling, and fade-and-scale lifecycle.
 */
export const VoiceSphere: React.FC<VoiceSphereProps> = ({
  state,
  analyserRef,
  reducedMotion,
  exiting = false,
  onExitComplete,
  className = '',
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const orbWrapRef = useRef<HTMLDivElement | null>(null);
  const shadowRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const stateRef = useRef<VoiceSphereState>(state);
  const reducedMotionRef = useRef<boolean>(reducedMotion);
  const exitingRef = useRef<boolean>(exiting);
  const onExitCompleteRef = useRef(onExitComplete);

  stateRef.current = state;
  reducedMotionRef.current = reducedMotion;
  exitingRef.current = exiting;
  onExitCompleteRef.current = onExitComplete;

  useEffect(() => {
    if (exiting && reducedMotion) {
      onExitCompleteRef.current?.();
    }
  }, [exiting, reducedMotion]);

  useEffect(() => {
    const container = containerRef.current;
    const orbWrap = orbWrapRef.current;
    const shadow = shadowRef.current;
    const canvas = canvasRef.current;
    if (!container || !orbWrap || !canvas) return;

    let width = 144;
    let height = 144;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);
    let contextLost = false;
    let pageHidden = document.visibilityState === 'hidden';

    const gl =
      (canvas.getContext('webgl2', {
        alpha: true,
        antialias: true,
        premultipliedAlpha: true,
      }) as WebGLRenderingContext | null) ||
      canvas.getContext('webgl', {
        alpha: true,
        antialias: true,
        premultipliedAlpha: true,
      });

    let glResources = gl ? initWebGLProgram(gl) : null;
    const ctx2d = !glResources ? canvas.getContext('2d') : null;

    const syncSize = () => {
      const rect = container.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = rect.width;
      height = rect.height;
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      if (gl && !contextLost) {
        gl.viewport(0, 0, canvas.width, canvas.height);
      } else if (ctx2d) {
        ctx2d.setTransform(dpr, 0, 0, dpr, 0, 0);
      }
    };

    const handleContextLost = (e: Event) => {
      e.preventDefault();
      contextLost = true;
      glResources = null;
    };

    const handleContextRestored = () => {
      if (!gl) return;
      contextLost = false;
      glResources = initWebGLProgram(gl);
      syncSize();
    };

    canvas.addEventListener('webglcontextlost', handleContextLost, false);
    canvas.addEventListener('webglcontextrestored', handleContextRestored, false);

    syncSize();
    const resizeObserver = new ResizeObserver(syncSize);
    resizeObserver.observe(container);

    // Pre-allocated typed buffers for genuine AnalyserNode reads (zero per-frame GC)
    let timeData = new Uint8Array(128);
    let freqData = new Uint8Array(64);

    let rafId = 0;
    let lastTs = performance.now();

    // Independent continuous clocks for the three animation systems (incommensurate rates)
    let flowTime = 2.8;
    let illumTime = 1.4;
    let breathTime = 0.0;

    let smoothedEnergy = 0;
    let smoothedMid = 0;
    let flowSpeed = 0.95;
    let illumSpeed = 1.10;
    let warpAmount = 1.70;
    let processingMix = 0;
    let respondingMix = 0;

    // Fade-and-scale lifecycle progress: 0 -> 1 on entrance, 1 -> 0 on exit
    let presence = reducedMotionRef.current ? 1 : 0;
    let exitNotified = false;

    const renderFrame = (opacityVal: number, breathNorm: number) => {
      if (gl && glResources && !contextLost) {
        gl.clearColor(0, 0, 0, 0);
        gl.clear(gl.COLOR_BUFFER_BIT);
        gl.useProgram(glResources.program);
        gl.uniform1f(glResources.uniforms.flowTime, flowTime);
        gl.uniform1f(glResources.uniforms.illumTime, illumTime);
        gl.uniform1f(glResources.uniforms.breath, breathNorm);
        gl.uniform1f(glResources.uniforms.warp, warpAmount);
        gl.uniform1f(glResources.uniforms.energy, smoothedEnergy);
        gl.uniform1f(glResources.uniforms.opacity, opacityVal);
        gl.uniform1f(glResources.uniforms.processing, processingMix);
        gl.uniform1f(glResources.uniforms.responding, respondingMix);
        gl.drawArrays(gl.TRIANGLES, 0, 6);
      } else if (ctx2d) {
        ctx2d.setTransform(dpr, 0, 0, dpr, 0, 0);
        drawFallbackLivingPearl(ctx2d, width, height, flowTime, smoothedEnergy, opacityVal);
      }
    };

    // Under prefers-reduced-motion: render one static crisp Living Pearl frame and stop
    if (reducedMotionRef.current) {
      orbWrap.style.transform = 'scale(1)';
      if (shadow) {
        shadow.style.opacity = '1';
        shadow.style.transform = 'translate(-50%, 0) scale(1)';
      }
      renderFrame(1, 0.5);
      return () => {
        resizeObserver.disconnect();
        canvas.removeEventListener('webglcontextlost', handleContextLost);
        canvas.removeEventListener('webglcontextrestored', handleContextRestored);
        if (gl && glResources) {
          gl.deleteBuffer(glResources.buffer);
          gl.deleteProgram(glResources.program);
        }
      };
    }

    const tick = (ts: number) => {
      if (pageHidden) {
        rafId = 0;
        return;
      }

      const dt = Math.min(0.05, Math.max(0.001, (ts - lastTs) / 1000));
      lastTs = ts;

      const currentState = stateRef.current;
      const isExitingNow = exitingRef.current;

      // Fade-and-scale entrance (0 -> 1 over 560ms) / gentle exit (1 -> 0 over 320ms)
      if (isExitingNow) {
        presence = Math.max(0, presence - dt / EXIT_DURATION_SEC);
      } else if (presence < 1) {
        presence = Math.min(1, presence + dt / ENTRANCE_DURATION_SEC);
      }
      const presenceEase = easeOutCubic(presence);

      // Genuine microphone audio reactivity (sampled strictly while listening)
      let targetEnergy = 0;
      let targetMid = 0;
      const analyser = analyserRef.current;

      if (!isExitingNow && currentState === 'listening' && analyser) {
        if (timeData.length !== analyser.fftSize) {
          timeData = new Uint8Array(analyser.fftSize);
        }
        if (freqData.length !== analyser.frequencyBinCount) {
          freqData = new Uint8Array(analyser.frequencyBinCount);
        }

        analyser.getByteTimeDomainData(timeData);
        let sumSq = 0;
        for (let i = 0; i < timeData.length; i += 1) {
          const s = (timeData[i] - 128) / 128;
          sumSq += s * s;
        }
        const rms = Math.sqrt(sumSq / timeData.length);
        targetEnergy = Math.max(0, Math.min(1, (rms - 0.008) * 7.5));

        analyser.getByteFrequencyData(freqData);
        const lowEnd = Math.max(1, Math.floor(freqData.length * 0.16));
        const midEnd = Math.max(lowEnd + 1, Math.floor(freqData.length * 0.58));
        let sumMid = 0;
        for (let i = lowEnd; i < midEnd; i += 1) {
          sumMid += freqData[i];
        }
        targetMid = Math.min(1, (sumMid / ((midEnd - lowEnd) * 255)) * 2.6);
      }

      // Snappy attack with smooth release for strong real-time speaker responsiveness
      const energyRate = targetEnergy > smoothedEnergy ? 0.42 : 0.14;
      smoothedEnergy = lerp(smoothedEnergy, targetEnergy, energyRate);
      smoothedMid = lerp(smoothedMid, targetMid, targetMid > smoothedMid ? 0.38 : 0.14);

      const targetFlowSpeed = isExitingNow
        ? 0.20
        : currentState === 'paused'
        ? 0.12
        : currentState === 'completed'
        ? 0.14
        : currentState === 'processing'
        ? 0.48
        : currentState === 'responding'
        ? 0.72
        : currentState === 'initializing'
        ? 0.78
        : 0.95 + smoothedEnergy * 2.20;

      const targetIllumSpeed = isExitingNow
        ? 0.25
        : currentState === 'paused'
        ? 0.18
        : currentState === 'processing'
        ? 0.56
        : currentState === 'responding'
        ? 1.45
        : 1.10 + smoothedEnergy * 1.65;

      const targetWarp = isExitingNow
        ? 1.35
        : currentState === 'paused' || currentState === 'completed'
        ? 1.38
        : currentState === 'processing'
        ? 1.56
        : currentState === 'responding'
        ? 1.78
        : 1.70 + smoothedEnergy * 1.85 + smoothedMid * 0.65;

      const stateRate = 1 - Math.exp(-dt * 6.5);
      flowSpeed = lerp(flowSpeed, targetFlowSpeed, stateRate);
      illumSpeed = lerp(illumSpeed, targetIllumSpeed, stateRate);
      warpAmount = lerp(warpAmount, targetWarp, stateRate);
      processingMix = lerp(
        processingMix,
        currentState === 'processing' ? 1 : 0,
        stateRate
      );
      respondingMix = lerp(
        respondingMix,
        currentState === 'responding' ? 1 : 0,
        stateRate
      );

      // Advance independent monotonic animation clocks (no visible resets or loops)
      flowTime += dt * flowSpeed;
      illumTime += dt * illumSpeed;
      const breathRate =
        currentState === 'paused' || currentState === 'completed' || isExitingNow
          ? 0.35
          : 1.0;
      breathTime += dt * breathRate;

      // System B: Subtle organic breathing (~4.7s period, ±1.6% scale + pronounced audio lift)
      const breathSin = Math.sin(breathTime * ((Math.PI * 2) / 4.7));
      const breathNorm = breathSin * 0.5 + 0.5;
      const breathAmp =
        (currentState === 'paused' || currentState === 'completed' ? 0.005 : 0.016) +
        smoothedEnergy * 0.022;
      const breathScale = 1 + breathSin * breathAmp;

      // Fade-and-scale entrance (0.94 -> 1.0) combined with subtle organic breathing
      const basePresenceScale = lerp(0.94, 1.0, presenceEase);
      const finalScale = basePresenceScale * breathScale;
      orbWrap.style.transform = `scale(${finalScale.toFixed(4)})`;

      // Floating shadow develops gradually on entrance and responds naturally to breathing
      if (shadow) {
        const shadowOpacity = presenceEase * (0.92 - breathSin * 0.08);
        const shadowScale = lerp(0.88, 1.0, presenceEase) * (1 - breathSin * 0.032);
        shadow.style.opacity = shadowOpacity.toFixed(3);
        shadow.style.transform = `translate(-50%, 0) scale(${shadowScale.toFixed(4)})`;
      }

      renderFrame(presenceEase, breathNorm);

      if (isExitingNow && presence <= 0.001) {
        if (!exitNotified) {
          exitNotified = true;
          onExitCompleteRef.current?.();
        }
        return;
      }

      rafId = requestAnimationFrame(tick);
    };

    const handleVisibilityChange = () => {
      pageHidden = document.visibilityState === 'hidden';
      if (!pageHidden && rafId === 0 && !exitNotified) {
        lastTs = performance.now();
        rafId = requestAnimationFrame(tick);
      }
    };

    document.addEventListener('visibilitychange', handleVisibilityChange);

    if (!pageHidden) {
      rafId = requestAnimationFrame(tick);
    }

    return () => {
      if (rafId) cancelAnimationFrame(rafId);
      document.removeEventListener('visibilitychange', handleVisibilityChange);
      resizeObserver.disconnect();
      canvas.removeEventListener('webglcontextlost', handleContextLost);
      canvas.removeEventListener('webglcontextrestored', handleContextRestored);
      if (gl && glResources) {
        gl.deleteBuffer(glResources.buffer);
        gl.deleteProgram(glResources.program);
      }
    };
  }, [analyserRef, reducedMotion]);

  return (
    <div
      ref={containerRef}
      aria-hidden="true"
      className={`relative select-none pointer-events-none ${className}`}
    >
      {/* Soft warm floating shadow beneath & behind the orb (responds naturally to breathing) */}
      <div
        ref={shadowRef}
        className="pointer-events-none absolute left-1/2 -bottom-[14%] w-[86%] h-[28%] -z-10"
        style={{
          opacity: 0,
          transform: 'translate(-50%, 0) scale(0.88)',
          willChange: 'transform, opacity',
        }}
      >
        {/* Soft warm ambient shadow behind the sphere */}
        <div
          className="absolute inset-x-[-22%] -top-[210%] bottom-[-25%] rounded-full"
          style={{
            background:
              'radial-gradient(ellipse at 50% 60%, rgba(120, 108, 92, 0.11) 0%, rgba(214, 184, 117, 0.06) 44%, rgba(120, 108, 92, 0) 72%)',
            filter: 'blur(16px)',
          }}
        />
        {/* Subtle directional floating elevation shadow directly underneath */}
        <div
          className="absolute inset-x-[8%] inset-y-[10%] rounded-full"
          style={{
            background:
              'radial-gradient(ellipse at 50% 50%, rgba(45, 42, 38, 0.15) 0%, rgba(138, 118, 86, 0.08) 54%, rgba(45, 42, 38, 0) 100%)',
            filter: 'blur(9px)',
          }}
        />
      </div>

      {/* Smooth fade-and-scale + organic breathing orb surface */}
      <div
        ref={orbWrapRef}
        className="w-full h-full pointer-events-none"
        style={{
          transform: 'scale(0.94)',
          willChange: 'transform',
        }}
      >
        <canvas ref={canvasRef} className="block w-full h-full pointer-events-none" />
      </div>
    </div>
  );
};
