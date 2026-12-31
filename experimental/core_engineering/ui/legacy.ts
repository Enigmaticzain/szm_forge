// Compatibility guards for the legacy scene projection. No store mutations.
import { createHash } from 'node:crypto';
import type { SceneObject } from '../../../new ui/src/components/BodyDesign/InteractivePartEditor';
import { millimetresFromAuthored } from '../../../new ui/src/offline/viewportUnits';
import { contractFromSceneShapes, convertLength, decodePartContract, shapeFingerprint } from '../../../new ui/src/offline/partContract';
import { encodeProjectFile } from '../../../new ui/src/offline/projectPersistence';
import {
  buildAssemblyReportRequest, computeBomRows, resolveOccurrences, type AssemblyOccurrence,
} from '../../../new ui/src/store/ProjectContext';

export function boxReport(rows: SceneObject[], lookup: (id: string) => {name: string; density: number} | undefined) {
  // Capture each material once, so a lookup cannot change between BOM and CAD.
  const materials = new Map<string, {name: string; density: number}>();
  for (const row of rows) {
    if (row.type !== 'box' || row.customGeometry || row.bendAngle
        || (row.lengthUnit !== 'mm' && row.lengthUnit !== 'm')
        || !Object.values(row.size).every(n => Number.isFinite(n) && n > 0)
        || !Object.values(row.position).every(Number.isFinite)) throw new Error('Expected tagged rigid boxes');
    const id = row.materialId;
    if (!id?.trim()) throw new Error('Unassigned material');
    if (!materials.has(id)) {
      const m = lookup(id);
      if (!m || !Number.isFinite(m.density) || m.density <= 0) throw new Error('Density unavailable');
      materials.set(id, { ...m });
    }
  }
  const material = (id: string) => materials.get(id);
  const occurrences = resolveOccurrences(rows, []);
  const { definitions } = contractFromSceneShapes(rows);
  // The CAD request mapper dispatches on primitive kind. Preserve this field
  // there, but group the BOM by V1 identity instead of the word "box".
  const bom = computeBomRows(occurrences.map((o, i) => ({
    ...o, definitionId: definitions[i].definitionId,
  })), material);
  return { bom, ...buildAssemblyReportRequest(occurrences, material) };
}

// V1 shapeFingerprint intentionally omits vertices. Supplement it for a
// mesh-dependent cache, hashing the persisted geometry apart from the UUID
// that Three.js regenerates on each save.
export function meshKey(row: SceneObject) {
  if (!row.customGeometry || !row.lengthUnit) throw new Error('Missing mesh or units');
  const encoded = encodeProjectFile({
    project: null, members: [], bodyParts: [row], bodyJoints: [], parts: [], customMaterials: [],
  });
  const { data } = JSON.parse(encoded).bodyParts[0].customGeometryJson;
  return createHash('sha256').update(JSON.stringify([row.lengthUnit, shapeFingerprint(row), data])).digest('hex');
}

// V1 two-plate joint metadata is in mm. Stage a separate, normalized primitive
// for compatibility checks. Never infer units for a historical untagged row.
export function plateInMillimetres(row: SceneObject): SceneObject {
  const unit = row.lengthUnit;
  if (row.type !== 'plate' || row.customGeometry || row.bendAngle || (unit !== 'mm' && unit !== 'm')) {
    throw new Error('Expected a tagged, flat primitive plate');
  }
  const mm = (n: number) => unit === 'mm' ? n : millimetresFromAuthored(n, unit);
  const vector = ({ x, y, z }: SceneObject['size']) => ({ x: mm(x), y: mm(y), z: mm(z) });
  return { ...row, lengthUnit: 'mm', position: vector(row.position), size: vector(row.size) };
}

// Read-only view for CAD-document V1 boxes. Never persist a second body row.
// Single principal-axis rotations map exactly to the inspector’s XYZ degrees.
export function cadBoxOccurrences(value: unknown): AssemblyOccurrence[] {
  const contract = decodePartContract(value);
  const defs = new Map(contract.definitions.map(d => [d.definitionId, d]));
  const counts = new Map<string, number>();
  return contract.occurrences.map(({ instanceId, definitionId, placement, name }) => {
    const d = defs.get(definitionId)!;
    const { kind, length, width, height } = d.spec ?? {};
    if (contract.worldFrame !== 'world' || d.frame !== 'definition-local'
        || d.source.kind !== 'cad-document' || kind !== 'box' || Object.keys(d.spec!).length !== 4
        || typeof length !== 'number' || typeof width !== 'number' || typeof height !== 'number'
        || ![length, width, height].every(n => Number.isFinite(n) && n > 0)
        || !d.material.materialId?.trim() || !(d.material.densityKgM3! > 0)) {
      throw new Error('Expected a world-space V1 CAD box with material and density');
    }
    const { x, y, z } = placement.translation;
    const m = (v: number) => convertLength(v, placement.unit, 'm');
    const rotationDeg = { x: 0, y: 0, z: 0 };
    if (placement.rotation) {
      const { axis, angleDeg } = placement.rotation;
      const keys = (['x', 'y', 'z'] as const).filter(k => axis[k] !== 0);
      if (keys.length !== 1) throw new Error('Unsupported rotation axis');
      rotationDeg[keys[0]] = angleDeg * Math.sign(axis[keys[0]]);
    }
    const instanceIndex = counts.get(definitionId) ?? 0;
    counts.set(definitionId, instanceIndex + 1);
    return {
      occurrenceId: instanceId, definitionId, instanceIndex, label: name,
      kind: 'body', materialId: d.material.materialId, unit: d.unit,
      localSize: { x: length, y: width, z: height },
      placement: { x: m(x), y: m(y), z: m(z), rotationDeg },
    };
  });
}
