// @vitest-environment jsdom
import React from 'react';
import { readFileSync } from 'node:fs';
import { render, renderHook, screen, cleanup, act } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { buildAssemblyReportRequest, ProjectProvider, useProject } from './ProjectContext';
import { decodeProjectFile, encodeProjectFile, persistProject } from '../offline/projectPersistence';
import { contractFromSceneShapes, decodePartContract, type PartContract } from '../offline/partContract';
import * as structuralApi from '../services/structuralApi';
import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';
import contractFixture from '../../../tests/fixtures/005-part-contract.v1.json';
import familyFixture from '../../../tests/fixtures/013-family-occurrence.v1.json';
import ownedAssetFixture from '../../../docs/reports/13.003/owned_fixture.json';
import { assessSolveBindings, createAssetRefsProject, createSolveBinding, decodeAssetRecord } from '../offline/assetRefs';
import type { CustomMaterial } from '../offline/materials';

const authoredMaterial = (id: string, name: string, density: number): CustomMaterial => ({
  id, name, density, yieldStrength: 250, restitution: 0.1, color: '#4444ff', category: 'steel',
  provenance: 'authored', source: `Independent ${name} fixture`,
});
const fixtureSteel = authoredMaterial('m1', 'AISI 1020 Steel', 7870);
const fixtureAluminium = authoredMaterial('m2', 'Al 7075-T6', 2810);

function seedProjectMaterials(materials: CustomMaterial[]): void {
  localStorage.setItem('szm_forge_project_v1', encodeProjectFile({
    project: null, bodyParts: [], members: [], bodyJoints: [], parts: [], customMaterials: structuredClone(materials),
  }));
}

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

it('does not retry an interrupted write when the part contract catches up', async () => {
  vi.useFakeTimers();
  const key = 'szm_forge_project_v1';
  const box = { ...extrudedPart, id: 'one', type: 'box' as const };
  persistProject({
    project: null, members: [], bodyParts: [box], bodyJoints: [], parts: [], customMaterials: [],
  });
  const { result } = renderHook(useProject, { wrapper: ProjectProvider });
  const tick = () => act(async () => { await vi.advanceTimersByTimeAsync(500); });
  await tick();
  const original = localStorage.getItem(key);
  const write = vi.spyOn(Storage.prototype, 'setItem').mockImplementationOnce(() => {
    throw new Error('interrupted');
  });
  try {
    act(() => result.current.setBodyParts([box, { ...box, id: 'two' }]));
    await tick();
    await tick();
    await tick();
    expect(write).toHaveBeenCalledTimes(1);
    expect(result.current.persistStatus.error).toMatch(/interrupted/);
    expect(localStorage.getItem(key)).toBe(original);
    expect(result.current.partContract?.occurrences).toHaveLength(2);
    act(() => result.current.setBodyParts([box, { ...box, id: 'three' }]));
    await tick();
    await tick();
    expect(result.current.persistStatus.error).toBeNull();
    expect(decodeProjectFile(localStorage.getItem(key)!).bodyParts[1].id).toBe('three');
  } finally {
    write.mockRestore();
    vi.useRealTimers();
  }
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

it('preserves family and asset sections through open/export and resets them for new projects and presets', async () => {
  const families = JSON.parse(JSON.stringify(familyFixture));
  const record = decodeAssetRecord(ownedAssetFixture);
  const assetRefs = createAssetRefsProject(
    [{ id: record.package_id, record, receiptId: 'a'.repeat(32) }],
    [{ solveId: 'stress-1', assetId: record.package_id }],
  );
  const raw = encodeProjectFile({
    project: null, members: [], bodyParts: [], bodyJoints: [], parts: [], customMaterials: [],
    families, assetRefs,
  });
  const { result } = renderHook(useProject, { wrapper: ProjectProvider });

  act(() => result.current.openProjectFile(raw));

  const reopened = decodeProjectFile(result.current.exportProjectFile());
  expect(reopened.families).toEqual(families);
  expect(reopened.assetRefs).toEqual(assetRefs);

  const invalid = JSON.parse(raw);
  invalid.assetRefs.contractVersion += 1;
  expect(() => result.current.openProjectFile(JSON.stringify(invalid))).toThrow(/unsupported/i);
  const snapshot = localStorage.getItem('szm_forge_project_v1');
  expect(snapshot).toBeTruthy();
  for (const broken of ['duplicate', 'alias', 'occurrence', 'receipt']) {
    const brokenFile = JSON.parse(raw);
    const assets = brokenFile.assetRefs.assets;
    const ref = assets[0];
    if (broken === 'duplicate') assets.push(ref);
    if (broken === 'alias') assets.push({ ...ref, id: 'alias', occurrences: [] });
    if (broken === 'occurrence') ref.occurrences.push({ ...ref.occurrences[0], path: '/another' });
    if (broken === 'receipt') ref.receiptId = '../forged';
    expect(() => result.current.openProjectFile(JSON.stringify(brokenFile))).toThrow(/duplicate|conflicting|receiptId/i);
    const after = decodeProjectFile(result.current.exportProjectFile());
    expect(after.assetRefs).toEqual(assetRefs);
    expect(after.families).toEqual(families);
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(snapshot);
  }
  const retained = decodeProjectFile(result.current.exportProjectFile());
  expect(retained.families).toEqual(families);
  expect(retained.assetRefs).toEqual(assetRefs);

  await act(async () => result.current.newProject('Empty optional sections'));
  const cleared = decodeProjectFile(result.current.exportProjectFile());
  expect(cleared.families).toBeUndefined();
  expect(cleared.assetRefs).toBeUndefined();

  // Loading a structural preset replaces the member set too. Old family and
  // asset occurrence sections must not leak into the new project's export.
  act(() => result.current.openProjectFile(raw));
  const solver = vi.spyOn(structuralApi, 'solveStructuralBackend').mockResolvedValue({ ok: true, parts: [] });
  try {
    await act(async () => result.current.loadPreset('table', 'MAT-STEEL-STRUCT', 200));
  } finally {
    solver.mockRestore();
  }
  const preset = decodeProjectFile(result.current.exportProjectFile());
  expect(preset.families).toBeUndefined();
  expect(preset.assetRefs).toBeUndefined();
});

it('persists a receipt-bound occurrence through reopen and removes only that occurrence', () => {
  const record = decodeAssetRecord(ownedAssetFixture);
  const receiptId = 'a'.repeat(32);
  const occurrence = {
    id: 'occ-live',
    path: '/occ-live',
    prototype: 'owned-cube',
    parent: null,
    translation_m: [0.1, 0, 0] as [number, number, number],
    rotation_xyzw: [0, 0, 0, 1] as [number, number, number, number],
    scale: [1, 1, 1] as [number, number, number],
  };
  const { result } = renderHook(useProject, { wrapper: ProjectProvider });
  act(() => result.current.registerAssetOccurrence(record, receiptId, occurrence));
  expect(result.current.assetRefs?.assets[0].receiptId).toBe(receiptId);
  const saved = result.current.exportProjectFile();
  expect(decodeProjectFile(saved).assetRefs?.assets[0].occurrences[0].id).toBe('occ-live');

  act(() => result.current.openProjectFile(saved));
  expect(result.current.assetRefs?.assets[0].receiptId).toBe(receiptId);
  const beforeConflict = decodeProjectFile(result.current.exportProjectFile()).assetRefs;
  expect(() => act(() => result.current.registerAssetOccurrence(
    record,
    'b'.repeat(32),
    { ...occurrence, id: 'occ-other', path: '/occ-other' },
  ))).toThrow(/another receipt/);
  expect(decodeProjectFile(result.current.exportProjectFile()).assetRefs).toEqual(beforeConflict);

  act(() => result.current.removeAssetOccurrence('occ-live'));
  expect(result.current.assetRefs).toBeNull();
  expect(decodeProjectFile(result.current.exportProjectFile()).assetRefs).toBeUndefined();
});

const receiptId = 'b'.repeat(32);
const libraryRow = (id: string): SceneObject => ({
  id, name: id, type: 'box', lengthUnit: 'm', position: { x: 0, y: 0, z: 0 },
  size: { x: 0.01, y: 0.01, z: 0.01 },
});
const register = (project: ReturnType<typeof useProject>, id: string) =>
  project.registerAssetOccurrence(decodeAssetRecord(ownedAssetFixture), receiptId, {
    id, path: '/' + id, prototype: 'cube', parent: null, translation_m: [0, 0, 0],
    rotation_xyzw: [0, 0, 0, 1], scale: [1, 1, 1],
  });

it('commits refs-only deletion including a failed write and a subsequent intentional empty edit', () => {
  vi.useFakeTimers();
  try {
    const key = 'szm_forge_project_v1';
    const { result, unmount } = renderHook(useProject, { wrapper: ProjectProvider });
    const tick = () => act(() => { vi.advanceTimersByTime(500); });
    act(() => register(result.current, 'left'));
    tick();
    const saved = localStorage.getItem(key)!;
    expect(decodeProjectFile(saved).assetRefs).toBeDefined();
    const write = vi.spyOn(Storage.prototype, 'setItem').mockImplementationOnce(() => { throw Error('full'); });
    act(() => result.current.removeAssetOccurrence('left'));
    tick();
    write.mockRestore();
    expect(result.current.persistStatus.error).toMatch(/full/);
    expect(localStorage.getItem(key)).toBe(saved);
    act(() => register(result.current, 'right'));
    act(() => result.current.removeAssetOccurrence('right'));
    tick();
    unmount();
    expect(renderHook(useProject, { wrapper: ProjectProvider }).result.current.assetRefs).toBeNull();
    expect(decodeProjectFile(localStorage.getItem(key)!).assetRefs).toBeUndefined();
  } finally {
    vi.restoreAllMocks();
    vi.useRealTimers();
  }
});

it('tracks 100 mm, assembly rotation, delete, undo and redo without moving a sibling', () => {
  const { result } = renderHook(useProject, { wrapper: ProjectProvider });
  const rows = [libraryRow('left'), libraryRow('right')];
  act(() => {
    rows.forEach(row => register(result.current, row.id));
    result.current.setBodyParts(rows);
  });
  const placed = () => result.current.assetRefs!.assets[0].occurrences;
  const sibling = structuredClone(placed()[1]);
  act(() => result.current.setBodyParts(([a, b]) => [{ ...a, position: { x: 0.1, y: 0, z: 0 } }, b]));
  expect(placed()[0].translation_m).toEqual([0.1, 0, 0]);
  act(() => result.current.updateOccurrenceTransform('occ-left', {
    frame: 'world', unit: 'mm', translation: { x: 100, y: -20, z: 5 },
    rotation: { axis: { x: 0, y: 0, z: 2 }, angleDeg: 90 },
  }));
  const file = result.current.exportProjectFile();
  act(() => result.current.openProjectFile(file));
  const pose = placed()[0];
  expect(pose.translation_m).toEqual([0.1, -0.02, 0.005]);
  // Rz(pi/2) sends the local +X basis to +Y.
  expect(pose.rotation_xyzw[2]).toBeCloseTo(Math.SQRT1_2, 12);
  expect(pose.rotation_xyzw[3]).toBeCloseTo(Math.SQRT1_2, 12);
  expect(result.current.occurrences[0].placement.rotationDeg.z).toBeCloseTo(90, 10);
  expect(placed()[1]).toEqual(sibling);
  const previous = result.current.bodyParts;
  const removed = previous.slice(1);
  act(() => result.current.setBodyParts(removed));
  expect(placed()).toEqual([sibling]);
  act(() => result.current.setBodyParts(previous));
  expect(placed()).toEqual([pose, sibling]);
  act(() => result.current.setBodyParts(removed));
  expect(placed()).toEqual([sibling]);
});

it('resets placed library rows and dependent joints with a preset', async () => {
  const { result } = renderHook(useProject, { wrapper: ProjectProvider });
  act(() => {
    register(result.current, 'part');
    result.current.setBodyParts([libraryRow('part'), extrudedPart]);
    result.current.setBodyJoints([{ id: 'joint', type: 'glue', size: 1, partAId: 'part',
      partBId: extrudedPart.id, position: { x: 0, y: 0, z: 0 } }]);
  });
  const solver = vi.spyOn(structuralApi, 'solveStructuralBackend').mockResolvedValue({ ok: true, parts: [] });
  try {
    await act(async () => result.current.loadPreset('table', 'MAT-STEEL-STRUCT', 200));
    const saved = decodeProjectFile(result.current.exportProjectFile());
    expect(saved.bodyParts.map(row => row.id)).toEqual([extrudedPart.id]);
    expect(saved.assetRefs).toBeUndefined();
    expect(saved.bodyJoints).toEqual([]);
  } finally { solver.mockRestore(); }
});

it('keeps the last snapshot until new-project save succeeds and cancels a deleted snapshot timer', async () => {
  vi.useFakeTimers();
  try {
    const key = 'szm_forge_project_v1';
    const { result } = renderHook(useProject, { wrapper: ProjectProvider });
    act(() => register(result.current, 'first'));
    act(() => { vi.advanceTimersByTime(500); });
    const saved = localStorage.getItem(key);
    const write = vi.spyOn(Storage.prototype, 'setItem').mockImplementationOnce(() => { throw Error('full'); });
    await act(async () => result.current.newProject('Next'));
    write.mockRestore();
    expect(localStorage.getItem(key)).toBe(saved);
    expect(result.current.assetRefs).toBeTruthy();
    await act(async () => result.current.newProject('Next'));
    expect(decodeProjectFile(localStorage.getItem(key)!).project?.projectName).toBe('Next');
    act(() => result.current.clearSavedProject());
    act(() => { vi.advanceTimersByTime(500); });
    expect(localStorage.getItem(key)).toBeNull();
  } finally { vi.useRealTimers(); }
});

it('propagates only supported occurrence densities to the assembly, BOM and current service request', () => {
  const { result } = renderHook(useProject, { wrapper: ProjectProvider });
  const rows = ['one', 'two', 'missing'].map(id => ({ ...libraryRow(id), materialId: 'm1' }));
  act(() => result.current.setBodyParts(rows));
  const density = (value: number) => ({
    materialId: 'm1', temperatureC: 20,
    densityOverride: { unit: 'kg/m³' as const, value, sourceRevision: 'r1', source: 'synthetic',
      registerRevision: null, evidence: 'synthetic-estimate' as const, temperatureRangeC: [15, 25] as [number, number] },
  });
  act(() => {
    result.current.setOccurrenceMaterialOverride('occ-one', density(7850));
    result.current.setOccurrenceMaterialOverride('occ-two', density(2700));
    result.current.setOccurrenceMaterialOverride('occ-missing', { ...density(2700), temperatureC: 30 });
  });
  const before = result.current.assemblyRevision;
  act(() => result.current.setBodyParts(old => old.map(row => ({ ...row, name: 'new label' }))));
  expect(result.current.assemblyRevision).toBe(before);
  act(() => result.current.openProjectFile(result.current.exportProjectFile()));
  const masses = rows.map(row => result.current.inspect({ occurrenceId: 'body:' + row.id })!.local.massKg);
  expect(masses[0]).toBeCloseTo(0.00785, 12);
  expect(masses[1]).toBeCloseTo(0.00270, 12);
  expect(masses[2]).toBeNull();
  expect(result.current.bomRows.map(row => row.unitMassKg)).toEqual(masses);
  expect(buildAssemblyReportRequest(result.current.occurrences, () => undefined).request.item_densities)
    .toEqual([
      { index: 0, material_id: 'm1', density_kg_m3: 7850 },
      { index: 1, material_id: 'm1', density_kg_m3: 2700 },
      { index: 2, material_id: 'm1', density_kg_m3: null },
    ]);
});

it('does not reopen a marked proxy stripped of its receipt', () => {
  const { result } = renderHook(useProject, { wrapper: ProjectProvider });
  act(() => {
    register(result.current, 'placed');
    result.current.setBodyParts([{ ...libraryRow('placed'), assetReceiptId: receiptId }]);
  });
  const saved = JSON.parse(result.current.exportProjectFile());
  delete saved.assetRefs;
  expect(() => result.current.openProjectFile(JSON.stringify(saved))).toThrow(/receipt/);
  expect(result.current.assetRefs?.assets[0].receiptId).toBe(receiptId);
});

it('reconciles changed legacy geometry and cleared material before inspection, including recovery', () => {
  const record = decodeAssetRecord(ownedAssetFixture);
  record.occurrences = [{ id: 'A', path: '/A', prototype: 'cube', parent: null,
    translation_m: [0, 0, 0], rotation_xyzw: [0, 0, 0, 1], scale: [1, 1, 1] }];
  const refs = createAssetRefsProject([{ id: record.package_id, record, receiptId }]);
  const rows = [{ ...libraryRow('A'), materialId: 'm1' }];
  const contract = contractFromSceneShapes(rows);
  contract.definitions[0].material.selection = {
    materialId: 'm1', temperatureC: 20, densityOverride: {
      unit: 'kg/m³', value: 7999, source: 'Test alloy', sourceRevision: '1',
      temperatureRangeC: [0, 100], registerRevision: null, evidence: 'synthetic-estimate',
    },
  };
  const study = (current: PartContract) => ({
    occurrenceId: 'A', contract: current, solver: 'synthetic', version: '1', manifestDigest: '1'.repeat(64),
  });
  refs.solves = [createSolveBinding('s', refs.assets[0].id, refs.assets[0], study(contract))];
  const payloads = new Map(refs.solves[0].inputs.map(row =>
    [row.path, new Uint8Array(readFileSync('../' + row.path))]));
  const inspect = (project: ReturnType<typeof useProject>) => {
    const report = project.inspect({ occurrenceId: 'body:A' })!;
    const valid = assessSolveBindings(project.assetRefs!, payloads,
      new Map([['s', study(project.partContract!)]]))[0].valid;
    return [report.densityKgM3, report.local.massKg, valid];
  };
  const raw = encodeProjectFile({ project: null, bodyParts: rows, assetRefs: refs, partContract: contract,
    members: [], bodyJoints: [], parts: [], customMaterials: [] });
  const { result, unmount } = renderHook(useProject, { wrapper: ProjectProvider });
  act(() => result.current.openProjectFile(raw));
  expect(inspect(result.current)).toEqual([7999, expect.closeTo(0.007999, 10), true]);
  const edited = JSON.parse(raw);
  edited.bodyParts[0].size.x = 0.1;
  delete edited.bodyParts[0].materialId;
  const changed = JSON.stringify(edited);
  act(() => result.current.openProjectFile(changed));
  expect(inspect(result.current)).toEqual([null, null, false]);
  expect(result.current.partContract!.definitions[0].shapeRevision).toBe(2);
  unmount();
  localStorage.setItem('szm_forge_project_v1', changed);
  const restored = renderHook(useProject, { wrapper: ProjectProvider });
  expect(inspect(restored.result.current)).toEqual([null, null, false]);
  expect(decodeProjectFile(restored.result.current.exportProjectFile()).partContract!
    .definitions[0].material.revision).toBe(2);
});

it('autosaves a new material with no scene and restores it as an active project', () => {
  vi.useFakeTimers();
  try {
    const { result, unmount } = renderHook(useProject, { wrapper: ProjectProvider });
    const tick = () => act(() => { vi.advanceTimersByTime(500); });
    tick();
    expect(localStorage.getItem('szm_forge_project_v1')).toBeNull();
    act(() => result.current.addMaterial({
      name: 'Test alloy', density: 5900, yieldStrength: 32, category: 'alloy',
      color: '#444444', restitution: 0.5,
      source: 'Independent test measurement notebook', provenance: 'authored',
    }));
    tick();
    const authored = result.current.customMaterials;
    expect(authored.at(-1)?.density).toBe(5900);
    unmount();
    const reopened = renderHook(useProject, { wrapper: ProjectProvider });
    expect(reopened.result.current.customMaterials).toEqual(authored);
    expect(reopened.result.current.hasActiveDocument).toBe(true);
  } finally {
    vi.useRealTimers();
  }
});

it('distinguishes a changed authored density from an empty project', () => {
  const { result } = renderHook(useProject, { wrapper: ProjectProvider });
  const empty = JSON.parse(result.current.exportProjectFile());
  act(() => result.current.openProjectFile(JSON.stringify(empty)));
  expect(result.current.hasActiveDocument).toBe(false);
  expect(result.current.customMaterials).toEqual([]);

  empty.customMaterials.push(structuredClone(fixtureSteel));
  act(() => result.current.openProjectFile(JSON.stringify(empty)));
  expect(result.current.hasActiveDocument).toBe(true);
  empty.customMaterials[0].density += 1;
  act(() => result.current.openProjectFile(JSON.stringify(empty)));
  expect(result.current.hasActiveDocument).toBe(true);
  expect(result.current.customMaterials[0].density).toBe(7871);
});

it('invalidates only studies inheriting edited catalogue properties on the first inspection', () => {
  const ids = ['A', 'B', 'C'];
  seedProjectMaterials([fixtureSteel, fixtureAluminium]);
  const { result, unmount } = renderHook(useProject, { wrapper: ProjectProvider });
  const project = () => result.current;
  act(() => {
    ids.forEach(id => register(project(), id));
    project().setBodyParts(ids.map(id => ({
      ...libraryRow(id), assetReceiptId: receiptId, materialId: id === 'B' ? 'm2' : 'm1',
    })));
    project().setOccurrenceMaterialOverride('occ-C', {
      materialId: 'm1', temperatureC: 20, densityOverride: {
        unit: 'kg/m³', value: 2700, source: 'Synthetic', sourceRevision: '1',
        temperatureRangeC: [0, 100], registerRevision: null, evidence: 'synthetic-estimate',
      },
    });
  });
  const study = (occurrenceId: string, contract: PartContract) => ({
    occurrenceId, contract, solver: 'synthetic', version: '1', manifestDigest: 'e'.repeat(64),
  });
  const file = decodeProjectFile(project().exportProjectFile());
  const refs = file.assetRefs!;
  const ref = refs.assets[0];
  refs.solves = ids.map(id => createSolveBinding(id, ref.id, ref, study(id, project().partContract!)));
  const bytes = new Map(refs.solves[0].inputs.map(input =>
    [input.path, new Uint8Array(readFileSync('../' + input.path))]));
  const validity = (p: ReturnType<typeof useProject>) => assessSolveBindings(p.assetRefs!, bytes,
    new Map(ids.map(id => [id, study(id, p.partContract!)]))).map(item => item.valid);
  const open = () => act(() => project().openProjectFile(JSON.stringify(file)));
  const masses = () => ids.map(id => project().inspect({ occurrenceId: 'body:' + id })!.local.massKg);
  open();
  expect(validity(project())).toEqual([true, true, true]);
  expect(masses()[0]).toBeCloseTo(0.00787, 12);
  const alloy = file.customMaterials.find(row => row.id === 'm1')!;
  alloy.name = 'Display change';
  alloy.color = '#212121';
  open();
  expect(validity(project())).toEqual([true, true, true]);
  alloy.density = 3520;
  open();
  expect(masses()).toEqual([0.00352, 0.00281, 0.00270].map(kg => expect.closeTo(kg, 12)));
  expect(validity(project())).toEqual([false, true, true]);
  expect(project().partContract!.definitions.map(d => d.material.revision)).toEqual([2, 1, 2]);
  const saved = project().exportProjectFile();
  act(() => project().openProjectFile(saved));
  expect(project().partContract!.definitions[0].material.revision).toBe(2);
  unmount();
  const restored = renderHook(useProject, { wrapper: ProjectProvider });
  expect(validity(restored.result.current)).toEqual([false, true, true]);
});

it.each([0, -1])('rejects a catalogue density of %s before replacing recovery', density => {
  seedProjectMaterials([fixtureSteel]);
  const { result } = renderHook(useProject, { wrapper: ProjectProvider });
  const raw = result.current.exportProjectFile();
  act(() => result.current.openProjectFile(raw));
  const previous = localStorage.getItem('szm_forge_project_v1');
  const invalid = JSON.parse(raw);
  invalid.customMaterials[0].density = density;
  expect(() => result.current.openProjectFile(JSON.stringify(invalid))).toThrow(/customMaterials/);
  expect(localStorage.getItem('szm_forge_project_v1')).toBe(previous);
  expect(result.current.customMaterials[0].density).toBe(7870);
});
