import React from 'react';
import { Bell, X } from 'lucide-react';

interface Props {
  isOpen: boolean;
  onClose: () => void;
}

export const NotificationCenter: React.FC<Props> = ({ isOpen, onClose }) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[100] flex justify-end" role="dialog" aria-label="Notifications">
      <div className="absolute inset-0 bg-black/50" onClick={onClose} />
      <div className="relative w-[420px] h-full bg-forge-panel border-l border-forge-border flex flex-col">
        <div className="h-[56px] border-b border-forge-border px-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Bell size={16} className="text-forge-accent" />
            <span className="text-[12px] font-bold tracking-widest text-forge-text">NOTIFICATIONS</span>
          </div>
          <button onClick={onClose} aria-label="Close notifications" className="p-1.5 text-forge-text-muted">
            <X size={14} />
          </button>
        </div>
        <div className="flex-1 flex items-center justify-center p-6 text-center">
          <p className="text-[10px] leading-relaxed text-forge-text-muted" role="status">
            No validated project notifications are available. Demo solver, thermal, fleet, and material events were removed.
          </p>
        </div>
      </div>
    </div>
  );
};
