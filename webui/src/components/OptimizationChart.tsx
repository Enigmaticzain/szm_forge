interface OptimizationChartProps {
  /** Retained for caller compatibility; unvalidated generations are never plotted. */
  generations?: { gen: number; fitness: number; diversity: number }[];
}

export default function OptimizationChart(_props: OptimizationChartProps) {
  return (
    <div className="glass-panel rounded-lg p-3 h-full flex flex-col">
      <div className="flex items-center gap-2 mb-2">
        <div className="w-1.5 h-1.5 rounded-full bg-forge-purple" />
        <span className="text-[9px] font-bold text-forge-text tracking-wider">AI OPTIMIZATION</span>
      </div>
      <p className="text-[10px] leading-relaxed text-forge-text-muted">
        Remote AI optimization is unavailable. No evolution generations, fitness scores, or diversity scores were generated.
      </p>
    </div>
  );
}
