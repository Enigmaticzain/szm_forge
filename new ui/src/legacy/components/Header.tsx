interface HeaderProps {
  activeView: string;
  onViewChange: (view: string) => void;
}

const views = [
  { id: 'overview', label: 'COMMAND CENTER' },
  { id: 'stress', label: 'FEA ANALYSIS' },
  { id: 'thermal', label: 'THERMAL' },
  { id: 'electrical', label: 'ELECTRICAL' },
  { id: 'digital-twin', label: 'DIGITAL TWIN' },
  { id: 'manufacturing', label: 'MANUFACTURING' },
];

export default function Header({ activeView, onViewChange }: HeaderProps) {
  return (
    <header className="h-12 bg-forge-surface border-b border-forge-border flex items-center px-4 gap-4">
      <div className="text-[11px] font-bold text-forge-text tracking-wider">SZM FORGE</div>
      <nav className="flex items-center gap-1 flex-1 overflow-x-auto" aria-label="Legacy engineering views">
        {views.map(view => (
          <button
            key={view.id}
            onClick={() => onViewChange(view.id)}
            aria-pressed={activeView === view.id}
            className={`px-2 py-1.5 text-[9px] font-semibold tracking-wider rounded whitespace-nowrap ${
              activeView === view.id ? 'bg-forge-accent/10 text-forge-accent' : 'text-forge-text-dim'
            }`}
          >
            {view.label}
          </button>
        ))}
      </nav>
      <span className="text-[9px] font-bold text-forge-warning whitespace-nowrap">RESULTS UNAVAILABLE</span>
    </header>
  );
}
