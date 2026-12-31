/**
 * 10.004 · Local, cited part measurements for the assistant.
 *
 * One authority for supported shapes: the accepted 3.003 `partEvidence`
 * adapter resolves the occurrence, the authored length unit, the solid spec,
 * the density evidence, the revision and the input fingerprint. This module
 * never multiplies raw scene coordinates — the volume is derived from that
 * normalised spec (already in millimetres) exactly once.
 *
 * `answerPartMass` is asynchronous because a live 3.003 measurement (the CAD
 * service resolver) may corroborate the analytic solid. Every answer carries
 * the identity it was produced from; a superseded request returns `cancelled`
 * instead of a value, so a late reply can never replace the current one.
 */
import {
  buildPartEvidenceInput,
  type PartEvidence,
  type PartEvidenceInput,
  type PartLengthUnit,
  type PartMaterial,
  type PartVector,
} from '../components/BodyDesign/partEvidence';
import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';
import type { PartMaterialSelection } from '../offline/materials';

/** A scene occurrence plus the authored-unit and revision tags the project may carry. */
export interface PartAnswerPart extends SceneObject {
  /** Effective occurrence evidence supplied by ProjectContext/AIChatBot. */
  materialSelection?: PartMaterialSelection | null;
  unit?: string;
  revision?: number | string;
  occurrenceRevision?: number | string;
  shapeRevision?: number | string;
  materialRevision?: number | string;
}

/** A density stated by the user for one answer. It is never written to the project. */
export interface PartDensityAssumption {
  densityKgM3: number;
  /** How the value was obtained, quoted verbatim in the answer. */
  source: string;
}

export type PartDensitySourceKind = 'stored-material' | 'explicit-assumption' | 'unverified-catalogue';

export interface PartAnswerDensity {
  value: number;
  unit: 'kg/m³';
  source: string;
  sourceKind: PartDensitySourceKind;
  /** Density provenance is independent of whether CAD measured the geometry. */
  provenance: 'authored' | 'unverified';
  /** True only for a stated density, never for a catalogue material. */
  assumed: boolean;
}

export type PartAnswerMethodId = 'analytic-solid' | 'measured-brep' | 'measured-mesh';

export interface PartAnswerMethod {
  id: PartAnswerMethodId;
  label: string;
}

export interface PartAnswerGeometry {
  kind: 'box' | 'cylinder';
  /** Normalised millimetres, derived once from the authored unit. */
  dimensionsMm: PartVector;
  volumeMm3: number;
}

export interface PartAnswerIdentity {
  occurrenceId: string;
  partName: string;
  revision: number | string;
  revisionSource: 'occurrence' | 'input-fingerprint';
  units: {
    authored: PartLengthUnit;
    dimensions: 'mm';
    volume: 'mm³';
    mass: 'g';
    density: 'kg/m³';
  };
  /** Project-input revision: changes when size, unit, shape or stored material changes. */
  partFingerprint: string;
  /** Revision of this answer, including any stated density. */
  inputFingerprint: string;
  evidenceRevision: string;
}

export interface PartAnswerResolved extends PartAnswerIdentity {
  status: 'resolved';
  geometry: PartAnswerGeometry;
  method: PartAnswerMethod;
  density: PartAnswerDensity;
  volumeMm3: number;
  massG: number;
  mass: { value: number; unit: 'g' };
  /** Evidence caveats, for example an unavailable live measurement. */
  notes: string[];
}

export interface PartAnswerNeedsDensity extends PartAnswerIdentity {
  status: 'needs-density';
  geometry: PartAnswerGeometry;
  method: PartAnswerMethod;
  density: null;
  message: string;
}

export type PartAnswerIssue =
  | 'no-part'
  | 'unknown-units'
  | 'invalid-geometry'
  | 'unsupported'
  | 'measurement-mismatch'
  | 'cancelled';

export interface PartAnswerUnavailable {
  status: 'unavailable';
  issue: PartAnswerIssue;
  method: PartAnswerMethod;
  message: string;
  occurrenceId?: string;
  partName?: string;
  partFingerprint?: string;
  evidenceRevision?: string;
}

export type PartAnswerResult = PartAnswerResolved | PartAnswerNeedsDensity | PartAnswerUnavailable;

/** Mirrors the accepted 3.003 resolver call; optional so the answer works offline. */
export type PartMeasurement = (
  occurrenceId: string,
  part: PartAnswerPart,
  materials: readonly PartMaterial[],
  signal?: AbortSignal,
) => Promise<PartEvidence | null>;

export interface PartAnswerOptions {
  /** Project material catalogue (`useProject().customMaterials`). */
  materials?: readonly PartMaterial[];
  /** Explicit density for this answer only. */
  density?: PartDensityAssumption;
  signal?: AbortSignal;
  /**
   * Optional live measurement, normally `createPartEvidenceResolver().resolve`.
   * When it returns ready evidence for the same occurrence and input, the
   * measured value is cited and cross-checked against the analytic solid.
   */
  measure?: PartMeasurement;
}

const DIMENSION_UNITS = 'mm';
const VOLUME_UNITS = 'mm³';
const MASS_UNITS = 'g';
const DENSITY_UNITS = 'kg/m³';

const finitePositive = (value: unknown): value is number =>
  typeof value === 'number' && Number.isFinite(value) && value > 0;

/** Stable, non-cryptographic revision tag (FNV-1a), matching the Set 4 contract. */
export function partAnswerFingerprint(value: string): string {
  let hash = 0x811c9dc5;
  for (let i = 0; i < value.length; i += 1) {
    hash ^= value.charCodeAt(i);
    hash = Math.imul(hash, 0x01000193);
  }
  return (hash >>> 0).toString(16).padStart(8, '0');
}

/** Number formatting used by the chat text and the evidence card. */
export function formatPartNumber(value: number): string {
  if (!Number.isFinite(value)) return '—';
  return Number(value.toFixed(3)).toString();
}

const analyticVolumeMm3 = (input: PartEvidenceInput): number | null => {
  if (!input.spec) return null;
  if (input.spec.kind === 'box') return input.spec.length * input.spec.width * input.spec.height;
  return Math.PI * input.spec.radius * input.spec.radius * input.spec.height;
};

/** Exact grams for a volume in mm³ and a density in kg/m³. */
export function massGramsFrom(volumeMm3: number, densityKgM3: number): number {
  return volumeMm3 * densityKgM3 * 1e-6;
}

const methodFor = (
  status: 'resolved' | 'needs-density',
  kind: PartAnswerGeometry['kind'] | null,
  assumed: boolean,
  sourceKind: PartDensitySourceKind = 'stored-material',
): PartAnswerMethod => {
  const shape = kind === 'cylinder' ? 'cylinder' : kind === 'box' ? 'box' : 'solid';
  if (status === 'needs-density') {
    return { id: 'analytic-solid', label: `Local analytic ${shape} volume · density unresolved` };
  }
  return {
    id: 'analytic-solid',
    label: `Local analytic ${shape} volume × ${assumed ? 'stated' : sourceKind === 'unverified-catalogue' ? 'unverified catalogue' : 'stored'} density`,
  };
};

function identityFor(input: PartEvidenceInput, partName: string, inputFingerprint: string): PartAnswerIdentity {
  return {
    occurrenceId: input.occurrenceId,
    partName,
    revision: input.revision,
    revisionSource: input.revisionSource,
    units: {
      authored: input.lengthUnit ?? 'mm',
      dimensions: DIMENSION_UNITS,
      volume: VOLUME_UNITS,
      mass: MASS_UNITS,
      density: DENSITY_UNITS,
    },
    partFingerprint: input.fingerprint,
    inputFingerprint,
    evidenceRevision: `part-${inputFingerprint}`,
  };
}

function geometryFor(input: PartEvidenceInput, volumeMm3: number): PartAnswerGeometry {
  return {
    kind: input.spec?.kind === 'cylinder' ? 'cylinder' : 'box',
    dimensionsMm: input.dimensionsMm ?? { x: 0, y: 0, z: 0 },
    volumeMm3,
  };
}

function unavailable(
  issue: PartAnswerIssue,
  message: string,
  input?: PartEvidenceInput,
  partName?: string,
): PartAnswerUnavailable {
  return {
    status: 'unavailable',
    issue,
    method: { id: 'analytic-solid', label: 'Local analytic solid volume' },
    message,
    ...(input
      ? {
          occurrenceId: input.occurrenceId,
          partName,
          partFingerprint: input.fingerprint,
          evidenceRevision: `part-${input.fingerprint}`,
        }
      : {}),
  };
}

/**
 * Answer a part-mass question from the live project.
 *
 * - Units: the authored unit is required. Untagged or conflicting units are
 *   refused; raw coordinates are never treated as millimetres.
 * - Geometry: only supported solids (unmodified box, plate, cylinder) are
 *   answered. Custom meshes, bends and sheets stay unavailable — no bounding box.
 * - Density: a stored catalogue material is cited as such; a stated density is
 *   cited as an explicit, unsaved assumption.
 * - Cancellation: an aborted signal, a superseded measurement (`null`) or a
 *   changed identity produces no value.
 */
export async function answerPartMass(
  part: PartAnswerPart | null | undefined,
  options: PartAnswerOptions = {},
): Promise<PartAnswerResult> {
  if (!part?.id) {
    return unavailable(
      'no-part',
      'No part is available. Add or import a part, then choose it in the part picker.',
    );
  }
  const materials = options.materials ?? [];
  const input = buildPartEvidenceInput(part, materials);
  if (!input) {
    return unavailable('no-part', 'No part is available. Add or import a part, then choose it in the part picker.');
  }
  if (options.signal?.aborted) {
    return {
      status: 'unavailable',
      issue: 'cancelled',
      method: { id: 'analytic-solid', label: 'Local analytic solid volume' },
      message: `The request for “${part.name}” was cancelled before an answer was produced.`,
      occurrenceId: input.occurrenceId,
      partName: part.name,
    };
  }
  if (input.issue) {
    return unavailable(input.issue.code, input.issue.message, input, part.name);
  }

  const volumeMm3 = analyticVolumeMm3(input);
  if (!finitePositive(volumeMm3)) {
    return unavailable('invalid-geometry', 'Invalid geometry: this occurrence has no positive solid volume.', input, part.name);
  }
  const geometry = geometryFor(input, volumeMm3);
  const assumption = options.density && finitePositive(options.density.densityKgM3) ? options.density : undefined;
  const storedDensity = input.density.status === 'known' ? input.density.value : null;

  if (!assumption && storedDensity === null) {
    const fingerprint = partAnswerFingerprint(JSON.stringify({ part: input.fingerprint, density: null }));
    return {
      status: 'needs-density',
      ...identityFor(input, part.name, fingerprint),
      geometry,
      method: methodFor('needs-density', geometry.kind, false),
      density: null,
      message: `“${part.name}” has no stored density. Reply with a positive density in kg/m³ (for example, 7800 kg/m³). This value is used for this answer only and will not change the project.`,
    };
  }

  const density: PartAnswerDensity = assumption
    ? {
        value: assumption.densityKgM3,
        unit: DENSITY_UNITS,
        source: assumption.source || `User-provided follow-up: ${formatPartNumber(assumption.densityKgM3)} kg/m³ (not saved)`,
        sourceKind: 'explicit-assumption',
        provenance: 'authored',
        assumed: true,
      }
    : {
        value: storedDensity as number,
        unit: DENSITY_UNITS,
        source: input.density.source || 'Project material catalogue (source not recorded)',
        sourceKind: input.density.provenance === 'authored' ? 'stored-material' : 'unverified-catalogue',
        provenance: input.density.provenance ?? 'unverified',
        assumed: false,
      };

  const inputFingerprint = partAnswerFingerprint(JSON.stringify({
    part: input.fingerprint,
    density: density.value,
    sourceKind: density.sourceKind,
    source: density.source,
  }));
  const identity = identityFor(input, part.name, inputFingerprint);
  const localMassG = massGramsFrom(volumeMm3, density.value);
  const notes: string[] = [];
  if (density.sourceKind === 'unverified-catalogue') {
    notes.push('Density comes from an unverified material catalogue; the mass is an illustrative estimate requiring review.');
  }

  if (options.measure && !density.assumed && input.cadDensityAuthorized) {
    let evidence: PartEvidence | null = null;
    let failed = false;
    try {
      evidence = await options.measure(input.occurrenceId, part, materials, options.signal);
    } catch (error) {
      failed = true;
      notes.push(
        `Live measurement failed (${error instanceof Error ? error.message : 'unknown error'}); the local analytic solid was used.`,
      );
    }
    if (options.signal?.aborted) {
      return {
        status: 'unavailable',
        issue: 'cancelled',
        method: { id: 'analytic-solid', label: 'Local analytic solid volume' },
        message: `The request for “${part.name}” was superseded before an answer was produced.`,
        occurrenceId: input.occurrenceId,
        partName: part.name,
        evidenceRevision: identity.evidenceRevision,
      };
    }
    if (evidence === null && !failed) {
      // The 3.003 resolver returns null when a newer occurrence/input wins.
      return {
        status: 'unavailable',
        issue: 'cancelled',
        method: { id: 'analytic-solid', label: 'Local analytic solid volume' },
        message: `The request for “${part.name}” was superseded before an answer was produced.`,
        occurrenceId: input.occurrenceId,
        partName: part.name,
        evidenceRevision: identity.evidenceRevision,
      };
    }
    if (!failed && evidence) {
      const sameIdentity = evidence.occurrenceId === input.occurrenceId
        && evidence.fingerprint === input.fingerprint
        && String(evidence.revision) === String(input.revision);
      if (sameIdentity && evidence.status === 'ready' && finitePositive(evidence.volumeMm3) && finitePositive(evidence.massG)) {
        if (!volumesAgree(evidence.volumeMm3, volumeMm3)) {
          return unavailable(
            'measurement-mismatch',
            `The live CAD service measured ${formatPartNumber(evidence.volumeMm3)} mm³ for “${part.name}”, which disagrees with the authored solid (${formatPartNumber(volumeMm3)} mm³). No mass is displayed.`,
            input,
            part.name,
          );
        }
        const method: PartAnswerMethod = evidence.method === 'OpenCascade_GProp'
          ? { id: 'measured-brep', label: 'OpenCascade GProp B-Rep measurement' }
          : { id: 'measured-mesh', label: 'Mesh integration measurement' };
        return {
          status: 'resolved',
          ...identity,
          geometry: { ...geometry, volumeMm3: evidence.volumeMm3 },
          method,
          density,
          volumeMm3: evidence.volumeMm3,
          massG: evidence.massG,
          mass: { value: evidence.massG, unit: MASS_UNITS },
          notes,
        };
      }
      if (!sameIdentity) return unavailable('cancelled', 'The selected occurrence or revision changed.', input, part.name);
      if (evidence.status !== 'offline') {
        return unavailable('measurement-mismatch', 'The CAD service did not confirm the current measurement. Check the part and try again.', input, part.name);
      }
      notes.push('Live measurement unavailable (offline). The cited value is the local analytic solid.');
    }
  } else if (options.measure && (density.assumed || !input.cadDensityAuthorized)) {
    notes.push(density.assumed
      ? 'A stated density was used locally; no live measurement was requested.'
      : 'Density provenance requires review; no CAD density was requested. The cited value is the local analytic solid.');
  }

  return {
    status: 'resolved',
    ...identity,
    geometry,
    method: methodFor('resolved', geometry.kind, density.assumed, density.sourceKind),
    density,
    volumeMm3,
    massG: localMassG,
    mass: { value: localMassG, unit: MASS_UNITS },
    notes,
  };
}

function volumesAgree(measuredMm3: number, analyticMm3: number): boolean {
  return Math.abs(measuredMm3 - analyticMm3) <= Math.max(1e-6, analyticMm3 * 1e-6);
}

/** Accept only an explicit positive density with explicit kg/m³ units. */
export function parseDensityFollowUp(text: string): number | null {
  const match = text.trim().match(/^([+]?(?:\d+(?:\.\d*)?|\.\d+))\s*(?:kg\s*\/\s*m(?:\^?3|³))$/i);
  if (!match) return null;
  const value = Number(match[1]);
  return finitePositive(value) && value <= 1_000_000 ? value : null;
}

/** True only for part-mass questions, never for weight-saving optimization prompts. */
export function isPartMassQuestion(query: string): boolean {
  const text = query.trim();
  if (/^(?:mass|weight|weigh)\??$/i.test(text)) return true;
  if (/\b(?:what(?:'s|\s+is|\s+does)|how\s+much)\b.{0,100}\b(?:mass|weigh|weight)\b/i.test(text)) return true;
  if (/\b(?:mass|weight)\s+(?:of|for)\s+.{1,80}/i.test(text)) return true;
  if (/\b(?:weighs|weigh)\s+(?:this|that|it|the\s+(?:part|piece|component|solid)|[\w-]+)\s*\??$/i.test(text)) return true;
  return false;
}

/** The quoted density for an answer, used by the chat text and the evidence card. */
export function describePartAnswer(result: PartAnswerResult): string {
  if (result.status === 'unavailable') return result.message;
  if (result.status === 'needs-density') return result.message;
  const liveCad = result.method.id === 'measured-brep' || result.method.id === 'measured-mesh';
  const qualification = result.density.sourceKind === 'explicit-assumption'
    ? ' (explicit user assumption; not stored in the project)'
    : result.density.sourceKind === 'unverified-catalogue'
      ? ' (unverified catalogue density; review required)'
      : liveCad
        ? ' (live CAD geometry + user-authored density; review required)'
        : ' (user-authored project density; review required)';
  return `“${result.partName}” has an estimated mass of ${formatPartNumber(result.massG)} g${qualification}. Volume: ${formatPartNumber(result.volumeMm3)} mm³. Density: ${formatPartNumber(result.density.value)} kg/m³.`;
}
