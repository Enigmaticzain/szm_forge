#!/usr/bin/env node
/**
 * Deterministic generator for tests/fixtures/013-family-occurrence.v1.json.
 *
 * It mirrors `new ui/src/offline/familyOccurrence.ts` exactly:
 *   contentKey = "fk1-" + FNV-1a-64(JSON.stringify(canonical parts))
 * where `canonical parts` uses a fixed key order, sorted parameter names and
 * authored values (value + unit) — no unit conversion — so the TypeScript
 * codec and cad_service/family_records.py can validate the same bytes.
 *
 * Run from the repository root:
 *   node docs/reports/13.001/evidence/generate_fixture.mjs
 */
import { writeFileSync } from 'node:fs';
import { join } from 'node:path';

function hash64(text) {
  let hash = 0xcbf29ce484222325n;
  const prime = 0x100000001b3n;
  for (let index = 0; index < text.length; index++) {
    hash ^= BigInt(text.charCodeAt(index));
    hash = (hash * prime) & 0xffffffffffffffffn;
  }
  return hash.toString(16).padStart(16, '0');
}

function sortedParameters(parameters) {
  const out = {};
  for (const name of Object.keys(parameters).sort()) {
    out[name] = { value: parameters[name].value, unit: parameters[name].unit };
  }
  return out;
}

function familyContentKey(family) {
  return `fk1-${hash64(JSON.stringify({
    familyId: family.familyId,
    definitionRevision: family.definitionRevision,
    sourceUnit: family.sourceUnit,
    source: family.source,
    materialId: family.material.materialId,
    materialRevision: family.material.revision,
    parameters: sortedParameters(family.parameters),
    recipe: family.recipe
      ? { kind: family.recipe.kind, parameters: sortedParameters(family.recipe.parameters), options: family.recipe.options ?? null }
      : null,
  }))}`;
}

const bolt = {
  familyId: 'FST-ISO4017-M8x30',
  definitionRevision: 2,
  name: 'Hexagon head screw M8x30 (ISO 4017:2022)',
  source: {
    kind: 'mechanical-library',
    libraryId: 'FST-ISO4017-M8x30',
    libraryRevision: '2026-12-07',
  },
  sourceUnit: 'mm',
  parameters: {
    nominal_diameter: { value: 8, unit: 'mm' },
    pitch: { value: 1.25, unit: 'mm' },
    length: { value: 30, unit: 'mm' },
    head_height_k: { value: 5.3, unit: 'mm' },
    head_across_flats_s: { value: 13, unit: 'mm' },
  },
  material: { materialId: null, revision: 1 },
};

const plate = {
  familyId: 'RECIPE-MOUNTING-PLATE',
  definitionRevision: 1,
  name: 'Mounting plate 120x60x10 (editable recipe)',
  source: {
    kind: 'editable-recipe',
    recipeId: 'plate.v1',
    recipeDigest: 'fnv1a64:6a1f9c0d2b7e4358',
  },
  sourceUnit: 'mm',
  parameters: {
    length: { value: 120, unit: 'mm' },
    width: { value: 60, unit: 'mm' },
    thickness: { value: 0.01, unit: 'm' },
  },
  material: { materialId: 'm1', revision: 3, densityKgM3: 7870 },
  recipe: {
    kind: 'mounting-plate',
    parameters: {
      length: { value: 120, unit: 'mm' },
      width: { value: 60, unit: 'mm' },
      thickness: { value: 0.01, unit: 'm' },
    },
    options: { hole_pattern: '4x-through' },
  },
};

for (const family of [bolt, plate]) family.contentKey = familyContentKey(family);

const document = {
  codecVersion: 1,
  worldFrame: 'world',
  defaultUnit: 'mm',
  families: [bolt, plate],
  occurrences: [
    {
      occurrenceId: '8f14e45f-ceaa-4c5c-9a1d-2f8e5b1c7a10',
      familyId: bolt.familyId,
      definitionRevision: 2,
      name: 'Bolt left',
      revision: 1,
      transform: { frame: 'world', unit: 'mm', translation: { x: 20, y: 0, z: 0 } },
      overrides: {},
    },
    {
      occurrenceId: '1b4e28ba-2fa1-4f2b-9a5b-6f0e3b7d9c21',
      familyId: bolt.familyId,
      definitionRevision: 2,
      name: 'Bolt right',
      revision: 3,
      transform: {
        frame: 'world',
        unit: 'mm',
        translation: { x: 140, y: 0, z: 0 },
        rotation: { axis: { x: 0, y: 0, z: 1 }, angleDeg: 90 },
      },
      overrides: {
        material: { materialId: 'm-steel-109', densityKgM3: 7850 },
        parameters: { length: { value: 40, unit: 'mm' } },
      },
    },
    {
      occurrenceId: '7c9e6679-7425-40de-944b-e07fc1f90ae7',
      familyId: plate.familyId,
      definitionRevision: 1,
      name: 'Mounting plate instance',
      revision: 2,
      transform: { frame: 'world', unit: 'mm', translation: { x: 0, y: 0, z: 12 } },
      overrides: {},
    },
  ],
};

const target = join(process.cwd(), 'tests', 'fixtures', '013-family-occurrence.v1.json');
writeFileSync(target, `${JSON.stringify(document, null, 2)}\n`, 'utf8');
console.log(`wrote ${target}`);
console.log(`bolt contentKey  ${bolt.contentKey}`);
console.log(`plate contentKey ${plate.contentKey}`);
