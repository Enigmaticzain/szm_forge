// @vitest-environment jsdom
import { useState } from 'react';
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ComponentDesignView } from './ComponentDesignView';
import type { SceneObject } from './InteractivePartEditor';
import type { PartEvidenceShape, PartMaterial } from './partEvidence';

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
