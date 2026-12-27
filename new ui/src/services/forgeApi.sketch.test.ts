// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest';

import { addConstraint, createPlateSketch } from '../offline/sketchModel';

const rectangle = {
  units: 'mm' as const,
  plane: { origin: [0, 0, 0] as [number, number, number], normal: [0, 0, 1] as [number, number, number] },
  entities: [
    { id: 1, type: 'line' as const, p1: [0, 0] as [number, number], p2: [100, 0] as [number, number] },
    { id: 2, type: 'line' as const, p1: [100, 0] as [number, number], p2: [100, 60] as [number, number] },
    { id: 3, type: 'line' as const, p1: [100, 60] as [number, number], p2: [0, 60] as [number, number] },
    { id: 4, type: 'line' as const, p1: [0, 60] as [number, number], p2: [0, 0] as [number, number] },
  ],
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

async function loadForgeApi(networkEnabled: boolean) {
  vi.resetModules();
  vi.stubEnv('VITE_ENABLE_BACKEND', networkEnabled ? 'true' : 'false');
  return import('./forgeApi');
}

afterEach(() => {
  window.history.replaceState({}, '', '/');
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  vi.resetModules();
});

describe('sketch extrusion API units and backend authority', () => {
  it('reports duplicate constraints and refuses an incompatible model despite a usable flat cache', async () => {
    const api = await loadForgeApi(false);
    const model = createPlateSketch();
    const duplicate = addConstraint(model, 'distance', ['p2', 'p1'], { value: 100 });
    const input = { ...rectangle, model };
    const solved = await api.solveSketch(input);
    expect(solved?.solved).toBe(true);
    expect(solved?.redundant_constraints).toEqual([duplicate]);
    const conflict = addConstraint(model, 'distance', ['p1', 'p2'], { value: 120 });
    const failed = await api.solveSketch(input);
    expect(failed?.solved).toBe(false);
    expect(failed?.conflicting_constraints).toContain(conflict);
    expect((await api.extrudeSketch(input, 6, 'mm'))?.ok).toBe(false);
  });

  it('converts metre depths once in offline mode', async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal('fetch', fetchMock);
    const api = await loadForgeApi(false);
    const result = await api.extrudeSketch(rectangle, 0.006);
    expect(fetchMock).not.toHaveBeenCalled();
    expect(result?.volume_m3).toBeCloseTo(0.000036, 12);
  });

  it('sends the explicit distance unit and trusts the network result', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ ok: true, volume_m3: 0.000036 }));
    vi.stubGlobal('fetch', fetchMock);
    const api = await loadForgeApi(true);
    const result = await api.extrudeSketch(rectangle, 0.006, 'm');
    expect(fetchMock).toHaveBeenCalledOnce();
    const request = JSON.parse(fetchMock.mock.calls[0][1].body as string);
    expect(request).toMatchObject({ sketch: { units: 'mm' }, distance: 0.006, distance_unit: 'm' });
    expect(result?.volume_m3).toBe(0.000036);
  });

  it('preserves an explicitly millimetre-valued request on the network path', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ ok: true, volume_m3: 0.000036 }));
    vi.stubGlobal('fetch', fetchMock);
    const api = await loadForgeApi(true);
    await api.extrudeSketch(rectangle, 6, 'mm');
    const request = JSON.parse(fetchMock.mock.calls[0][1].body as string);
    expect(request).toMatchObject({ distance: 6, distance_unit: 'mm' });
  });

  it('uses same-origin network sketch APIs on the packaged workshop route', async () => {
    window.history.replaceState({}, '', '/workshop3d/');
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ ok: true, volume_m3: 0.000036 }));
    vi.stubGlobal('fetch', fetchMock);
    const api = await loadForgeApi(false);
    await api.extrudeSketch(rectangle, 0.006);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0][0]).toBe('/api/sketch/extrude');
  });

  it('does not fall back to local extrusion when the network API rejects a request', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ detail: 'invalid network extrusion' }, 422));
    vi.stubGlobal('fetch', fetchMock);
    const api = await loadForgeApi(true);
    await expect(api.extrudeSketch(rectangle, 0.006)).rejects.toThrow(/invalid network extrusion/);
  });

  it('does not fall back to the offline sketch solver when the network API is unavailable', async () => {
    const fetchMock = vi.fn().mockRejectedValue(new TypeError('CAD service offline'));
    vi.stubGlobal('fetch', fetchMock);
    const api = await loadForgeApi(true);
    await expect(api.solveSketch(rectangle)).rejects.toThrow(/CAD service offline|network/i);
  });
});
