import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';
import type { CustomMaterial } from '../store/ProjectContext';

export interface PartDensityOverride {
  densityKgM3: number;
  source: string;
}

export type PartAnswerResult =
  | {
      status: 'resolved';
      partId: string;
      partName: string;
      volumeMm3: number;
      massGrams: number;
      densityKgM3: number;
      densitySource: string;
      method: string;
      inputFingerprint: string;
      projectFingerprint: string;
      evidenceRevision: string;
    }
  | {
      status: 'needs-density';
      partId: string;
      partName: string;
      method: string;
      projectFingerprint: string;
      message: string;
    }
  | {
      status: 'unavailable';
      partId?: string;
      partName?: string;
      method: string;
      projectFingerprint?: string;
      message: string;
    };

const fingerprint = (value: string): string => {
  // Stable, non-cryptographic input revision for identifying stale UI evidence.
  let hash = 0x811c9dc5;
  for (let i = 0; i < value.length; i += 1) {
    hash ^= value.charCodeAt(i);
    hash = Math.imul(hash, 0x01000193);
  }
  return (hash >>> 0).toString(16).padStart(8, '0');
};

const validPositive = (value: number): boolean => Number.isFinite(value) && value > 0;

/** Fingerprint only the authoritative project inputs. It is also the displayed evidence revision. */
export function partProjectFingerprint(part: SceneObject, materials: CustomMaterial[]): string {
  const assigned = part.materialId ? materials.find(material => material.id === part.materialId) : undefined;
  return fingerprint(JSON.stringify({
    id: part.id,
    type: part.type,
    size: [part.size?.x, part.size?.y, part.size?.z],
    bendAngle: part.bendAngle ?? 0,
    customGeometry: Boolean(part.customGeometry),
    materialId: part.materialId ?? null,
    densityKgM3: assigned?.density ?? null,
    materialName: assigned?.name ?? null,
  }));
}

/**
 * Read-only mass adapter for known, unbent box primitives. Dimensions in the live
 * mesh editor are millimetres; density is kg/m³. It refuses unknown geometry
 * rather than using its bounding box as a solid volume.
 */
export function answerPartMass(
  part: SceneObject | undefined,
  materials: CustomMaterial[],
  densityOverride?: PartDensityOverride,
): PartAnswerResult {
  if (!part) {
    return {
      status: 'unavailable',
      method: 'Local analytic primitive resolver',
      message: 'No part is available. Add or import a part, then select it in the part picker.',
    };
  }

  const projectFingerprint = partProjectFingerprint(part, materials);
  const base = {
    partId: part.id,
    partName: part.name,
    projectFingerprint,
    method: 'Analytic box volume × explicit density',
  };
  if ((part.type !== 'box' && part.type !== 'plate') || part.customGeometry || (part.bendAngle ?? 0) !== 0) {
    return {
      status: 'unavailable',
      ...base,
      message: `Mass is unavailable for “${part.name}”: this local calculation supports only unmodified box and plate primitives. No bounding-box mass was inferred.`,
    };
  }

  const { x, y, z } = part.size;
  if (![x, y, z].every(validPositive)) {
    return {
      status: 'unavailable',
      ...base,
      message: `Mass is unavailable for “${part.name}”: dimensions must be finite positive millimetres.`,
    };
  }

  const material = part.materialId ? materials.find(item => item.id === part.materialId) : undefined;
  const densityKgM3 = densityOverride?.densityKgM3 ?? material?.density;
  if (densityKgM3 === undefined || !validPositive(densityKgM3)) {
    return {
      status: 'needs-density',
      ...base,
      message: `“${part.name}” has no known density. Reply with a positive density in kg/m³ (for example, 7800 kg/m³). This value is used for this answer only and will not change the project.`,
    };
  }

  const densitySource = densityOverride?.source ?? `Project material catalogue: ${material!.name} (${material!.id})`;
  const volumeMm3 = x * y * z;
  const massGrams = densityKgM3 * volumeMm3 / 1_000_000;
  const inputFingerprint = fingerprint(JSON.stringify({ projectFingerprint, densityKgM3, densitySource }));
  return {
    status: 'resolved',
    ...base,
    volumeMm3,
    massGrams,
    densityKgM3,
    densitySource,
    inputFingerprint,
    evidenceRevision: `part-${projectFingerprint}`,
  };
}

/** Accept only an explicit positive density and an explicit kg/m³ unit. */
export function parseDensityFollowUp(text: string): number | null {
  const match = text.trim().match(/^([+]?(?:\d+(?:\.\d*)?|\.\d+))\s*(?:kg\s*\/\s*m(?:\^?3|³))$/i);
  if (!match) return null;
  const value = Number(match[1]);
  return validPositive(value) && value <= 1_000_000 ? value : null;
}

export function formatPartNumber(value: number): string {
  return Number(value.toFixed(3)).toString();
}

export function isPartMassQuestion(query: string): boolean {
  const text = query.trim();
  if (/^(?:mass|weight|weigh)\??$/i.test(text)) return true;
  return /\b(?:what(?:'s|\s+is|\s+does)|how\s+much)\b.{0,100}\b(?:mass|weigh|weight)\b/i.test(text)
    || /\b(?:mass|weight)\s+(?:of|for)\s+.{1,80}/i.test(text)
    || /\b(?:weighs|weigh)\s+(?:this|that|it|the\s+(?:part|piece|component)|[\w-]+)\s*\??$/i.test(text);
}
