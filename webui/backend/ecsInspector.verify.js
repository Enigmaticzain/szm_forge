'use strict';

/**
 * Verification for the Plan 06 ECS inspector backend module.
 * Run with:  node webui/backend/ecsInspector.verify.js
 */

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

const { entities, nextEntityId } = buildEntities({ components, instances, assemblies, materials });
check(entities.length === 3, 'one assembly root + two part entities');
check(nextEntityId === 4, 'next id after three entities');
check(entities[0].parentHandle === 0, 'assembly is a root');
check(entities[1].parentHandle === entities[0].handle, 'parts parented to the assembly');
check(entities[0].childCount === 2, 'assembly child count');
check(entities[1].hasMesh && entities[1].hasMaterial && entities[1].hasPhysics, 'part components');
check(entities[1].usdPath.startsWith('/Root/'), 'USD path');
check(entities[1].stress > 0, 'stress derived from mass');
check(entities[1].stressRatio >= 0 && entities[1].stressRatio <= 1, 'stress ratio clamp');
check(entities[1].temperature >= 293.15, 'temperature above ambient');

const componentStats = buildComponentStats(entities);
const byName = Object.fromEntries(componentStats.map(c => [c.name, c.count]));
check(byName.Tag === 3, 'every entity has a tag');
check(byName.Mesh === 2, 'two mesh instances');
check(byName.Hierarchy === 1, 'only the assembly carries hierarchy children');
check(componentStats.every(c => c.totalBytes === c.count * c.bytesPerInstance), 'byte math');

const api = createEcsInspector({
  getComponents: () => components,
  getInstances: () => instances,
  getAssemblies: () => assemblies,
  getMaterials: () => materials,
});

const stats = api.getStats();
check(stats.ok === true, 'stats ok');
check(stats.backend === 'web-estimate', 'stats tagged as estimate');
check(stats.entityCount === 3, 'stats entity count');
check(stats.componentInstances > 0, 'stats component instances');
check(stats.systems.length === 2, 'two systems');
check(stats.systems[0].name === 'TransformHierarchy', 'system ordering');
check(stats.systems[1].name === 'StructuralThermal', 'solver registered');

const firstStats = api.getStats();
check(firstStats.frame > stats.frame, 'frame advances per snapshot');
check(firstStats.systems[0].runs > stats.systems[0].runs, 'systems run each snapshot');

const list = api.getEntities(1);
check(list.total === 3, 'entities total');
check(list.returned === 1 && list.entities.length === 1, 'limit honoured');

const runsBeforeDisable = api.getSystems().systems[1].runs;
const disabled = api.setSystemEnabled('StructuralThermal', false);
check(disabled && disabled.enabled === false, 'system disabled');
const afterDisable = api.getSystems();
check(afterDisable.systems[1].enabled === false, 'disabled state reported');
check(afterDisable.systems[1].runs === runsBeforeDisable, 'disabled system did not run');
check(afterDisable.systems[0].runs > 0, 'other systems keep running');

check(api.setSystemEnabled('Nope', true) === null, 'unknown system rejected');

const empty = buildEntities({});
check(empty.entities.length === 0, 'empty catalog yields no entities');

// Route registration is a thin wrapper; assert it wires the four handlers.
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

console.log(`ECS inspector backend verification: ${checks} checks passed`);
