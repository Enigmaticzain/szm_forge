import React, { useState, useEffect } from 'react';
import { Hexagon } from 'lucide-react';

interface Props {
  onComplete: () => void;
}

const bootMessages = [
  'Initializing SZM Forge interface...',
  'Loading workspace styles...',
  'Preparing the viewport...',
  'Checking capability status...',
  'Interface ready.',
];

export const LoadingScreen: React.FC<Props> = ({ onComplete }) => {
  const [progress, setProgress] = useState(0);
  const [opacity, setOpacity] = useState(1);

  useEffect(() => {
    const interval = setInterval(() => {
      setProgress(prev => {
        const next = prev + 2;
        if (next >= 100) {
          clearInterval(interval);
          setTimeout(() => {
            setOpacity(0);
            setTimeout(onComplete, 500);
          }, 400);
          return 100;
        }
        return next;
      });
    }, 60);
    return () => clearInterval(interval);
  }, [onComplete]);

  const messageIndex = Math.min(Math.floor((progress / 100) * bootMessages.length), bootMessages.length - 1);

  return (
    <div
      className="fixed inset-0 z-[9999] bg-forge-black flex flex-col items-center justify-center transition-opacity duration-500"
      style={{ opacity }}
      role="status"
    >
      <Hexagon size={64} className="text-forge-accent mb-8" strokeWidth={1.5} />
      <h1 className="text-2xl font-bold tracking-[0.4em] text-forge-accent mb-1">SZM FORGE</h1>
      <p className="text-[10px] tracking-[0.3em] text-forge-text-muted font-mono mb-8">
        INDUSTRIAL ENGINEERING INTELLIGENCE PLATFORM
      </p>
      <div className="w-80 mb-4">
        <div className="w-full h-[2px] bg-forge-surface rounded-full overflow-hidden">
          <div
            className="h-full bg-forge-accent rounded-full transition-all duration-100"
            style={{ width: `${Math.min(progress, 100)}%` }}
          />
        </div>
      </div>
      <p className="text-[9px] font-mono text-forge-accent/70 tracking-wider">{bootMessages[messageIndex]}</p>
      <p className="text-[11px] font-mono text-forge-text-muted mt-2">{Math.min(progress, 100)}%</p>
    </div>
  );
};
