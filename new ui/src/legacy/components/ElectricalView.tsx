import UnavailablePanel from './UnavailablePanel';

export default function ElectricalView() {
  return (
    <UnavailablePanel
      title="Electrical analysis unavailable"
      message="No validated circuit solution, voltage, current, or power-flow result is available."
      detail="The legacy animated circuit and its hard-coded electrical values are not presented as analysis results."
    />
  );
}
