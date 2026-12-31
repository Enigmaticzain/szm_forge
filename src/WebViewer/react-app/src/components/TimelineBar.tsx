import React from 'react';
import { ChevronUp } from 'lucide-react';
import { UnavailablePanel } from './UnavailablePanel';

interface Props {
  visible: boolean;
  onToggle: () => void;
}

export const TimelineBar: React.FC<Props> = ({ visible, onToggle }) => {
  if (!visible) {
    return (
      <button
        onClick={onToggle}
        className="h-6 w-full bg-forge-dark border-t border-forge-border flex items-center justify-center gap-1 text-[8px] font-mono text-forge-text-muted hover:text-forge-text-dim transition-colors"
      >
        <ChevronUp size={10} />
        SHOW TIMELINE
      </button>
    );
  }

  return (
    <div className="h-[130px] bg-forge-dark border-t border-forge-border flex flex-col">
      <div className="h-[28px] flex items-center px-3 border-b border-forge-border/50 justify-between">
        <span className="text-[9px] font-semibold tracking-widest text-forge-text-dim">ENGINEERING TIMELINE</span>
        <span className="text-[8px] font-mono text-forge-yellow">0 EVENTS • UNAVAILABLE</span>
        <button onClick={onToggle} className="p-1 text-forge-text-muted" aria-label="Hide timeline">
          <ChevronUp size={10} className="rotate-180" />
        </button>
      </div>
      <div className="flex-1">
        <UnavailablePanel
          title="NO RECORDED EVENTS"
          detail="No validated simulation, maintenance, alert, or AI event history is available. Demo events and playback positions were removed."
          testId="timeline-unavailable"
        />
      </div>
    </div>
  );
};
