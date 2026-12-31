import type { FurnitureType } from '../workshop/furnitureEngine';
import type { StructuralMember } from '../workshop/structuralAssembly';
import {
  createFurnitureOffline,
  setLoadOffline,
  runLimitSweepOffline,
  runAIImproveOffline,
} from '../offline/furnitureWorkshop';
import { presetChair, presetLadder, presetTable } from '../workshop/structuralAssembly';

export async function createFurniture(type: FurnitureType, materialId: string, loadKg: number) {
  const { project, members, parts } = createFurnitureOffline(type, materialId, loadKg);
  return { ok: true, project, members, parts };
}

export async function setLoad(loadKg: number, members: StructuralMember[], materialId: string) {
  const parts = setLoadOffline(members, materialId, loadKg);
  return { ok: true, parts, loadKg };
}

export async function runLimitSweep(
  members: StructuralMember[],
  materialId: string,
  loadsKg: readonly number[],
) {
  const results = runLimitSweepOffline(members, materialId, loadsKg);
  const firstFailure = results.find(r => r.status === 'ABOVE_YIELD')?.loadKg;
  // A sampled passing load is not a certified maximum safe load.
  return { ok: true, results, sampledMaximumLoadKg: results.at(-1)?.loadKg, firstFailureLoadKg: firstFailure, maxSafeLoadKg: undefined };
}

export async function runAIImprove(members: StructuralMember[], materialId: string, loadKg: number) {
  return runAIImproveOffline(members, materialId, loadKg);
}

export function getPresetMembers(preset: 'table' | 'chair' | 'ladder', materialId: string) {
  if (preset === 'chair') return presetChair(materialId);
  if (preset === 'ladder') return presetLadder(materialId);
  return presetTable(materialId);
}
