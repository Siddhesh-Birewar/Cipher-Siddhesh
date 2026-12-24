import { sanitizeNextPortalPath } from './auth/authTypes';
import { parseCaseReferenceParam } from './cases/caseValidation';

export type CitizenRouteId =
  | 'conversation'
  | 'grievances'
  | 'case-detail'
  | 'updates'
  | 'help'
  | 'profile'
  | 'auth-login'
  | 'auth-register'
  | 'auth-pending'
  | 'auth-activate'
  | 'auth-forgot'
  | 'auth-reset'
  | 'not-found';

export type CitizenStaticRouteId = Exclude<
  CitizenRouteId,
  | 'not-found'
  | 'case-detail'
  | 'auth-login'
  | 'auth-register'
  | 'auth-pending'
  | 'auth-activate'
  | 'auth-forgot'
  | 'auth-reset'
>;

export type LegacySurfaceIntent = 'voice' | 'evidence' | 'review' | null;

export interface ResolvedCitizenLocation {
  route: CitizenRouteId;
  surfaceIntent: LegacySurfaceIntent;
  nextSubPath?: string;
  caseReference?: string | null;
  caseReferenceInvalidReason?: string | null;
}

export const CITIZEN_ROUTE_PATHS: Record<CitizenStaticRouteId, string> = {
  conversation: '',
  grievances: '/grievances',
  updates: '/updates',
  help: '/help',
  profile: '/profile',
};

export function buildCaseDetailSubPath(referenceId: string): string {
  return `/grievances/${encodeURIComponent(referenceId.trim())}`;
}

export function isAuthRoute(route: CitizenRouteId): boolean {
  return route.startsWith('auth-');
}

export function isProtectedCitizenRoute(route: CitizenRouteId): boolean {
  return (
    route === 'conversation' ||
    route === 'grievances' ||
    route === 'case-detail' ||
    route === 'updates' ||
    route === 'profile'
  );
}

/**
 * Resolves canonical Citizen Portal routes including authentication routes and
 * safe internal `next` redirect destinations.
 */
export function resolveCitizenLocation(subPath: string): ResolvedCitizenLocation {
  const [rawPathOnly, rawQuery = ''] = subPath.split('?', 2);
  // Also strip implicit Supabase hash fragments like #access_token=... if appended
  const pathOnly = rawPathOnly.split('#')[0].replace(/\/+$/, '');
  const query = new URLSearchParams(rawQuery);
  const nextSubPath = sanitizeNextPortalPath(query.get('next'));

  switch (pathOnly) {
    case '':
    case '/intake':
    case '/intake/chat':
      return { route: 'conversation', surfaceIntent: null };
    case '/intake/voice':
      return { route: 'conversation', surfaceIntent: 'voice' };
    case '/intake/evidence':
      return { route: 'conversation', surfaceIntent: 'evidence' };
    case '/intake/review':
      return { route: 'conversation', surfaceIntent: 'review' };
    case '/grievances':
      return { route: 'grievances', surfaceIntent: null };
    case '/updates':
    case '/notifications':
      return { route: 'updates', surfaceIntent: null };
    case '/help':
      return { route: 'help', surfaceIntent: null };
    case '/profile':
      return { route: 'profile', surfaceIntent: null };
    case '/login':
    case '/auth/login':
      return { route: 'auth-login', surfaceIntent: null, nextSubPath };
    case '/auth/register':
      return { route: 'auth-register', surfaceIntent: null, nextSubPath };
    case '/auth/pending':
      return { route: 'auth-pending', surfaceIntent: null, nextSubPath };
    case '/auth/activate':
      return { route: 'auth-activate', surfaceIntent: null, nextSubPath };
    case '/auth/forgot-password':
      return { route: 'auth-forgot', surfaceIntent: null, nextSubPath };
    case '/auth/reset-password':
      return { route: 'auth-reset', surfaceIntent: null, nextSubPath };
    default: {
      if (pathOnly.startsWith('/grievances/')) {
        const rest = pathOnly.slice('/grievances/'.length);
        if (rest.includes('/')) {
          return { route: 'not-found', surfaceIntent: null };
        }
        const parsed = parseCaseReferenceParam(rest);
        if (parsed.valid) {
          return {
            route: 'case-detail',
            surfaceIntent: null,
            caseReference: parsed.referenceId,
            caseReferenceInvalidReason: null,
          };
        }
        return {
          route: 'case-detail',
          surfaceIntent: null,
          caseReference: null,
          caseReferenceInvalidReason: parsed.reason,
        };
      }
      return { route: 'not-found', surfaceIntent: null };
    }
  }
}

export function resolveCitizenRoute(subPath: string): CitizenRouteId {
  return resolveCitizenLocation(subPath).route;
}
