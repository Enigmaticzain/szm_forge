// @vitest-environment jsdom
// Installed in the temporary Workshop copy by replay_workflow.py.
import { readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { act, renderHook } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { ProjectProvider, useProject } from '../store/ProjectContext';
import { assessSolveBindings, createSolveBinding, decodeAssetRecord } from './assetRefs';
import { decodeProjectFile, encodeProjectFile } from './projectPersistence';
import { inspectPartMass } from './materials';

const read = (name: string) => readFileSync('../' + name, 'utf8');
const ids = ['left', 'right'];
const manifest = { mesh: 'analytic box', forceN: 10, boundary: 'fixed base', step: 0.1, imported: [] };
const digest = (input: unknown) => createHash('sha256').update(JSON.stringify(input)).digest('hex');
const mount = () => renderHook(useProject, { wrapper: ProjectProvider });
const material = (value: number) => ({
  materialId: value === 2700 ? 'MAT-AL-6061-T6' : 'MAT-STEEL-STRUCT', temperatureC: 20,
  densityOverride: { value, unit: 'kg/m³' as const, temperatureRangeC: [0, 25] as [number, number],
    evidence: 'synthetic-estimate' as const, source: 'synthetic cube', sourceRevision: 'r1', registerRevision: null },
});

it('carries one catalogue identity across the authored and transferred project', async () => {
  const project = mount();
  const current = () => project.result.current;
  const open = (raw: string) => act(() => current().openProjectFile(raw));
  const study = (occurrenceId: string) => ({
    contract: current().partContract!, occurrenceId, solver: 'synthetic-binding', version: '1',
    manifestDigest: digest(manifest),
  });
  const assess = () => {
    const refs = current().assetRefs!;
    const bytes = new Map([['model.sdf', new Uint8Array(readFileSync('../model.sdf'))]]);
    const studies = new Map(ids.map(id => [id, study(id)]));
    return assessSolveBindings(refs, bytes, studies).map(row => row.valid);
  };
  const bind = (which: string[]) => {
    const snapshot = decodeProjectFile(current().exportProjectFile());
    const refs = snapshot.assetRefs!;
    const ref = refs.assets[0];
    refs.solves = ids.map(id => which.includes(id) ? createSolveBinding(id, ref.id, ref, study(id))
      : refs.solves.find(item => item.solveId === id)!);
    open(encodeProjectFile(snapshot));
  };
  const masses = () => current().partContract!.occurrences.map(item => inspectPartMass(
    { closed: true, volumeMm3: Number(read('volume')) }, null, item.materialOverride).mass.kg);

  if (process.env.SZM_WORKFLOW_PHASE === 'create') {
    await act(async () => current().newProject('Two cubes'));
    const receipt = JSON.parse(read('receipt.json'));
    const record = decodeAssetRecord(receipt.asset_record);
    for (const [index, id] of ids.entries()) {
      const position = { x: 0, y: index * 0.02, z: 0 };
      const selection = material(index ? 2700 : 7850);
      act(() => {
        current().registerAssetOccurrence(record, receipt.receipt_id, {
          id, path: '/' + id, prototype: record.package_id, parent: null,
          translation_m: [0, position.y, 0], rotation_xyzw: [0, 0, 0, 1], scale: [1, 1, 1],
        });
        current().setBodyParts(rows => [...rows, { id, name: id, type: 'box', lengthUnit: 'm',
          position, size: { x: .01, y: .01, z: .01 }, materialId: selection.materialId }]);
      });
      act(() => current().setOccurrenceMaterialOverride('occ-' + id, selection));
    }
    act(() => current().updateOccurrenceTransform('occ-left', {
      unit: 'mm', frame: 'world', translation: { x: 100, y: 0, z: 0 },
      rotation: { axis: { x: 0, y: 0, z: 1 }, angleDeg: 90 },
    }));
    bind(ids);
    expect(assess()).toEqual([true, true]);
    expect(masses()[0]).toBeCloseTo(0.00785, 10);
    expect(masses()[1]).toBeCloseTo(0.00270, 10);
    writeFileSync('../saved.json', current().exportProjectFile());
  } else if (process.env.SZM_WORKFLOW_PHASE === 'edit') {
    open(read('saved.json'));
    expect(assess()).toEqual([true, true]);
    act(() => current().setBodyParts(rows => rows.map(row => ({ ...row, name: 'display label' }))));
    expect(assess()).toEqual([true, true]);
    const before = current().assetRefs!;
    expect(assessSolveBindings(before, new Map()).every(row => !row.valid)).toBe(true);
    const pose = before.assets[0].occurrences[0];
    expect(pose.translation_m).toEqual([0.1, 0, 0]);
    expect(pose.rotation_xyzw[2]).toBeCloseTo(Math.SQRT1_2, 12);
    expect(pose.rotation_xyzw[3]).toBeCloseTo(Math.SQRT1_2, 12);
    const bytes = new Map([['model.sdf', new Uint8Array(readFileSync('../model.sdf'))]]);
    expect(assessSolveBindings(before, bytes).map(s => s.valid)).toEqual([false, false]);
    for (const change of [{ mesh: 'new mesh' }, { boundary: 'free' }, { step: 1 }, { imported: ['test'] }]) {
      const studies = new Map(ids.map(id => [id, study(id)]));
      studies.get('left')!.manifestDigest = digest({ ...manifest, ...change });
      expect(assessSolveBindings(before, bytes, studies).map(s => s.valid)).toEqual([false, true]);
    }
    const baseline = current().exportProjectFile();
    act(() => current().setBodyParts(([a, b]) => [{ ...a, size: { ...a.size, x: 0.02 } }, b]));
    expect(assess()).toEqual([false, true]);
    open(baseline);
    act(() => current().setBodyParts(([a, b]) => [{ ...a, position: { ...a.position, x: 0.2 } }, b]));
    expect(assess()).toEqual([false, true]);
    open(baseline);
    manifest.forceN++;
    expect(assess()).toEqual([false, false]);
    manifest.forceN--;
    act(() => current().setOccurrenceMaterialOverride('occ-left', material(7800)));
    expect(assess()).toEqual([false, true]);
    expect(masses()[0]).toBeCloseTo(0.0078, 10);
    expect(masses()[1]).toBeCloseTo(0.0027, 10);
    bind(['left']);
    expect(assess()).toEqual([true, true]);
    expect(current().assetRefs!.solves[1]).toEqual(before.solves[1]);
    writeFileSync('../transfer.json', current().exportProjectFile());
    console.log('100 mm →', pose.translation_m, 'm, xyzw', pose.rotation_xyzw, 'edited kg', masses());
  } else {
    vi.useFakeTimers();
    try {
      open(read('transfer.json'));
      expect(assess()).toEqual([true, true]);
      for (const id of ids) act(() => current().removeAssetOccurrence(id));
      act(() => { vi.advanceTimersByTime(500); });
      project.unmount();
      const restored = mount();
      expect(restored.result.current.bodyParts).toEqual([]);
      expect(restored.result.current.assetRefs).toBeNull();
      expect(restored.result.current.partContract?.occurrences).toEqual([]);
      restored.unmount();
    } finally { vi.useRealTimers(); }
  }
});
