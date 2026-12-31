// @vitest-environment jsdom
import React from 'react';
import { act, renderHook, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthProvider, useAuth } from './AuthContext';

const wrapper: React.FC<React.PropsWithChildren> = ({ children }) => <AuthProvider>{children}</AuthProvider>;
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {
  status,
  headers: { 'Content-Type': 'application/json' },
});

beforeEach(() => localStorage.clear());
afterEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

describe('AuthContext remote session contract', () => {
  it('does not persist a login until the bearer token validates a matching profile', async () => {
    localStorage.setItem('szm-auth-signed-out', 'true');
    const fetchMock = vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(json({ access_token: 'token-1', username: 'ada' }))
      .mockResolvedValueOnce(json({ username: 'ada', projects: ['pump'] }));
    const { result } = renderHook(useAuth, { wrapper });

    let error: string | null = null;
    await act(async () => { error = await result.current.login('ada', 'secret1'); });

    expect(error).toBeNull();
    expect(result.current.user).toMatchObject({ username: 'ada', projects: ['pump'], mode: 'remote' });
    expect(localStorage.getItem('szm-auth-token')).toBe('token-1');
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls[1][0]).toBe('/api/auth/me');
  });

  it('rejects a token that cannot be validated without creating a remote identity', async () => {
    localStorage.setItem('szm-auth-signed-out', 'true');
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(json({ access_token: 'token-2', username: 'ada' }))
      .mockResolvedValueOnce(json({ detail: 'Invalid or expired token' }, 401));
    const { result } = renderHook(useAuth, { wrapper });

    let error: string | null = null;
    await act(async () => { error = await result.current.login('ada', 'secret1'); });

    expect(error).toMatch(/Invalid or expired token/);
    expect(result.current.user).toBeNull();
    expect(result.current.token).toBeNull();
    expect(localStorage.getItem('szm-auth-token')).toBeNull();
  });

  it('validates a stored token and signs out when the service rejects it', async () => {
    localStorage.setItem('szm-auth-token', 'stale-token');
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(json({ detail: 'Invalid or expired token' }, 401));
    const { result } = renderHook(useAuth, { wrapper });

    await waitFor(() => expect(localStorage.getItem('szm-auth-signed-out')).toBe('true'));
    expect(result.current.user).toBeNull();
    expect(result.current.token).toBeNull();
  });

  it('rejects a mismatched /auth/me profile without persisting either value', async () => {
    localStorage.setItem('szm-auth-signed-out', 'true');
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(json({ access_token: 'token-3', username: 'ada' }))
      .mockResolvedValueOnce(json({ username: 'different-user', projects: [] }));
    const { result } = renderHook(useAuth, { wrapper });

    let error: string | null = null;
    await act(async () => { error = await result.current.login('ada', 'secret1'); });

    expect(error).toMatch(/different user profile/);
    expect(result.current.user).toBeNull();
    expect(result.current.token).toBeNull();
    expect(localStorage.getItem('szm-auth-token')).toBeNull();
    expect(localStorage.getItem('szm-auth-user')).toBeNull();
  });

  it('removes a stale bearer token when restoring an offline workspace', () => {
    localStorage.setItem('szm-auth-token', 'stale-token');
    localStorage.setItem('szm-auth-user', JSON.stringify({ username: 'Offline workspace', projects: [], mode: 'offline' }));
    const { result } = renderHook(useAuth, { wrapper });

    expect(result.current.user).toMatchObject({ mode: 'offline' });
    expect(result.current.token).toBeNull();
    expect(localStorage.getItem('szm-auth-token')).toBeNull();
  });

  it('offers a real local offline session after sign-out', async () => {
    localStorage.setItem('szm-auth-signed-out', 'true');
    const { result } = renderHook(useAuth, { wrapper });

    act(() => result.current.continueOffline());

    expect(result.current.user).toMatchObject({ username: 'Offline workspace', mode: 'offline' });
    expect(result.current.token).toBeNull();
    expect(localStorage.getItem('szm-auth-signed-out')).toBeNull();
  });
});
