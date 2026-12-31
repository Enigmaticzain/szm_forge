import React from 'react';

/** Remote AI has no validated provider; never synthesize agents or insights. */
export const AIWorkspace: React.FC = () => (
  <div className="h-full flex flex-col items-center justify-center bg-forge-black p-6 text-center">
    <div className="mb-3 text-[12px] font-bold tracking-widest text-forge-purple">
      REMOTE AI UNAVAILABLE
    </div>
    <p className="max-w-md text-[11px] leading-relaxed text-forge-text-muted">
      No validated reasoning provider is configured. No AI agents, optimization
      runs, predictions, recommendations, or confidence scores were generated.
      Deterministic engineering tools remain available separately.
    </p>
  </div>
);
