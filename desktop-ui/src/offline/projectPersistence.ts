/**
 * Project persistence — saves the user's session project to localStorage so
 * loaded/created geometry survives a reload (fixes USER_WORKFLOW_FINDINGS P1
 * "Created scene geometry is not persisted as a project").
 *
 * Design rules:
 *  - Honest degradation: if a geometry cannot be serialized or storage quota
 *    is exceeded, the caller is told exactly what was dropped. Nothing fails
 *    silently.
 *  - Versioned payload so future schema changes can migrate instead of
 *    corrupting state.
 */

import * as THREE from 'three';
import { isGearboxStudy, type GearboxStudy } from '../components/mechanical/gearboxOperatingPoint';
import { decodePartContract, type PartContract } from './partContract';
import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';
import type { Joint } from '../components/BodyDesign/BodyDesignLayout';
import type { StructuralMember } from '../workshop/structuralAssembly';
import type { FurniturePart, ProjectState } from '../workshop/furnitureEngine';
import type { CustomMaterial } from '../store/ProjectContext';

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
  stripCustomGeometry = false,
): PersistedSceneObject {
  const out: PersistedSceneObject = {
    id: obj.id,
    name: obj.name,
    type: obj.type,
    position: { ...obj.position },
    size: { ...obj.size },
    materialId: obj.materialId,
    lengthUnit: obj.lengthUnit,
  };
  if (obj.bendAngle !== undefined) out.bendAngle = obj.bendAngle;
  if (obj.bendAxis) out.bendAxis = obj.bendAxis;

  if (obj.customGeometry && !stripCustomGeometry) {
    try {
      out.customGeometryJson = toAttributeGeometryJson(obj.customGeometry);
    } catch {
      dropped.push(obj.name);
      out.droppedCustomGeometry = true;
    }
  } else if (obj.customGeometry && stripCustomGeometry) {
    dropped.push(obj.name);
    out.droppedCustomGeometry = true;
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
    position: p.position ?? { x: 0, y: 0, z: 0 },
    size: p.size ?? { x: 0.1, y: 0.1, z: 0.1 },
    bendAngle: p.bendAngle,
    bendAxis: p.bendAxis,
    materialId: p.materialId,
    lengthUnit: p.lengthUnit,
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

function buildPayload(input: PersistInput, stripCustomGeometry: boolean) {
  const droppedGeometry: string[] = [];
  const payload: PersistedProjectV1 = {
    version: PROJECT_SCHEMA_VERSION,
    savedAt: Date.now(),
    project: input.project,
    members: input.members,
    bodyParts: input.bodyParts.map(o => serializeSceneObject(o, droppedGeometry, stripCustomGeometry)),
    bodyJoints: input.bodyJoints,
    parts: input.parts,
    customMaterials: input.customMaterials,
    gearboxStudy: input.gearboxStudy,
    sketch: input.sketch ?? null,
  };
  if (input.partContract != null) {
    // Re-validate on every write: an invalid or future contract version must
    // refuse the save instead of producing a file this build cannot read back.
    payload.partContract = decodePartContract(input.partContract);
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

const coordinates = ['x', 'y', 'z'] as const;
const furnitureTypes = ['table', 'chair', 'ladder', 'motor'];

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
  if (!Number.isFinite(payload.savedAt)) throw new Error('Invalid project save timestamp.');
  const { project } = payload;
  if (project !== null && !(hasFields(project, ['projectName', 'materialId', 'material'], ['loadKg'])
    && typeof project.hasFurniture === 'boolean' && typeof project.aiImproved === 'boolean'
    && (project.furnitureType === null || furnitureTypes.some(type => type === project.furnitureType)))) {
    throw new Error('Invalid project properties.');
  }
  validateRows(payload.members, 'members', row =>
    hasFields(row, ['id', 'name', 'kind', 'materialId', 'attachEnd'],
      ['length', 'width', 'height', 'cx', 'cy', 'cz', 'rotY'])
    && ['beam', 'rod', 'plate', 'block'].some(kind => kind === row.kind)
    && ['start', 'end', 'top', 'side'].some(end => end === row.attachEnd)
    && (row.attachTo === null || typeof row.attachTo === 'string'), true);
  validateRows(payload.bodyParts, 'bodyParts', row =>
    hasFields(row, ['id', 'name', 'type'], [])
    && ['box', 'cylinder', 'plate', 'custom'].some(type => type === row.type)
    && hasFields(row.position, [], coordinates) && hasFields(row.size, [], coordinates)
    && (row.materialId === undefined || typeof row.materialId === 'string')
    && (row.lengthUnit === undefined || row.lengthUnit === 'm' || row.lengthUnit === 'mm')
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
  if (danglingJoint) throw new Error(danglingJoint);
  validateRows(payload.parts, 'parts', row =>
    hasFields(row, ['name', 'status'], ['stress_MPa', 'yield_MPa', 'stressRatio'])
    && (row.force_N === undefined || Number.isFinite(row.force_N))
    && (row.material === undefined || typeof row.material === 'string'));
  validateRows(payload.customMaterials, 'customMaterials', row =>
    hasFields(row, ['id', 'name', 'color', 'category'], ['density', 'yieldStrength', 'restitution']), true);

  if ('gearboxStudy' in payload && !isGearboxStudy(payload.gearboxStudy)) {
    throw new Error('Invalid gearbox operating study or revision.');
  }
  if (payload.partContract != null) {
    // Throws on malformed records and on unknown future contract versions —
    // always before restoreProjectFile/decodeProjectFile can overwrite the
    // stored snapshot, so an unreadable file is never a destructive save.
    decodePartContract(payload.partContract);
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
  return { data: { ...validated, bodyParts }, warnings };
}

/**
 * Return a message for the first joint whose endpoint names a part that is not
 * in the project, or null when every joint is anchored. Shared by load, save
 * and export so an impossible joint can neither enter nor leave a project file.
 */
export function findDanglingJointEndpoint(
  bodyParts: ReadonlyArray<{ id: string }>,
  bodyJoints: ReadonlyArray<{ id: string; partAId: string; partBId: string }>,
): string | null {
  const bodyPartIds = new Set(bodyParts.map(part => part.id));
  for (const joint of bodyJoints) {
    for (const endpoint of ['partAId', 'partBId'] as const) {
      const partId = joint[endpoint];
      if (!bodyPartIds.has(partId)) {
        return `Joint "${joint.id}" references missing part "${partId}" at ${endpoint}.`;
      }
    }
  }
  return null;
}

export function encodeProjectFile(input: PersistInput): string {
  const danglingJoint = findDanglingJointEndpoint(input.bodyParts, input.bodyJoints);
  if (danglingJoint) throw new Error(danglingJoint);
  const { payload, droppedGeometry } = buildPayload(input, false);
  if (droppedGeometry.length) throw new Error(`Could not save geometry for: ${droppedGeometry.join(', ')}.`);
  const raw = JSON.stringify(payload);
  if (new Blob([raw]).size > MAX_PROJECT_FILE_BYTES) throw new Error('Project files are limited to 20 MiB.');
  return raw;
}

export function decodeProjectFile(raw: string): NonNullable<LoadResult['data']> {
  if (new Blob([raw]).size > MAX_PROJECT_FILE_BYTES) throw new Error('Project files are limited to 20 MiB.');
  return decodeProject(raw, true).data!;
}

/** Replace the recovery snapshot only after the complete file has been validated. */
export function restoreProjectFile(raw: string): NonNullable<LoadResult['data']> {
  const decoded = decodeProjectFile(raw);
  // Old files can contain solver output with no recorded input revision.
  const data = { ...decoded, savedAt: Date.now(), parts: [] };
  const snapshot = encodeProjectFile(data);
  try {
    localStorage.setItem(STORAGE_KEY, snapshot);
  } catch {
    throw new Error('Could not store the project in this browser. Free storage and try again.');
  }
  return data;
}

export function persistProject(input: PersistInput): PersistResult {
  if (typeof localStorage === 'undefined') {
    return { ok: false, droppedGeometry: [], error: 'localStorage unavailable in this environment' };
  }
  const danglingJoint = findDanglingJointEndpoint(input.bodyParts, input.bodyJoints);
  if (danglingJoint) {
    // Refuse before touching storage so the last good snapshot is preserved.
    return { ok: false, droppedGeometry: [], error: danglingJoint };
  }
  if (input.partContract != null) {
    // Fail honestly before touching storage: an invalid or future part
    // contract must never be written (and must never crash the save loop).
    try {
      decodePartContract(input.partContract);
    } catch (e) {
      return {
        ok: false,
        droppedGeometry: [],
        error: e instanceof Error ? e.message : String(e),
      };
    }
  }

  // Attempt 1: full payload including custom meshes.
  let attempt = buildPayload(input, false);
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(attempt.payload));
    return {
      ok: true,
      degraded: attempt.droppedGeometry.length > 0,
      droppedGeometry: attempt.droppedGeometry,
      savedAt: attempt.payload.savedAt,
    };
  } catch {
    // Attempt 2 (quota / serialization size): retry without custom meshes and
    // report the degradation honestly to the caller.
    attempt = buildPayload(input, true);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(attempt.payload));
      return {
        ok: true,
        degraded: true,
        droppedGeometry: attempt.droppedGeometry,
        error: attempt.droppedGeometry.length
          ? 'Storage limit hit — custom meshes were not saved'
          : 'Storage limit hit — saved without custom meshes',
        savedAt: attempt.payload.savedAt,
      };
    } catch (e) {
      return {
        ok: false,
        droppedGeometry: attempt.droppedGeometry,
        error: `Could not persist project: ${e instanceof Error ? e.message : String(e)}`,
      };
    }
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
    return decodeProject(raw, false);
  } catch (error) {
    return { data: null, warnings: [error instanceof Error ? error.message : 'Could not restore saved project.'] };
  }
}

export function clearPersistedProject(): void {
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch { /* storage blocked — nothing else we can do */ }
}
