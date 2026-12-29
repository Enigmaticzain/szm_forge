// @vitest-environment node
import { afterEach, describe, expect, it, vi } from 'vitest';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  vi.resetModules();
});

describe('extrudeSketch backend authority', () => {
  it('surfaces a backend profile rejection instead of returning an offline solid', async () => {
    vi.stubEnv('VITE_ENABLE_BACKEND', 'true');
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({
      ok: false,
      detail: { code: 'invalid_profile', message: 'profile must be one complete contour' },
    }), { status: 422, headers: { 'Content-Type': 'application/json' } }));
    vi.stubGlobal('fetch', fetchMock);
    vi.resetModules();

    const { extrudeSketch } = await import('./forgeApi');
    await expect(extrudeSketch({ entities: [] }, 0.006)).rejects.toThrow(/invalid_profile/);
    expect(fetchMock).toHaveBeenCalledOnce();
  });
});
