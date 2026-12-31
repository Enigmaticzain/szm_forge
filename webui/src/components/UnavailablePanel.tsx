interface UnavailablePanelProps {
  title: string;
  detail: string;
  testId?: string;
}

/** A fail-closed empty state; it never substitutes demo measurements. */
export default function UnavailablePanel({ title, detail, testId }: UnavailablePanelProps) {
  return (
    <div
      className="h-full flex flex-col bg-forge-surface overflow-hidden"
      data-testid={testId}
      role="status"
    >
      <div className="px-3 py-2 border-b border-forge-border flex items-center justify-between">
        <span className="text-[10px] font-bold text-forge-text tracking-wider">{title}</span>
        <span className="text-[8px] text-forge-warning font-mono">UNAVAILABLE</span>
      </div>
      <div className="flex-1 flex items-center justify-center p-4">
        <p className="max-w-md text-center text-[10px] leading-relaxed text-forge-text-muted">{detail}</p>
      </div>
    </div>
  );
}
