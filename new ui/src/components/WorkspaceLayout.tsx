import React, { useEffect, useState } from 'react';
import { PanelLeftClose, PanelLeftOpen, PanelRightClose, PanelRightOpen } from 'lucide-react';
import { Resizer } from './Resizer';
import { useForgeStore } from '../store/ForgeStoreContext';

interface WorkspaceLayoutProps {
  left?: React.ReactNode;
  center: React.ReactNode;
  right?: React.ReactNode;
  showLeft?: boolean;
  showRight?: boolean;
}

/** Resizable, collapsible engineering panels around a priority viewport. */
export const WorkspaceLayout: React.FC<WorkspaceLayoutProps> = ({
  left,
  center,
  right,
  showLeft = true,
  showRight = true,
}) => {
  const store = useForgeStore();
  const [leftCollapsed, setLeftCollapsed] = useState(false);
  const [rightCollapsed, setRightCollapsed] = useState(false);

  useEffect(() => {
    const compact = window.matchMedia('(max-width: 1180px)');
    const narrow = window.matchMedia('(max-width: 820px)');
    const apply = () => {
      if (compact.matches) setRightCollapsed(true);
      if (narrow.matches) setLeftCollapsed(true);
    };
    apply();
    compact.addEventListener('change', apply);
    narrow.addEventListener('change', apply);
    return () => {
      compact.removeEventListener('change', apply);
      narrow.removeEventListener('change', apply);
    };
  }, []);

  const hasLeft = showLeft && Boolean(left);
  const hasRight = showRight && Boolean(right) && store.showAIPanel;

  return (
    <div className="workspace-layout flex min-h-0 flex-1 overflow-hidden">
      {hasLeft && (
        <div className="szm-panel-rail flex w-7 flex-shrink-0 flex-col items-center border-r border-[var(--szm-border)] bg-[var(--szm-surface)] py-1">
          <button
            type="button"
            className="szm-tool-button"
            aria-label={leftCollapsed ? 'Show project panel' : 'Hide project panel'}
            aria-expanded={!leftCollapsed}
            title={leftCollapsed ? 'Show project panel' : 'Hide project panel'}
            onClick={() => setLeftCollapsed(value => !value)}
          >
            {leftCollapsed ? <PanelLeftOpen size={14} /> : <PanelLeftClose size={14} />}
          </button>
        </div>
      )}

      {hasLeft && !leftCollapsed && (
        <>
          <aside
            aria-label="Project and properties"
            className="szm-panel flex flex-shrink-0 flex-col overflow-hidden border-r border-[var(--szm-border)]"
            style={{ width: store.leftPanelWidth }}
          >
            {left}
          </aside>
          <Resizer
            onResize={delta => store.setLeftPanelWidth(prev => Math.max(220, Math.min(560, prev + delta)))}
          />
        </>
      )}

      <main className="relative min-w-0 flex-1 overflow-hidden">{center}</main>

      {hasRight && !rightCollapsed && (
        <>
          <Resizer
            onResize={delta => store.setRightPanelWidth(prev => Math.max(240, Math.min(560, prev - delta)))}
          />
          <aside
            aria-label="Analysis panel"
            className="szm-panel flex-shrink-0 overflow-hidden border-l border-[var(--szm-border)]"
            style={{ width: store.rightPanelWidth }}
          >
            {right}
          </aside>
        </>
      )}

      {hasRight && (
        <div className="szm-panel-rail flex w-7 flex-shrink-0 flex-col items-center border-l border-[var(--szm-border)] bg-[var(--szm-surface)] py-1">
          <button
            type="button"
            className="szm-tool-button"
            aria-label={rightCollapsed ? 'Show analysis panel' : 'Hide analysis panel'}
            aria-expanded={!rightCollapsed}
            title={rightCollapsed ? 'Show analysis panel' : 'Hide analysis panel'}
            onClick={() => setRightCollapsed(value => !value)}
          >
            {rightCollapsed ? <PanelRightOpen size={14} /> : <PanelRightClose size={14} />}
          </button>
        </div>
      )}
    </div>
  );
};
