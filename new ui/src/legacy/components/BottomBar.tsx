import UnavailablePanel from './UnavailablePanel';

interface BottomBarProps {
  simulationTime: number;
}

export default function BottomBar(_props: BottomBarProps) {
  return (
    <UnavailablePanel
      title="Simulation timeline unavailable"
      message="No validated load steps, convergence history, residual values, or engineering telemetry are available."
      detail="Playback and metric controls do not manufacture a solver run."
      className="h-36 min-h-36"
    />
  );
}
