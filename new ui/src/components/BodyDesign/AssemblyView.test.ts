import { describe, expect, it } from 'vitest';
import { undoLastTwoPlateMate } from './AssemblyView';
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
