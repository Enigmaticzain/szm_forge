// @vitest-environment jsdom
import React, { useState } from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { ProjectProvider, useProject } from '../../store/ProjectContext';
import { SessionEventProvider } from '../../store/SessionEventContext';
import { SketchEditor } from './SketchEditor';

const Harness: React.FC = () => {
  const { exportProjectFile, openProjectFile, newProject } = useProject();
  const [saved, setSaved] = useState('');
  return (
    <>
      <SketchEditor />
      <button onClick={() => setSaved(exportProjectFile())}>Save project file</button>
      <button onClick={() => void newProject('Empty control')}>New project</button>
      <button onClick={() => openProjectFile(saved)} disabled={!saved}>Reopen project file</button>
      <output data-testid="saved-project">{saved}</output>
    </>
  );
};

const wrapper: React.FC<React.PropsWithChildren> = ({ children }) => (
  <ProjectProvider>
    <SessionEventProvider>{children}</SessionEventProvider>
  </ProjectProvider>
);

beforeEach(() => localStorage.clear());
afterEach(() => localStorage.clear());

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
});
