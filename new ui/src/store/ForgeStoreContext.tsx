import React, { createContext, useCallback, useContext, useState } from 'react';
import { WorkspaceMode, ViewportRenderMode, SimulationStatus } from '../types';

export type EngineeringUnitSystem = 'mm-kg-s' | 'm-kg-s' | 'in-lb-s';

export interface ForgeState {
  workspace: WorkspaceMode;
  setWorkspace: (mode: WorkspaceMode) => void;
  renderMode: ViewportRenderMode;
  setRenderMode: (mode: ViewportRenderMode) => void;
  simulationStatus: SimulationStatus;
  setSimulationStatus: (status: SimulationStatus) => void;
  simulationPaused: boolean;
  pauseSimulation: () => void;
  resumeSimulation: () => void;
  resetSimulation: () => void;
  selectedNode: string | null;
  setSelectedNode: (id: string | null) => void;
  showLeftPanel: boolean;
  toggleLeftPanel: () => void;
  showAIPanel: boolean;
  toggleAIPanel: () => void;
  showTimeline: boolean;
  toggleTimeline: () => void;
  leftPanelWidth: number;
  setLeftPanelWidth: React.Dispatch<React.SetStateAction<number>>;
  rightPanelWidth: number;
  setRightPanelWidth: React.Dispatch<React.SetStateAction<number>>;
  timelineHeight: number;
  setTimelineHeight: React.Dispatch<React.SetStateAction<number>>;
  solverProgress: number;
  setSolverProgress: (n: number) => void;
  viewportZoom: number;
  setViewportZoom: React.Dispatch<React.SetStateAction<number>>;
  showViewportGrid: boolean;
  toggleViewportGrid: () => void;
  snapEnabled: boolean;
  toggleSnap: () => void;
  compareMode: boolean;
  toggleCompareMode: () => void;
  compareRenderMode: ViewportRenderMode;
  setCompareRenderMode: (mode: ViewportRenderMode) => void;
  unitSystem: EngineeringUnitSystem;
  cycleUnitSystem: () => void;
  commandPaletteOpen: boolean;
  setCommandPaletteOpen: React.Dispatch<React.SetStateAction<boolean>>;
  toast: string | null;
  showToast: (msg: string, level?: 'info' | 'success' | 'warning' | 'error') => void;
  activeTheme: 'theme1' | 'theme2';
  setTheme: (theme: 'theme1' | 'theme2') => void;
  floatingComponents: any[];
  setFloatingComponents: React.Dispatch<React.SetStateAction<any[]>>;
  importDialogOpen: boolean;
  setImportDialogOpen: (open: boolean) => void;
}

const ForgeStoreContext = createContext<ForgeState | null>(null);

const UNIT_SYSTEMS: EngineeringUnitSystem[] = ['mm-kg-s', 'm-kg-s', 'in-lb-s'];

export const ForgeStoreProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  // Default to the core CAD/CAE workstation view ('engineering') so engineers land directly in the 3D workbench
  const [workspace, setWorkspace] = useState<WorkspaceMode>('engineering');
  const [renderMode, setRenderMode] = useState<ViewportRenderMode>('shaded');
  const [simulationStatus, setSimulationStatus] = useState<SimulationStatus>('complete');
  const [simulationPaused, setSimulationPaused] = useState(false);
  const [selectedNode, setSelectedNode] = useState<string | null>('prt-1');
  const [showLeftPanel, setShowLeftPanel] = useState(true);
  const [showAIPanel, setShowAIPanel] = useState(true);
  // Session log collapsed by default so the 3D viewport gets maximum vertical engineering space
  const [showTimeline, setShowTimeline] = useState(false);
  const [leftPanelWidth, setLeftPanelWidth] = useState(290);
  const [rightPanelWidth, setRightPanelWidth] = useState(330);
  const [timelineHeight, setTimelineHeight] = useState(124);
  const [solverProgress, setSolverProgress] = useState(87);
  const [viewportZoom, setViewportZoom] = useState(1);
  const [showViewportGrid, setShowViewportGrid] = useState(true);
  const [snapEnabled, setSnapEnabled] = useState(true);
  const [compareMode, setCompareMode] = useState(false);
  const [compareRenderMode, setCompareRenderMode] = useState<ViewportRenderMode>('thermal');
  const [unitSystem, setUnitSystem] = useState<EngineeringUnitSystem>('mm-kg-s');
  const [commandPaletteOpen, setCommandPaletteOpen] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [activeTheme, setActiveThemeState] = useState<'theme1' | 'theme2'>(() => {
    return (localStorage.getItem('szm-theme') as 'theme1' | 'theme2') || 'theme2';
  });
  const [floatingComponents, setFloatingComponents] = useState<any[]>([]);
  const [importDialogOpen, setImportDialogOpen] = useState(false);

  const showToast = useCallback((msg: string, _level?: 'info' | 'success' | 'warning' | 'error') => {
    setToast(msg);
    setTimeout(() => setToast(null), 2800);
  }, []);

  const setTheme = useCallback((theme: 'theme1' | 'theme2') => {
    localStorage.setItem('szm-theme', theme);
    setActiveThemeState(theme);
  }, []);

  const pauseSimulation = useCallback(() => {
    setSimulationPaused(true);
    setSimulationStatus('paused');
    showToast('Simulation paused');
  }, [showToast]);

  const resumeSimulation = useCallback(() => {
    setSimulationPaused(false);
    setSimulationStatus('solving');
    showToast('Simulation resumed');
  }, [showToast]);

  const resetSimulation = useCallback(() => {
    setSimulationPaused(false);
    setSimulationStatus('idle');
    setSolverProgress(0);
    showToast('Simulation reset — press Solve FEA [F5] to run');
  }, [showToast]);

  const toggleLeftPanel = useCallback(() => setShowLeftPanel(v => !v), []);
  const toggleAIPanel = useCallback(() => setShowAIPanel(v => !v), []);
  const toggleTimeline = useCallback(() => setShowTimeline(v => !v), []);
  const toggleViewportGrid = useCallback(() => setShowViewportGrid(v => !v), []);
  const toggleSnap = useCallback(() => setSnapEnabled(v => !v), []);
  const toggleCompareMode = useCallback(() => setCompareMode(v => !v), []);
  const cycleUnitSystem = useCallback(() => {
    setUnitSystem(prev => {
      const idx = UNIT_SYSTEMS.indexOf(prev);
      return UNIT_SYSTEMS[(idx + 1) % UNIT_SYSTEMS.length];
    });
  }, []);

  const value: ForgeState = {
    workspace,
    setWorkspace,
    renderMode,
    setRenderMode,
    simulationStatus,
    setSimulationStatus,
    simulationPaused,
    pauseSimulation,
    resumeSimulation,
    resetSimulation,
    selectedNode,
    setSelectedNode,
    showLeftPanel,
    toggleLeftPanel,
    showAIPanel,
    toggleAIPanel,
    showTimeline,
    toggleTimeline,
    leftPanelWidth,
    setLeftPanelWidth,
    rightPanelWidth,
    setRightPanelWidth,
    timelineHeight,
    setTimelineHeight,
    solverProgress,
    setSolverProgress,
    viewportZoom,
    setViewportZoom,
    showViewportGrid,
    toggleViewportGrid,
    snapEnabled,
    toggleSnap,
    compareMode,
    toggleCompareMode,
    compareRenderMode,
    setCompareRenderMode,
    unitSystem,
    cycleUnitSystem,
    commandPaletteOpen,
    setCommandPaletteOpen,
    toast,
    showToast,
    activeTheme,
    setTheme,
    floatingComponents,
    setFloatingComponents,
    importDialogOpen,
    setImportDialogOpen,
  };

  return <ForgeStoreContext.Provider value={value}>{children}</ForgeStoreContext.Provider>;
};

export function useForgeStore(): ForgeState {
  const ctx = useContext(ForgeStoreContext);
  if (!ctx) throw new Error('useForgeStore must be used within ForgeStoreProvider');
  return ctx;
}

/** @deprecated import useForgeStore from ForgeStoreContext */
export { useForgeStore as useForgeStoreHook };
