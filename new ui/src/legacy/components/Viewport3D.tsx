import UnavailablePanel from './UnavailablePanel';

interface Viewport3DProps {
  mode: 'geometry' | 'stress' | 'thermal' | 'electrical' | 'twin' | 'manufacturing';
}

export default function Viewport3D({ mode }: Viewport3DProps) {
  return (
    <UnavailablePanel
      title={`${mode} viewport results unavailable`}
      message="No validated geometry, mesh, field, or hover measurements are available in this legacy demo viewport."
      detail="Random particles, fabricated dimensions, and random node values are disabled."
      className="bg-forge-bg"
    />
  );
}
