// @vitest-environment jsdom
import React from 'react';
import { render, renderHook, screen, cleanup, act } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ProjectProvider, useProject } from './ProjectContext';
import { decodeProjectFile, encodeProjectFile, persistProject } from '../offline/projectPersistence';
import { decodePartContract } from '../offline/partContract';
import * as structuralApi from '../services/structuralApi';
import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';
import contractFixture from '../../../tests/fixtures/005-part-contract.v1.json';

const extrudedPart: SceneObject = {
  id: 'obj-ext',
  name: 'Sketch Extrusion 1',
  type: 'custom',
  position: { x: 0, y: 0.05, z: 0 },
  size: { x: 0.1, y: 0.1, z: 0.01 },
  materialId: 'm1',
};

const Probe: React.FC = () => {
  const { bodyParts, parts, error, persistStatus, newProject, applyLoad, saveMotorProject } = useProject();
  return (
    <div>
      <div data-testid="parts">{bodyParts.map(p => p.name).join(',') || 'EMPTY'}</div>
      <div data-testid="furniture-parts">{parts.map(p => p.name).join(',') || 'EMPTY'}</div>
      <div data-testid="error">{error}</div>
      <div data-testid="restored">{persistStatus.restored ? 'RESTORED' : 'FRESH'}</div>
      <button onClick={() => void newProject('Wipe Test')}>NEW</button>
      <button onClick={() => void applyLoad(100)}>APPLY</button>
      <button onClick={() => saveMotorProject([{ id: 'bearing-0', type: 'bearing' }], 900)}>MOTOR</button>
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

it('round-trips explicit motor unavailable rows and RPM without reviving structural results', () => {
  const current = renderHook(useProject, { wrapper: ProjectProvider });
  act(() => current.result.current.saveMotorProject([
    { id: 'stator-1', type: 'stator', material: 'Electrical steel' },
    { id: 'bearing-0', type: 'bearing', lubricant: 'Oil' },
  ], 900));

  expect(current.result.current.parts).toEqual([
    expect.objectContaining({ name: 'STATOR_0', stress_MPa: null, yield_MPa: null, stressRatio: null, status: 'UNAVAILABLE', material: 'Electrical steel' }),
    expect.objectContaining({ name: 'BEARING_1', stress_MPa: null, yield_MPa: null, stressRatio: null, status: 'UNAVAILABLE' }),
  ]);
  expect(current.result.current.parts[1]).not.toHaveProperty('material');
  expect(current.result.current.project).toMatchObject({ furnitureType: 'motor', loadKg: 0, motorRpm: 900 });

  const exported = current.result.current.exportProjectFile();
  const decoded = decodeProjectFile(exported);
  expect(decoded.parts).toHaveLength(2);
  expect(decoded.parts[0]).toMatchObject({ stress_MPa: null, yield_MPa: null, stressRatio: null, status: 'UNAVAILABLE' });
  expect(decoded.project).toMatchObject({ furnitureType: 'motor', loadKg: 0, motorRpm: 900 });
  expect(decoded.project?.motorParts?.[1]).toMatchObject({ id: 'bearing-0', lubricant: 'Oil' });

  act(() => current.result.current.openProjectFile(exported));
  expect(current.result.current.parts).toHaveLength(2);
  expect(current.result.current.parts.every(part => part.status === 'UNAVAILABLE')).toBe(true);
  current.unmount();

  const reopened = renderHook(useProject, { wrapper: ProjectProvider });
  expect(reopened.result.current.parts).toHaveLength(2);
  expect(reopened.result.current.project?.motorRpm).toBe(900);
  expect(reopened.result.current.project?.loadKg).toBe(0);
  reopened.unmount();
});

it('round-trips authored circuit topology and RPM through export and reload', () => {
  const current = renderHook(useProject, { wrapper: ProjectProvider });
  const circuit = {
    components: [
      { id: 'rotor-1', type: 'rotor', x: 0, y: 0, rotation: 0, value: 'Steel', label: 'Rotor', rpm: 1200 },
      { id: 'sprocket-a', type: 'sprocket', x: 100, y: 0, rotation: 0, value: '20T', label: 'Sprocket A', teeth: 20 },
      { id: 'sprocket-b', type: 'sprocket', x: 200, y: 0, rotation: 0, value: '40T', label: 'Sprocket B', teeth: 40 },
    ],
    wires: [{ id: 'wire-1', startX: 0, startY: 0, endX: 100, endY: 0 }],
    chains: [{ id: 'chain-1', startSprocketId: 'sprocket-a', endSprocketId: 'sprocket-b', startAngle: 0, endAngle: 0 }],
  };
  act(() => current.result.current.saveMotorProject([
    { id: 'rotor-1', type: 'rotor', material: 'Steel', rpm: 1200 },
  ], 1200, circuit));

  expect(current.result.current.project?.circuit).toEqual(circuit);
  expect(current.result.current.project?.motorRpm).toBe(1200);
  expect(current.result.current.parts[0]).toMatchObject({ stress_MPa: null, yield_MPa: null, stressRatio: null, status: 'UNAVAILABLE' });

  const exported = current.result.current.exportProjectFile();
  expect(decodeProjectFile(exported).project?.circuit).toEqual(circuit);
  act(() => current.result.current.openProjectFile(exported));
  expect(current.result.current.project?.circuit).toEqual(circuit);
  current.unmount();

  const reopened = renderHook(useProject, { wrapper: ProjectProvider });
  expect(reopened.result.current.project?.circuit).toEqual(circuit);
  expect(reopened.result.current.project?.motorRpm).toBe(1200);
  reopened.unmount();
});

it('rejects invalid motor and circuit records without changing active state or recovery bytes', () => {
  persistProject({
    project: null, members: [], bodyParts: [extrudedPart], bodyJoints: [], parts: [], customMaterials: [],
  });
  const current = renderHook(useProject, { wrapper: ProjectProvider });
  const snapshot = localStorage.getItem('szm_forge_project_v1');
  const originalParts = current.result.current.bodyParts;
  const originalProject = current.result.current.project;
  const validCircuit = {
    components: [
      { id: 'motor-1', type: 'dc_motor', x: 0, y: 0, rotation: 0, value: '', label: 'Motor' },
      { id: 'sprocket-1', type: 'sprocket', x: 100, y: 0, rotation: 0, value: '', label: 'Sprocket' },
    ],
    wires: [],
    chains: [],
  };

  act(() => {
    expect(() => current.result.current.saveMotorProject([
      { id: 'motor-1', type: 'dc_motor', rpm: -1 },
    ], 100)).toThrow(/invalid RPM/);
    expect(() => current.result.current.saveMotorProject([
      { id: 'motor-1', type: 'dc_motor', direction: 'sideways' as 'cw' },
    ], 100)).toThrow(/invalid rotation direction/);
    expect(() => current.result.current.saveMotorProject([
      { id: 'motor-1', type: 'dc_motor' },
    ], 100, {
      ...validCircuit,
      chains: [{ id: 'bad-chain', startSprocketId: 'missing', endSprocketId: 'sprocket-1', startAngle: 0, endAngle: 0 }],
    })).toThrow(/Invalid circuit chain reference/);
  });

  expect(current.result.current.bodyParts).toBe(originalParts);
  expect(current.result.current.project).toBe(originalProject);
  expect(localStorage.getItem('szm_forge_project_v1')).toBe(snapshot);
  current.unmount();
});

it('rejects invalid legacy motor data and circuit references transactionally on open', () => {
  const current = renderHook(useProject, { wrapper: ProjectProvider });
  const circuit = {
    components: [
      { id: 'motor-1', type: 'dc_motor', x: 0, y: 0, rotation: 0, value: '', label: 'Motor' },
      { id: 'sprocket-1', type: 'sprocket', x: 100, y: 0, rotation: 0, value: '', label: 'Sprocket' },
    ],
    wires: [],
    chains: [{ id: 'chain-1', startSprocketId: 'motor-1', endSprocketId: 'sprocket-1', startAngle: 0, endAngle: 0 }],
  };
  act(() => current.result.current.saveMotorProject([
    { id: 'motor-1', type: 'dc_motor', rpm: 900 },
  ], 900, circuit));
  const validRaw = current.result.current.exportProjectFile();
  act(() => current.result.current.openProjectFile(validRaw));
  const snapshot = localStorage.getItem('szm_forge_project_v1');
  const openedProject = current.result.current.project;

  const invalidLegacy = JSON.parse(validRaw);
  invalidLegacy.project.motorParts[0].rpm = -1;
  expect(() => act(() => current.result.current.openProjectFile(JSON.stringify(invalidLegacy))))
    .toThrow(/project\.motorParts/);
  expect(current.result.current.project).toBe(openedProject);
  expect(localStorage.getItem('szm_forge_project_v1')).toBe(snapshot);

  const invalidCircuit = JSON.parse(validRaw);
  invalidCircuit.project.circuit.chains[0].endSprocketId = 'missing';
  expect(() => act(() => current.result.current.openProjectFile(JSON.stringify(invalidCircuit))))
    .toThrow(/Invalid circuit chain reference/);
  expect(current.result.current.project).toBe(openedProject);
  expect(localStorage.getItem('szm_forge_project_v1')).toBe(snapshot);
  current.unmount();
});

it('rejects an orphaned mate without changing live state or the recovery snapshot', () => {
  const prior = {
    project: null, members: [], bodyParts: [extrudedPart], bodyJoints: [], parts: [], customMaterials: [],
  };
  expect(persistProject(prior).ok).toBe(true);
  const snapshot = localStorage.getItem('szm_forge_project_v1');
  const { result } = renderHook(useProject, { wrapper: ProjectProvider });
  const invalid = JSON.parse(encodeProjectFile({
    ...prior, bodyParts: [{ ...extrudedPart, id: 'part-a' }, { ...extrudedPart, id: 'part-b' }],
  }));
  invalid.bodyJoints = [{
    id: 'mate-stable-id', partAId: 'part-a', partBId: 'deleted-part', type: 'bolt',
    position: { x: 0, y: 0, z: 0 }, size: 0.01,
  }];

  expect(() => result.current.openProjectFile(JSON.stringify(invalid))).toThrow(/mate-stable-id.*missing part/);
  expect(result.current.bodyParts[0].id).toBe(extrudedPart.id);
  expect(localStorage.getItem('szm_forge_project_v1')).toBe(snapshot);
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

it('hydrates the part contract and moves one occurrence without touching its sibling', () => {
  const partContract = decodePartContract(contractFixture);
  persistProject({
    project: null, members: [], bodyParts: [], bodyJoints: [], parts: [], customMaterials: [],
    partContract,
  });
  const { result } = renderHook(useProject, { wrapper: ProjectProvider });
  expect(result.current.partContract?.occurrences).toHaveLength(2);
  const siblingBefore = result.current.partContract!.occurrences[1];
  const definitionsBefore = result.current.partContract!.definitions;

  act(() => result.current.updateOccurrenceTransform('occ-plate-left', {
    frame: 'world', unit: 'mm', translation: { x: 25, y: 5, z: 0 },
    rotation: { axis: { x: 0, y: 1, z: 0 }, angleDeg: 45 },
  }));

  const contract = result.current.partContract!;
  // Acceptance check 1: sibling placement untouched (same reference, same
  // revision) and the moved occurrence's revision incremented.
  expect(contract.occurrences[1]).toBe(siblingBefore);
  expect(contract.occurrences[1].revision).toBe(1);
  expect(contract.occurrences[1].placement.translation).toEqual({ x: 140, y: 0, z: 0 });
  expect(contract.occurrences[0].revision).toBe(2);
  expect(contract.occurrences[0].placement.translation).toEqual({ x: 25, y: 5, z: 0 });
  expect(contract.definitions).toBe(definitionsBefore);

  // The edited contract survives the project-file round trip.
  const reopened = decodeProjectFile(result.current.exportProjectFile());
  expect(reopened.partContract!.occurrences[0].revision).toBe(2);
  expect(reopened.partContract!.occurrences[1].revision).toBe(1);
  expect(reopened.partContract!.occurrences[1].placement.translation).toEqual({ x: 140, y: 0, z: 0 });
});

it('interprets legacy rows as occurrences and moves them without disturbing siblings', () => {
  persistProject({
    project: null, members: [], bodyParts: [extrudedPart, { ...extrudedPart, id: 'obj-2', name: 'Second' }],
    bodyJoints: [], parts: [], customMaterials: [],
  });
  const { result } = renderHook(useProject, { wrapper: ProjectProvider });

  const contract = result.current.partContract!;
  // Old project without unit metadata: previous (SI) interpretation preserved,
  // authored numbers copied verbatim.
  expect(contract.defaultUnit).toBe('m');
  expect(contract.occurrences.map(o => o.instanceId)).toEqual(['occ-obj-ext', 'occ-obj-2']);
  expect(contract.occurrences[0].placement.translation).toEqual(extrudedPart.position);
  const siblingOccurrence = contract.occurrences[1];
  const siblingPart = result.current.bodyParts[1];

  act(() => result.current.updateOccurrenceTransform('occ-obj-ext', {
    frame: 'world', unit: 'm', translation: { x: 9, y: 0.05, z: 0 },
  }));

  const next = result.current.partContract!;
  expect(next.occurrences[1]).toBe(siblingOccurrence);
  expect(next.occurrences[1].revision).toBe(1);
  expect(next.occurrences[0].revision).toBe(2);
  expect(next.definitions[0]).toBe(contract.definitions[0]);
  // The legacy row follows the move (it stays the row-level authority), while
  // the sibling row keeps its identity.
  expect(result.current.bodyParts[0].position).toEqual({ x: 9, y: 0.05, z: 0 });
  expect(result.current.bodyParts[1]).toBe(siblingPart);
});

it('refuses a future part contract without rewriting the stored snapshot', () => {
  const partContract = decodePartContract(contractFixture);
  const raw = JSON.stringify({
    ...JSON.parse(encodeProjectFile({
      project: null, members: [], bodyParts: [], bodyJoints: [], parts: [], customMaterials: [],
      partContract,
    })),
    partContract: { ...partContract, contractVersion: 99 },
  });
  localStorage.setItem('szm_forge_project_v1', raw);
  const { result } = renderHook(useProject, { wrapper: ProjectProvider });

  expect(result.current.partContract).toBeNull();
  expect(result.current.persistStatus.warnings.join(' ')).toMatch(/schema v99 unsupported/);
  // Hydration never rewrites a file it could not understand.
  expect(localStorage.getItem('szm_forge_project_v1')).toBe(raw);
  expect(() => result.current.updateOccurrenceTransform('occ-plate-left', {
    frame: 'world', unit: 'mm', translation: { x: 0, y: 0, z: 0 },
  })).toThrow(/no part contract/);
});

it('opens a historical v1 snapshot through the normal project API and retains a recovered gearbox study', () => {
  const { result } = renderHook(useProject, { wrapper: ProjectProvider });
  const historical = JSON.stringify({
    version: 1, savedAt: 123,
    gearboxStudy: {
      id: 'gearbox-migrated', revision: 6, inputRpm: 720, inputTorqueNm: 10,
      efficiency: 0.95, outputTeeth: 32,
    },
  });

  act(() => result.current.openProjectFile(historical));
  expect(result.current.gearboxStudy).toMatchObject({
    id: 'gearbox-migrated', revision: 6, outputTeeth: 32, inputRpm: 720,
  });
  expect(result.current.bodyParts).toEqual([]);
  const persisted = JSON.parse(localStorage.getItem('szm_forge_project_v1')!);
  expect(persisted.gearboxStudy).toMatchObject({ id: 'gearbox-migrated', revision: 6, outputTeeth: 32 });
  expect(persisted.bodyJoints).toEqual([]);
});

it('hydrates malformed historical snapshots with warnings instead of blocking app startup', () => {
  localStorage.setItem('szm_forge_project_v1', JSON.stringify({
    version: 1, savedAt: 123, bodyParts: [null],
  }));
  const { result } = renderHook(useProject, { wrapper: ProjectProvider });
  expect(result.current.bodyParts).toEqual([]);
  expect(result.current.persistStatus.restored).toBe(false);
  expect(result.current.persistStatus.warnings.join(' ')).toMatch(/bodyParts/);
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

it('does not rewrite an empty recovery snapshot on startup (empty contract is not content)', async () => {
  vi.useFakeTimers();
  try {
    const recovery = JSON.stringify({
      version: 1, savedAt: 123, project: null, members: [], bodyParts: [], bodyJoints: [],
      parts: [], customMaterials: [],
    });
    localStorage.setItem('szm_forge_project_v1', recovery);
    renderHook(useProject, { wrapper: ProjectProvider });
    await act(async () => { vi.advanceTimersByTime(2000); });
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(recovery);
  } finally {
    vi.useRealTimers();
  }
});
