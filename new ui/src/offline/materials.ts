import materialsData from '@kb/materials.json';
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

export function getYieldMPa(materialId: string): number | null {
  return getMaterialById(materialId)?.yieldStrength_MPa ?? null;
}

export function getYoungsGPa(materialId: string): number | null {
  return getMaterialById(materialId)?.youngsModulus_GPa ?? null;
}

export function getMaterialLabel(materialId: string): string {
  return getMaterialById(materialId)?.name ?? materialId;
}
