import React, { useEffect, useRef, useState } from 'react';
import {
  motion,
  MotionValue,
  useMotionValue,
  useMotionValueEvent,
  useReducedMotion,
  useScroll,
  useTransform,
} from 'motion/react';

export const EASE = [0.22, 1, 0.36, 1] as const;

export function useIsDesktop() {
  const query = '(min-width: 1024px)';
  const [desktop, setDesktop] = useState(
    () => typeof window !== 'undefined' && window.matchMedia(query).matches
  );
  useEffect(() => {
    const mq = window.matchMedia(query);
    const onChange = () => setDesktop(mq.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);
  return desktop;
}

/** Pinned, scroll-scrubbed scenes run only on desktop with motion allowed. */
export function useCinematic() {
  const reduce = Boolean(useReducedMotion());
  const desktop = useIsDesktop();
  return { pinned: desktop && !reduce, reduce };
}

export const JaaliPattern: React.FC<{ className?: string; opacity?: number }> = ({
  className = '',
  opacity = 0.5,
}) => (
  <svg className={`pointer-events-none ${className}`} aria-hidden="true" style={{ opacity }}>
    <defs>
      <pattern id="jaali" width="56" height="56" patternUnits="userSpaceOnUse">
        <path
          d="M-4 -4L60 60M60 -4L-4 60"
          fill="none"
          stroke="#B38B52"
          strokeOpacity="0.24"
          strokeWidth="0.85"
          shapeRendering="geometricPrecision"
        />
      </pattern>
    </defs>
    <rect width="100%" height="100%" fill="url(#jaali)" />
  </svg>
);

/** Fingerprint ridges built from concentric open arcs. */
export function fingerprintPaths(cx: number, cy: number, count: number, gap: number, start = 14) {
  return Array.from({ length: count }, (_, i) => {
    const r = start + i * gap;
    const skew = (i % 3) * 0.06;
    const x1 = cx - r;
    const y1 = cy + r * (0.32 + skew);
    const x2 = cx + r * (0.96 - skew / 2);
    const y2 = cy + r * (0.18 + skew);
    return `M ${x1} ${y1} A ${r} ${r * 1.16} 0 1 1 ${x2} ${y2}`;
  });
}

export const DrawnFingerprint: React.FC<{
  className?: string;
  ridges?: number;
  stroke?: string;
  delay?: number;
  animate?: boolean;
}> = ({ className = '', ridges = 11, stroke = '#B38B52', delay = 0.2, animate = true }) => {
  const paths = fingerprintPaths(200, 200, ridges, 15);
  return (
    <svg viewBox="0 0 400 420" className={className} fill="none" aria-hidden="true">
      {paths.map((d, i) => (
        <motion.path
          key={i}
          d={d}
          stroke={i % 4 === 0 ? '#17283E' : stroke}
          strokeOpacity={i % 4 === 0 ? 0.35 : 0.6}
          strokeWidth={1.1}
          strokeLinecap="round"
          initial={animate ? { pathLength: 0, opacity: 0 } : false}
          animate={{ pathLength: 1, opacity: 1 }}
          transition={{ duration: 1.8, delay: delay + i * 0.09, ease: EASE }}
        />
      ))}
    </svg>
  );
};

export const Reveal: React.FC<{
  children: React.ReactNode;
  delay?: number;
  y?: number;
  className?: string;
}> = ({ children, delay = 0, y = 14, className }) => {
  const reduce = useReducedMotion();
  return (
    <motion.div
      className={className}
      initial={reduce ? false : { opacity: 0.96, y }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 'some' }}
      transition={{ duration: 0.65, delay, ease: EASE }}
    >
      {children}
    </motion.div>
  );
};

export const ChapterLabel: React.FC<{ num: string; label: string }> = ({ num, label }) => (
  <div className="flex items-center gap-3 font-mono text-[11px] font-medium tracking-[0.18em] uppercase">
    <span className="text-[#B38B52]">Chapter {num}</span>
    <span className="h-px w-8 bg-[#D8BD91]" aria-hidden="true" />
    <span className="text-[#697586]">{label}</span>
  </div>
);

export interface SceneContext {
  step: number;
  progress: MotionValue<number>;
  pinned: boolean;
}

interface StickyChapterProps {
  id: string;
  num: string;
  label: string;
  headline: React.ReactNode;
  body: React.ReactNode;
  steps: string[];
  tone?: 'ivory' | 'stone';
  footnote?: React.ReactNode;
  children: (ctx: SceneContext) => React.ReactNode;
}

/**
 * Desktop: tall section with a pinned viewport; narrative on the left, a visual on the
 * right that advances through `steps` as the visitor scrolls.
 * Mobile / reduced motion: a normal stacked section showing the fully assembled visual.
 */
export const StickyChapter: React.FC<StickyChapterProps> = ({
  id,
  num,
  label,
  headline,
  body,
  steps,
  tone = 'ivory',
  footnote,
  children,
}) => {
  const { pinned } = useCinematic();
  const ref = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start start', 'end end'] });
  const staticProgress = useMotionValue(1);
  const [rawStep, setRawStep] = useState(0);

  useMotionValueEvent(scrollYProgress, 'change', (v) => {
    const next = Math.max(0, Math.min(steps.length - 1, Math.floor((v / 0.88) * steps.length)));
    setRawStep((prev) => (prev === next ? prev : next));
  });

  const step = pinned ? rawStep : steps.length - 1;
  const progress = pinned ? scrollYProgress : staticProgress;

  // Chapter enters with subtle depth and recedes gently as the next one arrives.
  const sceneScale = useTransform(scrollYProgress, [0, 0.08, 0.92, 1], [0.985, 1, 1, 0.99]);
  const sceneOpacity = useTransform(scrollYProgress, [0, 0.06, 0.94, 1], [0.6, 1, 1, 0.7]);

  // Chapter height accommodates sticky sequence without opaque full-bleed backgrounds
  // so Layer 1 environmental stone/ivory and Layer 2 persistent 3D sculpture show through.
  const backgroundStyle = {
    height: pinned ? `${100 + steps.length * 38}vh` : 'auto',
  };

  return (
    <section
      id={id}
      ref={ref}
      aria-labelledby={`${id}-title`}
      data-tone={tone}
      className="relative scroll-mt-16 border-t border-[#E8E4DC]/55"
      style={backgroundStyle}
    >
      <div className={pinned ? 'sticky top-0 h-screen flex items-center overflow-x-clip' : 'py-16 sm:py-24'}>
        <motion.div
          style={{ scale: pinned ? sceneScale : 1, opacity: pinned ? sceneOpacity : 1 }}
          className="w-full max-w-[1320px] mx-auto px-5 sm:px-8 lg:px-12 grid grid-cols-1 lg:grid-cols-[5fr_7fr] gap-10 lg:gap-14 items-center pt-0 lg:pt-12"
        >
          {/* Narrative */}
          <div className="max-w-[520px]">
            <ChapterLabel num={num} label={label} />
            <h2
              id={`${id}-title`}
              className="mt-4 font-heading text-[30px] sm:text-[38px] xl:text-[44px] font-bold leading-[1.1] tracking-[-0.025em] text-[#17283E]"
            >
              {headline}
            </h2>
            <p className="mt-4 text-[15.5px] sm:text-[16.5px] leading-[1.65] text-[#697586]">{body}</p>

            <ol className="mt-8 space-y-1" aria-label={`${label} sequence`}>
              {steps.map((s, i) => {
                const active = i === step;
                const done = i < step;
                return (
                  <li key={s} className="flex items-center gap-3 py-1.5">
                    <span
                      className={`font-mono text-[11px] w-6 transition-colors duration-500 ${
                        active ? 'text-[#B38B52]' : done ? 'text-[#17283E]/55' : 'text-[#697586]/50'
                      }`}
                    >
                      {String(i + 1).padStart(2, '0')}
                    </span>
                    <span
                      className={`h-px transition-all duration-500 ${
                        active ? 'w-10 bg-[#B38B52]' : 'w-4 bg-[#E8E4DC]'
                      }`}
                    />
                    <span
                      className={`text-sm transition-colors duration-500 ${
                        active ? 'text-[#17283E] font-semibold' : done ? 'text-[#17283E]/60' : 'text-[#697586]/70'
                      }`}
                    >
                      {s}
                    </span>
                  </li>
                );
              })}
            </ol>

            {footnote && <div className="mt-8">{footnote}</div>}
          </div>

          {/* Visual */}
          <div className="relative">{children({ step, progress, pinned })}</div>
        </motion.div>
      </div>
    </section>
  );
};

export const TrustNote: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div className="flex items-start gap-3 rounded-2xl border border-[#E8E4DC] bg-white/90 px-4 py-3.5 shadow-[0_6px_20px_-14px_rgba(23,40,62,0.18)]">
    <span className="mt-1.5 h-2 w-2 shrink-0 rotate-45 bg-[#287B69]" aria-hidden="true" />
    <p className="text-[13px] leading-[1.6] text-[#17283E]/85">{children}</p>
  </div>
);

export const MonoTag: React.FC<{ children: React.ReactNode; tone?: 'brass' | 'teal' | 'slate' | 'navy' }> = ({
  children,
  tone = 'slate',
}) => {
  const styles = {
    brass: 'bg-[#F6F1E7] text-[#8A6836] border-[#D8BD91]',
    teal: 'bg-[#EDF6F4] text-[#287B69] border-[#287B69]/25',
    slate: 'bg-[#F8F7F3] text-[#697586] border-[#E8E4DC]',
    navy: 'bg-[#17283E] text-white border-[#17283E]',
  };
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 font-mono text-[10.5px] font-medium tracking-wide ${styles[tone]}`}>
      {children}
    </span>
  );
};
