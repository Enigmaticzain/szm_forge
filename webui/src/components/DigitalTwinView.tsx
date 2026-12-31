import UnavailablePanel from './UnavailablePanel';

export default function DigitalTwinView() {
  return (
    <UnavailablePanel
      title="DIGITAL TWIN"
      detail="No validated digital-twin or sensor stream is connected. Machine health, remaining life, degradation, synchronization, and sensor values were not generated."
      testId="digital-twin-unavailable"
    />
  );
}
