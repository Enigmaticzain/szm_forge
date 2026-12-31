/**
 * viewportUnits.ts — assignment 007: normalize mixed-unit viewport operations.
 *
 * The scene mixes two authoring conventions:
 *
 *   - manual/primitives authored in **millimetres** (the inspector always said
 *     "DIMENSIONS (mm)"), and
 *   - CAD imports authored in **metres** (STEP is read in mm by OCCT and scaled
 *     by 1/1000 at import; sketch extrusions do the same).
 *
 * Storage keeps each part's authored numbers verbatim (`SceneObject.size`,
 * `SceneObject.position`, custom-geometry vertices in `SceneObject.lengthUnit`).
 * This module is the ONE boundary that converts them into a single display
 * frame — metres — and converts edits back. Every viewport (part editor,
 * assembly editor, main 3D view, physics view) and the USD exporter call these
 * helpers, so rendering, picking, distances, gizmo edits, inspector edits and
 * export cannot drift apart again.
 *
 * Rules encoded here:
 *   - `size` is always the part's bounding extent **in authored units**. The
 *     display extent is `size × displayScale`, so a 100 mm cube is 0.1 m and a
 *     10 mm imported cube is 0.01 m — a 10:1 ratio in both the viewport and the
 *     USD file.
 *   - A part saved before unit tagging (`lengthUnit` absent) is *unknown*: the
 *     historical interpretation (scene units = metres) is used so old projects
 *     do not visibly jump, but `unitKnown: false` makes the UI warn before
 *     editing, and mixed-unit operations that depend on knowing the frame
 *     (booleans) refuse instead of guessing.
 *   - Nothing is invented: resolution never rewrites stored numbers.
 */

import * as THREE from 'three';
import type { AssetRefsProject } from './assetRefs';
import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';

import { lengthUnitToMetres, LEGACY_PERSISTED_UNIT, type LengthUnit } from './partContract';
export type { LengthUnit } from './partContract';

/** Metres per authored unit. Single source of truth for every conversion. */
export const METRES_PER_UNIT: Readonly<Record<LengthUnit, number>> = Object.freeze({
  m: lengthUnitToMetres('m'),
  mm: lengthUnitToMetres('mm'),
});

export const MILLIMETRES_PER_METRE = 1000;

/** The one common frame every viewport and the USD export agree on. */
export const DISPLAY_UNIT: LengthUnit = 'm';

/**
 * Interpretation applied to legacy rows that carry no unit tag. Matches the
 * project codec (scene units have always been metric metres) and assignment
 * 005's `LEGACY_PERSISTED_UNIT`, without writing a tag the file never had.
 */
export const LEGACY_UNIT_ASSUMPTION: LengthUnit = LEGACY_PERSISTED_UNIT;

export interface Vec3 { x: number; y: number; z: number; }

export interface UnitResolution {
  /** Unit used for conversion (the assumption when the tag is absent). */
  unit: LengthUnit;
  /** False when the record has no trustworthy unit tag. */
  known: boolean;
}

/** Resolve the authored unit of a scene part without mutating it. */
export function resolveLengthUnit(obj: { lengthUnit?: string }): UnitResolution {
  if (obj.lengthUnit === 'm' || obj.lengthUnit === 'mm') {
    return { unit: obj.lengthUnit, known: true };
  }
  return { unit: LEGACY_UNIT_ASSUMPTION, known: false };
}

/** Human label for an inspector header / status line. */
export function unitLabel(resolution: UnitResolution): string {
  return resolution.known ? resolution.unit : `${resolution.unit} — unit not recorded`;
}

/** Metres per authored unit for a part (the display scale). */
export function displayScaleFor(obj: { lengthUnit?: string }): number {
  return METRES_PER_UNIT[resolveLengthUnit(obj).unit];
}

/** Authored number → display metres. */
export function toDisplayLength(value: number, unit: LengthUnit): number {
  return value * METRES_PER_UNIT[unit];
}

/** Display metres → authored number (the exact inverse of toDisplayLength). */
export function fromDisplayLength(value: number, unit: LengthUnit): number {
  return value / METRES_PER_UNIT[unit];
}

export function toDisplayVec(value: Vec3, unit: LengthUnit): Vec3 {
  const f = METRES_PER_UNIT[unit];
  return { x: value.x * f, y: value.y * f, z: value.z * f };
}

export function fromDisplayVec(value: Vec3, unit: LengthUnit): Vec3 {
  const f = METRES_PER_UNIT[unit];
  return { x: value.x / f, y: value.y / f, z: value.z / f };
}

/** Authored number → millimetres (what the inspector shows). */
export function millimetresFromAuthored(value: number, unit: LengthUnit): number {
  return toDisplayLength(value, unit) * MILLIMETRES_PER_METRE;
}

/** Inspector millimetres → authored number (what storage keeps). */
export function authoredFromMillimetres(valueMm: number, unit: LengthUnit): number {
  return fromDisplayLength(valueMm / MILLIMETRES_PER_METRE, unit);
}

// ── Display scene ───────────────────────────────────────────────────────────

export interface DisplayPart {
  id: string;
  name: string;
  type: SceneObject['type'];
  /** Authored unit actually used for conversion. */
  unit: LengthUnit;
  /** False for legacy rows without a unit tag (edit warnings required). */
  unitKnown: boolean;
  /** Metres per authored unit. */
  scale: number;
  /** Placement in the common display frame (metres). */
  position: Vec3;
  /** Bounding extents in the common display frame (metres). */
  size: Vec3;
  /** The unchanged stored record — the authored numbers live here. */
  authored: SceneObject;
}

export function toDisplayPart(obj: SceneObject): DisplayPart {
  const { unit, known } = resolveLengthUnit(obj);
  const scale = METRES_PER_UNIT[unit];
  return {
    id: obj.id,
    name: obj.name,
    type: obj.type,
    unit,
    unitKnown: known,
    scale,
    position: toDisplayVec(obj.position, unit),
    size: toDisplayVec(obj.size, unit),
    authored: obj,
  };
}

export interface DisplayScene {
  parts: DisplayPart[];
  warnings: string[];
  /** Ids of parts whose unit tag is missing — the UI must warn before editing. */
  legacyIds: string[];
}

/**
 * Convert every tagged part into the common display frame at the scene
 * boundary. Authored numbers are retained (DisplayPart.authored is the same
 * record), so this is a projection, not a migration.
 */
export function buildDisplayScene(objects: readonly SceneObject[]): DisplayScene {
  const parts = objects.map(toDisplayPart);
  const legacy = parts.filter(p => !p.unitKnown);
  const warnings = legacy.map(
    p => `"${p.name}" has no recorded length unit — treated as metres; confirm before editing.`,
  );
  return { parts, warnings, legacyIds: legacy.map(p => p.id) };
}

/** Width / height / depth readout in millimetres, measured from the display frame. */
export function measureDisplayExtentsMm(part: DisplayPart): Vec3 {
  return {
    x: part.size.x * MILLIMETRES_PER_METRE,
    y: part.size.y * MILLIMETRES_PER_METRE,
    z: part.size.z * MILLIMETRES_PER_METRE,
  };
}

/** Centre-to-centre distance between two parts, in millimetres. */
export function measureDisplayDistanceMm(a: DisplayPart, b: DisplayPart): number {
  const dx = b.position.x - a.position.x;
  const dy = b.position.y - a.position.y;
  const dz = b.position.z - a.position.z;
  return Math.sqrt(dx * dx + dy * dy + dz * dz) * MILLIMETRES_PER_METRE;
}

// ── Geometry in the display frame ───────────────────────────────────────────

/** Builds authored-unit geometry (bend/size baked) — injected to avoid a cycle. */
export type AuthoredGeometryBuilder = (obj: SceneObject) => THREE.BufferGeometry;

function primitiveGeometry(obj: SceneObject): THREE.BufferGeometry {
  if (obj.type === 'cylinder') {
    const g = new THREE.CylinderGeometry(0.5, 0.5, 1, 32);
    g.scale(obj.size.x, obj.size.y, obj.size.z);
    return g;
  }
  return new THREE.BoxGeometry(obj.size.x, obj.size.y, obj.size.z);
}

function scaleGeometry(geometry: THREE.BufferGeometry, scale: Vec3): void {
  geometry.scale(scale.x, scale.y, scale.z);
  geometry.computeBoundingBox();
  geometry.computeBoundingSphere();
}

function bboxSize(geometry: THREE.BufferGeometry): Vec3 {
  geometry.computeBoundingBox();
  const box = geometry.boundingBox;
  if (!box) return { x: 0, y: 0, z: 0 };
  return {
    x: box.max.x - box.min.x,
    y: box.max.y - box.min.y,
    z: box.max.z - box.min.z,
  };
}

function safeRatio(target: number, actual: number): number {
  return Math.abs(actual) < 1e-9 ? 1 : target / actual;
}

/**
 * Authored-unit geometry for a part. `size` is authoritative for every type:
 * a chosen size that differs from a custom mesh's own bbox scales the mesh, so
 * gizmo/inspector resizes behave the same for imported and manual parts.
 */
export function authoredUnitGeometry(
  obj: SceneObject,
  buildAuthored: AuthoredGeometryBuilder,
): THREE.BufferGeometry {
  const bent = (obj.type === 'box' || obj.type === 'plate') && (obj.bendAngle ?? 0) > 0;
  if (bent) return buildAuthored(obj);
  if (obj.customGeometry) {
    const geometry = obj.customGeometry.clone();
    const own = bboxSize(geometry);
    scaleGeometry(geometry, {
      x: safeRatio(obj.size.x, own.x),
      y: safeRatio(obj.size.y, own.y),
      z: safeRatio(obj.size.z, own.z),
    });
    return geometry;
  }
  const geometry = primitiveGeometry(obj);
  geometry.computeBoundingBox();
  geometry.computeBoundingSphere();
  return geometry;
}

/**
 * Geometry ready to render in the display frame: vertices in metres, mesh
 * scale always (1,1,1). Baking the scale keeps raycast distances, gizmo
 * translation and CSG operands in the same frame the measurements use.
 */
export function buildDisplayGeometry(
  obj: SceneObject,
  buildAuthored: AuthoredGeometryBuilder,
): THREE.BufferGeometry {
  const geometry = authoredUnitGeometry(obj, buildAuthored);
  scaleGeometry(geometry, {
    x: displayScaleFor(obj),
    y: displayScaleFor(obj),
    z: displayScaleFor(obj),
  });
  geometry.userData = { ...geometry.userData, displayScaled: true };
  return geometry;
}

/** Display-frame geometry → authored numbers (for storing CSG/deform results). */
export function toAuthoredGeometry(
  displayGeometry: THREE.BufferGeometry,
  obj: SceneObject,
): THREE.BufferGeometry {
  const geometry = displayGeometry.clone();
  const inverse = fromDisplayLength(1, resolveLengthUnit(obj).unit);
  scaleGeometry(geometry, { x: inverse, y: inverse, z: inverse });
  return geometry;
}

/** Authored geometry (true size, no unit-box) → display frame. */
export function authoredGeometryToDisplay(
  authoredGeometry: THREE.BufferGeometry,
  obj: SceneObject,
): THREE.BufferGeometry {
  const geometry = authoredGeometry.clone();
  const f = displayScaleFor(obj);
  scaleGeometry(geometry, { x: f, y: f, z: f });
  return geometry;
}

// ── Picking ─────────────────────────────────────────────────────────────────

export interface PickHit {
  partId: string;
  /** Ray distance in display metres. */
  distance: number;
  /** Hit point in millimetres (display frame), what a measurement reports. */
  pointMm: Vec3;
}

/**
 * Build one renderable mesh per part in the display frame. Used by the scenes
 * and by the picking tests so both see identical transforms.
 */
export function buildDisplayMeshes(
  objects: readonly SceneObject[],
  buildAuthored: AuthoredGeometryBuilder,
): Map<string, THREE.Mesh> {
  const meshes = new Map<string, THREE.Mesh>();
  for (const obj of objects) {
    const mesh = new THREE.Mesh(
      buildDisplayGeometry(obj, buildAuthored),
      new THREE.MeshBasicMaterial(),
    );
    const position = toDisplayVec(obj.position, resolveLengthUnit(obj).unit);
    mesh.position.set(position.x, position.y, position.z);
    mesh.quaternion.copy(sceneOrientation(obj.rotation));
    mesh.name = obj.name;
    mesh.userData.partId = obj.id;
    mesh.updateMatrixWorld(true);
    meshes.set(obj.id, mesh);
  }
  return meshes;
}

/** Pick the nearest part along a ray. Distances are display metres. */
export function pickDisplayPart(ray: THREE.Ray, meshes: Iterable<THREE.Mesh>): PickHit | null {
  const raycaster = new THREE.Raycaster(ray.origin, ray.direction.clone().normalize());
  let best: PickHit | null = null;
  for (const mesh of meshes) {
    mesh.updateMatrixWorld(true);
    const intersects = raycaster.intersectObject(mesh, false);
    if (!intersects.length) continue;
    const hit = intersects[0];
    if (!best || hit.distance < best.distance) {
      best = {
        partId: mesh.userData.partId as string,
        distance: hit.distance,
        pointMm: {
          x: hit.point.x * MILLIMETRES_PER_METRE,
          y: hit.point.y * MILLIMETRES_PER_METRE,
          z: hit.point.z * MILLIMETRES_PER_METRE,
        },
      };
    }
  }
  return best;
}

// ── Editing round-trip (gizmo + inspector) ──────────────────────────────────

/** Gizmo translation (display metres) → stored authored placement. */
export function movePartInDisplay(obj: SceneObject, nextPositionM: Vec3): SceneObject {
  const { unit } = resolveLengthUnit(obj);
  return { ...obj, position: fromDisplayVec(nextPositionM, unit) };
}

/** Inspector position edit (millimetres, always) → stored authored placement. */
export function setPartPositionMm(obj: SceneObject, positionMm: Vec3): SceneObject {
  const { unit } = resolveLengthUnit(obj);
  return {
    ...obj,
    position: {
      x: authoredFromMillimetres(positionMm.x, unit),
      y: authoredFromMillimetres(positionMm.y, unit),
      z: authoredFromMillimetres(positionMm.z, unit),
    },
  };
}

/** Inspector size edit (millimetres) → stored authored extents. */
export function setPartSizeMm(obj: SceneObject, sizeMm: Vec3): SceneObject {
  const { unit } = resolveLengthUnit(obj);
  return {
    ...obj,
    size: {
      x: authoredFromMillimetres(sizeMm.x, unit),
      y: authoredFromMillimetres(sizeMm.y, unit),
      z: authoredFromMillimetres(sizeMm.z, unit),
    },
  };
}

/** Gizmo scale drag factor applied to the display extents → authored size. */
export function resizePartInDisplay(obj: SceneObject, factor: Vec3): SceneObject {
  const display = toDisplayPart(obj);
  return setPartSizeMm(obj, {
    x: display.size.x * factor.x * MILLIMETRES_PER_METRE,
    y: display.size.y * factor.y * MILLIMETRES_PER_METRE,
    z: display.size.z * factor.z * MILLIMETRES_PER_METRE,
  });
}

// ── Mixed-unit booleans ─────────────────────────────────────────────────────

export type BooleanGate =
  | { ok: true; mixed: boolean; note: string | null }
  | { ok: false; reason: string };

/**
 * Booleans need a trustworthy frame for both operands. Known units (even
 * different ones) are converted into the display frame, which is correct.
 * A legacy operand has no recorded unit, so the operation is refused
 * explicitly and both sources are left untouched.
 */
export function mixedUnitBooleanGate(target: SceneObject, tool: SceneObject): BooleanGate {
  const resolved = [resolveLengthUnit(target), resolveLengthUnit(tool)];
  const unknown = resolved
    .map((r, i) => (r.known ? null : i === 0 ? target : tool))
    .filter((p): p is SceneObject => p !== null);
  if (unknown.length) {
    return {
      ok: false,
      reason:
        `Boolean cancelled: ${unknown.map(p => `"${p.name}"`).join(' and ')} ` +
        'has no recorded length unit, so the operands cannot be placed in one frame. ' +
        'Both parts were left unchanged.',
    };
  }
  const mixed = resolved[0].unit !== resolved[1].unit;
  return {
    ok: true,
    mixed,
    note: mixed
      ? `Converted "${tool.name}" (${resolved[1].unit}) into "${target.name}" (${resolved[0].unit}) frame for the boolean.`
      : null,
  };
}

/** Re-author a boolean result (display metres) for storage on `target`. */
export function reAuthorBooleanResult(
  displayGeometry: THREE.BufferGeometry,
  target: SceneObject,
): { geometry: THREE.BufferGeometry; sizeMm: Vec3 } {
  const geometry = toAuthoredGeometry(displayGeometry, target);
  const extent = bboxSize(geometry);
  return {
    geometry,
    sizeMm: {
      x: extent.x * METRES_PER_UNIT[resolveLengthUnit(target).unit] * MILLIMETRES_PER_METRE,
      y: extent.y * METRES_PER_UNIT[resolveLengthUnit(target).unit] * MILLIMETRES_PER_METRE,
      z: extent.z * METRES_PER_UNIT[resolveLengthUnit(target).unit] * MILLIMETRES_PER_METRE,
    },
  };
}

// ── Measurement through a real camera (acceptance: two zoom levels) ─────────

export interface ProjectedWidth {
  partId: string;
  /** Width of the part's display-frame bbox projected to normalised device x. */
  widthNdc: number;
  /** Same width in viewport pixels for the given canvas width. */
  widthPx: number;
}

/**
 * Measure how wide each part projects at the moment the scene is rendered.
 * This is the "measured in the viewport" number the acceptance check compares
 * against the USD extents, and it works headlessly (no WebGL context needed).
 */
export function measureProjectedWidths(
  parts: readonly DisplayPart[],
  camera: THREE.PerspectiveCamera,
  canvasWidthPx: number,
): ProjectedWidth[] {
  camera.updateMatrixWorld(true);
  camera.updateProjectionMatrix();
  const results: ProjectedWidth[] = [];
  for (const part of parts) {
    const half = part.size.x / 2;
    const left = new THREE.Vector3(part.position.x - half, part.position.y, part.position.z).project(camera);
    const right = new THREE.Vector3(part.position.x + half, part.position.y, part.position.z).project(camera);
    const widthNdc = Math.abs(right.x - left.x);
    results.push({
      partId: part.id,
      widthNdc,
      widthPx: (widthNdc / 2) * canvasWidthPx,
    });
  }
  return results;
}

/** The part contract uses an axis and degrees. Three and asset records use xyzw. */
export function sceneOrientation(rotation: SceneObject['rotation']): THREE.Quaternion {
  if (!rotation) return new THREE.Quaternion();
  const { axis: { x, y, z }, angleDeg } = rotation;
  const length = Math.hypot(x, y, z);
  if (!length || !Number.isFinite(length) || !Number.isFinite(angleDeg)) throw new Error('Invalid scene rotation.');
  return new THREE.Quaternion().setFromAxisAngle(
    new THREE.Vector3(x / length, y / length, z / length), THREE.MathUtils.degToRad(angleDeg));
}

/** Match only placed proxies. Refs-only assets have their own authored poses. */
export function synchronizeAssetPoses(refs: AssetRefsProject | null, rows: readonly SceneObject[]) {
  if (!refs) return null;
  const parts = new Map(rows.map(row => [row.id, row]));
  let changed = false;
  const assets = refs.assets.map(asset => {
    if (!asset.receiptId) return asset;
    let moved = false;
    const occurrences = asset.occurrences.map(item => {
      const row = parts.get(item.id);
      if (!row) return item;
      const { x, y, z } = toDisplayVec(row.position, resolveLengthUnit(row).unit);
      const translation_m: [number, number, number] = [x, y, z];
      const rotation_xyzw = sceneOrientation(row.rotation).toArray();
      if (!translation_m.every(Number.isFinite)) throw new Error('Invalid scene position.');
      if (translation_m.every((v, i) => v === item.translation_m[i])
        && rotation_xyzw.every((v, i) => v === item.rotation_xyzw[i])) return item;
      moved = changed = true;
      return { ...item, translation_m, rotation_xyzw };
    });
    return moved ? { ...asset, occurrences } : asset;
  });
  return changed ? { ...refs, assets } : refs;
}

export function prepareSnapPreview(ghost: THREE.Mesh, mesh: THREE.Mesh) {
  ghost.geometry = mesh.geometry;
  ghost.scale.copy(mesh.scale);
  ghost.quaternion.copy(mesh.quaternion);
  ghost.visible = false;
}

export function updateHeatmapBounds(mesh: THREE.Mesh) {
  if (!(mesh.material instanceof THREE.ShaderMaterial)) return;
  // The shader samples world Y. Transform the actual vertices, since a
  // rotated local bounding box can overstate the height of a sparse mesh.
  const bounds = new THREE.Box3().setFromObject(mesh, true);
  if (bounds.isEmpty()) return;
  mesh.material.uniforms.uBboxMin.value = bounds.min.y;
  mesh.material.uniforms.uBboxMax.value = bounds.max.y;
}

export function applyJointMotion(mesh: THREE.Object3D, part: SceneObject, pivotMm: Vec3,
  kind: 'motor' | 'hinge', elapsed: number) {
  const rest = toDisplayVec(part.position, resolveLengthUnit(part).unit);
  const center = toDisplayVec(pivotMm, 'mm');
  const pivot = new THREE.Vector3(center.x, center.y, center.z);
  const axis = kind === 'motor' ? new THREE.Vector3(0, 1, 0) : new THREE.Vector3(0, 0, 1);
  const angle = kind === 'motor' ? elapsed * 2 : Math.sin(elapsed * 3) * 0.5;
  // Orbit and orientation use the same world-space delta. Rebuild from
  // the authored pose each frame so pausing or replaying cannot add drift.
  const delta = new THREE.Quaternion().setFromAxisAngle(axis, angle);
  mesh.position.set(rest.x, rest.y, rest.z).sub(pivot).applyQuaternion(delta).add(pivot);
  mesh.quaternion.copy(sceneOrientation(part.rotation)).premultiply(delta);
}
