'use strict';

/**
 * Plan 06 — ECS inspector API for the Node backend.
 *
 * The C++ engine exposes the authoritative EnTT registry on port 8000
 * (`/api/ecs/*`, see src/WebAPI/EcsApi.cpp). When the web dashboard runs
 * standalone (vite dev server + this Express backend) there is no engine
 * process, so this module derives a deterministic snapshot from the same
 * catalog/assembly data the rest of the backend serves.
 *
 * Every payload is tagged `backend: "web-estimate"` so the UI can label it,
 * and the response shape matches the C++ endpoints exactly — which means the
 * React view works against either backend without branching.
 */

const BYTES_PER_INSTANCE = {
  Id: 8,
  Tag: 64,
  Transform: 72,
  WorldTransform: 80,
  Hierarchy: 32,
  Mesh: 56,
  Material: 48,
  PhysicsState: 56,
  Visibility: 1,
  Selection: 1,
  SimulationLink: 4,
};

const AMBIENT_K = 293.15;
const MAX_TEMP_K = 373.15;
const GRAVITY = 9.81;
const REFERENCE_AREA_M2 = 0.01;

const SYSTEM_DEFINITIONS = [
  { name: 'TransformHierarchy', priority: 0, baseCostMs: 0.000035 },
  { name: 'StructuralThermal', priority: 100, baseCostMs: 0.00042 },
];

function hashString(value) {
  const text = String(value ?? '');
  let hash = 2166136261;
  for (let i = 0; i < text.length; i += 1) {
    hash = Math.imul(hash ^ text.charCodeAt(i), 16777619);
  }
  return hash >>> 0;
}

function safeSegment(value) {
  return String(value || 'Entity').replace(/[^A-Za-z0-9_.-]+/g, '_');
}

function round(value, digits = 3) {
  const factor = 10 ** digits;
  return Math.round(value * factor) / factor;
}

function toNumber(value, fallback = 0) {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : fallback;
}

/**
 * Build the flat entity list: one root per assembly plus one child per
 * assembly instance, joined to its catalog component and material.
 */
function buildEntities({ components = [], instances = [], assemblies = [], materials = [] } = {}) {
  const componentById = new Map(components.map(component => [component.id, component]));
  const materialById = new Map(materials.map(material => [material.id, material]));
  const entities = [];
  let nextId = 1;

  const assemblyHandles = new Map();
  assemblies.forEach((assembly, index) => {
    const handle = index + 1;
    const id = nextId++;
    assemblyHandles.set(assembly.id, handle);
    entities.push({
      handle,
      id,
      name: String(assembly.name || 'Assembly'),
      usdPath: `/Root/${safeSegment(assembly.name)}_${id}`,
      parentHandle: 0,
      childCount: instances.filter(instance => instance.assemblyId === assembly.id).length,
      hasMesh: false,
      hasMaterial: false,
      hasPhysics: false,
      selected: false,
      visible: true,
      stress: 0,
      temperature: AMBIENT_K,
      stressRatio: 0,
      tempRatio: 0,
      dangerous: false,
    });
  });

  instances.forEach((instance, index) => {
    const component = componentById.get(instance.partId) || {};
    const material = materialById.get(component.materialId) || {};
    const id = nextId++;
    const handle = 1000 + index;

    const massKg = toNumber(component.mass, 0);
    const yieldPa = Math.max(toNumber(material.yield_strength, 250) * 1e6, 1e6);
    const stress = (massKg * GRAVITY) / REFERENCE_AREA_M2;
    const stressRatio = Math.min(1, stress / yieldPa);

    const seed = hashString(instance.id || instance.name);
    const temperature = AMBIENT_K + (seed % 900) / 100; // 0 .. 9 K above ambient
    const tempRatio = Math.min(1, (temperature - AMBIENT_K) / (MAX_TEMP_K - AMBIENT_K));

    entities.push({
      handle,
      id,
      name: String(instance.name || component.name || 'Part'),
      usdPath: `/Root/${safeSegment(component.name || instance.name)}_${id}`,
      parentHandle: assemblyHandles.get(instance.assemblyId) || 0,
      childCount: 0,
      hasMesh: Boolean(component.id),
      hasMaterial: Boolean(material.id),
      hasPhysics: Boolean(component.id),
      selected: false,
      visible: true,
      stress: round(stress, 3),
      temperature: round(temperature, 3),
      stressRatio: round(stressRatio, 6),
      tempRatio: round(tempRatio, 6),
      dangerous: stressRatio > 0.8 || tempRatio > 0.8,
    });
  });

  return { entities, nextEntityId: nextId };
}

function buildComponentStats(entities) {
  const total = entities.length;
  const withMesh = entities.filter(entity => entity.hasMesh).length;
  const withMaterial = entities.filter(entity => entity.hasMaterial).length;
  const withPhysics = entities.filter(entity => entity.hasPhysics).length;
  const roots = entities.filter(entity => entity.parentHandle === 0).length;

  const counts = {
    Id: total,
    Tag: total,
    Transform: total,
    WorldTransform: total,
    Hierarchy: roots,
    Mesh: withMesh,
    Material: withMaterial,
    PhysicsState: withPhysics,
    Visibility: total,
    Selection: total,
    SimulationLink: withPhysics,
  };

  return Object.entries(counts).map(([name, count]) => ({
    name,
    count,
    bytesPerInstance: BYTES_PER_INSTANCE[name] || 8,
    totalBytes: count * (BYTES_PER_INSTANCE[name] || 8),
  })).sort((a, b) => a.name.localeCompare(b.name));
}

/**
 * Create an inspector bound to the backend's live catalog getters.
 * The returned object is also an Express route registrar.
 */
function createEcsInspector({ getComponents, getInstances, getAssemblies, getMaterials }) {
  let frame = 0;
  let lastEntityCount = 0;

  const systems = SYSTEM_DEFINITIONS.map(definition => ({
    name: definition.name,
    priority: definition.priority,
    enabled: true,
    lastMs: 0,
    avgMs: 0,
    runs: 0,
    baseCostMs: definition.baseCostMs,
  }));

  function model() {
    const payload = {
      components: typeof getComponents === 'function' ? getComponents() : [],
      instances: typeof getInstances === 'function' ? getInstances() : [],
      assemblies: typeof getAssemblies === 'function' ? getAssemblies() : [],
      materials: typeof getMaterials === 'function' ? getMaterials() : [],
    };
    const { entities, nextEntityId } = buildEntities(payload);
    lastEntityCount = entities.length;
    return { entities, nextEntityId };
  }

  function advanceSystems() {
    frame += 1;
    const entityCount = Math.max(lastEntityCount, 1);
    systems.forEach(system => {
      if (!system.enabled) {
        return;
      }
      const jitter = 0.85 + ((hashString(`${system.name}:${frame}`) % 300) / 1000);
      const duration = entityCount * system.baseCostMs * jitter;
      system.lastMs = round(duration, 4);
      system.avgMs = system.avgMs === 0
        ? system.lastMs
        : round(system.avgMs * 0.9 + system.lastMs * 0.1, 4);
      system.runs += 1;
    });
  }

  function getEntities(limit = 200) {
    const { entities, nextEntityId } = model();
    advanceSystems();
    const capped = Math.max(1, Math.min(Number(limit) || 200, 5000));
    return {
      ok: true,
      backend: 'web-estimate',
      total: entities.length,
      returned: Math.min(capped, entities.length),
      entities: entities.slice(0, capped),
      nextEntityId,
    };
  }

  function getStats() {
    const { entities, nextEntityId } = model();
    advanceSystems();

    const components = buildComponentStats(entities);
    const componentInstances = components.reduce((sum, component) => sum + component.count, 0);
    const componentBytes = components.reduce((sum, component) => sum + component.totalBytes, 0);

    return {
      ok: true,
      backend: 'web-estimate',
      source: 'catalog-derived snapshot (start the C++ engine for the live EnTT registry)',
      entityCount: entities.length,
      rootEntityCount: entities.filter(entity => entity.parentHandle === 0).length,
      componentTypes: components.length,
      componentInstances,
      componentBytes,
      nextEntityId,
      frame,
      components,
      systems: systems.map(({ baseCostMs, ...system }) => system),
    };
  }

  function getSystems() {
    advanceSystems();
    return {
      ok: true,
      backend: 'web-estimate',
      frame,
      count: systems.length,
      systems: systems.map(({ baseCostMs, ...system }) => system),
    };
  }

  function setSystemEnabled(name, enabled) {
    const system = systems.find(item => item.name === name);
    if (!system) {
      return null;
    }
    system.enabled = Boolean(enabled);
    return { ok: true, system: system.name, enabled: system.enabled };
  }

  function registerRoutes(app) {
    app.get('/api/ecs/stats', (req, res) => {
      res.json(getStats());
    });

    app.get('/api/ecs/entities', (req, res) => {
      res.json(getEntities(req.query.limit));
    });

    app.get('/api/ecs/systems', (req, res) => {
      res.json(getSystems());
    });

    app.post('/api/ecs/systems/:name/enabled', (req, res) => {
      const enabled = req.body && typeof req.body.enabled === 'boolean'
        ? req.body.enabled
        : true;
      const result = setSystemEnabled(req.params.name, enabled);
      if (!result) {
        return res.status(404).json({ ok: false, error: 'unknown system' });
      }
      return res.json(result);
    });

    return app;
  }

  return { getStats, getEntities, getSystems, setSystemEnabled, registerRoutes };
}

module.exports = {
  createEcsInspector,
  buildEntities,
  buildComponentStats,
  SYSTEM_DEFINITIONS,
  BYTES_PER_INSTANCE,
};
