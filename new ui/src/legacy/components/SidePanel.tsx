import UnavailablePanel from './UnavailablePanel';

interface SidePanelProps {
  activeView: string;
}

export default function SidePanel({ activeView }: SidePanelProps) {
  return (
    <aside className="w-56 bg-forge-surface border-r border-forge-border overflow-hidden">
      <UnavailablePanel
        title="Project properties unavailable"
        message={`No validated ${activeView} properties, mesh metadata, material assessment, or simulation history are available.`}
        detail="Submitted project inputs remain owned by the project persistence layer; this legacy panel does not invent replacements."
        className="h-full"
      />
    </aside>
  );
}
