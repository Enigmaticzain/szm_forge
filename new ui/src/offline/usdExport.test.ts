// @vitest-environment node
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { geometryToMeshArrays, sanitizePrimName, sceneToUsda } from './usdExport';
import { decodeProjectFile, encodeProjectFile } from './projectPersistence';
import { parseStepBytes } from './stepImport';
import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';

function makeBox(id = 'b1', name = 'Bracket A'): SceneObject {
  return {
    id, name, type: 'box',
    position: { x: 0.5, y: 0, z: -0.25 },
    size: { x: 0.2, y: 0.1, z: 0.05 },
  };
}

describe('sanitizePrimName', () => {
  it('produces legal USD identifiers', () => {
    const used = new Set<string>();
    expect(sanitizePrimName('Sketch Extrusion 1', 'x', used)).toBe('Sketch_Extrusion_1');
    expect(sanitizePrimName('42nd part', 'x', used)).toBe('_42nd_part');
    expect(sanitizePrimName('!!!', 'fallback', used)).toBe('fallback');
  });
  it('dedupes collisions', () => {
    const used = new Set<string>();
    sanitizePrimName('Hub', 'x', used);
    expect(sanitizePrimName('Hub', 'x', used)).toBe('Hub_2');
  });
});

describe('geometryToMeshArrays', () => {
  it('keeps indexed meshes compact (positions shared)', () => {
    const box = new THREE.BoxGeometry(1, 1, 1); // indexed: 24 verts, 36 idx
    const m = geometryToMeshArrays(box);
    expect(m.positions.length).toBe(24 * 3);
    expect(m.indices.length).toBe(36);
    expect(m.normals).not.toBeNull();
    expect(m.extentMax[0]).toBeCloseTo(0.5);
  });
  it('expands non-indexed geometry to sequential indices', () => {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([0,0,0, 1,0,0, 0,1,0]), 3));
    const m = geometryToMeshArrays(g);
    expect(Array.from(m.indices)).toEqual([0, 1, 2]);
  });
  it('throws on empty geometry', () => {
    expect(() => geometryToMeshArrays(new THREE.BufferGeometry())).toThrow(/no vertices/i);
  });
});

describe('sceneToUsda', () => {
  it('writes a complete USDA: header, xform translate, mesh arrays, extent', () => {
    const { usda, partCount, triangleCount, fileName } = sceneToUsda([makeBox()], { projectName: 'My Rig' });
    expect(fileName).toBe('my_rig.usda');
    expect(partCount).toBe(1);
    expect(triangleCount).toBe(12); // closed box = 12 triangles
    expect(usda.startsWith('#usda 1.0')).toBe(true);
    expect(usda).toContain('def Xform "Scene"');
    expect(usda).toContain('def Xform "Bracket_A"');
    expect(usda).toContain('float3 xformOp:translate = (0.5, 0, -0.25)');
    expect(usda).toContain('def Mesh "Geom"');
    expect(usda).toContain('int[] faceVertexCounts = [3');
    expect(usda).toContain('point3f[] points = [');
    expect(usda).toContain('normal3f[] normals = [');
    expect(usda).toContain('float3[] extent =');
    expect(usda).toContain('metersPerUnit = 1');
  });

  it('bends export unbent and SAY SO in warnings', () => {
    const bent = { ...makeBox('b2', 'Plate B'), type: 'plate' as const, bendAngle: 1.2 };
    const result = sceneToUsda([bent]);
    expect(result.warnings.some(w => /unbent/i.test(w))).toBe(true);
  });

  it('exports custom imported geometry verbatim (STEP round-trip mesh)', () => {
    const custom: SceneObject = {
      id: 's1', name: 'STEP solid', type: 'custom',
      position: { x: 0, y: 0, z: 0 },
      size: { x: 0.1, y: 0.1, z: 0.1 },
      customGeometry: new THREE.BoxGeometry(0.1, 0.1, 0.1),
    };
    const { usda, triangleCount } = sceneToUsda([custom]);
    expect(triangleCount).toBe(12);
    expect(usda).toContain('def Xform "STEP_solid"');
    expect(usda).toContain('float3[] extent = [(-0.05, -0.05, -0.05), (0.05, 0.05, 0.05)]');
  });

  it('keeps a real 10 mm STEP control at 0.010 m through project save/reopen and USD export', async () => {
    const fixture = join(
      __dirname,
      '../../node_modules/occt-import-js/test/testfiles/cube-10x10mm/Cube 10x10.stp',
    );
    const imported = await parseStepBytes(new Uint8Array(readFileSync(fixture)), 'Cube 10x10');
    expect(imported.parts).toHaveLength(1);

    const geometry = imported.parts[0].geometry;
    geometry.computeBoundingBox();
    const bounds = geometry.boundingBox!;
    const control: SceneObject = {
      id: 'control-10mm', name: 'Imported 10 mm control', type: 'custom', lengthUnit: 'm',
      position: { x: 0, y: 0, z: 0 },
      size: {
        x: bounds.max.x - bounds.min.x,
        y: bounds.max.y - bounds.min.y,
        z: bounds.max.z - bounds.min.z,
      },
      customGeometry: geometry,
    };
    const manual: SceneObject = {
      id: 'manual-100mm', name: 'Manual 100 mm block', type: 'box', lengthUnit: 'mm',
      position: { x: 50, y: 0, z: 0 }, size: { x: 100, y: 100, z: 100 },
    };
    const reopened = decodeProjectFile(encodeProjectFile({
      project: null, members: [], bodyParts: [manual, control], bodyJoints: [], parts: [], customMaterials: [],
    }));
    expect(reopened.bodyParts.map(part => part.lengthUnit)).toEqual(['mm', 'm']);
    const reopenedControl = reopened.bodyParts[1];
    reopenedControl.customGeometry!.computeBoundingBox();
    const reopenedBounds = reopenedControl.customGeometry!.boundingBox!;
    for (const axis of ['x', 'y', 'z'] as const) {
      expect(reopenedBounds.max[axis] - reopenedBounds.min[axis]).toBeCloseTo(0.01, 6);
    }

    const result = sceneToUsda(reopened.bodyParts, { projectName: 'Assignment 003', units: 'm' });
    expect(result.warnings).toEqual([]);
    expect(result.usda).toContain('metersPerUnit = 1');
    expect(result.usda).toContain('float3 xformOp:translate = (0.05, 0, 0)');
    expect(result.usda).toContain('float3[] extent = [(-0.05, -0.05, -0.05), (0.05, 0.05, 0.05)]');

    const controlPrim = result.usda.slice(result.usda.indexOf('def Xform "Imported_10_mm_control"'));
    const extent = controlPrim.match(/float3\[\] extent = \[\(([^)]*)\), \(([^)]*)\)\]/);
    expect(extent).not.toBeNull();
    const min = extent![1].split(',').map(Number);
    const max = extent![2].split(',').map(Number);
    for (let axis = 0; axis < 3; axis++) expect(max[axis] - min[axis]).toBeCloseTo(0.01, 6);
  });

  it.each(['m', 'mm'] as const)('converts tagged geometry and placement into a %s stage', units => {
    const expectedHalfWidth = units === 'm' ? '0.05' : '50';
    const mmPart: SceneObject = { ...makeBox(), lengthUnit: 'mm',
      size: { x: 100, y: 100, z: 100 }, position: { x: 50, y: 0, z: 0 } };
    const mPart: SceneObject = { ...makeBox('custom', 'Mesh'), lengthUnit: 'm',
      // The fixture is a 100 mm cube: keep the authored size consistent with its mesh.
      size: { x: 0.1, y: 0.1, z: 0.1 },
      customGeometry: new THREE.BoxGeometry(0.1, 0.1, 0.1), position: { x: 0.05, y: 0, z: 0 } };
    const { usda, warnings } = sceneToUsda([mmPart, mPart], { units });
    expect(warnings).toEqual([]);
    expect(usda.split(`float3 xformOp:translate = (${expectedHalfWidth}, 0, 0)`)).toHaveLength(3);
    const extent = `float3[] extent = [(-${expectedHalfWidth}, -${expectedHalfWidth}, -${expectedHalfWidth}), (${expectedHalfWidth}, ${expectedHalfWidth}, ${expectedHalfWidth})]`;
    expect(usda.split(extent)).toHaveLength(3);
    const pointArrays = usda.match(/point3f\[\] points = [^\n]+/g)!;
    expect(pointArrays).toHaveLength(2);
    for (const line of pointArrays) expect(line).toContain(`(${expectedHalfWidth}, ${expectedHalfWidth}, ${expectedHalfWidth})`);
  });

  it('preserves historical stage-space coordinates and warns for untagged parts', () => {
    for (const units of ['mm', 'm'] as const) {
      const result = sceneToUsda([makeBox()], { units });
      expect(result.usda).toContain('float3 xformOp:translate = (0.5, 0, -0.25)');
      expect(result.warnings.join(' ')).toMatch(/Bracket A.*unit/i);
    }
  });

  it('throws on an empty scene instead of emitting a fake file', () => {
    expect(() => sceneToUsda([])).toThrow(/nothing to export/i);
  });

  it('marks mm sources with metersPerUnit = 0.001', () => {
    const { usda } = sceneToUsda([makeBox()], { units: 'mm' });
    expect(usda).toContain('metersPerUnit = 0.001');
  });

  it('skips degenerate parts but keeps the rest, with a named warning', () => {
    const bad: SceneObject = { id: 'bad', name: 'Empty Mesh', type: 'custom', position: { x: 0, y: 0, z: 0 }, size: { x: 1, y: 1, z: 1 }, customGeometry: new THREE.BufferGeometry() };
    const result = sceneToUsda([bad, makeBox()]);
    expect(result.partCount).toBe(1);
    expect(result.warnings.some(w => w.includes('Empty Mesh'))).toBe(true);
    expect(result.usda).toContain('def Xform "Bracket_A"');
  });
});
