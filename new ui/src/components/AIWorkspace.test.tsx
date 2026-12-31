// @vitest-environment jsdom
import React from 'react';
import { fireEvent, render, screen, cleanup } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, beforeAll, describe, expect, it } from 'vitest';
import { AIWorkspace } from './AIWorkspace';
import { ForgeStoreProvider } from '../store/ForgeStoreContext';
import { BackendProvider } from '../store/BackendContext';
import { ProjectProvider } from '../store/ProjectContext';

beforeAll(() => {
  Element.prototype.scrollIntoView = function () {};
});

afterEach(() => cleanup());

function renderWithProviders(ui: React.ReactElement) {
  return render(
    <ForgeStoreProvider>
      <BackendProvider>
        <ProjectProvider>{ui}</ProjectProvider>
      </BackendProvider>
    </ForgeStoreProvider>,
  );
}

describe('AIWorkspace truthfulness', () => {
  it('uses empty project states and never presents sample turbine metrics as live', () => {
    renderWithProviders(<AIWorkspace />);

    expect(screen.getByText(/MODEL NONE/)).toBeInTheDocument();
    expect(screen.getByText(/REMOTE AI OFFLINE/)).toBeInTheDocument();
    expect(screen.queryByText('Thermal Stress Concentration Detected')).not.toBeInTheDocument();
    expect(screen.queryByText(/PREVIEW SAMPLE INSIGHTS/)).not.toBeInTheDocument();
    expect(screen.queryByText('847 MPa')).not.toBeInTheDocument();
    expect(screen.queryByText('$47.2K')).not.toBeInTheDocument();
    expect(screen.getByText(/No solved parts are available/i)).toBeInTheDocument();
  });

  it('reports passive observation unavailable instead of fabricating activity', async () => {
    renderWithProviders(<AIWorkspace />);

    fireEvent.click(screen.getByRole('button', { name: 'Start passive observation' }));
    expect(await screen.findByText(/Passive observation requires the optional Python backend/)).toBeInTheDocument();
    expect(screen.getByText('ACTIONS').parentElement).toHaveTextContent('ACTIONS —');
  });
});
