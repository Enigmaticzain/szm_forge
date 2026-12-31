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

describe('reasoning service errors', () => {
  it('surfaces the explicit HTTP 503 detail instead of a placeholder result', async () => {
    vi.stubEnv('VITE_ENABLE_BACKEND', 'true');
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({
      detail: 'Causal reasoning is unavailable: no validated project facts or calibrated reasoning provider are configured.',
    }), { status: 503, headers: { 'Content-Type': 'application/json' } }));
    vi.stubGlobal('fetch', fetchMock);
    vi.resetModules();

    const { queryReasoning } = await import('./forgeApi');
    await expect(queryReasoning('Review the current design')).rejects.toThrow(
      /API Error \(503\): Causal reasoning is unavailable: no validated project facts/,
    );
    expect(fetchMock).toHaveBeenCalledWith('/api/reason', expect.objectContaining({
      method: 'POST',
      body: JSON.stringify({ problem: 'Review the current design', reasoning_mode: 'forward_chain' }),
    }));
  });

  it('reads the legacy Node nested result.error envelope', async () => {
    vi.stubEnv('VITE_ENABLE_BACKEND', 'true');
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({
      live: false,
      result: {
        status: 'unavailable',
        error: 'Nested reasoning service unavailable',
        confidence: null,
      },
    }), { status: 503, headers: { 'Content-Type': 'application/json' } })));
    vi.resetModules();

    const { queryReasoning } = await import('./forgeApi');
    await expect(queryReasoning('Review the current design')).rejects.toThrow(
      /API Error \(503\): Nested reasoning service unavailable/,
    );
  });

  it('unwraps only the canonical live success envelope', async () => {
    vi.stubEnv('VITE_ENABLE_BACKEND', 'true');
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({
      live: true,
      result: { answer: 'Validated project answer', confidence: null },
    }), { status: 200, headers: { 'Content-Type': 'application/json' } })));
    vi.resetModules();

    const { queryReasoning } = await import('./forgeApi');
    await expect(queryReasoning('Review the current design')).resolves.toMatchObject({
      answer: 'Validated project answer',
      confidence: null,
    });
  });

  it('does not treat a live:false result as a successful answer', async () => {
    vi.stubEnv('VITE_ENABLE_BACKEND', 'true');
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({
      live: false,
      result: { answer: 'canned answer', verdict: 'FEASIBLE' },
    }), { status: 200, headers: { 'Content-Type': 'application/json' } })));
    vi.resetModules();

    const { queryReasoning } = await import('./forgeApi');
    await expect(queryReasoning('Review the current design')).rejects.toThrow(
      /returned no validated answer/,
    );
  });

  it('rejects an empty ML generation success instead of returning a fake empty result', async () => {
    vi.stubEnv('VITE_ENABLE_BACKEND', 'true');
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({
      status: 'success',
      generated: [],
    }), { status: 200, headers: { 'Content-Type': 'application/json' } })));
    vi.resetModules();

    const { mlGenerateMachine } = await import('./forgeApi');
    await expect(mlGenerateMachine('cnc_mill')).rejects.toThrow(
      /returned no validated machines/,
    );
  });

  it.each([
    { method: 'mlIngestData' as const, path: '/api/ml/ingest', key: 'count' },
    { method: 'mlLearnPatterns' as const, path: '/api/ml/learn', key: 'patterns_learned' },
  ])('rejects an unavailable ML training DTO for $method', async ({ method, key }) => {
    vi.stubEnv('VITE_ENABLE_BACKEND', 'true');
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({
      status: 'unavailable',
      error: 'Validated training data is unavailable',
      [key]: 0,
    }), { status: 200, headers: { 'Content-Type': 'application/json' } })));
    vi.resetModules();

    const api = await import('./forgeApi');
    await expect(api[method]()).rejects.toThrow(/Validated training data is unavailable/);
  });

  it('rejects a generated machine missing required code fields', async () => {
    vi.stubEnv('VITE_ENABLE_BACKEND', 'true');
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({
      status: 'success',
      generated: [{ id: 'generated-1', name: 'Incomplete machine' }],
    }), { status: 200, headers: { 'Content-Type': 'application/json' } })));
    vi.resetModules();

    const { mlGenerateMachine } = await import('./forgeApi');
    await expect(mlGenerateMachine('cnc_mill')).rejects.toThrow(/malformed machine DTO/);
  });

  it('rejects a placeholder DTO even when the upstream status is 200', async () => {
    vi.stubEnv('VITE_ENABLE_BACKEND', 'true');
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({
      status: 'available',
      verdict: 'FEASIBLE WITH FOLLOW-UPS',
      derived_facts: ['invented engineering fact'],
      confidence: 0.88,
    }), { status: 200, headers: { 'Content-Type': 'application/json' } })));
    vi.resetModules();

    const { queryReasoning } = await import('./forgeApi');
    await expect(queryReasoning('Review the current design')).rejects.toThrow(
      /The reasoning service returned no validated answer/,
    );
  });
});
