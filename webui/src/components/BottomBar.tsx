import UnavailablePanel from './UnavailablePanel';

export default function BottomBar() {
  return (
    <UnavailablePanel
      title="SIMULATION TIMELINE"
      detail="Simulation time, playback, load steps, solver metrics, and telemetry events are unavailable without a validated run. Playback controls and synthetic result traces were removed."
      testId="simulation-timeline-unavailable"
    />
  );
}
