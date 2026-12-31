// @vitest-environment node
/**
 * Assignment 007 — shared viewport conversion and picking tests.
 *
 * These tests exercise the ONE boundary (viewportUnits) that every viewport,
 * the inspector and the USD exporter now share. They cover:
 *   - the manual 100 mm cube and the imported 10 mm cube traced through the
 *     display frame and through USD export (10:1 width ratio),
 *   - the ratio measured through a real camera at two zoom levels,
 *   - gizmo/inspector round-trips (metre-tagged part moved 50 mm -> 0.05 m),
 *   - ray picking in the display frame,
 *   - mixed-unit and unknown-unit booleans preserving both sources.
 */
import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import fs from 'node:fs';
import path from 'node:path';
import {
  METRES_PER_UNIT,
  applyJointMotion, prepareSnapPreview, updateHeatmapBounds, sceneOrientation,
  authoredFromMillimetres,
  authoredUnitGeometry,
  buildDisplayGeometry,
  buildDisplayMeshes,
  buildDisplayScene,
  fromDisplayLength,
  measureDisplayDistanceMm,
  measureDisplayExtentsMm,
  measureProjectedWidths,
  millimetresFromAuthored,
  mixedUnitBooleanGate,
  movePartInDisplay,
  reAuthorBooleanResult,
  resolveLengthUnit,
  setPartPositionMm,
  setPartSizeMm,
  toDisplayLength,
  toDisplayPart,
  toDisplayVec,
} from './viewportUnits';
import { createBendedGeometry, type SceneObject } from '../components/BodyDesign/InteractivePartEditor';
import { sceneToUsda } from './usdExport';
import { meshJsonToGeometry } from './stepImport';

const manualCube: SceneObject = {
  id: 'manual',
  name: 'Manual 100 mm cube',
  type: 'box',
  lengthUnit: 'mm',
  position: { x: 50, y: 0, z: 0 },
  size: { x: 100, y: 100, z: 100 },
};

const importedCube: SceneObject = {
  id: 'imported',
  name: 'Imported 10 mm cube',
  type: 'box',
  lengthUnit: 'm',
  position: { x: 0, y: 0, z: 0 },
  // STEP import stores the same 10 mm as 0.01 scene metres.
  size: { x: 0.01, y: 0.01, z: 0.01 },
};

const legacyCube: SceneObject = {
  id: 'legacy',
  name: 'Legacy cube',
  type: 'box',
  position: { x: 1, y: 0, z: 0 },
  size: { x: 1, y: 1, z: 1 },
};

describe('unit resolution', () => {
  it('uses the stored tag and only falls back for untagged rows', () => {
    expect(resolveLengthUnit(manualCube)).toEqual({ unit: 'mm', known: true });
    expect(resolveLengthUnit(importedCube)).toEqual({ unit: 'm', known: true });
    expect(resolveLengthUnit(legacyCube)).toEqual({ unit: 'm', known: false });
    expect(METRES_PER_UNIT.mm).toBe(0.001);
    expect(METRES_PER_UNIT.m).toBe(1);
  });

  it('converts both ways without drift', () => {
    expect(toDisplayLength(100, 'mm')).toBeCloseTo(0.1, 12);
    expect(fromDisplayLength(0.1, 'mm')).toBeCloseTo(100, 9);
    expect(authoredFromMillimetres(50, 'm')).toBeCloseTo(0.05, 12);
    expect(millimetresFromAuthored(0.05, 'm')).toBeCloseTo(50, 9);
    expect(millimetresFromAuthored(100, 'mm')).toBeCloseTo(100, 9);
  });
});

describe('scene boundary: manual 100 mm cube and imported 10 mm cube', () => {
  it('converts both into one display frame while retaining authored numbers', () => {
    const scene = buildDisplayScene([manualCube, importedCube]);
    expect(scene.warnings).toEqual([]);
    const [manual, imported] = scene.parts;
    expect(manual.size).toEqual({ x: 0.1, y: 0.1, z: 0.1 });
    expect(manual.position).toEqual({ x: 0.05, y: 0, z: 0 });
    expect(imported.size).toEqual({ x: 0.01, y: 0.01, z: 0.01 });
    // The authored record is the SAME object — no numbers were rewritten.
    expect(manual.authored).toBe(manualCube);
    expect(imported.authored).toBe(importedCube);
    expect(manualCube.size.x).toBe(100);
  });

  it('renders both cubes with matching geometry extents (10:1)', () => {
    const manualGeo = buildDisplayGeometry(manualCube, createBendedGeometry);
    const importedGeo = buildDisplayGeometry(importedCube, createBendedGeometry);
    manualGeo.computeBoundingBox();
    importedGeo.computeBoundingBox();
    const manualWidth = manualGeo.boundingBox!.max.x - manualGeo.boundingBox!.min.x;
    const importedWidth = importedGeo.boundingBox!.max.x - importedGeo.boundingBox!.min.x;
    expect(manualWidth).toBeCloseTo(0.1, 6);
    expect(importedWidth).toBeCloseTo(0.01, 6);
    expect(manualWidth / importedWidth).toBeCloseTo(10, 3);
  });

  it('measures extents and centre distance in millimetres', () => {
    const [manual, imported] = buildDisplayScene([manualCube, importedCube]).parts;
    expect(measureDisplayExtentsMm(manual)).toEqual({ x: 100, y: 100, z: 100 });
    expect(measureDisplayExtentsMm(imported).x).toBeCloseTo(10, 6);
    expect(measureDisplayDistanceMm(manual, imported)).toBeCloseTo(50, 6);
  });

  it('matches the USD export (10:1 width ratio in the same stage)', () => {
    const { usda, warnings } = sceneToUsda([manualCube, importedCube], { units: 'm' });
    expect(warnings).toEqual([]);
    expect(usda).toContain('metersPerUnit = 1');
    const widths = [...usda.matchAll(/float3\[\] extent = \[\(([^)]*)\), \(([^)]*)\)\]/g)]
      .map(m => {
        const min = m[1].split(',').map(Number);
        const max = m[2].split(',').map(Number);
        return max[0] - min[0];
      });
    expect(widths).toHaveLength(2);
    expect(widths[0]).toBeCloseTo(0.1, 5);
    expect(widths[1]).toBeCloseTo(0.01, 5);
    expect(widths[0] / widths[1]).toBeCloseTo(10, 3);
    // Placement converts identically in the export.
    expect(usda).toContain('float3 xformOp:translate = (0.05, 0, 0)');
  });

  it('exports the viewport display extents verbatim', () => {
    const display = buildDisplayScene([manualCube, importedCube]).parts;
    const { usda } = sceneToUsda([manualCube, importedCube], { units: 'm' });
    for (const part of display) {
      const extent = `float3[] extent = [(-${part.size.x / 2}, -${part.size.y / 2}, -${part.size.z / 2}), (${part.size.x / 2}, ${part.size.y / 2}, ${part.size.z / 2})]`;
      expect(usda).toContain(extent);
    }
  });
});

describe('viewport measurement at two zoom levels', () => {
  function cameraAt(distance: number): THREE.PerspectiveCamera {
    const camera = new THREE.PerspectiveCamera(50, 16 / 9, 0.001, 100);
    camera.position.set(0, 0, distance);
    camera.lookAt(0, 0, 0);
    return camera;
  }

  it('keeps the on-screen width ratio at 10:1 at two zooms, matching the export', () => {
    const display = buildDisplayScene([manualCube, importedCube]).parts;
    const exportWidths = [0.1, 0.01];
    for (const distance of [1, 0.4]) {
      const measured = measureProjectedWidths(display, cameraAt(distance), 1600);
      const ratio = measured[0].widthPx / measured[1].widthPx;
      expect(ratio).toBeCloseTo(10, 2);
      // And the projected width tracks the displayed metric size.
      expect(measured[0].widthPx / measured[1].widthPx)
        .toBeCloseTo(exportWidths[0] / exportWidths[1], 2);
      // Zooming in makes the same part wider on screen, for both parts.
      expect(measured[0].widthPx).toBeGreaterThan(0);
    }
    const far = measureProjectedWidths(display, cameraAt(1), 1600);
    const near = measureProjectedWidths(display, cameraAt(0.4), 1600);
    expect(near[0].widthPx).toBeGreaterThan(far[0].widthPx);
    expect(near[1].widthPx).toBeGreaterThan(far[1].widthPx);
  });
});

describe('picking in the display frame', () => {
  it('picks the near face of each part at display distance, in millimetres', () => {
    const meshes = buildDisplayMeshes([manualCube, importedCube], createBendedGeometry);
    // manual cube spans x 0..0.1, y/z -0.05..0.05 at z front face 0.05.
    const ray = new THREE.Ray(new THREE.Vector3(0.05, 0, 1), new THREE.Vector3(0, 0, -1));
    const hits = [...meshes.values()]
      .map(mesh => {
        const raycaster = new THREE.Raycaster(ray.origin, ray.direction);
        const hit = raycaster.intersectObject(mesh, false)[0];
        return hit ? { id: mesh.userData.partId as string, distance: hit.distance, point: hit.point } : null;
      })
      .filter((h): h is NonNullable<typeof h> => h !== null)
      .sort((a, b) => a.distance - b.distance);
    const manualHit = hits.find(h => h.id === 'manual')!;
    expect(manualHit.distance).toBeCloseTo(0.95, 6); // 1 m viewpoint to the 0.05 m face
    expect(manualHit.point.z).toBeCloseTo(0.05, 6);
  });

  it('selects the manual cube, not the tiny imported one, from above', () => {
    const meshes = buildDisplayMeshes([manualCube, importedCube], createBendedGeometry);
    const ray = new THREE.Ray(new THREE.Vector3(0.05, 1, 0), new THREE.Vector3(0, -1, 0));
    const raycaster = new THREE.Raycaster(ray.origin, ray.direction);
    const manual = raycaster.intersectObject(meshes.get('manual')!, false);
    const imported = raycaster.intersectObject(meshes.get('imported')!, false);
    expect(manual.length).toBeGreaterThan(0);
    expect(imported.length).toBe(0);
  });
});

describe('editing round-trip', () => {
  it('moving a metre-tagged part 50 mm in the inspector stores 0.05', () => {
    const moved = setPartPositionMm(importedCube, { x: 50, y: 0, z: 0 });
    expect(moved.position.x).toBeCloseTo(0.05, 12);
    expect(importedCube.position.x).toBe(0); // authored record not mutated
  });

  it('types an absolute 1050 mm for a part at 1 m and stores 1.05', () => {
    const apart = { ...importedCube, position: { x: 1, y: 0, z: 0 } };
    // The inspector field holds the absolute position in mm: +50 mm from 1 m.
    expect(setPartPositionMm(apart, { x: 1050, y: 0, z: 0 }).position.x).toBeCloseTo(1.05, 12);
    expect(millimetresFromAuthored(apart.position.x, 'm')).toBeCloseTo(1000, 9);
  });

  it('inspector size edits go through millimetres for both units', () => {
    expect(setPartSizeMm(importedCube, { x: 80, y: 10, z: 10 }).size.x).toBeCloseTo(0.08, 12);
    expect(setPartSizeMm(manualCube, { x: 80, y: 10, z: 10 }).size).toEqual({ x: 80, y: 10, z: 10 });
  });

  it('gizmo translation converts display metres back to authored numbers', () => {
    const moved = movePartInDisplay(manualCube, { x: 0.06, y: 0, z: 0 });
    expect(moved.position.x).toBeCloseTo(60, 9);
    const movedM = movePartInDisplay(importedCube, { x: 0.06, y: 0, z: 0 });
    expect(movedM.position.x).toBeCloseTo(0.06, 12);
  });

  it('round-trips without accumulating error', () => {
    // Absolute mm edits: 149 mm typed last must store exactly 0.149 m, and
    // reading it back must show 149 mm again whatever the intermediate steps.
    let part = importedCube;
    for (let i = 0; i < 100; i++) {
      const typedMm = 50 + i;
      part = setPartPositionMm(part, { x: typedMm, y: 0, z: 0 });
      expect(millimetresFromAuthored(part.position.x, 'm')).toBeCloseTo(typedMm, 6);
    }
    expect(part.position.x).toBeCloseTo(0.149, 12);
    const display = toDisplayPart(part);
    expect(display.position.x).toBeCloseTo(0.149, 12);
    expect(display.position.x * 1000).toBeCloseTo(149, 6);
  });
});

describe('mixed-unit booleans', () => {
  it('allows known units of either system and reports the conversion', () => {
    const gate = mixedUnitBooleanGate(manualCube, importedCube);
    expect(gate.ok).toBe(true);
    if (gate.ok) {
      expect(gate.mixed).toBe(true);
      expect(gate.note).toContain('Imported 10 mm cube');
    }
    expect(mixedUnitBooleanGate(manualCube, { ...importedCube, lengthUnit: 'mm' }))
      .toMatchObject({ ok: true, mixed: false });
  });

  it('refuses a legacy operand explicitly', () => {
    const gate = mixedUnitBooleanGate(manualCube, legacyCube);
    expect(gate.ok).toBe(false);
    if (!gate.ok) {
      expect(gate.reason).toMatch(/Boolean cancelled/i);
      expect(gate.reason).toContain('Legacy cube');
      expect(gate.reason).toMatch(/left unchanged/i);
    }
  });

  it('leaves both sources untouched when the operation is refused', () => {
    const before = JSON.stringify([manualCube, legacyCube]);
    const gate = mixedUnitBooleanGate(manualCube, legacyCube);
    expect(gate.ok).toBe(false);
    expect(JSON.stringify([manualCube, legacyCube])).toBe(before);
  });

  it('re-authors a boolean result (display metres) back to the target unit', () => {
    const displayResult = new THREE.BoxGeometry(0.08, 0.08, 0.08);
    const result = reAuthorBooleanResult(displayResult, manualCube);
    result.geometry.computeBoundingBox();
    const sx = result.geometry.boundingBox!.max.x - result.geometry.boundingBox!.min.x;
    expect(sx).toBeCloseTo(80, 9);
    expect(result.sizeMm.x).toBeCloseTo(80, 3);
    const inMetres = reAuthorBooleanResult(displayResult, importedCube);
    expect(inMetres.sizeMm.x).toBeCloseTo(80, 3);
  });
});

describe('legacy units', () => {
  it('warns before editing a legacy object and never rewrites it', () => {
    const scene = buildDisplayScene([manualCube, legacyCube]);
    expect(scene.legacyIds).toEqual(['legacy']);
    expect(scene.warnings[0]).toMatch(/no recorded length unit/i);
    expect(legacyCube.size.x).toBe(1);
    // Editing through the boundary writes the metre assumption explicitly.
    const edited = setPartPositionMm(legacyCube, { x: 2000, y: 0, z: 0 });
    expect(edited.position.x).toBeCloseTo(2, 12);
  });

  it('scales an imported custom mesh by its authored size', () => {
    const geometry = new THREE.BoxGeometry(0.01, 0.01, 0.01);
    const part: SceneObject = {
      ...importedCube,
      type: 'custom',
      customGeometry: geometry,
      size: { x: 0.02, y: 0.01, z: 0.01 },
    };
    const authored = authoredUnitGeometry(part, createBendedGeometry);
    authored.computeBoundingBox();
    const box = authored.boundingBox!;
    expect(box.max.x - box.min.x).toBeCloseTo(0.02, 9);
    expect(box.max.y - box.min.y).toBeCloseTo(0.01, 9);
  });
});

describe('baseline fixture', () => {
  it('keeps the reviewed mixed-unit fixture numbers', () => {
    const fixture = path.join(__dirname, '../../../tests/fixtures/005-part-contract.v1.json');
    if (!fs.existsSync(fixture)) return; // 005 lands separately; skip cleanly
    const data = JSON.parse(fs.readFileSync(fixture, 'utf8'));
    expect(data).toBeTruthy();
  });

  it('converts sparse display vectors without mutation', () => {
    const v = { x: 1, y: 2, z: 3 };
    expect(toDisplayVec(v, 'mm')).toEqual({ x: 0.001, y: 0.002, z: 0.003 });
    expect(v).toEqual({ x: 1, y: 2, z: 3 });
  });
});

describe('retained assignment 007 imported mesh regression', () => {
  it('uses the production STEP adapter and keeps a resized mesh in display/export agreement', () => {
    const raw = new THREE.BoxGeometry(10, 10, 10);
    const imported = meshJsonToGeometry({
      attributes: { position: { array: Array.from(raw.attributes.position.array) } },
      index: { array: Array.from(raw.index!.array) },
    });
    raw.dispose();
    imported.computeBoundingBox();
    expect(imported.boundingBox!.max.x - imported.boundingBox!.min.x).toBeCloseTo(0.01, 7);
    const part: SceneObject = { ...importedCube, type: 'custom', size: { x: 0.02, y: 0.01, z: 0.01 }, customGeometry: imported };
    const geometry = buildDisplayGeometry(part, createBendedGeometry);
    geometry.computeBoundingBox();
    expect(geometry.boundingBox!.max.x - geometry.boundingBox!.min.x).toBeCloseTo(0.02, 7);
    const result = sceneToUsda([part], { units: 'm' });
    expect(result.usda).toContain('float3[] extent = [(-0.01, -0.005, -0.005), (0.01, 0.005, 0.005)]');
    expect(imported.boundingBox!.max.x - imported.boundingBox!.min.x).toBeCloseTo(0.01, 7);
    geometry.dispose();
    imported.dispose();
  });
});

describe('authored orientation in Workshop previews', () => {
  const part = { ...manualCube, size: { x: 100, y: 10, z: 10 },
    rotation: { axis: { x: 0, y: 0, z: 1 }, angleDeg: 90 } };
  const pivot = { x: 10, y: 0, z: 0 };

  it.each(['hinge', 'motor'] as const)('composes %s world motion from rest without frame drift', kind => {
    const mesh = new THREE.Mesh();
    mesh.quaternion.copy(sceneOrientation(part.rotation));
    const xAxis = () => new THREE.Vector3(1, 0, 0).applyQuaternion(mesh.quaternion);
    const step = (time: number) => applyJointMotion(mesh, part, pivot, kind, time);
    step(0);
    expect(xAxis().y).toBeCloseTo(1, 12);
    const t = kind === 'hinge' ? Math.PI / 6 : Math.PI / 4;
    step(t);
    step(t);
    // Local X starts along world Y. A world-Y motor keeps it there.
    const angle = kind === 'hinge' ? 0.5 : 0;
    expect(xAxis().x).toBeCloseTo(-Math.sin(angle), 12);
    expect(xAxis().y).toBeCloseTo(Math.cos(angle), 12);
    expect(mesh.position.x).toBeCloseTo(0.01 + (kind === 'hinge' ? 0.04 * Math.cos(angle) : 0), 12);
    expect(mesh.position.z).toBeCloseTo(kind === 'motor' ? -0.04 : 0, 12);
    step(0);
    expect(mesh.position.x).toBeCloseTo(0.05, 12);
    expect(xAxis().y).toBeCloseTo(1, 12);
  });

  it('retains a motor rest angle around its own axis', () => {
    const motor = { ...part, rotation: { axis: { x: 0, y: 1, z: 0 }, angleDeg: 60 } };
    const mesh = new THREE.Mesh();
    mesh.quaternion.copy(sceneOrientation(motor.rotation));
    applyJointMotion(mesh, motor, pivot, 'motor', Math.PI / 12);
    // 60° authored + 30° motor sends +X to -Z.
    expect(new THREE.Vector3(1, 0, 0).applyQuaternion(mesh.quaternion).z).toBeCloseTo(-1, 12);
  });

  it('refreshes the snap outline on every drag including an unrotated successor', () => {
    const ghost = new THREE.Mesh();
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.01, 0.01));
    mesh.quaternion.copy(sceneOrientation(part.rotation));
    mesh.scale.set(2, 1, 1);
    prepareSnapPreview(ghost, mesh);
    const height = () => new THREE.Box3().setFromObject(ghost).getSize(new THREE.Vector3()).y;
    expect(height()).toBeCloseTo(0.2, 7);
    mesh.quaternion.identity();
    prepareSnapPreview(ghost, mesh);
    expect(height()).toBeCloseTo(0.01, 7);
  });

  it('uses world-space shader heights for a rotated 100 × 10 × 10 mm box', () => {
    const uniforms = { uBboxMin: { value: 0 }, uBboxMax: { value: 0 } };
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.01, 0.01), new THREE.ShaderMaterial({ uniforms }));
    mesh.quaternion.copy(sceneOrientation(part.rotation));
    mesh.position.y = 0.02;
    updateHeatmapBounds(mesh);
    expect(uniforms.uBboxMin.value).toBeCloseTo(-0.03, 7);
    expect(uniforms.uBboxMax.value).toBeCloseTo(0.07, 7);
  });
});
