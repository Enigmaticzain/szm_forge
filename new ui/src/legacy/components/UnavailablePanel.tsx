interface UnavailablePanelProps {
  title: string;
  message: string;
  detail?: string;
  className?: string;
}

/** Shared fail-closed state for the retired demo dashboard. */
export default function UnavailablePanel({ title, message, detail, className = '' }: UnavailablePanelProps) {
  return (
    <section
      className={`h-full min-h-32 flex flex-col items-center justify-center p-6 text-center bg-forge-surface ${className}`}
      role="status"
      aria-live="polite"
    >
      <div className="text-[10px] font-bold tracking-wider text-forge-warning">UNAVAILABLE</div>
      <h2 className="mt-2 text-sm font-semibold text-forge-text">{title}</h2>
      <p className="mt-2 max-w-md text-[10px] leading-relaxed text-forge-text-muted">{message}</p>
      {detail && <p className="mt-2 max-w-md text-[9px] leading-relaxed text-forge-text-dim">{detail}</p>}
    </section>
  );
}
