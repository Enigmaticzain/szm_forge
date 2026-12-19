// @vitest-environment jsdom
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { decodeProjectFile, encodeProjectFile, persistProject } from '../../offline/projectPersistence';
import type { SceneObject } from './InteractivePartEditor';
import type { Joint } from './BodyDesignLayout';
import {
  createPerforatedPlateGeometry,
  isTwoPlateJoint,
  previewTwoPlateJoint,
  validateTwoPlateMateDirections,
  type TwoPlateJoint, type DrilledPlate, type TwoPlateJointOptions,
} from './InteractiveAssemblyEditor';

const plate = (
  id: string,
  position: SceneObject['position'],
  size: SceneObject['size'] = { x: 100, y: 6, z: 60 },
): SceneObject => ({
  id,
  name: `Plate ${id}`,
  type: 'plate',
  lengthUnit: 'mm',
  position,
  size,
  bendAngle: 0,
});

const bore = (documentId: string, xMm = 0, spinDeg = 0): DrilledPlate => ({
  documentId, featureId: 'mount#1', datumId: 'stock', revision: 3,
  widthMm: 100, heightMm: 60, thicknessMm: 6, xMm, yMm: 0, diameterMm: 9, spinDeg,
});

const previewCentered = (
  parts: SceneObject[], selection: string[], joints: Joint[] = [], options: TwoPlateJointOptions = {},
) => previewTwoPlateJoint(parts, selection, joints, {
  holes: { base: bore('base'), moving: bore('moving') }, ...options,
});

const input = (bodyParts: SceneObject[], bodyJoints: Joint[]) => ({
  project: null,
  members: [],
  bodyParts,
  bodyJoints,
  parts: [],
  customMaterials: [],
});

function meshVolume(geometry: THREE.BufferGeometry): number {
  const positions = geometry.getAttribute('position');
  const index = geometry.index;
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  const c = new THREE.Vector3();
  let sixTimesVolume = 0;
  const count = index?.count ?? positions.count;
  for (let offset = 0; offset < count; offset += 3) {
    const ia = index ? index.getX(offset) : offset;
    const ib = index ? index.getX(offset + 1) : offset + 1;
    const ic = index ? index.getX(offset + 2) : offset + 2;
    a.fromBufferAttribute(positions, ia);
    b.fromBufferAttribute(positions, ib);
    c.fromBufferAttribute(positions, ic);
    sixTimesVolume += a.dot(b.clone().cross(c));
  }
  return Math.abs(sixTimesVolume / 6);
}

describe('first two-plate bolted mate', () => {
  it('previews the 6 mm plates, aligns face and hole ports and reports the remaining spin', () => {
    const base = plate('plate-A', { x: 0, y: 0, z: 0 });
    const moving = plate('plate-B', { x: 12, y: 20, z: -8 });
    const before = JSON.stringify([base, moving]);
    const preview = previewCentered([base, moving], ['plate-A', 'plate-B']);

    expect(preview.canCommit).toBe(true);
    expect(preview.issues).toEqual([]);
    expect(preview.metrics).toMatchObject({
      faceGapBeforeMm: 14,
      faceGapAfterMm: 0,
      centerOffsetBeforeMm: Math.hypot(12, 8),
      centerOffsetAfterMm: 0,
      faceNormalAngleAfterRad: 0,
      holeAxisAngleAfterRad: 0,
      constraintRows: 5,
      estimatedRank: 5,
      remainingDofBefore: 6,
      remainingDofAfter: 1,
      remainingDof: 1,
    });
    expect(preview.movingPositionMm).toEqual({ x: 0, y: 6, z: 0 });
    expect(preview.joint?.occurrences.map(occurrence => occurrence.role)).toEqual([
      'base-plate', 'moving-plate', 'bolt', 'washer', 'nut',
    ]);
    expect(new Set(preview.joint?.occurrences.map(occurrence => occurrence.occurrenceId)).size).toBe(5);
    expect(preview.joint?.occurrences[2].dimensionsMm.lengthMm).toBe(22);
    expect(preview.diagnostics.some(diagnostic => diagnostic.includes('leaves 1.90 mm beyond the nut'))).toBe(true);
    expect(JSON.stringify([base, moving])).toBe(before);
  });

  it('refuses metre-tagged parts instead of silently treating them as millimetres', () => {
    const base = { ...plate('plate-A', { x: 0, y: 0, z: 0 }), lengthUnit: 'm' as const };
    const moving = plate('plate-B', { x: 0, y: 10, z: 0 });
    const preview = previewCentered([base, moving], ['plate-A', 'plate-B']);
    expect(preview.canCommit).toBe(false);
    expect(preview.issues.map(issue => issue.code)).toContain('E_UNSUPPORTED_LENGTH_UNIT');
  });

  it('reverses the complete directed axis without making the mating ports inconsistent', () => {
    const base = plate('plate-A', { x: 0, y: 0, z: 0 });
    const moving = plate('plate-B', { x: 8, y: -20, z: 3 });
    const preview = previewCentered([base, moving], ['plate-A', 'plate-B'], [], {
      reverseAssemblyAxis: true,
    });

    expect(preview.canCommit).toBe(true);
    expect(preview.movingPositionMm).toEqual({ x: 0, y: -6, z: 0 });
    expect(preview.joint?.ports.baseHole.axis).toEqual({ x: 0, y: -1, z: 0 });
    expect(preview.joint?.ports.movingHole.axis).toEqual({ x: 0, y: -1, z: 0 });
    expect(preview.joint?.ports.baseFace.axis).toEqual({ x: 0, y: -1, z: 0 });
    expect(preview.joint?.ports.movingFace.axis).toEqual({ x: 0, y: 1, z: 0 });
    expect(preview.metrics?.faceGapAfterMm).toBeCloseTo(0, 12);
  });

  it('rejects wrong-handed nuts, inconsistent axes, duplicate mates and missing references before commit', () => {
    const base = plate('plate-A', { x: 0, y: 0, z: 0 });
    const moving = plate('plate-B', { x: 0, y: 10, z: 0 });

    const wrongHand = previewCentered([base, moving], ['plate-A', 'plate-B'], [], { nutHand: 'left' });
    expect(wrongHand.canCommit).toBe(false);
    expect(wrongHand.joint).toBeNull();
    expect(wrongHand.issues.map(issue => issue.code)).toContain('E_THREAD_HAND_MISMATCH');

    const turnedPlate = plate('plate-B', { x: 0, y: 10, z: 0 }, { x: 6, y: 100, z: 60 });
    const mismatchedAxis = previewCentered([base, turnedPlate], ['plate-A', 'plate-B']);
    expect(mismatchedAxis.canCommit).toBe(false);
    expect(mismatchedAxis.issues.map(issue => issue.code)).toContain('E_MATE_DIRECTION_INCONSISTENT');

    const committed = previewCentered([base, moving], ['plate-A', 'plate-B']).joint!;
    const duplicate = previewCentered([base, moving], ['plate-A', 'plate-B'], [committed]);
    expect(duplicate.canCommit).toBe(false);
    expect(duplicate.issues.map(issue => issue.code)).toContain('E_DUPLICATE_MATE');

    const dangling: Joint = {
      id: 'legacy-mate', partAId: 'plate-A', partBId: 'deleted-part', type: 'bolt',
      position: { x: 0, y: 0, z: 0 }, size: 8,
    };
    const missingReference = previewCentered([base, moving], ['plate-A', 'plate-B'], [dangling]);
    expect(missingReference.canCommit).toBe(false);
    expect(missingReference.issues.some(issue => issue.code === 'E_MISSING_PART_REFERENCE'
      && issue.message.includes('deleted-part'))).toBe(true);
  });

  it('rejects an inconsistent persisted port direction before a mate can be committed', () => {
    const invalid = validateTwoPlateMateDirections({
      baseFaceNormal: { x: 0, y: 1, z: 0 },
      movingFaceNormal: { x: 0, y: -1, z: 0 },
      baseHoleAxis: { x: 0, y: 1, z: 0 },
      movingHoleAxis: { x: 0, y: 1, z: 0 },
    });
    expect(invalid).toEqual([]);

    const reversedOnlyOneHole = validateTwoPlateMateDirections({
      baseFaceNormal: { x: 0, y: 1, z: 0 },
      movingFaceNormal: { x: 0, y: -1, z: 0 },
      baseHoleAxis: { x: 0, y: 1, z: 0 },
      movingHoleAxis: { x: 0, y: -1, z: 0 },
    });
    expect(reversedOnlyOneHole.map(issue => issue.code)).toContain('E_MATE_DIRECTION_INCONSISTENT');
  });

  it('cuts a centered Ø9 mm opening from the visual plate solid and preserves the bounds', () => {
    const testCases: Array<{ size: SceneObject['size']; expected: THREE.Vector3 }> = [
      { size: { x: 100, y: 6, z: 60 }, expected: new THREE.Vector3(100, 6, 60) },
      { size: { x: 6, y: 100, z: 60 }, expected: new THREE.Vector3(6, 100, 60) },
      { size: { x: 100, y: 60, z: 6 }, expected: new THREE.Vector3(100, 60, 6) },
    ];
    for (const { size, expected } of testCases) {
      const geometry = createPerforatedPlateGeometry(plate(`hole-${size.x}-${size.y}-${size.z}`, { x: 0, y: 0, z: 0 }, size), bore("plate"));
      geometry.computeBoundingBox();
      expect(geometry.boundingBox!.getSize(new THREE.Vector3()).distanceTo(expected)).toBeLessThan(1e-9);
      const expectedVolume = size.x * size.y * size.z - Math.PI * (9 / 2) ** 2 * Math.min(size.x, size.y, size.z);
      expect(meshVolume(geometry)).toBeCloseTo(expectedVolume, 0);
      geometry.dispose();
    }
  });

  it('reopens the valid test-tree fixture and refuses each intentionally incompatible fixture', () => {
    const fixtures = path.resolve(process.cwd(), 'tests/fixtures/assembly/5.002');
    const read = (name: string) => readFileSync(path.join(fixtures, name), 'utf8');
    const valid = decodeProjectFile(read('two_plate_valid.v1.json'));
    expect(valid.bodyParts.map(part => part.id)).toEqual(['plate-A', 'plate-B']);
    expect(valid.bodyJoints).toHaveLength(1);
    expect(isTwoPlateJoint(valid.bodyJoints[0])).toBe(true);

    expect(() => decodeProjectFile(read('two_plate_incompatible_wrong_hand.v1.json')))
      .toThrow(/E_THREAD_HAND_MISMATCH/);
    expect(() => decodeProjectFile(read('two_plate_incompatible_direction.v1.json')))
      .toThrow(/E_MATE_DIRECTION_INCONSISTENT/);
    expect(() => decodeProjectFile(read('two_plate_incompatible_missing_part.v1.json')))
      .toThrow(/references missing part "plate-B"/);
  });

  it('rejects an intentionally incompatible saved assembly before restore or overwrite', () => {
    const base = plate('plate-A', { x: 0, y: 0, z: 0 });
    const moving = plate('plate-B', { x: 0, y: 12, z: 0 });
    const joint = previewCentered([base, moving], ['plate-A', 'plate-B']).joint!;
    const goodRaw = encodeProjectFile(input([base, moving], [joint]));
    const malformed = JSON.parse(goodRaw);
    malformed.bodyJoints[0].hardware.nut.hand = 'left';
    const incompatibleRaw = JSON.stringify(malformed);
    localStorage.clear();
    localStorage.setItem('szm_forge_project_v1', goodRaw);

    expect(() => decodeProjectFile(incompatibleRaw)).toThrow(/E_THREAD_HAND_MISMATCH/);
    const wrongHandJoint = {
      ...joint,
      hardware: { ...joint.hardware, nut: { ...joint.hardware.nut, hand: 'left' as const } },
    } as TwoPlateJoint;
    const save = persistProject(input([base, moving], [wrongHandJoint]));
    expect(save.ok).toBe(false);
    expect(save.error).toMatch(/E_THREAD_HAND_MISMATCH/);
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(goodRaw);

    malformed.bodyJoints[0].hardware.nut.hand = 'right';
    malformed.bodyJoints[0].ports.movingHole.axis.y *= -1;
    expect(() => decodeProjectFile(JSON.stringify(malformed))).toThrow(/E_MATE_DIRECTION_INCONSISTENT/);

    const shortBolt = JSON.parse(goodRaw);
    shortBolt.bodyJoints[0].hardware.bolt.lengthMm = 20;
    expect(() => decodeProjectFile(JSON.stringify(shortBolt))).toThrow(/E_BOLT_LENGTH_INCOMPATIBLE/);
  });

  it('saves and reopens valid and reversed-axis assemblies without identity or pose drift', () => {
    const base = plate('plate-A', { x: 0, y: 0, z: 0 });
    const moving = plate('plate-B', { x: 10, y: 30, z: 5 });
    const preview = previewCentered([base, moving], ['plate-A', 'plate-B']);
    expect(preview.canCommit).toBe(true);
    const joint = preview.joint as TwoPlateJoint;
    const raw = encodeProjectFile(input([base, moving], [joint]));
    const reopened = decodeProjectFile(raw);
    const restoredJoint = reopened.bodyJoints[0];

    expect(restoredJoint.id).toBe(joint.id);
    expect(restoredJoint.partAId).toBe('plate-A');
    expect(restoredJoint.partBId).toBe('plate-B');
    expect(restoredJoint).toEqual(joint);
    expect(isTwoPlateJoint(restoredJoint)).toBe(true);
    expect((restoredJoint as TwoPlateJoint).committedPositionsMm.moving).toEqual(joint.committedPositionsMm.moving);
    expect((restoredJoint as TwoPlateJoint).occurrences.map(occurrence => occurrence.occurrenceId))
      .toEqual(joint.occurrences.map(occurrence => occurrence.occurrenceId));

    const reversed = previewCentered([base, moving], ['plate-A', 'plate-B'], [], {
      reverseAssemblyAxis: true,
    });
    expect(reversed.canCommit).toBe(true);
    const reversedJoint = reversed.joint as TwoPlateJoint;
    const reopenedReversed = decodeProjectFile(encodeProjectFile(input([base, moving], [reversedJoint]))).bodyJoints[0];
    expect(reopenedReversed).toEqual(reversedJoint);
    expect((reopenedReversed as TwoPlateJoint).ports.baseHole.axis).toEqual({ x: 0, y: -1, z: 0 });
    expect((reopenedReversed as TwoPlateJoint).ports.baseFace.localOriginMm).toEqual({ x: 0, y: -3, z: 0 });
    expect((reopenedReversed as TwoPlateJoint).ports.baseFace.occurrenceId)
      .toBe(reversedJoint.occurrences[0].occurrenceId);
  });
});

it('requires authored bores instead of inventing holes in two blank plates', () => {
  const base = plate('A', { x: 0, y: 0, z: 0 });
  const moving = plate('B', { x: 0, y: 0, z: 20 });
  const result = previewTwoPlateJoint([base, moving], ['A', 'B']);
  expect(result.canCommit).toBe(false);
  expect(result.issues.map(issue => issue.code)).toContain('E_MISSING_DRILL_REFERENCE');
});

it('uses the same transformed bore in the mesh, solved plate, hardware and saved ports', () => {
  const base = plate('A', { x: 20, y: 30, z: 5 }, { x: 100, y: 60, z: 6 });
  const moving = plate('B', { x: 10, y: 10, z: 30 }, { x: 100, y: 60, z: 6 });
  const holes = { base: bore('base', 12, 90), moving: bore('moving', -4) };
  const result = previewTwoPlateJoint([base, moving], ['A', 'B'], [], { holes });
  expect(result.canCommit).toBe(true);
  const mate = result.joint!;
  expect(mate.committedPositionsMm.base).toEqual(base.position);
  expect(mate.committedPositionsMm.moving.x).toBeCloseTo(24, 8);
  expect(mate.committedPositionsMm.moving.y).toBeCloseTo(42, 8);
  expect(mate.committedPositionsMm.moving.z).toBeCloseTo(11, 8);
  expect(mate.mateDiagnosis.centerOffsetAfterMm).toBeLessThan(0.01);
  expect(mate.mateDiagnosis.remainingDof).toBe(1);
  expect(mate.position.z).toBe(8);
  for (const item of mate.occurrences.slice(2)) {
    expect(item.pose.positionMm.x).toBeCloseTo(20, 8);
    expect(item.pose.positionMm.y).toBeCloseTo(42, 8);
  }
  const geometry = createPerforatedPlateGeometry(base, holes.base);
  const pos = geometry.getAttribute('position');
  let wallVertices = 0;
  for (let i = 0; i < pos.count; i++) {
    if (Math.abs(pos.getX(i)) > 25 || Math.abs(pos.getY(i)) > 40) continue;
    expect(Math.hypot(pos.getX(i), pos.getY(i) - 12)).toBeCloseTo(4.5, 4);
    wallVertices++;
  }
  expect(wallVertices).toBeGreaterThan(50);
  geometry.dispose();
  const restored = decodeProjectFile(encodeProjectFile(input([base, moving], [mate])));
  expect(restored.bodyJoints[0]).toEqual(mate);
  const shifted = { ...holes, base: { ...holes.base, revision: 4, xMm: 15 } };
  const changed = previewTwoPlateJoint([base, moving], ['A', 'B'], [], { holes: shifted });
  expect(changed.joint?.position.y).toBeCloseTo(45, 8);
  expect(changed.joint?.ports.baseHole.occurrenceId).toBe(mate.ports.baseHole.occurrenceId);
  expect(mate.position.y).toBeCloseTo(42, 8);
});

it('rejects offsets through the edge, an incompatible feature, and nonfinite rotation', () => {
  const parts = [plate('A', { x: 0, y: 0, z: 0 }), plate('B', { x: 0, y: 0, z: 10 })];
  for (const change of [{ xMm: 46 }, { diameterMm: 8 }, { spinDeg: NaN }, { revision: 0 }, { datumId: '' }]) {
    const holes = { base: { ...bore('base'), ...change }, moving: bore('moving') };
    expect(previewTwoPlateJoint(parts, ['A', 'B'], [], { holes }).canCommit).toBe(false);
  }
});
