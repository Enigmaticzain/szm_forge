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

  test('synthesizes and promotes a chemistry-derived material candidate', async () => {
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

    expect(synthesizeResponse.statusCode).toBe(201);
    expect(synthesizeResponse.body).toMatchObject({
      status: 'success',
      viable: true,
      promoted: true,
      material: {
        name: 'Synth Alpha Alloy',
        family: 'Synthesized Alloy',
      },
    });
    expect(synthesizeResponse.body.material.density).toBeGreaterThan(0);
    expect(synthesizeResponse.body.scores.confidence).toBeGreaterThan(0.6);

    const listResponse = await invokeRoute('get', '/api/materials', {
      query: { filter: 'synth alpha' },
    });

    expect(listResponse.statusCode).toBe(200);
    expect(listResponse.body.some((material) => material.name === 'Synth Alpha Alloy')).toBe(true);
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

  test('submits a job against a selected assembly component and advances it to completion', async () => {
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
    expect(getJob.body.status).toBe('completed');
    expect(getJob.body.componentName).toBe('Frame Base');
    expect(getJob.body.result).toMatchObject({
      success: true,
      target: 'Frame Base',
    });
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
      'Failure prediction': 'unavailable',
      'Design optimization': 'unavailable',
    });
  });
});

describe('Plan 06 ECS inspector routes', () => {
  beforeEach(() => {
    resetState();
  });

  afterAll(() => {
    stopJobWorker();
  });

  test('serves registry stats, entities and toggles systems', async () => {
    const stats = await invokeRoute('get', '/api/ecs/stats');
    expect(stats.statusCode).toBe(200);
    expect(stats.body).toMatchObject({ ok: true, backend: 'web-estimate' });
    expect(stats.body.entityCount).toBeGreaterThan(0);
    expect(stats.body.components.length).toBeGreaterThan(0);
    expect(stats.body.systems.map((system) => system.name)).toEqual([
      'TransformHierarchy',
      'StructuralThermal',
    ]);

    const entities = await invokeRoute('get', '/api/ecs/entities', {
      query: { limit: '1' },
    });
    expect(entities.statusCode).toBe(200);
    expect(entities.body.returned).toBe(1);
    expect(entities.body.total).toBeGreaterThan(0);
    expect(entities.body.entities[0].usdPath).toMatch(/^\/Root\//);

    const disable = await invokeRoute('post', '/api/ecs/systems/:name/enabled', {
      body: { enabled: false },
      params: { name: 'StructuralThermal' },
    });
    expect(disable.statusCode).toBe(200);
    expect(disable.body).toMatchObject({ ok: true, enabled: false });

    const systems = await invokeRoute('get', '/api/ecs/systems');
    expect(
      systems.body.systems.find((system) => system.name === 'StructuralThermal').enabled,
    ).toBe(false);

    const enable = await invokeRoute('post', '/api/ecs/systems/:name/enabled', {
      body: { enabled: true },
      params: { name: 'StructuralThermal' },
    });
    expect(enable.body.enabled).toBe(true);

    const missing = await invokeRoute('post', '/api/ecs/systems/:name/enabled', {
      body: { enabled: true },
      params: { name: 'DoesNotExist' },
    });
    expect(missing.statusCode).toBe(404);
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
