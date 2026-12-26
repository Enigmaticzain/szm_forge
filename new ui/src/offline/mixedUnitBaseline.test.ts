// @vitest-environment node
/** Assignment 007 baseline. Recovered from arena/4c5c9dc6-szm-forge and
 * re-verified against current main on 2026-12-26 by the integrator: the
 * USD-export prerequisite has landed, so that test no longer carries
 * `.fails`. The two scene-synchronization `.fails` tests remain expected
 * failures (NOT acceptance passes) until the part-editor/assembly sync is
 * exercised through the actual UI mounts. */
import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { createBendedGeometry, type SceneObject } from '../components/BodyDesign/InteractivePartEditor';
import { meshJsonToGeometry } from './stepImport';
import { sceneToUsda } from './usdExport';

// `lengthUnit` is the field used by the reviewed 003 mailbox, not yet on main.
type CandidatePart = SceneObject & { lengthUnit: 'mm' | 'm' };
function fixture(): [CandidatePart, CandidatePart] {
  // OCCT-style 10 mm cube vertices; conversion is the production STEP adapter.
  const raw = new THREE.BoxGeometry(10, 10, 10);
  const imported = meshJsonToGeometry({
    attributes: { position: { array: raw.attributes.position.array } },
    index: { array: raw.index!.array },
  });
  raw.dispose();
  return [
    { id: 'manual', name: 'Manual 100 mm', type: 'box', lengthUnit: 'mm',
      position: { x: 50, y: 0, z: 0 }, size: { x: 100, y: 100, z: 100 } },
    { id: 'step', name: 'STEP 10 mm', type: 'custom', lengthUnit: 'm',
      position: { x: 0, y: 0, z: 0 }, size: { x: 0.01, y: 0.01, z: 0.01 }, customGeometry: imported },
  ];
}

function width(geometry: THREE.BufferGeometry): number {
  geometry.computeBoundingBox();
  return geometry.boundingBox!.max.x - geometry.boundingBox!.min.x;
}

describe('007 mixed-unit reference (prerequisites absent)', () => {
  it('converts the 10 mm OCCT vertex fixture to 0.010 m', () => {
    const [, imported] = fixture();
    expect(width(imported.customGeometry!)).toBeCloseTo(0.01, 7);
  });

  it('exports the 100 mm manual block and its 50 mm placement in metres', () => {
    const [manual, imported] = fixture();
    const { usda } = sceneToUsda([manual, imported], { units: 'm' });
    expect(usda).toContain('float3 xformOp:translate = (0.05, 0, 0)');
    expect(usda).toContain('float3[] extent = [(-0.05, -0.05, -0.05), (0.05, 0.05, 0.05)]');
    expect(usda).toContain('float3[] extent = [(-0.005, -0.005, -0.005), (0.005, 0.005, 0.005)]');
  });

  it.fails('part-editor scene synchronization produces a 10:1 width ratio', () => {
    const [manual, imported] = fixture();
    // Mirrors current InteractivePartEditor sync: custom geometries without
    // isPreScaled are scaled by size too. This is NOT a mounted viewport test.
    const meshes = [manual, imported].map(part => {
      const geo = createBendedGeometry(part);
      const mesh = new THREE.Mesh(geo);
      if (!geo.userData.isPreScaled) mesh.scale.set(part.size.x, part.size.y, part.size.z);
      mesh.updateMatrixWorld(true);
      return mesh;
    });
    const sizes = meshes.map(mesh => new THREE.Box3().setFromObject(mesh).getSize(new THREE.Vector3()).x);
    expect(sizes[0] / sizes[1]).toBeCloseTo(10, 3);
  });

  it.fails('assembly scene synchronization produces a 10:1 width ratio', () => {
    const [manual, imported] = fixture();
    // Mirrors current assembly sync, which does not rescale custom meshes.
    const meshes = [manual, imported].map(part => {
      const geo = createBendedGeometry(part);
      const mesh = new THREE.Mesh(geo);
      if (!geo.userData.isPreScaled && !part.customGeometry) mesh.scale.set(part.size.x, part.size.y, part.size.z);
      mesh.updateMatrixWorld(true);
      return mesh;
    });
    const sizes = meshes.map(mesh => new THREE.Box3().setFromObject(mesh).getSize(new THREE.Vector3()).x);
    expect(sizes[0] / sizes[1]).toBeCloseTo(10, 3);
  });
});
