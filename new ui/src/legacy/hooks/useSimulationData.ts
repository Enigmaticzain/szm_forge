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

/**
 * Compatibility hook for the retired demo dashboard.
 *
 * No telemetry, stress, thermal, or solver values are generated here. A real
 * integration can supply validated data through a separate data source; an
 * empty result is intentionally indistinguishable from an unavailable run.
 */
export function useSimulationData() {
  const sensors: SensorData[] = [];
  const stressField: StressNode[] = [];
  const thermalField: ThermalNode[] = [];

  return {
    sensors,
    stressField,
    thermalField,
    simulationTime: 0,
    status: 'unavailable' as const,
  };
}

export function useOptimizationData() {
  // Remote AI optimization has no validated provider. Never synthesize an
  // evolution history to make the dashboard look active.
  const generations: { gen: number; fitness: number; diversity: number }[] = [];
  return { generations, status: 'unavailable' as const };
}
