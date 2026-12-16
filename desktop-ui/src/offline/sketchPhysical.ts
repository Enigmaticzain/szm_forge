/**
 * sketchPhysical.ts — physical units at the sketch → scene boundary.
 *
 * Sketch model coordinates are **millimetres** (assignment 006 makes that the
 * single authored unit). The 3D scene is **metres**. This module is the only
 * place that conversion is allowed to happen on the sketch path, so a 100 mm
 * plate is 0.1 scene units after extrusion, after extrude/save/reopen, and when
 * the persisted part is re-measured.
 */

import type { SketchEntity } from './geometry';

/** Scene (three.js) units are metres. */
export const SKETCH_MM_TO_SCENE_M = 0.001;

/** Convert a millimetre length to scene metres. */
export function mmToSceneM(valueMm: number): number {
  return valueMm * SKETCH_MM_TO_SCENE_M;
}

/** Convert a scene length in metres back to millimetres. */
export function sceneMToMm(valueM: number): number {
  return valueM / SKETCH_MM_TO_SCENE_M;
}

export interface SketchBoundsMm {
  minX: number;
  minY: number;
  maxX: number;
  maxY: number;
  width: number;
  height: number;
}

/**
 * Physical bounds of a sketch, in millimetres.
 *
 * Uses the same convention `createSketchExtrusion` uses for circles: `p1` is
 * the centre and `p2` sits on the rim, so a circle's extent is its diameter.
 */
export function sketchBoundsMm(entities: SketchEntity[]): SketchBoundsMm | null {
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  let seen = false;
  const add = (x: number, y: number) => {
    if (!Number.isFinite(x) || !Number.isFinite(y)) return;
    seen = true;
    if (x < minX) minX = x;
    if (y < minY) minY = y;
    if (x > maxX) maxX = x;
    if (y > maxY) maxY = y;
  };

  for (const ent of entities) {
    if (!ent.p1) continue;
    if (ent.type === 'circle') {
      const r = ent.p2 ? Math.hypot(ent.p2[0] - ent.p1[0], ent.p2[1] - ent.p1[1]) : 0;
      add(ent.p1[0] - r, ent.p1[1] - r);
      add(ent.p1[0] + r, ent.p1[1] + r);
      continue;
    }
    add(ent.p1[0], ent.p1[1]);
    if (ent.p2) add(ent.p2[0], ent.p2[1]);
    if (ent.p3) add(ent.p3[0], ent.p3[1]);
  }
  if (!seen) return null;
  return { minX, minY, maxX, maxY, width: maxX - minX, height: maxY - minY };
}

/** Length of one sketch segment in millimetres (the measurement users read back). */
export function segmentLengthMm(p1: [number, number], p2: [number, number]): number {
  return Math.hypot(p2[0] - p1[0], p2[1] - p1[1]);
}

/**
 * Per-axis extent of a sketch along the X and Y axes. A closed square returns
 * its edge lengths; a rectangular plate returns its true width and height.
 */
export function sketchAxisExtentsMm(entities: SketchEntity[]): { x: number; y: number } | null {
  const bounds = sketchBoundsMm(entities);
  return bounds ? { x: bounds.width, y: bounds.height } : null;
}
