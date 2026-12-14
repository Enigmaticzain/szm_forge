/**
 * P09 reference model — independent, deliberately does NOT import the
 * production CSG wrapper from `InteractivePartEditor.tsx`.
 *
 * Purpose: a reviewer-authored model of "one valid cut in physical units"
 * and "an explicit refusal that leaves both sources byte-identical".
 * Licence: original work for this review (MIT, same as the repository).
 *
 * Frame contract under test (copy of the documented 007 rule, not the code):
 *   display frame = metres; a part's stored `position` and mesh vertices are
 *   authored in `obj.lengthUnit`. The boolean result is handed back for
 *   storage on the TARGET, so its vertices must be expressed in the target's
 *   authored unit and centred on the target's own origin (the stored
 *   placement is `position`, the geometry is target-local).
 */
import * as THREE from 'three';
import { Evaluator, Brush, SUBTRACTION, ADDITION, INTERSECTION } from 'three-bvh-csg';

export type Op = 'subtract' | 'union' | 'intersect';
export type Unit = 'mm' | 'm';

export const METRES_PER_UNIT: Readonly<Record<Unit, number>> = Object.freeze({ m: 1, mm: 0.001 });

export interface Part {
  id: string;
  name: string;
  /** Authored unit; undefined models a legacy row with no unit tag. */
  lengthUnit?: Unit;
  /** Authored placement (same unit as lengthUnit). */
  position: { x: number; y: number; z: number };
  /** Authored extents (same unit as lengthUnit). */
  size: { x: number; y: number; z: number };
}

const scaleOf = (p: Part): number => (p.lengthUnit ? METRES_PER_UNIT[p.lengthUnit] : 1);

/**
 * One display-frame mesh per part. Deliberately self-contained: this review
 * job owns the BOOLEAN clause, so the reference model must not inherit the
 * implementation under test (and must still run on a tree without it). The
 * separate test "the reference frame agrees with the production scene
 * boundary" compares this builder with `viewportUnits.buildDisplayMeshes`
 * whenever that module is present.
 */
export function displayMesh(part: Part): THREE.Mesh {
  const s = scaleOf(part);
  const mesh = new THREE.Mesh(
    new THREE.BoxGeometry(part.size.x * s, part.size.y * s, part.size.z * s),
    new THREE.MeshStandardMaterial(),
  );
  mesh.position.set(part.position.x * s, part.position.y * s, part.position.z * s);
  mesh.name = part.name;
  mesh.userData.partId = part.id;
  mesh.updateMatrixWorld(true);
  return mesh;
}

/**
 * Refusal gate. Mirrors the documented rule: an operand whose unit is not
 * recorded cannot be placed in one frame, so the operation is refused and
 * NOTHING is evaluated.
 */
export function gate(target: Part, tool: Part): { ok: true } | { ok: false; reason: string } {
  const unknown = [target, tool].filter(p => !p.lengthUnit);
  if (unknown.length) {
    return {
      ok: false,
      reason:
        `Boolean cancelled: ${unknown.map(p => `"${p.name}"`).join(' and ')} ` +
        'has no recorded length unit, so the operands cannot be placed in one frame. ' +
        'Both parts were left unchanged.',
    };
  }
  return { ok: true };
}

/**
 * Correct evaluation: brushes carry their real world matrix, the result is
 * expressed back in the TARGET's authored frame (unit scale AND placement),
 * so a consumer can store it as `customGeometry` next to the unchanged
 * `position`, exactly like the pre-existing CSG path did.
 */
export function evaluateBooleanReference(target: Part, tool: Part, op: Op): THREE.BufferGeometry {
  const g = gate(target, tool);
  if (!g.ok) throw new Error(g.reason);
  const targetMesh = displayMesh(target);
  const toolMesh = displayMesh(tool);

  const brushA = new Brush(targetMesh.geometry, targetMesh.material as THREE.Material);
  const brushB = new Brush(toolMesh.geometry, toolMesh.material as THREE.Material);
  for (const [brush, mesh] of [[brushA, targetMesh], [brushB, toolMesh]] as const) {
    brush.matrixAutoUpdate = false;
    brush.matrix.copy(mesh.matrixWorld);
    brush.matrixWorld.copy(mesh.matrixWorld);
    brush.matrixWorldNeedsUpdate = false;
  }
  const operation = op === 'union' ? ADDITION : op === 'intersect' ? INTERSECTION : SUBTRACTION;
  const result = new Evaluator().evaluate(brushA, brushB, operation);

  // `three-bvh-csg` returns the result geometry already expressed in the
  // TARGET brush's local frame (it also copies A's world matrix onto the
  // returned brush), so only the unit scale may be applied — re-applying the
  // target's world inverse would shift the stored shape by its placement.
  const toAuthored = new THREE.Matrix4().makeScale(
    1 / scaleOf(target), 1 / scaleOf(target), 1 / scaleOf(target),
  );
  const out = result.geometry.clone();
  out.applyMatrix4(toAuthored);
  out.computeBoundingBox();
  out.computeBoundingSphere();
  return out;
}

/** Closed-mesh volume in authored units^3, independent of any library helper. */
export function meshVolume(geometry: THREE.BufferGeometry): number {
  const position = geometry.getAttribute('position');
  const index = geometry.index;
  const count = index ? index.count : position.count;
  const at = (i: number): [number, number, number] => {
    const j = index ? index.getX(i) : i;
    return [position.getX(j), position.getY(j), position.getZ(j)];
  };
  let volume = 0;
  for (let i = 0; i < count; i += 3) {
    const a = at(i);
    const b = at(i + 1);
    const c = at(i + 2);
    volume += (
      a[0] * (b[1] * c[2] - b[2] * c[1])
      - a[1] * (b[0] * c[2] - b[2] * c[0])
      + a[2] * (b[0] * c[1] - b[1] * c[0])
    ) / 6;
  }
  return Math.abs(volume);
}

export interface Shape {
  volume: number;
  size: { x: number; y: number; z: number };
  centre: { x: number; y: number; z: number };
}

/** Volume, extents and centre of a geometry in its own coordinates. */
export function shapeOf(geometry: THREE.BufferGeometry): Shape {
  geometry.computeBoundingBox();
  const box = geometry.boundingBox!;
  const size = box.getSize(new THREE.Vector3());
  const centre = box.getCenter(new THREE.Vector3());
  return {
    volume: meshVolume(geometry),
    size: { x: size.x, y: size.y, z: size.z },
    centre: { x: centre.x, y: centre.y, z: centre.z },
  };
}
