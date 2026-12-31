import { TreeNode, TelemetryData, SimulationResult, AIInsight, MachineUnit, TimelineEvent } from '../types';

// Compatibility exports for older views. These are empty by design: no demo
// assembly, telemetry, solver result, fleet state, or event is presented as
// user data or as a validated engineering result.
export const projectTree: TreeNode[] = [];
export const telemetryData: TelemetryData[] = [];
export const simulationResults: SimulationResult[] = [];
export const aiInsights: AIInsight[] = [];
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
