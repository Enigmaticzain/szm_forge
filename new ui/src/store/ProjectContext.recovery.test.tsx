// @vitest-environment jsdom
import React from 'react';
import { render, renderHook, screen, cleanup, act } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ProjectProvider, useProject } from './ProjectContext';
import { decodeProjectFile, encodeProjectFile, loadPersistedProject, persistProject } from '../offline/projectPersistence';
import * as structuralApi from '../services/structuralApi';
import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';

const extrudedPart: SceneObject = {
  id: 'obj-ext',
  name: 'Sketch Extrusion 1',
  type: 'custom',
  position: { x: 0, y: 0.05, z: 0 },
  size: { x: 0.1, y: 0.1, z: 0.01 },
  materialId: 'm1',
};

const Probe: React.FC = () => {
  const { bodyParts, parts, error, persistStatus, newProject, applyLoad, saveMotorProject, setBodyParts } = useProject();
  return (
    <div>
      <div data-testid="parts">{bodyParts.map(p => p.name).join(',') || 'EMPTY'}</div>
      <div data-testid="furniture-parts">{parts.map(p => p.name).join(',') || 'EMPTY'}</div>
      <div data-testid="error">{error}</div>
      <div data-testid="persist-error">{persistStatus.error ?? ''}</div>
      <div data-testid="restored">{persistStatus.restored ? 'RESTORED' : 'FRESH'}</div>
      <button onClick={() => void newProject('Wipe Test')}>NEW</button>
      <button onClick={() => void applyLoad(100)}>APPLY</button>
      <button onClick={() => saveMotorProject([{ id: 'bearing-0', type: 'bearing' }], 900)}>MOTOR</button>
      <button onClick={() => setBodyParts([{ ...extrudedPart, id: 'interrupted-edit', position: { x: 0.2, y: 0.05, z: 0 } }])}>EDIT</button>
    </div>
  );
};

beforeEach(() => localStorage.clear());
afterEach(() => {
  cleanup();
  localStorage.clear();
});

describe('ProjectContext persistence', () => {
  it('restores saved session parts on mount (no more lost work on reload)', () => {
    persistProject({
      project: {
        projectName: 'Reload Study',
        hasFurniture: false,
        furnitureType: 'table',
        materialId: 'MAT',
        material: 'Steel',
        loadKg: 100,
        aiImproved: false,
      },
      members: [],
      bodyParts: [extrudedPart],
      bodyJoints: [],
      parts: [],
      customMaterials: [],
    });

    render(
      <ProjectProvider>
        <Probe />
      </ProjectProvider>,
    );

    expect(screen.getByTestId('parts').textContent).toContain('Sketch Extrusion 1');
    expect(screen.getByTestId('restored').textContent).toBe('RESTORED');
  });

  it('starting a NEW project wipes the stored snapshot instead of resurrecting it', async () => {
    persistProject({
      project: null, members: [], bodyParts: [extrudedPart], bodyJoints: [], parts: [], customMaterials: [],
    });

    render(
      <ProjectProvider>
        <Probe />
      </ProjectProvider>,
    );
    expect(screen.getByTestId('parts').textContent).toContain('Sketch Extrusion 1');

    await act(async () => {
      screen.getByText('NEW').click();
    });

    // After reset, the extruded part is gone from state…
    expect(screen.getByTestId('parts').textContent).toBe('EMPTY');
    // …and any stored snapshot belongs to the NEW empty project, not the old one.
    const raw = localStorage.getItem('szm_forge_project_v1');
    if (raw) {
      expect(raw).not.toContain('Sketch Extrusion 1');
    }
  });

  it('uses the saved furniture type when applying a load to an assembly without stored members', async () => {
    persistProject({
      project: {
        projectName: 'Ladder Study',
        hasFurniture: true,
        furnitureType: 'ladder',
        materialId: 'MAT-STEEL-STRUCT',
        material: 'Structural Steel',
        loadKg: 100,
        aiImproved: false,
      },
      members: [],
      bodyParts: [],
      bodyJoints: [],
      parts: [],
      customMaterials: [],
    });

    render(
      <ProjectProvider>
        <Probe />
      </ProjectProvider>,
    );

    await act(async () => {
      screen.getByText('APPLY').click();
    });

    expect(screen.getByTestId('furniture-parts').textContent).toContain('Rail-Left');
    expect(screen.getByTestId('furniture-parts').textContent).not.toContain('Tabletop');
  });

  it('does not use a table preset when motor projects lack structural members', async () => {
    render(
      <ProjectProvider>
        <Probe />
      </ProjectProvider>,
    );

    await act(async () => {
      screen.getByText('MOTOR').click();
    });
    await act(async () => {
      screen.getByText('APPLY').click();
    });

    expect(screen.getByTestId('furniture-parts').textContent).toBe('BEARING_0');
    expect(screen.getByTestId('furniture-parts').textContent).not.toContain('Tabletop');
    expect(screen.getByTestId('error').textContent).toMatch(/unavailable for motor projects/);
  });
});

it('opens a portable project transactionally and drops solver output from another revision', () => {
  const mount = () => renderHook(useProject, { wrapper: ProjectProvider });
  expect(persistProject({
    project: null, members: [], bodyParts: [extrudedPart], bodyJoints: [], parts: [], customMaterials: [],
  }).ok).toBe(true);
  const lastGoodBytes = localStorage.getItem('szm_forge_project_v1');
  const current = mount();
  act(() => current.result.current.setBodyParts([extrudedPart]));
  const replacement = { ...extrudedPart, id: 'new-part', materialId: 'm2' };
  const raw = encodeProjectFile({
    project: null, members: [], bodyParts: [replacement], bodyJoints: [], customMaterials: [],
    parts: [{ name: 'old solve', status: 'SAFE', stress_MPa: 1, yield_MPa: 250, stressRatio: 0.004 }],
  });

  expect(() => current.result.current.openProjectFile('null')).toThrow(/corrupted/);
  expect(current.result.current.bodyParts[0].id).toBe(extrudedPart.id);

  const storageWrite = vi.spyOn(Storage.prototype, 'setItem').mockImplementationOnce(() => {
    throw new Error('injected interrupted disk write');
  });
  try {
    let openError: unknown;
    act(() => {
      try {
        current.result.current.openProjectFile(raw);
      } catch (error) {
        openError = error;
      }
    });
    expect(openError).toBeInstanceOf(Error);
    expect((openError as Error).message).toMatch(/interrupted disk write/i);
    expect((openError as Error).message).toMatch(/previous recovery snapshot was preserved/i);
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(lastGoodBytes);
    expect(current.result.current.bodyParts[0].id).toBe(extrudedPart.id);
  } finally {
    storageWrite.mockRestore();
  }

  act(() => current.result.current.openProjectFile(raw));
  expect(current.result.current.bodyParts[0]).toMatchObject({ id: replacement.id, materialId: 'm2' });
  expect(current.result.current.parts).toEqual([]);
  expect(decodeProjectFile(current.result.current.exportProjectFile()).bodyParts[0].size).toEqual(replacement.size);
  current.unmount();
  const reopened = mount();
  expect(reopened.result.current.bodyParts[0].id).toBe(replacement.id);
});

it('keeps the latest structural result when solves finish out of order and discards results after reset', async () => {
  const { result } = renderHook(useProject, { wrapper: ProjectProvider });
  const solves: Array<(value: structuralApi.StructuralSolveResult) => void> = [];
  const solver = vi.spyOn(structuralApi, 'solveStructuralBackend').mockImplementation(
    () => new Promise(resolve => solves.push(resolve)),
  );
  const solved = (stress: number): structuralApi.StructuralSolveResult => ({
    ok: true, parts: [{ name: 'beam-1', status: 'SAFE', stress_MPa: stress, yield_MPa: 250, stressRatio: stress / 250 }],
  });
  try {
    act(() => {
      void result.current.loadPreset('table', 'MAT-STEEL-STRUCT', 100);
    });
    act(() => result.current.previewLoad(400));
    expect(result.current.parts).toEqual([]);
    await act(async () => solves[1](solved(2)));
    await act(async () => solves[0](solved(1)));
    expect(result.current.parts[0].stress_MPa).toBe(2);
    expect(result.current.project?.loadKg).toBe(400);

    act(() => result.current.previewLoad(500));
    expect(result.current.parts).toEqual([]);
    await act(async () => result.current.newProject('Next study'));
    await act(async () => solves[2](solved(3)));
    expect(result.current.project?.projectName).toBe('Next study');
    expect(result.current.parts).toEqual([]);
  } finally {
    solver.mockRestore();
  }
});

it('discards structural solve results across edits, semantic undo, and reopen', async () => {
  vi.useFakeTimers();
  const solves: Array<(value: structuralApi.StructuralSolveResult) => void> = [];
  const solver = vi.spyOn(structuralApi, 'solveStructuralBackend').mockImplementation(
    () => new Promise(resolve => solves.push(resolve)),
  );
  const solved = (stress: number): structuralApi.StructuralSolveResult => ({
    ok: true,
    parts: [{ name: 'beam-1', status: 'SAFE', stress_MPa: stress, yield_MPa: 250, stressRatio: stress / 250 }],
  });
  let dispose: (() => void) | null = null;
  try {
    const current = renderHook(useProject, { wrapper: ProjectProvider });
    dispose = current.unmount;
    act(() => {
      void current.result.current.loadPreset('table', 'MAT-STEEL-STRUCT', 100);
    });
    act(() => current.result.current.setSelectedMemberId(current.result.current.members[0].id));
    const authoredLength = current.result.current.members[0].length;
    await act(async () => { solves[0](solved(1)); });
    expect(current.result.current.parts[0].stress_MPa).toBe(1);

    act(() => current.result.current.updateSelectedMember({ length: authoredLength * 2 }));
    expect(solves).toHaveLength(2);
    expect(current.result.current.parts).toEqual([]);
    // Reverting the authored dimension is the semantic undo and starts a new solve token.
    act(() => current.result.current.updateSelectedMember({ length: authoredLength }));
    expect(solves).toHaveLength(3);
    expect(current.result.current.parts).toEqual([]);

    await act(async () => { solves[0](solved(4)); });
    await act(async () => { solves[1](solved(5)); });
    expect(current.result.current.parts).toEqual([]);
    await act(async () => { solves[2](solved(6)); });
    expect(current.result.current.parts[0].stress_MPa).toBe(6);

    const staleSnapshot = JSON.parse(current.result.current.exportProjectFile());
    staleSnapshot.parts = solved(5).parts;
    localStorage.setItem('szm_forge_project_v1', JSON.stringify(staleSnapshot));
    current.unmount();
    dispose = null;

    const reopened = renderHook(useProject, { wrapper: ProjectProvider });
    dispose = reopened.unmount;
    expect(reopened.result.current.members[0].length).toBe(authoredLength);
    expect(reopened.result.current.parts).toEqual([]);
  } finally {
    solver.mockRestore();
    dispose?.();
    vi.useRealTimers();
  }
});

it('hydrates authored state without publishing legacy solver rows as current', () => {
  persistProject({
    project: null, members: [], bodyParts: [extrudedPart], bodyJoints: [], customMaterials: [],
    parts: [{ name: 'cached', status: 'SAFE', stress_MPa: 1, yield_MPa: 250, stressRatio: 0.004 }],
  });
  const { result } = renderHook(useProject, { wrapper: ProjectProvider });
  expect(result.current.bodyParts[0].id).toBe(extrudedPart.id);
  expect(result.current.parts).toEqual([]);
});

it('keeps the last complete snapshot when an autosave is interrupted by a non-quota write failure', async () => {
  vi.useFakeTimers();
  let unmount = () => {};
  let writeAttempts = 0;
  const originalSetItem = Storage.prototype.setItem;
  try {
    expect(persistProject({
      project: null, members: [], bodyParts: [extrudedPart], bodyJoints: [], parts: [], customMaterials: [],
    }).ok).toBe(true);
    const { unmount: dispose } = render(
      <ProjectProvider>
        <Probe />
      </ProjectProvider>,
    );
    unmount = dispose;
    await act(async () => { await vi.advanceTimersByTimeAsync(400); });
    const lastGood = localStorage.getItem('szm_forge_project_v1');
    expect(lastGood).not.toBeNull();

    const failedWrite = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(function (
      this: Storage,
      key: string,
      value: string,
    ) {
      if (key === 'szm_forge_project_v1') {
        writeAttempts += 1;
        if (writeAttempts === 1) throw new Error('injected interrupted write');
      }
      return originalSetItem.call(this, key, value);
    });
    try {
      await act(async () => {
        screen.getByText('EDIT').click();
        await vi.advanceTimersByTimeAsync(400);
      });

      expect(localStorage.getItem('szm_forge_project_v1')).toBe(lastGood);
      expect(writeAttempts).toBe(1);
      expect(loadPersistedProject().data?.bodyParts.map(part => part.id)).toEqual([extrudedPart.id]);
      expect(screen.getByTestId('persist-error').textContent).toMatch(/interrupted write/i);
    } finally {
      failedWrite.mockRestore();
    }
  } finally {
    unmount();
    vi.useRealTimers();
  }
});

it('rejects an orphan joint without replacing recovery and round-trips a valid joint with its part IDs', () => {
  vi.useFakeTimers();
  const partA = { ...extrudedPart, id: 'plate-A', name: 'Plate A' };
  const partB = { ...extrudedPart, id: 'plate-B', name: 'Plate B', position: { x: 0.1, y: 0.05, z: 0 } };
  const joint = {
    id: 'joint-good', partAId: partA.id, partBId: partB.id, type: 'bolt',
    size: 0.01, position: { x: 0.05, y: 0.05, z: 0 },
  };
  const initial = {
    project: null, members: [], bodyParts: [extrudedPart], bodyJoints: [], parts: [], customMaterials: [],
  };
  expect(persistProject(initial).ok).toBe(true);
  const lastGood = localStorage.getItem('szm_forge_project_v1');
  const current = renderHook(useProject, { wrapper: ProjectProvider });
  let disposeReopened = () => {};
  try {
    const orphanJoint = { ...joint, partBId: 'missing-part-B' };
    const orphanedInput = {
      project: null, members: [], bodyParts: [partA], bodyJoints: [orphanJoint], parts: [], customMaterials: [],
    };
    const rejectedSave = persistProject(orphanedInput);
    expect(rejectedSave.ok).toBe(false);
    expect(rejectedSave.error).toMatch(/joint-good.*missing-part-B/i);
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(lastGood);
    expect(() => encodeProjectFile(orphanedInput)).toThrow(/joint-good.*missing-part-B/i);

    const orphaned = JSON.stringify({
      version: 1, savedAt: 456, project: null, members: [], bodyParts: [partA],
      bodyJoints: [orphanJoint], parts: [], customMaterials: [],
    });
    expect(() => act(() => current.result.current.openProjectFile(orphaned)))
      .toThrow(/joint-good.*missing-part-B/i);
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(lastGood);
    expect(current.result.current.bodyParts.map(part => part.id)).toEqual([extrudedPart.id]);

    const valid = encodeProjectFile({
      project: null, members: [], bodyParts: [partA, partB], bodyJoints: [joint], parts: [], customMaterials: [],
    });
    act(() => current.result.current.openProjectFile(valid));
    expect(current.result.current.bodyParts.map(part => part.id)).toEqual(['plate-A', 'plate-B']);
    expect(current.result.current.bodyJoints).toEqual([joint]);
    expect(current.result.current.parts).toEqual([]);
    current.unmount();

    const reopened = renderHook(useProject, { wrapper: ProjectProvider });
    disposeReopened = reopened.unmount;
    expect(reopened.result.current.bodyParts.map(part => part.id)).toEqual(['plate-A', 'plate-B']);
    expect(reopened.result.current.bodyJoints).toEqual([joint]);
    expect(reopened.result.current.parts).toEqual([]);
  } finally {
    current.unmount();
    disposeReopened();
    vi.useRealTimers();
  }
});

it('migrates historical v1 project files that omit empty collections', () => {
  vi.useFakeTimers();
  const historical = JSON.stringify({ version: 1, savedAt: 123, bodyParts: [extrudedPart] });
  const { result, unmount } = renderHook(useProject, { wrapper: ProjectProvider });
  try {
    act(() => result.current.openProjectFile(historical));
    expect(result.current.bodyParts.map(part => part.id)).toEqual([extrudedPart.id]);
    expect(result.current.bodyJoints).toEqual([]);
    expect(result.current.parts).toEqual([]);
    expect(JSON.parse(localStorage.getItem('szm_forge_project_v1')!)).toMatchObject({
      version: 1,
      project: null,
      members: [],
      bodyParts: [{ id: extrudedPart.id }],
      bodyJoints: [],
      parts: [],
      customMaterials: [],
    });
  } finally {
    unmount();
    vi.useRealTimers();
  }
});

it('starts safely from a corrupt historical snapshot without rewriting the recovery bytes', () => {
  const raw = JSON.stringify({ version: 1, savedAt: 123, bodyParts: [null] });
  localStorage.setItem('szm_forge_project_v1', raw);
  const { result, unmount } = renderHook(useProject, { wrapper: ProjectProvider });
  try {
    expect(result.current.bodyParts).toEqual([]);
    expect(result.current.persistStatus.restored).toBe(false);
    expect(result.current.persistStatus.warnings.join(' ')).toMatch(/bodyParts/);
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(raw);
  } finally {
    unmount();
  }
});
