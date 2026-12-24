// @vitest-environment node
/**
 * Assignment 005 — canonical part and revision contract.
 *
 * Consumes the shared fixture that the CAD-side adapter (Python) also
 * consumes: tests/fixtures/005-part-contract.v1.json
 */
import { describe, expect, it } from 'vitest';
import { BoxGeometry } from 'three';
import fixture from '../../../tests/fixtures/005-part-contract.v1.json';
import {
  PART_CONTRACT_VERSION,
  contractFromSceneShapes,
  convertLength,
  decodePartContract,
  isResultCurrent,
  reconcileContractWithBodyShapes,
  resultKeyFor,
  shapeFingerprint,
  updateOccurrencePlacement,
  type PartContract,
  type Placement,
} from './partContract';

const loadFixture = (): PartContract => decodePartContract(fixture);

const leftPlacement = (overrides: Partial<Placement> = {}): Placement => ({
  frame: 'world',
  unit: 'mm',
  translation: { x: 25, y: 0, z: 0 },
  rotation: { axis: { x: 0, y: 1, z: 0 }, angleDeg: 45 },
  ...overrides,
});

describe('005 part contract fixture', () => {
  it('refuses supplied invalid density and revision overflow before serialization', () => {
    for (const density of ['7850', false, null, 0, -1, Infinity, NaN]) {
      const contract = loadFixture();
      Object.assign(contract.definitions[0].material, { densityKgM3: density });
      expect(() => decodePartContract(contract)).toThrow(/densityKgM3/);
    }
    const contract = loadFixture();
    contract.occurrences[0].revision = Number.MAX_SAFE_INTEGER;
    expect(() => updateOccurrencePlacement(contract, 'occ-plate-left', leftPlacement())).toThrow(/revision/);
    expect(contract.occurrences[0].revision).toBe(Number.MAX_SAFE_INTEGER);
    contract.occurrences[0].revision += 1;
    expect(() => decodePartContract(contract)).toThrow(/revision/);
  });

  it('validates as a version 1 contract with two occurrences on one definition', () => {
    const contract = loadFixture();
    expect(contract.contractVersion).toBe(PART_CONTRACT_VERSION);
    expect(contract.definitions).toHaveLength(1);
    expect(contract.occurrences).toHaveLength(2);
    const [first, second] = contract.occurrences;
    expect(first.definitionId).toBe(second.definitionId);
    expect(first.placement.unit).toBe('mm');
    expect(second.placement.unit).toBe('mm');
    expect(first.placement.translation).not.toEqual(second.placement.translation);
    expect(contract.results).toHaveLength(1);
    expect(contract.results[0].key.shapeRevision).toBe(contract.definitions[0].shapeRevision);
    expect(contract.results[0].key.materialRevision).toBe(contract.definitions[0].material.revision);
  });

  it('carries a mass result that matches the independent analytic reference', () => {
    const contract = loadFixture();
    const definition = contract.definitions[0];
    const spec = definition.spec as { kind: string; length: number; width: number; height: number };
    expect(spec.kind).toBe('box');
    // 120 x 60 x 10 mm = 72 000 mm³; 7.2e-5 m³ x 7870 kg/m³ = 0.56664 kg.
    const volumeMm3 = spec.length * spec.width * spec.height;
    const massKg = (volumeMm3 * 1e-9) * definition.material.densityKgM3!;
    const [result] = contract.results;
    expect(result.values.volume_mm3).toBeCloseTo(volumeMm3, 9);
    expect(result.values.mass_kg).toBeCloseTo(massKg, 12);
    expect(isResultCurrent(result, contract.definitions)).toBe(true);
  });
});

describe('definition vs occurrence', () => {
  it('moving one occurrence leaves the sibling placement untouched and bumps only its revision', () => {
    const contract = loadFixture();
    const [, siblingBefore] = contract.occurrences;
    const definitionBefore = contract.definitions[0];

    const next = updateOccurrencePlacement(contract, 'occ-plate-left', leftPlacement());

    // Sibling: same object reference and same values — no shared transform state.
    expect(next.occurrences[1]).toBe(siblingBefore);
    expect(next.occurrences[1].placement).toEqual({
      frame: 'world',
      unit: 'mm',
      translation: { x: 140, y: 0, z: 0 },
      rotation: { axis: { x: 0, y: 0, z: 1 }, angleDeg: 90 },
    });
    expect(next.occurrences[1].revision).toBe(1);

    // Moved occurrence: new revision, new placement, same identity.
    expect(next.occurrences[0].instanceId).toBe('occ-plate-left');
    expect(next.occurrences[0].revision).toBe(2);
    expect(next.occurrences[0].placement.translation).toEqual({ x: 25, y: 0, z: 0 });

    // Definition and results are untouched by a placement change.
    expect(next.definitions[0]).toBe(definitionBefore);
    expect(next.results).toBe(contract.results);
    // The shape/material-keyed result is still current — placement is not part of its key.
    expect(isResultCurrent(next.results[0], next.definitions)).toBe(true);
  });

  it('rejects unknown occurrences and malformed placements', () => {
    const contract = loadFixture();
    expect(() => updateOccurrencePlacement(contract, 'occ-missing', leftPlacement()))
      .toThrow(/Unknown part occurrence/);
    expect(() => updateOccurrencePlacement(contract, 'occ-plate-left', leftPlacement({
      translation: { x: Number.NaN, y: 0, z: 0 },
    }))).toThrow(/translation/);
    expect(() => updateOccurrencePlacement(contract, 'occ-plate-left', leftPlacement({ unit: 'in' as 'mm' })))
      .toThrow(/unit/);
    expect(() => updateOccurrencePlacement(contract, 'occ-plate-left', leftPlacement({ frame: 'tool' })))
      .toThrow(/world frame/);
    expect(() => updateOccurrencePlacement(contract, 'occ-plate-left', leftPlacement({
      rotation: { axis: { x: 0, y: 0, z: 0 }, angleDeg: 0 },
    }))).toThrow(/zero vector/);
    // A rejected mutation must not have partially touched the original.
    expect(contract.occurrences[0].revision).toBe(1);
    expect(contract.occurrences[0].placement.translation).toEqual({ x: 0, y: 0, z: 0 });
  });

  it('keys result currency to shape and material revisions, not to placement', () => {
    const contract = loadFixture();
    const result = contract.results[0];

    const moved: PartContract = updateOccurrencePlacement(contract, 'occ-plate-right', leftPlacement());
    expect(isResultCurrent(result, moved.definitions)).toBe(true);

    const rescaled = {
      ...moved,
      definitions: moved.definitions.map(d => ({ ...d, shapeRevision: d.shapeRevision + 1 })),
    };
    expect(isResultCurrent(result, rescaled.definitions)).toBe(false);
    expect(resultKeyFor(rescaled.definitions[0]).shapeRevision).toBe(3);

    const reMaterialed = {
      ...moved,
      definitions: moved.definitions.map(d => ({
        ...d,
        material: { ...d.material, revision: d.material.revision + 1 },
      })),
    };
    expect(isResultCurrent(result, reMaterialed.definitions)).toBe(false);

    const foreign = { ...result, key: { ...result.key, definitionId: 'def-other' } };
    expect(isResultCurrent(foreign, moved.definitions)).toBe(false);
  });

  it('refuses unknown future contract versions and malformed records', () => {
    expect(() => decodePartContract({ ...fixture, contractVersion: undefined }))
      .toThrow(/contractVersion must be an integer/);
    expect(() => decodePartContract({ ...fixture, contractVersion: 2 }))
      .toThrow(/schema v2 unsupported/);
    expect(() => decodePartContract({ ...fixture, contractVersion: 99 }))
      .toThrow(/schema v99 unsupported/);
    expect(() => decodePartContract({ ...fixture, defaultUnit: 'furlong' }))
      .toThrow(/defaultUnit/);
    expect(() => decodePartContract({
      ...fixture,
      occurrences: [...fixture.occurrences, { ...fixture.occurrences[1] }],
    })).toThrow(/duplicate instanceId/);
    expect(() => decodePartContract({
      ...fixture,
      occurrences: [{ ...fixture.occurrences[0], definitionId: 'def-nope' }],
    })).toThrow(/does not match any definition/);
    expect(() => decodePartContract({
      ...fixture,
      results: [{ ...fixture.results[0], key: { ...fixture.results[0].key, shapeRevision: -1 } }],
    })).toThrow(/shape_revision|shapeRevision/);
  });
});

describe('legacy project-file adapter', () => {
  const rows = [
    {
      id: 'obj-1', name: 'Rail', type: 'box',
      position: { x: 1, y: 2, z: 3 }, size: { x: 0.2, y: 0.1, z: 0.05 }, materialId: 'm1',
    },
    {
      id: 'obj-2', name: 'Top', type: 'box',
      position: { x: -4, y: 0, z: 0.5 }, size: { x: 1, y: 0.2, z: 0.02 },
    },
  ];

  it('interprets rows without unit metadata in the persisted SI unit without changing numbers', () => {
    const contract = contractFromSceneShapes(rows);
    expect(contract.defaultUnit).toBe('m');
    expect(contract.definitions).toHaveLength(2);
    expect(contract.occurrences).toHaveLength(2);
    // Authored numbers are copied verbatim; only the interpretation is recorded.
    expect(contract.occurrences[0].placement).toEqual({
      frame: 'world', unit: 'm', translation: { x: 1, y: 2, z: 3 },
    });
    expect(contract.occurrences[1].placement.translation).toEqual({ x: -4, y: 0, z: 0.5 });
    expect(contract.definitions[0].material).toEqual({ materialId: 'm1', revision: 1 });
    expect(contract.definitions[1].material.materialId).toBeNull();
    // Untagged rows keep the previous interpretation; a 003-style tag is honoured.
    const tagged = contractFromSceneShapes([{ ...rows[0], lengthUnit: 'mm' }]);
    expect(tagged.definitions[0].unit).toBe('mm');
    expect(tagged.occurrences[0].placement.unit).toBe('mm');
  });

  it('reconciles edits into revisions and stays idempotent', () => {
    const contract = contractFromSceneShapes(rows);

    // Nothing changed → same reference (persist loops cannot self-trigger).
    expect(reconcileContractWithBodyShapes(contract, rows)).toBe(contract);

    // Resize obj-1 → shape fingerprint changes → shapeRevision bumps → result stale.
    const resized = [{ ...rows[0], size: { x: 0.3, y: 0.1, z: 0.05 } }, rows[1]];
    const afterResize = reconcileContractWithBodyShapes(contract, resized);
    expect(afterResize).not.toBe(contract);
    const def1 = afterResize.definitions.find(d => d.definitionId === 'def-obj-1')!;
    expect(def1.shapeRevision).toBe(2);
    expect(afterResize.definitions.find(d => d.definitionId === 'def-obj-2')).toBe(
      contract.definitions[1],
    );
    const staleResult = {
      resultId: 'res-legacy', kind: 'mass-properties', computedAt: '2026-12-13T00:00:00+00:00',
      key: resultKeyFor(contract.definitions[0]),
      values: { mass_kg: 1 },
    };
    expect(isResultCurrent(staleResult, afterResize.definitions)).toBe(false);

    // Material swap bumps only the material revision.
    const rematerialed = reconcileContractWithBodyShapes(contract, [
      { ...rows[0], materialId: 'm2' }, rows[1],
    ]);
    const matDef = rematerialed.definitions.find(d => d.definitionId === 'def-obj-1')!;
    expect(matDef.material).toEqual({ materialId: 'm2', revision: 2 });
    expect(matDef.shapeRevision).toBe(1);

    // Removing a shape drops its definition and its occurrence; others keep identity.
    const removed = reconcileContractWithBodyShapes(contract, [rows[0]]);
    expect(removed.definitions.map(d => d.definitionId)).toEqual(['def-obj-1']);
    expect(removed.occurrences.map(o => o.instanceId)).toEqual(['occ-obj-1']);

    // A new shape gains a definition + occurrence at revision 1.
    const added = reconcileContractWithBodyShapes(contract, [
      ...rows,
      { id: 'obj-3', name: 'Leg', type: 'box', position: { x: 0, y: 0, z: 0 }, size: { x: 0.1, y: 0.1, z: 1 } },
    ]);
    expect(added.occurrences.map(o => o.instanceId)).toEqual(['occ-obj-1', 'occ-obj-2', 'occ-obj-3']);
    expect(added.definitions.find(d => d.definitionId === 'def-obj-3')!.shapeRevision).toBe(1);
  });

  it('keeps a moved legacy placement in sync with its row through reconcile', () => {
    const contract = contractFromSceneShapes(rows);
    const moved = updateOccurrencePlacement(contract, 'occ-obj-1', {
      frame: 'world', unit: 'm', translation: { x: 9, y: 2, z: 3 },
    });
    const movedRows = [{ ...rows[0], position: { x: 9, y: 2, z: 3 } }, rows[1]];
    const reconciled = reconcileContractWithBodyShapes(moved, movedRows);
    // Position was synced by the caller, so reconcile has nothing to change.
    expect(reconciled).toBe(moved);
    expect(reconciled.occurrences[1]).toBe(moved.occurrences[1]);
  });

  it('fingerprints the same row identically in runtime and persisted form', () => {
    const runtime = { ...rows[0], customGeometry: { some: 'three-geometry' } };
    const persisted = { ...rows[0], customGeometryJson: { data: { attributes: {} } } };
    expect(shapeFingerprint(runtime)).toBe(shapeFingerprint(persisted));
    expect(shapeFingerprint(runtime)).not.toBe(shapeFingerprint(rows[0]));
    expect(shapeFingerprint(rows[0])).not.toBe(shapeFingerprint({ ...rows[0], size: { x: 9, y: 9, z: 9 } }));
  });

  it('invalidates a mesh result on an index-only edit at fixed vertex positions', () => {
    const mesh = new BoxGeometry(2, 3, 4);
    const row = { ...rows[0], customGeometry: mesh };
    const before = contractFromSceneShapes([row]);
    const key = resultKeyFor(before.definitions[0]);
    const index = mesh.getIndex()!;
    const a = index.getX(0);
    index.setX(0, index.getX(1));
    index.setX(1, a);
    const after = reconcileContractWithBodyShapes(before, [row]);
    expect(isResultCurrent({ ...loadFixture().results[0], key }, after.definitions)).toBe(false);
    expect(after.definitions[0].shapeRevision).toBe(2);
    expect(after.occurrences[0]).toBe(before.occurrences[0]);
    expect(reconcileContractWithBodyShapes(after, [row])).toBe(after);
  });

  it('converts lengths between supported units', () => {
    expect(convertLength(140, 'mm', 'm')).toBeCloseTo(0.14, 12);
    expect(convertLength(0.14, 'm', 'mm')).toBeCloseTo(140, 9);
    expect(convertLength(1, 'm', 'm')).toBe(1);
  });
});
