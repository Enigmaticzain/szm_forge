// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useEffect, type Dispatch, type SetStateAction } from 'react';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import type { SceneObject } from './BodyDesign/InteractivePartEditor';
import { useProject } from '../store/ProjectContext';
import { useForgeStore } from '../store/ForgeStoreContext';
import { ProjectProvider } from '../store/ProjectContext';
import { ForgeStoreProvider } from '../store/ForgeStoreContext';
import { AIChatBot } from './AIChatBot';

const cube = (id: string, size = 10, materialId: string | undefined = 'm1'): SceneObject => ({
  id, name: 'Cube', type: 'box', position: { x: 0, y: 0, z: 0 },
  size: { x: size, y: 10, z: 10 }, materialId,
});

function SeedParts({ parts }: { parts: SceneObject[] }) {
  const { setBodyParts } = useProject();
  return <SeedPartsEffect parts={parts} setBodyParts={setBodyParts} />;
}

function SeedPartsEffect({ parts, setBodyParts }: { parts: SceneObject[]; setBodyParts: Dispatch<SetStateAction<SceneObject[]>> }) {
  useEffect(() => setBodyParts(parts), [parts, setBodyParts]);
  return null;
}

function WorkspaceProbe() {
  const { workspace } = useForgeStore();
  return <div data-testid="active-workspace">{workspace}</div>;
}

function renderChat(parts: SceneObject[]) {
  return render(
    <ForgeStoreProvider>
      <ProjectProvider>
        <SeedParts parts={parts} />
        <AIChatBot />
        <WorkspaceProbe />
      </ProjectProvider>
    </ForgeStoreProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  Element.prototype.scrollIntoView = function () {};
  vi.spyOn(globalThis, 'fetch').mockResolvedValue({ ok: false } as Response);
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const askMass = async (text = 'What does this part weigh?') => {
  const input = screen.getByPlaceholderText('Ask Forge AI to analyze, optimize, or generate...');
  fireEvent.change(input, { target: { value: text } });
  fireEvent.keyDown(input, { key: 'Enter' });
};

describe('AIChatBot part facts', () => {
  it('reads the real project store locally, cites inputs, marks changed answers historical, and recalculates', async () => {
    const view = renderChat([cube('occurrence-a')]);
    await askMass();
    expect(await screen.findByText('“Cube” weighs 7.87 g. Volume: 1000 mm³. Density: 7870 kg/m³.')).toBeInTheDocument();
    expect(screen.getByText(/LOCAL CALCULATION/)).toBeInTheDocument();
    expect(screen.getByText(/Project material catalogue: AISI 1020 Steel/)).toBeInTheDocument();
    expect(screen.getByText(/Evidence revision: part-d924d2de/)).toBeInTheDocument();
    expect(globalThis.fetch).not.toHaveBeenCalled();

    view.rerender(
      <ForgeStoreProvider>
        <ProjectProvider>
          <SeedParts parts={[cube('occurrence-a', 20)]} />
          <AIChatBot />
          <WorkspaceProbe />
        </ProjectProvider>
      </ForgeStoreProvider>,
    );
    expect(await screen.findByText(/Project inputs changed or this occurrence was removed/)).toBeInTheDocument();
    fireEvent.click(screen.getByText('Recalculate with current inputs'));
    expect(await screen.findByText('“Cube” weighs 15.74 g. Volume: 2000 mm³. Density: 7870 kg/m³.')).toBeInTheDocument();
    expect(screen.getByText(/Evidence revision: part-74a64d0f/)).toBeInTheDocument();
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it('distinguishes equal-named occurrences by ID and reports the selected occurrence', async () => {
    renderChat([cube('occurrence-a'), cube('occurrence-b', 20)]);
    const picker = screen.getByRole('combobox', { name: 'Part for local mass questions' });
    expect(screen.getByRole('option', { name: 'Cube — occurrence-a' })).toBeInTheDocument();
    fireEvent.change(picker, { target: { value: 'occurrence-b' } });
    await askMass();
    expect(await screen.findByText('“Cube” weighs 15.74 g. Volume: 2000 mm³. Density: 7870 kg/m³.')).toBeInTheDocument();
    expect(screen.getByText(/Occurrence: occurrence-b/)).toBeInTheDocument();
  });

  it('marks an answer historical when its occurrence is removed and refuses recalculation', async () => {
    const view = renderChat([cube('occurrence-a')]);
    await askMass();
    expect(await screen.findByText(/LOCAL CALCULATION/)).toBeInTheDocument();
    view.rerender(
      <ForgeStoreProvider>
        <ProjectProvider>
          <SeedParts parts={[]} />
          <AIChatBot />
          <WorkspaceProbe />
        </ProjectProvider>
      </ForgeStoreProvider>,
    );
    expect(await screen.findByText(/Project inputs changed or this occurrence was removed/)).toBeInTheDocument();
    fireEvent.click(screen.getByText('Recalculate with current inputs'));
    expect(await screen.findByText(/No part is available/)).toBeInTheDocument();
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it('asks for missing density, accepts one explicit follow-up, and does not write it into the project', async () => {
    renderChat([{ ...cube('unassigned'), materialId: undefined }]);
    await askMass();
    expect(await screen.findByText(/has no known density/)).toBeInTheDocument();
    expect(screen.getByText(/LOCAL LOOKUP · DENSITY NEEDED/)).toBeInTheDocument();
    await waitFor(() => expect(localStorage.getItem('szm_forge_project_v1')).not.toBeNull());
    const savedProject = localStorage.getItem('szm_forge_project_v1');
    await askMass('7800 kg/m³');
    expect(await screen.findByText('“Cube” weighs 7.8 g. Volume: 1000 mm³. Density: 7800 kg/m³.')).toBeInTheDocument();
    expect(screen.getByText(/User-provided follow-up: 7800 kg\/m³ \(not saved\)/)).toBeInTheDocument();
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(savedProject);
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it('returns unavailable for unsupported geometry instead of a canned weight optimization response', async () => {
    renderChat([{ ...cube('custom-occurrence'), type: 'custom' }]);
    await askMass();
    expect(await screen.findByText(/supports only unmodified box and plate primitives/)).toBeInTheDocument();
    expect(screen.getByText('LOCAL RESULT · UNAVAILABLE')).toBeInTheDocument();
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it('preserves the existing general guidance and remote route for weight-optimization requests', async () => {
    renderChat([cube('occurrence-a')]);
    await askMass('Recommend a weight-saving optimization');
    expect(await screen.findByText(/The best optimization targets are usually/)).toBeInTheDocument();
    expect(globalThis.fetch).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId('part-answer-evidence')).not.toBeInTheDocument();
  });

  it('routes the user to the normal Geometry Studio workspace from the evidence card', async () => {
    renderChat([cube('occurrence-a')]);
    await askMass();
    await waitFor(() => expect(screen.getByText('Inspect in Geometry Studio')).toBeInTheDocument());
    fireEvent.click(screen.getByText('Inspect in Geometry Studio'));
    expect(screen.getByTestId('active-workspace')).toHaveTextContent('geometry');
  });
});
