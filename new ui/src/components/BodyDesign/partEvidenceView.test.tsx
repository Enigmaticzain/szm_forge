// @vitest-environment jsdom
import { useState } from 'react';
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ComponentDesignView } from './ComponentDesignView';
import { MaterialSelectionView } from './MaterialSelectionView';
import type { SceneObject } from './InteractivePartEditor';
import { buildPartEvidenceInput, type PartEvidenceShape, type PartMaterial } from './partEvidence';

import { ProjectProvider, useProject } from '../../store/ProjectContext';
import { contractFromSceneShapes } from '../../offline/partContract';
import { encodeProjectFile } from '../../offline/projectPersistence';
import type { CustomMaterial } from '../../offline/materials';
import { createAssetRefsProject, decodeAssetRecord } from '../../offline/assetRefs';
import fixture from '../../../../docs/reports/13.003/owned_fixture.json';

vi.mock('../ViewportThree', () => ({ ViewportThree: () => null }));
vi.mock('./InteractivePartEditor', () => ({
  InteractivePartEditor: ({ objects, onSelect }: { objects: SceneObject[]; onSelect: (id: string | null) => void }) => (
    <div data-testid="viewport">
      {objects.map(part => <button key={part.id} onClick={() => onSelect(part.id)}>Pick {part.name}</button>)}
      <button onClick={() => onSelect(null)}>Clear selection</button>
    </div>
  ),
}));

const steel: PartMaterial = {
  id: 'fixture-steel', name: 'Fixture steel', density: 7800,
  source: 'Independent fixture catalogue', provenance: 'authored',
};
const projectSteel: CustomMaterial = {
  id: steel.id, name: steel.name, density: 7800, source: 'Independent fixture catalogue', provenance: 'authored',
  yieldStrength: 250, restitution: 0.1, color: '#4444ff', category: 'steel',
};
const projectAluminium: CustomMaterial = {
  id: 'al', name: 'Aluminium', density: 2700, yieldStrength: 276, restitution: 0.3,
  color: '#bbbbbb', category: 'alu', provenance: 'authored', source: 'Independent aluminium fixture',
};
const bomMaterials: CustomMaterial[] = [
  { id: 'm1', name: 'AISI 1020 Steel', density: 7870, yieldStrength: 295, restitution: 0.1,
    color: '#4444ff', category: 'steel', provenance: 'authored', source: 'Independent BOM steel fixture' },
  { id: 'm2', name: 'Al 7075-T6', density: 2810, yieldStrength: 503, restitution: 0.3,
    color: '#aaaaaa', category: 'alu', provenance: 'authored', source: 'Independent BOM aluminium fixture' },
];
const cube = (overrides: Partial<PartEvidenceShape> = {}): PartEvidenceShape => ({
  id: 'A', name: 'Cube A', type: 'box', lengthUnit: 'mm', revision: 1,
  position: { x: 0, y: 0, z: 0 }, size: { x: 10, y: 10, z: 10 }, materialId: steel.id,
  ...overrides,
});

function response(volume = 1000, mass = 0.0078) {
  return new Response(JSON.stringify({
    kernel: 'opencascade', geometry_representation: 'exact_brep', measurement_method: 'OpenCascade_GProp',
    units: { length: 'mm', volume: 'mm^3', mass: 'kg', density: 'kg/m^3' },
    volume_mm3: volume, mass_kg: mass, density_kg_m3: 7800,
  }), { status: 200, headers: { 'Content-Type': 'application/json' } });
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(yes => { resolve = yes; });
  return { promise, resolve };
}

function Editor({ initial, fetcher }: { initial: PartEvidenceShape[]; fetcher: typeof fetch }) {
  const [parts, setParts] = useState<SceneObject[]>(initial as SceneObject[]);
  return <>
    <ComponentDesignView parts={parts} setParts={setParts} materials={[steel]} evidenceFetcher={fetcher} />
    <output data-testid="stored">{JSON.stringify(parts)}</output>
  </>;
}

function evidence() { return screen.getByRole('region', { name: 'Part evidence' }); }
function dimension(label: string) { return screen.getByText(label, { exact: true }).parentElement!.querySelector('input')!; }

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe('selection inspector part evidence', () => {
  it('selects an existing solid, announces 1000 mm³ and 7.8 g, and updates to 15.6 g on an edit', async () => {
    const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response()).mockResolvedValueOnce(response(2000, 0.0156));
    render(<Editor initial={[cube()]} fetcher={fetcher} />);
    fireEvent.click(screen.getByRole('button', { name: 'Pick Cube A' }));
    expect(await within(evidence()).findByText('7.8 g')).toBeInTheDocument();
    expect(within(evidence()).getByText('1000 mm³')).toBeInTheDocument();
    expect(within(evidence()).getByText('7.8 g')).toHaveAttribute('title', 'CAD API: 0.0078 kg');
    expect(within(evidence()).getByText(/7800 kg\/m³/)).toBeInTheDocument();
    expect(within(evidence()).getByText(/Independent fixture catalogue/)).toBeInTheDocument();
    expect(within(evidence()).getByText(/OpenCascade_GProp/)).toBeInTheDocument();
    expect(within(evidence()).getByText(/Geometry measured .*authored density/)).toBeInTheDocument();
    expect(dimension('WIDTH (X)').valueAsNumber).toBe(10);
    fireEvent.change(dimension('WIDTH (X)'), { target: { value: '20' } });
    expect(within(evidence()).queryByText('7.8 g')).not.toBeInTheDocument();
    expect(await within(evidence()).findByText('15.6 g')).toBeInTheDocument();
    expect(within(evidence()).getByText('2000 mm³')).toBeInTheDocument();
    expect(JSON.parse(fetcher.mock.calls[1][1]!.body as string).spec).toEqual({ kind: 'box', length: 20, width: 10, height: 10 });
  });

  it('immediately hides A on B selection and ignores A delivered last', async () => {
    const a = deferred<Response>();
    const b = deferred<Response>();
    const fetcher = vi.fn<typeof fetch>().mockReturnValueOnce(a.promise).mockReturnValueOnce(b.promise);
    render(<Editor initial={[cube(), cube({ id: 'B', name: 'Cube B', revision: 2 })]} fetcher={fetcher} />);
    fireEvent.click(screen.getByRole('button', { name: 'Pick Cube A' }));
    fireEvent.click(screen.getByRole('button', { name: 'Pick Cube B' }));
    await act(async () => { b.resolve(response(2000, 0.0156)); });
    expect(await within(evidence()).findByText('15.6 g')).toBeInTheDocument();
    await act(async () => { a.resolve(response()); });
    expect(within(evidence()).queryByText('7.8 g')).not.toBeInTheDocument();
    expect(within(evidence()).getByText('15.6 g')).toBeInTheDocument();
  });

  it('lets the user assign and clear material without persisting evidence', async () => {
    const fetcher = vi.fn<typeof fetch>()
      .mockResolvedValueOnce(new Response(JSON.stringify({ geometry_representation: 'exact_brep', measurement_method: 'OpenCascade_GProp', volume_mm3: 1000 }), { status: 200 }))
      .mockResolvedValueOnce(response());
    render(<Editor initial={[cube({ materialId: undefined })]} fetcher={fetcher} />);
    fireEvent.click(screen.getByRole('button', { name: 'Pick Cube A' }));
    expect(await within(evidence()).findByText(/select a material/i)).toBeInTheDocument();
    expect(within(evidence()).queryByText('7.8 g')).not.toBeInTheDocument();
    fireEvent.change(within(evidence()).getByRole('combobox', { name: 'Material' }), { target: { value: steel.id } });
    expect(await within(evidence()).findByText('7.8 g')).toBeInTheDocument();
    expect(JSON.parse(screen.getByTestId('stored').textContent!)[0].materialId).toBe(steel.id);
    expect(screen.getByTestId('stored').textContent).not.toContain('massG');
    expect(screen.getByTestId('stored').textContent).not.toContain('fingerprint');
    fireEvent.change(within(evidence()).getByRole('combobox', { name: 'Material' }), { target: { value: '' } });
    expect(within(evidence()).queryByText('7.8 g')).not.toBeInTheDocument();
  });

  it('shows explicit failure states for a sheet, unknown unit and offline service', async () => {
    const fetcher = vi.fn<typeof fetch>().mockRejectedValue(new TypeError('offline'));
    render(<Editor initial={[cube({ id: 'sheet', name: 'Sheet', type: 'custom' }), cube({ id: 'legacy', name: 'Legacy', lengthUnit: undefined }), cube({ id: 'offline', name: 'Offline' })]} fetcher={fetcher} />);
    fireEvent.click(screen.getByRole('button', { name: 'Pick Sheet' }));
    expect(within(evidence()).getByText(/unsupported/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Pick Legacy' }));
    expect(within(evidence()).getByText(/unit.*unknown|unit.*not recorded/i)).toBeInTheDocument();
    expect(within(evidence()).getByRole('combobox', { name: 'Authored length unit' })).toBeInTheDocument();
    expect(fetcher).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Pick Offline' }));
    expect(await within(evidence()).findByText(/CAD service unavailable/i)).toBeInTheDocument();
    expect(within(evidence()).queryByText('7.8 g')).not.toBeInTheDocument();
  });
});

it('discards inherited evidence immediately and resets a draft across material and row changes', () => {
  const parts = [cube(), cube({ id: 'B', name: 'Cube B' })] as SceneObject[];
  const partContract = contractFromSceneShapes(parts);
  partContract.definitions[0].material.selection = {
    materialId: steel.id, temperatureC: 20, densityOverride: {
      unit: 'kg/m³', value: 7999, source: 'Previous test alloy', sourceRevision: '1',
      temperatureRangeC: [0, 100], registerRevision: null, evidence: 'synthetic-estimate',
    },
  };
  const file = encodeProjectFile({ bodyParts: parts, partContract, project: null,
    members: [], bodyJoints: [], parts: [], customMaterials: [projectSteel, projectAluminium] });
  localStorage.setItem('szm_forge_project_v1', file);
  const fetcher = vi.fn<typeof fetch>(() => new Promise(() => {}));
  function View() {
    const project = useProject();
    return <ComponentDesignView parts={project.bodyParts} setParts={project.setBodyParts}
      materials={[projectSteel, projectAluminium]} evidenceFetcher={fetcher} />;
  }
  try {
    render(<ProjectProvider><View /></ProjectProvider>);
    const pick = (name: string) => fireEvent.click(screen.getByRole('button', { name }));
    pick('Pick Cube A');
    expect(evidence()).toHaveTextContent('7999 kg/m³');
    const field = () => screen.getByRole('spinbutton', { name: 'Density', hidden: true });
    fireEvent.change(field(), { target: { value: '7998' } });
    fireEvent.change(screen.getByLabelText('Material'), { target: { value: 'al' } });
    expect(evidence()).toHaveTextContent('2700 kg/m³');
    expect(field()).toHaveValue(null);
    fireEvent.change(field(), { target: { value: '2800' } });
    pick('Pick Cube B');
    expect(field()).toHaveValue(null);
  } finally { localStorage.clear(); }
});

it('uses the active project catalogue name for explicit occurrence evidence', () => {
  const input = buildPartEvidenceInput(cube({
    materialSelection: {
      materialId: steel.id,
      temperatureC: 20,
      densityOverride: {
        value: 7999, unit: 'kg/m³', source: 'Occurrence fixture', sourceRevision: 'r1',
        registerRevision: null, temperatureRangeC: [0, 100], evidence: 'synthetic-estimate',
      },
    },
  }), [steel]);

  expect(input?.density.materialName).toBe('Fixture steel');
});

function renderPlacedEditor(parts: SceneObject[], partContract?: ReturnType<typeof contractFromSceneShapes>) {
  const receiptId = 'd'.repeat(32);
  const record = decodeAssetRecord(fixture);
  record.occurrences = parts.map(({ id }) => ({
    id, path: '/' + id, prototype: 'cube', parent: null,
    translation_m: [0, 0, 0], rotation_xyzw: [0, 0, 0, 1], scale: [1, 1, 1],
  }));
  const assetRefs = createAssetRefsProject([{ id: record.package_id, record, receiptId }]);
  const file = encodeProjectFile({ bodyParts: parts, assetRefs, partContract, project: null,
    members: [], bodyJoints: [], parts: [], customMaterials: [] });
  localStorage.setItem('szm_forge_project_v1', file);
  const fetcher = vi.fn<typeof fetch>(() => new Promise(() => {}));
  function View() {
    const project = useProject();
    return <>
      <ComponentDesignView parts={project.bodyParts} setParts={project.setBodyParts}
        materials={[steel]} evidenceFetcher={fetcher} />
      <output data-testid="saved">{project.exportProjectFile()}</output>
    </>;
  }
  render(<ProjectProvider><View /></ProjectProvider>);
  return () => JSON.parse(screen.getByTestId('saved').textContent!);
}

it('edits, undoes and redoes a staged pose through the visible controls', () => {
  try {
    const saved = renderPlacedEditor([cube() as SceneObject]);
    const pose = () => saved().assetRefs.assets[0].occurrences[0];
    fireEvent.click(screen.getByRole('button', { name: 'Pick Cube A' }));
    fireEvent.change(screen.getByLabelText('POS X'), { target: { value: '100' } });
    fireEvent.change(screen.getByLabelText('Rotation (degrees)'), { target: { value: '90' } });
    expect(pose().translation_m).toEqual([0.1, 0, 0]);
    expect(pose().rotation_xyzw[2]).toBeCloseTo(Math.SQRT1_2, 12);
    fireEvent.click(screen.getByTitle('Undo'));
    expect(pose().rotation_xyzw).toEqual([0, 0, 0, 1]);
    fireEvent.click(screen.getByTitle('Redo'));
    expect(pose().rotation_xyzw[3]).toBeCloseTo(Math.SQRT1_2, 12);
  } finally { localStorage.clear(); }
});

it('preserves a sibling density edit across duplicate, undo and redo', () => {
  try {
    const saved = renderPlacedEditor([cube(), cube({ id: 'B', name: 'Cube B' })] as SceneObject[]);
    const sibling = () => saved().partContract.occurrences.find(
      (row: { instanceId: string }) => row.instanceId === 'occ-B');
    fireEvent.click(screen.getByRole('button', { name: 'Pick Cube A' }));
    fireEvent.click(screen.getByText('DUPLICATE SHAPE'));
    const duplicate = saved().bodyParts[2];
    fireEvent.click(screen.getByTitle('Undo'));
    expect(saved().bodyParts).toHaveLength(2);
    fireEvent.click(screen.getByRole('button', { name: 'Pick Cube B' }));
    const form = screen.getByLabelText('Density').closest('form')!;
    const fields = { Density: '7999', Source: 'test', 'Source revision': 'r1',
      'Temperature °C': '20', 'Minimum °C': '10', 'Maximum °C': '35' };
    for (const [name, value] of Object.entries(fields)) {
      fireEvent.change(within(form).getByLabelText(name), { target: { value } });
    }
    fireEvent.submit(form);
    const edited = sibling();
    expect(edited.materialOverride.densityOverride.value).toBe(7999);
    fireEvent.click(screen.getByTitle('Redo'));
    expect(saved().bodyParts[2]).toEqual(duplicate);
    expect(saved().assetRefs.assets[0].occurrences[2].id).toBe(duplicate.id);
    expect(sibling()).toEqual(edited);
  } finally { localStorage.clear(); }
});

it('keeps unequal volumes separate and shows effective assignments in the material BOM', () => {
  let project!: ReturnType<typeof useProject>;
  const View = () => {
    project = useProject();
    return <MaterialSelectionView />;
  };
  localStorage.clear();
  localStorage.setItem('szm_forge_project_v1', encodeProjectFile({
    project: null, bodyParts: [], members: [], bodyJoints: [], parts: [], customMaterials: bomMaterials,
  }));
  try {
    render(<ProjectProvider><View /></ProjectProvider>);
    act(() => project.setBodyParts([
      cube({ materialId: 'm1' }),
      cube({ id: 'B', name: 'Long box', materialId: 'm1', size: { x: 20, y: 10, z: 10 } }),
    ] as SceneObject[]));
    const label = () => within(screen.getByRole('region', { name: 'Material BOM' }))
      .getByText('Long box').parentElement!;
    expect(project.bomRows.reduce((sum, row) => sum + row.totalMassKg!, 0)).toBeCloseTo(0.02361, 12);
    expect(label()).toHaveTextContent('AISI 1020 Steel');
    act(() => project.setOccurrenceMaterialOverride('occ-B', {
      materialId: 'm2', temperatureC: 20, densityOverride: {
        value: 2800, unit: 'kg/m³', source: 'Synthetic', sourceRevision: '1',
        temperatureRangeC: [0, 50], registerRevision: null, evidence: 'synthetic-estimate',
      },
    }));
    act(() => project.openProjectFile(project.exportProjectFile()));
    expect(label()).toHaveTextContent('Al 7075-T6');
    expect(project.inspect({ occurrenceId: 'body:B' })!.local.massKg).toBeCloseTo(0.00560, 12);
    act(() => project.setOccurrenceMaterialOverride('occ-B', null));
    expect(label()).toHaveTextContent('Unassigned');
    expect(project.inspect({ occurrenceId: 'body:B' })!.local.massKg).toBeNull();
  } finally { localStorage.clear(); }
});

it.each(['override', 'cleared', 'definition'] as const)(
  'duplicates the effective %s selection through undo and redo', mode => {
    const parts = [cube() as SceneObject];
    const contract = contractFromSceneShapes(parts);
    const material = {
      materialId: steel.id, temperatureC: 20, densityOverride: {
        unit: 'kg/m³' as const, value: 7999, source: 'Test alloy', sourceRevision: 'r1',
        temperatureRangeC: [0, 100] as [number, number], registerRevision: null, evidence: 'synthetic-estimate' as const,
      },
    };
    const expected = mode === 'cleared' ? null : material;
    if (mode === 'definition') contract.definitions[0].material.selection = material;
    else contract.occurrences[0].materialOverride = expected;
    try {
      const saved = renderPlacedEditor(parts, contract);
      const source = saved().partContract.occurrences[0];
      fireEvent.click(screen.getByRole('button', { name: 'Pick Cube A' }));
      fireEvent.click(screen.getByText('DUPLICATE SHAPE'));
      const verifyCopy = () => {
        const snapshot = saved();
        const [original, copy] = snapshot.partContract.occurrences;
        expect(original).toEqual(source);
        expect(copy.materialOverride).toEqual(expected);
        expect(copy.instanceId).toBe('occ-' + snapshot.bodyParts[1].id);
        expect(snapshot.assetRefs.assets[0].occurrences[1].id).toBe(snapshot.bodyParts[1].id);
      };
      verifyCopy();
      fireEvent.click(screen.getByTitle('Undo'));
      expect(saved().partContract.occurrences).toEqual([source]);
      fireEvent.click(screen.getByTitle('Redo'));
      verifyCopy();
    } finally { localStorage.clear(); }
  },
);
