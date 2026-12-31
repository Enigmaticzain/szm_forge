// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { useEffect, useState, type Dispatch, type SetStateAction } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AIChatBot } from './AIChatBot';
import { ForgeStoreProvider } from '../store/ForgeStoreContext';
import { ProjectProvider, useProject } from '../store/ProjectContext';
import { encodeProjectFile } from '../offline/projectPersistence';
import type { CustomMaterial } from '../offline/materials';
import { useForgeStore } from '../store/ForgeStoreContext';
import type { PartAnswerPart, PartMeasurement } from '../ai/partAnswer';
import {
  buildMaterialOptions,
  buildPartEvidenceInput,
  parsePartEvidenceResponse,
  type PartEvidence,
} from './BodyDesign/partEvidence';

/**
 * The same occurrence authored in metres and in millimetres. Both are the
 * 10 × 10 × 10 mm solid; the explicitly authored project fixture stores
 * 7870 kg/m³, so each must weigh 7.87 g.
 */
const metreCube: PartAnswerPart = {
  id: 'cube-m', name: 'Cube', type: 'box',
  position: { x: 0, y: 0, z: 0 }, size: { x: 0.01, y: 0.01, z: 0.01 },
  lengthUnit: 'm', materialId: 'm1',
};

const millimetreCube: PartAnswerPart = {
  ...metreCube,
  id: 'cube-mm',
  size: { x: 10, y: 10, z: 10 },
  lengthUnit: 'mm',
};

function SeedParts({ parts }: { parts: PartAnswerPart[] }) {
  return <SeedPartsEffect parts={parts} />;
}

const projectMaterials: CustomMaterial[] = [{
  id: 'm1', name: 'Fixture project steel', density: 7870, yieldStrength: 295,
  restitution: 0.1, color: '#4444ff', category: 'steel',
  provenance: 'authored', source: 'Independent chat fixture',
}];

function SeedPartsEffect({ parts }: { parts: PartAnswerPart[] }) {
  const { setBodyParts } = useProject();
  useEffect(() => {
    setBodyParts(parts);
  }, [parts, setBodyParts]);
  return null;
}

function WorkspaceProbe() {
  const { workspace } = useForgeStore();
  return <div data-testid="active-workspace">{workspace}</div>;
}

type SetParts = Dispatch<SetStateAction<PartAnswerPart[]>>;

function Harness({
  initial,
  measurement,
  expose,
}: {
  initial: PartAnswerPart[];
  measurement?: PartMeasurement | null;
  expose?: { current: SetParts | null };
}) {
  const [parts, setParts] = useState<PartAnswerPart[]>(initial);
  if (expose) expose.current = setParts;
  return (
    <ForgeStoreProvider>
      <ProjectProvider>
        <SeedParts parts={parts} />
        <AIChatBot measurement={measurement} />
        <WorkspaceProbe />
      </ProjectProvider>
    </ForgeStoreProvider>
  );
}

function renderChat(initial: PartAnswerPart[], measurement: PartMeasurement | null = null) {
  const expose: { current: SetParts | null } = { current: null };
  const view = render(<Harness initial={initial} measurement={measurement} expose={expose} />);
  return { view, setParts: (parts: PartAnswerPart[]) => act(() => expose.current?.(parts)) };
}

beforeEach(() => {
  localStorage.clear();
  // Hydrate an explicitly authored project material through the real codec.
  // Scene rows are then installed by the harness, including custom-mesh cases
  // that the portable project codec deliberately does not accept.
  localStorage.setItem('szm_forge_project_v1', encodeProjectFile({
    project: null, bodyParts: [], members: [], bodyJoints: [], parts: [],
    customMaterials: projectMaterials,
  }));
  Element.prototype.scrollIntoView = function scrollIntoView() {};
  vi.spyOn(globalThis, 'fetch').mockResolvedValue({ ok: false } as Response);
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const ask = async (text = 'What does this part weigh?') => {
  const input = screen.getByPlaceholderText('Ask Forge AI to analyze, optimize, or generate...');
  fireEvent.change(input, { target: { value: text } });
  fireEvent.keyDown(input, { key: 'Enter' });
};

const evidenceCard = () => screen.getByTestId('part-answer-evidence');

/** The service's published exact reply for this occurrence. */
function readyEvidence(part: PartAnswerPart, volumeMm3: number, density = 7870): PartEvidence {
  const input = buildPartEvidenceInput(part, buildMaterialOptions(projectMaterials));
  if (!input) throw new Error('fixture input missing');
  const evidence = parsePartEvidenceResponse(input, {
    volume_mm3: volumeMm3,
    mass_kg: volumeMm3 * density * 1e-9,
    density_kg_m3: density,
    measurement_method: 'OpenCascade_GProp',
    geometry_representation: 'exact_brep',
    units: { length: 'mm', volume: 'mm^3', mass: 'kg', density: 'kg/m^3' },
  }, 200);
  if (evidence.status !== 'ready') throw new Error(`fixture evidence not ready: ${evidence.status}`);
  return evidence;
}

describe('10.004 · AIChatBot cites the live part measurement', () => {
  it('uses the default inspector adapter and explicitly selected project density for the live answer', async () => {
    vi.mocked(globalThis.fetch).mockResolvedValueOnce(new Response(JSON.stringify({
      volume_mm3: 1000, mass_kg: 0.00787, density_kg_m3: 7870,
      measurement_method: 'OpenCascade_GProp',
      geometry_representation: 'exact_brep',
      units: { length: 'mm', volume: 'mm^3', mass: 'kg', density: 'kg/m^3' },
    }), { status: 200 }));
    render(<Harness initial={[metreCube]} />);
    await ask();
    expect(await screen.findByText(/“Cube” has an estimated mass of 7.87 g/)).toBeInTheDocument();
    expect(globalThis.fetch).toHaveBeenCalledExactlyOnceWith('/api/cad/mass-properties', expect.objectContaining({
      method: 'POST',
      body: JSON.stringify({ spec: { kind: 'box', length: 10, width: 10, height: 10 }, density_kg_m3: 7870 }),
    }));
    expect(evidenceCard()).toHaveTextContent('OpenCascade GProp B-Rep measurement');
  });

  it('does not quote mass from a temperature-unqualified bundled reference', async () => {
    render(<Harness initial={[{ ...metreCube, materialId: 'MAT-STEEL-STRUCT' }]} />);
    await ask();
    expect(await screen.findByText(/has no stored density/)).toBeInTheDocument();
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it('answers a metre-authored cube from the project store and cites units, method, density source and revision', async () => {
    renderChat([metreCube]);
    await ask();

    expect(await screen.findByText('“Cube” has an estimated mass of 7.87 g (user-authored project density; review required). Volume: 1000 mm³. Density: 7870 kg/m³.')).toBeInTheDocument();
    const card = evidenceCard();
    expect(within(card).getByText('LOCAL CALCULATION')).toBeInTheDocument();
    expect(within(card).getByText('CURRENT')).toBeInTheDocument();
    expect(within(card).getByText(/Dimensions: 10 × 10 × 10 mm \(authored m\)/)).toBeInTheDocument();
    expect(within(card).getByText('Occurrence: cube-m')).toBeInTheDocument();
    expect(within(card).getByText(/Method: Local analytic box volume × stored density/)).toBeInTheDocument();
    expect(within(card).getByText(/Independent chat fixture/)).toBeInTheDocument();
    expect(within(card).getByText('AUTHORED PROJECT MATERIAL — ASSUMPTION')).toBeInTheDocument();
    expect(within(card).getByText(/Evidence revision: part-[\da-f]{8}/)).toBeInTheDocument();
    expect(within(card).getByText(/part revision: [\da-f]{8}/)).toBeInTheDocument();
    expect(globalThis.fetch).not.toHaveBeenCalled();

    fireEvent.click(within(card).getByText('Inspect in Geometry Studio'));
    expect(screen.getByTestId('active-workspace')).toHaveTextContent('geometry');
  });

  it('resolves 0.01 m and 10 mm to the same mass while keeping distinct occurrences and authored units', async () => {
    renderChat([metreCube, millimetreCube]);
    expect(screen.getByText('UNIT: m')).toBeInTheDocument();

    const picker = screen.getByRole('combobox', { name: 'Part for local mass questions' });
    expect(screen.getByRole('option', { name: 'Cube — cube-m' })).toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'Cube — cube-mm' })).toBeInTheDocument();

    await ask();
    expect(await screen.findByText('“Cube” has an estimated mass of 7.87 g (user-authored project density; review required). Volume: 1000 mm³. Density: 7870 kg/m³.')).toBeInTheDocument();
    expect(within(evidenceCard()).getByText(/Evidence revision: part-[\da-f]{8}/).textContent)
      .toMatch(/part-[\da-f]{8}/);
    const metreRevision = within(evidenceCard()).getByText(/Evidence revision:/).textContent;

    fireEvent.change(picker, { target: { value: 'cube-mm' } });
    expect(screen.getByText('UNIT: mm')).toBeInTheDocument();
    await ask();

    await waitFor(() => expect(screen.getAllByTestId('part-answer-evidence')).toHaveLength(2));
    const cards = screen.getAllByTestId('part-answer-evidence');
    expect(cards[1]).toHaveTextContent('Occurrence: cube-mm');
    expect(cards[1]).toHaveTextContent(/authored mm/);
    expect(within(cards[1]).getByText('LOCAL CALCULATION')).toBeInTheDocument();
    expect(cards[1]).not.toHaveTextContent('HISTORICAL');
    // A different authored unit is a different input revision even at the same mass.
    expect(within(cards[1]).getByText(/Evidence revision:/).textContent).not.toBe(metreRevision);
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it('marks the answer historical when one side is edited, then recalculates from the current inputs', async () => {
    const { setParts } = renderChat([metreCube]);
    await ask();
    expect(await screen.findByText(/LOCAL CALCULATION/)).toBeInTheDocument();

    setParts([{ ...metreCube, size: { x: 0.02, y: 0.01, z: 0.01 } }]);

    expect(await screen.findByText(/Project inputs changed or this occurrence was removed/)).toBeInTheDocument();
    expect(within(evidenceCard()).getByText('HISTORICAL')).toBeInTheDocument();

    fireEvent.click(within(evidenceCard()).getByText('Recalculate with current inputs'));

    expect(await screen.findByText('“Cube” has an estimated mass of 15.74 g (user-authored project density; review required). Volume: 2000 mm³. Density: 7870 kg/m³.')).toBeInTheDocument();
    const latest = screen.getAllByTestId('part-answer-evidence').at(-1) as HTMLElement;
    expect(within(latest).getByText('CURRENT')).toBeInTheDocument();
    expect(latest).toHaveTextContent('Dimensions: 20 × 10 × 10 mm');
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it('reports unavailable instead of a mass when the occurrence was removed', async () => {
    const { setParts } = renderChat([metreCube]);
    await ask();
    expect(await screen.findByText(/LOCAL CALCULATION/)).toBeInTheDocument();

    setParts([]);
    expect(await screen.findByText(/Project inputs changed or this occurrence was removed/)).toBeInTheDocument();

    fireEvent.click(within(evidenceCard()).getByText('Recalculate with current inputs'));
    expect(await screen.findByText(/No part is available/)).toBeInTheDocument();
    const latest = screen.getAllByTestId('part-answer-evidence').at(-1) as HTMLElement;
    expect(within(latest).getByText('LOCAL RESULT · UNAVAILABLE')).toBeInTheDocument();
    expect(latest).not.toHaveTextContent('weighs');
    expect(screen.getAllByTestId('part-answer-evidence')).toHaveLength(2);
  });

  it('asks for a missing density, accepts one explicit follow-up, and never writes it into the project', async () => {
    renderChat([{ ...millimetreCube, materialId: undefined }]);
    await ask();

    expect(await screen.findByText(/has no stored density/)).toBeInTheDocument();
    expect(within(evidenceCard()).getByText('LOCAL LOOKUP · DENSITY NEEDED')).toBeInTheDocument();
    await waitFor(() => expect(localStorage.getItem('szm_forge_project_v1')).not.toBeNull());
    const saved = localStorage.getItem('szm_forge_project_v1');

    await ask('7800 kg/m³');

    expect(await screen.findByText('“Cube” has an estimated mass of 7.8 g (explicit user assumption; not stored in the project). Volume: 1000 mm³. Density: 7800 kg/m³.')).toBeInTheDocument();
    const cards = screen.getAllByTestId('part-answer-evidence');
    expect(within(cards[1]).getByText('EXPLICIT ASSUMPTION — not stored')).toBeInTheDocument();
    expect(within(cards[1]).getByText(/User-provided follow-up: 7800 kg\/m³ \(not saved\)/)).toBeInTheDocument();
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(saved);
    expect(saved).not.toMatch(/7800/);
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it('refuses to answer an untagged occurrence and never guesses millimetres', async () => {
    renderChat([{ ...millimetreCube, lengthUnit: undefined, unit: undefined }]);
    expect(screen.getByText('UNIT NOT RECORDED')).toBeInTheDocument();

    await ask();

    expect(await screen.findByText(/Length unit unknown or not recorded/)).toBeInTheDocument();
    expect(within(evidenceCard()).getByText('LOCAL RESULT · UNAVAILABLE')).toBeInTheDocument();
    expect(screen.queryByText(/weighs/)).not.toBeInTheDocument();
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it('refuses a custom mesh instead of using its bounding box as a solid', async () => {
    renderChat([{ ...millimetreCube, customGeometry: {} as never }]);
    await ask();

    expect(await screen.findByText(/custom mesh/i)).toBeInTheDocument();
    expect(within(evidenceCard()).getByText('LOCAL RESULT · UNAVAILABLE')).toBeInTheDocument();
    expect(screen.queryByText(/weighs/)).not.toBeInTheDocument();
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it('drops a late measurement for the previous occurrence and keeps only the current answer', async () => {
    const pending = new Map<string, (value: PartEvidence | null) => void>();
    const measurement: PartMeasurement = occurrenceId => new Promise(resolve => {
      pending.set(occurrenceId, resolve);
    });

    renderChat([metreCube, millimetreCube], measurement);
    await ask();
    await waitFor(() => expect(pending.has('cube-m')).toBe(true));

    const picker = screen.getByRole('combobox', { name: 'Part for local mass questions' });
    fireEvent.change(picker, { target: { value: 'cube-mm' } });
    await ask();
    await waitFor(() => expect(pending.has('cube-mm')).toBe(true));

    await act(async () => {
      pending.get('cube-mm')?.(readyEvidence(millimetreCube, 1000));
    });
    expect(await screen.findByText('“Cube” has an estimated mass of 7.87 g (live CAD geometry + user-authored density; review required). Volume: 1000 mm³. Density: 7870 kg/m³.')).toBeInTheDocument();
    const firstCard = evidenceCard();
    expect(firstCard).toHaveTextContent('Occurrence: cube-mm');
    expect(within(firstCard).getByText(/Method: OpenCascade GProp B-Rep measurement/)).toBeInTheDocument();
    expect(within(firstCard).getByText('CURRENT')).toBeInTheDocument();

    // The metre request resolves last; its identity was superseded, so it disappears.
    await act(async () => {
      pending.get('cube-m')?.(readyEvidence(metreCube, 1000));
    });
    await waitFor(() => expect(screen.getAllByTestId('part-answer-evidence')).toHaveLength(1));
    expect(screen.queryByText('Occurrence: cube-m')).not.toBeInTheDocument();
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it('reports remote reasoning unavailable instead of inventing optimization guidance', async () => {
    renderChat([metreCube]);
    await ask('Recommend a weight-saving optimization');

    expect(await screen.findByText(/Remote AI reasoning is unavailable in offline mode/)).toBeInTheDocument();
    expect(globalThis.fetch).not.toHaveBeenCalled();
    expect(screen.queryByTestId('part-answer-evidence')).not.toBeInTheDocument();
  });
});
