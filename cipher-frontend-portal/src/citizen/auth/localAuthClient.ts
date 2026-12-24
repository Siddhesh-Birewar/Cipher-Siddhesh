/** Client helpers for isolated local development authentication (`/api/v1/local-auth/*`). */

export interface LocalAuthSession {
  access_token: string;
  refresh_token: string;
  expires_at: number;
  user: {
    id: string;
    user_id: string;
    email: string;
    full_name: string;
    role: string;
    email_confirmed_at: string;
  };
}

const STORAGE_KEY = 'cipher_citizen_local_auth';

export function loadLocalSession(): LocalAuthSession | null {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as LocalAuthSession;
    if (!parsed?.access_token || !parsed?.refresh_token || !parsed?.user?.id) return null;
    return parsed;
  } catch {
    return null;
  }
}

export function saveLocalSession(session: LocalAuthSession | null): void {
  try {
    if (!session) {
      sessionStorage.removeItem(STORAGE_KEY);
      return;
    }
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(session));
  } catch {
    // Ignore storage quota errors
  }
}

export async function fetchAuthConfig(): Promise<{ auth_provider: string; local_auth_enabled: boolean }> {
  try {
    const resp = await fetch('/api/v1/local-auth/config');
    if (!resp.ok) return { auth_provider: 'supabase', local_auth_enabled: false };
    const data = await resp.json();
    return {
      auth_provider: String(data?.auth_provider || 'supabase'),
      local_auth_enabled: Boolean(data?.local_auth_enabled),
    };
  } catch {
    return { auth_provider: 'supabase', local_auth_enabled: false };
  }
}

export async function localCitizenRegister(params: {
  full_name: string;
  email: string;
  password: string;
}): Promise<{ session?: LocalAuthSession; error?: string }> {
  const resp = await fetch('/api/v1/local-auth/citizen/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(params),
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    return { error: String(data?.detail || 'Unable to register right now.') };
  }
  return { session: data as LocalAuthSession };
}

export async function localLogin(params: {
  email: string;
  password: string;
}): Promise<{ session?: LocalAuthSession; error?: string }> {
  const resp = await fetch('/api/v1/local-auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(params),
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    return { error: String(data?.detail || 'Invalid email address or password.') };
  }
  return { session: data as LocalAuthSession };
}

export async function localRefresh(refreshToken: string): Promise<LocalAuthSession | null> {
  try {
    const resp = await fetch('/api/v1/local-auth/refresh', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
    if (!resp.ok) return null;
    return (await resp.json()) as LocalAuthSession;
  } catch {
    return null;
  }
}

export async function localLogout(accessToken?: string | null, refreshToken?: string | null): Promise<void> {
  try {
    await fetch('/api/v1/local-auth/logout', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
      },
      body: JSON.stringify({ refresh_token: refreshToken || null }),
    });
  } catch {
    // Ignore network errors during logout cleanup
  }
}
