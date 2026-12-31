import type { SensorData } from '../hooks/useSimulationData';
import UnavailablePanel from './UnavailablePanel';

interface TelemetryPanelProps {
  sensors: SensorData[];
}

export default function TelemetryPanel({ sensors }: TelemetryPanelProps) {
  if (sensors.length > 0) {
    return (
      <div className="h-full flex flex-col bg-forge-surface overflow-hidden">
        <div className="px-3 py-2 border-b border-forge-border text-[10px] font-bold text-forge-text">
          RECEIVED TELEMETRY
        </div>
        <div className="flex-1 overflow-y-auto p-3 space-y-2">
          {sensors.map(sensor => (
            <div key={sensor.id} className="glass-panel rounded-lg p-3" data-testid="received-telemetry-channel">
              <div className="text-[9px] uppercase text-forge-text-muted">{sensor.name}</div>
              <div className="mt-1 text-sm font-mono text-forge-text">
                {sensor.value} {sensor.unit}
              </div>
              <div className="mt-1 text-[8px] text-forge-text-dim">
                Source status: {sensor.status}. No additional limits or safety verdict are inferred.
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <UnavailablePanel
      title="Telemetry unavailable"
      message="No connected telemetry samples were supplied. Demo and randomly generated sensor channels are disabled."
    />
  );
}
