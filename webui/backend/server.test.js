const axios = require('axios');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const request = require('supertest');
const {
  app,
  advanceJobQueue,
  resetState,
  stopJobWorker,
} = require('./server');

function getRouteHandler(method, path) {
  const normalizedMethod = method.toLowerCase();
  const layer = app._router.stack.find(
    (entry) =>
      entry.route
      && entry.route.path === path
      && entry.route.methods[normalizedMethod],
  );

  if (!layer) {
    throw new Error(`Route ${method.toUpperCase()} ${path} not found`);
  }

  return layer.route.stack[layer.route.stack.length - 1].handle;
}

function createResponse() {
  return {
    statusCode: 200,
    body: null,
    headers: {},
    status(code) {
      this.statusCode = code;
      return this;
    },
    set(name, value) {
      this.headers[name.toLowerCase()] = value;
      return this;
    },
    send(payload) {
      this.body = payload;
      return this;
    },
    json(payload) {
      this.body = payload;
      return this;
    },
  };
}

async function invokeRoute(method, path, request = {}) {
  const handler = getRouteHandler(method, path);
  const response = createResponse();

  await handler(
    {
      body: request.body || {},
      params: request.params || {},
      query: request.query || {},
      originalUrl: request.originalUrl || path,
      method: method.toUpperCase(),
      headers: request.headers || { 'content-type': 'application/json' },
    },
    response,
  );

  return response;
}

describe('SZM Forge backend integration routes', () => {
  beforeEach(() => {
    resetState();
  });

  afterAll(() => {
    stopJobWorker();
  });

  test('creates a custom material and exposes it in the catalog', async () => {
    const createResponse = await invokeRoute('post', '/api/materials', {
      body: {
        name: 'Carbon Fiber Composite',
        family: 'Composite',
        density: 1600,
        youngs_modulus: 135,
        poissons_ratio: 0.28,
        yield_strength: 620,
        ultimate_strength: 780,
        thermal_conductivity: 12,
        thermal_expansion: 0.000002,
        tags: ['Lightweight', 'High stiffness'],
      },
    });

    expect(createResponse.statusCode).toBe(201);
    expect(createResponse.body.material).toMatchObject({
      name: 'Carbon Fiber Composite',
      family: 'Composite',
      density: 1600,
    });

    const listResponse = await invokeRoute('get', '/api/materials', {
      query: { filter: 'carbon' },
    });

    expect(listResponse.statusCode).toBe(200);
    expect(
      listResponse.body.some((material) => material.name === 'Carbon Fiber Composite'),
    ).toBe(true);
  });

  test('retains chemistry input without promoting an unvalidated material assessment', async () => {
    const synthesizeResponse = await invokeRoute('post', '/api/materials/synthesize', {
      body: {
        name: 'Synth Alpha Alloy',
        family: 'alloy',
        targetApplication: 'lightweight bracket',
        manufacturingProcess: 'CNC machining',
        addToCatalog: true,
        constituents: [
          { symbol: 'Al', fraction: 0.86 },
          { symbol: 'Mg', fraction: 0.08 },
          { symbol: 'Si', fraction: 0.06 },
        ],
      },
    });

    expect(synthesizeResponse.statusCode).toBe(200);
    expect(synthesizeResponse.body).toMatchObject({
      status: 'unavailable',
      viable: null,
      promoted: false,
      material: null,
      scores: { manufacturing: null, performance: null, confidence: null },
    });
    expect(synthesizeResponse.body.confidence_status).toMatch(/unavailable/);
    expect(synthesizeResponse.body.input.constituents).toHaveLength(3);
    expect(synthesizeResponse.body.recommendations).toEqual([]);

    const listResponse = await invokeRoute('get', '/api/materials', {
      query: { filter: 'synth alpha' },
    });

    expect(listResponse.statusCode).toBe(200);
    expect(listResponse.body.some((material) => material.name === 'Synth Alpha Alloy')).toBe(false);
  });

  test('uses the same composition normalization without dropping submitted symbols', async () => {
    const response = await invokeRoute('post', '/api/materials/synthesize', {
      body: {
        constituents: [
          { symbol: 'al', percent: 85 },
          { element: 'Mg', fraction: 14 },
          { name: 'CustomPhase', fraction: 1 },
        ],
      },
    });

    expect(response.statusCode).toBe(200);
    expect(response.body.input.constituents).toEqual([
      { symbol: 'Al', fraction: 0.85, percent: 85 },
      { symbol: 'Mg', fraction: 0.14, percent: 14 },
      { symbol: 'Customphase', fraction: 0.01, percent: 1 },
    ]);
    expect(response.body.material).toBeNull();
    expect(response.body.promoted).toBe(false);
  });

  test('empty and zero-total synthesis requests do not invent a default composition', async () => {
    const empty = await invokeRoute('post', '/api/materials/synthesize', { body: {} });
    expect(empty.statusCode).toBe(200);
    expect(empty.body).toMatchObject({
      status: 'unavailable',
      material: null,
      viable: null,
      confidence: null,
      promoted: false,
      input: { name: '', family: '', constituents: [] },
      targetApplication: '',
      manufacturingProcess: '',
    });

    const zeroTotal = await invokeRoute('post', '/api/materials/synthesize', {
      body: {
        constituents: [
          { symbol: 'Al', fraction: 0 },
          { symbol: 'Mg', percent: -2 },
        ],
      },
    });
    expect(zeroTotal.statusCode).toBe(200);
    expect(zeroTotal.body.input.constituents).toEqual([]);
    expect(zeroTotal.body.material).toBeNull();
    expect(zeroTotal.body.promoted).toBe(false);
  });

  test('creates a workshop component, adds it to the assembly, and removes it again', async () => {
    const createComponent = await invokeRoute('post', '/api/components', {
      body: {
        name: 'Test Gusset',
        shape: 'box',
        materialId: 'MAT-STEEL-STRUCT',
        category: 'Fixture',
        description: 'Created during integration testing.',
        size: [1.4, 0.6, 0.8],
      },
    });

    expect(createComponent.statusCode).toBe(201);
    const componentId = createComponent.body.component.id;

    const addInstance = await invokeRoute('post', '/api/assemblies/:assemblyId/instances', {
      params: { assemblyId: 'assy_actuated_bracket' },
      body: {
        partId: componentId,
        name: 'Test Gusset Instance',
      },
    });

    expect(addInstance.statusCode).toBe(201);
    expect(addInstance.body.assembly.instanceCount).toBeGreaterThan(6);

    const instanceId = addInstance.body.instance.id;

    const removeInstance = await invokeRoute(
      'delete',
      '/api/assemblies/:assemblyId/instances/:instanceId',
      {
        params: {
          assemblyId: 'assy_actuated_bracket',
          instanceId,
        },
      },
    );

    expect(removeInstance.statusCode).toBe(200);
    expect(removeInstance.body.status).toBe('removed');
    expect(
      removeInstance.body.assembly.instances.some((instance) => instance.id === instanceId),
    ).toBe(false);
  });

  test('submits a job against a selected assembly component and refuses canned solver output', async () => {
    const jobResponse = await invokeRoute('post', '/api/jobs', {
      body: {
        templateId: 'structural_static',
        componentId: 4821,
      },
    });

    expect(jobResponse.statusCode).toBe(201);
    const jobId = jobResponse.body.jobId;

    for (let index = 0; index < 20; index += 1) {
      advanceJobQueue();
    }

    const getJob = await invokeRoute('get', '/api/jobs/:jobId', {
      params: { jobId },
    });

    expect(getJob.statusCode).toBe(200);
    expect(getJob.body.status).toBe('failed');
    expect(getJob.body.componentName).toBe('Frame Base');
    expect(getJob.body.result).toMatchObject({
      success: false,
      status: 'unavailable',
      target: 'Frame Base',
      confidence: null,
    });
    expect(getJob.body.result).not.toHaveProperty('maxStressMPa');
    expect(getJob.body.result).not.toHaveProperty('utilization');
    expect(getJob.body.result).not.toHaveProperty('maxDisplacementMm');
  });

  test('returns enriched scene metadata for advanced viewer controls', async () => {
    const response = await invokeRoute('get', '/api/scene');

    expect(response.statusCode).toBe(200);
    expect(response.body).toMatchObject({
      title: 'Actuated Bracket Study',
      metrics: {
        partCount: 6,
        materialCount: 4,
        categoryCount: 4,
        analysisModeCount: 8,
      },
      spatial: {
        center: expect.any(Array),
        size: expect.any(Array),
        radius: expect.any(Number),
      },
    });

    expect(response.body.parts).toHaveLength(6);
    expect(response.body.parts[0]).toMatchObject({
      name: 'Frame Base',
      materialId: 'MAT-STEEL-STRUCT',
      materialName: 'Structural Steel',
      source: 'Workshop primitive',
      mass: 24.8,
      analysisModes: expect.arrayContaining(['Structural']),
      bounds: {
        min: expect.any(Array),
        max: expect.any(Array),
        size: expect.any(Array),
        center: expect.any(Array),
      },
      explodeDirection: expect.any(Array),
    });
  });

  test('generates CNC milling toolpath G-code and preview metadata', async () => {
    const response = await invokeRoute('post', '/api/manufacturing/toolpath', {
      body: {
        componentName: 'Pocket Test Block',
        operation: 'pocket',
        bounds: { length: 0.12, width: 0.08, depth: 0.006 },
        toolDiameterMm: 8,
        stepdownMm: 2,
        stepoverMm: 4,
      },
    });

    expect(response.statusCode).toBe(200);
    expect(response.body).toMatchObject({
      status: 'success',
      component: 'Pocket Test Block',
      operation: 'pocket',
      metrics: {
        passes: 3,
        toolDiameterMm: 8,
      },
    });
    expect(response.body.gcode).toContain('G21');
    expect(response.body.gcode).toContain('M30');
    expect(response.body.previewPoints.length).toBeGreaterThan(0);
    expect(response.body.metrics.cutLengthMm).toBeGreaterThan(0);
  });

  test('reports legacy AI predictions as unavailable in the capability overview', async () => {
    const response = await invokeRoute('get', '/api/ai/overview');

    expect(response.statusCode).toBe(200);
    const capabilities = Object.fromEntries(
      response.body.capabilities.map(({ title, status }) => [title, status]),
    );
    expect(capabilities).toMatchObject({
      'Material estimation': 'unavailable',
      'Causal reasoning': 'unavailable',
      'Failure prediction': 'unavailable',
      'Design optimization': 'unavailable',
    });
  });

  test('does not expose canned AI recommendations in the analysis overview', async () => {
    const response = await invokeRoute('get', '/api/analysis/overview');

    expect(response.statusCode).toBe(200);
    expect(response.body.recommendations).toEqual([]);
    expect(response.body.recommendation_status).toMatch(/unavailable/);
    expect(JSON.stringify(response.body)).not.toContain('rec_thermal_followup');
  });

  test('does not turn AI job templates into canned predictions or confidence', async () => {
    for (const templateId of ['failure_prediction', 'design_optimization', 'material_estimation']) {
      const created = await invokeRoute('post', '/api/jobs', { body: { templateId } });
      expect(created.statusCode).toBe(201);
      for (let index = 0; index < 20; index += 1) advanceJobQueue();

      const response = await invokeRoute('get', '/api/jobs/:jobId', {
        params: { jobId: created.body.jobId },
      });
      expect(response.body.status).toBe('failed');
      expect(response.body.result).toMatchObject({
        success: false,
        status: 'unavailable',
        confidence: null,
      });
      expect(response.body.result).not.toHaveProperty('probability');
      expect(response.body.result).not.toHaveProperty('riskDrivers');
      expect(response.body.result).not.toHaveProperty('recommendation');
      expect(response.body.result).not.toHaveProperty('recommendedChanges');
      expect(response.body.result).not.toHaveProperty('predictedYoungsModulusGPa');
      expect(response.body.result).not.toHaveProperty('predictedYieldStrengthMPa');
    }
  });
});

describe('Plan 06 ECS inspector routes', () => {
  beforeEach(() => {
    resetState();
  });

  afterAll(() => {
    stopJobWorker();
  });

  test('retains catalog metadata without inventing physics or scheduler state', async () => {
    const stats = await invokeRoute('get', '/api/ecs/stats');
    expect(stats.statusCode).toBe(200);
    expect(stats.body).toMatchObject({
      ok: true,
      backend: 'web-catalog',
      analysisStatus: 'unavailable',
      componentBytes: null,
      entityCount: null,
      rootEntityCount: null,
      componentTypes: null,
      componentInstances: null,
      nextEntityId: null,
      frame: null,
      systems: [],
      systemStatus: 'unavailable',
    });
    expect(stats.body.components).toEqual([]);
    expect(stats.body.catalog).toMatchObject({
      assemblyCount: expect.any(Number),
      instanceCount: expect.any(Number),
      componentCount: expect.any(Number),
      materialCount: expect.any(Number),
    });
    expect(stats.body.catalog.instanceCount).toBeGreaterThan(0);

    const entities = await invokeRoute('get', '/api/ecs/entities', {
      query: { limit: '500' },
    });
    expect(entities.statusCode).toBe(200);
    expect(entities.body).toMatchObject({ analysisStatus: 'unavailable' });
    expect(entities.body.returned).toBe(entities.body.total);
    expect(entities.body.total).toBeGreaterThan(0);
    expect(entities.body.entities[0].usdPath).toMatch(/^\/Root\//);
    expect(entities.body.entities[0]).toMatchObject({
      hasPhysics: false,
      physicsStatus: 'unavailable',
      stress: null,
      temperature: null,
      stressRatio: null,
      tempRatio: null,
      dangerous: null,
    });
    const catalogPart = entities.body.entities.find((entity) => entity.catalogRecordType === 'instance');
    expect(catalogPart).toMatchObject({
      catalogComponentId: expect.any(String),
      catalogMaterialId: expect.any(String),
      catalogMassKg: expect.any(Number),
      catalogYieldStrengthMPa: expect.any(Number),
    });

    const systems = await invokeRoute('get', '/api/ecs/systems');
    expect(systems.statusCode).toBe(503);
    expect(systems.body).toMatchObject({ ok: false, status: 'unavailable', systems: [] });

    const disable = await invokeRoute('post', '/api/ecs/systems/:name/enabled', {
      body: { enabled: false },
      params: { name: 'StructuralThermal' },
    });
    expect(disable.statusCode).toBe(503);
    expect(disable.body).toMatchObject({ ok: false, status: 'unavailable' });
  });
});

describe('causal reasoning proxy', () => {
  const originalAdapter = axios.defaults.adapter;

  beforeEach(() => {
    resetState();
  });

  afterEach(() => {
    axios.defaults.adapter = originalAdapter;
  });

  afterAll(() => {
    stopJobWorker();
  });

  test('fails closed when the AI service is unavailable', async () => {
    axios.defaults.adapter = jest.fn().mockRejectedValue(new Error('AI service offline'));

    const response = await invokeRoute('post', '/api/ai/reason', {
      body: { problem: 'Review the current design', reasoning_mode: 'forward_chain' },
    });

    expect(response.statusCode).toBe(503);
    expect(response.body).toEqual({ detail: 'AI service offline' });
    expect(response.body).not.toHaveProperty('result');
    expect(response.body).not.toHaveProperty('verdict');
    expect(response.body).not.toHaveProperty('derived_facts');
  });

  test('does not forward a legacy placeholder as a validated answer', async () => {
    axios.defaults.adapter = jest.fn().mockResolvedValue({
      status: 200,
      statusText: 'OK',
      headers: {},
      config: {},
      request: {},
      data: {
        mode: 'forward_chain',
        verdict: 'FEASIBLE WITH FOLLOW-UPS',
        derived_facts: ['invented engineering fact'],
      },
    });

    const response = await invokeRoute('post', '/api/ai/reason', {
      body: { problem: 'Review the current design' },
    });

    expect(response.statusCode).toBe(503);
    expect(response.body).toEqual({
      detail: 'Causal reasoning is unavailable: no validated project facts or calibrated reasoning provider are configured.',
    });
    expect(response.body).not.toHaveProperty('result');
    expect(response.body).not.toHaveProperty('derived_facts');
    expect(response.body).not.toHaveProperty('verdict');
  });

  test('preserves a structured FastAPI 503 detail through the proxy', async () => {
    axios.defaults.adapter = jest.fn().mockResolvedValue({
      status: 503,
      statusText: 'Service Unavailable',
      headers: {},
      config: {},
      request: {},
      data: { detail: 'Causal reasoning is unavailable: upstream validation failed' },
    });

    const response = await invokeRoute('post', '/api/ai/reason', {
      body: { problem: 'Review the current design' },
    });

    expect(response.statusCode).toBe(503);
    expect(response.body).toEqual({
      detail: 'Causal reasoning is unavailable: upstream validation failed',
    });
  });

  test('removes the design-solution fallback and returns a structured 503', async () => {
    axios.defaults.adapter = jest.fn().mockRejectedValue(new Error('AI service offline'));

    const response = await invokeRoute('post', '/api/ai/solve-design-problem', {
      body: { problem_description: 'Design a bracket' },
    });

    expect(response.statusCode).toBe(503);
    expect(response.body).toEqual({ detail: 'AI service offline' });
    expect(response.body).not.toHaveProperty('result');
    expect(response.body).not.toHaveProperty('proposal');
  });

  test('direct reasoning proxy uses the same structured 503 on connection failure', async () => {
    axios.defaults.adapter = jest.fn().mockRejectedValue(new Error('connection refused'));

    const response = await invokeRoute('post', '/api/reason', {
      body: { problem: 'Review the current design' },
    });

    expect(response.statusCode).toBe(503);
    expect(response.body).toEqual({ detail: 'AI service unreachable: connection refused' });
  });

  test('direct reasoning proxy preserves an upstream structured error', async () => {
    axios.defaults.adapter = jest.fn().mockResolvedValue({
      status: 503,
      headers: { 'content-type': 'application/json' },
      config: {},
      request: {},
      data: { detail: 'upstream reasoning unavailable' },
    });

    const response = await invokeRoute('post', '/api/reason', {
      body: { problem: 'Review the current design' },
    });

    expect(response.statusCode).toBe(503);
    expect(response.body).toEqual({ detail: 'upstream reasoning unavailable' });
  });

  test('generic AI proxy converts an unavailable 200 DTO to a structured 503', async () => {
    axios.defaults.adapter = jest.fn().mockResolvedValue({
      status: 200,
      headers: { 'content-type': 'application/json' },
      config: {},
      request: {},
      data: { status: 'unavailable', error: 'graph is not connected', confidence: null },
    });
    const handler = getRouteHandler('post', '/api/graphrag/*');
    const response = createResponse();

    await handler({
      originalUrl: '/api/graphrag/query',
      method: 'POST',
      body: { query: 'stress joint' },
      headers: { 'content-type': 'application/json' },
    }, response);

    expect(response.statusCode).toBe(503);
    expect(response.body).toEqual({ detail: 'graph is not connected' });
  });

  test('direct reasoning proxy rejects a legacy 200 payload', async () => {
    axios.defaults.adapter = jest.fn().mockResolvedValue({
      status: 200,
      headers: { 'content-type': 'application/json' },
      config: {},
      request: {},
      data: { verdict: 'FEASIBLE WITH FOLLOW-UPS', derived_facts: ['invented'] },
    });

    const response = await invokeRoute('post', '/api/reason', {
      body: { problem: 'Review the current design' },
    });

    expect(response.statusCode).toBe(503);
    expect(response.body).toEqual({
      detail: 'Causal reasoning is unavailable: no validated project facts or calibrated reasoning provider are configured.',
    });
  });
});

describe('network-enabled sketch routes', () => {
  const originalAdapter = axios.defaults.adapter;
  afterEach(() => {
    axios.defaults.adapter = originalAdapter;
  });

  async function invokeProxy(path, body) {
    const handler = getRouteHandler('post', path.startsWith('/api/sketch/') ? '/api/sketch/*' : '/api/cad/*');
    const response = createResponse();
    await handler({
      originalUrl: path,
      method: 'POST',
      body,
      headers: { 'content-type': 'application/json' },
    }, response);
    return response;
  }

  test('forwards the real sketch DTO and explicit metre units to the CAD service', async () => {
    const upstreamBody = { ok: true, volume_m3: 0.000036 };
    const adapter = jest.fn().mockImplementation(async (config) => ({
      status: 200,
      data: Buffer.from(JSON.stringify(upstreamBody)),
      headers: { 'content-type': 'application/json' },
      config,
      request: {},
    }));
    axios.defaults.adapter = adapter;
    const body = {
      sketch: { units: 'mm', entities: [{ type: 'line', p1: [0, 0], p2: [100, 0] }] },
      distance: 0.006,
      distance_unit: 'm',
    };

    const response = await invokeProxy('/api/sketch/extrude', body);

    expect(response.statusCode).toBe(200);
    expect(JSON.parse(response.body.toString())).toEqual(upstreamBody);
    expect(adapter).toHaveBeenCalledTimes(1);
    expect(adapter.mock.calls[0][0].url).toBe('http://127.0.0.1:8010/api/sketch/extrude');
    expect(JSON.parse(adapter.mock.calls[0][0].data)).toEqual(body);
  });

  test('preserves CAD validation status and body without local fallback', async () => {
    const upstreamBody = { detail: { code: 'invalid_distance_unit', message: "distance_unit must be 'm' or 'mm'" } };
    const adapter = jest.fn().mockImplementation(async (config) => ({
      status: 422,
      data: Buffer.from(JSON.stringify(upstreamBody)),
      headers: { 'content-type': 'application/json' },
      config,
      request: {},
    }));
    axios.defaults.adapter = adapter;

    const response = await invokeProxy('/api/sketch/extrude', { distance: 6, distance_unit: 'inch' });

    expect(response.statusCode).toBe(422);
    expect(JSON.parse(response.body.toString())).toEqual(upstreamBody);
  });

  test('keeps the existing /api/cad/sketch route mapping', async () => {
    const adapter = jest.fn().mockImplementation(async (config) => ({
      status: 200,
      data: Buffer.from(JSON.stringify({ ok: true, volume_m3: 0.000036 })),
      headers: { 'content-type': 'application/json' },
      config,
      request: {},
    }));
    axios.defaults.adapter = adapter;
    const response = await invokeProxy('/api/cad/sketch/extrude', { distance: 0.006 });
    expect(response.statusCode).toBe(200);
    expect(adapter.mock.calls[0][0].url).toBe('http://127.0.0.1:8010/cad/sketch/extrude');
  });

  test('forwards the asset transfer preview through the AI service proxy', async () => {
    const upstreamBody = { contractVersion: 1, items: [], placeholders: [], bundleable: false };
    const adapter = jest.fn().mockImplementation(async (config) => ({
      status: 200,
      data: upstreamBody,
      headers: { 'content-type': 'application/json' },
      config,
      request: {},
    }));
    axios.defaults.adapter = adapter;
    const handler = getRouteHandler('post', '/api/assets/*');
    const response = createResponse();
    const body = { project: { assetRefs: { contractVersion: 1, assets: [], solves: [] } } };

    await handler({
      originalUrl: '/api/assets/transfer-preview',
      method: 'POST',
      body,
      headers: { 'content-type': 'application/json' },
    }, response);

    expect(response.statusCode).toBe(200);
    expect(response.body).toEqual(upstreamBody);
    expect(adapter).toHaveBeenCalledTimes(1);
    expect(adapter.mock.calls[0][0].url).toBe('http://127.0.0.1:8001/api/assets/transfer-preview');
    expect(JSON.parse(adapter.mock.calls[0][0].data)).toEqual(body);
  });

  test('serves the dashboard and workshop from separate build trees', async () => {
    const dashboard = await request(app).get('/');
    const workshop = await request(app).get('/workshop3d/');
    const hash = (text) => crypto.createHash('sha256').update(text).digest('hex');
    const dashboardFile = path.resolve(__dirname, '..', 'dist', 'index.html');
    const workshopFile = path.resolve(__dirname, '..', '..', 'new ui', 'dist', 'index.html');

    expect(dashboard.status).toBe(200);
    expect(workshop.status).toBe(200);
    expect(hash(dashboard.text)).toBe(hash(fs.readFileSync(dashboardFile, 'utf8')));
    expect(hash(workshop.text)).toBe(hash(fs.readFileSync(workshopFile, 'utf8')));
    expect(hash(dashboard.text)).not.toBe(hash(workshop.text));
  });
});

describe('local browser origin policy', () => {
  test.each(['https://unlisted.example', 'http://localhost:5173.invalid', 'null'])('rejects %s before forwarding', async origin => {
    const adapter = axios.defaults.adapter;
    const forward = jest.fn().mockRejectedValue(new Error('unexpected upstream request'));
    axios.defaults.adapter = forward;
    try {
      for (const method of ['get', 'post', 'options']) {
        const res = await request(app)[method]('/api/assets/receipts').set('Origin', origin);
        expect(res.headers['access-control-allow-origin']).toBeUndefined();
        expect(res.status).toBe(403);
      }
      expect(forward).not.toHaveBeenCalled();
    } finally {
      axios.defaults.adapter = adapter;
    }
  });

  test.each(['http://localhost:5173', 'http://127.0.0.1:8000'])('allows UI preflight for %s', async origin => {
    const res = await request(app).options('/api/assets/transfer-preview')
      .set('Origin', origin).set('Access-Control-Request-Method', 'POST');
    expect(res.status).toBe(204);
    expect(res.headers['access-control-allow-origin']).toBe(origin);
  });

  test.each([
    ['', 'http://127.0.0.1:18331', 204],
    ['https://forge.example, https://host.example', 'https://host.example', 204],
    ['https://forge.example', 'http://localhost:3000', 403],
    ['*, https://forge.example', 'https://unlisted.example', 403],
    ['*', 'https://unlisted.example', 204],
  ])('configured origins %s with %s', async (config, origin, status) => {
    const old = process.env;
    try {
      process.env = { ...old, PORT: '18331', SZM_AI_CORS_ORIGINS: config, PERSIST_STATE: '0' };
      let configured;
      jest.isolateModules(() => { configured = require('./server').app; });
      const res = await request(configured).options('/api/assets/transfer-preview')
        .set('Origin', origin).set('Access-Control-Request-Method', 'POST');
      expect(res.status).toBe(status);
      expect(res.headers['access-control-allow-origin']).toBe(status === 204 ? origin : undefined);
    } finally {
      process.env = old;
    }
  });
});
