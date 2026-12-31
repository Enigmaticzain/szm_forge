// @vitest-environment node
import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  bootstrapTableWorkshop,
  createTable,
  fetchProject,
  runAIImprove,
  runLimitSweep,
  setLoad,
} from './tableWorkshop';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('native table workshop HTTP boundary', () => {
  it('surfaces an HTTP error detail instead of returning null', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({
      detail: 'AI improvement is unavailable: no validated reasoning provider is configured.',
    }, 503)));

    await expect(fetchProject()).rejects.toThrow(/HTTP 503.*no validated reasoning provider/);
  });

  it('rejects an unavailable HTTP-200 DTO rather than treating it as success', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({
      ok: false,
      status: 'unavailable',
      error: 'AI improvement is unavailable',
      insights: [],
      parts: [],
      confidence: 0.91,
    })));

    await expect(runAIImprove()).rejects.toThrow(/AI improvement is unavailable/);
  });

  it('rejects malformed calculation parts instead of accepting a partial DTO', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({
      ok: true,
      parts: [{ name: 'Leg-FL' }],
    })));

    await expect(createTable('MAT-STEEL-STRUCT', 200)).rejects.toThrow(/stress_MPa.*finite number/);
  });

  it('rejects an HTTP-200 limit-sweep failure and a certified safe-load claim', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({
      ok: false,
      error: 'Create a furniture project first.',
      results: [],
    })));
    await expect(runLimitSweep()).rejects.toThrow(/Create a furniture project first/);

    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({
      ok: true,
      maxSafeLoadKg: 500,
      results: [],
    })));
    await expect(runLimitSweep()).rejects.toThrow(/unsupported certified maxSafeLoadKg/);
  });

  it('requires explicit material and positive finite loads without sending a demo request', async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal('fetch', fetchMock);

    await expect(Reflect.apply(bootstrapTableWorkshop, undefined, [])).rejects.toThrow(/material ID/i);
    await expect(createTable('', 200)).rejects.toThrow(/material ID/i);
    await expect(createTable('MAT-STEEL-STRUCT', 0)).rejects.toThrow(/positive finite/);
    await expect(createTable('MAT-STEEL-STRUCT', Number.NaN)).rejects.toThrow(/finite number/);
    await expect(setLoad(-1)).rejects.toThrow(/positive finite/);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('accepts a valid bootstrap while preserving nullable native measurements', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({
      ok: true,
      project: {
        projectName: 'Four-Leg Table Study',
        hasTable: true,
        materialId: 'MAT-STEEL-STRUCT',
        material: 'Structural Steel',
        loadKg: 200,
        aiImproved: false,
      },
      table: {
        ok: true,
        material: 'Structural Steel',
        loadKg: 200,
        parts: [{
          name: 'Leg-FL',
          stress_MPa: null,
          yield_MPa: 250,
          stressRatio: null,
          status: 'UNAVAILABLE',
          force_N: null,
        }],
      },
      limits: { ok: true, results: [] },
    })));

    const result = await bootstrapTableWorkshop('MAT-STEEL-STRUCT', 200, 'Four-Leg Table Study');
    expect(result.ok).toBe(true);
    expect(result.table.parts[0]).toMatchObject({
      stress_MPa: null,
      stressRatio: null,
      force_N: null,
      status: 'UNAVAILABLE',
    });
    expect(result.ai).toBeUndefined();
  });
});
