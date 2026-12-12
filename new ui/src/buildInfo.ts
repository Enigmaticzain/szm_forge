/**
 * Identity of the UI bundle that is actually running, injected at build time
 * by build-identity.ts. Tests and tools that do not run the Vite plugin get an
 * explicit "unknown" identity rather than a made-up version.
 */
export interface UiBuildInfo {
  gitSha: string;
  dirty: boolean;
  buildTime: string;
  sourceTree: string;
}

const UNKNOWN: UiBuildInfo = { gitSha: 'unknown', dirty: true, buildTime: '', sourceTree: 'unknown' };

export const UI_BUILD: UiBuildInfo =
  typeof __SZM_BUILD__ !== 'undefined' ? __SZM_BUILD__ : UNKNOWN;

export function shortSha(sha: string): string {
  return /^[0-9a-f]{7,40}$/i.test(sha) ? sha.slice(0, 9) : sha;
}

/** e.g. "UI 01ec46730 · 2026-12-12" or "UI 01ec46730+modified · 2026-12-12". */
export function formatUiBuild(info: UiBuildInfo = UI_BUILD): string {
  const date = info.buildTime ? info.buildTime.slice(0, 10) : 'unknown date';
  return `UI ${shortSha(info.gitSha)}${info.dirty ? '+modified' : ''} · ${date}`;
}
