import React, { useState, useRef, useEffect } from 'react';
import { WorkspaceMode, ViewportRenderMode } from '../types';
import { useTooltips } from '../store/TooltipContext';
import { tooltips } from '../data/tooltips';
import { useForgeStore } from '../store/ForgeStoreContext';
import { useProject } from '../store/ProjectContext';
import { useSessionEvents } from '../store/SessionEventContext';
import { useTheme } from '../store/ThemeContext';
import {
  Cpu,
  Layers,
  Box,
  Factory,
  Brain,
  Radio,
  Play,
  Pause,
  RotateCcw,
  Settings,
  Maximize2,
  Eye,
  Thermometer,
  Zap,
  Activity,
  Grid3x3,
  ChevronDown,
  ChevronRight,
  Hexagon,
  Bell,
  PenTool,
  Microscope,
  CircuitBoard,
  LayoutGrid,
  Download,
  Aperture,
  BookMarked,
  GitMerge,
  Wand2,
  Component,
  Combine,
  TestTube,
  Lightbulb,
  Import,
  Search,
  Sun,
  Moon,
  Columns,
  PanelLeft,
  PanelRight,
  Ruler,
  Scissors,
} from 'lucide-react';

interface Props {
  workspace: WorkspaceMode;
  setWorkspace: (m: WorkspaceMode) => void;
  renderMode: ViewportRenderMode;
  setRenderMode: (m: ViewportRenderMode) => void;
  solverProgress: number;
  simulationRunning: boolean;
  onOpenNotifications?: () => void;
  onOpenSettings?: () => void;
  onOpenWorkspaces?: () => void;
  onRunSimulation?: () => void;
  onPauseSimulation?: () => void;
  onResumeSimulation?: () => void;
  onResetSimulation?: () => void;
  onToggleAIPanel?: () => void;
  showAIPanel?: boolean;
  simulationPaused?: boolean;
  notificationCount?: number;
}

const WORKSPACE_LABELS: Record<WorkspaceMode, string> = {
  engineering: 'CAD Workbench',
  geometry: 'Parametric Sketch & Solid',
  components: 'Component Builder',
  mechanical: 'Mechanical & Structural',
  'combined-assembly': 'Assembly & Mates',
  simulation: 'FEA Simulation',
  'testing-lab': 'Testing Lab',
  manufacturing: 'CAM & Manufacturing',
  'circuit-design': 'Mechatronics & PCB',
  'chemistry-lab': 'Materials & Chemistry',
  optics: 'Optics Lab',
  robotics: 'Robotics Kinematics',
  physics: 'Physics Sandbox',
  'digital-twin': 'Digital Twin',
  'fleet-command': 'Fleet Telemetry',
  'ai-assistant': 'AI Engineering Co-Pilot',
  'text-to-cad': 'Text → CAD',
  'node-programming': 'Node Logic',
  'knowledge-base': 'Knowledge Base',
  'command-center': 'Command Center',
  designing: 'Design Studio',
};

const DropdownMenu = ({
  title,
  icon,
  items,
  currentWorkspace,
  setWorkspace,
}: {
  title: string;
  icon: React.ReactNode;
  items: Array<{ id: WorkspaceMode; label: string; shortcut?: string; icon: React.ReactNode }>;
  currentWorkspace: WorkspaceMode;
  setWorkspace: (m: WorkspaceMode) => void;
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const isActive = items.some(item => item.id === currentWorkspace);

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        className={`flex items-center gap-1.5 px-2.5 h-[28px] rounded text-[11px] font-medium transition-colors ${
          isActive || isOpen
            ? 'bg-forge-accent/15 text-forge-accent border border-forge-accent/40'
            : 'text-forge-text-dim hover:text-forge-text hover:bg-forge-surface border border-transparent'
        }`}
      >
        {icon}
        <span>{title}</span>
        <ChevronDown size={11} className={`transition-transform duration-150 ${isOpen ? 'rotate-180' : ''}`} />
      </button>

      {isOpen && (
        <div className="absolute top-full left-0 mt-1 w-56 bg-forge-panel border border-forge-border rounded-md shadow-xl py-1 z-50">
          {items.map(item => (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                setWorkspace(item.id);
                setIsOpen(false);
              }}
              className={`w-full flex items-center gap-2.5 px-3 py-1.5 text-[11px] font-medium transition-colors ${
                currentWorkspace === item.id
                  ? 'bg-forge-accent/15 text-forge-accent border-l-2 border-forge-accent'
                  : 'text-forge-text hover:bg-forge-surface border-l-2 border-transparent'
              }`}
            >
              <span className={currentWorkspace === item.id ? 'text-forge-accent' : 'text-forge-text-dim'}>
                {item.icon}
              </span>
              <span className="flex-1 text-left">{item.label}</span>
              {item.shortcut && <span className="kbd-badge">{item.shortcut}</span>}
            </button>
          ))}
        </div>
      )}
    </div>
  );
};

export const TopCommandBar: React.FC<Props> = ({
  workspace,
  setWorkspace,
  renderMode,
  setRenderMode,
  solverProgress: _solverProgress,
  simulationRunning,
  onOpenNotifications,
  onOpenSettings,
  onOpenWorkspaces,
  onRunSimulation,
  onPauseSimulation,
  onResumeSimulation,
  onResetSimulation,
  onToggleAIPanel,
  showAIPanel = true,
  simulationPaused = false,
  notificationCount = 0,
}) => {
  const { t } = useTooltips();
  const { colorScheme, toggleColorScheme } = useTheme();
  const [isExporting, setIsExporting] = useState(false);
  const store = useForgeStore();
  const showToast = store.showToast;
  const { addEvent } = useSessionEvents();
  const { bodyParts, project } = useProject();

  const handleRenderModeChange = async (modeId: ViewportRenderMode) => {
    setRenderMode(modeId);
    if (modeId === 'raytraced') {
      try {
        await fetch('/api/render/optix', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            project_name: 'SZM_Forge_OptiX',
            resolution: [1920, 1080],
            samples: 256,
            components: [],
            materials: [],
          }),
        });
      } catch (e) {
        console.error('OptiX rendering dispatch failed:', e);
      }
    }
  };

  const handleExportUSD = async () => {
    if (bodyParts.length === 0) {
      showToast('Nothing to export — load or build a part first.');
      return;
    }
    setIsExporting(true);
    try {
      const { sceneToUsda, downloadUsda } = await import('../offline/usdExport');
      const result = sceneToUsda(bodyParts, { projectName: project?.projectName ?? 'SZM Forge Scene' });
      downloadUsda(result);
      const warnSuffix = result.warnings.length ? ` — note: ${result.warnings.join('; ')}` : '';
      showToast(`Exported ${result.partCount} part(s), ${result.triangleCount} triangles → ${result.fileName}${warnSuffix}`);
      addEvent(
        'export',
        `USD export: ${result.fileName} — ${result.partCount} part(s)${result.warnings.length ? ', warnings emitted' : ''}`,
        result.warnings.length ? 'warning' : 'success',
      );
    } catch (e) {
      showToast(`USD export failed: ${e instanceof Error ? e.message : String(e)}`);
    }
    setIsExporting(false);
  };

  const creationModules: Array<{ id: WorkspaceMode; label: string; shortcut?: string; icon: React.ReactNode }> = [
    { id: 'engineering', label: 'CAD WORKBENCH', shortcut: 'Alt+1', icon: <Box size={13} /> },
    { id: 'geometry', label: 'GEOMETRY', shortcut: 'Alt+2', icon: <PenTool size={13} /> },
    { id: 'components', label: 'COMPONENTS', icon: <Component size={13} /> },
    { id: 'mechanical', label: 'MECHANICAL', shortcut: 'Alt+3', icon: <Settings size={13} /> },
    { id: 'combined-assembly', label: 'ASSEMBLY', icon: <Combine size={13} /> },
    { id: 'circuit-design', label: 'ELECTRICAL', shortcut: 'Alt+7', icon: <CircuitBoard size={13} /> },
    { id: 'chemistry-lab', label: 'CHEMICAL', icon: <Microscope size={13} /> },
    { id: 'optics', label: 'OPTICS', icon: <Lightbulb size={13} /> },
  ];

  const executionModules: Array<{ id: WorkspaceMode; label: string; shortcut?: string; icon: React.ReactNode }> = [
    { id: 'testing-lab', label: 'TESTING LAB', shortcut: 'Alt+5', icon: <TestTube size={13} /> },
    { id: 'simulation', label: 'SIMULATION', shortcut: 'Alt+4', icon: <Cpu size={13} /> },
    { id: 'digital-twin', label: 'DIGITAL TWIN', shortcut: 'Alt+8', icon: <Layers size={13} /> },
    { id: 'manufacturing', label: 'MANUFACTURING', shortcut: 'Alt+6', icon: <Factory size={13} /> },
  ];

  const helperModules: Array<{ id: WorkspaceMode; label: string; shortcut?: string; icon: React.ReactNode }> = [
    { id: 'command-center', label: 'CMD CENTER', shortcut: 'Alt+0', icon: <LayoutGrid size={13} /> },
    { id: 'ai-assistant', label: 'SZM AI', shortcut: 'Alt+9', icon: <Brain size={13} /> },
    { id: 'knowledge-base', label: 'KNOWLEDGE', icon: <BookMarked size={13} /> },
    { id: 'node-programming', label: 'NODE LOGIC', icon: <GitMerge size={13} /> },
    { id: 'text-to-cad', label: 'TEXT → CAD', icon: <Wand2 size={13} /> },
    { id: 'fleet-command', label: 'FLEET CMD', icon: <Radio size={13} /> },
  ];

  const renderModes: {
    id: ViewportRenderMode;
    label: string;
    shortcut?: string;
    icon: React.ReactNode;
    tipKey: keyof typeof tooltips.viewport;
  }[] = [
    { id: 'shaded', label: 'Shaded+Edges', shortcut: 'V', icon: <Eye size={12} />, tipKey: 'shaded' },
    { id: 'wireframe', label: 'Wireframe', shortcut: 'W', icon: <Grid3x3 size={12} />, tipKey: 'wireframe' },
    { id: 'stress', label: 'Stress', shortcut: 'P', icon: <Activity size={12} />, tipKey: 'stress' },
    { id: 'thermal', label: 'Thermal', shortcut: 'T', icon: <Thermometer size={12} />, tipKey: 'thermal' },
    { id: 'xray', label: 'Section / X-Ray', shortcut: 'X', icon: <Maximize2 size={12} />, tipKey: 'xray' },
    { id: 'electrical', label: 'Electric', icon: <Zap size={12} />, tipKey: 'electrical' },
    { id: 'raytraced', label: 'Raytraced', icon: <Aperture size={12} />, tipKey: 'shaded' },
  ];

  const projectTitle = project?.projectName || 'Untitled_Assembly.szm';

  return (
    <header className="flex flex-col border-b border-forge-border bg-forge-panel select-none z-50 flex-shrink-0">
      {/* Row 1: Compact Workstation Title, Project Breadcrumb, Global Ctrl+K Command Bar, Window/Dock Controls */}
      <div className="h-[34px] px-3 flex items-center gap-3 border-b border-forge-border/70 bg-forge-dark">
        {/* Brand Wordmark */}
        <button
          type="button"
          onClick={() => setWorkspace('engineering')}
          className="flex items-center gap-2 hover:opacity-90 transition-opacity"
          title="Return to CAD Workbench [Alt+1]"
        >
          <div className="w-5 h-5 rounded bg-forge-accent flex items-center justify-center text-white">
            <Hexagon size={13} strokeWidth={2.5} />
          </div>
          <span className="text-[12px] font-bold tracking-wider text-forge-text">SZM FORGE</span>
          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-forge-surface border border-forge-border text-forge-text-dim">
            PRO
          </span>
        </button>

        <div className="w-px h-4 bg-forge-border" />

        {/* Project Breadcrumb */}
        <div className="hidden md:flex items-center gap-1.5 text-[11px] text-forge-text-dim min-w-0">
          <span className="text-forge-text-muted">Projects</span>
          <ChevronRight size={11} className="text-forge-text-muted flex-shrink-0" />
          <span className="font-medium text-forge-text truncate max-w-[180px]">{projectTitle}</span>
          <ChevronRight size={11} className="text-forge-text-muted flex-shrink-0" />
          <span className="text-forge-accent font-medium truncate">
            {WORKSPACE_LABELS[workspace] ?? workspace}
          </span>
        </div>

        {/* Centered Global Fuzzy Command Bar (Ctrl+K) */}
        <div className="flex-1 flex justify-center max-w-md mx-auto">
          <button
            type="button"
            onClick={() => store.setCommandPaletteOpen(true)}
            className="w-full max-w-[360px] h-[24px] px-2.5 rounded bg-forge-surface border border-forge-border hover:border-forge-border-light flex items-center gap-2 text-[11px] text-forge-text-muted transition-colors"
            title="Open Command Palette [Ctrl+K]"
          >
            <Search size={12} className="text-forge-text-muted flex-shrink-0" />
            <span className="flex-1 text-left truncate">Search commands, features, workspaces...</span>
            <span className="kbd-badge">Ctrl+K</span>
          </button>
        </div>

        {/* Right System / Dock / Theme Controls */}
        <div className="flex items-center gap-1 ml-auto">
          <button
            type="button"
            onClick={store.cycleUnitSystem}
            title="Click to cycle engineering unit system"
            className="hidden sm:inline-flex items-center px-2 h-[22px] rounded bg-forge-surface border border-forge-border text-[10px] font-mono text-forge-text-dim hover:text-forge-text transition-colors"
          >
            Units: {store.unitSystem}
          </button>

          <button
            type="button"
            onClick={store.toggleLeftPanel}
            title="Toggle Left Model Tree Dock [[ ]"
            aria-label="Toggle Left Dock"
            className={`p-1 rounded transition-colors ${
              store.showLeftPanel
                ? 'text-forge-accent bg-forge-accent/10'
                : 'text-forge-text-muted hover:text-forge-text hover:bg-forge-surface'
            }`}
          >
            <PanelLeft size={14} />
          </button>

          <button
            type="button"
            onClick={onToggleAIPanel}
            title="Toggle Right Engineering Inspector Dock [ ] ]"
            aria-label="Toggle Right Dock"
            className={`p-1 rounded transition-colors ${
              showAIPanel
                ? 'text-forge-accent bg-forge-accent/10'
                : 'text-forge-text-muted hover:text-forge-text hover:bg-forge-surface'
            }`}
          >
            <PanelRight size={14} />
          </button>

          {onOpenWorkspaces && (
            <button
              type="button"
              onClick={onOpenWorkspaces}
              title="Workspace Layout Presets"
              className="p-1 rounded text-forge-text-muted hover:text-forge-text hover:bg-forge-surface transition-colors"
            >
              <LayoutGrid size={14} />
            </button>
          )}

          <button
            type="button"
            onClick={toggleColorScheme}
            title={
              colorScheme === 'slate'
                ? 'Switch to Precision Daylight (Light Mode) [Alt+T]'
                : 'Switch to Workstation Slate (Dark Mode) [Alt+T]'
            }
            className="flex items-center gap-1 px-2 h-[22px] rounded border border-forge-border bg-forge-surface text-[10px] font-medium text-forge-text-dim hover:text-forge-text transition-colors"
          >
            {colorScheme === 'slate' ? (
              <>
                <Sun size={12} />
                <span className="hidden lg:inline">Daylight</span>
              </>
            ) : (
              <>
                <Moon size={12} />
                <span className="hidden lg:inline">Slate</span>
              </>
            )}
          </button>

          <button
            type="button"
            onClick={onOpenNotifications}
            title="Session Alerts & Notifications"
            className="relative p-1 rounded text-forge-text-muted hover:text-forge-text hover:bg-forge-surface transition-colors"
          >
            <Bell size={14} />
            {notificationCount > 0 && (
              <span className="absolute -top-0.5 -right-0.5 w-3.5 h-3.5 rounded-full bg-forge-red text-[8px] font-bold flex items-center justify-center text-white">
                {notificationCount}
              </span>
            )}
          </button>

          <button
            type="button"
            onClick={onOpenSettings}
            title="Workstation Settings [Ctrl+,]"
            className="p-1 rounded text-forge-text-muted hover:text-forge-text hover:bg-forge-surface transition-colors"
          >
            <Settings size={14} />
          </button>
        </div>
      </div>

      {/* Row 2: Precision Engineering Action Ribbon (Modules, CAD Quick Tools, Render Mode Segmented Control, Solve CTA) */}
      <div className="h-[38px] px-3 flex items-center gap-2 overflow-x-auto">
        {/* Import CAD */}
        <button
          type="button"
          onClick={() => store.setImportDialogOpen(true)}
          title="Import STEP, STL, or DXF CAD geometry [Ctrl+I]"
          className="flex items-center gap-1.5 px-2.5 h-[28px] rounded text-[11px] font-medium text-forge-text bg-forge-surface hover:bg-forge-border/60 border border-forge-border transition-colors flex-shrink-0"
        >
          <Import size={13} className="text-forge-accent" />
          <span>IMPORT / ADD</span>
        </button>

        {/* Preserved Accessible Module Menus */}
        <div className="flex items-center gap-1 flex-shrink-0">
          <DropdownMenu
            title="CREATION MODULES"
            icon={<Component size={13} />}
            items={creationModules}
            currentWorkspace={workspace}
            setWorkspace={setWorkspace}
          />
          <DropdownMenu
            title="EXECUTION"
            icon={<Activity size={13} />}
            items={executionModules}
            currentWorkspace={workspace}
            setWorkspace={setWorkspace}
          />
          <DropdownMenu
            title="TOOLS & AI"
            icon={<Brain size={13} />}
            items={helperModules}
            currentWorkspace={workspace}
            setWorkspace={setWorkspace}
          />
        </div>

        <div className="w-px h-5 bg-forge-border mx-1 flex-shrink-0" />

        {/* Quick CAD Feature Shortcuts */}
        <div className="hidden xl:flex items-center gap-1 flex-shrink-0">
          <button
            type="button"
            onClick={() => setWorkspace('geometry')}
            title="Open Parametric Sketch & Extrude [E]"
            className="flex items-center gap-1 px-2 h-[26px] rounded text-[11px] text-forge-text-dim hover:text-forge-text hover:bg-forge-surface transition-colors"
          >
            <PenTool size={12} />
            <span>Sketch / Extrude</span>
            <span className="kbd-badge">E</span>
          </button>
          <button
            type="button"
            onClick={() => setWorkspace('combined-assembly')}
            title="Assembly Mates & Interference [M]"
            className="flex items-center gap-1 px-2 h-[26px] rounded text-[11px] text-forge-text-dim hover:text-forge-text hover:bg-forge-surface transition-colors"
          >
            <Combine size={12} />
            <span>Mate</span>
            <span className="kbd-badge">M</span>
          </button>
          <button
            type="button"
            onClick={() => {
              setRenderMode(renderMode === 'xray' ? 'shaded' : 'xray');
            }}
            title="Toggle Section / X-Ray Cut [X]"
            className={`flex items-center gap-1 px-2 h-[26px] rounded text-[11px] transition-colors ${
              renderMode === 'xray'
                ? 'bg-forge-accent/15 text-forge-accent'
                : 'text-forge-text-dim hover:text-forge-text hover:bg-forge-surface'
            }`}
          >
            <Scissors size={12} />
            <span>Section</span>
            <span className="kbd-badge">X</span>
          </button>
          <button
            type="button"
            onClick={() => showToast(`Active Measure Tool — Units: ${store.unitSystem} (Snap: ${store.snapEnabled ? '1.0 mm' : 'Off'})`)}
            title="Measure Distance / Mass [Q]"
            className="flex items-center gap-1 px-2 h-[26px] rounded text-[11px] text-forge-text-dim hover:text-forge-text hover:bg-forge-surface transition-colors"
          >
            <Ruler size={12} />
            <span>Measure</span>
          </button>
        </div>

        <div className="hidden xl:block w-px h-5 bg-forge-border mx-1 flex-shrink-0" />

        {/* Viewport Shading Segmented Control */}
        <div className="flex items-center bg-forge-dark border border-forge-border rounded p-0.5 gap-0.5 flex-shrink-0">
          {renderModes.map(mode => {
            const active = renderMode === mode.id;
            return (
              <button
                key={mode.id}
                type="button"
                onClick={() => handleRenderModeChange(mode.id)}
                title={`${t(tooltips.viewport[mode.tipKey])}${mode.shortcut ? ` [${mode.shortcut}]` : ''}`}
                className={`flex items-center gap-1 px-2 h-[24px] rounded-[3px] text-[11px] font-medium transition-colors ${
                  active
                    ? 'bg-forge-accent text-white shadow-xs'
                    : 'text-forge-text-dim hover:text-forge-text hover:bg-forge-surface'
                }`}
              >
                {mode.icon}
                <span>{mode.label}</span>
              </button>
            );
          })}
        </div>

        {/* Split Compare Mode Toggle (from Previews 3 & 7) */}
        <button
          type="button"
          onClick={() => {
            store.toggleCompareMode();
            if (!store.compareMode && workspace !== 'engineering' && workspace !== 'simulation') {
              setWorkspace('engineering');
            }
          }}
          title="Split Viewport Compare: Primary vs Thermal/Stress [Ctrl+D]"
          className={`flex items-center gap-1.5 px-2.5 h-[28px] rounded text-[11px] font-medium border transition-colors flex-shrink-0 ${
            store.compareMode
              ? 'bg-forge-accent/15 text-forge-accent border-forge-accent/50'
              : 'bg-forge-surface text-forge-text-dim hover:text-forge-text border-forge-border'
          }`}
        >
          <Columns size={12} />
          <span>Compare</span>
        </button>

        {/* Right-Aligned Export & Primary Solve FEA Action */}
        <div className="ml-auto flex items-center gap-1.5 flex-shrink-0">
          <button
            type="button"
            onClick={handleExportUSD}
            disabled={isExporting || bodyParts.length === 0}
            title={
              bodyParts.length === 0
                ? 'Load or build a part first — there is nothing to export'
                : 'Export the current scene as OpenUSD (.usda) [Ctrl+E]'
            }
            className="flex items-center gap-1.5 px-2.5 h-[28px] rounded text-[11px] font-medium bg-forge-surface text-forge-text border border-forge-border hover:border-forge-border-light disabled:opacity-45 disabled:cursor-not-allowed transition-colors"
          >
            <Download size={12} />
            <span>{isExporting ? 'Exporting...' : 'Export USD'}</span>
          </button>

          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={onRunSimulation}
              title="Run Structural / Multiphysics FEA Solver [F5]"
              className="flex items-center gap-1.5 px-3 h-[28px] rounded text-[11px] font-semibold bg-forge-accent hover:bg-forge-accent-dim text-white transition-colors shadow-xs"
            >
              <Play size={11} fill="currentColor" />
              <span>{simulationRunning ? 'Solving...' : 'Solve FEA'}</span>
              <span className="ml-0.5 px-1 py-0.2 rounded bg-white/15 text-[9px] font-mono">F5</span>
            </button>

            <button
              type="button"
              onClick={simulationPaused ? onResumeSimulation : onPauseSimulation}
              title={simulationPaused ? 'Resume Solver' : 'Pause Solver'}
              className="w-[28px] h-[28px] flex items-center justify-center rounded border border-forge-border bg-forge-surface text-forge-text-dim hover:text-forge-text transition-colors"
            >
              <Pause size={12} />
            </button>

            <button
              type="button"
              onClick={onResetSimulation}
              title="Reset Simulation State"
              className="w-[28px] h-[28px] flex items-center justify-center rounded border border-forge-border bg-forge-surface text-forge-text-dim hover:text-forge-text transition-colors"
            >
              <RotateCcw size={12} />
            </button>
          </div>
        </div>
      </div>
    </header>
  );
};
