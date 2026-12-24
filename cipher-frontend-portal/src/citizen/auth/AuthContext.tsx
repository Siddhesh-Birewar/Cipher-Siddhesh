import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import type { Session, User } from '@supabase/supabase-js';
import { CitizenPortalProfile } from './authTypes';
import {
  fetchAuthConfig,
  loadLocalSession,
  localLogout,
  localRefresh,
  LocalAuthSession,
  saveLocalSession,
} from './localAuthClient';
import { isSupabaseConfigured, supabase } from './supabaseClient';

export type AuthStatus = 'loading' | 'authenticated' | 'unauthenticated';

interface AuthContextValue {
  status: AuthStatus;
  user: User | null;
  session: Session | null;
  profile: CitizenPortalProfile | null;
  profileLoading: boolean;
  localAuthEnabled: boolean;
  applyLocalSession: (next: LocalAuthSession) => void;
  refreshProfile: (overrideToken?: string) => Promise<CitizenPortalProfile | null>;
  setProfile: React.Dispatch<React.SetStateAction<CitizenPortalProfile | null>>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function toCompatUser(ls: LocalAuthSession): User {
  return {
    id: ls.user.id,
    email: ls.user.email,
    email_confirmed_at: ls.user.email_confirmed_at,
    user_metadata: { full_name: ls.user.full_name, role: ls.user.role },
    app_metadata: { provider: 'local_dev_auth' },
    aud: 'cipher-local',
    created_at: ls.user.email_confirmed_at,
  } as unknown as User;
}

function toCompatSession(ls: LocalAuthSession): Session {
  return {
    access_token: ls.access_token,
    refresh_token: ls.refresh_token,
    token_type: 'bearer',
    expires_in: Math.max(0, ls.expires_at - Math.floor(Date.now() / 1000)),
    expires_at: ls.expires_at,
    user: toCompatUser(ls),
  } as Session;
}

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [status, setStatus] = useState<AuthStatus>('loading');
  const [session, setSession] = useState<Session | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [profile, setProfile] = useState<CitizenPortalProfile | null>(null);
  const [profileLoading, setProfileLoading] = useState(false);
  const [localAuthEnabled, setLocalAuthEnabled] = useState(false);

  const fetchProfile = useCallback(async (accessToken: string): Promise<CitizenPortalProfile | null> => {
    setProfileLoading(true);
    try {
      const resp = await fetch('/api/v1/citizen/auth/profile', {
        headers: { Authorization: `Bearer ${accessToken}` },
      });
      if (resp.status === 401) {
        // Stored local token is rejected (e.g. backend restarted with new signing key):
        // attempt one refresh, otherwise cleanly sign out so login UI becomes reachable.
        const stored = loadLocalSession();
        if (stored?.refresh_token) {
          const refreshed = await localRefresh(stored.refresh_token);
          if (refreshed) {
            saveLocalSession(refreshed);
            const cs = toCompatSession(refreshed);
            setSession(cs);
            setUser(cs.user);
            setStatus('authenticated');
            const retry = await fetch('/api/v1/citizen/auth/profile', {
              headers: { Authorization: `Bearer ${refreshed.access_token}` },
            });
            if (retry.ok) {
              const rData = await retry.json();
              const rProf = (rData?.profile || null) as CitizenPortalProfile | null;
              setProfile(rProf);
              return rProf;
            }
          }
        }
        saveLocalSession(null);
        setSession(null);
        setUser(null);
        setProfile(null);
        setStatus('unauthenticated');
        return null;
      }
      if (!resp.ok) {
        return null;
      }
      const data = await resp.json();
      const prof = (data?.profile || null) as CitizenPortalProfile | null;
      setProfile(prof);
      return prof;
    } catch {
      return null;
    } finally {
      setProfileLoading(false);
    }
  }, []);

  const applyLocalSession = useCallback(
    (next: LocalAuthSession) => {
      saveLocalSession(next);
      const cs = toCompatSession(next);
      setSession(cs);
      setUser(cs.user);
      setStatus('authenticated');
      fetchProfile(next.access_token);
    },
    [fetchProfile]
  );

  const refreshProfile = useCallback(
    async (overrideToken?: string) => {
      const token = overrideToken || session?.access_token;
      if (!token) return null;
      return fetchProfile(token);
    },
    [fetchProfile, session?.access_token]
  );

  useEffect(() => {
    let mounted = true;
    let supabaseUnsub: (() => void) | null = null;

    fetchAuthConfig().then(async (cfg) => {
      if (!mounted) return;
      if (cfg.local_auth_enabled) {
        setLocalAuthEnabled(true);
        const stored = loadLocalSession();
        if (!stored) {
          setStatus('unauthenticated');
          return;
        }
        const now = Math.floor(Date.now() / 1000);
        if (stored.expires_at <= now + 30) {
          const refreshed = await localRefresh(stored.refresh_token);
          if (!mounted) return;
          if (!refreshed) {
            saveLocalSession(null);
            setStatus('unauthenticated');
            return;
          }
          applyLocalSession(refreshed);
          return;
        }
        applyLocalSession(stored);
        return;
      }

      if (!isSupabaseConfigured) {
        setStatus('unauthenticated');
        return;
      }

      supabase.auth
        .getSession()
        .then(({ data }) => {
          if (!mounted) return;
          const s = data.session ?? null;
          setSession(s);
          setUser(s?.user ?? null);
          if (s?.access_token) {
            setStatus('authenticated');
            fetchProfile(s.access_token);
          } else {
            setProfile(null);
            setStatus('unauthenticated');
          }
        })
        .catch(() => {
          if (!mounted) return;
          setStatus('unauthenticated');
        });

      const { data: sub } = supabase.auth.onAuthStateChange((_event, nextSession) => {
        if (!mounted) return;
        setSession(nextSession);
        setUser(nextSession?.user ?? null);
        if (nextSession?.access_token) {
          setStatus('authenticated');
          fetchProfile(nextSession.access_token);
        } else {
          setProfile(null);
          setStatus('unauthenticated');
        }
      });
      supabaseUnsub = () => sub.subscription.unsubscribe();
    });

    return () => {
      mounted = false;
      if (supabaseUnsub) supabaseUnsub();
    };
  }, [applyLocalSession, fetchProfile]);

  const signOut = useCallback(async () => {
    try {
      if (localAuthEnabled) {
        await localLogout(session?.access_token, session?.refresh_token);
        saveLocalSession(null);
      } else {
        await supabase.auth.signOut();
      }
    } finally {
      setSession(null);
      setUser(null);
      setProfile(null);
      setStatus('unauthenticated');
    }
  }, [localAuthEnabled, session?.access_token, session?.refresh_token]);

  return (
    <AuthContext.Provider
      value={{
        status,
        user,
        session,
        profile,
        profileLoading,
        localAuthEnabled,
        applyLocalSession,
        refreshProfile,
        setProfile,
        signOut,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useCitizenAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useCitizenAuth must be used inside AuthProvider.');
  }
  return ctx;
}
