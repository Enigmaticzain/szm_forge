import UnavailablePanel from './UnavailablePanel';

interface StressLegendProps {
  mode: string;
}

export default function StressLegend({ mode }: StressLegendProps) {
  return (
    <UnavailablePanel
      title={`${mode === 'thermal' ? 'Thermal' : 'Stress'} field unavailable`}
      message="No validated field extrema, units, color scale, or safety factor are available."
      detail="A legend is withheld rather than assigning invented engineering limits."
      className="min-h-40"
    />
  );
}
