import type { SensorData } from '../hooks/useSimulationData';
import UnavailablePanel from './UnavailablePanel';

interface OverviewDashboardProps {
  sensors: SensorData[];
  simulationTime: number;
}

export default function OverviewDashboard(_props: OverviewDashboardProps) {
  return (
    <UnavailablePanel
      title="Engineering overview unavailable"
      message="No telemetry stream, simulation result, system-health measurement, or material assessment is available."
      detail="Demo sensors, random resource usage, synthetic alerts, and default material properties are not rendered."
    />
  );
}
