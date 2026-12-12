// @vitest-environment node
/**
 * End-to-end (headless) workflow for assignment 006:
 *
 *   DXF bytes → import decision → sketch segments (mm) → camera fit →
 *   extrusion (mm → scene metres) → project file save → reopen → remeasure.
 *
 * The assertions measure the same physical quantity the user reads back, so a
 * viewport factor creeping back into model coordinates fails here.
 */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import {
  prepareDxfSketchImport,
  prepareDxfSketchImportFromText,
  sketchImportPayloadFrom,
} from './dxfSketchImport';
import { exportDxfR12, type DxfProfile } from './dxfImport';
import { createSketchExtrusion, type SketchEntity } from './geometry';
import { mmToSceneM, sceneMToMm, sketchBoundsMm, segmentLengthMm } from './sketchPhysical';
import { fitSketchView, sketchExtents } from '../components/geometry/sketchView';
import { encodeProjectFile, decodeProjectFile } from './projectPersistence';
import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';

const FIXTURES = join(__dirname, '..', '..', 'tests', 'fixtures', 'dxf');
const load = (name: string) => new Uint8Array(readFileSync(join(FIXTURES, name)));

/** Turn import segments into the sketch entity list the editor builds. */
function toSketchEntities(segments: { p1: [number, number]; p2: [number, number] }[]): SketchEntity[] {
  return segments.map((s, i) => ({ id: i + 1, type: 'line' as const, p1: s.p1, p2: s.p2 }));
}

describe('DXF → sketch at physical scale', () => {
  it('imports a 10 mm square as a 10 mm sketch, not a viewport-fitted 168 mm one', () => {
    const prepared = prepareDxfSketchImport(load('square-10mm.dxf'), 'square-10mm.dxf');
    expect(prepared.status).toBe('ready');
    if (prepared.status !== 'ready') return;
    expect(prepared.extents.width).toBeCloseTo(10, 9);
    expect(prepared.extents.height).toBeCloseTo(10, 9);
    for (const segment of prepared.segments) {
      expect(segmentLengthMm(segment.p1, segment.p2)).toBeCloseTo(10, 9);
    }
    expect(prepared.unitNote).toMatch(/\$INSUNITS=4/);
  });

  it('imports a 100 mm square as a 100 mm sketch', () => {
    const prepared = prepareDxfSketchImport(load('square-100mm.dxf'), 'square-100mm.dxf');
    expect(prepared.status).toBe('ready');
    if (prepared.status !== 'ready') return;
    expect(prepared.extents.width).toBeCloseTo(100, 9);
    for (const segment of prepared.segments) {
      expect(segmentLengthMm(segment.p1, segment.p2)).toBeCloseTo(100, 9);
    }
  });

  it('imports an inch drawing at 25.4 mm within 0.01 mm', () => {
    const prepared = prepareDxfSketchImport(load('square-1inch.dxf'), 'square-1inch.dxf');
    expect(prepared.status).toBe('ready');
    if (prepared.status !== 'ready') return;
    expect(Math.abs(prepared.extents.width - 25.4)).toBeLessThan(0.01);
    // authored coordinates remain inch-space ×25.4 → (50.8, 76.2) corner
    expect(prepared.authoredExtents.width).toBeCloseTo(1, 9);
    expect(prepared.transform.scaleToMm).toBe(25.4);
    const authored = prepared.transform.toAuthored(prepared.segments[0].p1);
    expect(authored[0]).toBeCloseTo(2, 9);
    expect(authored[1]).toBeCloseTo(3, 9);
  });

  it('asks for a unit instead of creating geometry when the file is unitless', () => {
    const prepared = prepareDxfSketchImport(load('square-1inch-unitless.dxf'), 'square-1inch-unitless.dxf');
    expect(prepared.status).toBe('needs-unit');
    if (prepared.status !== 'needs-unit') return;
    expect(prepared.prompt.reason).toBe('insunits-unitless');
    expect(prepared.prompt.question).toMatch(/what unit/i);
    expect(prepared.prompt.choices[0]).toBe('mm');
    // no geometry is produced by a halted import
    expect('segments' in prepared).toBe(false);
  });

  it('completes the import once the user chooses inches', () => {
    const first = prepareDxfSketchImport(load('square-1inch-unitless.dxf'), 'square-1inch-unitless.dxf');
    if (first.status !== 'needs-unit') throw new Error('expected a unit prompt');
    const chosen = prepareDxfSketchImport(load('square-1inch-unitless.dxf'), 'square-1inch-unitless.dxf', {
      units: 'in',
    });
    expect(chosen.status).toBe('ready');
    if (chosen.status !== 'ready') return;
    expect(Math.abs(chosen.extents.width - 25.4)).toBeLessThan(0.01);
    expect(chosen.unitNote).toMatch(/user chose/i);
    expect(chosen.segments.length).toBe(4);
  });

  it('can record an explicit millimetre assumption for a unitless file', () => {
    const prepared = prepareDxfSketchImport(load('square-1inch-unitless.dxf'), 'square-1inch-unitless.dxf', {
      unknownUnits: 'assume-mm',
    });
    expect(prepared.status).toBe('ready');
    if (prepared.status !== 'ready') return;
    expect(prepared.assumedUnit).toBe('mm');
    expect(prepared.warnings.some(w => /assumption recorded/i.test(w))).toBe(true);
    expect(prepared.extents.width).toBeCloseTo(1, 9);
  });

  it('preserves authored coordinates for re-export', () => {
    const prepared = prepareDxfSketchImport(load('square-100mm.dxf'), 'square-100mm.dxf');
    if (prepared.status !== 'ready') throw new Error('expected ready');
    const authored = prepared.segments.flatMap(s => [prepared.transform.toAuthored(s.p1), prepared.transform.toAuthored(s.p2)]);
    expect(authored).toContainEqual([100, 100]);
    expect(authored).toContainEqual([0, 0]);
  });

  it('round-trips through R12 export without changing the size', () => {
    const prepared = prepareDxfSketchImport(load('square-100mm.dxf'), 'square-100mm.dxf');
    if (prepared.status !== 'ready') throw new Error('expected ready');
    const profiles: DxfProfile[] = prepared.parsed.profiles;
    const text = exportDxfR12(profiles, 'mm');
    const reread = prepareDxfSketchImportFromText(text, 'roundtrip.dxf');
    expect(reread.status).toBe('ready');
    if (reread.status !== 'ready') return;
    expect(reread.extents.width).toBeCloseTo(prepared.extents.width, 6);
    expect(reread.extents.height).toBeCloseTo(prepared.extents.height, 6);
  });

  it('reports parse errors instead of throwing at the UI boundary', () => {
    const prepared = prepareDxfSketchImport(new Uint8Array(), 'empty.dxf');
    expect(prepared.status).toBe('error');
    if (prepared.status !== 'error') return;
    expect(prepared.message).toMatch(/no dxf|dxf/i);
  });
});

describe('camera fit keeps the physical size', () => {
  const viewports = [{ width: 400, height: 300 }, { width: 1600, height: 1200 }];

  it.each(viewports)('10 mm and 100 mm remain distinct at %o', (viewport) => {
    const ten = prepareDxfSketchImport(load('square-10mm.dxf'), 'ten.dxf');
    const hundred = prepareDxfSketchImport(load('square-100mm.dxf'), 'hundred.dxf');
    if (ten.status !== 'ready' || hundred.status !== 'ready') throw new Error('expected ready');

    const measure = (segments: typeof ten.segments) => {
      const points = segments.flatMap(s => [s.p1, s.p2]);
      const camera = fitSketchView(sketchExtents(points), viewport);
      const { p1: a, p2: b } = segments[0];
      const pa = camera.modelToScreen(a[0], a[1]);
      const pb = camera.modelToScreen(b[0], b[1]);
      return Math.hypot(pb[0] - pa[0], pb[1] - pa[1]) / camera.screenPxPerMm;
    };
    expect(measure(ten.segments)).toBeCloseTo(10, 6);
    expect(measure(hundred.segments)).toBeCloseTo(100, 6);
    // the imported geometry itself is untouched by the camera
    expect(sketchBoundsMm(toSketchEntities(ten.segments))!.width).toBeCloseTo(10, 9);
    expect(sketchBoundsMm(toSketchEntities(hundred.segments))!.width).toBeCloseTo(100, 9);
  });
});

describe('extrusion, save and reopen keep the physical size', () => {
  it('a 100 mm square extruded 6 mm is 0.1 m × 0.1 m × 0.006 m and 60 000 mm³', () => {
    const prepared = prepareDxfSketchImport(load('square-100mm.dxf'), 'square-100mm.dxf');
    if (prepared.status !== 'ready') throw new Error('expected ready');
    const entities = toSketchEntities(prepared.segments);

    const extrusion = createSketchExtrusion({ entities }, 6);
    expect(extrusion).not.toBeNull();
    if (!extrusion) return;
    // volume comes from the model millimetres (100 × 100 × 6 mm)
    expect(extrusion.volumeM3).toBeCloseTo(60_000 / 1e9, 12);

    // the UI converts millimetres → scene metres once, on the geometry
    extrusion.geometry.scale(mmToSceneM(1), mmToSceneM(1), mmToSceneM(1));
    extrusion.geometry.computeBoundingBox();
    const size = new THREE.Vector3();
    extrusion.geometry.boundingBox!.getSize(size);
    // Float32 position buffers: tolerance is tessellation-level, not physical.
    expect(size.x).toBeCloseTo(0.1, 5);
    expect(size.y).toBeCloseTo(0.1, 5);
    expect(size.z).toBeCloseTo(0.006, 5);
    // re-measured in millimetres the part is 100 mm wide within float32 mesh precision
    expect(sceneMToMm(size.x)).toBeCloseTo(100, 4);
  });

  it('persists the extruded part and re-measures 0.1 m after a project round trip', () => {
    const prepared = prepareDxfSketchImport(load('square-100mm.dxf'), 'square-100mm.dxf');
    if (prepared.status !== 'ready') throw new Error('expected ready');
    const extrusion = createSketchExtrusion({ entities: toSketchEntities(prepared.segments) }, 6);
    if (!extrusion) throw new Error('expected an extrusion');
    extrusion.geometry.scale(mmToSceneM(1), mmToSceneM(1), mmToSceneM(1));
    extrusion.geometry.computeBoundingBox();
    const size = new THREE.Vector3();
    extrusion.geometry.boundingBox!.getSize(size);

    const part: SceneObject = {
      id: 'sketch_extrusion_test',
      name: 'Sketch Extrusion 1',
      type: 'custom',
      position: { x: 0, y: 0, z: 0 },
      size: { x: size.x, y: size.y, z: size.z },
      customGeometry: extrusion.geometry,
    };

    const file = encodeProjectFile({
      project: null, members: [], bodyParts: [part], bodyJoints: [], parts: [], customMaterials: [],
    });
    const reopened = decodeProjectFile(file);
    expect(reopened.bodyParts).toHaveLength(1);
    const restored = reopened.bodyParts[0];
    expect(restored.customGeometry).toBeDefined();
    restored.customGeometry!.computeBoundingBox();
    const restoredSize = new THREE.Vector3();
    restored.customGeometry!.boundingBox!.getSize(restoredSize);
    expect(restoredSize.x).toBeCloseTo(0.1, 5);
    expect(restoredSize.y).toBeCloseTo(0.1, 5);
    expect(restoredSize.z).toBeCloseTo(0.006, 5);
    expect(restored.size.x).toBeCloseTo(0.1, 5);
  });

  it('hands the sketch a payload whose geometry and unit note match the file', () => {
    const prepared = prepareDxfSketchImport(load('square-1inch.dxf'), 'square-1inch.dxf');
    if (prepared.status !== 'ready') throw new Error('expected ready');
    const payload = sketchImportPayloadFrom(prepared);
    expect(payload.sourceUnit).toBe('in');
    expect(payload.unitNote).toMatch(/inches/i);
    expect(payload.extentsMm.width).toBeCloseTo(25.4, 9);
    expect(payload.originOffsetMm).toEqual([0, 0]);
    expect(payload.segments).toHaveLength(4);
  });
});
