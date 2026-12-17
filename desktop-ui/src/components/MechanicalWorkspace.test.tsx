// @vitest-environment jsdom
import { render, screen, cleanup } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { describe, expect, it, beforeEach, afterEach } from 'vitest';

afterEach(() => {
  cleanup();
});
import { MechanicalWorkspace } from './MechanicalWorkspace';
import { ForgeStoreProvider } from '../store/ForgeStoreContext';
import { ProjectProvider } from '../store/ProjectContext';

beforeEach(() => {
  window.matchMedia = window.matchMedia || function() {
    return {
      matches: false,
      addListener: function() {},
      removeListener: function() {},
      addEventListener: function() {},
      removeEventListener: function() {},
      dispatchEvent: function() { return false; },
    };
  };
});

describe('MechanicalWorkspace Integration', () => {
  it('renders the interactive isometric mechanical assembly viewer', () => {
    render(
      <ForgeStoreProvider>
        <ProjectProvider>
          <MechanicalWorkspace />
        </ProjectProvider>
      </ForgeStoreProvider>
    );

    expect(screen.getByRole('button', { name: 'Import scene component' })).toBeInTheDocument();
    expect(screen.getByLabelText('Output speed', { exact: true })).toHaveTextContent('240 RPM');
    expect(screen.getAllByText(/COMPOUND GEAR TRAIN/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Fig 1/i)).toBeInTheDocument();
    expect(screen.getByText('FURNITURE WORKSHOP')).toBeInTheDocument();
  });
});
