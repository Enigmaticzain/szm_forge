import materialsData from '@kb/materials.json';
import { getPartMaterial, inspectPartMass, type DensityResolution, type PartMaterialSelection } from '../../offline/materials';

/** The scene's authored coordinates are explicit; the CAD service only accepts millimetres. */
export type PartLengthUnit = 'mm' | 'm';
export interface PartVector { x: number; y: number; z: number }

/** Structural so this adapter also works with older SceneObject versions and occurrence records. */
export interface PartEvidenceShape {
  id: string;
  name?: string;
  type: string;
  lengthUnit?: string;
  unit?: string;
  position?: PartVector;
  size: PartVector;
  materialId?: string;
  materialSelection?: PartMaterialSelection | null;
  revision?: number | string;
  occurrenceRevision?: number | string;
  shapeRevision?: number | string;
  materialRevision?: number | string;
  bendAngle?: number;
  bendAxis?: 'x' | 'y' | 'z';
  customGeometry?: unknown;
}

export interface PartMaterial {
  id: string;
  name: string;
  density?: number | null;
  densityKgM3?: number | null;
  governed?: boolean;
  source?: string;
  catalogue?: string;
  /** Bundled records remain review-required unless provenance is supplied. */
  provenance?: 'authored' | 'unverified';
  revision?: number | string;
}

export interface MaterialOption extends PartMaterial {
  density: number | null;
  source: string;
  catalogue: string;
}

interface CatalogueEntry {
  id: string;
  name: string;
  density_kg_m3?: number;
  source?: string;
  provenance?: 'authored' | 'unverified';
}

const bundledMaterials = (materialsData as { entries?: CatalogueEntry[] }).entries ?? [];

/** Project materials take precedence when an ID is also present in the bundled catalogue. */
export function buildMaterialOptions(projectMaterials: readonly PartMaterial[] = []): MaterialOption[] {
  const options = new Map<string, MaterialOption>();
  for (const material of projectMaterials) {
    if (!material.id || options.has(material.id)) continue;
    options.set(material.id, {
      ...material,
      density: material.density ?? material.densityKgM3 ?? null,
      source: material.source?.trim() || 'Project material catalogue (source not recorded)',
      catalogue: material.catalogue || 'project',
      provenance: material.provenance === 'authored' && Boolean(material.source?.trim()) ? 'authored' : 'unverified',
    });
  }
  for (const material of bundledMaterials) {
    if (!material.id || options.has(material.id)) continue;
    options.set(material.id, {
      id: material.id,
      name: material.name,
      density: material.density_kg_m3 ?? null,
      source: material.source || 'Bundled material catalogue (data/knowledge/materials.json)',
      catalogue: 'bundled',
      governed: true,
      provenance: 'unverified',
    });
  }
  return [...options.values()];
}

export type CadMassSpec =
  | { kind: 'box'; length: number; width: number; height: number }
  | { kind: 'cylinder'; radius: number; height: number };

export interface MassPropertiesRequest {
  spec: CadMassSpec;
  density_kg_m3?: number;
}

export type PartEvidenceIssue = 'unknown-units' | 'invalid-geometry' | 'unsupported';
export type PartEvidenceStatus = 'idle' | 'loading' | 'ready' | 'missing-material' | PartEvidenceIssue | 'offline' | 'rejected' | 'invalid-response';

export interface DensityEvidence {
  materialId: string | null;
  materialName: string | null;
  source: string | null;
  resolution?: DensityResolution;
  status: 'known' | 'missing' | 'not-found' | 'invalid';
  value: number | null;
  /** Authored only for an explicit source; legacy values remain unverified. */
  provenance?: 'authored' | 'unverified';
  unit: 'kg/m³';
}

export interface PartEvidenceInput {
  occurrenceId: string;
  revision: number | string;
  revisionSource: 'occurrence' | 'input-fingerprint';
  fingerprint: string;
  lengthUnit: PartLengthUnit | null;
  dimensionsMm: PartVector | null;
  spec: CadMassSpec | null;
  density: DensityEvidence;
  /** Whether this exact input may send the density to the CAD mass route. */
  cadDensityAuthorized: boolean;
  issue: { code: PartEvidenceIssue; message: string } | null;
}

export interface PartEvidenceValue { value: number; unit: 'mm³' | 'g' }
export interface PartEvidenceConfidence {
  level: 'high' | 'medium' | 'none';
  label: string;
  basis: string | null;
}

export interface PartEvidenceRaw {
  volumeMm3: number;
  massKg: number | null;
  units: Record<string, unknown> | null;
  densityKgM3: number | null;
  geometryRepresentation: string | null;
  measurementMethod: string | null;
  absoluteTolerance: Record<string, unknown> | null;
}

export interface PartEvidence {
  occurrenceId: string;
  revision: number | string;
  revisionSource: 'occurrence' | 'input-fingerprint';
  fingerprint: string;
  status: PartEvidenceStatus;
  message: string;
  method: string | null;
  geometryRepresentation: string | null;
  confidence: PartEvidenceConfidence;
  density: DensityEvidence;
  densitySource: string | null;
  densityKgM3: number | null;
  units: { length: 'mm'; volume: 'mm³'; mass: 'g'; density: 'kg/m³' };
  dimensionsMm: PartVector | null;
  volume: PartEvidenceValue | null;
  mass: PartEvidenceValue | null;
  volumeMm3: number | null;
  massG: number | null;
  value: number | null;
  raw: PartEvidenceRaw | null;
  /** Live CAD is a geometry measurement, not independent density validation. */
  measurementOrigin: 'live-cad' | null;
  httpStatus: number | null;
}

export const PART_EVIDENCE_ENDPOINT = '/api/cad/mass-properties';
export const PART_EVIDENCE_UNITS = { length: 'mm', volume: 'mm³', mass: 'g', density: 'kg/m³' } as const;

const isRecord = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value);
const finite = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value);
const positive = (value: unknown): value is number => finite(value) && value > 0;
const nullablePositive = (value: unknown): number | null | undefined =>
  value === null ? null : positive(value) ? value : undefined;
const text = (value: unknown): string | null => typeof value === 'string' && value.trim() ? value.trim() : null;
const revisionValue = (value: unknown): value is number | string => (Number.isSafeInteger(value) && (value as number) > 0) || (typeof value === 'string' && Boolean(value.trim()));

function hash(text: string): string {
  let a = 0xdeadbeef ^ text.length;
  let b = 0x41c6ce57 ^ text.length;
  for (let i = 0; i < text.length; i++) {
    const code = text.charCodeAt(i);
    a = Math.imul(a ^ code, 2654435761);
    b = Math.imul(b ^ code, 1597334677);
  }
  a = Math.imul(a ^ (a >>> 16), 2246822507) ^ Math.imul(b ^ (b >>> 13), 3266489909);
  b = Math.imul(b ^ (b >>> 16), 2246822507) ^ Math.imul(a ^ (a >>> 13), 3266489909);
  return (b >>> 0).toString(16).padStart(8, '0') + (a >>> 0).toString(16).padStart(8, '0');
}

function arrayHash(value: unknown): string | null {
  if (!value || typeof value !== 'object' || !('length' in value) || typeof value.length !== 'number') return null;
  const array = value as ArrayLike<unknown>;
  let result = 2166136261;
  for (let i = 0; i < array.length; i++) {
    const item = String(array[i]);
    for (let j = 0; j < item.length; j++) result = Math.imul(result ^ item.charCodeAt(j), 16777619);
    result = Math.imul(result ^ 44, 16777619);
  }
  return `${array.length}:${(result >>> 0).toString(16)}`;
}

function geometrySignature(geometry: unknown): unknown {
  if (!geometry) return null;
  if (!isRecord(geometry)) return { type: typeof geometry };
  const position = typeof geometry.getAttribute === 'function' ? geometry.getAttribute('position') : null;
  const index = typeof geometry.getIndex === 'function' ? geometry.getIndex() : geometry.index;
  return {
    uuid: text(geometry.uuid),
    type: text(geometry.type),
    position: isRecord(position) ? { count: position.count, itemSize: position.itemSize, hash: arrayHash(position.array) } : null,
    index: isRecord(index) ? { count: index.count, hash: arrayHash(index.array) } : null,
  };
}

function authoredUnit(part: PartEvidenceShape): PartLengthUnit | null {
  const tags = [part.lengthUnit, part.unit].filter(value => value !== undefined && value !== null);
  if (!tags.length) return null;
  if (tags.some(value => value !== 'mm' && value !== 'm')) return null;
  if (new Set(tags).size !== 1) return null;
  return tags[0] as PartLengthUnit;
}

/** The viewport's legacy display assumption is only for display/editing, never for mass. */
export function inspectorUnit(part: PartEvidenceShape): { unit: PartLengthUnit; known: boolean } {
  const unit = authoredUnit(part);
  return unit ? { unit, known: true } : { unit: 'm', known: false };
}

export function toMillimetres(value: number, unit: PartLengthUnit): number {
  return unit === 'm' ? value * 1000 : value;
}

export function fromMillimetres(value: number, unit: PartLengthUnit): number {
  return unit === 'm' ? value / 1000 : value;
}

function vectorToMm(vector: PartVector | undefined, unit: PartLengthUnit): PartVector | null {
  if (!vector || !finite(vector.x) || !finite(vector.y) || !finite(vector.z)) return null;
  return { x: toMillimetres(vector.x, unit), y: toMillimetres(vector.y, unit), z: toMillimetres(vector.z, unit) };
}

function densityFor(part: PartEvidenceShape, materials: readonly PartMaterial[]): DensityEvidence {
  const materialId = text(part.materialId);
  if (!materialId) return { materialId: null, materialName: null, source: null, status: 'missing', value: null, unit: 'kg/m³' };
  const material = materials.find(entry => entry.id === materialId);
  if (!material) return { materialId, materialName: null, source: null, status: 'not-found', value: null, unit: 'kg/m³' };
  if (material.governed) {
    // A bundled ID is only a legacy reference. The governed property path
    // requires explicit temperature/source-revision evidence before it can
    // authorize a density; the visible catalogue estimate does not qualify.
    const selection = { materialId, temperatureC: null };
    const { density } = inspectPartMass(null, selection);
    return { materialId, materialName: material.name, source: density.property?.source ?? material.source ?? null,
      status: 'invalid', value: null, unit: 'kg/m³', resolution: density, provenance: 'unverified' };
  }
  const value = material.density ?? material.densityKgM3 ?? null;
  const source = material.source?.trim() || null;
  const provenance = material.provenance === 'authored' && source ? 'authored' : 'unverified';
  // Custom engineering values remain their own values. A positive legacy
  // value can be shown as a labelled local estimate, but only explicit authored
  // provenance is eligible for a CAD density request (see the input flag).
  const valid = positive(value);
  return {
    materialId, materialName: material.name, source,
    status: valid ? 'known' : 'invalid', value: valid ? value : null,
    provenance, unit: 'kg/m³',
  };
}

function issueFor(part: PartEvidenceShape, unit: PartLengthUnit | null, dimensions: PartVector | null): { code: PartEvidenceIssue; message: string } | null {
  if (!unit) return { code: 'unknown-units', message: 'Length unit unknown or not recorded; choose an authored unit before measuring.' };
  if (!dimensions || !positive(dimensions.x) || !positive(dimensions.y) || !positive(dimensions.z)) {
    return { code: 'invalid-geometry', message: 'Invalid geometry: a sheet or zero-thickness part has no solid volume.' };
  }
  if (part.customGeometry) return { code: 'unsupported', message: 'Unsupported geometry: a custom mesh, sheet or modified solid cannot be measured by this route; no mass is guessed.' };
  if (part.bendAngle && part.bendAngle !== 0) return { code: 'unsupported', message: 'Unsupported geometry: a bent solid has no matching CAD spec; bake or use a supported primitive before measuring.' };
  if (part.type !== 'box' && part.type !== 'plate' && part.type !== 'cylinder') {
    return { code: 'unsupported', message: `Unsupported geometry (${part.type}): no solid CAD spec is available; no mass is guessed.` };
  }
  if (part.type === 'cylinder' && Math.abs(dimensions.x - dimensions.z) > Math.max(1e-9, Math.max(dimensions.x, dimensions.z) * 1e-9)) {
    return { code: 'unsupported', message: 'Unsupported geometry: the CAD cylinder requires equal X and Z diameters; no mass is guessed.' };
  }
  return null;
}

export function buildPartEvidenceInput(part: PartEvidenceShape | null | undefined, materials: readonly PartMaterial[] = []): PartEvidenceInput | null {
  if (!part?.id) return null;
  const unit = authoredUnit(part);
  const dimensions = unit ? vectorToMm(part.size, unit) : null;
  const selection = part.materialSelection;
  const resolved = selection !== undefined ? inspectPartMass(null, selection) : null;
  const selectedMaterial = resolved?.materialId
    ? materials.find(entry => entry.id === resolved.materialId) : undefined;
  const density: DensityEvidence = resolved ? {
    materialId: resolved.materialId,
    // Project rows own their names even when they reuse a bundled ID. The
    // register is only a fallback for a selection made without a project row.
    materialName: resolved.materialId
      ? selectedMaterial?.name ?? getPartMaterial(resolved.materialId)?.name ?? resolved.materialId
      : null,
    source: resolved.density.property?.source ?? null,
    status: resolved.density.status === 'available' ? 'known' : resolved.materialId ? 'invalid' : 'missing',
    value: resolved.density.kgM3, unit: 'kg/m³', resolution: resolved.density,
    // A source-revisioned occurrence override is authored evidence, not an
    // unverified bundled catalogue lookup. Keep that distinction for inspectors
    // and assistant answers instead of silently downgrading its provenance.
    provenance: resolved.density.property?.evidence === 'supplier-measurement'
      || resolved.density.property?.evidence === 'synthetic-estimate' ? 'authored' : 'unverified',
  } : densityFor(part, materials);
  const cadDensityAuthorized = resolved
    ? resolved.density.status === 'available'
    : density.status === 'known' && density.provenance === 'authored' && density.value !== null;
  const issue = issueFor(part, unit, dimensions);
  const explicitRevision = [part.revision, part.occurrenceRevision].find(revisionValue);
  const material = materials.find(entry => entry.id === density.materialId);
  const fingerprint = hash(JSON.stringify({
    id: part.id, type: part.type, unit, authoredUnit: part.lengthUnit ?? part.unit ?? null,
    size: part.size, position: part.position ?? null, bendAngle: part.bendAngle ?? 0, bendAxis: part.bendAxis ?? null,
    materialSelection: selection, densityResolution: density.resolution, densityEvidence: density.resolution?.property?.evidence ?? null,
    geometry: geometrySignature(part.customGeometry), revision: explicitRevision ?? null,
    shapeRevision: part.shapeRevision ?? null, materialRevision: part.materialRevision ?? material?.revision ?? null,
    materialId: density.materialId, materialName: density.materialName, density: density.value,
    densitySource: density.source, densityProvenance: density.provenance ?? null,
    cadDensityAuthorized,
  }));
  let spec: CadMassSpec | null = null;
  if (!issue && dimensions) {
    if (part.type === 'cylinder') spec = { kind: 'cylinder', radius: dimensions.x / 2, height: dimensions.y };
    else spec = { kind: 'box', length: dimensions.x, width: dimensions.y, height: dimensions.z };
  }
  return {
    occurrenceId: part.id, revision: explicitRevision ?? fingerprint,
    revisionSource: explicitRevision === undefined ? 'input-fingerprint' : 'occurrence',
    fingerprint, lengthUnit: unit, dimensionsMm: dimensions, spec, density, cadDensityAuthorized, issue,
  };
}

/** The request is intentionally read-only: no occurrence ID or derived cache is sent to the model. */
export function buildPartEvidenceRequest(input: PartEvidenceInput): MassPropertiesRequest | null {
  if (input.issue || !input.spec) return null;
  return input.cadDensityAuthorized && input.density.status === 'known' && input.density.value !== null
    ? { spec: { ...input.spec }, density_kg_m3: input.density.value }
    : { spec: { ...input.spec } };
}

function noConfidence(): PartEvidenceConfidence {
  return { level: 'none', label: 'Unavailable', basis: null };
}

function densityMessage(density: DensityEvidence): string {
  if (density.status === 'known') return 'Calculating mass from closed-solid volume.';
  if (density.resolution?.status === 'unknown-validity') return 'Density has no documented validity or source revision.';
  if (density.resolution?.status === 'outside-validity') return 'Temperature is outside the density validity range.';
  if (density.resolution?.status === 'temperature-required') return 'Enter a temperature to use the selected density.';
  if (density.status === 'not-found') return 'Material ID is not in the catalogue; select a material to calculate mass.';
  if (density.status === 'invalid' && density.provenance === 'unverified' && density.source) {
    return 'Density provenance requires review; no CAD density was sent.';
  }
  if (density.status === 'invalid') return 'The selected material has no finite positive density; select another material.';
  return 'No material selected; select a material to calculate mass.';
}

export function initialPartEvidence(input: PartEvidenceInput): PartEvidence {
  return {
    occurrenceId: input.occurrenceId, revision: input.revision, revisionSource: input.revisionSource,
    fingerprint: input.fingerprint, status: input.issue?.code ?? 'loading',
    message: input.issue?.message ?? densityMessage(input.density), method: null, geometryRepresentation: null,
    confidence: noConfidence(), density: input.density, densitySource: input.density.source, densityKgM3: input.density.value,
    units: { ...PART_EVIDENCE_UNITS }, dimensionsMm: input.dimensionsMm,
    volume: null, mass: null, volumeMm3: null, massG: null, value: null, raw: null,
    measurementOrigin: null, httpStatus: null,
  };
}

function invalid(input: PartEvidenceInput, message: string, httpStatus: number | null = null): PartEvidence {
  return { ...initialPartEvidence(input), status: 'invalid-response', message, httpStatus };
}

function normalUnit(value: unknown): string | null {
  if (!text(value)) return null;
  return (value as string).trim().toLowerCase().replace(/\s+/g, '').replace(/³/g, '^3').replace(/\*\*3/g, '^3').replace(/\^?3$/, '^3');
}

function compatibleUnit(value: unknown, accepted: readonly string[]): boolean {
  if (value === undefined || value === null) return true; // Older service versions still identify units in field names.
  const normalized = normalUnit(value);
  return normalized !== null && accepted.includes(normalized);
}

function methodFor(raw: Record<string, unknown>): string | null {
  const method = text(raw.measurement_method) ?? text(raw.method);
  return method === 'OpenCascade_GProp' || method === 'mesh_integration' ? method : null;
}

function confidenceFor(method: string, density: DensityEvidence): PartEvidenceConfidence {
  const geometry = method === 'OpenCascade_GProp' ? 'exact B-Rep geometry' : 'triangulated solid geometry';
  const evidence = density.resolution?.property?.evidence;
  if (evidence === 'supplier-measurement') {
    return {
      level: method === 'OpenCascade_GProp' ? 'high' : 'medium',
      label: `Geometry measured — ${geometry}; supplier-documented density`,
      basis: 'CAD measured the solid geometry. Density comes from the recorded supplier evidence and still requires engineering review.',
    };
  }
  if (evidence === 'synthetic-estimate') {
    return {
      level: 'medium',
      label: `Geometry measured — ${geometry}; synthetic density estimate`,
      basis: 'CAD measured the solid geometry. The density is an explicitly labelled synthetic estimate, not a measurement.',
    };
  }
  if (density.provenance !== 'authored') {
    return {
      level: 'medium',
      label: `Geometry measured — ${geometry}; density unverified`,
      basis: 'The solid geometry is measured, but the density provenance is missing or requires review.',
    };
  }
  return {
    level: method === 'OpenCascade_GProp' ? 'high' : 'medium',
    label: `Geometry measured — ${geometry}; authored density`,
    basis: 'CAD measured the solid geometry. The density is user-authored project data, not independently validated.',
  };
}

/** Parse only service-owned solid measures; a bounding box never supplies volume or mass. */
export function parsePartEvidenceResponse(input: PartEvidenceInput, payload: unknown, httpStatus: number | null = null): PartEvidence {
  if (input.issue) return initialPartEvidence(input);
  if (!isRecord(payload)) return invalid(input, 'CAD service returned invalid measurement data (expected a solid result).', httpStatus);
  // The issued service does not echo IDs; when a proxy or future service does,
  // refuse a reply for another occurrence/input instead of displaying its mass.
  const echoedId = payload.occurrence_id ?? payload.occurrenceId ?? payload.instance_id ?? payload.instanceId;
  const echoedFingerprint = payload.input_fingerprint ?? payload.inputFingerprint ?? payload.fingerprint;
  const echoedRevision = payload.revision ?? payload.occurrence_revision ?? payload.occurrenceRevision;
  if ((echoedId !== undefined && echoedId !== null && echoedId !== input.occurrenceId)
    || (echoedFingerprint !== undefined && echoedFingerprint !== null && echoedFingerprint !== input.fingerprint)
    || (echoedRevision !== undefined && echoedRevision !== null && echoedRevision !== input.revision)) {
    return invalid(input, 'CAD service reply belongs to a different occurrence, revision or input; no mass is displayed.', httpStatus);
  }
  const method = methodFor(payload);
  if (!method) return invalid(input, 'CAD service did not identify a supported solid measurement method.', httpStatus);
  const representation = text(payload.geometry_representation) ?? text(payload.representation);
  if (representation && !['exact_brep', 'triangulated_solid'].includes(representation)) {
    return invalid(input, 'CAD service did not return a solid representation; no mass is guessed.', httpStatus);
  }
  if (payload.solid_mass_suitable === false || payload.watertight === false || payload.brep_valid === false) {
    return invalid(input, 'CAD service says this geometry is unsuitable for solid mass.', httpStatus);
  }
  if (representation === 'exact_brep' && method !== 'OpenCascade_GProp') return invalid(input, 'CAD service reported inconsistent solid method and representation.', httpStatus);
  if (representation === 'triangulated_solid' && method !== 'mesh_integration') return invalid(input, 'CAD service reported inconsistent solid method and representation.', httpStatus);
  const units = isRecord(payload.units) ? payload.units : null;
  if (payload.units !== undefined && payload.units !== null && !units) return invalid(input, 'CAD service returned unknown units; no mass is guessed.', httpStatus);
  if (units && (!compatibleUnit(units.length, ['mm', 'millimetre', 'millimetres', 'millimeter', 'millimeters'])
    || !compatibleUnit(units.volume, ['mm^3', 'mm3', 'cubicmillimetre', 'cubicmillimetres', 'cubicmillimeter', 'cubicmillimeters'])
    || !compatibleUnit(units.mass, ['kg', 'kilogram', 'kilograms'])
    || !compatibleUnit(units.density, ['kg/m^3', 'kg/m3']))) {
    return invalid(input, 'CAD service reported unknown or inconsistent units; no mass is guessed.', httpStatus);
  }
  if (!positive(payload.volume_mm3)) return invalid(input, 'CAD service did not return a positive solid volume.', httpStatus);
  const volume = payload.volume_mm3;
  // Missing density/mass is acceptable only as an explicit unknown for an
  // unresolved request. A known request must receive both values back.
  const density = payload.density_kg_m3 === undefined ? null : nullablePositive(payload.density_kg_m3);
  const serviceMass = payload.mass_kg === undefined ? null : nullablePositive(payload.mass_kg);
  if (density === undefined || serviceMass === undefined) {
    return invalid(input, 'CAD service returned malformed density or mass data; no mass is guessed.', httpStatus);
  }
  const expectsDensity = input.cadDensityAuthorized && input.density.status === 'known' && input.density.value !== null;
  if (!expectsDensity) {
    // Never accept an unsolicited numeric multiplier from the service.
    if (density !== null || serviceMass !== null) {
      return invalid(input, 'CAD service returned density or mass although none was requested; no mass is displayed.', httpStatus);
    }
  } else {
    if (density === null || serviceMass === null) {
      return invalid(input, 'CAD service did not return the requested density and mass; no mass is guessed.', httpStatus);
    }
    if (Math.abs(density - input.density.value!) > Math.max(1e-9, input.density.value! * 1e-12)) {
      return invalid(input, 'CAD service density differs from the selected material density; no mass is guessed.', httpStatus);
    }
  }
  const raw: PartEvidenceRaw = {
    volumeMm3: volume, massKg: null, units, densityKgM3: density,
    geometryRepresentation: representation, measurementMethod: method,
    absoluteTolerance: isRecord(payload.absolute_tolerance) ? payload.absolute_tolerance : null,
  };
  const base = {
    ...initialPartEvidence(input), method, geometryRepresentation: representation ?? (method === 'OpenCascade_GProp' ? 'exact_brep' : 'triangulated_solid'),
    confidence: confidenceFor(method, input.density), volume: { value: volume, unit: 'mm³' as const }, volumeMm3: volume, raw,
    measurementOrigin: 'live-cad' as const, httpStatus,
  };
  if (!expectsDensity) {
    return {
      ...base,
      status: 'missing-material',
      message: input.density.status === 'known'
        ? 'Density provenance requires review; no CAD density was sent.'
        : densityMessage(input.density),
    };
  }
  if (serviceMass === null) {
    return { ...base, status: 'invalid-response', message: 'CAD service did not return a positive mass for the selected density.' };
  }
  const expectedMass = volume * input.density.value! * 1e-9;
  // The issued route rounds volume and mass separately; allow only their published
  // precision, not a different density or an unrelated/guessed mass.
  const rounding = method === 'mesh_integration'
    ? 0.5e-6 + 0.5e-4 * input.density.value! * 1e-9
    : 0.5e-9 + 0.5e-6 * input.density.value! * 1e-9;
  if (Math.abs(serviceMass - expectedMass) > rounding + Number.EPSILON * expectedMass * 8) {
    return { ...base, status: 'invalid-response', message: 'CAD service mass is inconsistent with its solid volume and selected density.' };
  }
  raw.massKg = serviceMass;
  const mass = serviceMass * 1000;
  const evidence = input.density.resolution?.property?.evidence;
  const message = evidence === 'supplier-measurement'
    ? 'Measured solid geometry using supplier-documented density; review the evidence before engineering use.'
    : evidence === 'synthetic-estimate'
      ? 'Measured solid geometry using a synthetic density estimate; review the assumption before engineering use.'
      : input.density.provenance === 'authored'
        ? 'Measured solid geometry using user-authored density; review the material assumption before engineering use.'
        : 'Measured solid geometry with missing or unverified density provenance; review required before engineering use.';
  return {
    ...base, status: 'ready', message,
    mass: { value: mass, unit: 'g' }, massG: mass, value: mass,
  };
}

function errorText(payload: unknown): string | null {
  if (typeof payload === 'string') return payload.slice(0, 300);
  if (Array.isArray(payload)) return payload.map(errorText).filter(Boolean).join('; ').slice(0, 300) || null;
  if (!isRecord(payload)) return null;
  return errorText(payload.detail) ?? errorText(payload.message) ?? errorText(payload.reason) ?? errorText(payload.error) ?? errorText(payload.msg);
}

export interface PartEvidenceOptions {
  fetcher?: typeof fetch;
  endpoint?: string;
  timeoutMs?: number;
}

export interface PartEvidenceResolver {
  resolve: (occurrenceId: string, part: PartEvidenceShape | null | undefined, materials?: readonly PartMaterial[], signal?: AbortSignal) => Promise<PartEvidence | null>;
  invalidate: (occurrenceId?: string) => void;
}

/** Reusable read-only resolver. The latest occurrence/input wins, even when fetch ignores abort. */
export function createPartEvidenceResolver(options: PartEvidenceOptions = {}): PartEvidenceResolver {
  const fetcher = options.fetcher ?? ((...args: Parameters<typeof fetch>) => globalThis.fetch(...args));
  const endpoint = options.endpoint ?? PART_EVIDENCE_ENDPOINT;
  const timeoutMs = options.timeoutMs ?? 5000;
  let sequence = 0;
  let latest: { token: number; occurrenceId: string; fingerprint: string; controller: AbortController } | null = null;

  const invalidate = (occurrenceId?: string) => {
    if (latest && (!occurrenceId || latest.occurrenceId === occurrenceId)) {
      latest.controller.abort();
      latest = null;
      sequence++;
    }
  };

  const resolve = async (occurrenceId: string, part: PartEvidenceShape | null | undefined, materials: readonly PartMaterial[] = [], externalSignal?: AbortSignal): Promise<PartEvidence | null> => {
    if (!part || part.id !== occurrenceId) { invalidate(); return null; }
    const input = buildPartEvidenceInput(part, materials);
    if (!input) { invalidate(); return null; }
    const token = ++sequence;
    latest?.controller.abort();
    const controller = new AbortController();
    latest = { token, occurrenceId, fingerprint: input.fingerprint, controller };
    const current = () => latest?.token === token && latest.occurrenceId === occurrenceId && latest.fingerprint === input.fingerprint;
    const request = buildPartEvidenceRequest(input);
    if (!request) return initialPartEvidence(input);
    if (externalSignal?.aborted) return null;
    const onAbort = () => controller.abort();
    externalSignal?.addEventListener('abort', onAbort, { once: true });
    let timedOut = false;
    const timer = setTimeout(() => { timedOut = true; controller.abort(); }, timeoutMs);
    try {
      const response = await fetcher(endpoint, {
        method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify(request), signal: controller.signal,
      });
      if (!current()) return null;
      if (!response.ok) {
        const payload = await response.json().catch(() => null);
        if (!current()) return null;
        const detail = errorText(payload);
        const offline = response.status === 404 || response.status >= 500;
        return {
          ...initialPartEvidence(input), status: offline ? 'offline' : 'rejected', httpStatus: response.status,
          message: `${offline ? 'CAD service unavailable' : 'CAD service rejected the geometry'} (HTTP ${response.status})${detail ? `: ${detail}` : '.'}`,
        };
      }
      const payload = await response.json().catch(() => null);
      if (!current()) return null;
      return parsePartEvidenceResponse(input, payload, response.status);
    } catch (error) {
      if (!current() || (externalSignal?.aborted && !timedOut)) return null;
      if (controller.signal.aborted && !timedOut) return null;
      return {
        ...initialPartEvidence(input), status: 'offline',
        message: timedOut ? 'CAD service unavailable: request timed out.' : `CAD service unavailable: ${error instanceof Error ? error.message : 'network request failed'}.`,
      };
    } finally {
      clearTimeout(timer);
      externalSignal?.removeEventListener('abort', onAbort);
    }
  };
  return { resolve, invalidate };
}

export async function resolvePartEvidence(occurrenceId: string, part: PartEvidenceShape | null | undefined, materials: readonly PartMaterial[] = [], options: PartEvidenceOptions = {}): Promise<PartEvidence | null> {
  return createPartEvidenceResolver(options).resolve(occurrenceId, part, materials);
}

export function formatPartEvidenceNumber(value: number): string {
  if (!finite(value)) return '—';
  return Number(value.toPrecision(12)).toString();
}
