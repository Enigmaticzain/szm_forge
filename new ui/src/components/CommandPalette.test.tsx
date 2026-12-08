// @vitest-environment jsdom
import React from 'react';
import { render, screen, fireEvent, cleanup } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { CommandPalette } from './CommandPalette';
import { ActivityRail } from './ActivityRail';
import { ForgeStoreProvider, useForgeStore } from '../store/ForgeStoreContext';
import { ThemeProvider, useTheme } from '../store/ThemeContext';
import { ProjectProvider } from '../store/ProjectContext';

afterEach(cleanup);

function Providers({ children }: { children: React.ReactNode }) {
  return (
    <ForgeStoreProvider>
      <ThemeProvider>
        <ProjectProvider>{children}</ProjectProvider>
      </ThemeProvider>
    </ForgeStoreProvider>
  );
}

describe('Workstation Pro UX (CommandPalette, ActivityRail & Ergonomic Theme)', () => {
  it('filters and executes commands via keyboard in CommandPalette', () => {
    const onRunSim = vi.fn();
    const onClose = vi.fn();
    render(
      <Providers>
        <CommandPalette
          isOpen={true}
          onClose={onClose}
          onRunSimulation={onRunSim}
          onExportUSD={() => {}}
          onOpenSettings={() => {}}
        />
      </Providers>,
    );

    const input = screen.getByPlaceholderText(/Type a command, workspace, CAD feature/i);
    fireEvent.change(input, { target: { value: 'Solve FEA' } });
    expect(screen.getByText('Solve FEA / Structural Analysis')).toBeInTheDocument();

    fireEvent.keyDown(input, { key: 'Enter' });
    expect(onClose).toHaveBeenCalledTimes(1);
    expect(onRunSim).toHaveBeenCalledTimes(1);
  });

  it('switches workspaces in 1 click from the ActivityRail', () => {
    const Readout = () => {
      const { workspace } = useForgeStore();
      return <div data-testid="ws-readout">{workspace}</div>;
    };

    render(
      <Providers>
        <ActivityRail onOpenSettings={() => {}} />
        <Readout />
      </Providers>,
    );

    expect(screen.getByTestId('ws-readout')).toHaveTextContent('engineering');
    fireEvent.click(screen.getByRole('button', { name: /CAM Toolpaths & Manufacturing/i }));
    expect(screen.getByTestId('ws-readout')).toHaveTextContent('manufacturing');
  });

  it('toggles between Workstation Slate (dark) and Precision Daylight (light)', () => {
    const SchemeReadout = () => {
      const { colorScheme } = useTheme();
      return <div data-testid="scheme">{colorScheme}</div>;
    };

    render(
      <Providers>
        <ActivityRail onOpenSettings={() => {}} />
        <SchemeReadout />
      </Providers>,
    );

    expect(screen.getByTestId('scheme')).toHaveTextContent('slate');
    fireEvent.click(screen.getByRole('button', { name: /Toggle Light\/Dark Engineering Theme/i }));
    expect(screen.getByTestId('scheme')).toHaveTextContent('daylight');
  });
});
