// @vitest-environment jsdom
import React from 'react';
import { render, renderHook, screen, cleanup, act } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ProjectProvider, useProject } from './ProjectContext';
import { decodeProjectFile, encodeProjectFile, persistProject } from '../offline/projectPersistence';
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
  const { bodyParts, persistStatus, newProject } = useProject();
  return (
    <div>
      <div data-testid="parts">{bodyParts.map(p => p.name).join(',') || 'EMPTY'}</div>
      <div data-testid="restored">{persistStatus.restored ? 'RESTORED' : 'FRESH'}</div>
      <button onClick={() => void newProject('Wipe Test')}>NEW</button>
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
});

it('opens a portable project transactionally and drops solver output from another revision', () => {
  const mount = () => renderHook(useProject, { wrapper: ProjectProvider });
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
    throw new DOMException('quota', 'QuotaExceededError');
  });
  try {
    expect(() => current.result.current.openProjectFile(raw)).toThrow(/free storage/i);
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
