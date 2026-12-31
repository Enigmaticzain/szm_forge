/**
 * Project persistence — saves the user's session project to localStorage so
 * loaded/created geometry survives a reload (fixes USER_WORKFLOW_FINDINGS P1
 * "Created scene geometry is not persisted as a project").
 *
 * Design rules:
 *  - A failed write must leave the previous complete snapshot intact.
 *  - Versioned payload so future schema changes can migrate instead of
 *    corrupting state.
 */

import * as THREE from 'three';
import { isGearboxStudy, type GearboxStudy } from '../components/mechanical/gearboxOperatingPoint';
import { decodePartContract, reconcileContractWithBodyShapes, type PartContract } from './partContract';
import {
  decodeFamilyDocument,
  validateFamilyDocument,
  type FamilyDocument,
} from './familyOccurrence';
import { synchronizeAssetPoses } from './viewportUnits';
import { decodeAssetRefsProject, type AssetRefsProject } from './assetRefs';
import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';
import type { Joint } from '../components/BodyDesign/BodyDesignLayout';
import type { StructuralMember } from '../workshop/structuralAssembly';
import type { FurniturePart, ProjectState } from '../workshop/furnitureEngine';
import type { CustomMaterial } from './materials';

export interface PersistedSketchModel {
  name: string;
  units: 'mm';
  points: Record<string, { id: string; x: number; y: number; fixed?: boolean; construction?: boolean }>;
  entities: Array<{ id: string; kind: 'line' | 'arc' | 'circle'; points: string[]; construction?: boolean }>;
  constraints: Array<{ id: string; kind: string; refs: string[]; value?: number; label?: string }>;
  parameters: Record<string, number>;
  anchors: Record<string, [number, number]>;
  counter: number;
}

const STORAGE_KEY = 'szm_forge_project_v1';
export const PROJECT_SCHEMA_VERSION = 1;

/** SceneObject with THREE.BufferGeometry converted to plain JSON. */
export interface PersistedSceneObject {
  id: string;
  name: string;
  type: SceneObject['type'];
  lengthUnit?: SceneObject['lengthUnit'];
  assetReceiptId?: string;
  rotation?: SceneObject['rotation'];
  position: { x: number; y: number; z: number };
  size: { x: number; y: number; z: number };
  bendAngle?: number;
  bendAxis?: 'x' | 'y' | 'z';
  /** THREE.BufferGeometry.toJSON() output, if the object had custom geometry. */
  customGeometryJson?: Record<string, unknown>;
  /** Geometry that failed to round-trip is dropped; the part name lands here. */
  droppedCustomGeometry?: true;
  materialId?: string;
}

export interface PersistedProjectV1 {
  version: number;
  savedAt: number;
  project: ProjectState | null;
  members: StructuralMember[];
  bodyParts: PersistedSceneObject[];
  bodyJoints: Joint[];
  /** Legacy v1 field; current project writes leave it empty and never trust cached solver rows. */
  parts: FurniturePart[];
  customMaterials: CustomMaterial[];
  gearboxStudy?: GearboxStudy;
  /**
   * Canonical part/revision contract (assignment 005). Optional: files written
   * before the contract existed load unchanged, and files carrying an unknown
   * future contract version are refused before any storage write.
   */
  partContract?: PartContract | null;
  /**
   * Versioned family definitions and their individual occurrences (assignment
   * 13.001). Optional: files written before families existed load unchanged and
   * are migrated on open. A file that pins a family definition revision this
   * build does not know is refused before any storage write, naming the
   * affected occurrence IDs.
   */
  families?: FamilyDocument | null;
  /** Project asset references; optional for backward-compatible v1 files. */
  assetRefs?: AssetRefsProject | null;
  /** Constrained sketch (assignment 013). Optional for backward compat. */
  sketch?: PersistedSketchModel | null;
}

export interface PersistInput {
  project: ProjectState | null;
  members: StructuralMember[];
  bodyParts: SceneObject[];
  bodyJoints: Joint[];
  parts: FurniturePart[];
  customMaterials: CustomMaterial[];
  gearboxStudy?: GearboxStudy;
  partContract?: PartContract | null;
  families?: FamilyDocument | null;
  assetRefs?: AssetRefsProject | null;
  sketch?: PersistedSketchModel | null;
}

export interface PersistResult {
  ok: boolean;
  /** True when the save succeeded but custom meshes were dropped (quota). */
  degraded?: boolean;
  droppedGeometry: string[];
  error?: string;
  savedAt?: number;
}

export interface LoadResult {
  data: Omit<PersistedProjectV1, 'bodyParts'> & { bodyParts: SceneObject[] } | null;
  warnings: string[];
}

/**
 * THREE's typed primitives (BoxGeometry etc.) serialize as constructor params
 * which BufferGeometryLoader cannot rebuild. Normalize to attribute-level
 * BufferGeometry JSON — the same representation CSG/extrusion results have.
 */
function toAttributeGeometryJson(geo: THREE.BufferGeometry): Record<string, unknown> {
  const plain = new THREE.BufferGeometry();
  for (const [name, attr] of Object.entries(geo.attributes)) {
    if ('isInterleavedBufferAttribute' in attr) {
      const packed = attr.data.array.slice(0, attr.count * attr.itemSize);
      for (let index = 0; index < attr.count; index++) {
        const offset = index * attr.data.stride + attr.offset;
        for (let component = 0; component < attr.itemSize; component++) {
          packed[index * attr.itemSize + component] = attr.data.array[offset + component];
        }
      }
      plain.setAttribute(name, new THREE.BufferAttribute(packed, attr.itemSize, attr.normalized));
    } else {
      plain.setAttribute(name, attr);
    }
  }
  if (!geo.getAttribute('position')) throw new Error('Geometry has no positions.');
  if (geo.index) plain.setIndex(geo.index);
  for (const group of geo.groups) plain.addGroup(group.start, group.count, group.materialIndex);
  return plain.toJSON() as unknown as Record<string, unknown>;
}

function serializeSceneObject(
  obj: SceneObject,
  dropped: string[],
): PersistedSceneObject {
  const out: PersistedSceneObject = {
    id: obj.id,
    name: obj.name,
    type: obj.type,
    lengthUnit: obj.lengthUnit,
    assetReceiptId: obj.assetReceiptId,
    rotation: obj.rotation,
    position: { ...obj.position },
    size: { ...obj.size },
    materialId: obj.materialId,
  };
  if (obj.bendAngle !== undefined) out.bendAngle = obj.bendAngle;
  if (obj.bendAxis) out.bendAxis = obj.bendAxis;

  if (obj.customGeometry) {
    try {
      out.customGeometryJson = toAttributeGeometryJson(obj.customGeometry);
    } catch {
      dropped.push(obj.name);
      out.droppedCustomGeometry = true;
    }
  }
  return out;
}

function deserializeSceneObject(
  p: PersistedSceneObject,
  warnings: string[],
  strict: boolean,
): SceneObject {
  const obj: SceneObject = {
    id: p.id,
    name: p.name,
    type: p.type,
    lengthUnit: p.lengthUnit,
    assetReceiptId: p.assetReceiptId,
    rotation: p.rotation,
    position: p.position ?? { x: 0, y: 0, z: 0 },
    size: p.size ?? { x: 0.1, y: 0.1, z: 0.1 },
    bendAngle: p.bendAngle,
    bendAxis: p.bendAxis,
    materialId: p.materialId,
  };
  if (p.customGeometryJson) {
    try {
      if (strict) validateGeometryJson(p.customGeometryJson);
      const geometry = new THREE.BufferGeometryLoader().parse(p.customGeometryJson);
      const position = geometry.getAttribute('position');
      if (!position || position.itemSize !== 3 || !position.count) throw new Error('Invalid mesh positions.');
      for (let index = 0; index < position.count; index++) {
        if (!Number.isFinite(position.getX(index)) || !Number.isFinite(position.getY(index))
          || !Number.isFinite(position.getZ(index))) throw new Error('Invalid mesh vertex.');
      }
      if (geometry.index && !geometry.index.array.every(index =>
        Number.isInteger(index) && index >= 0 && index < position.count)) {
        throw new Error('Invalid mesh index.');
      }
      obj.customGeometry = geometry;
    } catch {
      warnings.push(`Geometry of "${p.name}" could not be restored; primitive shape was kept.`);
    }
  } else if (p.droppedCustomGeometry) {
    warnings.push(`Custom geometry of "${p.name}" was not saved (storage limits); primitive shape was kept.`);
  }
  return obj;
}

// A legacy definition is a snapshot of an editable scene row. Reconcile
// before exposing the project to inspectors, solvers or recovery storage.
// Standalone CAD documents have their own revision and placement authority.
function validatedContract(value: unknown, rows: SceneObject[], materials: CustomMaterial[]): PartContract {
  const contract = decodePartContract(value);
  if (!contract.definitions.some(d => d.source.kind === 'legacy-scene-object')) return contract;
  // Reconcile with the same normalized catalogue that is written to the file.
  // Otherwise a legacy row can save a contract keyed by missing provenance,
  // while the decoder immediately reconciles it to a different revision.
  return reconcileContractWithBodyShapes(contract, rows, normalizeCustomMaterials(materials));
}

function buildPayload(input: PersistInput) {
  const danglingJoint = findDanglingJointEndpoint(input.bodyParts, input.bodyJoints);
  if (danglingJoint) throw new Error(`${danglingJoint} Existing recovery snapshot was not changed.`);
  const incompatibleJoint = findIncompatibleTwoPlateJoint(
    input.bodyParts as unknown as Array<Record<string, unknown>>,
    input.bodyJoints as unknown as Array<Record<string, unknown>>,
  );
  if (incompatibleJoint) throw new Error(incompatibleJoint);
  const droppedGeometry: string[] = [];
  const payload: PersistedProjectV1 = {
    version: PROJECT_SCHEMA_VERSION,
    savedAt: Date.now(),
    project: input.project,
    members: input.members,
    bodyParts: input.bodyParts.map(o => serializeSceneObject(o, droppedGeometry)),
    bodyJoints: input.bodyJoints,
    parts: retainedParts(input.project, input.parts),
    customMaterials: normalizeCustomMaterials(input.customMaterials),
    gearboxStudy: input.gearboxStudy,
    sketch: input.sketch ?? null,
  };
  if (input.partContract != null) {
    // Re-validate on every write: an invalid or future contract version must
    // refuse the save instead of producing a file this build cannot read back.
    payload.partContract = validatedContract(input.partContract, input.bodyParts, input.customMaterials);
  }
  if (input.families != null) {
    // Family definitions and occurrence overrides are re-validated (including
    // content keys and pinned revisions) before the snapshot is replaced.
    payload.families = validateFamilyDocument(input.families);
  }
  if (input.assetRefs != null) {
    // Validate before JSON serialization/storage; invalid future sections must
    // leave the previous recovery snapshot untouched.
    payload.assetRefs = synchronizeAssetPoses(decodeAssetRefsProject(input.assetRefs), input.bodyParts);
  }
  return { payload, droppedGeometry };
}

export const MAX_PROJECT_FILE_BYTES = 20 * 1024 * 1024;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function validateGeometryJson(geometry: Record<string, unknown>) {
  const { data } = geometry;
  if (!isRecord(data) || !isRecord(data.attributes)) throw new Error('Invalid geometry data.');
  const isAttribute = (value: unknown) => isRecord(value)
    && Array.isArray(value.array)
    && Number.isInteger(value.itemSize)
    && Number(value.itemSize) >= 1 && Number(value.itemSize) <= 16
    && value.array.length % Number(value.itemSize) === 0
    && value.array.every(Number.isFinite)
    && !value.isInterleavedBufferAttribute && !value.isInstancedBufferAttribute;

  for (const [key, attribute] of Object.entries(data.attributes)) {
    if (key in Object.prototype || !isAttribute(attribute)) throw new Error('Invalid geometry attribute.');
  }
  const position = data.attributes.position;
  if (!isRecord(position) || position.itemSize !== 3 || !Array.isArray(position.array)
    || position.array.length === 0) throw new Error('Invalid mesh positions.');
  if (data.index !== undefined) {
    if (!isRecord(data.index) || !Array.isArray(data.index.array)
      || (data.index.type !== 'Uint16Array' && data.index.type !== 'Uint32Array')) {
      throw new Error('Invalid geometry index.');
    }
    const vertexCount = position.array.length / 3;
    const maxIndex = data.index.type === 'Uint16Array' ? 0xffff : 0xffffffff;
    if (!data.index.array.every(index =>
      Number.isInteger(index) && index >= 0 && index < vertexCount && index <= maxIndex)) {
      throw new Error('Invalid geometry index.');
    }
  }
  // The project codec emits plain attribute buffers and optional material groups.
  if (data.morphAttributes !== undefined || data.drawcalls !== undefined || data.offsets !== undefined
    || (data.groups !== undefined && (!Array.isArray(data.groups) || !data.groups.every(group =>
      hasFields(group, [], ['start', 'count', 'materialIndex'])
      && [group.start, group.count, group.materialIndex].every(Number.isInteger))))) {
    throw new Error('Unsupported geometry metadata.');
  }
}

function hasFields(
  value: unknown,
  strings: readonly string[],
  numbers: readonly string[],
): value is Record<string, unknown> {
  return isRecord(value)
    && strings.every(key => typeof value[key] === 'string')
    && numbers.every(key => Number.isFinite(value[key]));
}

const LEGACY_MATERIAL_SOURCE = 'Legacy project material; provenance not recorded';

/**
 * Normalize the pre-provenance v1 material shape without promoting it to an
 * authored fact. New writes use the same boundary, so an incomplete runtime
 * input cannot be saved in a shape that the decoder would later reinterpret.
 */
function normalizeCustomMaterials(value: unknown): CustomMaterial[] {
  if (!Array.isArray(value)) throw new Error('Project field "customMaterials" must be an array.');
  return value.map((entry, index) => {
    if (!isRecord(entry)) throw new Error(`Invalid project record at customMaterials[${index}].`);
    const hasSource = entry.source !== undefined;
    const hasProvenance = entry.provenance !== undefined;
    if (hasSource !== hasProvenance) {
      throw new Error(`Material at customMaterials[${index}] must provide both source and provenance.`);
    }
    const normalized: Record<string, unknown> = {
      ...entry,
      source: hasSource ? entry.source : LEGACY_MATERIAL_SOURCE,
      provenance: hasProvenance ? entry.provenance : 'unverified',
    };
    const valid = hasFields(
      normalized,
      ['id', 'name', 'source', 'color', 'category'],
      ['density', 'yieldStrength', 'restitution'],
    )
      && typeof normalized.id === 'string' && normalized.id.trim().length > 0
      && typeof normalized.name === 'string' && normalized.name.trim().length > 0
      && typeof normalized.source === 'string' && normalized.source.trim().length > 0
      && (normalized.provenance === 'authored' || normalized.provenance === 'unverified')
      && typeof normalized.density === 'number' && normalized.density > 0
      && typeof normalized.yieldStrength === 'number' && normalized.yieldStrength >= 0
      && typeof normalized.restitution === 'number'
      && normalized.restitution >= 0 && normalized.restitution <= 1;
    if (!valid) throw new Error(`Invalid material at customMaterials[${index}].`);
    return normalized as unknown as CustomMaterial;
  });
}

const coordinates = ['x', 'y', 'z'] as const;
const furnitureTypes = ['table', 'chair', 'ladder', 'motor'];
const analysisFields = ['stress_MPa', 'yield_MPa', 'stressRatio'] as const;

/**
 * Only explicit motor-unavailable rows are safe to restore without a solver
 * input revision. Structural result rows remain legacy cache data and are
 * discarded, while motor authored records survive file/recovery round trips.
 */
function retainedParts(project: ProjectState | null, parts: FurniturePart[]): FurniturePart[] {
  if (project?.furnitureType !== 'motor') return [];
  return parts.filter(part => part.status === 'UNAVAILABLE'
    && analysisFields.every(field => part[field] == null));
}

function validateRows(
  rows: unknown,
  field: string,
  valid: (row: unknown) => boolean,
  uniqueIds = false,
) {
  if (!Array.isArray(rows)) throw new Error(`Project field "${field}" must be an array.`);
  const ids = new Set<string>();
  rows.forEach((row, index) => {
    if (!valid(row)) throw new Error(`Invalid project record at ${field}[${index}].`);
    if (uniqueIds) {
      if (!row.id || ids.has(row.id)) throw new Error(`Missing or duplicate ID at ${field}[${index}].`);
      ids.add(row.id);
    }
  });
}

export function validateCircuitProject(value: unknown): void {
  if (!isRecord(value)) throw new Error('Invalid circuit project.');
  validateRows(value.components, 'circuit.components', row =>
    hasFields(row, ['id', 'type', 'value', 'label'], ['x', 'y', 'rotation'])
    && String(row.id).trim().length > 0 && String(row.type).trim().length > 0
    && ['rpm', 'torque', 'teeth', 'diameter', 'turns', 'magneticStrength', 'x', 'y', 'rotation'].every(key =>
      row[key] === undefined || Number.isFinite(row[key]))
    && (row.rpm === undefined || Number(row.rpm) >= 0)
    && (row.teeth === undefined || Number(row.teeth) > 0)
    && (row.diameter === undefined || Number(row.diameter) > 0)
    && (row.turns === undefined || Number(row.turns) >= 0)
    && (row.direction === undefined || row.direction === 'cw' || row.direction === 'ccw')
    && ['material', 'lubricant', 'chainStartId', 'chainEndId'].every(key =>
      row[key] === undefined || typeof row[key] === 'string'), true);
  validateRows(value.wires, 'circuit.wires', row =>
    hasFields(row, ['id'], ['startX', 'startY', 'endX', 'endY'])
    && String(row.id).trim().length > 0, true);
  validateRows(value.chains, 'circuit.chains', row =>
    hasFields(row, ['id', 'startSprocketId', 'endSprocketId'], ['startAngle', 'endAngle'])
    && String(row.id).trim().length > 0
    && String(row.startSprocketId).trim().length > 0
    && String(row.endSprocketId).trim().length > 0, true);

  const componentIds = new Set((value.components as Array<{ id: string }>).map(row => row.id));
  for (const chain of value.chains as Array<{ startSprocketId: string; endSprocketId: string }>) {
    if (!componentIds.has(chain.startSprocketId) || !componentIds.has(chain.endSprocketId)
      || chain.startSprocketId === chain.endSprocketId) {
      throw new Error('Invalid circuit chain reference.');
    }
  }
}

/**
 * Find the first project joint whose endpoint no longer resolves to a body
 * occurrence. Shared by decode, save and export so dangling mates never enter
 * a committed project and a failed restore cannot replace recovery bytes.
 */
export function findDanglingJointEndpoint(
  bodyParts: ReadonlyArray<{ id: string }>,
  bodyJoints: ReadonlyArray<{ id: string; partAId: string; partBId: string }>,
): string | null {
  const partIds = new Set(bodyParts.map(part => part.id));
  for (const joint of bodyJoints) {
    if (joint.partAId === joint.partBId) return `Joint "${joint.id}" references the same part twice.`;
    for (const endpoint of ['partAId', 'partBId'] as const) {
      const partId = joint[endpoint];
      if (!partIds.has(partId)) {
        return `Joint "${joint.id}" references missing part "${partId}" at ${endpoint}.`;
      }
    }
  }
  return null;
}

/** Reject malformed or incompatible committed two-plate records on import/save. */
function findIncompatibleTwoPlateJoint(
  bodyParts: ReadonlyArray<Record<string, unknown>>,
  bodyJoints: ReadonlyArray<Record<string, unknown>>,
): string | null {
  const partById = new Map(bodyParts.map(part => [part.id, part]));
  const readVector = (value: unknown) => hasFields(value, [], coordinates)
    ? { x: Number(value.x), y: Number(value.y), z: Number(value.z) } : null;
  const dot = (a: { x: number; y: number; z: number }, b: { x: number; y: number; z: number }) =>
    a.x * b.x + a.y * b.y + a.z * b.z;
  const norm = (value: { x: number; y: number; z: number }) => Math.hypot(value.x, value.y, value.z);
  const distance = (a: { x: number; y: number; z: number }, b: { x: number; y: number; z: number }) =>
    Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z);
  const mismatch = (joint: Record<string, unknown>, code: string, message: string) =>
    `${code}: Joint "${String(joint.id)}" ${message}`;

  for (const joint of bodyJoints) {
    if (joint.type !== 'two_plate_bolt' && joint.jointSchema !== 'szm.two-plate-bolt/v1') continue;
    if (joint.type !== 'two_plate_bolt' || joint.jointSchema !== 'szm.two-plate-bolt/v1' || joint.committed !== true) {
      return mismatch(joint, 'E_TWO_PLATE_SCHEMA', 'has an unknown or uncommitted two-plate schema.');
    }
    const tolerance = joint.placementToleranceMm;
    if (!Number.isFinite(tolerance) || Number(tolerance) <= 0) {
      return mismatch(joint, 'E_PLACEMENT_TOLERANCE', 'has no positive finite placement tolerance.');
    }
    if (joint.holeDiameterMm !== 9) {
      return mismatch(joint, 'E_CLEARANCE_HOLE_SIZE', 'does not use the supported 9 mm M8 clearance port.');
    }

    const baseId = joint.partAId;
    const movingId = joint.partBId;
    if (typeof baseId !== 'string' || typeof movingId !== 'string' || baseId === movingId) {
      return mismatch(joint, 'E_MISSING_PART_REFERENCE', 'must reference two distinct plate occurrences.');
    }
    const basePart = partById.get(baseId);
    const movingPart = partById.get(movingId);
    let baseThicknessMm = 0;
    let movingThicknessMm = 0;
    let baseThicknessAxis = '';
    let movingThicknessAxis = '';
    for (const [role, part] of [['base', basePart], ['moving', movingPart]] as const) {
      if (!part || part.type !== 'plate') {
        return mismatch(joint, 'E_MISSING_PART_REFERENCE', `references a missing or non-plate ${role} part.`);
      }
      const size = readVector(part.size);
      if (!size || Object.values(size).some(value => value <= 0)) {
        return mismatch(joint, 'E_PLATE_DIMENSIONS', `has invalid ${role} plate dimensions.`);
      }
      const dimensions = coordinates.map(axis => ({ axis, value: size[axis] })).sort((a, b) => a.value - b.value);
      const [thickness, next] = dimensions;
      if (Math.abs(next.value - thickness.value) <= 1e-9
          || Math.abs(thickness.value - 6) > Number(tolerance)) {
        return mismatch(joint, 'E_PLATE_THICKNESS', `has an ambiguous or incompatible ${role} plate thickness.`);
      }
      if (role === 'base') {
        baseThicknessMm = thickness.value;
        baseThicknessAxis = thickness.axis;
      } else {
        movingThicknessMm = thickness.value;
        movingThicknessAxis = thickness.axis;
      }
      const inPlane = coordinates.filter(axis => axis !== thickness.axis);
      if (inPlane.some(axis => size[axis] <= Number(joint.holeDiameterMm) + 2 * Number(tolerance))) {
        return mismatch(joint, 'E_CLEARANCE_HOLE_EDGE', `has a 9 mm port that intersects the ${role} plate edge.`);
      }
      // Earlier v1 projects had no drilled-plate metadata. When present, the
      // recorded CAD datum and the occurrence-local port must describe one bore.
      if (joint.holes !== undefined) {
        const bore = isRecord(joint.holes) ? joint.holes[role] : null;
        const ids = ['documentId', 'datumId', 'featureId'];
        const fields = ['revision', 'xMm', 'yMm', 'diameterMm', 'widthMm', 'heightMm', 'thicknessMm', 'spinDeg'];
        const margin = Math.min(0.05, Number(tolerance));
        const [u, v] = inPlane;
        if (!hasFields(bore, ids, fields) || ids.some(key => !String(bore[key]).trim())
            || !Number.isSafeInteger(bore.revision) || Number(bore.revision) < 1
            || bore.diameterMm !== joint.holeDiameterMm
            || Math.abs(Number(bore.widthMm) - size[u]) > margin
            || Math.abs(Number(bore.heightMm) - size[v]) > margin
            || Math.abs(Number(bore.thicknessMm) - thickness.value) > margin
            || Math.abs(Number(bore.xMm)) + Number(bore.diameterMm) / 2 + margin >= size[u] / 2
            || Math.abs(Number(bore.yMm)) + Number(bore.diameterMm) / 2 + margin >= size[v] / 2) {
          return mismatch(joint, 'E_MATE_BORE_REFERENCE', `has invalid ${role} drilled-plate metadata.`);
        }
        // The in-plane axes are x,z for a Y-normal plate, so their handedness reverses.
        const angle = Number(bore.spinDeg) * (Math.PI / 180) * (thickness.axis === 'y' ? -1 : 1);
        const expected = { x: 0, y: 0, z: 0 };
        expected[u] = Number(bore.xMm) * Math.cos(angle) - Number(bore.yMm) * Math.sin(angle);
        expected[v] = Number(bore.xMm) * Math.sin(angle) + Number(bore.yMm) * Math.cos(angle);
        const port = isRecord(joint.ports) ? joint.ports[role + 'Hole'] : null;
        const origin = isRecord(port) ? readVector(port.localOriginMm) : null;
        if (!origin || distance(origin, expected) > margin) {
          return mismatch(joint, 'E_MATE_BORE_REFERENCE', `has a ${role} bore inconsistent with its rotated datum.`);
        }
      }
    }

    if (!isRecord(joint.hardware) || !isRecord(joint.hardware.bolt)
        || !isRecord(joint.hardware.washer) || !isRecord(joint.hardware.nut)) {
      return mismatch(joint, 'E_HARDWARE_REFERENCE', 'is missing bolt, washer or nut data.');
    }
    const { bolt, washer, nut } = joint.hardware;
    if (bolt.designation !== 'M8' || bolt.pitchMm !== 1.25 || bolt.diameterMm !== 8
        || bolt.hand !== 'right' || !Number.isFinite(bolt.lengthMm) || Number(bolt.lengthMm) <= 0
        || nut.designation !== 'M8' || nut.pitchMm !== 1.25) {
      return mismatch(joint, 'E_HARDWARE_REFERENCE', 'does not use the supported right-hand M8×1.25 bolt and nut.');
    }
    if (nut.hand !== bolt.hand) {
      return mismatch(joint, 'E_THREAD_HAND_MISMATCH', 'has an opposite-handed nut; bolt and nut threads must match.');
    }
    if (washer.outerDiameterMm !== 16 || washer.innerDiameterMm !== 8.4 || washer.thicknessMm !== 1.6
        || nut.acrossFlatsMm !== 13 || nut.heightMm !== 6.5) {
      return mismatch(joint, 'E_HARDWARE_REFERENCE', 'has incompatible M8 washer or nut dimensions.');
    }
    const boltProjectionMm = Number(bolt.lengthMm) - baseThicknessMm - movingThicknessMm
      - Number(washer.thicknessMm) - Number(nut.heightMm);
    if (boltProjectionMm + Number(tolerance) < Number(bolt.pitchMm)) {
      return mismatch(joint, 'E_BOLT_LENGTH_INCOMPATIBLE', 'does not leave at least one M8 thread pitch beyond the washer/nut grip stack.');
    }
    if (bolt.lengthMm !== 22) {
      return mismatch(joint, 'E_HARDWARE_REFERENCE', 'does not match the supported M8×1.25×22 mm catalog bolt.');
    }

    const ports = joint.ports;
    if (!isRecord(ports) || !isRecord(ports.baseFace) || !isRecord(ports.movingFace)
        || !isRecord(ports.baseHole) || !isRecord(ports.movingHole)) {
      return mismatch(joint, 'E_MATE_PORT_REFERENCE', 'is missing a seating-face or clearance-hole port.');
    }
    const frames = [ports.baseFace, ports.movingFace, ports.baseHole, ports.movingHole];
    const frameIds = ['mating-face', 'mating-face', 'hole-axis', 'hole-axis'];
    const frameOccurrences = [
      `occ:${String(joint.id)}:base-plate`, `occ:${String(joint.id)}:moving-plate`,
      `occ:${String(joint.id)}:base-plate`, `occ:${String(joint.id)}:moving-plate`,
    ];
    const parsed = frames.map((frame, index) => ({
      id: frame.id,
      occurrenceId: frame.occurrenceId,
      origin: readVector(frame.localOriginMm),
      axis: readVector(frame.axis),
      reference: readVector(frame.referenceMm),
      expectedId: frameIds[index],
      expectedOccurrenceId: frameOccurrences[index],
    }));
    if (parsed.some(frame => frame.id !== frame.expectedId || frame.occurrenceId !== frame.expectedOccurrenceId
        || !frame.origin || !frame.axis || !frame.reference
        || !Number.isFinite(norm(frame.axis)) || !Number.isFinite(norm(frame.reference))
        || norm(frame.axis) <= 1e-12 || norm(frame.reference) <= 1e-12
        || Math.abs(dot(frame.axis!, frame.reference!)) > 1e-8 * norm(frame.axis!) * norm(frame.reference!))) {
      return mismatch(joint, 'E_MATE_PORT_REFERENCE', 'contains a missing, unstable, non-finite, zero-direction or non-orthogonal occurrence-local port frame.');
    }
    const [baseFace, movingFace, baseHole, movingHole] = parsed;
    const normalized = parsed.map(frame => {
      const length = norm(frame.axis!);
      return { x: frame.axis!.x / length, y: frame.axis!.y / length, z: frame.axis!.z / length };
    });
    const cosine = Math.cos(1e-6);
    if (dot(normalized[0], normalized[1]) > -cosine
        || dot(normalized[2], normalized[3]) < cosine
        || dot(normalized[0], normalized[2]) < cosine
        || dot(normalized[1], normalized[3]) > -cosine) {
      return mismatch(joint, 'E_MATE_DIRECTION_INCONSISTENT', 'has inconsistent seating-face or hole-axis directions.');
    }

    const committed = joint.committedPositionsMm;
    const authored = joint.authoredPositionsMm;
    const baseCenter = isRecord(committed) ? readVector(committed.base) : null;
    const movingCenter = isRecord(committed) ? readVector(committed.moving) : null;
    const authoredBase = isRecord(authored) ? readVector(authored.base) : null;
    const authoredMoving = isRecord(authored) ? readVector(authored.moving) : null;
    if (!baseCenter || !movingCenter || !authoredBase || !authoredMoving) {
      return mismatch(joint, 'E_COMMITTED_POSE', 'has missing or non-finite authored/committed plate positions.');
    }
    const basePartPosition = basePart ? readVector(basePart.position) : null;
    const movingPartPosition = movingPart ? readVector(movingPart.position) : null;
    if (!basePartPosition || !movingPartPosition
        || distance(authoredBase, basePartPosition) > Number(tolerance)
        || distance(authoredMoving, movingPartPosition) > Number(tolerance)
        || distance(baseCenter, authoredBase) > Number(tolerance)) {
      return mismatch(joint, 'E_COMMITTED_POSE', 'does not preserve authored part positions or the grounded base plate pose.');
    }
    const add = (a: { x: number; y: number; z: number }, b: { x: number; y: number; z: number }) =>
      ({ x: a.x + b.x, y: a.y + b.y, z: a.z + b.z });
    const subtract = (a: { x: number; y: number; z: number }, b: { x: number; y: number; z: number }) =>
      ({ x: a.x - b.x, y: a.y - b.y, z: a.z - b.z });
    const scale = (a: { x: number; y: number; z: number }, factor: number) =>
      ({ x: a.x * factor, y: a.y * factor, z: a.z * factor });
    const baseFaceWorld = add(baseCenter, baseFace.origin!);
    const movingFaceWorld = add(movingCenter, movingFace.origin!);
    const jointPosition = readVector(joint.position);
    if (!jointPosition || distance(jointPosition, baseFaceWorld) > Number(tolerance)) {
      return mismatch(joint, 'E_COMMITTED_POSE', 'does not place the committed joint marker on the grounded base seating face.');
    }
    if (distance(baseFaceWorld, movingFaceWorld) > Number(tolerance)) {
      return mismatch(joint, 'E_FACE_GAP', 'has mating faces separated beyond placement tolerance.');
    }
    const baseHoleWorld = add(baseCenter, baseHole.origin!);
    const movingHoleWorld = add(movingCenter, movingHole.origin!);
    const holeDelta = subtract(movingHoleWorld, baseHoleWorld);
    const axial = dot(holeDelta, normalized[2]);
    const radialOffset = Math.sqrt(Math.max(0, dot(holeDelta, holeDelta) - axial * axial));
    if (radialOffset > Number(tolerance)) {
      return mismatch(joint, 'E_HOLE_AXIS_OFFSET', 'has clearance-hole axes outside placement tolerance.');
    }
    const expectedHoleAxis = coordinates.map(axis => axis === baseThicknessAxis ? 1 : 0);
    const holeAxisVector = normalized[2];
    if (Math.abs(holeAxisVector.x * expectedHoleAxis[0] + holeAxisVector.y * expectedHoleAxis[1]
        + holeAxisVector.z * expectedHoleAxis[2]) < cosine
        || movingThicknessAxis !== baseThicknessAxis
        || Math.abs(movingThicknessMm - baseThicknessMm) > Number(tolerance)) {
      return mismatch(joint, 'E_PLATE_ORIENTATION', 'has nonparallel plate thickness axes or clearance bores that are not normal to the plates.');
    }
    const baseFaceDelta = subtract(baseFace.origin!, baseHole.origin!);
    const movingFaceDelta = subtract(movingFace.origin!, movingHole.origin!);
    const baseFaceAxial = dot(baseFaceDelta, normalized[2]);
    const movingFaceAxial = dot(movingFaceDelta, normalized[2]);
    const baseFaceRadial = Math.sqrt(Math.max(0, dot(baseFaceDelta, baseFaceDelta) - baseFaceAxial * baseFaceAxial));
    const movingFaceRadial = Math.sqrt(Math.max(0, dot(movingFaceDelta, movingFaceDelta) - movingFaceAxial * movingFaceAxial));
    if (baseFaceRadial > Number(tolerance) || movingFaceRadial > Number(tolerance)
        || Math.abs(baseFaceAxial - baseThicknessMm / 2) > Number(tolerance)
        || Math.abs(movingFaceAxial + movingThicknessMm / 2) > Number(tolerance)) {
      return mismatch(joint, 'E_MATE_DATUM_OFFSET', 'does not place each occurrence-local clearance-hole axis at the center of its plate face datum.');
    }
    if (!Array.isArray(joint.occurrences) || joint.occurrences.length !== 5) {
      return mismatch(joint, 'E_OCCURRENCE_IDENTITY', 'must preserve two plates and three hardware occurrences.');
    }
    const roles = ['base-plate', 'moving-plate', 'bolt', 'washer', 'nut'];
    const occurrenceParts = [
      baseId, movingId, 'builtin:M8x1.25:right:hex-bolt-22',
      'builtin:M8:plain-washer', 'builtin:M8x1.25:right:hex-nut',
    ];
    const ids = new Set<string>();
    const occurrencePositions: Array<{ x: number; y: number; z: number }> = [];
    const occurrenceDimensions: Array<Record<string, unknown>> = [];
    for (let index = 0; index < roles.length; index += 1) {
      const occurrence = joint.occurrences[index];
      if (!isRecord(occurrence) || occurrence.role !== roles[index]
          || occurrence.occurrenceId !== `occ:${String(joint.id)}:${roles[index]}`
          || occurrence.partId !== occurrenceParts[index]
          || ids.has(String(occurrence.occurrenceId))
          || !isRecord(occurrence.pose) || !readVector(occurrence.pose.positionMm)
          || !readVector(occurrence.pose.axis) || !isRecord(occurrence.dimensionsMm)
          || Object.values(occurrence.dimensionsMm).some(value => !Number.isFinite(value))) {
        return mismatch(joint, 'E_OCCURRENCE_IDENTITY', `has an invalid or unstable ${roles[index]} occurrence.`);
      }
      ids.add(String(occurrence.occurrenceId));
      const occurrencePosition = readVector(occurrence.pose.positionMm)!;
      const occurrenceAxis = readVector(occurrence.pose.axis)!;
      if (Math.abs(norm(occurrenceAxis) - 1) > 1e-8
          || Math.abs(dot(occurrenceAxis, normalized[2])) < cosine) {
        return mismatch(joint, 'E_OCCURRENCE_POSE', `has a non-unit or misdirected ${roles[index]} occurrence axis.`);
      }
      occurrencePositions.push(occurrencePosition);
      occurrenceDimensions.push(occurrence.dimensionsMm);
    }
    const expectedPositions = [
      baseCenter,
      movingCenter,
      add(baseHoleWorld, scale(normalized[2], -baseThicknessMm / 2)),
      add(movingHoleWorld, scale(normalized[2], movingThicknessMm / 2 + Number(washer.thicknessMm) / 2)),
      add(movingHoleWorld, scale(normalized[2], movingThicknessMm / 2
        + Number(washer.thicknessMm) + Number(nut.heightMm) / 2)),
    ];
    for (let index = 0; index < expectedPositions.length; index += 1) {
      if (distance(occurrencePositions[index], expectedPositions[index]) > Number(tolerance)) {
        return mismatch(joint, 'E_OCCURRENCE_POSE', `has a ${roles[index]} occurrence outside its committed stack position.`);
      }
    }
    if (Math.abs(Number(occurrenceDimensions[0].thicknessMm) - baseThicknessMm) > Number(tolerance)
        || Math.abs(Number(occurrenceDimensions[1].thicknessMm) - movingThicknessMm) > Number(tolerance)) {
      return mismatch(joint, 'E_OCCURRENCE_POSE', 'has plate occurrence thicknesses inconsistent with the part references.');
    }
    if (Math.abs(Number(occurrenceDimensions[2].diameterMm) - Number(bolt.diameterMm)) > Number(tolerance)
        || !Number.isFinite(occurrenceDimensions[2].lengthMm)
        || Math.abs(Number(occurrenceDimensions[2].lengthMm) - Number(bolt.lengthMm)) > Number(tolerance)) {
      return mismatch(joint, 'E_OCCURRENCE_POSE', 'has a bolt occurrence with incompatible shank diameter or length.');
    }
    if (Math.abs(Number(occurrenceDimensions[3].outerDiameterMm) - Number(washer.outerDiameterMm)) > Number(tolerance)
        || Math.abs(Number(occurrenceDimensions[3].innerDiameterMm) - Number(washer.innerDiameterMm)) > Number(tolerance)
        || Math.abs(Number(occurrenceDimensions[3].thicknessMm) - Number(washer.thicknessMm)) > Number(tolerance)) {
      return mismatch(joint, 'E_OCCURRENCE_POSE', 'has an incompatible washer occurrence.');
    }
    if (Math.abs(Number(occurrenceDimensions[4].acrossFlatsMm) - Number(nut.acrossFlatsMm)) > Number(tolerance)
        || Math.abs(Number(occurrenceDimensions[4].heightMm) - Number(nut.heightMm)) > Number(tolerance)) {
      return mismatch(joint, 'E_OCCURRENCE_POSE', 'has an incompatible nut occurrence.');
    }
    if (!isRecord(joint.mateDiagnosis) || joint.mateDiagnosis.constraintRows !== 5
        || joint.mateDiagnosis.estimatedRank !== 5 || joint.mateDiagnosis.remainingDofBefore !== 6
        || joint.mateDiagnosis.remainingDofAfter !== 1 || joint.mateDiagnosis.remainingDof !== 1) {
      return mismatch(joint, 'E_MATE_DIAGNOSIS', 'does not preserve the expected five-row, five-rank, one-spin diagnosis.');
    }
    if (!Array.isArray(joint.diagnostics) || !joint.diagnostics.every(item => typeof item === 'string')) {
      return mismatch(joint, 'E_DIAGNOSTIC_RECORD', 'has malformed recovery diagnostics.');
    }
  }
  return null;
}

function decodeProject(raw: string, strict: boolean): LoadResult {
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    throw new Error('Saved project was corrupted. Select a valid project JSON file.');
  }
  if (!isRecord(value)) throw new Error('Saved project was corrupted. Expected a project object.');
  if (value.version !== PROJECT_SCHEMA_VERSION) {
    const version = typeof value.version === 'number' ? `v${value.version}` : 'missing or invalid';
    throw new Error(`Saved project schema ${version} unsupported. Use a version 1 project.`);
  }

  // Historical v1 snapshots can omit empty collections. Normalize those fields
  // at the decoder boundary so both autosave hydration and the normal file-open
  // workflow migrate the same records into the complete current v1 shape.
  const payload: Record<string, unknown> = {
    project: null, members: [], bodyParts: [], bodyJoints: [], parts: [], customMaterials: [], ...value,
  };
  payload.customMaterials = normalizeCustomMaterials(payload.customMaterials);
  if (!Number.isFinite(payload.savedAt)) throw new Error('Invalid project save timestamp.');
  const { project } = payload;
  if (project !== null && !(hasFields(project, ['projectName', 'materialId', 'material'], ['loadKg'])
    && typeof project.hasFurniture === 'boolean' && typeof project.aiImproved === 'boolean'
    && (project.furnitureType === null || furnitureTypes.some(type => type === project.furnitureType)))) {
    throw new Error('Invalid project properties.');
  }
  if (project && project.furnitureType === 'motor') {
    if (project.motorRpm !== undefined
      && (!Number.isFinite(project.motorRpm) || Number(project.motorRpm) < 0)) {
      throw new Error('Invalid motor RPM.');
    }
    if (project.motorParts !== undefined) {
      validateRows(project.motorParts, 'project.motorParts', row =>
        hasFields(row, ['id', 'type'], [])
        && String(row.id).trim().length > 0 && String(row.type).trim().length > 0
        && ['name', 'material', 'lubricant', 'value', 'label'].every(key =>
          row[key] === undefined || typeof row[key] === 'string')
        && ['turns', 'magneticStrength', 'rpm', 'torque', 'teeth', 'diameter', 'x', 'y', 'rotation'].every(key =>
          row[key] === undefined || Number.isFinite(row[key]))
        && (row.rpm === undefined || Number(row.rpm) >= 0)
        && (row.teeth === undefined || Number(row.teeth) > 0)
        && (row.diameter === undefined || Number(row.diameter) > 0)
        && (row.turns === undefined || Number(row.turns) >= 0)
        && (row.direction === undefined || row.direction === 'cw' || row.direction === 'ccw'), true);
    }
  }
  if (project && project.circuit !== undefined) {
    if (project.furnitureType !== 'motor') throw new Error('Circuit snapshots require a motor project.');
    validateCircuitProject(project.circuit);
  }
  validateRows(payload.members, 'members', row =>
    hasFields(row, ['id', 'name', 'kind', 'materialId', 'attachEnd'],
      ['length', 'width', 'height', 'cx', 'cy', 'cz', 'rotY'])
    && ['beam', 'rod', 'plate', 'block'].some(kind => kind === row.kind)
    && ['start', 'end', 'top', 'side'].some(end => end === row.attachEnd)
    && (row.attachTo === null || typeof row.attachTo === 'string'), true);
  const members = payload.members as StructuralMember[];
  const memberIds = new Set(members.map(m => m.id));
  for (const [i, member] of members.entries()) {
    if (member.attachTo !== null && (!memberIds.has(member.attachTo) || member.attachTo === member.id)) {
      throw new Error(`Invalid project reference at members[${i}].attachTo.`);
    }
  }
  validateRows(payload.bodyParts, 'bodyParts', row =>
    hasFields(row, ['id', 'name', 'type'], [])
    && ['box', 'cylinder', 'plate', 'custom'].some(type => type === row.type)
    && hasFields(row.position, [], coordinates) && hasFields(row.size, [], coordinates)
    && (row.materialId === undefined || typeof row.materialId === 'string')
    && (row.lengthUnit === undefined || row.lengthUnit === 'm' || row.lengthUnit === 'mm')
    && (row.rotation === undefined || (isRecord(row.rotation) && Number.isFinite(row.rotation.angleDeg)
      && hasFields(row.rotation.axis, [], coordinates)
      && coordinates.some(axis => (row.rotation as SceneObject['rotation'])!.axis[axis] !== 0)))
    && (row.bendAngle === undefined || Number.isFinite(row.bendAngle))
    && (row.bendAxis === undefined || coordinates.some(axis => axis === row.bendAxis))
    && (row.customGeometryJson === undefined || isRecord(row.customGeometryJson))
    && (row.droppedCustomGeometry === undefined || row.droppedCustomGeometry === true), true);
  validateRows(payload.bodyJoints, 'bodyJoints', row =>
    hasFields(row, ['id', 'partAId', 'partBId', 'type'], ['size'])
    && hasFields(row.position, [], coordinates), true);
  const danglingJoint = findDanglingJointEndpoint(
    payload.bodyParts as Array<{ id: string }>,
    payload.bodyJoints as Array<{ id: string; partAId: string; partBId: string }>,
  );
  if (danglingJoint) throw new Error(`${danglingJoint} Existing recovery snapshot was not changed.`);
  const incompatibleJoint = findIncompatibleTwoPlateJoint(
    payload.bodyParts as Array<Record<string, unknown>>,
    payload.bodyJoints as Array<Record<string, unknown>>,
  );
  if (incompatibleJoint) throw new Error(incompatibleJoint);
  validateRows(payload.parts, 'parts', row =>
    hasFields(row, ['name', 'status'], [])
    && ['stress_MPa', 'yield_MPa', 'stressRatio'].every(key => row[key] == null || Number.isFinite(row[key]))
    && (row.force_N === undefined || Number.isFinite(row.force_N))
    && (row.memberId === undefined || (typeof row.memberId === 'string' && row.memberId.length > 0))
    && (row.material === undefined || typeof row.material === 'string'));
  validateRows(payload.customMaterials, 'customMaterials', row =>
    hasFields(row, ['id', 'name', 'color', 'category', 'source'], ['density', 'yieldStrength', 'restitution'])
    && String(row.id).trim().length > 0 && String(row.name).trim().length > 0
    && String(row.source).trim().length > 0
    && (row.provenance === 'authored' || row.provenance === 'unverified')
    && Number(row.density) > 0 && Number(row.yieldStrength) >= 0
    && Number(row.restitution) >= 0 && Number(row.restitution) <= 1, true);

  if ('gearboxStudy' in payload && !isGearboxStudy(payload.gearboxStudy)) {
    throw new Error('Invalid gearbox operating study or revision.');
  }
  if (payload.families != null) {
    // Throws on a malformed section and on an unknown future family revision
    // (naming every affected occurrence) before restoreProjectFile can replace
    // the stored snapshot, so an unreadable file is never a destructive save.
    // Unresolved families stay unresolved: their references and poses are
    // preserved for explicit repair.
    const decodedFamilies = decodeFamilyDocument(JSON.stringify(payload.families));
    payload.families = decodedFamilies.document;
  }
  if (payload.assetRefs != null) {
    payload.assetRefs = decodeAssetRefsProject(payload.assetRefs);
  }
  if ('sketch' in payload && payload.sketch !== undefined && payload.sketch !== null) {
    const s = payload.sketch;
    if (!isRecord(s) || typeof s.name !== 'string' || s.units !== 'mm'
      || !isRecord(s.points) || !Array.isArray(s.entities) || !Array.isArray(s.constraints)
      || !isRecord(s.parameters) || !isRecord(s.anchors) || !Number.isFinite(s.counter)) {
      throw new Error('Invalid sketch data.');
    }
  }
  const validated = payload as unknown as PersistedProjectV1;
  const warnings: string[] = [];
  const bodyParts = validated.bodyParts.map(part => deserializeSceneObject(part, warnings, strict));
  if (strict && warnings.length) throw new Error(warnings.join(' '));
  const data = { ...validated, bodyParts };
  if (data.partContract != null) data.partContract = validatedContract(data.partContract, bodyParts, data.customMaterials);
  const receipts = new Map(data.assetRefs?.assets.flatMap(asset =>
    asset.occurrences.map(occ => [occ.id, asset.receiptId] as const)));
  for (const row of bodyParts) {
    const receipt = receipts.get(row.id);
    if (row.assetReceiptId !== undefined && (!receipt || receipt !== row.assetReceiptId)) {
      throw new Error(`Missing or mismatched asset receipt for ${row.id}.`);
    }
    if (receipt) row.assetReceiptId = receipt;
  }
  if (data.assetRefs) data.assetRefs = synchronizeAssetPoses(data.assetRefs, bodyParts);
  return { data, warnings };
}

function validatedSnapshot(input: PersistInput, dropped: string[]) {
  const { payload, droppedGeometry } = buildPayload(input);
  if (droppedGeometry.length) {
    dropped.push(...droppedGeometry);
    throw new Error(`Could not save geometry for: ${droppedGeometry.join(', ')}.`);
  }
  const raw = JSON.stringify(payload);
  decodeProjectFile(raw);
  return { raw, savedAt: payload.savedAt };
}

export function encodeProjectFile(input: PersistInput): string {
  return validatedSnapshot(input, []).raw;
}

export function decodeProjectFile(raw: string): NonNullable<LoadResult['data']> {
  if (new Blob([raw]).size > MAX_PROJECT_FILE_BYTES) throw new Error('Project files are limited to 20 MiB.');
  return decodeProject(raw, true).data!;
}

/** Replace the recovery snapshot only after the complete file has been validated. */
export function restoreProjectFile(raw: string): NonNullable<LoadResult['data']> {
  let decoded: NonNullable<LoadResult['data']>;
  try {
    decoded = decodeProjectFile(raw);
  } catch (error) {
    const reason = error instanceof Error ? error.message : String(error);
    throw new Error(
      `Could not open project file: ${reason} The active project remains unchanged; the previous recovery snapshot was preserved.`,
    );
  }

  // Structural solver output has no input revision in legacy files and is not
  // restored. Explicit motor UNAVAILABLE rows are authored state and survive.
  const data = { ...decoded, savedAt: Date.now(), parts: retainedParts(decoded.project, decoded.parts) };
  let snapshot: string;
  try {
    snapshot = encodeProjectFile(data);
  } catch (error) {
    const reason = error instanceof Error ? error.message : String(error);
    throw new Error(
      `Could not prepare project file for recovery (${reason}). The active project remains unchanged; the previous recovery snapshot was preserved.`,
    );
  }
  try {
    localStorage.setItem(STORAGE_KEY, snapshot);
  } catch (error) {
    const reason = error instanceof Error ? error.message : String(error);
    throw new Error(
      `Could not store the opened project in this browser (${reason}). The active project remains unchanged; the previous recovery snapshot was preserved. Free storage and try again.`,
    );
  }
  return data;
}

function persistFailure(error: unknown, droppedGeometry: string[] = []): PersistResult {
  const message = error instanceof Error ? error.message : String(error);
  return {
    ok: false,
    droppedGeometry,
    error: `Could not persist project: ${message}. The previous recovery snapshot was preserved.`,
  };
}

export function persistProject(input: PersistInput): PersistResult {
  const droppedGeometry: string[] = [];
  try {
    const { raw, savedAt } = validatedSnapshot(input, droppedGeometry);
    // Replace only with the complete staged value, including after quota errors.
    localStorage.setItem(STORAGE_KEY, raw);
    return { ok: true, degraded: false, droppedGeometry, savedAt };
  } catch (error) {
    return persistFailure(error, droppedGeometry);
  }
}

export function loadPersistedProject(): LoadResult {
  const warnings: string[] = [];
  if (typeof localStorage === 'undefined') return { data: null, warnings };

  let raw: string | null = null;
  try {
    raw = localStorage.getItem(STORAGE_KEY);
  } catch {
    return { data: null, warnings: ['Could not read saved project (storage blocked).'] };
  }
  if (!raw) return { data: null, warnings };

  try {
    const decoded = decodeProject(raw, false);
    return {
      ...decoded,
      data: decoded.data ? {
        ...decoded.data,
        parts: retainedParts(decoded.data.project, decoded.data.parts),
      } : null,
    };
  } catch (error) {
    return { data: null, warnings: [error instanceof Error ? error.message : 'Could not restore saved project.'] };
  }
}

export function clearPersistedProject(): void {
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch { /* storage blocked — nothing else we can do */ }
}
