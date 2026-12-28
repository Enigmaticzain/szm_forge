import { describe, expect, it } from 'vitest';
import fixture from '../../../tests/fixtures/005-part-contract.v1.json';
import { decodePartContract, updateOccurrenceMaterial } from './partContract';
import { decodeProjectFile, encodeProjectFile } from './projectPersistence';
import { inspectPartMass, type PartMaterialSelection } from './materials';
import { buildMaterialOptions, buildPartEvidenceInput, buildPartEvidenceRequest, parsePartEvidenceResponse } from '../components/BodyDesign/partEvidence';

const selection: PartMaterialSelection = {
  materialId: 'MAT-STEEL-STRUCT', temperatureC: 20, densityOverride: {
    value: 7.85, unit: 'g/cm³', source: 'Synthetic fixture', sourceRevision: '1', registerRevision: null,
    temperatureRangeC: [15, 25], evidence: 'synthetic-estimate',
  },
};

const solid = { closed: true, volumeMm3: 1000 };
const emptyProject = { project: null, members: [], bodyParts: [], bodyJoints: [], parts: [], customMaterials: [] };

describe('provenance-aware occurrence bindings', () => {
  it('rejects a material edit at the revision ceiling without changing the shared part', () => {
    const base = decodePartContract(fixture);
    const [first] = base.occurrences;
    first.revision = Number.MAX_SAFE_INTEGER;
    const before = structuredClone(base);
    expect(() => updateOccurrenceMaterial(base, first.instanceId, selection)).toThrow(/revision/);
    expect(base).toEqual(before);
  });

  it('reopens sibling overrides with one shared recipe, retaining source and placement', () => {
    const base = decodePartContract(fixture);
    base.definitions[0].material = { materialId: selection.materialId, revision: 2, selection };
    const [first, second] = base.occurrences;
    const changed = updateOccurrenceMaterial(base, first.instanceId, {
      ...selection, densityOverride: { ...selection.densityOverride!, unit: 'kg/m³', value: 2700 },
    });
    const updated = updateOccurrenceMaterial(changed, second.instanceId, { ...selection, densityOverride: null });
    const reopened = decodeProjectFile(encodeProjectFile({ ...emptyProject, partContract: updated })).partContract!;
    expect(reopened).toEqual(updated);
    expect(reopened.definitions[0].shapeRevision).toBe(base.definitions[0].shapeRevision);
    expect(reopened.definitions[0].material.selection).toEqual(selection);
    const masses = reopened.occurrences.map(row => inspectPartMass(solid, selection, row.materialOverride));
    expect(masses[0].mass.kg).toBeCloseTo(0.0027, 12);
    expect(masses[0].density.property?.source).toBe('Synthetic fixture');
    expect(masses[1].mass.kg).toBeNull();
    expect(masses.map(mass => mass.volumeMm3)).toEqual([1000, 1000]);
    expect(reopened.occurrences[0].placement).toEqual(first.placement);
    expect(reopened.occurrences[1].placement).toEqual(second.placement);
    expect(() => updateOccurrenceMaterial(reopened, first.instanceId, {
      ...selection, densityOverride: { ...selection.densityOverride!, value: -1 },
    })).toThrow(first.instanceId);
    expect(reopened).toEqual(updated);
  });

  it('supplies normalized density only when covered, changes the evidence key, and retains volume', () => {
    const part = { id: 'cube', type: 'box', lengthUnit: 'mm', size: { x: 10, y: 10, z: 10 }, materialId: selection.materialId };
    const valid = buildPartEvidenceInput({ ...part, materialSelection: selection })!;
    const outside = buildPartEvidenceInput({ ...part, materialSelection: { ...selection, temperatureC: 26 } })!;
    const legacy = buildPartEvidenceInput(part, buildMaterialOptions())!;
    expect(buildPartEvidenceRequest(legacy)).not.toHaveProperty('density_kg_m3');
    expect(buildPartEvidenceRequest(valid)?.density_kg_m3).toBe(7850);
    expect(buildPartEvidenceRequest(outside)).not.toHaveProperty('density_kg_m3');
    expect(outside.fingerprint).not.toBe(valid.fingerprint);
    expect(outside.spec).toEqual(valid.spec);
    const mesh = { geometry_representation: 'triangulated_solid', measurement_method: 'mesh_integration', watertight: true, volume_mm3: 1000 };
    const result = parsePartEvidenceResponse(valid, { ...mesh, mass_kg: 0.00785, density_kg_m3: 7850 });
    expect(result.raw?.massKg).toBe(0.00785);
    expect(result.density.resolution?.property?.sourceRevision).toBe('1');
    const omitted = parsePartEvidenceResponse(outside, mesh);
    expect(omitted.mass).toBeNull();
    expect(omitted.volumeMm3).toBe(1000);
    expect(omitted.message).toMatch(/outside/);
  });
});
