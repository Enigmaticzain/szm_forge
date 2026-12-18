// @vitest-environment jsdom
import React from 'react';
import { renderHook, act } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import {
  ProjectProvider,
  useProject,
  resolveOccurrences,
  computeOccurrenceReport,
  computeBomRows,
  computeClashPairs,
} from './ProjectContext';
import { getMaterialById } from '../offline/materials';
import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';

const makeCube = (id: string, name: string, x: number, size: number, materialId = 'm1'): SceneObject => ({
  id,
  name,
  type: 'box',
  position: { x, y: 0, z: 0 },
  size: { x: size, y: size, z: size },
  materialId,
});

const wrapper = ({ children }: { children: React.ReactNode }) => (
  <ProjectProvider>{children}</ProjectProvider>
);

const materialLookup = (id: string) => {
  const m = getMaterialById(id);
  return m ? { name: m.name, density: m.density_kg_m3 } : undefined;
};

const densityOf = (id: string) => getMaterialById(id)?.density_kg_m3 ?? 7850;

beforeEach(() => localStorage.clear());
afterEach(() => localStorage.clear());

describe('6.002 assembly inspector — shared resolver', () => {
  it('keeps local and world frames distinct and converts authored units (fixes F22 / 4.002)', () => {
    // 10 mm edge authored in millimetres.
    const mm = resolveOccurrences([makeCube('a', 'Cube', 0, 10)], [], { bodyUnit: 'mm' });
    const rMm = computeOccurrenceReport(mm[0], mm, () => ({ name: 'T', density: 7800 }), 'available');
    // Same 10 mm edge authored in metres.
    const m = resolveOccurrences([makeCube('a', 'Cube', 0, 0.01)], [], { bodyUnit: 'm' });
    const rM = computeOccurrenceReport(m[0], m, () => ({ name: 'T', density: 7800 }), 'available');

    // Both resolve to 0.01 m, identical volume and mass — the unit bug is gone.
    expect(rMm.local.size.x).toBeCloseTo(0.01, 9);
    expect(rM.local.size.x).toBeCloseTo(0.01, 9);
    expect(rMm.local.volumeM3).toBeCloseTo(1e-6, 12);
    expect(rM.local.volumeM3).toBeCloseTo(1e-6, 12);
    expect(rMm.local.massKg).toBeCloseTo(rM.local.massKg, 12); // 7.8 g at 7800 kg/m³
    expect(rMm.local.massKg).toBeCloseTo(0.0078, 12);

    // Local size is canonical metres; world size equals it for an unrotated part.
    expect(rMm.world.size.x).toBeCloseTo(rMm.local.size.x, 9);
    expect(rMm.local.size.x).not.toBe(rMm.world.size.x === undefined); // sanity: fields exist
    expect(rMm.boundsSource).toBe('local');
  });

  it('groups two cubes of one definition into one BOM row with quantity 2', () => {
    const occs = resolveOccurrences(
      [makeCube('a', 'Cube', 0, 0.01), makeCube('b', 'Cube', 0.05, 0.01)],
      [],
      { bodyUnit: 'm' },
    );
    const rows = computeBomRows(occs, materialLookup);
    expect(rows).toHaveLength(1);
    expect(rows[0].quantity).toBe(2);
    const density = densityOf('m1');
    expect(rows[0].unitMassKg).toBeCloseTo(1e-6 * density, 12);
    expect(rows[0].totalMassKg).toBeCloseTo(2e-6 * density, 12);
  });

  it('reports world AABB overlap between two intersecting occurrences', () => {
    const occs = resolveOccurrences(
      [makeCube('a', 'Cube', 0, 0.02), makeCube('b', 'Cube', 0.01, 0.02)],
      [],
      { bodyUnit: 'm' },
    );
    const pairs = computeClashPairs(occs);
    expect(pairs).toHaveLength(1);
    expect(pairs[0].i).toBe('body:0');
    expect(pairs[0].j).toBe('body:1');
  });
});

describe('6.002 assembly inspector — provider + UI boundary', () => {
  it('derives two instances of one definition and keeps occurrence ids stable across an edit', () => {
    const { result } = renderHook(() => useProject(), { wrapper });
    act(() => result.current.setBodyParts([makeCube('a', 'Cube 1', 0, 0.01), makeCube('b', 'Cube 2', 0.05, 0.01)]));

    expect(result.current.occurrences).toHaveLength(2);
    expect(result.current.occurrences[0].occurrenceId).toBe('body:0');
    expect(result.current.occurrences[1].occurrenceId).toBe('body:1');
    expect(result.current.occurrences[1].definitionId).toBe('box');
    expect(result.current.occurrences[1].instanceIndex).toBe(1);

    // Edit only the second cube — its instance index/id stays put, first is untouched.
    act(() =>
      result.current.setBodyParts(prev =>
        prev.map(p => (p.id === 'b' ? { ...p, size: { x: 0.05, y: 0.05, z: 0.05 } } : p)),
      ),
    );
    expect(result.current.occurrences[1].occurrenceId).toBe('body:1');
    const edited = result.current.inspect({ occurrenceId: 'body:1' })!;
    const other = result.current.inspect({ occurrenceId: 'body:0' })!;
    expect(edited.local.size.x).toBeCloseTo(0.05, 9);
    expect(other.local.size.x).toBeCloseTo(0.01, 9);
  });

  it('shows the second placed cube with world bounds and mass that match the report (acceptance #1)', () => {
    const { result } = renderHook(() => useProject(), { wrapper });
    act(() => result.current.setBodyParts([makeCube('a', 'Cube 1', 0, 0.01), makeCube('b', 'Cube 2', 0.05, 0.02)]));

    const rep = result.current.inspect({ occurrenceId: 'body:1' })!;
    expect(rep).not.toBeNull();
    // World AABB follows the placement (centre at x=0.05, half-size 0.01).
    expect(rep.world.min.x).toBeCloseTo(0.04, 9);
    expect(rep.world.max.x).toBeCloseTo(0.06, 9);
    // Mass equals volume × density, identical to a fresh report computation.
    const density = densityOf('m1');
    expect(rep.local.massKg).toBeCloseTo(8e-6 * density, 12);

    // The "report" (dashboard boundary) returns the same numbers for the same id.
    const report = computeOccurrenceReport(
      result.current.occurrences[1],
      result.current.occurrences,
      materialLookup,
      'available',
    );
    expect(report.world.min.x).toBeCloseTo(rep.world.min.x, 9);
    expect(report.local.massKg).toBeCloseTo(rep.local.massKg, 12);
  });

  it('preserves navigation and local authoring when the CAD service is stopped (acceptance #2)', () => {
    const { result } = renderHook(() => useProject(), { wrapper });
    act(() => result.current.setBodyParts([makeCube('a', 'Cube 1', 0, 0.01), makeCube('b', 'Cube 2', 0.05, 0.02)]));

    const density = densityOf('m1');
    act(() => result.current.setCadServiceStatus('unavailable'));
    const rep = result.current.inspect({ occurrenceId: 'body:1' })!;

    // Report is marked unavailable, but geometry/material/mass are still served.
    expect(rep.serviceStatus).toBe('unavailable');
    expect(rep.local.size.x).toBeCloseTo(0.02, 9);
    expect(rep.local.massKg).toBeCloseTo(8e-6 * density, 12);

    // Navigation (occurrences) is intact and the authoring state is preserved.
    expect(result.current.occurrences).toHaveLength(2);

    // The authoritative clash report is marked stale, not silently fabricating data.
    act(() => result.current.runClashCheck());
    expect(result.current.clashReport?.source).toBe('stale');
    expect(result.current.clashReport?.serviceStatus).toBe('unavailable');

    // Service comes back: report clears the stale flag.
    act(() => result.current.setCadServiceStatus('available'));
    act(() => result.current.runClashCheck());
    expect(result.current.clashReport?.source).toBe('local');
    expect(result.current.clashReport?.serviceStatus).toBe('available');
  });

  it('survives save + reopen with the same id and transform (prove step)', () => {
    const { result } = renderHook(() => useProject(), { wrapper });
    act(() => result.current.setBodyParts([makeCube('a', 'Cube 1', 0, 0.01), makeCube('b', 'Cube 2', 0.05, 0.02)]));
    act(() => result.current.selectOccurrence('body:1'));

    const before = result.current.inspect({ occurrenceId: 'body:1' })!;
    const raw = result.current.exportProjectFile();

    // Reopen the same project (the reload path used by the File menu).
    act(() => result.current.openProjectFile(raw));

    expect(result.current.occurrences).toHaveLength(2);
    expect(result.current.selectedOccurrenceId).toBe('body:1');
    const after = result.current.inspect({ occurrenceId: 'body:1' })!;
    expect(after.world.min.x).toBeCloseTo(before.world.min.x, 9);
    expect(after.local.massKg).toBeCloseTo(before.local.massKg, 12);
  });
});
