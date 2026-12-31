// @vitest-environment jsdom
import React, { useState } from 'react';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { ProjectProvider, useProject } from '../../store/ProjectContext';
import { SessionEventProvider } from '../../store/SessionEventContext';
import { SketchEditor } from './SketchEditor';
import { addConstraint, createPlateSketch } from '../../offline/sketchModel';

const Harness: React.FC = () => {
  const { exportProjectFile, openProjectFile, newProject, bodyParts } = useProject();
  const [saved, setSaved] = useState('');
  return (
    <>
      <SketchEditor />
      <button onClick={() => setSaved(exportProjectFile())}>Save project file</button>
      <button onClick={() => void newProject('Empty control')}>New project</button>
      <button onClick={() => openProjectFile(saved)} disabled={!saved}>Reopen project file</button>
      <output data-testid="saved-project">{saved}</output>
      <output data-testid="scene-parts">{JSON.stringify(bodyParts.map(({ id, lengthUnit, size }) => ({ id, lengthUnit, size })))}</output>
    </>
  );
};

const wrapper: React.FC<React.PropsWithChildren> = ({ children }) => (
  <ProjectProvider>
    <SessionEventProvider>{children}</SessionEventProvider>
  </ProjectProvider>
);

beforeEach(() => localStorage.clear());
afterEach(() => {
  cleanup();
  localStorage.clear();
});

describe('desktop sketch editor plate workflow', () => {
  it('edits a 100×60 mm plate, keeps height, rejects conflict and reopens the edited project', async () => {
    render(<Harness />, { wrapper });

    fireEvent.click(screen.getByRole('button', { name: /PLATE 100 × 60 mm/i }));
    expect(await screen.findByTestId('sketch-profile')).toHaveTextContent('100.0 × 60.0 mm');

    fireEvent.click(screen.getByRole('button', { name: '100.0' }));
    fireEvent.change(screen.getByRole('spinbutton', { name: 'width value (mm)' }), {
      target: { value: '120' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Set' }));
    expect(await screen.findByTestId('sketch-profile')).toHaveTextContent('120.0 × 60.0 mm');

    fireEvent.click(screen.getByRole('button', { name: /Add conflicting width/ }));
    expect(await screen.findByText(/Original valid sketch remains usable/)).toBeTruthy();
    expect(screen.getByTestId('sketch-profile')).toHaveTextContent('120.0 × 60.0 mm');

    fireEvent.click(screen.getByRole('button', { name: 'Save project file' }));
    await waitFor(() => {
      const saved = JSON.parse(screen.getByTestId('saved-project').textContent ?? '{}');
      expect(saved.sketch.constraints.find((constraint: { id: string }) => constraint.id === 'dim_width').value)
        .toBe(120);
    });
    fireEvent.click(screen.getByRole('button', { name: 'New project' }));
    await waitFor(() => expect(screen.queryByTestId('sketch-profile')).toBeNull());

    fireEvent.click(screen.getByRole('button', { name: 'Reopen project file' }));
    expect(await screen.findByTestId('sketch-profile')).toHaveTextContent('120.0 × 60.0 mm');
    expect(screen.getByTestId('sketch-units').textContent).toBe('Units: mm');
  }, 20000);

  it('keeps imported contradictory coordinates intact and refuses to create a solid', async () => {
    const sketch = createPlateSketch();
    addConstraint(sketch, 'distance', ['p2', 'p1'], { value: 100, id: 'width_copy' });
    addConstraint(sketch, 'distance', ['p1', 'p2'], { value: 120, id: 'width_conflict' });
    const LoadFixture = () => {
      const { openProjectFile } = useProject();
      return <button onClick={() => openProjectFile(JSON.stringify({ version: 1, savedAt: 0, sketch }))}>
        Load conflict
      </button>;
    };
    render(<><Harness /><LoadFixture /></>, { wrapper });
    fireEvent.click(screen.getByRole('button', { name: 'Load conflict' }));
    expect(await screen.findByText(/Resolve conflicting sketch constraints/)).toBeTruthy();
    expect(screen.getByText('Duplicate constraint width_copy')).toBeVisible();
    expect(screen.queryByText('Duplicate constraint width_conflict')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'SOLVE SKETCH' }));
    fireEvent.click(screen.getByRole('button', { name: 'EXTRUDE' }));
    expect(await screen.findByText(/Check the sketch constraints/)).toBeTruthy();
    expect(screen.getByTestId('scene-parts').textContent).toBe('[]');
    fireEvent.click(screen.getByRole('button', { name: 'Save project file' }));
    const saved = JSON.parse(screen.getByTestId('saved-project').textContent ?? '{}');
    expect(saved.sketch.parameters).toEqual(sketch.parameters);
    expect(saved.sketch.constraints).toEqual(sketch.constraints);
  });

  it('shows a duplicate by ID when the editor mounts on an already open project', async () => {
    const sketch = createPlateSketch();
    addConstraint(sketch, 'distance', ['p2', 'p1'], { value: 100, id: 'width_copy' });
    const OpenThenMount = () => {
      const { openProjectFile, sketch: active } = useProject();
      if (active) return <Harness />;
      return <button onClick={() => openProjectFile(JSON.stringify({ version: 1, savedAt: 0, sketch }))}>
        Open plate
      </button>;
    };
    render(<OpenThenMount />, { wrapper });
    fireEvent.click(screen.getByRole('button', { name: 'Open plate' }));
    expect(await screen.findByText('Duplicate constraint width_copy')).toBeVisible();
    expect(screen.queryByText(/Resolve conflicting sketch constraints/)).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'EXTRUDE' }));
    expect(await screen.findByText('Created: Sketch Extrusion 1')).toBeTruthy();
  });

  it('extrudes a 6 mm plate, saves metre geometry and restores it from the project file', async () => {
    render(<Harness />, { wrapper });

    fireEvent.click(screen.getByRole('button', { name: /PLATE 100 × 60 mm/i }));
    expect(await screen.findByTestId('sketch-profile')).toHaveTextContent('100.0 × 60.0 mm');
    fireEvent.change(screen.getByRole('spinbutton', { name: 'Extrusion depth (mm)' }), {
      target: { value: '6' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'EXTRUDE' }));
    expect(await screen.findByText('Volume: 36000.0 mm³')).toBeTruthy();
    expect(screen.getByText('Created: Sketch Extrusion 1')).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: 'Save project file' }));
    const readSavedProject = () => JSON.parse(screen.getByTestId('saved-project').textContent ?? '{}');
    await waitFor(() => expect(readSavedProject().bodyParts).toHaveLength(1));
    const savedPart = readSavedProject().bodyParts[0];
    expect(savedPart.name).toBe('Sketch Extrusion 1');
    expect(savedPart.lengthUnit).toBe('m');
    expect(savedPart.size.x).toBeCloseTo(0.1, 6);
    expect(savedPart.size.y).toBeCloseTo(0.06, 6);
    expect(savedPart.size.z).toBeCloseTo(0.006, 6);
    expect(savedPart.customGeometryJson).toBeDefined();

    fireEvent.click(screen.getByRole('button', { name: 'New project' }));
    await waitFor(() => expect(screen.getByTestId('scene-parts').textContent).toBe('[]'));
    fireEvent.click(screen.getByRole('button', { name: 'Reopen project file' }));
    await waitFor(() => {
      const parts = JSON.parse(screen.getByTestId('scene-parts').textContent ?? '[]');
      expect(parts).toEqual([{
        id: savedPart.id,
        lengthUnit: 'm',
        size: savedPart.size,
      }]);
    });
  }, 30000);
});
