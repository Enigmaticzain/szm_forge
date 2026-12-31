import React, { useEffect } from 'react';
import { formatUiBuild } from '../buildInfo';
import { BrandMark } from './ui/BrandMark';

interface Props {
  onComplete: () => void;
}

/** A short mount transition, not a simulation of solver or network activity. */
export const LoadingScreen: React.FC<Props> = ({ onComplete }) => {
  useEffect(() => {
    const timer = window.setTimeout(onComplete, 500);
    return () => window.clearTimeout(timer);
  }, [onComplete]);

  return (
    <div className="fixed inset-0 z-[9999] flex flex-col items-center justify-center bg-[var(--szm-bg)] text-[var(--szm-text)]" role="status" aria-live="polite">
      <BrandMark size={38} showWordmark={false} />
      <h1 className="mt-5 text-[20px] font-semibold tracking-[0.08em]">SZM Forge</h1>
      <p className="mt-2 text-[11px] text-[var(--szm-text-muted)]">Preparing the engineering workspace</p>
      <div className="mt-8 border-t border-[var(--szm-border)] pt-3 font-mono text-[10px] text-[var(--szm-text-muted)]" data-testid="ui-build-identity">{formatUiBuild()}</div>
    </div>
  );
};
