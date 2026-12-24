import { lazy } from 'react';

// Code-split the persistent 3D CIPHER emblem canvas so Three.js loads asynchronously.
export const CinematicCanvas = lazy(() => import('./CinematicCanvas'));
