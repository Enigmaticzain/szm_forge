import * as THREE from 'three';
import { describe, expect, it } from 'vitest';
import {
  PARAMETRIC_DEFINITIONS,
  defaultParametricConfig,
  isParametricConfig,
  parametricEnvelope,
  validateParametricConfig,
  type ParametricConfig,
} from './parametricComponents';
import { createParametricGeometry, geometryVolumeMm3, parametricMassKg } from './parametricGeometry';
import { generateParametricPart, regenerateParametricObject } from './parametricScene';

function expectUsableMesh(config: ParametricConfig) {
  expect(validateParametricConfig(config), JSON.stringify(config)).toEqual([]);
  const geometry = createParametricGeometry(config);
  try {
    const position = geometry.getAttribute('position');
    expect(position.count).toBeGreaterThan(20);
    expect(Array.from(position.array).every(Number.isFinite)).toBe(true);
    geometry.computeBoundingBox();
    const box = geometry.boundingBox!;
    const size = box.getSize(new THREE.Vector3());
    const expected = parametricEnvelope(config);
    expect(size.x).toBeCloseTo(expected.x, 0);
    expect(size.y).toBeCloseTo(expected.y, 0);
    expect(size.z).toBeCloseTo(expected.z, 0);
    expect(box.min.y).toBeCloseTo(0, 5);
    expect(geometryVolumeMm3(geometry)).toBeGreaterThan(0);
    expect(parametricMassKg(config, geometry)).toBeGreaterThan(0);
    return geometry;
  } finally {
    geometry.dispose();
  }
}

describe('parametric mechanical geometry', () => {
  it.each(PARAMETRIC_DEFINITIONS.map(definition => definition.kind))('generates a finite, editable %s mesh', kind => {
    expectUsableMesh(defaultParametricConfig(kind));
  });

  it('accepts every declared metric and standard preset', () => {
    for (const definition of PARAMETRIC_DEFINITIONS) {
      for (const preset of definition.presets ?? []) {
        const config = { kind: definition.kind, values: { ...defaultParametricConfig(definition.kind).values, ...preset.values } };
        expect(validateParametricConfig(config), `${definition.kind} ${preset.id}`).toEqual([]);
        expect(isParametricConfig(config)).toBe(true);
      }
    }
  });

  it('generates usable geometry for every declared preset', () => {
    for (const definition of PARAMETRIC_DEFINITIONS) {
      for (const preset of definition.presets ?? []) {
        const config = { kind: definition.kind, values: { ...defaultParametricConfig(definition.kind).values, ...preset.values } };
        expectUsableMesh(config);
      }
    }
  });

  it('regenerates real dimensions rather than scaling a fixed mesh', () => {
    const original = defaultParametricConfig('hex-bolt');
    const longer = { ...original, values: { ...original.values, length: 60 } };
    const a = expectUsableMesh(original);
    const b = expectUsableMesh(longer);
    expect(b.boundingBox!.max.y - b.boundingBox!.min.y).toBeCloseTo(
      (a.boundingBox!.max.y - a.boundingBox!.min.y) + 30, 4,
    );
  });

  it('changes mesh topology when the visual thread is disabled', () => {
    const config = defaultParametricConfig('socket-head-screw');
    const threaded = expectUsableMesh(config);
    const smooth = expectUsableMesh({ ...config, values: { ...config.values, threadVisible: false } });
    expect(threaded.getAttribute('position').count).toBeGreaterThan(smooth.getAttribute('position').count);
  });

  it('cuts a real socket and shaft keyway with CSG', () => {
    const screw = defaultParametricConfig('socket-head-screw');
    const withSocket = expectUsableMesh(screw);
    const noSocket = expectUsableMesh({ ...screw, values: { ...screw.values, socketAcrossFlats: 1.5, socketDepth: 0.5 } });
    expect(geometryVolumeMm3(withSocket)).toBeLessThan(geometryVolumeMm3(noSocket));

    const shaft = defaultParametricConfig('shaft');
    const keyway = expectUsableMesh(shaft);
    const plain = expectUsableMesh({ ...shaft, values: { ...shaft.values, keyway: false } });
    expect(geometryVolumeMm3(keyway)).toBeLessThan(geometryVolumeMm3(plain));
  });

  it('rejects impossible dimensions and malformed recipes', () => {
    const washer = defaultParametricConfig('washer');
    expect(validateParametricConfig({ ...washer, values: { ...washer.values, innerDiameter: 20 } }))
      .toContain('Inside diameter must be smaller than outside diameter.');
    const shaft = defaultParametricConfig('shaft');
    expect(validateParametricConfig({ ...shaft, values: { ...shaft.values, stepLength: 120 } }))
      .toContain('Step length must be shorter than the overall shaft length.');
    const flange = defaultParametricConfig('flange');
    expect(validateParametricConfig({ ...flange, values: { ...flange.values, boltCircleDiameter: 78 } })).not.toEqual([]);
    expect(isParametricConfig({ kind: 'unknown', values: {} })).toBe(false);
    expect(isParametricConfig({ kind: 'hex-bolt', values: { diameter: 'M6' } })).toBe(false);
    expect(() => createParametricGeometry({ ...washer, values: { ...washer.values, outerDiameter: 1 } })).toThrow();
  });

  it('creates and updates scene objects while preserving placement', () => {
    const config = defaultParametricConfig('washer');
    const { object } = generateParametricPart(config, [{ position: { x: 50, y: 0, z: 0 }, size: { x: 100, y: 5, z: 20 } }]);
    expect(object.position.x).toBeGreaterThan(100);
    expect(object.parametric).toEqual(config);
    expect(object.customGeometry!.userData.isPreScaled).not.toBe(true);
    const updatedConfig = { ...config, values: { ...config.values, outerDiameter: 20 } };
    const updated = regenerateParametricObject(object, updatedConfig);
    expect(updated.position).toEqual(object.position);
    expect(updated.parametric).toEqual(updatedConfig);
    expect(updated.size.x).toBeCloseTo(20, 5);
    expect(() => regenerateParametricObject(object, defaultParametricConfig('shaft'))).toThrow(/cannot change/);
    object.customGeometry!.dispose();
    updated.customGeometry!.dispose();
  });
});
