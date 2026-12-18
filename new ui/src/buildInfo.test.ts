import { describe, expect, it } from 'vitest';
import { formatUiBuild, shortSha, UI_BUILD } from './buildInfo';
import { computeBuildIdentity } from '../build-identity';

describe('UI build identity', () => {
  it('is injected from the build, not hard-coded', () => {
    // Vitest runs the Vite config, so the plugin's define is present.
    expect(UI_BUILD.gitSha).toMatch(/^([0-9a-f]{40}|unknown)$/);
    expect(UI_BUILD.buildTime === '' || !Number.isNaN(Date.parse(UI_BUILD.buildTime))).toBe(true);
  });

  it('formats short SHA, modified state and date', () => {
    expect(formatUiBuild({ gitSha: '01ec4673050d1b47bb5f8c9ba3a04b2523cbda41', dirty: false,
      buildTime: '2026-12-12T10:00:00.000Z', sourceTree: 'x' })).toBe('UI 01ec46730 · 2026-12-12');
    expect(formatUiBuild({ gitSha: '01ec4673050d1b47bb5f8c9ba3a04b2523cbda41', dirty: true,
      buildTime: '2026-12-12T10:00:00.000Z', sourceTree: 'x' })).toBe('UI 01ec46730+modified · 2026-12-12');
    expect(shortSha('unknown')).toBe('unknown');
  });

  it('honours explicit overrides for builds without Git', () => {
    const id = computeBuildIdentity(__dirname, {
      SZM_BUILD_SHA: 'a'.repeat(40), SZM_BUILD_DIRTY: '0', SOURCE_DATE_EPOCH: '1765500000',
      SZM_BUILD_SOURCE_TREE: 'b'.repeat(40),
    } as NodeJS.ProcessEnv);
    expect(id).toEqual({ gitSha: 'a'.repeat(40), dirty: false,
      buildTime: new Date(1765500000 * 1000).toISOString(), sourceTree: 'b'.repeat(40) });
  });
});
