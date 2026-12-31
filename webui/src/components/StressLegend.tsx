interface StressLegendProps {
  mode: string;
}

export default function StressLegend({ mode }: StressLegendProps) {
  const thermal = mode === 'thermal';
  return (
    <div className="glass-panel rounded-lg p-3 w-[180px]" role="status">
      <div className="text-[8px] font-bold text-forge-warning tracking-wider mb-2">
        {thermal ? 'THERMAL MAP' : 'STRESS MAP'} — LOCAL ESTIMATE
      </div>
      <div
        className="h-3 w-full rounded"
        style={{
          background: thermal
            ? 'linear-gradient(90deg,#0044ff,#00ccaa,#ffcc00,#ff3300)'
            : 'linear-gradient(90deg,#003366,#00cc66,#ffaa00,#ff3300)',
        }}
      />
      <div className="mt-2 flex justify-between text-[8px] text-forge-text-muted">
        <span>LOWER</span><span>HIGHER</span>
      </div>
      <p className="mt-2 text-[8px] leading-relaxed text-forge-text-muted">
        No validated field maximum, minimum, safety factor, or certification is supplied. Values come only from the local approximate solver when one is run.
      </p>
    </div>
  );
}
