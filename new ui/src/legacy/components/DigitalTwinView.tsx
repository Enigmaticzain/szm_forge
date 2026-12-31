import type { SensorData } from '../hooks/useSimulationData';
import UnavailablePanel from './UnavailablePanel';

interface DigitalTwinViewProps {
  sensors: SensorData[];
  simulationTime: number;
}

export default function DigitalTwinView(_props: DigitalTwinViewProps) {
  return (
    <UnavailablePanel
      title="Digital twin unavailable"
      message="No validated machine health, remaining-life estimate, maintenance state, or sensor mapping is available."
      detail="The legacy demo system records and random health updates were removed."
    />
  );
}
