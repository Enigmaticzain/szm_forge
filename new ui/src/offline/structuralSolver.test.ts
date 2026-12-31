import { describe, expect, it } from 'vitest';
import { presetTable } from '../workshop/structuralAssembly';
import {
  createFurnitureOffline,
  runAIImproveOffline,
  runLimitSweepOffline,
  setLoadOffline,
} from './furnitureWorkshop';
import { solveStructural } from './structuralSolver';
import { getYieldMPa, getYoungsGPa } from './materials';

describe('offline structural qualification', () => {
  it('returns approximate calculations without a safety label', () => {
    const members = presetTable('MAT-STEEL-STRUCT');
    const result = solveStructural(members, 'MAT-STEEL-STRUCT', 100);
    expect(result.ok).toBe(true);
    expect(result.parts.length).toBeGreaterThan(0);
    expect(result.parts.every(part => part.status !== 'SAFE' && part.status !== 'FAIL')).toBe(true);
    expect(result.parts.map(part => part.memberId)).toEqual(members.map(member => member.id));
    expect(result.solver).toMatch(/approximate|not certified/i);
  });

  it('fails closed for unknown materials and invalid loads', () => {
    const members = presetTable('MAT-STEEL-STRUCT');
    const unknown = solveStructural(members, 'NOT-A-REGISTERED-MATERIAL', 100);
    expect(unknown.ok).toBe(false);
    expect(unknown.parts).toEqual([]);
    expect(unknown.error).toMatch(/material/i);

    for (const load of [-1, 0, Number.NaN, Number.POSITIVE_INFINITY]) {
      const invalid = solveStructural(members, 'MAT-STEEL-STRUCT', load);
      expect(invalid.ok).toBe(false);
      expect(invalid.parts).toEqual([]);
    }
    expect(() => runLimitSweepOffline(members, 'MAT-STEEL-STRUCT', [0])).toThrow(/positive/);
    expect(() => runLimitSweepOffline(members, 'MAT-STEEL-STRUCT', [])).toThrow(/positive/);
    expect(() => createFurnitureOffline('table', 'MAT-STEEL-STRUCT', 0)).toThrow(/positive/);
    expect(() => setLoadOffline(members, 'MAT-STEEL-STRUCT', 0)).toThrow(/positive/);
  });

  it('does not invent properties for an unknown or project-only material', () => {
    expect(getYieldMPa('NOT-A-REGISTERED-MATERIAL')).toBeNull();
    expect(getYoungsGPa('NOT-A-REGISTERED-MATERIAL')).toBeNull();
    const custom = solveStructural(presetTable('project-only-material'), 'project-only-material', 100);
    expect(custom.ok).toBe(false);
    expect(custom.parts).toEqual([]);
    expect(custom.error).toMatch(/no available structural properties/i);
  });

  it('does not relabel heuristic improvement as AI or mutate material', () => {
    const members = presetTable('MAT-STEEL-STRUCT');
    const result = runAIImproveOffline(members, 'MAT-STEEL-STRUCT', 100);
    expect(result).toMatchObject({ ok: false, parts: [], insights: [], materialId: 'MAT-STEEL-STRUCT' });
    expect(result.error).toMatch(/unavailable|requires/i);
  });
});
