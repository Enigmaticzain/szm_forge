import { statusForUtilization, type FurniturePart, type FurnitureType, type LimitSweepRow, type ProjectState, type AIInsightDto } from '../workshop/furnitureEngine';
import type { StructuralMember } from '../workshop/structuralAssembly';
import { presetChair, presetLadder, presetTable } from '../workshop/structuralAssembly';
import { solveStructural } from './structuralSolver';
import { getMaterialLabel } from './materials';

function assertLoad(loadKg: number): void {
  if (!Number.isFinite(loadKg) || loadKg < 0) {
    throw new Error('Load must be a finite, non-negative number of kilograms.');
  }
}

function solvedParts(members: StructuralMember[], materialId: string, loadKg: number): FurniturePart[] {
  assertLoad(loadKg);
  const solved = solveStructural(members, materialId, loadKg);
  if (!solved.ok) throw new Error(solved.error ?? 'Structural analysis is unavailable.');
  return solved.parts;
}

export function createFurnitureOffline(
  type: FurnitureType,
  materialId: string,
  loadKg: number,
): { project: ProjectState; members: StructuralMember[]; parts: FurniturePart[] } {
  if (type === 'motor') {
    throw new Error('Motor projects require authored motor components; the structural furniture builder does not apply.');
  }
  const members =
    type === 'table' ? presetTable(materialId)
    : type === 'chair' ? presetChair(materialId)
    : presetLadder(materialId);

  const parts = solvedParts(members, materialId, loadKg);
  const project: ProjectState = {
    projectName: `${type.charAt(0).toUpperCase()}${type.slice(1)} Study`,
    hasFurniture: true,
    furnitureType: type,
    materialId,
    material: getMaterialLabel(materialId),
    loadKg,
    aiImproved: false,
  };
  return { project, members, parts };
}

export function setLoadOffline(
  members: StructuralMember[],
  materialId: string,
  loadKg: number,
): FurniturePart[] {
  return solvedParts(members, materialId, loadKg);
}

/**
 * Calculate utilization at an explicit, finite set of sample loads. This is a
 * sampled approximation, not a certified structural limit or safety case.
 */
export function runLimitSweepOffline(
  members: StructuralMember[],
  materialId: string,
  loadsKg: readonly number[],
): LimitSweepRow[] {
  if (loadsKg.length === 0 || loadsKg.some(load => !Number.isFinite(load) || load <= 0)) {
    throw new Error('Limit sweep requires explicit positive finite sample loads.');
  }
  return loadsKg.map(loadKg => {
    const parts = solvedParts(members, materialId, loadKg);
    const worst = parts.reduce((max, part) => Math.max(max, part.stressRatio ?? 0), 0);
    const critical = parts.find(part => part.stressRatio === worst);
    const status = statusForUtilization(worst);
    return {
      loadKg,
      worstUtilization: worst,
      criticalPart: critical?.name ?? 'No critical part returned',
      status,
      parts,
    };
  });
}

/**
 * The old offline implementation was a heuristic material changer, not AI.
 * Fail closed rather than presenting invented confidence or applying changes.
 */
export function runAIImproveOffline(
  _members: StructuralMember[],
  materialId: string,
  _loadKg: number,
): { ok: false; parts: FurniturePart[]; insights: AIInsightDto[]; materialId: string; error: string } {
  return {
    ok: false,
    parts: [],
    insights: [],
    materialId,
    error: 'AI improvement requires a configured remote reasoning service. No offline heuristic, material change, or confidence score was applied.',
  };
}
