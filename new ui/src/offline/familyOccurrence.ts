/**
 * Versioned family definitions and individual occurrences — assignment 13.001.
 *
 * Definitions vs occurrences (extends the assignment-005 part contract):
 *  - A **family definition** is the reusable record: stable `familyId`, a
 *    monotonically increasing `definitionRevision`, the authored
 *    `parameters` **with their source unit**, the material reference with its
 *    own revision, and an optional editable `recipe`. It never carries a pose.
 *  - An **occurrence** is one placed part: a persisted UUID
 *    (`occurrenceId`), the family revision it was placed against
 *    (`definitionRevision`), its own pose (`transform`), and
 *    **instance-specific overrides** (material and/or parameter values).
 *
 * Two occurrences of one family therefore keep their own identity, pose and
 * overrides while resolving to the same definition revision. Editing a family
 * parameter bumps the definition revision and changes only the values an
 * occurrence *inherits*; an occurrence that overrode that parameter keeps its
 * own value (detach-on-edit). Changing an occurrence never touches the family
 * or its siblings.
 *
 * Units: every authored value carries its own unit. Catalogue tables (PR #19
 * mechanical library) are authored in millimetres, the C++ library stores
 * metres; the record keeps the value *and* the unit it was authored in and
 * normalises to millimetres exactly once, in `parameterMm`. No number is
 * rescaled silently and no unit is inferred from a project-wide default.
 *
 * Unknown future family revisions (a file written by a build that knows a
 * newer definition revision than this one) are refused **before** any storage
 * write, and the error names the affected occurrence IDs, so the original
 * project file stays intact and a user can see exactly which placements need
 * the newer build.
 *
 * Framework-free on purpose: the project codec, the React store and the tests
 * all import these pure functions (same pattern as `partContract.ts`).
 */

import type { LengthUnit, Vec3 } from './partContract';

export const FAMILY_CODEC_VERSION = 1;
/** Section name inside the project file. */
export const FAMILY_SECTION_KEY = 'families';

export type FamilyLengthUnit = LengthUnit;
export const FAMILY_LENGTH_UNITS: readonly FamilyLengthUnit[] = ['mm', 'm'];

/** A value exactly as authored, plus its unit. Never a bare number. */
export interface ParameterValue {
  value: number;
  unit: FamilyLengthUnit;
}

/** Authored geometry identity for the definition. */
export type FamilySource =
  | { kind: 'mechanical-library'; libraryId: string; libraryRevision: string }
  | { kind: 'cad-document'; documentId: string; documentRevision: number }
  | { kind: 'editable-recipe'; recipeId: string; recipeDigest: string }
  | { kind: 'legacy-static-geometry'; shapeId: string; fingerprint: string };

/** Compact editable recipe (see the parametric-component lifecycle). */
export interface FamilyRecipe {
  kind: string;
  /** Recipe inputs in the recipe's own authored unit. */
  parameters: Record<string, ParameterValue>;
  /** Free-form, non-numeric recipe fields (hole pattern labels, etc.). */
  options?: Record<string, string | number>;
}

export interface FamilyMaterial {
  /** null when the authored family has no material assigned yet. */
  materialId: string | null;
  /** Bumped whenever the assignment changes; keys derived-preview staleness. */
  revision: number;
  densityKgM3?: number;
}

export interface FamilyDefinition {
  familyId: string;
  definitionRevision: number;
  name: string;
  source: FamilySource;
  /** Unit the authored parameter numbers are written in. */
  sourceUnit: FamilyLengthUnit;
  parameters: Record<string, ParameterValue>;
  material: FamilyMaterial;
  recipe?: FamilyRecipe;
  /** Content key of this exact definition revision; keys derived previews. */
  contentKey: string;
}

export interface OccurrenceTransform {
  frame: string;
  unit: FamilyLengthUnit;
  translation: Vec3;
  rotation?: { axis: Vec3; angleDeg: number };
}

export interface OccurrenceOverrides {
  material?: { materialId: string | null; densityKgM3?: number };
  /** Detached (instance-specific) values; inherited values stay absent. */
  parameters?: Record<string, ParameterValue>;
}

/** Legacy row that could not be identified as a family, kept as placement. */
export interface StaticGeometryRecord {
  /** Existing project body object the static geometry still lives in. */
  bodyObjectId: string;
  type: string;
  size: Vec3;
  materialId?: string;
  note?: string;
}

export interface FamilyOccurrence {
  /** Persisted UUID of this placement. Distinct from any runtime handle. */
  occurrenceId: string;
  /** null when the family could not be identified during migration. */
  familyId: string | null;
  /** Family revision this occurrence was placed against (0 when unresolved). */
  definitionRevision: number;
  name: string;
  /** Bumped by every change of *this* occurrence only. */
  revision: number;
  transform: OccurrenceTransform;
  overrides: OccurrenceOverrides;
  /** Where the numbers came from; explicit for migrated rows. */
  unitProvenance?: { unit: FamilyLengthUnit; source: string };
  /** Present only for rows whose family could not be identified. */
  staticGeometry?: StaticGeometryRecord;
}

export interface FamilyDocument {
  codecVersion: number;
  worldFrame: string;
  defaultUnit: FamilyLengthUnit;
  families: FamilyDefinition[];
  occurrences: FamilyOccurrence[];
  diagnostics?: string[];
}

export type FamilyErrorCode =
  | 'not-an-object'
  | 'unsupported-codec-version'
  | 'unknown-family-revision'
  | 'invalid';

export class FamilyCodecError extends Error {
  readonly code: FamilyErrorCode;
  constructor(code: FamilyErrorCode, message: string) {
    super(message);
    this.name = 'FamilyCodecError';
    this.code = code;
  }
}

/** A revision this build cannot resolve; the file must stay untouched. */
export class UnknownFamilyRevisionError extends FamilyCodecError {
  readonly occurrenceIds: string[];
  constructor(message: string, occurrenceIds: string[]) {
    super('unknown-family-revision', message);
    this.name = 'UnknownFamilyRevisionError';
    this.occurrenceIds = occurrenceIds;
  }
}

function fail(message: string): never {
  throw new FamilyCodecError('invalid', `Invalid family record: ${message}`);
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

function isUnit(value: unknown): value is FamilyLengthUnit {
  return value === 'mm' || value === 'm';
}

function isVec3(value: unknown): value is Vec3 {
  return isRecord(value) && isFiniteNumber(value.x) && isFiniteNumber(value.y)
    && isFiniteNumber(value.z);
}

function requireString(value: unknown, field: string): string {
  if (typeof value !== 'string' || !value.trim()) fail(`${field} must be a non-empty string.`);
  return value;
}

function requireRevision(value: unknown, field: string, allowZero = false): number {
  if (!Number.isSafeInteger(value) || (value as number) < (allowZero ? 0 : 1)) {
    fail(`${field} must be a ${allowZero ? 'non-negative' : 'positive'} integer.`);
  }
  return value as number;
}

/** Authored value → millimetres. The one and only conversion in the codec. */
export function parameterMm(parameter: ParameterValue): number {
  if (!isFiniteNumber(parameter.value)) fail('parameter.value must be a finite number.');
  if (!isUnit(parameter.unit)) fail('parameter.unit must be "mm" or "m".');
  return parameter.unit === 'm' ? parameter.value * 1000 : parameter.value;
}

function validateParameterValue(value: unknown, field: string): ParameterValue {
  if (!isRecord(value)) fail(`${field} must be an object {value, unit}.`);
  if (!isFiniteNumber(value.value)) fail(`${field}.value must be a finite number.`);
  if (!isUnit(value.unit)) fail(`${field}.unit must be "mm" or "m".`);
  return { value: value.value, unit: value.unit };
}

function validateParameterMap(value: unknown, field: string): Record<string, ParameterValue> {
  if (!isRecord(value)) fail(`${field} must be an object.`);
  const out: Record<string, ParameterValue> = {};
  for (const [name, parameter] of Object.entries(value)) {
    if (name in Object.prototype) fail(`${field}.${name} uses a reserved name.`);
    out[name] = validateParameterValue(parameter, `${field}.${name}`);
  }
  return out;
}

/** Normalised (millimetre) view with sorted keys. */
export function normalizedParameters(
  parameters: Record<string, ParameterValue>,
): Record<string, number> {
  const out: Record<string, number> = {};
  for (const name of Object.keys(parameters).sort()) {
    out[name] = parameterMm(parameters[name]);
  }
  return out;
}

/**
 * Authored view with sorted keys — the content-key hashing authority. Hashing
 * the authored value *and* its unit (rather than a converted number) makes the
 * key identical in every adapter and impossible to collide across units.
 */
export function authoredParameters(
  parameters: Record<string, ParameterValue>,
): Record<string, ParameterValue> {
  const out: Record<string, ParameterValue> = {};
  for (const name of Object.keys(parameters).sort()) {
    out[name] = { value: parameters[name].value, unit: parameters[name].unit };
  }
  return out;
}

/** FNV-1a 64-bit over canonical JSON; stable across runs and platforms. */
function hash64(text: string): string {
  let hash = 0xcbf29ce484222325n;
  const prime = 0x100000001b3n;
  for (let index = 0; index < text.length; index++) {
    hash ^= BigInt(text.charCodeAt(index));
    hash = (hash * prime) & 0xffffffffffffffffn;
  }
  return hash.toString(16).padStart(16, '0');
}

function canonicalContentKey(parts: Record<string, unknown>): string {
  return `fk1-${hash64(JSON.stringify(parts))}`;
}

/**
 * Content key of one definition revision: identity, revision, units, every
 * authored value (with its unit, sorted), and the recipe. A derived preview
 * cached under this key cannot be reused for another revision or unit. The
 * canonical JSON is identical in `cad_service/family_records.py`, so the
 * shared fixture's keys are checked by both adapters.
 */
export function familyContentKey(
  family: Omit<FamilyDefinition, 'contentKey'> | FamilyDefinition,
): string {
  return canonicalContentKey({
    familyId: family.familyId,
    definitionRevision: family.definitionRevision,
    sourceUnit: family.sourceUnit,
    source: family.source,
    materialId: family.material.materialId,
    materialRevision: family.material.revision,
    parameters: authoredParameters(family.parameters),
    recipe: family.recipe
      ? { kind: family.recipe.kind, parameters: authoredParameters(family.recipe.parameters), options: family.recipe.options ?? null }
      : null,
  });
}

function validateSource(value: unknown, field: string): FamilySource {
  if (!isRecord(value)) fail(`${field} must be an object.`);
  switch (value.kind) {
    case 'mechanical-library':
      return {
        kind: 'mechanical-library',
        libraryId: requireString(value.libraryId, `${field}.libraryId`),
        libraryRevision: requireString(value.libraryRevision, `${field}.libraryRevision`),
      };
    case 'cad-document':
      return {
        kind: 'cad-document',
        documentId: requireString(value.documentId, `${field}.documentId`),
        documentRevision: requireRevision(value.documentRevision, `${field}.documentRevision`),
      };
    case 'editable-recipe':
      return {
        kind: 'editable-recipe',
        recipeId: requireString(value.recipeId, `${field}.recipeId`),
        recipeDigest: requireString(value.recipeDigest, `${field}.recipeDigest`),
      };
    case 'legacy-static-geometry':
      return {
        kind: 'legacy-static-geometry',
        shapeId: requireString(value.shapeId, `${field}.shapeId`),
        fingerprint: requireString(value.fingerprint, `${field}.fingerprint`),
      };
    default:
      return fail(`${field}.kind is not a supported family source.`);
  }
}

function validateRecipe(value: unknown, field: string): FamilyRecipe {
  if (!isRecord(value)) fail(`${field} must be an object.`);
  const recipe: FamilyRecipe = {
    kind: requireString(value.kind, `${field}.kind`),
    parameters: validateParameterMap(value.parameters, `${field}.parameters`),
  };
  if (value.options !== undefined) {
    if (!isRecord(value.options)) fail(`${field}.options must be an object.`);
    const options: Record<string, string | number> = {};
    for (const [key, option] of Object.entries(value.options)) {
      if (typeof option !== 'string' && !isFiniteNumber(option)) {
        fail(`${field}.options.${key} must be a string or a finite number.`);
      }
      options[key] = option as string | number;
    }
    recipe.options = options;
  }
  return recipe;
}

function validateTransform(value: unknown, field: string, worldFrame: string): OccurrenceTransform {
  if (!isRecord(value)) fail(`${field} must be an object.`);
  const frame = requireString(value.frame, `${field}.frame`);
  if (frame !== worldFrame) {
    fail(`${field}.frame "${frame}" does not match the document world frame "${worldFrame}".`);
  }
  if (!isUnit(value.unit)) fail(`${field}.unit must be "mm" or "m".`);
  if (!isVec3(value.translation)) fail(`${field}.translation must be finite x/y/z numbers.`);
  let rotation: OccurrenceTransform['rotation'];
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

function validateOverrides(value: unknown, field: string): OccurrenceOverrides {
  if (value === undefined) return {};
  if (!isRecord(value)) fail(`${field} must be an object.`);
  const overrides: OccurrenceOverrides = {};
  if (value.material !== undefined) {
    if (!isRecord(value.material)) fail(`${field}.material must be an object.`);
    const materialId = value.material.materialId;
    if (materialId !== null && typeof materialId !== 'string') {
      fail(`${field}.material.materialId must be a string or null.`);
    }
    const material: NonNullable<OccurrenceOverrides['material']> = { materialId: materialId as string | null };
    if (value.material.densityKgM3 !== undefined) {
      if (!isFiniteNumber(value.material.densityKgM3)) {
        fail(`${field}.material.densityKgM3 must be a finite number.`);
      }
      material.densityKgM3 = value.material.densityKgM3;
    }
    overrides.material = material;
  }
  if (value.parameters !== undefined) {
    overrides.parameters = validateParameterMap(value.parameters, `${field}.parameters`);
  }
  return overrides;
}

function validateStaticGeometry(value: unknown, field: string): StaticGeometryRecord {
  if (!isRecord(value)) fail(`${field} must be an object.`);
  if (!isVec3(value.size)) fail(`${field}.size must be finite x/y/z numbers.`);
  const record: StaticGeometryRecord = {
    bodyObjectId: requireString(value.bodyObjectId, `${field}.bodyObjectId`),
    type: requireString(value.type, `${field}.type`),
    size: { ...value.size },
  };
  if (value.materialId !== undefined) {
    record.materialId = requireString(value.materialId, `${field}.materialId`);
  }
  if (value.note !== undefined) record.note = requireString(value.note, `${field}.note`);
  return record;
}

function validateFamily(value: unknown, index: number): FamilyDefinition {
  const field = `families[${index}]`;
  if (!isRecord(value)) fail(`${field} must be an object.`);
  const family: FamilyDefinition = {
    familyId: requireString(value.familyId, `${field}.familyId`),
    definitionRevision: requireRevision(value.definitionRevision, `${field}.definitionRevision`),
    name: requireString(value.name, `${field}.name`),
    source: validateSource(value.source, `${field}.source`),
    sourceUnit: (() => {
      if (!isUnit(value.sourceUnit)) fail(`${field}.sourceUnit must be "mm" or "m".`);
      return value.sourceUnit;
    })(),
    parameters: validateParameterMap(value.parameters, `${field}.parameters`),
    material: (() => {
      if (!isRecord(value.material)) fail(`${field}.material must be an object.`);
      const materialId = value.material.materialId;
      if (materialId !== null && typeof materialId !== 'string') {
        fail(`${field}.material.materialId must be a string or null.`);
      }
      const material: FamilyMaterial = {
        materialId: materialId as string | null,
        revision: requireRevision(value.material.revision, `${field}.material.revision`),
      };
      if (value.material.densityKgM3 !== undefined) {
        if (!isFiniteNumber(value.material.densityKgM3)) {
          fail(`${field}.material.densityKgM3 must be a finite number.`);
        }
        material.densityKgM3 = value.material.densityKgM3;
      }
      return material;
    })(),
    contentKey: '',
  };
  if (value.recipe !== undefined) family.recipe = validateRecipe(value.recipe, `${field}.recipe`);
  const expectedKey = familyContentKey(family);
  if (value.contentKey !== expectedKey) {
    fail(`${field}.contentKey does not match this definition revision (expected ${expectedKey}).`);
  }
  family.contentKey = expectedKey;
  return family;
}

function validateOccurrence(
  value: unknown,
  index: number,
  worldFrame: string,
): FamilyOccurrence {
  const field = `occurrences[${index}]`;
  if (!isRecord(value)) fail(`${field} must be an object.`);
  const familyId = value.familyId;
  if (familyId !== null && typeof familyId !== 'string') {
    fail(`${field}.familyId must be a string or null.`);
  }
  const occurrence: FamilyOccurrence = {
    occurrenceId: requireString(value.occurrenceId, `${field}.occurrenceId`),
    familyId: familyId as string | null,
    definitionRevision: requireRevision(value.definitionRevision, `${field}.definitionRevision`, true),
    name: requireString(value.name, `${field}.name`),
    revision: requireRevision(value.revision, `${field}.revision`),
    transform: validateTransform(value.transform, `${field}.transform`, worldFrame),
    overrides: validateOverrides(value.overrides, `${field}.overrides`),
  };
  if (value.unitProvenance !== undefined) {
    if (!isRecord(value.unitProvenance) || !isUnit(value.unitProvenance.unit)) {
      fail(`${field}.unitProvenance needs a unit of "mm" or "m".`);
    }
    occurrence.unitProvenance = {
      unit: value.unitProvenance.unit,
      source: requireString(value.unitProvenance.source, `${field}.unitProvenance.source`),
    };
  }
  if (value.staticGeometry !== undefined) {
    occurrence.staticGeometry = validateStaticGeometry(value.staticGeometry, `${field}.staticGeometry`);
  }
  if (occurrence.familyId === null) {
    if (occurrence.definitionRevision !== 0) {
      fail(`${field} has no family and must therefore pin definitionRevision 0.`);
    }
    if (!occurrence.staticGeometry) {
      fail(`${field} has no family and must keep its staticGeometry.`);
    }
  } else if (occurrence.staticGeometry) {
    fail(`${field} resolves to family "${occurrence.familyId}" and cannot also be static geometry.`);
  }
  return occurrence;
}

/**
 * Validate and normalise a family document. Throws `FamilyCodecError` for a
 * malformed record and `UnknownFamilyRevisionError` (naming every affected
 * occurrence) when an occurrence pins a definition revision this document's
 * family record cannot resolve. Nothing is written by this function.
 */
export function validateFamilyDocument(value: unknown): FamilyDocument {
  if (!isRecord(value)) {
    throw new FamilyCodecError('not-an-object', 'Invalid family record: expected an object.');
  }
  const codecVersion = value.codecVersion;
  if (!Number.isSafeInteger(codecVersion) || (codecVersion as number) < 1) {
    throw new FamilyCodecError('invalid', 'Invalid family record: codecVersion must be a positive integer.');
  }
  if ((codecVersion as number) > FAMILY_CODEC_VERSION) {
    throw new FamilyCodecError(
      'unsupported-codec-version',
      `Saved family records use codec v${codecVersion}; this build supports v${FAMILY_CODEC_VERSION}. The original file was left unchanged.`,
    );
  }
  if (!isUnit(value.defaultUnit)) fail('defaultUnit must be "mm" or "m".');
  const worldFrame = requireString(value.worldFrame, 'worldFrame');
  if (!Array.isArray(value.families)) fail('families must be an array.');
  if (!Array.isArray(value.occurrences)) fail('occurrences must be an array.');

  const families = value.families.map(validateFamily);
  const familyById = new Map<string, FamilyDefinition>();
  for (const family of families) {
    if (familyById.has(family.familyId)) fail(`duplicate family id "${family.familyId}".`);
    familyById.set(family.familyId, family);
  }
  const occurrences = value.occurrences.map((row, index) =>
    validateOccurrence(row, index, worldFrame));

  const seen = new Set<string>();
  const unresolved: string[] = [];
  const future: string[] = [];
  for (const occurrence of occurrences) {
    if (seen.has(occurrence.occurrenceId)) {
      fail(`duplicate occurrence id "${occurrence.occurrenceId}".`);
    }
    seen.add(occurrence.occurrenceId);
    if (occurrence.familyId === null) continue;
    const family = familyById.get(occurrence.familyId);
    if (!family) {
      // Unresolved references are preserved for explicit repair, never dropped
      // and never silently re-pointed at a different family.
      unresolved.push(`${occurrence.occurrenceId} -> ${occurrence.familyId}`);
      continue;
    }
    if (occurrence.definitionRevision > family.definitionRevision) {
      future.push(occurrence.occurrenceId);
    }
  }
  if (future.length) {
    throw new UnknownFamilyRevisionError(
      `Saved project uses family definition revisions this build does not know `
      + `(affected occurrences: ${future.join(', ')}). The original file was left unchanged; `
      + `open it with the newer build or repair the listed occurrences.`,
      future,
    );
  }

  const document: FamilyDocument = {
    codecVersion: FAMILY_CODEC_VERSION,
    worldFrame,
    defaultUnit: value.defaultUnit,
    families,
    occurrences,
  };
  const diagnostics: string[] = [];
  if (Array.isArray(value.diagnostics)) {
    for (const item of value.diagnostics) {
      if (typeof item !== 'string') fail('diagnostics entries must be strings.');
      diagnostics.push(item);
    }
  }
  for (const item of unresolved) diagnostics.push(`${UNRESOLVED_REFERENCE_PREFIX} ${item}.`);
  if (diagnostics.length) document.diagnostics = diagnostics;
  return document;
}

/** Deterministic JSON for the project file. Validates before encoding. */
export function encodeFamilyDocument(document: FamilyDocument): string {
  return JSON.stringify(validateFamilyDocument(document));
}

export interface FamilyDecodeResult {
  document: FamilyDocument;
  warnings: string[];
}

export const UNRESOLVED_REFERENCE_PREFIX = 'unresolved family reference';

/**
 * Decode a persisted family section. Throws on malformed input and on an
 * unknown future family revision (naming the affected occurrence IDs, so the
 * caller can leave the original file untouched). An *unresolved* family — a
 * reference this build simply does not have — is kept and reported as a
 * warning so the user can repair it explicitly; it never blocks the open.
 */
export function decodeFamilyDocument(raw: string): FamilyDecodeResult {
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    throw new FamilyCodecError('invalid', 'Invalid family record: not valid JSON.');
  }
  const document = validateFamilyDocument(value);
  const warnings = (document.diagnostics ?? [])
    .filter(item => item.startsWith(UNRESOLVED_REFERENCE_PREFIX));
  return { document, warnings };
}

export interface ResolvedOccurrence {
  occurrenceId: string;
  familyId: string | null;
  /** The definition revision both instances of one family resolve to. */
  definitionRevision: number;
  effectiveParametersMm: Record<string, number>;
  inheritedParameters: string[];
  overriddenParameters: string[];
  effectiveMaterial: { materialId: string | null; densityKgM3?: number } | null;
  materialInherited: boolean;
  /** Key for a derived preview of *this* occurrence's effective content. */
  previewKey: string;
  transform: OccurrenceTransform;
}

/**
 * Resolve one occurrence against its family: the family supplies every value
 * the occurrence did not override, and only those (propagation rule).
 */
export function resolveOccurrence(
  document: FamilyDocument,
  occurrenceId: string,
): ResolvedOccurrence {
  const occurrence = document.occurrences.find(row => row.occurrenceId === occurrenceId);
  if (!occurrence) fail(`unknown occurrence "${occurrenceId}".`);
  const family = occurrence.familyId === null
    ? undefined
    : document.families.find(row => row.familyId === occurrence.familyId);
  if (occurrence.familyId !== null && !family) {
    fail(`occurrence "${occurrence.occurrenceId}" references unresolved family "${occurrence.familyId}".`);
  }

  const overridden = Object.keys(occurrence.overrides.parameters ?? {}).sort();
  const effectiveParametersMm: Record<string, number> = family
    ? normalizedParameters(family.parameters)
    : {};
  for (const name of overridden) {
    effectiveParametersMm[name] = parameterMm(occurrence.overrides.parameters![name]);
  }
  const inheritedParameters = family
    ? Object.keys(family.parameters).filter(name => !overridden.includes(name)).sort()
    : [];

  const material = occurrence.overrides.material
    ? {
      materialId: occurrence.overrides.material.materialId,
      ...(occurrence.overrides.material.densityKgM3 !== undefined
        ? { densityKgM3: occurrence.overrides.material.densityKgM3 }
        : (family?.material.densityKgM3 !== undefined
          ? { densityKgM3: family.material.densityKgM3 }
          : {})),
    }
    : (family?.material
      ? {
        materialId: family.material.materialId,
        ...(family.material.densityKgM3 !== undefined
          ? { densityKgM3: family.material.densityKgM3 } : {}),
      }
      : null);

  const previewKey = canonicalContentKey({
    family: family ? family.contentKey : null,
    occurrenceId: occurrence.occurrenceId,
    parameters: effectiveParametersMm,
    material,
    unit: family?.sourceUnit ?? occurrence.transform.unit,
  });

  return {
    occurrenceId: occurrence.occurrenceId,
    familyId: occurrence.familyId,
    definitionRevision: family?.definitionRevision ?? occurrence.definitionRevision,
    effectiveParametersMm,
    inheritedParameters,
    overriddenParameters: overridden,
    effectiveMaterial: material,
    materialInherited: !occurrence.overrides.material,
    previewKey,
    transform: occurrence.transform,
  };
}

export interface FamilyEditResult {
  document: FamilyDocument;
  /** Occurrences whose value changed because they inherit the edited value. */
  propagated: string[];
  /** Occurrences that keep their own overridden value (detach-on-edit). */
  detached: string[];
}

/**
 * Edit one authored family parameter: bump the definition revision, recompute
 * the content key, and report which occurrences changed. Occurrences that
 * overrode the same parameter keep their own value. Returns a new document;
 * the input is never mutated.
 */
export function overrideFamilyParameter(
  document: FamilyDocument,
  familyId: string,
  name: string,
  value: ParameterValue,
): FamilyEditResult {
  const family = document.families.find(row => row.familyId === familyId);
  if (!family) fail(`unknown family "${familyId}".`);
  const parameters = { ...family.parameters, [name]: validateParameterValue(value, `parameters.${name}`) };
  const updated: FamilyDefinition = {
    ...family,
    definitionRevision: family.definitionRevision + 1,
    parameters,
  };
  updated.contentKey = familyContentKey(updated);

  const propagated: string[] = [];
  const detached: string[] = [];
  const occurrences = document.occurrences.map(occurrence => {
    if (occurrence.familyId !== familyId) return occurrence;
    const overriding = occurrence.overrides.parameters?.[name] !== undefined;
    if (overriding) {
      detached.push(occurrence.occurrenceId);
      return occurrence;
    }
    propagated.push(occurrence.occurrenceId);
    // The pose, UUID, material override and every other value stay untouched;
    // only the pinned revision and this occurrence's own revision move.
    return { ...occurrence, definitionRevision: updated.definitionRevision, revision: occurrence.revision + 1 };
  });

  return {
    document: validateFamilyDocument({
      ...document,
      families: document.families.map(row => (row.familyId === familyId ? updated : row)),
      occurrences,
    }),
    propagated: propagated.sort(),
    detached: detached.sort(),
  };
}

/**
 * Detach one occurrence value from the family (the parametric "detach on
 * edit" rule). Only this occurrence's revision moves; the family and its
 * siblings are untouched.
 */
export function setOccurrenceOverride(
  document: FamilyDocument,
  occurrenceId: string,
  overrides: OccurrenceOverrides,
): FamilyDocument {
  const occurrence = document.occurrences.find(row => row.occurrenceId === occurrenceId);
  if (!occurrence) fail(`unknown occurrence "${occurrenceId}".`);
  const merged: OccurrenceOverrides = {
    ...occurrence.overrides,
    ...(overrides.material !== undefined ? { material: overrides.material } : {}),
    ...(overrides.parameters !== undefined
      ? { parameters: { ...occurrence.overrides.parameters, ...overrides.parameters } }
      : {}),
  };
  return validateFamilyDocument({
    ...document,
    occurrences: document.occurrences.map(row => (row.occurrenceId === occurrenceId
      ? { ...row, overrides: merged, revision: row.revision + 1 }
      : row)),
  });
}

/** Drop an override again so the occurrence re-inherits the family value. */
export function clearOccurrenceOverride(
  document: FamilyDocument,
  occurrenceId: string,
  name: string,
): FamilyDocument {
  const occurrence = document.occurrences.find(row => row.occurrenceId === occurrenceId);
  if (!occurrence) fail(`unknown occurrence "${occurrenceId}".`);
  if (occurrence.overrides.parameters?.[name] === undefined) return document;
  const parameters = { ...occurrence.overrides.parameters };
  delete parameters[name];
  return validateFamilyDocument({
    ...document,
    occurrences: document.occurrences.map(row => (row.occurrenceId === occurrenceId
      ? { ...row, overrides: { ...row.overrides, parameters }, revision: row.revision + 1 }
      : row)),
  });
}

/* ------------------------------------------------------------------ *
 * Migration of a historical project file
 * ------------------------------------------------------------------ */

export interface LegacySceneRow {
  id: string;
  name: string;
  type: string;
  position: Vec3;
  size: Vec3;
  lengthUnit?: FamilyLengthUnit;
  materialId?: string;
}

export interface MigrationResult {
  /** Migrated file bytes; byte-identical to the input when nothing changed. */
  raw: string;
  document: FamilyDocument;
  diagnostics: string[];
  changed: boolean;
  /** The exact bytes to restore for an undo of this migration. */
  undoRaw: string;
}

function asLegacyRows(value: unknown): LegacySceneRow[] {
  if (!Array.isArray(value)) return [];
  const rows: LegacySceneRow[] = [];
  for (const [index, row] of value.entries()) {
    if (!isRecord(row)) fail(`bodyParts[${index}] must be an object.`);
    rows.push({
      id: requireString(row.id, `bodyParts[${index}].id`),
      name: requireString(row.name, `bodyParts[${index}].name`),
      type: requireString(row.type, `bodyParts[${index}].type`),
      position: isVec3(row.position) ? { ...row.position } : { x: 0, y: 0, z: 0 },
      size: isVec3(row.size) ? { ...row.size } : { x: 0, y: 0, z: 0 },
      ...(row.lengthUnit === 'mm' || row.lengthUnit === 'm' ? { lengthUnit: row.lengthUnit } : {}),
      ...(typeof row.materialId === 'string' ? { materialId: row.materialId } : {}),
    });
  }
  return rows;
}

/**
 * Migrate a historical project file into the family/occurrence format.
 *
 * When a row's family cannot be identified — which is every row of a file
 * written before families existed — the migration **preserves** the row's
 * static geometry (it stays in `bodyParts`, the single geometry authority) and
 * records its unit provenance: the unit the persisted numbers were authored
 * in and *why* that unit is believed (an explicit `lengthUnit` tag versus the
 * documented legacy SI interpretation). The row becomes an unresolved
 * occurrence that keeps its UUID and pose and can be adopted by a family later
 * (`adoptFamilyForStaticOccurrence`), or repaired explicitly.
 *
 * Migration is idempotent: re-running it on the file it produced returns
 * byte-identical bytes with `changed: false`. `undoRaw` restores the exact
 * input bytes.
 */
export function migrateLegacyProjectDocument(raw: string): MigrationResult {
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    throw new FamilyCodecError('invalid', 'Invalid project file: not valid JSON.');
  }
  if (!isRecord(value)) {
    throw new FamilyCodecError('invalid', 'Invalid project file: expected an object.');
  }
  if (value.families !== undefined) {
    // Already migrated: re-validate without touching a single byte.
    if (!isRecord(value.families)) fail('families must be an object.');
    const { document, warnings } = decodeFamilyDocument(JSON.stringify(value.families));
    return { raw, document, diagnostics: warnings, changed: false, undoRaw: raw };
  }

  const rows = asLegacyRows(value.bodyParts);
  const worldFrame = 'world';
  const defaultUnit: FamilyLengthUnit = 'mm';
  const diagnostics: string[] = [];
  const occurrences: FamilyOccurrence[] = rows.map(row => {
    // Legacy rows carry no unit tag; the project codec documents their numbers
    // as SI (metres) — record that previous interpretation instead of
    // inventing a new one.
    const unit: FamilyLengthUnit = row.lengthUnit ?? 'm';
    const source = row.lengthUnit ? 'explicit-scene-length-unit' : 'legacy-persisted-si';
    diagnostics.push(
      `occurrence ${row.id} kept as static geometry: no family identified (${unit} provenance: ${source}).`,
    );
    return {
      occurrenceId: row.id,
      familyId: null,
      definitionRevision: 0,
      name: row.name,
      revision: 1,
      transform: {
        frame: worldFrame,
        unit,
        translation: { ...row.position },
      },
      overrides: {},
      unitProvenance: { unit, source },
      staticGeometry: {
        bodyObjectId: row.id,
        type: row.type,
        size: { ...row.size },
        ...(row.materialId ? { materialId: row.materialId } : {}),
        note: 'Static geometry preserved from a pre-family project file.',
      },
    };
  });

  const document = validateFamilyDocument({
    codecVersion: FAMILY_CODEC_VERSION,
    worldFrame,
    defaultUnit,
    families: [],
    occurrences,
    diagnostics,
  });
  const migrated = { ...value, families: JSON.parse(encodeFamilyDocument(document)) };
  return {
    raw: JSON.stringify(migrated),
    document,
    diagnostics,
    changed: true,
    undoRaw: raw,
  };
}

/**
 * Explicit repair: adopt an unresolved static occurrence into a real family.
 * Geometry stays in `bodyParts`; the occurrence keeps its UUID and pose and
 * gains the family identity, so two adopted rows can share one definition.
 */
export function adoptFamilyForStaticOccurrence(
  document: FamilyDocument,
  occurrenceId: string,
  family: FamilyDefinition,
): FamilyDocument {
  const occurrence = document.occurrences.find(row => row.occurrenceId === occurrenceId);
  if (!occurrence) fail(`unknown occurrence "${occurrenceId}".`);
  if (occurrence.familyId !== null) {
    fail(`occurrence "${occurrenceId}" already references family "${occurrence.familyId}".`);
  }
  const families = document.families.some(row => row.familyId === family.familyId)
    ? document.families
    : [...document.families, family];
  return validateFamilyDocument({
    ...document,
    families,
    occurrences: document.occurrences.map(row => (row.occurrenceId === occurrenceId
      ? {
        ...row,
        familyId: family.familyId,
        definitionRevision: family.definitionRevision,
        revision: row.revision + 1,
        staticGeometry: undefined,
      }
      : row)),
    diagnostics: (document.diagnostics ?? []).filter(item => !item.includes(occurrenceId)),
  });
}
