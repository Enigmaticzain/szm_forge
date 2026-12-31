import UnavailablePanel from './UnavailablePanel';

export default function OverviewDashboard() {
  return (
    <UnavailablePanel
      title="ENGINEERING OVERVIEW"
      detail="Live telemetry, system health, compute usage, simulation progress, alerts, and material assessments are unavailable because no validated provider is connected. No demo measurements or solver states are shown."
      testId="overview-unavailable"
    />
  );
}
