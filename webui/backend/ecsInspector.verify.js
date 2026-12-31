'use strict';

/** Verification for the catalog-only standalone ECS compatibility module. */
const assert = require('assert');
const {
  createEcsInspector,
  buildEntities,
  buildComponentStats,
} = require('./ecsInspector');

const components = [
  { id: 'part_frame_base', name: 'Frame Base', materialId: 'MAT-STEEL-STRUCT', mass: 24.8 },
  { id: 'part_left_tower', name: 'Left Tower', materialId: 'MAT-AL-6061-T6', mass: 7.2 },
];
const materials = [
  { id: 'MAT-STEEL-STRUCT', name: 'Structural Steel', yield_strength: 250 },
  { id: 'MAT-AL-6061-T6', name: '6061-T6 Aluminum', yield_strength: 276 },
];
const assemblies = [{ id: 'assy_1', name: 'Actuated Bracket Study' }];
const instances = [
  { id: 'inst_1', assemblyId: 'assy_1', partId: 'part_frame_base', name: 'Frame Base' },
  { id: 'inst_2', assemblyId: 'assy_1', partId: 'part_left_tower', name: 'Left Tower' },
];

let checks = 0;
function check(condition, label) {
  checks += 1;
  assert.ok(condition, label);
}

const { entities } = buildEntities({ components, instances, assemblies, materials });
check(entities.length === 3, 'one assembly root + two part entities');
check(entities[0].parentHandle === 0, 'assembly is a root');
check(entities[1].parentHandle === entities[0].handle, 'parts parented to the assembly');
check(entities[0].childCount === 2, 'assembly child count');
check(entities[1].hasMesh && entities[1].hasMaterial, 'catalog component metadata');
check(entities[1].usdPath.startsWith('/Root/'), 'USD path');
check(entities[1].hasPhysics === false, 'catalog data does not claim a physics component');
check(entities[1].physicsStatus === 'unavailable', 'physics status is explicit');
check(entities[1].stress === null && entities[1].stressRatio === null, 'stress is not derived from mass');
check(entities[1].temperature === null && entities[1].tempRatio === null, 'temperature is not seeded');
check(entities[1].dangerous === null, 'danger verdict is not inferred');

const componentStats = buildComponentStats(entities);
check(componentStats.length === 0, 'catalog rows are not represented as EnTT component pools');
check(entities[1].catalogComponentId === 'part_frame_base', 'component metadata is retained');
check(entities[1].catalogMaterialId === 'MAT-STEEL-STRUCT', 'material metadata is retained');
check(entities[1].catalogMassKg === 24.8 && entities[1].catalogYieldStrengthMPa === 250, 'catalog inputs are retained without computing stress');

const api = createEcsInspector({
  getComponents: () => components,
  getInstances: () => instances,
  getAssemblies: () => assemblies,
  getMaterials: () => materials,
});
const stats = api.getStats();
check(stats.ok === true && stats.status === 'catalog_only', 'catalog stats are explicitly scoped');
check(stats.backend === 'web-catalog' && stats.analysisStatus === 'unavailable', 'catalog backend is labeled');
check(stats.entityCount === null && stats.componentTypes === null && stats.componentInstances === null, 'registry counts are unavailable');
check(stats.catalog.instanceCount === 2 && stats.catalog.componentCount === 2, 'explicit catalog counts are retained');
check(stats.componentBytes === null && stats.frame === null, 'memory and frame are unavailable');
check(stats.systems.length === 0 && stats.systemStatus === 'unavailable', 'no fake scheduler systems');

const list = api.getEntities(1);
check(list.total === 3 && list.returned === 1 && list.entities.length === 1, 'limit honoured');
check(list.analysisStatus === 'unavailable', 'entity analysis is unavailable');
const systems = api.getSystems();
check(systems.ok === false && systems.status === 'unavailable' && systems.systems.length === 0, 'scheduler is unavailable');
const disabled = api.setSystemEnabled('StructuralThermal', false);
check(disabled && disabled.ok === false && disabled.status === 'unavailable', 'scheduler mutation fails closed');

const empty = buildEntities({});
check(empty.entities.length === 0, 'empty catalog yields no entities');

const registered = [];
const fakeApp = {
  get(path) { registered.push(`GET ${path}`); },
  post(path) { registered.push(`POST ${path}`); },
};
api.registerRoutes(fakeApp);
check(registered.includes('GET /api/ecs/stats'), 'stats route');
check(registered.includes('GET /api/ecs/entities'), 'entities route');
check(registered.includes('GET /api/ecs/systems'), 'systems route');
check(registered.includes('POST /api/ecs/systems/:name/enabled'), 'toggle route');

console.log(`ECS inspector catalog/unavailable verification: ${checks} checks passed`);
