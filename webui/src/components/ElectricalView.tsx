import UnavailablePanel from './UnavailablePanel';

export default function ElectricalView() {
  return (
    <UnavailablePanel
      title="ELECTRICAL ANALYSIS"
      detail="No validated electrical field, power-flow, or telemetry provider is connected. Circuit voltages, currents, field maps, and power distribution were not generated."
      testId="electrical-analysis-unavailable"
    />
  );
}
