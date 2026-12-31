'use strict';

/**
 * Standalone web ECS compatibility boundary.
 *
 * The C++ engine owns the authoritative EnTT registry. This module never
 * manufactures a registry, solver state, stress field, temperature field, or
 * system timing from catalog records. It exposes explicitly labeled catalog
 * metadata only and returns an unavailable DTO for scheduler operations.
 */

const UNAVAILABLE_MESSAGE =
  'No live EnTT registry or solver scheduler is connected to the standalone web backend.';

function safeSegment(value) {
  return String(value || 'Entity').replace(/[^A-Za-z0-9_.-]+/g, '_');
}

function finiteOrNull(value) {
  if (value === null || value === undefined || value === '') return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function unavailableEntity(extra) {
  return {
    ...extra,
    hasPhysics: false,
    physicsStatus: 'unavailable',
    stress: null,
    temperature: null,
    stressRatio: null,
    tempRatio: null,
    dangerous: null,
  };
}

/** Build explicitly catalog-shaped entities without inventing physics results. */
function buildEntities({ components = [], instances = [], assemblies = [], materials = [] } = {}) {
  const componentById = new Map(components.map(component => [component.id, component]));
  const materialById = new Map(materials.map(material => [material.id, material]));
  const entities = [];
  const assemblyHandles = new Map();
  let nextId = 1;

  assemblies.forEach((assembly, index) => {
    const handle = index + 1;
    const id = nextId++;
    assemblyHandles.set(assembly.id, handle);
    entities.push(unavailableEntity({
      handle,
      id,
      name: String(assembly.name || 'Assembly'),
      usdPath: `/Root/${safeSegment(assembly.name)}_${id}`,
      parentHandle: 0,
      childCount: instances.filter(instance => instance.assemblyId === assembly.id).length,
      catalogRecordType: 'assembly',
      hasMesh: false,
      hasMaterial: false,
      selected: false,
      visible: true,
    }));
  });

  instances.forEach((instance, index) => {
    const component = componentById.get(instance.partId) || {};
    const material = materialById.get(component.materialId) || {};
    const id = nextId++;
    entities.push(unavailableEntity({
      handle: 1000 + index,
      id,
      name: String(instance.name || component.name || 'Part'),
      usdPath: `/Root/${safeSegment(component.name || instance.name)}_${id}`,
      parentHandle: assemblyHandles.get(instance.assemblyId) || 0,
      childCount: 0,
      catalogRecordType: 'instance',
      catalogComponentId: component.id || null,
      catalogComponentName: component.name ? String(component.name) : null,
      catalogMaterialId: material.id || (component.materialId ? String(component.materialId) : null),
      catalogMaterialName: material.name ? String(material.name) : null,
      catalogMassKg: finiteOrNull(component.mass),
      catalogYieldStrengthMPa: finiteOrNull(material.yield_strength),
      hasMesh: Boolean(component.id),
      hasMaterial: Boolean(component.materialId),
      selected: false,
      visible: true,
    }));
  });

  return { entities, nextEntityId: nextId };
}

/**
 * Catalog counts are not EnTT component-pool statistics. Memory, frame state,
 * and every actual registry component count remain null/unavailable.
 */
function buildComponentStats() {
  return [];
}

function catalogSource() {
  return 'Catalog metadata only; no live EnTT registry, physics result, or solver timing is available.';
}

function unavailableSystemResult() {
  return {
    ok: false,
    status: 'unavailable',
    backend: 'web-catalog',
    error: UNAVAILABLE_MESSAGE,
  };
}

function createEcsInspector({ getComponents, getInstances, getAssemblies, getMaterials }) {
  function model() {
    const payload = {
      components: typeof getComponents === 'function' ? getComponents() : [],
      instances: typeof getInstances === 'function' ? getInstances() : [],
      assemblies: typeof getAssemblies === 'function' ? getAssemblies() : [],
      materials: typeof getMaterials === 'function' ? getMaterials() : [],
    };
    return { payload, ...buildEntities(payload) };
  }

  function catalogStatus() {
    return {
      ok: true,
      status: 'catalog_only',
      analysisStatus: 'unavailable',
      backend: 'web-catalog',
      source: catalogSource(),
    };
  }

  function getEntities(limit = 200) {
    const { payload, entities } = model();
    const capped = Math.max(1, Math.min(Number(limit) || 200, 5000));
    return {
      ...catalogStatus(),
      total: entities.length,
      returned: Math.min(capped, entities.length),
      entities: entities.slice(0, capped),
      catalog: {
        assemblyCount: payload.assemblies.length,
        instanceCount: payload.instances.length,
        componentCount: payload.components.length,
        materialCount: payload.materials.length,
      },
      nextEntityId: null,
    };
  }

  function getStats() {
    const { payload, entities } = model();
    const components = buildComponentStats();
    return {
      ...catalogStatus(),
      // No registry exists in this backend: do not report catalog rows as ECS
      // entities or component-pool counts.
      entityCount: null,
      rootEntityCount: null,
      componentTypes: null,
      componentInstances: null,
      componentBytes: null,
      nextEntityId: null,
      frame: null,
      components,
      systems: [],
      systemStatus: 'unavailable',
      catalog: {
        assemblyCount: payload.assemblies.length,
        instanceCount: payload.instances.length,
        componentCount: payload.components.length,
        materialCount: payload.materials.length,
        displayedRecordCount: entities.length,
      },
    };
  }

  function getSystems() {
    return {
      ...unavailableSystemResult(),
      systems: [],
      count: 0,
      frame: null,
    };
  }

  function setSystemEnabled() {
    return unavailableSystemResult();
  }

  function registerRoutes(app) {
    app.get('/api/ecs/stats', (req, res) => res.json(getStats()));
    app.get('/api/ecs/entities', (req, res) => res.json(getEntities(req.query.limit)));
    app.get('/api/ecs/systems', (req, res) => res.status(503).json(getSystems()));
    app.post('/api/ecs/systems/:name/enabled', (req, res) => {
      res.status(503).json(unavailableSystemResult());
    });
    return app;
  }

  return { getStats, getEntities, getSystems, setSystemEnabled, registerRoutes };
}

module.exports = {
  createEcsInspector,
  buildEntities,
  buildComponentStats,
  // Retained as empty compatibility exports: no fabricated scheduler registry.
  SYSTEM_DEFINITIONS: [],
  BYTES_PER_INSTANCE: {},
};
