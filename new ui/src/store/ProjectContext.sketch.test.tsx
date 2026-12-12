// @vitest-environment jsdom
import React from 'react';
import { act, cleanup, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { ProjectProvider, useProject } from './ProjectContext';
import { decodePartContract } from '../offline/partContract';
import { encodeProjectFile, persistProject } from '../offline/projectPersistence';
import contractFixture from '../../../tests/fixtures/005-part-contract.v1.json';

const sketch = {
  name: 'Plate 120 × 60 mm',
  units: 'mm' as const,
  points: { origin: { id: 'origin', x: 0, y: 0, fixed: true } },
  entities: [],
  constraints: [],
  parameters: { width: 120, height: 60 },
  anchors: { origin: [0, 0] as [number, number] },
  counter: 1,
};

const wrapper: React.FC<React.PropsWithChildren> = ({ children }) => (
  <ProjectProvider>{children}</ProjectProvider>
);

beforeEach(() => localStorage.clear());
afterEach(() => {
  cleanup();
  localStorage.clear();
});

describe('ProjectContext constrained sketch recovery', () => {
  it('keeps sketch and part identity across reload, new project and reopen', async () => {
    const partContract = decodePartContract(contractFixture);
    const input = {
      project: null,
      members: [],
      bodyParts: [],
      bodyJoints: [],
      parts: [],
      customMaterials: [],
      partContract,
      sketch,
    };
    const raw = encodeProjectFile(input);
    expect(persistProject(input).ok).toBe(true);

    const { result, unmount } = renderHook(() => useProject(), { wrapper });
    expect(result.current.sketch).toEqual(sketch);
    expect(result.current.partContract?.occurrences.map(item => item.instanceId))
      .toEqual(['occ-plate-left', 'occ-plate-right']);

    await act(async () => result.current.newProject('Empty control'));
    expect(result.current.sketch).toBeNull();
    expect(result.current.partContract).toBeNull();
    unmount();

    const reopened = renderHook(() => useProject(), { wrapper });
    await act(async () => reopened.result.current.openProjectFile(raw));
    expect(reopened.result.current.sketch).toEqual(sketch);
    expect(reopened.result.current.partContract?.occurrences[1].placement.translation)
      .toEqual({ x: 140, y: 0, z: 0 });
    reopened.unmount();
  });
});
