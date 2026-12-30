import materialsData from '@kb/materials.json';
import partMaterialsData from "../../../webui/src/data/materials.json";
import type { MaterialDto } from '../services/forgeApi';

interface MaterialEntry {
  id: string;
  name: string;
  category?: string;
  tags?: string[];
  notes?: string;
  youngsModulus_GPa: number;
  poissonsRatio?: number;
  yieldStrength_MPa: number;
  ultimateStrength_MPa?: number;
  density_kg_m3?: number | null;
  source?: string;
  thermalExpansion_1_K?: number;
  thermalConductivity_W_mK?: number;
}

function toDto(e: MaterialEntry): MaterialDto {
  return {
    id: e.id,
    name: e.name,
    category: e.category,
    tags: e.tags,
    notes: e.notes,
    youngsModulus_GPa: e.youngsModulus_GPa,
    poissonsRatio: e.poissonsRatio,
    yieldStrength_MPa: e.yieldStrength_MPa,
    ultimateStrength_MPa: e.ultimateStrength_MPa,
    density_kg_m3: e.density_kg_m3 ?? null,
    provenance: { source: e.source ?? null, registerRevision: "01ec4673050d1b47bb5f8c9ba3a04b2523cbda41", sourceRevision: null, temperatureRangeC: null, rights: "Unknown; review required" },
    thermalExpansion_1_K: e.thermalExpansion_1_K,
    thermalConductivity_W_mK: e.thermalConductivity_W_mK,
  };
}

const BUNDLED = ((materialsData as { entries: MaterialEntry[] }).entries ?? []).map(toDto);

export function getAllMaterials(): MaterialDto[] {
  return BUNDLED;
}

export function getMaterialById(id: string): MaterialDto | undefined {
  return BUNDLED.find(m => m.id === id);
}

export interface CustomMaterial {
  id: string;
  name: string;
  density: number; // kg/m³
  yieldStrength: number; // MPa
  restitution: number; // 0 to 1
  color: string; // hex color
  category: string;
}

export const DEFAULT_MATERIALS: CustomMaterial[] = [
  { id: 'm1', name: 'AISI 1020 Steel', density: 7870, yieldStrength: 295, restitution: 0.1, color: '#4444ff', category: 'steel' },
  { id: 'm2', name: 'Al 7075-T6', density: 2810, yieldStrength: 503, restitution: 0.3, color: '#aaaaaa', category: 'alu' },
  { id: 'm3', name: 'Al 6061-T6', density: 2700, yieldStrength: 276, restitution: 0.3, color: '#bbbbbb', category: 'alu' },
  { id: 'm4', name: 'Carbon Fiber (UD)', density: 1600, yieldStrength: 1500, restitution: 0.4, color: '#222222', category: 'composite' },
  { id: 'm5', name: 'Titanium Ti-6Al-4V', density: 4430, yieldStrength: 880, restitution: 0.2, color: '#8888aa', category: 'steel' },
  { id: 'm6', name: 'ABS Plastic', density: 1040, yieldStrength: 40, restitution: 0.6, color: '#dddddd', category: 'plastic' }
];

/** Use the same evidence for the inspector and the definition revision.
 * Names and colours are presentation. A project row supersedes bundled data. */
export function catalogueMaterial(id: string, materials: readonly CustomMaterial[]) {
  const local = (materials.length ? materials : DEFAULT_MATERIALS).find(row => row.id === id);
  if (local) {
    if (!Number.isFinite(local.density) || local.density <= 0) return undefined;
    return { name: local.name, density: local.density,
      key: JSON.stringify(['project', local.yieldStrength, local.restitution]) };
  }
  const row = getMaterialById(id);
  if (!row) return undefined;
  const density = row.density_kg_m3;
  return { name: row.name,
    density: density != null && Number.isFinite(density) && density > 0 ? density : undefined,
    key: JSON.stringify(['bundled', row.provenance, row.yieldStrength_MPa, row.youngsModulus_GPa,
      row.poissonsRatio, row.ultimateStrength_MPa, row.thermalExpansion_1_K, row.thermalConductivity_W_mK]) };
}

export function getYieldMPa(materialId: string): number {
  return getMaterialById(materialId)?.yieldStrength_MPa ?? 250;
}

export function getYoungsGPa(materialId: string): number {
  return getMaterialById(materialId)?.youngsModulus_GPa ?? 200;
}

export function getMaterialLabel(materialId: string): string {
  return getMaterialById(materialId)?.name ?? materialId;
}

// Revisioned part-property path. Keep it independent of the legacy DTO and
// its solver fallbacks above: a missing property must remain missing here.
export type TemperatureRangeC = readonly [number, number];
export type PropertyEvidence = 'supplier-measurement' | 'synthetic-estimate' | 'unverified-reference';
export interface PropertyProvenance {
  source: string;
  sourceRevision: string | null;
  registerRevision: string | null;
  temperatureRangeC: TemperatureRangeC | null;
  evidence: PropertyEvidence;
}
export interface MaterialProperty<Unit extends string = string> extends PropertyProvenance {
  value: number;
  unit: Unit;
}

const register = partMaterialsData.propertyRegister;
const densityFactors = register.densityUnits.toKgM3;
export type DensityUnit = keyof typeof densityFactors;
export type DensityProperty = MaterialProperty<DensityUnit>;
export type SupplierMass = MaterialProperty<'kg'> & { evidence: 'supplier-measurement'; sourceRevision: string };
type PropertyKey = keyof typeof register.properties;

function catalogProperty(entry: MaterialEntry, key: PropertyKey): MaterialProperty | null {
  const value = entry[key];
  if (typeof value !== 'number' || !Number.isFinite(value) || !entry.source?.trim()) return null;
  return {
    value, unit: register.properties[key], source: entry.source,
    sourceRevision: register.sourceRevision, registerRevision: register.registerRevision,
    temperatureRangeC: register.temperatureRangeC, evidence: 'unverified-reference',
  };
}

const partRegister = new Map<string, MaterialEntry>(partMaterialsData.entries.map(entry => [entry.id, entry]));

export function getPartMaterial(id: string) {
  const entry = partRegister.get(id);
  if (!entry) return undefined;
  const density = catalogProperty(entry, 'density_kg_m3');
  return {
    id, name: entry.name, rights: register.rights,
    density: density && positive(density.value) ? { ...density, unit: 'kg/m³' as const } : null,
    youngsModulus: catalogProperty(entry, 'youngsModulus_GPa'),
    poissonsRatio: catalogProperty(entry, 'poissonsRatio'),
    yieldStrength: catalogProperty(entry, 'yieldStrength_MPa'),
    ultimateStrength: catalogProperty(entry, 'ultimateStrength_MPa'),
    thermalExpansion: catalogProperty(entry, 'thermalExpansion_1_K'),
    thermalConductivity: catalogProperty(entry, 'thermalConductivity_W_mK'),
  };
}

function positive(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value) && value > 0;
}

function nonBlank(value: unknown): value is string {
  return typeof value === 'string' && value.trim().length > 0;
}

export function isDensityUnit(unit: unknown): unit is DensityUnit {
  return typeof unit === 'string' && Object.prototype.hasOwnProperty.call(densityFactors, unit);
}

function validRange(range: unknown): range is TemperatureRangeC {
  return Array.isArray(range) && range.length === 2 && range.every(Number.isFinite)
    && range[0] >= -273.15 && range[0] <= range[1];
}

export type DensityResolution = {
  property: DensityProperty | null;
} & (
  { status: 'available'; kgM3: number }
  | { status: 'missing-density' | 'invalid-density' | 'unknown-validity' | 'temperature-required' | 'outside-validity'; kgM3: null }
);

/** Convert only the two declared units using Pint-generated factors. No fit or extrapolation. */
export function resolveDensity(property: DensityProperty | null, temperatureC: number | null): DensityResolution {
  if (!property) return { property, status: 'missing-density', kgM3: null };
  const { value, unit, temperatureRangeC: range, evidence } = property;
  if (!positive(value) || !isDensityUnit(unit) || !nonBlank(property.source)
    || (evidence !== 'supplier-measurement' && evidence !== 'synthetic-estimate' && evidence !== 'unverified-reference')) {
    return { property, status: 'invalid-density', kgM3: null };
  }
  const kgM3 = value * densityFactors[unit];
  if (!positive(kgM3)) return { property, status: 'invalid-density', kgM3: null };
  if (evidence === 'unverified-reference' || !validRange(range) || !nonBlank(property.sourceRevision)) {
    return { property, status: 'unknown-validity', kgM3: null };
  }
  if (!Number.isFinite(temperatureC) || temperatureC === null) {
    return { property, status: 'temperature-required', kgM3: null };
  }
  if (temperatureC < range[0] || temperatureC > range[1]) {
    return { property, status: 'outside-validity', kgM3: null };
  }
  return { property, status: 'available', kgM3 };
}

export interface PartMaterialSelection {
  materialId: string;
  temperatureC: number | null;
  /** Omit to inherit the selected register property. Null explicitly removes density. */
  densityOverride?: DensityProperty | null;
  supplierMass?: SupplierMass;
}

export interface SolidVolume {
  /** Only set closed from a validated geometry result, never from render bounds. */
  closed: boolean;
  volumeMm3: number;
}

/** Resolve a definition selection or an explicit occurrence replacement, never merge the two sources. */
export function inspectPartMass(
  solid: SolidVolume | null,
  definition: PartMaterialSelection | null,
  occurrenceOverride?: PartMaterialSelection | null,
) {
  const selected = occurrenceOverride === undefined ? definition : occurrenceOverride;
  const property = selected && nonBlank(selected.materialId)
    ? selected.densityOverride !== undefined
      ? selected.densityOverride : getPartMaterial(selected.materialId)?.density ?? null
    : null;
  const density = resolveDensity(property, selected?.temperatureC ?? null);
  const volumeMm3 = positive(solid?.volumeMm3) ? solid.volumeMm3 : null;
  const product = solid?.closed === true && volumeMm3 !== null && density.status === 'available'
    ? volumeMm3 * 1e-9 * density.kgM3 : null;
  const calculatedMassKg = positive(product) ? product : null;
  const supplier = selected?.supplierMass;
  const measured = supplier?.evidence === 'supplier-measurement' && supplier.unit === 'kg'
    && positive(supplier.value) && nonBlank(supplier.source) && nonBlank(supplier.sourceRevision) ? supplier : null;
  const mass = measured ? { kind: 'measured' as const, kg: measured.value, property: measured }
    : calculatedMassKg !== null ? { kind: 'calculated' as const, kg: calculatedMassKg }
      : { kind: 'unavailable' as const, kg: null };
  return { volumeMm3, materialId: selected?.materialId ?? null, density, calculatedMassKg, mass };
}
/** Validate project-file inputs before updating a definition or occurrence. */
export function isPartMaterialSelection(value: unknown): value is PartMaterialSelection {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const input = value as Record<string, unknown>;
  if (!nonBlank(input.materialId) || (input.temperatureC !== null
    && (typeof input.temperatureC !== 'number' || !Number.isFinite(input.temperatureC) || input.temperatureC < -273.15))) return false;
  const property = (candidate: unknown): candidate is Record<string, unknown> => !!candidate
    && typeof candidate === 'object' && !Array.isArray(candidate);
  const validProvenance = (candidate: Record<string, unknown>) => nonBlank(candidate.source) && nonBlank(candidate.sourceRevision)
    && (candidate.registerRevision === null || nonBlank(candidate.registerRevision));
  const density = input.densityOverride;
  if (density !== undefined && density !== null && (!property(density) || !validProvenance(density)
    || !positive(density.value) || !isDensityUnit(density.unit) || !positive(density.value * densityFactors[density.unit])
    || (density.evidence !== 'supplier-measurement' && density.evidence !== 'synthetic-estimate')
    || !validRange(density.temperatureRangeC))) return false;
  const mass = input.supplierMass;
  return mass === undefined || (property(mass) && validProvenance(mass) && mass.evidence === 'supplier-measurement'
    && mass.unit === 'kg' && positive(mass.value) && (mass.temperatureRangeC === null || validRange(mass.temperatureRangeC)));
}
