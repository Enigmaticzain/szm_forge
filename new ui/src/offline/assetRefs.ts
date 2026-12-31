/**
 * Project asset references and offline send-project previews (assignment 13.003).
 *
 * The normalized asset record is an *exchange* format.  This module deliberately
 * persists a smaller, project-specific AssetRef section instead: stable project
 * IDs, approved source identity/digest, variant, rights/eligibility and occurrence
 * transforms.  Payload bytes never enter the project file.
 *
 * All functions are pure with respect to the supplied project.  In particular a
 * bad resolver result or a cancelled preview cannot partially update a project.
 * The module has no React, storage, network or third-party dependency.  SHA-256
 * is implemented here because the offline module must also run in a clean
 * browser profile without a platform crypto provider.
 */

import type { PartContract } from './partContract';

export const ASSET_REFS_CONTRACT_VERSION = 1;

export const ASSET_ACTIONS = ['view', 'modify', 'export', 'redistribute', 'train'] as const;
export type AssetAction = (typeof ASSET_ACTIONS)[number];
export type Permission = 'allowed' | 'denied' | 'unknown';

/** Rights may contain additional provider-specific actions; known actions are
 * interpreted by the permission fold and all values are validated. */
export type AssetRights = Partial<Record<AssetAction, Permission>> & {
  [action: string]: Permission | undefined;
};

export interface AssetEligibility {
  preview: boolean;
  collision: boolean;
  dynamics: boolean;
  manufacture: boolean;
  display?: boolean;
}

export type Vec3Tuple = [number, number, number];
export type QuaternionTuple = [number, number, number, number];
export type UpAxis = 'X' | 'Y' | 'Z' | '-X' | '-Y' | '-Z';

export interface AssetSource {
  metres_per_unit: number;
  up: UpAxis;
  hand: 'left' | 'right';
}

export interface AssetDependency {
  path: string;
  sha256: string;
  rights: AssetRights;
  kind?: string;
  owner?: string;
  revision?: string;
  evidence?: string;
  status?: string;
  dependencies?: AssetDependency[];
}

export interface AssetOccurrence {
  /** Optional stable project ID; adapters may derive one from the occurrence path. */
  id?: string;
  path: string;
  prototype: string;
  parent: string | null;
  translation_m: Vec3Tuple;
  /** Unit quaternion, scalar last (xyzw). */
  rotation_xyzw: QuaternionTuple;
  /** Positive scale; flipped/zero/non-rigid transforms are rejected explicitly. */
  scale: Vec3Tuple;
  variant?: string;
}

/** Normalized exchange record from agent_plans/README.md#asset-contract. */
export interface AssetRecord {
  provider: string;
  package_id: string;
  revision: string;
  path: string;
  sha256: string;
  variant?: string;
  dependencies: AssetDependency[];
  source: AssetSource;
  occurrences: AssetOccurrence[];
  properties: Record<string, unknown>;
  rights: AssetRights;
  /** Optional separate provider/registry and model layers used by permissions.py. */
  registry_rights?: AssetRights;
  model_rights?: AssetRights;
  owner?: string;
  evidence?: string;
  attribution?: string;
  spdx?: string;
  custom_terms?: unknown;
  eligible: AssetEligibility;
  diagnostics: string[];
}

export interface AssetOccurrenceBinding extends AssetOccurrence {
  id: string;
}

/** Persistent project reference, not the normalized exchange record. */
export interface AssetRef {
  id: string;
  provider: string;
  packageId: string;
  revision: string;
  path: string;
  /** Approved source-content SHA-256. */
  sha256: string;
  /** Server-issued import receipt used to resolve bytes without trusting the browser. */
  receiptId?: string;
  variant?: string;
  dependencies: AssetDependency[];
  source: AssetSource;
  occurrences: AssetOccurrenceBinding[];
  rights: AssetRights;
  registry_rights?: AssetRights;
  model_rights?: AssetRights;
  owner?: string;
  evidence?: string;
  attribution?: string;
  spdx?: string;
  custom_terms?: unknown;
  eligible: AssetEligibility;
  diagnostics: string[];
}

export interface AssetInputBinding {
  path: string;
  sha256: string;
}

export interface PersistedSolveBinding {
  solveId: string;
  assetId: string;
  /** Root plus every nested dependency, sorted by path and digest. */
  inputs: AssetInputBinding[];
  /** SHA-256 of the canonical input list; binds a result to the complete tree. */
  inputDigest: string;
  /** Missing from older byte-only bindings. Never upgrade on read. */
  sourceDigest?: string;
  occurrenceId?: string;
  studyDigest?: string;
}

export interface AssetRefsProject {
  contractVersion: typeof ASSET_REFS_CONTRACT_VERSION;
  assets: AssetRef[];
  solves: PersistedSolveBinding[];
}

export interface AssetProjectEntry {
  id: string;
  record: AssetRecord;
  /** Optional server-issued receipt; older exchange records remain valid. */
  receiptId?: string;
}

export interface SolveBindingInput {
  solveId: string;
  assetId: string;
}

export interface TransferReference {
  assetId: string;
  path: string;
  sha256: string;
  kind: string;
  rights: AssetRights;
}

export type AssetBytes = Uint8Array | ArrayBuffer;
export type ResolveAssetPayload = (
  reference: TransferReference,
  signal?: AbortSignal,
) => AssetBytes | null | undefined | Promise<AssetBytes | null | undefined>;

export interface TransferPreviewOptions {
  action?: AssetAction;
  signal?: AbortSignal;
}

export interface TransferItem {
  assetId: string;
  path: string;
  kind: string;
  sha256: string;
  actualSha256?: string;
  permission: Permission;
  bundled: boolean;
  referenced: boolean;
  reason: string | null;
}

export interface PlaceholderPose {
  translation_m: Vec3Tuple;
  rotation_xyzw: QuaternionTuple;
  scale: Vec3Tuple;
}

export interface TransferPlaceholder {
  name: string;
  assetId: string;
  itemPath: string;
  occurrenceId: string | null;
  prototype: string | null;
  parent: string | null;
  pose: PlaceholderPose | null;
  reason: string;
}

export interface TransferPreview {
  contractVersion: typeof ASSET_REFS_CONTRACT_VERSION;
  action: AssetAction;
  /** True only for a complete, unmodified payload bundle. */
  bundleable: boolean;
  assets: AssetRef[];
  items: TransferItem[];
  placeholders: TransferPlaceholder[];
  diagnostics: string[];
}

export interface ObservedAssetPayload {
  path: string;
  bytes: AssetBytes;
}

export interface SolveAssessment {
  solveId: string;
  assetId: string;
  valid: boolean;
  reasons: string[];
  inputDigest: string;
  currentInputDigest: string | null;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

function fail(message: string): never {
  throw new Error(`Invalid asset reference: ${message}`);
}

function requiredString(value: unknown, field: string): string {
  if (typeof value !== 'string' || !value.trim()) fail(`${field} must be a non-empty string.`);
  return value;
}

function optionalString(value: unknown, field: string): string | undefined {
  if (value === undefined) return undefined;
  return requiredString(value, field);
}

export function validateReceiptId(value: unknown): string {
  if (typeof value !== 'string' || !/^[0-9a-f]{32}$/.test(value)) {
    fail('receiptId must be 32 lowercase hexadecimal characters.');
  }
  return value;
}

function sha256(value: unknown, field: string): string {
  if (typeof value !== 'string' || !/^[0-9a-f]{64}$/.test(value)) {
    fail(`${field} must be 64 lowercase hexadecimal SHA-256 characters.`);
  }
  return value;
}

function assetPath(value: unknown, field: string): string {
  const path = requiredString(value, field);
  if (path.includes('\0') || path.includes('\\') || path.startsWith('/') || /^[A-Za-z]:/.test(path)) {
    fail(`${field} must be a portable relative path.`);
  }
  const parts = path.split('/');
  if (parts.some(part => part === '' || part === '.' || part === '..')) {
    fail(`${field} contains an empty, current-directory or parent-directory segment.`);
  }
  return path;
}

function vector(value: unknown, length: 3 | 4, field: string): number[] {
  if (!Array.isArray(value) || value.length !== length) fail(`${field} must have ${length} numbers.`);
  return value.map((entry, index) => {
    if (!isFiniteNumber(entry)) fail(`${field}[${index}] must be finite.`);
    return entry;
  });
}

function vec3(value: unknown, field: string): Vec3Tuple {
  return vector(value, 3, field) as Vec3Tuple;
}

function quaternion(value: unknown, field: string): QuaternionTuple {
  const result = vector(value, 4, field) as QuaternionTuple;
  const length = Math.hypot(...result);
  if (Math.abs(length - 1) > 1e-9) fail(`${field} must be a unit quaternion (scalar last).`);
  return result;
}

function scale(value: unknown, field: string): Vec3Tuple {
  const result = vec3(value, field);
  if (result.some(entry => entry <= 0)) {
    fail(`${field} must be positive; flipped, zero or non-rigid scale is rejected.`);
  }
  return result;
}

function permission(value: unknown, field: string): Permission {
  if (value !== 'allowed' && value !== 'denied' && value !== 'unknown') {
    fail(`${field} must be allowed, denied or unknown.`);
  }
  return value;
}

function rights(value: unknown, field: string): AssetRights {
  if (!isRecord(value)) fail(`${field} must be an object.`);
  const result: AssetRights = {};
  for (const [action, decision] of Object.entries(value)) {
    if (action === '__proto__') fail(`${field} contains an unsafe action key.`);
    result[action] = permission(decision, `${field}.${action}`);
  }
  return result;
}

function eligibility(value: unknown, field: string): AssetEligibility {
  if (!isRecord(value)) fail(`${field} must be an object.`);
  const result: AssetEligibility = {
    preview: false,
    collision: false,
    dynamics: false,
    manufacture: false,
  };
  for (const key of ['preview', 'collision', 'dynamics', 'manufacture', 'display'] as const) {
    const entry = value[key];
    if (entry !== undefined) {
      if (typeof entry !== 'boolean') fail(`${field}.${key} must be boolean.`);
      if (key === 'display') result.display = entry;
      else result[key] = entry;
    }
  }
  return result;
}

function source(value: unknown, field: string): AssetSource {
  if (!isRecord(value)) fail(`${field} must be an object.`);
  if (!isFiniteNumber(value.metres_per_unit) || value.metres_per_unit <= 0) {
    fail(`${field}.metres_per_unit must be a positive finite number; missing units are rejected.`);
  }
  if (!['X', 'Y', 'Z', '-X', '-Y', '-Z'].includes(value.up as string)) {
    fail(`${field}.up must be X, Y, Z, -X, -Y or -Z.`);
  }
  if (value.hand !== 'left' && value.hand !== 'right') {
    fail(`${field}.hand must be left or right.`);
  }
  return {
    metres_per_unit: value.metres_per_unit,
    up: value.up as UpAxis,
    hand: value.hand,
  };
}

function occurrence(value: unknown, field: string): AssetOccurrence {
  if (!isRecord(value)) fail(`${field} must be an object.`);
  const parent = value.parent;
  if (parent !== null && (typeof parent !== 'string' || !parent.trim())) {
    fail(`${field}.parent must be null or a non-empty string.`);
  }
  const result: AssetOccurrence = {
    path: requiredString(value.path, `${field}.path`),
    prototype: requiredString(value.prototype, `${field}.prototype`),
    parent,
    translation_m: vec3(value.translation_m, `${field}.translation_m`),
    rotation_xyzw: quaternion(value.rotation_xyzw, `${field}.rotation_xyzw`),
    scale: scale(value.scale, `${field}.scale`),
  };
  const id = optionalString(value.id, `${field}.id`);
  const variant = optionalString(value.variant, `${field}.variant`);
  if (id !== undefined) result.id = id;
  if (variant !== undefined) result.variant = variant;
  return result;
}

function dependency(value: unknown, field: string, ancestors: Set<object>): AssetDependency {
  if (!isRecord(value)) fail(`${field} must be an object.`);
  if (ancestors.has(value)) fail(`${field} contains a dependency cycle.`);
  ancestors.add(value);
  const result: AssetDependency = {
    path: assetPath(value.path, `${field}.path`),
    sha256: sha256(value.sha256, `${field}.sha256`),
    rights: rights(value.rights, `${field}.rights`),
  };
  for (const key of ['kind', 'owner', 'revision', 'evidence', 'status'] as const) {
    const entry = optionalString(value[key], `${field}.${key}`);
    if (entry !== undefined) result[key] = entry;
  }
  if (value.dependencies !== undefined) {
    if (!Array.isArray(value.dependencies)) fail(`${field}.dependencies must be an array.`);
    result.dependencies = value.dependencies.map((entry, index) =>
      dependency(entry, `${field}.dependencies[${index}]`, ancestors));
  }
  ancestors.delete(value);
  return result;
}

/** Detach JSON-like data and reject values that could not be persisted losslessly. */
function jsonValue(value: unknown, field: string, ancestors = new Set<object>()): unknown {
  if (value === null || typeof value === 'string' || typeof value === 'boolean') return value;
  if (isFiniteNumber(value)) return value;
  if (Array.isArray(value)) {
    if (ancestors.has(value)) fail(`${field} contains a cycle.`);
    ancestors.add(value);
    const result = value.map((entry, index) => jsonValue(entry, `${field}[${index}]`, ancestors));
    ancestors.delete(value);
    return result;
  }
  if (isRecord(value)) {
    if (ancestors.has(value)) fail(`${field} contains a cycle.`);
    ancestors.add(value);
    const result: Record<string, unknown> = {};
    for (const [key, entry] of Object.entries(value)) {
      if (key === '__proto__') fail(`${field} contains an unsafe key.`);
      result[key] = jsonValue(entry, `${field}.${key}`, ancestors);
    }
    ancestors.delete(value);
    return result;
  }
  return fail(`${field} must contain only JSON values.`);
}

function optionalJson(value: unknown, field: string): unknown {
  return value === undefined ? undefined : jsonValue(value, field);
}

function checkDependencyPaths(rootPath: string, dependencies: readonly AssetDependency[]): void {
  const seen = new Map<string, string>([[rootPath, 'asset']]);
  const visit = (items: readonly AssetDependency[]): void => {
    for (const item of items) {
      const previous = seen.get(item.path);
      if (previous !== undefined) {
        fail(`conflicting asset/dependency ID at path "${item.path}" (${previous} and dependency).`);
      }
      seen.set(item.path, 'dependency');
      visit(item.dependencies ?? []);
    }
  };
  visit(dependencies);
}

/** Strictly decode and detach an untrusted normalized exchange record. */
export function decodeAssetRecord(value: unknown): AssetRecord {
  if (!isRecord(value)) fail('expected an object.');
  const result: AssetRecord = {
    provider: requiredString(value.provider, 'provider'),
    package_id: requiredString(value.package_id, 'package_id'),
    revision: requiredString(value.revision, 'revision'),
    path: assetPath(value.path, 'path'),
    sha256: sha256(value.sha256, 'sha256'),
    dependencies: [],
    source: source(value.source, 'source'),
    occurrences: [],
    properties: jsonValue(value.properties, 'properties') as Record<string, unknown>,
    rights: rights(value.rights, 'rights'),
    eligible: eligibility(value.eligible, 'eligible'),
    diagnostics: [],
  };
  if (!isRecord(result.properties)) fail('properties must be an object.');
  if (!Array.isArray(value.dependencies)) fail('dependencies must be an array.');
  result.dependencies = value.dependencies.map((entry, index) =>
    dependency(entry, `dependencies[${index}]`, new Set()));
  if (!Array.isArray(value.occurrences)) fail('occurrences must be an array.');
  result.occurrences = value.occurrences.map((entry, index) =>
    occurrence(entry, `occurrences[${index}]`));
  if (!Array.isArray(value.diagnostics)
    || !value.diagnostics.every(entry => typeof entry === 'string')) {
    fail('diagnostics must be an array of strings.');
  }
  result.diagnostics = [...value.diagnostics];
  const occurrencePaths = new Set<string>();
  const occurrenceIds = new Set<string>();
  for (const item of result.occurrences) {
    if (occurrencePaths.has(item.path)) fail(`duplicate occurrence path "${item.path}".`);
    occurrencePaths.add(item.path);
    if (item.id !== undefined) {
      if (occurrenceIds.has(item.id)) fail(`duplicate occurrence ID "${item.id}".`);
      occurrenceIds.add(item.id);
    }
  }
  checkDependencyPaths(result.path, result.dependencies);
  for (const key of ['variant', 'owner', 'evidence', 'attribution', 'spdx'] as const) {
    const entry = optionalString(value[key], key);
    if (entry !== undefined) result[key] = entry;
  }
  for (const key of ['registry_rights', 'model_rights'] as const) {
    if (value[key] !== undefined) result[key] = rights(value[key], key);
  }
  const customTerms = optionalJson(value.custom_terms, 'custom_terms');
  if (customTerms !== undefined) result.custom_terms = customTerms;
  return result;
}

function refFromRecord(id: string, record: AssetRecord): AssetRef {
  const ref: AssetRef = {
    id: requiredString(id, 'id'),
    provider: record.provider,
    packageId: record.package_id,
    revision: record.revision,
    path: record.path,
    sha256: record.sha256,
    dependencies: record.dependencies,
    source: record.source,
    occurrences: record.occurrences.map(item => ({
      ...item,
      id: item.id ?? `${id}:${item.path}`,
    })),
    rights: record.rights,
    eligible: record.eligible,
    diagnostics: record.diagnostics,
  };
  for (const key of ['variant', 'registry_rights', 'model_rights', 'owner', 'evidence', 'attribution', 'spdx', 'custom_terms'] as const) {
    const entry = record[key];
    if (entry !== undefined) {
      // The record decoder has already validated these fields.
      (ref as unknown as Record<string, unknown>)[key] = entry;
    }
  }
  return ref;
}

/** Convert an exchange record to the smaller persistent project reference. */
export function assetRefFromRecord(id: string, value: unknown): AssetRef {
  return decodeAssetRef(refFromRecord(id, decodeAssetRecord(value)));
}

/** Rebuild an exchange record for an adapter or the Python bundle service.
 * Exchange-only properties are intentionally not invented; they remain in the
 * source adapter and are represented by an empty object here. */
export function assetRecordFromRef(value: AssetRef): AssetRecord {
  const ref = decodeAssetRef(value);
  return decodeAssetRecord({
    provider: ref.provider,
    package_id: ref.packageId,
    revision: ref.revision,
    path: ref.path,
    sha256: ref.sha256,
    variant: ref.variant,
    dependencies: ref.dependencies,
    source: ref.source,
    occurrences: ref.occurrences,
    properties: {},
    rights: ref.rights,
    registry_rights: ref.registry_rights,
    model_rights: ref.model_rights,
    owner: ref.owner,
    evidence: ref.evidence,
    attribution: ref.attribution,
    spdx: ref.spdx,
    custom_terms: ref.custom_terms,
    eligible: ref.eligible,
    diagnostics: ref.diagnostics,
  });
}

function decodeAssetRef(value: unknown): AssetRef {
  if (!isRecord(value)) fail('asset ref must be an object.');
  const id = requiredString(value.id, 'id');
  const record = decodeAssetRecord({
    provider: value.provider,
    package_id: value.packageId,
    revision: value.revision,
    path: value.path,
    sha256: value.sha256,
    variant: value.variant,
    dependencies: value.dependencies,
    source: value.source,
    occurrences: value.occurrences,
    properties: {},
    rights: value.rights,
    registry_rights: value.registry_rights,
    model_rights: value.model_rights,
    owner: value.owner,
    evidence: value.evidence,
    attribution: value.attribution,
    spdx: value.spdx,
    custom_terms: value.custom_terms,
    eligible: value.eligible,
    diagnostics: value.diagnostics,
  });
  if ('receipt_id' in value || 'package_id' in value) fail('Use receiptId and packageId in a project.');
  const receiptId = value.receiptId === undefined ? undefined : validateReceiptId(value.receiptId);
  const occurrenceIds = new Set<string>();
  const occurrences = record.occurrences.map((item, index) => {
    const occurrenceId = requiredString(item.id, `occurrences[${index}].id`);
    if (occurrenceIds.has(occurrenceId)) fail(`duplicate occurrence ID "${occurrenceId}".`);
    occurrenceIds.add(occurrenceId);
    return { ...item, id: occurrenceId };
  });
  const ref: AssetRef = {
    id,
    provider: record.provider,
    packageId: record.package_id,
    revision: record.revision,
    path: record.path,
    sha256: record.sha256,
    dependencies: record.dependencies,
    source: record.source,
    occurrences,
    rights: record.rights,
    eligible: record.eligible,
    diagnostics: record.diagnostics,
  };
  if (receiptId !== undefined) ref.receiptId = receiptId;
  for (const key of ['variant', 'registry_rights', 'model_rights', 'owner', 'evidence', 'attribution', 'spdx', 'custom_terms'] as const) {
    const entry = record[key];
    if (entry !== undefined) (ref as unknown as Record<string, unknown>)[key] = entry;
  }
  return ref;
}

function mostRestrictive(...values: Permission[]): Permission {
  if (values.includes('denied')) return 'denied';
  if (values.includes('unknown')) return 'unknown';
  return values.length > 0 && values.every(value => value === 'allowed') ? 'allowed' : 'unknown';
}

function decision(rightsValue: AssetRights | undefined, action: AssetAction): Permission {
  return rightsValue?.[action] ?? 'unknown';
}

function ownPermission(record: AssetRecord | AssetDependency, action: AssetAction): Permission {
  const withLayers = record as AssetRecord;
  const registry = withLayers.registry_rights ?? record.rights;
  const model = withLayers.model_rights ?? record.rights;
  return mostRestrictive(decision(registry, action), decision(model, action));
}

function bytesOf(value: AssetBytes): Uint8Array {
  return value instanceof Uint8Array ? value : new Uint8Array(value);
}

// SHA-256 constants from the published algorithm (FIPS 180-4), not copied from
// a platform or third-party asset implementation.
const SHA256_K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
]);

function rotateRight(value: number, bits: number): number {
  return (value >>> bits) | (value << (32 - bits));
}

/** Pure SHA-256 over bytes; returns 64 lowercase hexadecimal characters. */
export function sha256Hex(input: AssetBytes): string {
  const bytes = bytesOf(input);
  const bitLength = bytes.length * 8;
  const paddedLength = Math.ceil((bytes.length + 9) / 64) * 64;
  const padded = new Uint8Array(paddedLength);
  padded.set(bytes);
  padded[bytes.length] = 0x80;
  const view = new DataView(padded.buffer);
  view.setUint32(paddedLength - 8, Math.floor(bitLength / 0x100000000), false);
  view.setUint32(paddedLength - 4, bitLength % 0x100000000, false);

  let h0 = 0x6a09e667;
  let h1 = 0xbb67ae85;
  let h2 = 0x3c6ef372;
  let h3 = 0xa54ff53a;
  let h4 = 0x510e527f;
  let h5 = 0x9b05688c;
  let h6 = 0x1f83d9ab;
  let h7 = 0x5be0cd19;
  const words = new Uint32Array(64);
  for (let offset = 0; offset < paddedLength; offset += 64) {
    for (let index = 0; index < 16; index += 1) words[index] = view.getUint32(offset + index * 4, false);
    for (let index = 16; index < 64; index += 1) {
      const x = words[index - 15];
      const y = words[index - 2];
      const s0 = rotateRight(x, 7) ^ rotateRight(x, 18) ^ (x >>> 3);
      const s1 = rotateRight(y, 17) ^ rotateRight(y, 19) ^ (y >>> 10);
      words[index] = (words[index - 16] + s0 + words[index - 7] + s1) >>> 0;
    }
    let a = h0;
    let b = h1;
    let c = h2;
    let d = h3;
    let e = h4;
    let f = h5;
    let g = h6;
    let h = h7;
    for (let index = 0; index < 64; index += 1) {
      const sum1 = rotateRight(e, 6) ^ rotateRight(e, 11) ^ rotateRight(e, 25);
      const choose = (e & f) ^ (~e & g);
      const temp1 = (h + sum1 + choose + SHA256_K[index] + words[index]) >>> 0;
      const sum0 = rotateRight(a, 2) ^ rotateRight(a, 13) ^ rotateRight(a, 22);
      const majority = (a & b) ^ (a & c) ^ (b & c);
      const temp2 = (sum0 + majority) >>> 0;
      h = g;
      g = f;
      f = e;
      e = (d + temp1) >>> 0;
      d = c;
      c = b;
      b = a;
      a = (temp1 + temp2) >>> 0;
    }
    h0 = (h0 + a) >>> 0;
    h1 = (h1 + b) >>> 0;
    h2 = (h2 + c) >>> 0;
    h3 = (h3 + d) >>> 0;
    h4 = (h4 + e) >>> 0;
    h5 = (h5 + f) >>> 0;
    h6 = (h6 + g) >>> 0;
    h7 = (h7 + h) >>> 0;
  }
  return [h0, h1, h2, h3, h4, h5, h6, h7]
    .map(value => value.toString(16).padStart(8, '0')).join('');
}

function compareUtf8(left: string, right: string): number {
  const a = new TextEncoder().encode(left);
  const b = new TextEncoder().encode(right);
  const length = Math.min(a.length, b.length);
  for (let index = 0; index < length; index += 1) {
    if (a[index] !== b[index]) return a[index] - b[index];
  }
  return a.length - b.length;
}

function compareBindings(left: AssetInputBinding, right: AssetInputBinding): number {
  return compareUtf8(left.path, right.path) || compareUtf8(left.sha256, right.sha256);
}

function canonicalInputs(inputs: readonly AssetInputBinding[]): string {
  const sorted = [...inputs].sort(compareBindings);
  return JSON.stringify(sorted.map(input => ({ path: input.path, sha256: input.sha256 })));
}

/** Canonical combined SHA over root and all nested dependency identities. */
export function digestAssetInputs(inputs: readonly AssetInputBinding[]): string {
  if (!Array.isArray(inputs) || inputs.length === 0) fail('at least one input binding is required.');
  const validated = inputs.map((input, index) => ({
    path: assetPath(input.path, `inputs[${index}].path`),
    sha256: sha256(input.sha256, `inputs[${index}].sha256`),
  }));
  const paths = new Set<string>();
  for (const input of validated) {
    if (paths.has(input.path)) fail(`duplicate input path "${input.path}".`);
    paths.add(input.path);
  }
  return sha256Hex(new TextEncoder().encode(canonicalInputs(validated)));
}

/** Root plus nested dependency bindings used by both Python and TypeScript. */
export function assetInputBindings(ref: AssetRef): AssetInputBinding[] {
  const decoded = decodeAssetRef(ref);
  const result: AssetInputBinding[] = [{ path: decoded.path, sha256: decoded.sha256 }];
  const visit = (items: readonly AssetDependency[]): void => {
    for (const item of items) {
      result.push({ path: item.path, sha256: item.sha256 });
      visit(item.dependencies ?? []);
    }
  };
  visit(decoded.dependencies);
  return result.sort(compareBindings);
}

export function combinedAssetInputDigest(ref: AssetRef): string {
  return digestAssetInputs(assetInputBindings(ref));
}

function sourceDigest(ref: AssetRef, occurrenceId?: string): string {
  const edges: string[][] = [];
  function visit(parent: string, nodes: AssetDependency[]) {
    for (const node of nodes) {
      edges.push([parent, node.path, node.revision ?? '']);
      visit(node.path, node.dependencies ?? []);
    }
  }
  visit(ref.path, ref.dependencies);
  edges.sort((a, b) => a[1] < b[1] ? -1 : a[1] > b[1] ? 1 : 0);
  return sha256Hex(new TextEncoder().encode(JSON.stringify([
    ref.provider, ref.packageId, ref.path, ref.revision, ref.variant,
    ref.source.metres_per_unit, ref.source.up, ref.source.hand, edges, occurrenceId,
  ])));
}

/** Input evidence supplied by the study owner, never inferred from current bytes.
 * The solver manifest digest covers parameters, configuration, boundary conditions,
 * mesh and imported evidence. The contract and placement belong to this project. */
export interface OccurrenceStudy {
  occurrenceId: string;
  contract: PartContract;
  solver: string;
  version: string;
  manifestDigest: string;
}

function studyDigest(ref: AssetRef, study: OccurrenceStudy): string {
  const pose = ref.occurrences.find(o => o.id === study.occurrenceId);
  const instance = study.contract.occurrences.find(o => o.instanceId === 'occ-' + study.occurrenceId);
  const definition = study.contract.definitions.find(d => d.definitionId === instance?.definitionId);
  if (!pose || !instance || !definition || definition.source.kind !== 'legacy-scene-object'
    || definition.source.shapeId !== study.occurrenceId) fail('Study requires a bound scene occurrence.');
  // An explicit replacement is independent of changes to the recipe material.
  const material = instance.materialOverride === undefined ? definition.material : instance.materialOverride;
  const inputs = [
    requiredString(study.solver, 'solver'), requiredString(study.version, 'solver version'),
    sha256(study.manifestDigest, 'solver manifest digest'), definition.definitionId,
    definition.shapeRevision, definition.source.fingerprint, definition.unit, definition.frame,
    material, instance.placement.frame, pose.id, pose.parent, pose.prototype, pose.variant,
    pose.translation_m, pose.rotation_xyzw, pose.scale,
  ];
  return sha256Hex(new TextEncoder().encode(JSON.stringify(inputs)));
}

export function createSolveBinding(
  solveId: string,
  assetId: string,
  ref: AssetRef,
  study?: OccurrenceStudy,
): PersistedSolveBinding {
  const normalizedAssetId = requiredString(assetId, 'assetId');
  if (ref.id !== normalizedAssetId) fail('assetId does not match the referenced asset ID.');
  const inputs = assetInputBindings(ref);
  return {
    solveId: requiredString(solveId, 'solveId'),
    assetId: normalizedAssetId,
    inputs,
    inputDigest: digestAssetInputs(inputs),
    sourceDigest: sourceDigest(ref, study?.occurrenceId),
    ...(study && { occurrenceId: study.occurrenceId, studyDigest: studyDigest(ref, study) }),
  };
}

/** Build a persistent project from stable project IDs and exchange records. */
export function createAssetRefsProject(
  entries: readonly AssetProjectEntry[],
  solves: readonly SolveBindingInput[] = [],
): AssetRefsProject {
  if (!Array.isArray(entries)) fail('entries must be an array.');
  const assets = entries.map(entry => {
    if (!isRecord(entry)) fail('each entry must be an object.');
    const ref = assetRefFromRecord(requiredString(entry.id, 'entry.id'), entry.record);
    if (entry.receiptId !== undefined) {
      ref.receiptId = requiredString(entry.receiptId, 'entry.receiptId');
    }
    return decodeAssetRef(ref);
  });
  const ids = new Set<string>();
  const occurrenceIds = new Set<string>();
  for (const asset of assets) {
    if (ids.has(asset.id)) fail(`duplicate asset ID "${asset.id}".`);
    ids.add(asset.id);
    for (const item of asset.occurrences) {
      if (occurrenceIds.has(item.id)) fail(`duplicate project occurrence ID "${item.id}".`);
      occurrenceIds.add(item.id);
    }
  }
  const byId = new Map(assets.map(asset => [asset.id, asset]));
  const bindings = solves.map(input => {
    if (!isRecord(input)) fail('each solve must be an object.');
    const asset = byId.get(requiredString(input.assetId, 'solve.assetId'));
    if (!asset) fail(`solve references unknown asset ID "${input.assetId}".`);
    return createSolveBinding(requiredString(input.solveId, 'solve.solveId'), asset.id, asset);
  });
  return decodeAssetRefsProject({ contractVersion: ASSET_REFS_CONTRACT_VERSION, assets, solves: bindings });
}

function inputBindingsEqual(left: readonly AssetInputBinding[], right: readonly AssetInputBinding[]): boolean {
  return left.length === right.length && left.every((input, index) =>
    input.path === right[index].path && input.sha256 === right[index].sha256);
}

/** Strict decoder for the optional project-codec section. */
export function decodeAssetRefsProject(value: unknown): AssetRefsProject {
  if (!isRecord(value)) fail('project section must be an object.');
  if (value.contractVersion !== ASSET_REFS_CONTRACT_VERSION) {
    if (typeof value.contractVersion === 'number' && value.contractVersion > ASSET_REFS_CONTRACT_VERSION) {
      throw new Error(`Asset refs schema v${value.contractVersion} unsupported; this build supports v${ASSET_REFS_CONTRACT_VERSION}.`);
    }
    fail(`contractVersion must be ${ASSET_REFS_CONTRACT_VERSION}.`);
  }
  if (!Array.isArray(value.assets) || !Array.isArray(value.solves)) {
    fail('assets and solves must be arrays.');
  }
  const assets = value.assets.map(entry => decodeAssetRef(entry));
  const assetIds = new Set<string>();
  const occurrenceIds = new Set<string>();
  const identities = new Set<string>();
  for (const [index, asset] of assets.entries()) {
    if (assetIds.has(asset.id)) fail(`duplicate asset ID "${asset.id}".`);
    assetIds.add(asset.id);
    const identity = JSON.stringify([asset.packageId, asset.path]);
    if (identities.has(identity)) fail(`conflicting package/path identity at assets[${index}].`);
    identities.add(identity);
    for (const item of asset.occurrences) {
      if (occurrenceIds.has(item.id)) fail(`duplicate project occurrence ID "${item.id}".`);
      occurrenceIds.add(item.id);
    }
  }
  const solveIds = new Set<string>();
  const solves = value.solves.map((entry, index) => {
    if (!isRecord(entry)) fail(`solves[${index}] must be an object.`);
    const solveId = requiredString(entry.solveId, `solves[${index}].solveId`);
    if (solveIds.has(solveId)) fail(`duplicate solve ID "${solveId}".`);
    solveIds.add(solveId);
    const assetId = requiredString(entry.assetId, `solves[${index}].assetId`);
    if (!assetIds.has(assetId)) fail(`solve "${solveId}" references unknown asset ID "${assetId}".`);
    if (!Array.isArray(entry.inputs)) fail(`solves[${index}].inputs must be an array.`);
    const inputs = entry.inputs.map((input, inputIndex) => {
      if (!isRecord(input)) fail(`solves[${index}].inputs[${inputIndex}] must be an object.`);
      return {
        path: assetPath(input.path, `solves[${index}].inputs[${inputIndex}].path`),
        sha256: sha256(input.sha256, `solves[${index}].inputs[${inputIndex}].sha256`),
      };
    }).sort(compareBindings);
    const inputDigest = sha256(entry.inputDigest, `solves[${index}].inputDigest`);
    if (inputDigest !== digestAssetInputs(inputs)) {
      fail(`solve "${solveId}" inputDigest does not match its inputs.`);
    }
    const binding: PersistedSolveBinding = { solveId, assetId, inputs, inputDigest };
    if (entry.sourceDigest !== undefined) binding.sourceDigest = sha256(entry.sourceDigest, 'sourceDigest');
    if (entry.occurrenceId !== undefined || entry.studyDigest !== undefined) {
      binding.occurrenceId = requiredString(entry.occurrenceId, 'occurrenceId');
      binding.studyDigest = sha256(entry.studyDigest, 'studyDigest');
      if (!assets.find(a => a.id === assetId)?.occurrences.some(o => o.id === binding.occurrenceId)) {
        fail('Unknown solve occurrence.');
      }
    }
    return binding;
  });
  return { contractVersion: ASSET_REFS_CONTRACT_VERSION, assets, solves };
}

/**
 * Add one placed occurrence to a persistent asset section without changing any
 * existing occurrence. The source identity and receipt must agree; the returned
 * value is fully decoded before it can replace the caller's current project.
 */
export function addAssetOccurrence(
  current: AssetRefsProject | null,
  recordValue: unknown,
  receiptIdValue: unknown,
  occurrenceValue: unknown,
): AssetRefsProject {
  const record = decodeAssetRecord(recordValue);
  const receiptId = validateReceiptId(receiptIdValue);
  const placed = occurrence(occurrenceValue, 'occurrence');
  const placedId = placed.id;
  if (placedId === undefined) fail('occurrence.id must be a stable project ID.');
  const placedBinding: AssetOccurrenceBinding = { ...placed, id: placedId };
  const project = current === null
    ? decodeAssetRefsProject({ contractVersion: ASSET_REFS_CONTRACT_VERSION, assets: [], solves: [] })
    : decodeAssetRefsProject(current);
  const assets = project.assets;
  const existing = assets.find(asset => asset.packageId === record.package_id && asset.path === record.path);
  if (existing) {
    if (existing.receiptId !== undefined && existing.receiptId !== receiptId) {
      fail(`asset "${existing.id}" is already bound to another receipt.`);
    }
    if (existing.sha256 !== record.sha256 || existing.provider !== record.provider
      || existing.revision !== record.revision) {
      fail(`asset "${existing.id}" source identity changed.`);
    }
    existing.receiptId = receiptId;
    existing.occurrences.push(placedBinding);
  } else {
    if (assets.some(asset => asset.id === record.package_id)) {
      fail(`asset ID "${record.package_id}" is already used by a different source.`);
    }
    const ref = assetRefFromRecord(record.package_id, record);
    ref.receiptId = receiptId;
    ref.occurrences = [placedBinding];
    assets.push(ref);
  }
  return decodeAssetRefsProject({ ...project, assets });
}

/** Remove exactly one occurrence, retaining siblings and their solve bindings. */
export function removeAssetOccurrence(
  current: AssetRefsProject | null,
  occurrenceIdValue: unknown,
): AssetRefsProject | null {
  if (current === null) return null;
  const project = decodeAssetRefsProject(current);
  const occurrenceId = requiredString(occurrenceIdValue, 'occurrenceId');
  const touched = new Set<string>();
  const assets = project.assets.map(asset => {
    const occurrences = asset.occurrences.filter(item => item.id !== occurrenceId);
    if (occurrences.length === asset.occurrences.length) return asset;
    touched.add(asset.id);
    return { ...asset, occurrences };
  });
  if (touched.size === 0) return project;
  const remaining = assets.filter(asset => asset.occurrences.length > 0 || !touched.has(asset.id));
  const assetIds = new Set(remaining.map(asset => asset.id));
  const solves = project.solves.filter(solve => assetIds.has(solve.assetId) && solve.occurrenceId !== occurrenceId);
  if (remaining.length === 0 && solves.length === 0) return null;
  return decodeAssetRefsProject({ ...project, assets: remaining, solves });
}

/** Standalone clean-profile codec helper; the shared project codec can use the
 * same decoder inside its buildPayload/decodeProject validation hooks. */
export function encodeAssetRefsProject(project: AssetRefsProject): string {
  return JSON.stringify(decodeAssetRefsProject(project));
}

function throwIfCancelled(signal: AbortSignal | undefined): void {
  if (signal?.aborted) throw new Error('Asset transfer cancelled; the previous project was not changed.');
}

function unresolvedReason(permissionValue: Permission, action: AssetAction): string {
  return `${action} permission is ${permissionValue}`;
}

function placeholdersFor(
  asset: AssetRef,
  item: TransferItem,
  reason: string,
): TransferPlaceholder[] {
  const occurrences = asset.occurrences.length > 0 ? asset.occurrences : [null];
  return occurrences.map(occurrence => occurrence === null ? {
    name: item.path,
    assetId: asset.id,
    itemPath: item.path,
    occurrenceId: null,
    prototype: null,
    parent: null,
    pose: null,
    reason,
  } : {
    name: item.path,
    assetId: asset.id,
    itemPath: item.path,
    occurrenceId: occurrence.id,
    prototype: occurrence.prototype,
    parent: occurrence.parent,
    pose: {
      translation_m: [...occurrence.translation_m],
      rotation_xyzw: [...occurrence.rotation_xyzw],
      scale: [...occurrence.scale],
    },
    reason,
  });
}

/**
 * Preview a send-project operation without putting payload bytes in the result.
 * A denied/unknown node is never sent to the resolver.  Allowed nodes are
 * included only when the resolver returns bytes matching their declared hash;
 * every other node remains a named reference and gets pose-bearing placeholders.
 */
export async function previewProjectTransfer(
  project: AssetRefsProject,
  resolver: ResolveAssetPayload,
  options: TransferPreviewOptions = {},
): Promise<TransferPreview> {
  if (typeof resolver !== 'function') fail('resolver must be a function.');
  const action = options.action ?? 'redistribute';
  if (!ASSET_ACTIONS.includes(action)) fail(`unknown action "${action}".`);
  throwIfCancelled(options.signal);
  const validated = decodeAssetRefsProject(project);
  const items: TransferItem[] = [];
  const placeholders: TransferPlaceholder[] = [];
  const diagnostics: string[] = [];

  for (const asset of validated.assets) {
    const record = assetRecordFromRef(asset);
    const identityValid = isValidRecordHashes(record);
    if (!identityValid) diagnostics.push(`${asset.id}: invalid source or dependency SHA-256; fail closed.`);
    const visit = async (
      node: AssetRecord | AssetDependency,
      inherited: Permission,
      kind: string,
    ): Promise<void> => {
      throwIfCancelled(options.signal);
      const own = ownPermission(node, action);
      const permissionValue = identityValid ? mostRestrictive(inherited, own) : 'unknown';
      const item: TransferItem = {
        assetId: asset.id,
        path: node.path,
        kind,
        sha256: node.sha256,
        permission: permissionValue,
        bundled: false,
        referenced: true,
        reason: null,
      };
      if (permissionValue !== 'allowed') {
        item.reason = unresolvedReason(permissionValue, action);
      } else {
        let resolved: AssetBytes | null | undefined;
        try {
          resolved = await resolver({
            assetId: asset.id,
            path: node.path,
            sha256: node.sha256,
            kind,
            rights: node.rights,
          }, options.signal);
          throwIfCancelled(options.signal);
        } catch (error) {
          if (options.signal?.aborted) throwIfCancelled(options.signal);
          const message = error instanceof Error ? error.message : String(error);
          item.reason = `resolver unavailable: ${message}`;
          diagnostics.push(`${asset.id}/${node.path}: ${item.reason}`);
        }
        if (item.reason === null) {
          if (resolved === null || resolved === undefined) {
            item.reason = 'bytes unavailable; reference retained';
          } else {
            const actual = sha256Hex(bytesOf(resolved));
            item.actualSha256 = actual;
            if (actual !== node.sha256) item.reason = 'SHA-256 mismatch; substituted bytes rejected';
            else {
              item.bundled = true;
              item.referenced = false;
            }
          }
        }
      }
      if (!item.bundled) {
        const reason = item.reason ?? 'unresolved bytes';
        placeholders.push(...placeholdersFor(asset, item, reason));
        diagnostics.push(`${asset.id}/${node.path}: ${reason}`);
      }
      items.push(item);
      // If bytes or identity are unresolved, descendants cannot be approved
      // independently of their parent.  Rights denials already propagate the
      // stricter permission; an allowed node with bad bytes becomes unknown.
      const childPermission = item.bundled || permissionValue !== 'allowed'
        ? permissionValue
        : 'unknown';
      for (const child of node.dependencies ?? []) {
        await visit(child, childPermission, child.kind ?? 'model');
      }
    };
    await visit(record, 'allowed', 'model');
  }

  items.sort((left, right) => left.assetId.localeCompare(right.assetId)
    || left.path.localeCompare(right.path) || left.kind.localeCompare(right.kind));
  placeholders.sort((left, right) => left.assetId.localeCompare(right.assetId)
    || left.itemPath.localeCompare(right.itemPath)
    || (left.occurrenceId ?? '').localeCompare(right.occurrenceId ?? ''));
  diagnostics.sort();
  return {
    contractVersion: ASSET_REFS_CONTRACT_VERSION,
    action,
    bundleable: items.length > 0 && items.every(item => item.bundled),
    assets: validated.assets,
    items,
    placeholders,
    diagnostics: [...new Set(diagnostics)].sort(),
  };
}

function isValidRecordHashes(record: AssetRecord): boolean {
  if (!/^[0-9a-f]{64}$/.test(record.sha256)) return false;
  const visit = (items: readonly AssetDependency[]): boolean => items.every(item =>
    /^[0-9a-f]{64}$/.test(item.sha256) && visit(item.dependencies ?? []));
  return visit(record.dependencies);
}

/** Convenience entry point for one normalized exchange record. */
export async function previewAssetTransfer(
  record: AssetRecord,
  resolver: ResolveAssetPayload,
  options: TransferPreviewOptions = {},
): Promise<TransferPreview> {
  const decoded = decodeAssetRecord(record);
  const project = createAssetRefsProject([{ id: decoded.package_id, record: decoded }]);
  return previewProjectTransfer(project, resolver, options);
}

function observedMap(
  observed: ReadonlyMap<string, AssetBytes> | readonly ObservedAssetPayload[],
): ReadonlyMap<string, AssetBytes> {
  if (observed instanceof Map) return observed;
  if (Array.isArray(observed)) return new Map(observed.map(entry => [entry.path, entry.bytes]));
  fail('observed payloads must be a Map or an array of path/bytes records.');
}

/**
 * Re-evaluate persisted solve bindings against observed bytes.  A same-name
 * substitution invalidates every solve bound to that input, while the project
 * and all occurrence placements are returned untouched.  Supplying the original
 * approved bytes again makes the same binding valid again.
 */
export function assessSolveBindings(
  project: AssetRefsProject,
  observed: ReadonlyMap<string, AssetBytes> | readonly ObservedAssetPayload[],
  studies: ReadonlyMap<string, OccurrenceStudy> = new Map(),
): SolveAssessment[] {
  const validated = decodeAssetRefsProject(project);
  const payloads = observedMap(observed);
  const assets = new Map(validated.assets.map(asset => [asset.id, asset]));
  return validated.solves.map(solve => {
    const asset = assets.get(solve.assetId);
    const reasons: string[] = [];
    const currentInputDigest = asset ? combinedAssetInputDigest(asset) : null;
    if (!asset) reasons.push('asset reference is unavailable');
    else if (!solve.sourceDigest) reasons.push('historical identity unavailable, recompute');
    else if (solve.sourceDigest !== sourceDigest(asset, solve.occurrenceId)
      || !inputBindingsEqual(solve.inputs, assetInputBindings(asset))
      || solve.inputDigest !== currentInputDigest) {
      reasons.push('approved asset/dependency binding changed');
    }
    const study = studies.get(solve.solveId);
    if (study || solve.occurrenceId) {
      if (!asset || !study || !solve.studyDigest || study.occurrenceId !== solve.occurrenceId) {
        reasons.push('occurrence study evidence unavailable, recompute');
      } else {
        try {
          if (solve.studyDigest !== studyDigest(asset, study)) reasons.push('occurrence study inputs changed');
        } catch {
          reasons.push('invalid occurrence study evidence');
        }
      }
    }
    for (const input of solve.inputs) {
      const bytes = payloads.get(input.path);
      if (bytes === undefined) {
        reasons.push(`${input.path}: bytes unavailable`);
        continue;
      }
      const actual = sha256Hex(bytesOf(bytes));
      if (actual !== input.sha256) reasons.push(`${input.path}: SHA-256 mismatch`);
    }
    return {
      solveId: solve.solveId,
      assetId: solve.assetId,
      valid: reasons.length === 0,
      reasons: [...new Set(reasons)].sort(),
      inputDigest: solve.inputDigest,
      currentInputDigest,
    };
  });
}
