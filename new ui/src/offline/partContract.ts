import { catalogueMaterial, type CustomMaterial, isPartMaterialSelection, type PartMaterialSelection } from './materials';

/**
 * Canonical part and revision contract — assignment 005.
 *
 * Definitions vs occurrences:
 *  - A **definition** is authored identity: a stable `definitionId`, source
 *    identity (CAD document id + revision, or a legacy scene shape), a geometry
 *    `shapeRevision`, a material reference with its own `revision`, and the
 *    unit/frame the geometry was authored in. It carries **no transform**.
 *  - An **occurrence** is a placement of a definition: a stable `instanceId`
 *    (part instance ID), its own `revision`, and a unit-bearing `placement`
 *    (target frame, translation, optional rotation). Two occurrences may
 *    reference the same definition; each owns its placement, so moving one
 *    never moves the sibling.
 *
 * Results are keyed by the shape/material revision they were computed from
 * (`ResultKey`); `isResultCurrent` reports staleness without mutating state.
 *
 * The contract is versioned (`contractVersion`) independently of the project
 * file schema and rides along as an *optional* section of the existing
 * project-file format, so files written before it existed load unchanged.
 * Unknown future contract versions are refused on read **and** write, before
 * any storage write happens (never a destructive save).
 *
 * Framework-free on purpose: the project codec, the React store and the tests
 * all import these pure functions (same pattern as workshop/virtualWorkshop).
 */

export const PART_CONTRACT_VERSION = 1;

/** Length units the contract can carry. Matches assignment 003's tags. */
export type LengthUnit = 'mm' | 'm';
export const LENGTH_UNITS: readonly LengthUnit[] = ['mm', 'm'];

/**
 * Legacy project rows have no unit tag; the project codec documents them as SI
 * (PROJ-01 asserts metre dimensions), so the adapter records that previous
 * interpretation instead of inventing a new one.
 */
export const LEGACY_PERSISTED_UNIT: LengthUnit = 'm';

export interface Vec3 {
  x: number;
  y: number;
  z: number;
}

/** Authored shape identity: where the definition's geometry comes from. */
export type PartSource =
  | { kind: 'cad-document'; documentId: string; documentRevision: number }
  | { kind: 'legacy-scene-object'; shapeId: string; fingerprint: string };

export interface MaterialReference {
  /** null when the authored shape has no material assigned yet. */
  materialId: string | null;
  /** Bumped whenever the material assignment changes; keys result staleness. */
  revision: number;
  densityKgM3?: number;
  /** Source and non-density engineering properties of the inherited catalogue row. */
  catalogueKey?: string;
  selection?: PartMaterialSelection;
}

/** Authored definition — identity, revisions, units. Never a transform. */
export interface PartDefinition {
  definitionId: string;
  name: string;
  source: PartSource;
  shapeRevision: number;
  material: MaterialReference;
  /** Unit the authored geometry numbers are expressed in. */
  unit: LengthUnit;
  /** Frame the authored geometry is expressed in (definition-local). */
  frame: string;
  /** Authored CAD spec payload (e.g. `{kind:'box',length,width,height}` in mm). */
  spec?: Record<string, unknown>;
}

/** A unit-bearing placement of a definition into the contract's world frame. */
export interface Placement {
  frame: string;
  unit: LengthUnit;
  translation: Vec3;
  rotation?: { axis: Vec3; angleDeg: number };
}

/** One placed instance — owns its transform state and revision. */
export interface PartOccurrence {
  instanceId: string;
  definitionId: string;
  name: string;
  /** Bumped by every placement change of *this* occurrence only. */
  revision: number;
  placement: Placement;
  /** Absent = inherit the definition; null = explicitly unassigned. */
  materialOverride?: PartMaterialSelection | null;
}

/** The exact shape/material revision a result was computed from. */
export interface ResultKey {
  definitionId: string;
  shapeRevision: number;
  materialId: string | null;
  materialRevision: number;
  unit: LengthUnit;
  frame: string;
}

export interface PartResult {
  resultId: string;
  kind: string;
  computedAt: string;
  key: ResultKey;
  values: Record<string, number>;
}

export interface PartContract {
  contractVersion: number;
  fixture?: string;
  defaultUnit: LengthUnit;
  worldFrame: string;
  definitions: PartDefinition[];
  occurrences: PartOccurrence[];
  results: PartResult[];
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

function isLengthUnit(value: unknown): value is LengthUnit {
  return value === 'mm' || value === 'm';
}

function isVec3(value: unknown): value is Vec3 {
  return isRecord(value) && isFiniteNumber(value.x) && isFiniteNumber(value.y)
    && isFiniteNumber(value.z);
}

function fail(message: string): never {
  throw new Error(`Invalid part contract: ${message}`);
}

function requireNonEmptyString(value: unknown, field: string): string {
  if (typeof value !== 'string' || !value.trim()) fail(`${field} must be a non-empty string.`);
  return value;
}

function requireRevision(value: unknown, field: string): number {
  if (!Number.isSafeInteger(value) || (value as number) < 1) {
    fail(`${field} must be a positive integer.`);
  }
  return value as number;
}

function validatePlacement(value: unknown, field: string, worldFrame: string): Placement {
  if (!isRecord(value)) fail(`${field} must be an object.`);
  const frame = requireNonEmptyString(value.frame, `${field}.frame`);
  if (frame !== worldFrame) {
    fail(`${field} frame "${frame}" does not match the contract world frame "${worldFrame}".`);
  }
  if (!isLengthUnit(value.unit)) fail(`${field}.unit must be "mm" or "m".`);
  if (!isVec3(value.translation)) fail(`${field}.translation must be finite x/y/z numbers.`);
  let rotation: Placement['rotation'];
  if (value.rotation !== undefined) {
    if (!isRecord(value.rotation) || !isVec3(value.rotation.axis)
      || !isFiniteNumber(value.rotation.angleDeg)) {
      fail(`${field}.rotation needs a finite axis and angleDeg.`);
    }
    const { axis, angleDeg } = value.rotation;
    if (axis.x === 0 && axis.y === 0 && axis.z === 0) {
      fail(`${field}.rotation axis must not be the zero vector.`);
    }
    rotation = { axis: { ...axis }, angleDeg };
  }
  return {
    frame,
    unit: value.unit,
    translation: { ...value.translation },
    ...(rotation ? { rotation } : {}),
  };
}

function validateSource(value: unknown, field: string): PartSource {
  if (!isRecord(value)) fail(`${field} must be an object.`);
  if (value.kind === 'cad-document') {
    requireNonEmptyString(value.documentId, `${field}.documentId`);
    requireRevision(value.documentRevision, `${field}.documentRevision`);
    return {
      kind: 'cad-document',
      documentId: value.documentId as string,
      documentRevision: value.documentRevision as number,
    };
  }
  if (value.kind === 'legacy-scene-object') {
    requireNonEmptyString(value.shapeId, `${field}.shapeId`);
    requireNonEmptyString(value.fingerprint, `${field}.fingerprint`);
    return {
      kind: 'legacy-scene-object',
      shapeId: value.shapeId as string,
      fingerprint: value.fingerprint as string,
    };
  }
  return fail(`${field}.kind must be "cad-document" or "legacy-scene-object".`);
}

function validateDefinition(value: unknown, index: number): PartDefinition {
  const field = `definitions[${index}]`;
  if (!isRecord(value)) fail(`${field} must be an object.`);
  const definitionId = requireNonEmptyString(value.definitionId, `${field}.definitionId`);
  const name = requireNonEmptyString(value.name, `${field}.name`);
  if (!isLengthUnit(value.unit)) fail(`${field}.unit must be "mm" or "m".`);
  const frame = requireNonEmptyString(value.frame, `${field}.frame`);
  if (!isRecord(value.material)) fail(`${field}.material must be an object.`);
  const materialId = value.material.materialId;
  if (materialId !== null && typeof materialId !== 'string') {
    fail(`${field}.material.materialId must be a string or null.`);
  }
  const material: MaterialReference = {
    materialId: materialId as string | null,
    revision: requireRevision(value.material.revision, `${field}.material.revision`),
  };
  if (value.material.densityKgM3 !== undefined) {
    if (!isFiniteNumber(value.material.densityKgM3) || value.material.densityKgM3 <= 0) {
      fail(`${field}.material.densityKgM3 must be positive and finite.`);
    }
    material.densityKgM3 = value.material.densityKgM3;
  }
  if (value.material.catalogueKey !== undefined) {
    material.catalogueKey = requireNonEmptyString(value.material.catalogueKey, `${field}.material.catalogueKey`);
  }
  if (value.material.selection !== undefined) {
    if (!isPartMaterialSelection(value.material.selection) || value.material.selection.materialId !== materialId) {
      fail(`${field}.material.selection must be valid and match materialId.`);
    }
    material.selection = structuredClone(value.material.selection);
  }
  if (value.spec !== undefined && !isRecord(value.spec)) {
    fail(`${field}.spec must be an object when present.`);
  }
  const definition: PartDefinition = {
    definitionId,
    name,
    source: validateSource(value.source, `${field}.source`),
    shapeRevision: requireRevision(value.shapeRevision, `${field}.shapeRevision`),
    material,
    unit: value.unit,
    frame,
  };
  if (value.spec !== undefined) definition.spec = value.spec as Record<string, unknown>;
  return definition;
}

function validateOccurrence(
  value: unknown,
  index: number,
  definitions: readonly PartDefinition[],
  worldFrame: string,
): PartOccurrence {
  const field = `occurrences[${index}]`;
  if (!isRecord(value)) fail(`${field} must be an object.`);
  const instanceId = requireNonEmptyString(value.instanceId, `${field}.instanceId`);
  const definitionId = requireNonEmptyString(value.definitionId, `${field}.definitionId`);
  if (!definitions.some(definition => definition.definitionId === definitionId)) {
    fail(`${field}.definitionId "${definitionId}" does not match any definition.`);
  }
  const override = value.materialOverride;
  if (override !== undefined && override !== null && !isPartMaterialSelection(override)) {
    fail(`${field} (${instanceId}) has an invalid material override.`);
  }
  return {
    ...(override === undefined ? {} : { materialOverride: structuredClone(override) }),
    instanceId,
    definitionId,
    name: requireNonEmptyString(value.name, `${field}.name`),
    revision: requireRevision(value.revision, `${field}.revision`),
    placement: validatePlacement(value.placement, `${field}.placement`, worldFrame),
  };
}

function validateResult(value: unknown, index: number): PartResult {
  const field = `results[${index}]`;
  if (!isRecord(value)) fail(`${field} must be an object.`);
  const key = value.key;
  if (!isRecord(key)) fail(`${field}.key must be an object.`);
  const materialId = key.materialId;
  if (materialId !== null && typeof materialId !== 'string') {
    fail(`${field}.key.materialId must be a string or null.`);
  }
  if (!isLengthUnit(key.unit)) fail(`${field}.key.unit must be "mm" or "m".`);
  if (!isRecord(value.values)) fail(`${field}.values must be an object.`);
  for (const [name, metric] of Object.entries(value.values)) {
    if (!isFiniteNumber(metric)) fail(`${field}.values.${name} must be a finite number.`);
  }
  return {
    resultId: requireNonEmptyString(value.resultId, `${field}.resultId`),
    kind: requireNonEmptyString(value.kind, `${field}.kind`),
    computedAt: requireNonEmptyString(value.computedAt, `${field}.computedAt`),
    key: {
      definitionId: requireNonEmptyString(key.definitionId, `${field}.key.definitionId`),
      shapeRevision: requireRevision(key.shapeRevision, `${field}.key.shapeRevision`),
      materialId: materialId as string | null,
      materialRevision: requireRevision(key.materialRevision, `${field}.key.materialRevision`),
      unit: key.unit,
      frame: requireNonEmptyString(key.frame, `${field}.key.frame`),
    },
    values: value.values as Record<string, number>,
  };
}

/**
 * Strictly validate an untrusted contract value.
 *
 * A contract version newer than this build throws (`unsupported`) so callers
 * refuse the file *before* writing anywhere; structurally invalid data throws
 * with a precise reason. Returns the typed contract on success.
 */
export function decodePartContract(value: unknown): PartContract {
  if (!isRecord(value)) fail('expected an object.');
  const version = value.contractVersion;
  if (typeof version !== 'number' || !Number.isInteger(version)) {
    fail('contractVersion must be an integer.');
  }
  if (version > PART_CONTRACT_VERSION) {
    throw new Error(
      `Part contract schema v${version} unsupported. This build supports contract version ${PART_CONTRACT_VERSION}.`,
    );
  }
  if (version < 1) fail('contractVersion must be at least 1.');
  if (!isLengthUnit(value.defaultUnit)) fail('defaultUnit must be "mm" or "m".');
  const worldFrame = requireNonEmptyString(value.worldFrame, 'worldFrame');
  if (!Array.isArray(value.definitions)) fail('definitions must be an array.');
  if (!Array.isArray(value.occurrences)) fail('occurrences must be an array.');
  if (!Array.isArray(value.results)) fail('results must be an array.');

  const definitions = value.definitions.map(validateDefinition);
  const definitionIds = new Set<string>();
  for (const definition of definitions) {
    if (definitionIds.has(definition.definitionId)) {
      fail(`duplicate definitionId "${definition.definitionId}".`);
    }
    definitionIds.add(definition.definitionId);
  }
  const occurrences = value.occurrences.map((occurrence, index) =>
    validateOccurrence(occurrence, index, definitions, worldFrame));
  const instanceIds = new Set<string>();
  for (const occurrence of occurrences) {
    if (instanceIds.has(occurrence.instanceId)) {
      fail(`duplicate instanceId "${occurrence.instanceId}".`);
    }
    instanceIds.add(occurrence.instanceId);
  }
  const results = value.results.map(validateResult);
  const resultIds = new Set<string>();
  for (const result of results) {
    if (resultIds.has(result.resultId)) fail(`duplicate resultId "${result.resultId}".`);
    resultIds.add(result.resultId);
  }

  const contract: PartContract = {
    contractVersion: version,
    defaultUnit: value.defaultUnit,
    worldFrame,
    definitions,
    occurrences,
    results,
  };
  if (typeof value.fixture === 'string') contract.fixture = value.fixture;
  return contract;
}

/** Type guard used by adapters that must not throw on optional sections. */
export function isPartContract(value: unknown): value is PartContract {
  try {
    decodePartContract(value);
    return true;
  } catch {
    return false;
  }
}

/**
 * Replace one occurrence's placement. The occurrence's `revision` increments;
 * every other occurrence, the definitions and the results keep their identity,
 * so a sibling placement can never move as a side effect.
 */
export function updateOccurrencePlacement(
  contract: PartContract,
  instanceId: string,
  placement: Placement,
): PartContract {
  const validated = validatePlacement(placement, 'placement', contract.worldFrame);
  let found = false;
  const occurrences = contract.occurrences.map(occurrence => {
    if (occurrence.instanceId !== instanceId) return occurrence; // sibling: same reference
    found = true;
    return { ...occurrence, revision: requireRevision(occurrence.revision + 1, 'occurrence.revision'), placement: validated };
  });
  if (!found) throw new Error(`Unknown part occurrence "${instanceId}".`);
  return { ...contract, occurrences };
}

export function materialSelectionForOccurrence(contract: PartContract | null, instanceId: string) {
  const occurrence = contract?.occurrences.find(row => row.instanceId === instanceId);
  return occurrence?.materialOverride !== undefined ? occurrence.materialOverride
    : contract?.definitions.find(row => row.definitionId === occurrence?.definitionId)?.material.selection;
}

/** Update only the occurrence's material evidence; placement and recipe stay unchanged. */
export function updateOccurrenceMaterial(
  contract: PartContract, instanceId: string, override: PartMaterialSelection | null | undefined,
): PartContract {
  if (override !== undefined && override !== null && !isPartMaterialSelection(override)) {
    fail(`occurrence ${instanceId} has an invalid material override.`);
  }
  const occurrence = contract.occurrences.find(row => row.instanceId === instanceId);
  if (!occurrence) fail(`unknown part occurrence ${instanceId}.`);
  const { materialOverride: previous, ...original } = occurrence;
  if (JSON.stringify(previous) === JSON.stringify(override)) return contract;
  const next = { ...original, revision: requireRevision(original.revision + 1, 'occurrence.revision'),
    ...(override === undefined ? {} : { materialOverride: structuredClone(override) }),
  };
  return { ...contract, occurrences: contract.occurrences.map(row => row === occurrence ? next : row) };
}

/** The key a fresh result for this definition must carry to be current. */
export function resultKeyFor(definition: PartDefinition): ResultKey {
  return {
    definitionId: definition.definitionId,
    shapeRevision: definition.shapeRevision,
    materialId: definition.material.materialId,
    materialRevision: definition.material.revision,
    unit: definition.unit,
    frame: definition.frame,
  };
}

/**
 * True only when the result's key still matches the definition's current
 * shape revision, material reference, unit and frame. Never mutates.
 */
export function isResultCurrent(
  result: PartResult,
  definitions: readonly PartDefinition[],
): boolean {
  const definition = definitions.find(
    candidate => candidate.definitionId === result.key.definitionId,
  );
  if (!definition) return false;
  const current = resultKeyFor(definition);
  return current.shapeRevision === result.key.shapeRevision
    && current.materialRevision === result.key.materialRevision
    && current.materialId === result.key.materialId
    && current.unit === result.key.unit
    && current.frame === result.key.frame;
}

/** Metres per authored unit for the supported units (SI conversion helper). */
export function lengthUnitToMetres(unit: LengthUnit): number {
  return unit === 'mm' ? 0.001 : 1;
}

/** Convert a length between the contract's supported units. */
export function convertLength(value: number, from: LengthUnit, to: LengthUnit): number {
  return (value * lengthUnitToMetres(from)) / lengthUnitToMetres(to);
}

function hash32(text: string): string {
  let hash = 0x811c9dc5;
  for (let index = 0; index < text.length; index += 1) {
    hash ^= text.charCodeAt(index);
    hash = Math.imul(hash, 0x01000193);
  }
  return (hash >>> 0).toString(16).padStart(8, '0');
}

/** Structural input accepted by the legacy adapter (SceneObject-shaped rows). */
export interface SceneShapeRow {
  id: string;
  name: string;
  type?: string;
  position: Vec3;
  rotation?: Placement['rotation'];
  size: Vec3;
  bendAngle?: number;
  bendAxis?: 'x' | 'y' | 'z';
  materialId?: string;
  /** Runtime THREE geometry (truthiness only). */
  customGeometry?: unknown;
  /** Persisted geometry JSON (truthiness only). */
  customGeometryJson?: unknown;
  /** Optional unit tag (assignment 003 forward-compatibility). */
  lengthUnit?: string;
}

/**
 * Change-detection fingerprint for a scene shape. Stable across the
 * runtime/persisted representations of the same row (a custom mesh hashes to
 * the same token whether it is a THREE geometry or its JSON), short enough to
 * store inside the contract, and honest about its limits: it covers the
 * primitive descriptor, not every mesh vertex.
 */
export function shapeFingerprint(row: SceneShapeRow): string {
  const geometry = row.customGeometryJson !== undefined || row.customGeometry !== undefined
    ? 'custom'
    : 'primitive';
  return `f32-${hash32(JSON.stringify({
    type: row.type ?? null,
    size: row.size,
    bendAngle: row.bendAngle ?? null,
    bendAxis: row.bendAxis ?? null,
    geometry,
  }))}`;
}

// Standalone adapters may have no catalogue. Once a project supplies one,
// an older ID-only reference cannot prove which properties a solve used.
function sceneMaterial(materialId: string | null, materials?: readonly CustomMaterial[],
  previous?: MaterialReference): MaterialReference {
  const sameId = previous?.materialId === materialId;
  if (sameId && (!materials || previous.selection)) return previous;
  const row = materials && materialId ? catalogueMaterial(materialId, materials) : undefined;
  if (sameId && previous.densityKgM3 === row?.density && previous.catalogueKey === row?.key) return previous;
  return {
    materialId,
    revision: previous ? requireRevision(previous.revision + 1, 'material.revision') : 1,
    ...(row?.density !== undefined && { densityKgM3: row.density }),
    ...(row && { catalogueKey: row.key }),
  };
}

/**
 * Adapter: interpret existing project-file rows (no unit metadata, no
 * definition/occurrence split) as a contract **without changing a single
 * authored number**. Legacy rows become one definition + one occurrence each,
 * in the persisted SI interpretation, revisions starting at 1.
 */
export function contractFromSceneShapes(
  rows: readonly SceneShapeRow[],
  options: { defaultUnit?: LengthUnit; worldFrame?: string; materials?: readonly CustomMaterial[] } = {},
): PartContract {
  const defaultUnit = options.defaultUnit ?? LEGACY_PERSISTED_UNIT;
  const worldFrame = options.worldFrame ?? 'world';
  const definitions: PartDefinition[] = [];
  const occurrences: PartOccurrence[] = [];
  const seen = new Set<string>();
  for (const row of rows) {
    if (seen.has(row.id)) fail(`duplicate scene shape id "${row.id}".`);
    seen.add(row.id);
    const unit: LengthUnit = isLengthUnit(row.lengthUnit) ? row.lengthUnit : defaultUnit;
    definitions.push({
      definitionId: `def-${row.id}`,
      name: row.name,
      source: { kind: 'legacy-scene-object', shapeId: row.id, fingerprint: shapeFingerprint(row) },
      shapeRevision: 1,
      material: sceneMaterial(row.materialId ?? null, options.materials),
      unit,
      frame: 'definition-local',
    });
    occurrences.push({
      instanceId: `occ-${row.id}`,
      definitionId: `def-${row.id}`,
      name: row.name,
      revision: 1,
      placement: { frame: worldFrame, unit, translation: { ...row.position },
        ...(row.rotation && { rotation: structuredClone(row.rotation) }) },
    });
  }
  return {
    contractVersion: PART_CONTRACT_VERSION,
    defaultUnit,
    worldFrame,
    definitions,
    occurrences,
    results: [],
  };
}

/**
 * Adapter: bring a contract back in line with the scene-shape rows right
 * before it is persisted, keeping the contract a faithful single authority:
 *  - legacy definitions whose shape disappeared are dropped (with their
 *    occurrences), new shapes gain a definition + occurrence;
 *  - legacy placements are re-derived from the row position (the row stays
 *    the transform authority for legacy shapes, so nothing can desync);
 *  - a changed geometry fingerprint or unit bumps `shapeRevision` and a
 *    changed material bumps `material.revision`, which is exactly what makes
 *    keyed results go stale;
 *  - CAD-document definitions and their occurrences are never touched.
 *
 * Returns the *same reference* when nothing changed, so callers can persist
 * in a loop without ever re-triggering themselves.
 */
export function reconcileContractWithBodyShapes(
  contract: PartContract,
  rows: readonly SceneShapeRow[],
  materials?: readonly CustomMaterial[],
): PartContract {
  const rowById = new Map(rows.map(row => [row.id, row]));
  const previousDefinitionById = new Map(contract.definitions.map(definition => [definition.definitionId, definition]));
  let changed = false;

  const definitions: PartDefinition[] = [];
  const coveredShapeIds = new Set<string>();
  for (const definition of contract.definitions) {
    if (definition.source.kind !== 'legacy-scene-object') {
      definitions.push(definition);
      continue;
    }
    const row = rowById.get(definition.source.shapeId);
    if (!row) {
      changed = true; // shape removed → drop its definition (and later its occurrence)
      continue;
    }
    coveredShapeIds.add(row.id);
    const unit: LengthUnit = isLengthUnit(row.lengthUnit) ? row.lengthUnit : contract.defaultUnit;
    const fingerprint = shapeFingerprint(row);
    const materialId = row.materialId ?? null;
    const geometryChanged = fingerprint !== definition.source.fingerprint || unit !== definition.unit;
    const material = sceneMaterial(materialId, materials, definition.material);
    if (!geometryChanged && material === definition.material) {
      definitions.push(definition);
      continue;
    }
    changed = true;
    definitions.push({
      ...definition,
      unit,
      shapeRevision: geometryChanged
        ? requireRevision(definition.shapeRevision + 1, 'shapeRevision') : definition.shapeRevision,
      material,
      source: geometryChanged
        ? { ...definition.source, fingerprint }
        : definition.source,
    });
  }
  for (const row of rows) {
    if (coveredShapeIds.has(row.id)) continue;
    const synthesized = contractFromSceneShapes([row], {
      defaultUnit: contract.defaultUnit,
      worldFrame: contract.worldFrame,
      materials,
    });
    definitions.push(synthesized.definitions[0]);
    changed = true;
  }

  const definitionById = new Map(definitions.map(definition => [definition.definitionId, definition]));
  const occurrences: PartOccurrence[] = [];
  const seenInstances = new Set<string>();
  for (const occurrence of contract.occurrences) {
    const definition = definitionById.get(occurrence.definitionId);
    if (!definition) {
      changed = true; // definition gone → its occurrences go too
      continue;
    }
    if (definition.source.kind !== 'legacy-scene-object') {
      occurrences.push(occurrence);
      seenInstances.add(occurrence.instanceId);
      continue;
    }
    const row = rowById.get(definition.source.shapeId)!;
    const previousDefinition = previousDefinitionById.get(occurrence.definitionId);
    // The scene row is the authority for a raw material assignment. An
    // occurrence-specific evidence override must not silently keep the old
    // material (or its density) after that assignment is edited. Sibling
    // overrides and definition-level selections are handled independently.
    const rawMaterialChanged = previousDefinition?.source.kind === 'legacy-scene-object'
      && definition.source.kind === 'legacy-scene-object'
      && previousDefinition.material.materialId !== (row.materialId ?? null);
    let nextOccurrence = occurrence;
    let occurrenceChanged = false;
    if (rawMaterialChanged && occurrence.materialOverride !== undefined) {
      const { materialOverride: _removedOverride, ...inherited } = occurrence;
      nextOccurrence = inherited;
      occurrenceChanged = true;
    }

    const placement = occurrence.placement;
    const translation = { ...row.position };
    const inSync = placement.unit === definition.unit
      && placement.frame === contract.worldFrame
      && placement.rotation?.angleDeg === row.rotation?.angleDeg
      && placement.rotation?.axis.x === row.rotation?.axis.x
      && placement.rotation?.axis.y === row.rotation?.axis.y
      && placement.rotation?.axis.z === row.rotation?.axis.z
      && placement.translation.x === translation.x
      && placement.translation.y === translation.y
      && placement.translation.z === translation.z;
    if (!inSync) occurrenceChanged = true;
    if (occurrenceChanged) {
      changed = true;
      occurrences.push({
        ...nextOccurrence,
        revision: requireRevision(occurrence.revision + 1, 'occurrence.revision'),
        placement: inSync ? placement : { frame: contract.worldFrame, unit: definition.unit, translation,
          ...(row.rotation && { rotation: structuredClone(row.rotation) }) },
      });
    } else {
      occurrences.push(occurrence);
    }
    seenInstances.add(occurrence.instanceId);
  }
  for (const row of rows) {
    const instanceId = `occ-${row.id}`;
    if (seenInstances.has(instanceId)) continue;
    const synthesized = contractFromSceneShapes([row], {
      defaultUnit: contract.defaultUnit,
      worldFrame: contract.worldFrame,
      materials,
    });
    occurrences.push(synthesized.occurrences[0]);
    changed = true;
  }

  if (!changed) return contract;
  return { ...contract, definitions, occurrences };
}
