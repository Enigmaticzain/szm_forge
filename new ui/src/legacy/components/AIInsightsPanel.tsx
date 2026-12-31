export default function AIInsightsPanel() {
  return (
    <div className="h-full flex flex-col bg-forge-surface overflow-hidden" data-testid="ai-insights-unavailable">
      <div className="px-3 py-2 border-b border-forge-border flex items-center justify-between">
        <span className="text-[10px] font-bold text-forge-text tracking-wider">AI INTELLIGENCE</span>
        <span className="text-[8px] text-forge-warning font-mono">UNAVAILABLE</span>
      </div>
      <div className="flex-1 overflow-y-auto p-3" role="status">
        <p className="text-[10px] font-semibold text-forge-text">Remote AI reasoning is unavailable</p>
        <p className="mt-2 text-[9px] leading-relaxed text-forge-text-muted">
          No validated project answer, derived fact, recommendation, or numeric confidence is available.
          Deterministic local calculations remain separate and are not presented as AI insights.
        </p>
      </div>
    </div>
  );
}
