export interface TelemetryPoint {
  time: number;
  value: number;
  label?: string;
}

export interface SensorData {
  id: string;
  name: string;
  value: number;
  unit: string;
  min: number;
  max: number;
  status: 'normal' | 'warning' | 'critical';
  history: TelemetryPoint[];
}

export interface StressNode {
  x: number;
  y: number;
  vonMises: number;
  principal: number;
  strain: number;
  displacement: number;
}

export interface ThermalNode {
  x: number;
  y: number;
  temperature: number;
  heatFlux: number;
}

export interface ElectricalNode {
  x: number;
  y: number;
  voltage: number;
  current: number;
  power: number;
  phase: number;
}

export const SIMULATION_DATA_UNAVAILABLE =
  'Simulation telemetry is unavailable: no validated solver or sensor stream is connected.';

/**
 * Expose simulation data only when a real provider supplies it.
 *
 * The previous hook generated random sensor histories, stress/thermal/electrical
 * fields, and a simulated clock. Those values looked like engineering results
 * but had no measurement or solver behind them. Empty arrays and a null clock
 * are the explicit unavailable contract; deterministic CAD/FEA services are
 * separate and are not replaced by this hook.
 */
export function useSimulationData() {
  const sensors: SensorData[] = [];
  const stressField: StressNode[] = [];
  const thermalField: ThermalNode[] = [];
  const electricalField: ElectricalNode[] = [];

  return {
    sensors,
    stressField,
    thermalField,
    electricalField,
    simulationTime: null as number | null,
    status: 'unavailable' as const,
    detail: SIMULATION_DATA_UNAVAILABLE,
  };
}

export function useOptimizationData() {
  // Do not manufacture an evolution history or fitness/diversity scores.
  return {
    generations: [] as { gen: number; fitness: number; diversity: number }[],
    status: 'unavailable' as const,
    detail: 'Remote AI optimization is unavailable: no validated reasoning provider is configured.',
  };
}
