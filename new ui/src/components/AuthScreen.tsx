import React, { useState } from 'react';
import { Lock, User } from 'lucide-react';

interface Props { onLoginSuccess: (token: string) => void }

/** Compatibility login screen; remote identity is accepted only after /auth/me. */
export const AuthScreen: React.FC<Props> = ({ onLoginSuccess }) => {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setLoading(true);
    setError('');
    try {
      const response = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
      });
      const data = await response.json().catch(() => null) as { access_token?: string; username?: string; detail?: string; error?: string } | null;
      if (!response.ok || !data?.access_token || !data.username) {
        setError(data?.detail ?? data?.error ?? 'Login failed');
        return;
      }
      const profileResponse = await fetch('/api/auth/me', { headers: { Authorization: `Bearer ${data.access_token}` } });
      const profile = await profileResponse.json().catch(() => null) as { username?: string; projects?: unknown } | null;
      if (!profileResponse.ok || !profile?.username || profile.username !== data.username) {
        setError('The authentication service could not validate this session');
        return;
      }
      onLoginSuccess(data.access_token);
    } catch {
      setError('Authentication service is unavailable');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-full w-full items-center justify-center bg-forge-black p-4 text-forge-text">
      <div className="w-full max-w-sm border border-forge-border bg-forge-surface p-6">
        <h1 className="m-0 text-center text-xl font-bold tracking-widest text-forge-accent">SZM FORGE</h1>
        <p className="mb-6 mt-2 text-center font-mono text-[11px] text-forge-text-muted">AUTHORIZED PERSONNEL ONLY</p>
        {error && <div role="alert" className="mb-4 border border-forge-red/30 bg-forge-red/10 p-2 text-center text-[11px] text-forge-red">{error}</div>}
        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          <div>
            <label htmlFor="auth-username" className="mb-1 block font-mono text-[11px] text-forge-text-muted">USERNAME</label>
            <div className="relative"><User size={14} className="absolute left-2.5 top-2.5 text-forge-text-muted" /><input id="auth-username" type="text" autoComplete="username" value={username} onChange={event => setUsername(event.target.value)} className="w-full border border-forge-border bg-forge-dark py-2 pl-8 pr-3 font-mono text-[12px] text-forge-text outline-none focus:border-forge-accent" required /></div>
          </div>
          <div>
            <label htmlFor="auth-password" className="mb-1 block font-mono text-[11px] text-forge-text-muted">PASSWORD</label>
            <div className="relative"><Lock size={14} className="absolute left-2.5 top-2.5 text-forge-text-muted" /><input id="auth-password" type="password" autoComplete="current-password" value={password} onChange={event => setPassword(event.target.value)} className="w-full border border-forge-border bg-forge-dark py-2 pl-8 pr-3 font-mono text-[12px] text-forge-text outline-none focus:border-forge-accent" required /></div>
          </div>
          <button type="submit" disabled={loading} className="mt-2 bg-forge-accent py-2 font-mono text-[12px] font-bold text-forge-black disabled:opacity-50">{loading ? 'AUTHENTICATING…' : 'ACCESS SYSTEM'}</button>
        </form>
      </div>
    </div>
  );
};
