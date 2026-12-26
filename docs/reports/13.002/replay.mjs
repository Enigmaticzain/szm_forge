import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { build } from '../../../new ui/node_modules/esbuild/lib/main.js';

const path = fileURLToPath(new URL('../../../new%20ui/src/offline/materials.ts', import.meta.url));
const legacy = fileURLToPath(new URL('../../../data/knowledge', import.meta.url));
const { outputFiles } = await build({ entryPoints: [path], bundle: true, format: 'esm', write: false, alias: { '@kb': legacy } });
const { inspectPartMass, getPartMaterial, resolveDensity } = await import(`data:text/javascript;base64,${Buffer.from(outputFiles[0].contents).toString('base64')}`);
const cube = JSON.parse(await readFile(process.argv[2], 'utf8')).steel;
const solid = { closed: cube.watertight, volumeMm3: cube.volume_mm3 };
const density = {
  value: 7850, unit: 'kg/m³', source: 'Synthetic cube fixture (not supplier data)',
  sourceRevision: 'fixture-1', registerRevision: null, temperatureRangeC: [15, 25], evidence: 'synthetic-estimate',
};
const recipe = { materialId: 'MAT-STEEL-STRUCT', temperatureC: 20, densityOverride: density };
const normal = inspectPartMass(solid, recipe);
const equivalent = inspectPartMass(solid, recipe, { ...recipe, densityOverride: { ...density, unit: 'g/cm³', value: 7.85 } });
assert.equal(normal.mass.kind, 'calculated');
assert.ok(Math.abs(normal.mass.kg - 0.00785) < 1e-12);
assert.equal(equivalent.mass.kg, normal.mass.kg);
assert.equal(equivalent.density.property.source, density.source);
assert.equal(equivalent.density.property.sourceRevision, 'fixture-1');
assert.equal(equivalent.density.property.unit, 'g/cm³');
assert.deepEqual(equivalent.density.property.temperatureRangeC, [15, 25]);
for (const temperatureC of [15, 25]) assert.equal(resolveDensity(density, temperatureC).status, 'available');
const outside = inspectPartMass(solid, recipe, { ...recipe, temperatureC: 25.001 });
assert.equal(outside.density.status, 'outside-validity');
assert.equal(outside.mass.kind, 'unavailable');
assert.equal(outside.volumeMm3, 1000);
const changed = inspectPartMass(solid, recipe, { ...recipe, densityOverride: { ...density, value: 2700 } });
assert.ok(Math.abs(changed.mass.kg - 0.0027) < 1e-12);
assert.equal(changed.volumeMm3, normal.volumeMm3);
const missing = inspectPartMass(solid, recipe, { ...recipe, densityOverride: null });
assert.equal(missing.mass.kg, null);
assert.equal(missing.volumeMm3, normal.volumeMm3);
assert.equal(inspectPartMass({ ...solid, closed: false }, recipe).mass.kind, 'unavailable');
assert.equal(inspectPartMass(solid, null).mass.kind, 'unavailable');
const supplierMass = { ...density, unit: 'kg', value: 0.008, source: 'Synthetic supplier-certificate fixture', evidence: 'supplier-measurement' };
const measured = inspectPartMass(solid, recipe, { ...recipe, supplierMass });
assert.equal(measured.mass.kind, 'measured');
assert.equal(measured.mass.kg, 0.008);
assert.equal(measured.calculatedMassKg, normal.mass.kg);
assert.equal(inspectPartMass(solid, recipe).mass.kg, normal.mass.kg);
const reference = getPartMaterial(recipe.materialId);
assert.equal(reference.density.evidence, 'unverified-reference');
assert.equal(reference.density.temperatureRangeC, null);
assert.equal(reference.density.registerRevision, '01ec4673050d1b47bb5f8c9ba3a04b2523cbda41');
assert.equal(resolveDensity(reference.density, 20).status, 'unknown-validity');
assert.equal(getPartMaterial('not-a-real-material'), undefined);
assert.equal(resolveDensity({ ...density, unit: 'constructor' }, 20).status, 'invalid-density');
assert.equal(resolveDensity({ ...density, value: -1 }, 20).status, 'invalid-density');
console.log(JSON.stringify({ steel: normal.mass, equivalent: equivalent.mass, changed: changed.mass, missing: missing.mass,
  outside: outside.density.status, measured: measured.mass.kind, volumeMm3: normal.volumeMm3, source: equivalent.density.property.source }));
