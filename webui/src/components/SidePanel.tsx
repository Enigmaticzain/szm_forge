interface SidePanelProps {
  activeView: string;
}

export default function SidePanel({ activeView }: SidePanelProps) {
  return (
    <aside className="w-56 bg-forge-surface border-r border-forge-border flex flex-col overflow-hidden">
      <div className="px-3 py-2 border-b border-forge-border text-[9px] font-bold text-forge-text tracking-wider">
        {activeView.replace(/-/g, ' ').toUpperCase()}
      </div>
      <div className="flex-1 flex items-center justify-center p-4" role="status">
        <p className="text-[9px] leading-relaxed text-forge-text-muted">
          No validated component properties, render-layer measurements, solver configuration, mesh quality, or simulation history is available for this view. Demo values were removed.
        </p>
      </div>
      <div className="border-t border-forge-border p-3 text-[8px] font-mono text-forge-yellow">
        ENGINEERING DATA: UNAVAILABLE
      </div>
    </aside>
  );
}
