import { describe, expect, it } from 'vitest';
import { decodeProjectFile, encodeProjectFile, type PersistInput } from './projectPersistence';
import { defaultParametricConfig } from '../components/library/parametricComponents';
import { generateParametricPart } from '../components/library/parametricScene';
import { geometryVolumeMm3 } from '../components/library/parametricGeometry';

function inputWithPart() {
  const { object } = generateParametricPart(defaultParametricConfig('socket-head-screw'));
  object.position = { x: 125, y: 4, z: -30 };
  object.materialId = 'steel';
  const input: PersistInput = {
    project: null,
    members: [],
    bodyParts: [object],
    bodyJoints: [],
    parts: [],
    customMaterials: [],
  };
  return { input, object };
}

describe('parametric project persistence', () => {
  it('stores the compact recipe and regenerates the exact mesh on reload', () => {
    const { input, object } = inputWithPart();
    const raw = encodeProjectFile(input);
    const saved = JSON.parse(raw);
    expect(saved.bodyParts[0].parametric).toEqual(object.parametric);
    expect(saved.bodyParts[0].customGeometryJson).toBeUndefined();
    expect(raw.length).toBeLessThan(10000);

    const restored = decodeProjectFile(raw).bodyParts[0];
    expect(restored.parametric).toEqual(object.parametric);
    expect(restored.position).toEqual(object.position);
    expect(restored.materialId).toBe('steel');
    expect(restored.customGeometry).toBeInstanceOf(Object);
    expect(geometryVolumeMm3(restored.customGeometry!)).toBeCloseTo(geometryVolumeMm3(object.customGeometry!), 3);
    expect(restored.size).toEqual(object.size);
    object.customGeometry!.dispose();
    restored.customGeometry!.dispose();
  });

  it('rejects a malformed saved recipe instead of silently substituting geometry', () => {
    const { input } = inputWithPart();
    const saved = JSON.parse(encodeProjectFile(input));
    saved.bodyParts[0].parametric.values.socketDepth = 999;
    expect(() => decodeProjectFile(JSON.stringify(saved))).toThrow(/Invalid project record/);
    input.bodyParts[0].customGeometry!.dispose();
  });
});
