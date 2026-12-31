import React, { useState } from 'react';
import { UnavailablePanel } from './UnavailablePanel';

type PanelTab = 'results' | 'telemetry' | 'ai' | 'solver';

const tabLabels: { id: PanelTab; label: string }[] = [
  { id: 'results', label: 'RESULTS' },
  { id: 'telemetry', label: 'TELEMETRY' },
  { id: 'ai', label: 'AI' },
  { id: 'solver', label: 'SOLVER' },
];

const unavailableText: Record<PanelTab, { title: string; detail: string }> = {
  results: {
    title: 'SIMULATION RESULTS',
    detail: 'No validated simulation result is available. Stress, deformation, thermal, fatigue, convergence, and mesh-quality values were not generated.',
  },
  telemetry: {
    title: 'TELEMETRY',
    detail: 'No sensor stream is connected. Telemetry values, trends, and histories are unavailable rather than synthetic samples.',
  },
  ai: {
    title: 'REMOTE AI',
    detail: 'Remote AI is unavailable: no validated reasoning provider is configured. No AI insight, recommendation, prediction, or numeric confidence was generated.',
  },
  solver: {
    title: 'SOLVER',
    detail: 'No solver run is connected. Iterations, residuals, convergence, resource usage, and mesh statistics are unavailable.',
  },
};

export const AnalysisPanel: React.FC = () => {
  const [activeTab, setActiveTab] = useState<PanelTab>('results');
  const current = unavailableText[activeTab];

  return (
    <div className="h-full flex flex-col bg-forge-panel border-l border-forge-border">
      <div className="px-3 py-2.5 border-b border-forge-border">
        <span className="text-[10px] font-semibold tracking-widest text-forge-text-dim">ANALYSIS ENGINE</span>
      </div>
      <div className="flex border-b border-forge-border">
        {tabLabels.map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`flex-1 py-2 text-[9px] font-semibold tracking-wider border-b-2 ${
              activeTab === tab.id
                ? 'text-forge-accent border-forge-accent bg-forge-accent/5'
                : 'text-forge-text-muted border-transparent'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>
      <div className="flex-1 overflow-y-auto">
        <UnavailablePanel title={current.title} detail={current.detail} testId={`analysis-${activeTab}-unavailable`} />
      </div>
    </div>
  );
};
