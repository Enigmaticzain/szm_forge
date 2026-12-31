import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';

const AI_BASE = '/api';
const TOKEN_KEY = 'szm-auth-token';
const USER_KEY = 'szm-auth-user';
const SIGNED_OUT_KEY = 'szm-auth-signed-out';

export interface AuthUser {
  username: string;
  projects: string[];
  /** Offline is a local session, not an authenticated remote identity. */
  mode?: 'remote' | 'offline';
}

interface AuthContextType {
  user: AuthUser | null;
  token: string | null;
  login: (username: string, password: string) => Promise<string | null>;
  register: (username: string, password: string) => Promise<string | null>;
  continueOffline: () => void;
  logout: () => void;
  addProject: (name: string) => Promise<void>;
  removeProject: (name: string) => Promise<void>;
  authFetch: (input: RequestInfo, init?: RequestInit) => Promise<Response>;
}

const AuthContext = createContext<AuthContextType | null>(null);

interface Session { token: string | null; user: AuthUser | null }

const offlineUser = (): AuthUser => ({ username: 'Offline workspace', projects: [], mode: 'offline' });

function readStorage(key: string): string | null {
  try { return localStorage.getItem(key); } catch { return null; }
}

function writeStorage(key: string, value: string): void {
  try { localStorage.setItem(key, value); } catch { /* storage is optional */ }
}

function removeStorage(key: string): void {
  try { localStorage.removeItem(key); } catch { /* storage is optional */ }
}

function initialSession(): Session {
  const storedToken = readStorage(TOKEN_KEY);
  const rawUser = readStorage(USER_KEY);
  if (rawUser) {
    try {
      const parsed = JSON.parse(rawUser) as AuthUser;
      if (parsed.mode === 'offline' && typeof parsed.username === 'string') {
        // Offline mode is explicitly token-free; never carry a stale remote
        // bearer token into a local session.
        if (storedToken) removeStorage(TOKEN_KEY);
        return { token: null, user: parsed };
      }
    } catch { /* ignore malformed storage */ }
  }
  // A stored remote token is never trusted as a profile until /auth/me validates it.
  if (storedToken) return { token: storedToken, user: null };
  if (readStorage(SIGNED_OUT_KEY) === 'true') {
    removeStorage(USER_KEY);
    return { token: null, user: null };
  }
  if (rawUser) removeStorage(USER_KEY);
  // The browser engine is a real offline mode. It has no remote token or user claim.
  return { token: null, user: offlineUser() };
}

function errorDetail(payload: unknown, fallback: string): string {
  if (payload && typeof payload === 'object' && 'detail' in payload) {
    const detail = (payload as { detail?: unknown }).detail;
    if (typeof detail === 'string') return detail;
  }
  return fallback;
}

/** Validate both the bearer token and the profile returned by the real auth service. */
async function validateRemoteProfile(token: string, fallback: string, signal?: AbortSignal): Promise<AuthUser> {
  const response = await fetch(`${AI_BASE}/auth/me`, {
    headers: { Authorization: `Bearer ${token}` },
    signal,
  });
  const payload = await response.json().catch(() => null) as unknown;
  if (!response.ok) throw new Error(errorDetail(payload, fallback));
  if (!payload || typeof payload !== 'object') throw new Error(fallback);
  const profile = payload as { username?: unknown; projects?: unknown };
  if (typeof profile.username !== 'string' || !profile.username.trim()) throw new Error(fallback);
  return {
    username: profile.username,
    projects: Array.isArray(profile.projects)
      ? profile.projects.filter((project): project is string => typeof project === 'string')
      : [],
    mode: 'remote',
  };
}

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [session, setSession] = useState<Session>(initialSession);
  const { token, user } = session;

  const persist = useCallback((nextToken: string, nextUser: AuthUser) => {
    writeStorage(TOKEN_KEY, nextToken);
    writeStorage(USER_KEY, JSON.stringify(nextUser));
    removeStorage(SIGNED_OUT_KEY);
    setSession({ token: nextToken, user: nextUser });
  }, []);

  const logout = useCallback(() => {
    removeStorage(TOKEN_KEY);
    removeStorage(USER_KEY);
    writeStorage(SIGNED_OUT_KEY, 'true');
    setSession({ token: null, user: null });
  }, []);

  const continueOffline = useCallback(() => {
    removeStorage(TOKEN_KEY);
    removeStorage(SIGNED_OUT_KEY);
    const nextUser = offlineUser();
    writeStorage(USER_KEY, JSON.stringify(nextUser));
    setSession({ token: null, user: nextUser });
  }, []);

  // Validate a stored remote token instead of accepting a fabricated identity.
  useEffect(() => {
    // login/register validate before persist; do not validate the same token
    // a second time and race the freshly established profile.
    if (!token || user) return undefined;
    let cancelled = false;
    const controller = new AbortController();
    validateRemoteProfile(token, 'Stored session is invalid or expired', controller.signal)
      .then(nextUser => {
        if (cancelled) return;
        writeStorage(USER_KEY, JSON.stringify(nextUser));
        setSession({ token, user: nextUser });
      }).catch(() => {
      if (cancelled) return;
      removeStorage(TOKEN_KEY);
      removeStorage(USER_KEY);
      writeStorage(SIGNED_OUT_KEY, 'true');
      setSession({ token: null, user: null });
    });
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [token, user]);

  useEffect(() => {
    if (token && user?.mode === 'remote') writeStorage(USER_KEY, JSON.stringify(user));
  }, [token, user]);

  const login = useCallback(async (username: string, password: string): Promise<string | null> => {
    try {
      const response = await fetch(`${AI_BASE}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
      });
      const data = await response.json().catch(() => null) as { access_token?: string; username?: string } | null;
      if (!response.ok || !data?.access_token || !data.username) return errorDetail(data, 'Login failed');
      const profile = await validateRemoteProfile(data.access_token, 'The authentication service could not validate this session');
      if (profile.username !== data.username) return 'The authentication service returned a different user profile';
      persist(data.access_token, profile);
      return null;
    } catch (error) {
      return error instanceof Error && error.message !== 'Failed to fetch'
        ? error.message
        : 'Authentication service is unavailable';
    }
  }, [persist]);

  const register = useCallback(async (username: string, password: string): Promise<string | null> => {
    try {
      const response = await fetch(`${AI_BASE}/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
      });
      const data = await response.json().catch(() => null) as { access_token?: string; username?: string } | null;
      if (!response.ok || !data?.access_token || !data.username) return errorDetail(data, 'Registration failed');
      const profile = await validateRemoteProfile(data.access_token, 'The authentication service could not validate this registration');
      if (profile.username !== data.username) return 'The authentication service returned a different user profile';
      persist(data.access_token, profile);
      return null;
    } catch (error) {
      return error instanceof Error && error.message !== 'Failed to fetch'
        ? error.message
        : 'Authentication service is unavailable';
    }
  }, [persist]);

  const authFetch = useCallback((input: RequestInfo, init: RequestInit = {}): Promise<Response> => {
    return fetch(input, {
      ...init,
      headers: { ...(init.headers ?? {}), ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    });
  }, [token]);

  const refreshProjects = useCallback(async (activeToken: string) => {
    const response = await fetch(`${AI_BASE}/auth/projects`, { headers: { Authorization: `Bearer ${activeToken}` } });
    if (!response.ok) throw new Error('Could not refresh projects');
    const data = await response.json() as { projects?: string[] };
    const projects = Array.isArray(data.projects)
      ? data.projects.filter((project): project is string => typeof project === 'string')
      : [];
    setSession(current => current.token === activeToken && current.user?.mode === 'remote'
      ? { ...current, user: { ...current.user, projects } }
      : current);
  }, []);

  const addProject = useCallback(async (name: string) => {
    if (!token) throw new Error('Remote project management requires sign in.');
    const response = await fetch(`${AI_BASE}/auth/projects`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify({ project_name: name }),
    });
    if (!response.ok) throw new Error('Could not create project');
    await refreshProjects(token);
  }, [token, refreshProjects]);

  const removeProject = useCallback(async (name: string) => {
    if (!token) throw new Error('Remote project management requires sign in.');
    const response = await fetch(`${AI_BASE}/auth/projects/${encodeURIComponent(name)}`, {
      method: 'DELETE',
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!response.ok) throw new Error('Could not remove project');
    await refreshProjects(token);
  }, [token, refreshProjects]);

  return (
    <AuthContext.Provider value={{ user, token, login, register, continueOffline, logout, addProject, removeProject, authFetch }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextType {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
