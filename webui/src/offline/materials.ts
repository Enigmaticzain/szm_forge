// Transplanted from new ui/src/offline/materials.ts.
// Change: bundled knowledge base is now webui/src/data/materials.json
// (copied from repo data/knowledge/materials.json) instead of the `@kb` vite alias,
// and MaterialDto is declared locally instead of imported from services/forgeApi.

import materialsData from '../data/materials.json';

export interface MaterialDto {
  id: string;
  name: string;
  category?: string;
  tags?: string[];
  notes?: string;
  youngsModulus_GPa: number;
  poissonsRatio?: number;
  yieldStrength_MPa: number;
  ultimateStrength_MPa?: number;
  density_kg_m3: number;
  thermalExpansion_1_K?: number;
  thermalConductivity_W_mK?: number;
}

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
  density_kg_m3: number;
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
    density_kg_m3: e.density_kg_m3,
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
