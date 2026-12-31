import { TreeNode, TelemetryData, SimulationResult, MachineUnit, TimelineEvent } from '../types';

// This module is retained as a compatibility boundary for older views. It must
// not seed a project with an invented assembly, simulations, fleet, or results.
export const projectTree: TreeNode[] = [];
export const telemetryData: TelemetryData[] = [];
export const simulationResults: SimulationResult[] = [];
export const machineFleet: MachineUnit[] = [];
export const timelineEvents: TimelineEvent[] = [];

export const solverMetrics = {
  status: 'unavailable' as const,
  detail: 'No validated solver run is connected; all solver and mesh metrics are unavailable.',
  iterations: null,
  convergence: null,
  residual: null,
  wallTime: null,
  cpuCores: null,
  gpuUtil: null,
  memUsage: null,
  meshNodes: null,
  meshElements: null,
  dofs: null,
};
