import React from 'react';

interface Props {
  title: string;
  detail: string;
  testId?: string;
}

export const UnavailablePanel: React.FC<Props> = ({ title, detail, testId }) => (
  <div className="h-full flex flex-col bg-forge-panel" data-testid={testId} role="status">
    <div className="px-3 py-2.5 border-b border-forge-border flex items-center justify-between">
      <span className="text-[10px] font-semibold tracking-widest text-forge-text-dim">{title}</span>
      <span className="text-[9px] font-mono text-forge-yellow">UNAVAILABLE</span>
    </div>
    <div className="flex-1 flex items-center justify-center p-4">
      <p className="max-w-md text-center text-[10px] leading-relaxed text-forge-text-muted">{detail}</p>
    </div>
  </div>
);
