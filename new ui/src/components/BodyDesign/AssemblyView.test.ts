import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import {
  applyPortSnapPose, commitPortSnapJoint, datumPortsForPart, makePortSnapJoint,
  popLastPortSnap, previewPortSnap, undoLastPortSnap, undoLastTwoPlateMate,
  type DatumPort, type PortSnapFitInput, type PortSnapOccurrence,
} from './AssemblyView';
import { previewTwoPlateJoint } from './InteractiveAssemblyEditor';
import type { SceneObject } from './InteractivePartEditor';
import type { Joint } from './BodyDesignLayout';

const plate = (id: string, position: SceneObject['position']): SceneObject => ({
  id, name: id, type: 'plate', lengthUnit: 'mm', position, size: { x: 100, y: 6, z: 60 }, bendAngle: 0,
});
const genericJoint = (id: string): Joint => ({
  id, partAId: 'plate-A', partBId: 'plate-B', type: 'hinge', size: 8,
  position: { x: 0, y: 0, z: 0 },
});

describe('two-plate mate undo', () => {
  it('removes only the last two-plate transaction and leaves other joints intact', () => {
    const base = plate('plate-A', { x: 0, y: 0, z: 0 });
    const moving = plate('plate-B', { x: 0, y: 10, z: 0 });
    const hole = {
      documentId: 'plate', revision: 1, featureId: 'drill#1', datumId: 'stock',
      widthMm: 100, heightMm: 60, thicknessMm: 6, xMm: 12, yMm: 0, diameterMm: 9, spinDeg: 0,
    };
    const mate = previewTwoPlateJoint([base, moving], ['plate-A', 'plate-B'], [], {
      holes: { base: hole, moving: { ...hole, xMm: 0, documentId: 'plate2' } },
    }).joint!;
    expect(mate.committedPositionsMm.moving.x).toBe(12);
    expect(moving.position.x).toBe(0);
    const before = [genericJoint('legacy-1'), mate, genericJoint('legacy-2')];

    expect(undoLastTwoPlateMate(before)).toEqual([before[0], before[2]]);
    expect(before).toHaveLength(3);
  });

  it('is a no-op when no committed two-plate transaction exists', () => {
    const joints = [genericJoint('legacy')];
    expect(undoLastTwoPlateMate(joints)).toEqual(joints);
    expect(undoLastTwoPlateMate([])).toEqual([]);
  });
});

const cylinder = (id: string, position: SceneObject['position']): SceneObject => ({
  id, name: id, type: 'cylinder', lengthUnit: 'mm', position, size: { x: 20, y: 30, z: 20 }, bendAngle: 0,
});
const quat = (x: number, y: number, z: number) => {
  const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(x, y, z));
  return { x: q.x, y: q.y, z: q.z, w: q.w };
};
const borePort: DatumPort = {
  portId: 'bore', kind: 'bore',
  localOriginMm: { x: 0, y: 2, z: 5 }, localAxis: { x: 0, y: 0, z: 1 }, localRef: { x: 1, y: 0, z: 0 },
};
const shaftPort: DatumPort = {
  portId: 'shaft', kind: 'shaft',
  localOriginMm: { x: 0, y: 0, z: -10 }, localAxis: { x: 0, y: 0, z: 1 }, localRef: { x: 1, y: 0, z: 0 },
};
const rotatedBase: PortSnapOccurrence = {
  partId: 'bearing', port: borePort,
  positionMm: { x: 120, y: -40, z: 80 }, quaternion: quat(0.4, -0.7, 1.1),
};
const authoredMoving: PortSnapOccurrence = {
  partId: 'shaft', port: shaftPort,
  positionMm: { x: 0, y: 0, z: 0 }, quaternion: quat(-0.9, 0.2, 0.3),
};
const clearanceFit: PortSnapFitInput = {
  boreMinMm: 20.000, boreMaxMm: 20.020, shaftMinMm: 19.970, shaftMaxMm: 19.990,
};

describe('port snap preview (15.003)', () => {
  it('snaps a shaft into a rotated/translated bearing within 1 um and 0.01 deg', () => {
    const preview = previewPortSnap(rotatedBase, authoredMoving, clearanceFit);
    expect(preview.canCommit).toBe(true);
    expect(preview.fitCode).toBe('N_FIT_CLEARANCE');
    expect(preview.minClearanceUm).toBeCloseTo(10, 6);
    expect(preview.maxClearanceUm).toBeCloseTo(50, 6);
    expect(preview.residualOriginMm).toBeLessThanOrEqual(0.001);
    expect(preview.residualAxisDeg).toBeLessThanOrEqual(0.01);
    expect(preview.axisDotAfter).toBeLessThan(-0.999999);

    // Independent recomputation of the engaged frames.
    const baseQ = new THREE.Quaternion().setFromEuler(new THREE.Euler(0.4, -0.7, 1.1));
    const baseOriginW = new THREE.Vector3(120, -40, 80)
      .add(new THREE.Vector3(0, 2, 5).applyQuaternion(baseQ));
    const snappedQ = new THREE.Quaternion(
      preview.snappedPose.quaternion.x, preview.snappedPose.quaternion.y,
      preview.snappedPose.quaternion.z, preview.snappedPose.quaternion.w);
    const snappedOriginW = new THREE.Vector3(
      preview.snappedPose.positionMm.x, preview.snappedPose.positionMm.y, preview.snappedPose.positionMm.z)
      .add(new THREE.Vector3(0, 0, -10).applyQuaternion(snappedQ));
    expect(snappedOriginW.distanceTo(baseOriginW)).toBeLessThanOrEqual(0.001);
    const baseAxisW = new THREE.Vector3(0, 0, 1).applyQuaternion(baseQ);
    const snappedAxisW = new THREE.Vector3(0, 0, 1).applyQuaternion(snappedQ);
    expect(snappedAxisW.dot(baseAxisW)).toBeLessThan(-0.999999);
    const baseRefW = new THREE.Vector3(1, 0, 0).applyQuaternion(baseQ);
    const snappedRefW = new THREE.Vector3(1, 0, 0).applyQuaternion(snappedQ);
    expect(snappedRefW.dot(baseRefW)).toBeGreaterThan(1 - 1e-9);
    expect(preview.deltaTranslationMm).toBeGreaterThan(1);
    expect(preview.deltaRotationDeg).toBeGreaterThan(1);
    // The base occurrence is untouched by the preview.
    expect(rotatedBase.positionMm).toEqual({ x: 120, y: -40, z: 80 });
  });

  it('blocks an oversized journal by name and mutates no joint', () => {
    const oversized: PortSnapFitInput = {
      boreMinMm: 20.000, boreMaxMm: 20.020, shaftMinMm: 20.030, shaftMaxMm: 20.050,
    };
    const preview = previewPortSnap(rotatedBase, authoredMoving, oversized);
    expect(preview.canCommit).toBe(false);
    expect(preview.needsAcknowledgement).toBe(false);
    expect(preview.fitCode).toBe('E_FIT_INTERFERENCE');
    expect(preview.issues.some(issue => issue.code === 'E_FIT_INTERFERENCE')).toBe(true);
    expect(preview.issues[0].message).toContain('presses by at least 10 um');

    const joints: Joint[] = [];
    const joint = makePortSnapJoint(preview, oversized, true);
    expect(joint).toBeNull();
    expect(commitPortSnapJoint(joints, joint)).toEqual(joints);
    expect(joints).toHaveLength(0);
  });

  it('requires acknowledgement for a transition fit', () => {
    const transition: PortSnapFitInput = {
      boreMinMm: 20.000, boreMaxMm: 20.020, shaftMinMm: 19.990, shaftMaxMm: 20.005,
    };
    const preview = previewPortSnap(rotatedBase, authoredMoving, transition);
    expect(preview.canCommit).toBe(false);
    expect(preview.needsAcknowledgement).toBe(true);
    expect(preview.fitCode).toBe('W_FIT_TRANSITION');
    expect(makePortSnapJoint(preview, transition, false)).toBeNull();
    expect(makePortSnapJoint(preview, transition, true)?.fit.code).toBe('W_FIT_TRANSITION');
  });

  it('round-trips two poses through commit, undo and redo', () => {
    const parts = [
      cylinder('bearing', { x: 120, y: -40, z: 80 }),
      cylinder('shaft', { x: 0, y: 0, z: 0 }),
    ];
    const preview = previewPortSnap(rotatedBase, authoredMoving, clearanceFit);
    const joint = makePortSnapJoint(preview, clearanceFit, false)!;
    expect(joint).not.toBeNull();
    const committed = commitPortSnapJoint([], joint);
    expect(committed).toHaveLength(1);
    expect(commitPortSnapJoint(committed, joint)).toHaveLength(1);

    const snappedParts = applyPortSnapPose(parts, joint, true);
    expect(snappedParts[1].position).toEqual(joint.snappedPose.positionMm);
    expect(snappedParts[0].position).toEqual({ x: 120, y: -40, z: 80 });
    expect(parts[1].position).toEqual({ x: 0, y: 0, z: 0 });

    const { joints: undone, removed } = popLastPortSnap(committed);
    expect(removed?.id).toBe(joint.id);
    expect(undone).toEqual([]);
    const restoredParts = applyPortSnapPose(snappedParts, joint, false);
    expect(restoredParts[1].position).toEqual({ x: 0, y: 0, z: 0 });

    expect(commitPortSnapJoint(undone, removed)).toEqual(committed);
    expect(undoLastPortSnap(committed)).toEqual([]);
    expect(undoLastPortSnap([])).toEqual([]);
  });

  it('exposes datum ports only for cylinder parts', () => {
    expect(datumPortsForPart(cylinder('c', { x: 0, y: 0, z: 0 })).map(port => port.portId))
      .toEqual(['shaft', 'bore']);
    expect(datumPortsForPart(plate('p', { x: 0, y: 0, z: 0 }))).toEqual([]);
  });
});
