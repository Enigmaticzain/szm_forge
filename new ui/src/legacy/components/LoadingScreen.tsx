import { useEffect } from 'react';
import { formatUiBuild } from '../../buildInfo';

interface LoadingScreenProps {
  onComplete: () => void;
}

export default function LoadingScreen({ onComplete }: LoadingScreenProps) {
  useEffect(() => {
    const timer = window.setTimeout(onComplete, 500);
    return () => window.clearTimeout(timer);
  }, [onComplete]);

  return (
    <div className="fixed inset-0 z-[9999] flex flex-col items-center justify-center bg-forge-bg text-forge-text" role="status">
      <div className="text-2xl font-black tracking-wider">SZM FORGE</div>
      <p className="mt-3 text-[10px] text-forge-text-muted">Preparing the engineering workspace</p>
      <div className="mt-8 font-mono text-[9px] text-forge-text-dim" data-testid="legacy-ui-build-identity">
        {formatUiBuild()}
      </div>
    </div>
  );
}
