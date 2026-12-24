import { useReducedMotion } from 'motion/react';

export const CITIZEN_EASE_OUT = [0.22, 1, 0.36, 1] as const;
export const CITIZEN_EASE_CONTROL = [0.4, 0, 0.2, 1] as const;

export const CITIZEN_DURATIONS = {
  instant: 0.08,
  fast: 0.14,
  standard: 0.22,
  deliberate: 0.36,
  editorial: 0.56,
} as const;

export const CITIZEN_MOTION_LEVELS = {
  micro: 0.15,
  spatial: 0.24,
  signature: 0.72,
} as const;

export function useCitizenReducedMotion(): boolean {
  return Boolean(useReducedMotion());
}
