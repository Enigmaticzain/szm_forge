import React from 'react';
import { ViewportRenderMode } from '../types';
import { UnavailablePanel } from './UnavailablePanel';

interface Props {
  renderMode: ViewportRenderMode;
}

export const SimulationWorkspace: React.FC<Props> = () => (
  <div className="h-full flex flex-col bg-forge-black">
    <div className="h-[48px] border-b border-forge-border bg-forge-dark px-4 flex items-center gap-3 flex-shrink-0">
      <span className="text-[10px] font-bold tracking-widest text-forge-cyan">SIMULATION ENGINE</span>
      <button
        disabled
        className="ml-auto px-3 py-1 rounded text-[9px] font-mono text-forge-text-muted border border-forge-border cursor-not-allowed"
      >
        SOLVE UNAVAILABLE
      </button>
    </div>
    <div className="flex-1">
      <UnavailablePanel
        title="NO VALIDATED SOLVER RUN"
        detail="The demo boundary conditions, mesh settings, convergence trace, residuals, wall time, and converged status were removed. Connect a validated solver service to submit a project-specific run."
        testId="simulation-workspace-unavailable"
      />
    </div>
  </div>
);
