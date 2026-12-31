import React from 'react';
import { WorkspaceMode, ViewportRenderMode } from '../types';
import {
  Box, Cpu, Layers, Factory, Brain, Radio,
  Settings, Eye, Grid3x3, Maximize2,
  Thermometer, Activity, Zap, Bell, Hexagon,
} from 'lucide-react';

interface Props {
  workspace: WorkspaceMode;
  setWorkspace: (m: WorkspaceMode) => void;
  renderMode: ViewportRenderMode;
  setRenderMode: (m: ViewportRenderMode) => void;
  // Legacy props are optional so older callers can migrate without manufacturing
  // a solver progress value or a notification count.
  solverProgress?: number | null;
  simulationRunning?: boolean;
  onOpenNotifications?: () => void;
  onOpenSettings?: () => void;
  notificationCount?: number;
}

const workspaceTabs: { id: WorkspaceMode; label: string; icon: React.ReactNode }[] = [
  { id: 'engineering', label: 'ENGINEERING', icon: <Box size={13} /> },
  { id: 'simulation', label: 'SIMULATION', icon: <Cpu size={13} /> },
  { id: 'digital-twin', label: 'DIGITAL TWIN', icon: <Layers size={13} /> },
  { id: 'manufacturing', label: 'MANUFACTURING', icon: <Factory size={13} /> },
  { id: 'ai-assistant', label: 'AI ENGINE', icon: <Brain size={13} /> },
  { id: 'fleet-command', label: 'FLEET CMD', icon: <Radio size={13} /> },
];

const renderModes: { id: ViewportRenderMode; label: string; icon: React.ReactNode }[] = [
  { id: 'shaded', label: 'Shaded', icon: <Eye size={12} /> },
  { id: 'wireframe', label: 'Wire', icon: <Grid3x3 size={12} /> },
  { id: 'xray', label: 'X-Ray', icon: <Maximize2 size={12} /> },
  { id: 'thermal', label: 'Thermal', icon: <Thermometer size={12} /> },
  { id: 'stress', label: 'Stress', icon: <Activity size={12} /> },
  { id: 'electrical', label: 'Electric', icon: <Zap size={12} /> },
];

export const TopCommandBar: React.FC<Props> = ({
  workspace, setWorkspace, renderMode, setRenderMode,
  onOpenNotifications, onOpenSettings,
}) => (
  <div className="h-[88px] flex flex-col border-b border-forge-border bg-forge-dark relative z-50">
    <div className="h-[40px] flex items-center px-3 border-b border-forge-border/50">
      <div className="flex items-center gap-2 mr-6">
        <Hexagon size={22} className="text-forge-accent" strokeWidth={2.5} />
        <div className="flex flex-col">
          <span className="text-[11px] font-bold tracking-[0.25em] text-forge-accent">SZM FORGE</span>
          <span className="text-[8px] tracking-[0.15em] text-forge-text-muted font-mono">INDUSTRIAL INTELLIGENCE</span>
        </div>
      </div>
      <div className="ml-auto flex items-center gap-4 text-[9px] font-mono">
        <span className="text-forge-yellow">SOLVER: UNAVAILABLE</span>
        <span className="text-forge-text-muted">PROJECT DATA: NONE</span>
        <span className="text-forge-text-muted">REMOTE AI: UNAVAILABLE</span>
      </div>
    </div>

    <div className="h-[48px] flex items-center px-2 overflow-x-auto">
      <div className="flex items-center gap-0.5">
        {workspaceTabs.map(tab => (
          <button
            key={tab.id}
            onClick={() => setWorkspace(tab.id)}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded text-[10px] font-semibold tracking-wider ${
              workspace === tab.id ? 'bg-forge-accent/10 text-forge-accent' : 'text-forge-text-muted'
            }`}
          >
            {tab.icon}{tab.label}
          </button>
        ))}
      </div>
      <div className="w-px h-6 bg-forge-border mx-3" />
      <div className="flex items-center gap-0.5">
        {renderModes.map(mode => (
          <button
            key={mode.id}
            onClick={() => setRenderMode(mode.id)}
            className={`flex items-center gap-1 px-2 py-1 rounded text-[9px] font-mono ${
              renderMode === mode.id ? 'bg-forge-purple/15 text-forge-purple' : 'text-forge-text-muted'
            }`}
          >
            {mode.icon}{mode.label}
          </button>
        ))}
      </div>
      <div className="ml-auto flex items-center gap-2">
        <button onClick={onOpenNotifications} aria-label="Open notifications" className="p-1.5 text-forge-text-muted">
          <Bell size={13} />
        </button>
        <button onClick={onOpenSettings} aria-label="Open settings" className="p-1.5 text-forge-text-muted">
          <Settings size={13} />
        </button>
      </div>
    </div>
  </div>
);
