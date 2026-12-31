import React, { useEffect, useRef, useState } from 'react';
import { WorkspaceMode, ViewportRenderMode } from '../types';
import { useTooltips } from '../store/TooltipContext';
import { tooltips } from '../data/tooltips';
import { useForgeStore } from '../store/ForgeStoreContext';
import { useProject } from '../store/ProjectContext';
import { useSessionEvents } from '../store/SessionEventContext';
import {
  Cpu, Layers, Box, Factory, Brain, Radio,
  Play, Pause, RotateCcw, Settings,
  Eye, Thermometer, Zap, Activity, Grid3x3,
  ChevronDown, Bell, PenTool, Microscope, CircuitBoard,
  Download, Aperture, BookMarked, GitMerge, Wand2,
  Component, Combine, TestTube, Lightbulb, Import, Headset,
  PanelRight, FolderOpen,
} from 'lucide-react';
import { BrandMark } from './ui/BrandMark';
import { ToolButton } from './ui/ToolButton';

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
  onToggleLibrary?: () => void;
  libraryOpen?: boolean;
  libraryCount?: number;
}

interface MenuItem {
  id: WorkspaceMode;
  label: string;
  accessibleLabel: string;
  icon: React.ReactNode;
}

const DropdownMenu = ({
  title,
  accessibleLabel,
  icon,
  items,
  currentWorkspace,
  setWorkspace,
}: {
  title: string;
  accessibleLabel: string;
  icon: React.ReactNode;
  items: MenuItem[];
  currentWorkspace: WorkspaceMode;
  setWorkspace: (mode: WorkspaceMode) => void;
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const isActive = items.some(item => item.id === currentWorkspace);

  useEffect(() => {
    if (!isOpen) return undefined;
    const handleClickOutside = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) setIsOpen(false);
    };
    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setIsOpen(false);
        triggerRef.current?.focus();
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleEscape);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleEscape);
    };
  }, [isOpen]);

  const moveFocus = (event: React.KeyboardEvent<HTMLDivElement>, direction: 1 | -1) => {
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
    event.preventDefault();
    const buttons = Array.from(ref.current?.querySelectorAll<HTMLButtonElement>('[role="menu"] button') ?? []);
    const current = buttons.indexOf(document.activeElement as HTMLButtonElement);
    const next = current < 0
      ? direction > 0 ? 0 : buttons.length - 1
      : (current + direction + buttons.length) % buttons.length;
    buttons[next]?.focus();
  };

  return (
    <div className="relative" ref={ref}>
      <ToolButton
        ref={triggerRef}
        label={title}
        icon={icon}
        active={isActive || isOpen}
        variant="ghost"
        className="szm-command-tool"
        aria-label={accessibleLabel}
        aria-haspopup="menu"
        aria-expanded={isOpen}
        onClick={() => setIsOpen(value => !value)}
        onKeyDown={event => {
          if (event.key === 'ArrowDown') {
            event.preventDefault();
            setIsOpen(true);
          }
        }}
      >
        <ChevronDown size={12} className={isOpen ? 'rotate-180' : ''} />
      </ToolButton>
      {isOpen && (
        <div className="szm-menu" role="menu" aria-label={title} onKeyDown={event => moveFocus(event, event.key === 'ArrowUp' ? -1 : 1)}>
          {items.map(item => (
            <div key={item.id} role="menuitem" aria-current={currentWorkspace === item.id}>
              <button
                type="button"
                aria-label={item.accessibleLabel}
                className="szm-menu-item"
                onClick={() => {
                  setWorkspace(item.id);
                  setIsOpen(false);
                  triggerRef.current?.focus();
                }}
              >
                <span className="flex items-center text-[var(--szm-text-muted)]" aria-hidden="true">{item.icon}</span>
                <span>{item.label}</span>
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

const creationModules: MenuItem[] = [
  { id: 'geometry', label: 'Geometry', accessibleLabel: 'GEOMETRY', icon: <PenTool size={14} /> },
  { id: 'components', label: 'Components', accessibleLabel: 'COMPONENTS', icon: <Box size={14} /> },
  { id: 'mechanical', label: 'Mechanical', accessibleLabel: 'MECHANICAL', icon: <Settings size={14} /> },
  { id: 'circuit-design', label: 'Electrical', accessibleLabel: 'ELECTRICAL', icon: <CircuitBoard size={14} /> },
  { id: 'chemistry-lab', label: 'Chemical', accessibleLabel: 'CHEMICAL', icon: <Microscope size={14} /> },
  { id: 'optics', label: 'Optics', accessibleLabel: 'OPTICS', icon: <Lightbulb size={14} /> },
  { id: 'combined-assembly', label: 'Assembly', accessibleLabel: 'ASSEMBLY', icon: <Combine size={14} /> },
];

const executionModules: MenuItem[] = [
  { id: 'virtual-workshop', label: 'VR workshop', accessibleLabel: 'VR WORKSHOP', icon: <Headset size={14} /> },
  { id: 'testing-lab', label: 'Testing lab', accessibleLabel: 'TESTING LAB', icon: <TestTube size={14} /> },
  { id: 'simulation', label: 'Simulation', accessibleLabel: 'SIMULATION', icon: <Cpu size={14} /> },
  { id: 'digital-twin', label: 'Digital twin', accessibleLabel: 'DIGITAL TWIN', icon: <Layers size={14} /> },
  { id: 'manufacturing', label: 'Manufacturing', accessibleLabel: 'MANUFACTURING', icon: <Factory size={14} /> },
];

const helperModules: MenuItem[] = [
  { id: 'command-center', label: 'Command center', accessibleLabel: 'CMD CENTER', icon: <Component size={14} /> },
  { id: 'ai-assistant', label: 'SZM AI', accessibleLabel: 'SZM AI', icon: <Brain size={14} /> },
  { id: 'knowledge-base', label: 'Knowledge', accessibleLabel: 'KNOWLEDGE', icon: <BookMarked size={14} /> },
  { id: 'node-programming', label: 'Node logic', accessibleLabel: 'NODE LOGIC', icon: <GitMerge size={14} /> },
  { id: 'text-to-cad', label: 'Text to CAD', accessibleLabel: 'TEXT → CAD', icon: <Wand2 size={14} /> },
  { id: 'fleet-command', label: 'Fleet command', accessibleLabel: 'FLEET CMD', icon: <Radio size={14} /> },
];

const workspaceLabels: Partial<Record<WorkspaceMode, string>> = {
  engineering: 'Engineering workspace',
  geometry: 'Geometry studio',
  simulation: 'Simulation',
  'digital-twin': 'Digital twin',
  manufacturing: 'Manufacturing',
  'command-center': 'Command center',
  'ai-assistant': 'SZM AI',
  'knowledge-base': 'Knowledge base',
};

const renderModes: { id: ViewportRenderMode; label: string; icon: React.ReactNode; tipKey: keyof typeof tooltips.viewport }[] = [
  { id: 'shaded', label: 'Shaded', icon: <Eye size={13} />, tipKey: 'shaded' },
  { id: 'wireframe', label: 'Wireframe', icon: <Grid3x3 size={13} />, tipKey: 'wireframe' },
  { id: 'xray', label: 'X-ray', icon: <Eye size={13} />, tipKey: 'xray' },
  { id: 'thermal', label: 'Thermal', icon: <Thermometer size={13} />, tipKey: 'thermal' },
  { id: 'stress', label: 'Stress', icon: <Activity size={13} />, tipKey: 'stress' },
  { id: 'electrical', label: 'Electrical', icon: <Zap size={13} />, tipKey: 'electrical' },
  { id: 'raytraced', label: 'Raytraced', icon: <Aperture size={13} />, tipKey: 'shaded' },
];

export const TopCommandBar: React.FC<Props> = ({
  workspace,
  setWorkspace,
  renderMode,
  setRenderMode,
  solverProgress: _solverProgress,
  simulationRunning,
  onOpenNotifications,
  onOpenSettings,
  onOpenWorkspaces: _onOpenWorkspaces,
  onRunSimulation,
  onPauseSimulation,
  onResumeSimulation,
  onResetSimulation,
  onToggleAIPanel,
  showAIPanel = true,
  simulationPaused = false,
  notificationCount = 0,
  onToggleLibrary,
  libraryOpen = false,
  libraryCount = 0,
}) => {
  const { t } = useTooltips();
  const [isExporting, setIsExporting] = useState(false);
  const store = useForgeStore();
  const showToast = store.showToast;
  const { addEvent } = useSessionEvents();
  const { bodyParts, project } = useProject();
  const showViewportTools = workspace === 'engineering' || workspace === 'simulation';

  const handleRenderModeChange = async (modeId: ViewportRenderMode) => {
    setRenderMode(modeId);
    if (modeId === 'raytraced') {
      try {
        await fetch('/api/render/optix', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            project_name: project?.projectName ?? 'SZM_Forge_OptiX',
            resolution: [1920, 1080],
            samples: 256,
            components: [],
            materials: [],
          }),
        });
      } catch (error) {
        console.error('OptiX rendering dispatch failed:', error);
        showToast('Raytracing service is unavailable; the local viewport remains active.', 'warning');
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
      showToast(
        `Exported ${result.partCount} part(s), ${result.triangleCount} triangles → ${result.fileName}${warnSuffix}`,
        result.warnings.length ? 'warning' : 'success',
      );
      addEvent('export', `USD export: ${result.fileName} — ${result.partCount} part(s)${result.warnings.length ? ', warnings emitted' : ''}`, result.warnings.length ? 'warning' : 'success');
    } catch (error) {
      showToast(`USD export failed: ${error instanceof Error ? error.message : String(error)}`, 'error');
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <header className="relative z-50 flex flex-shrink-0 flex-col border-b border-[var(--szm-border)] bg-[var(--szm-surface)]">
      <div className="szm-command-bar szm-command-bar-primary flex h-12 items-center gap-2 px-3">
        <BrandMark className="szm-brand-mark mr-2 flex-shrink-0" />
        <div className="szm-desktop-only mr-1 flex min-w-0 flex-col border-l border-[var(--szm-border)] pl-3 leading-tight">
          <span className="max-w-44 truncate text-[11px] font-semibold text-[var(--szm-text)]">{project?.projectName ?? 'Untitled project'}</span>
          <span className="mt-0.5 text-[10px] text-[var(--szm-text-muted)]">{workspaceLabels[workspace] ?? 'SZM Forge'}</span>
        </div>

        <ToolButton
          label="Import / add"
          icon={<Import size={14} />}
          variant="primary"
          className="szm-command-tool"
          aria-label="IMPORT / ADD"
          aria-keyshortcuts="Alt+I"
          onClick={() => store.setImportDialogOpen(true)}
        />

        <ToolButton
          label="Assets"
          icon={<Box size={14} />}
          variant="ghost"
          className="szm-command-tool"
          active={libraryOpen}
          aria-label="Toggle asset library"
          aria-expanded={libraryOpen}
          onClick={onToggleLibrary}
        />

        <nav className="szm-command-nav flex items-center gap-1" aria-label="Engineering workspaces">
          <DropdownMenu title="Design" accessibleLabel="CREATION MODULES" icon={<Component size={14} />} items={creationModules} currentWorkspace={workspace} setWorkspace={setWorkspace} />
          <DropdownMenu title="Analyze" accessibleLabel="EXECUTION" icon={<Activity size={14} />} items={executionModules} currentWorkspace={workspace} setWorkspace={setWorkspace} />
          <DropdownMenu title="Tools" accessibleLabel="TOOLS & AI" icon={<Brain size={14} />} items={helperModules} currentWorkspace={workspace} setWorkspace={setWorkspace} />
        </nav>

        <div className="ml-auto flex items-center gap-1">
          <ToolButton
            label="Notifications"
            icon={<Bell size={15} />}
            variant="ghost"
            showLabel={false}
            aria-label="Notifications"
            onClick={onOpenNotifications}
          >
            {notificationCount > 0 && <span className="ml-[-4px] flex h-4 min-w-4 items-center justify-center bg-[var(--szm-danger)] px-1 text-[9px] font-bold text-white">{notificationCount}</span>}
          </ToolButton>
          <ToolButton label="Settings" icon={<Settings size={15} />} variant="ghost" showLabel={false} onClick={onOpenSettings} />
        </div>
      </div>

      <div className="szm-command-bar szm-command-bar-secondary flex h-9 items-center gap-2 border-t border-[var(--szm-border)] bg-[var(--szm-panel)] px-3">
        <FolderOpen size={13} className="flex-shrink-0 text-[var(--szm-text-muted)]" />
        <span className="min-w-0 truncate text-[11px] font-semibold text-[var(--szm-text-dim)]">{workspaceLabels[workspace] ?? 'Workspace'}</span>
        <span className="h-4 w-px bg-[var(--szm-border)]" />

        {showViewportTools ? (
          <>
            <label className="flex items-center gap-1.5 text-[11px] text-[var(--szm-text-muted)]">
              <span>View</span>
              <select
                aria-label="Viewport render mode"
                value={renderMode}
                onChange={event => void handleRenderModeChange(event.target.value as ViewportRenderMode)}
                className="h-7 rounded-none border border-[var(--szm-border)] bg-[var(--szm-surface-raised)] px-2 text-[11px] text-[var(--szm-text)]"
              >
                {renderModes.map(mode => <option key={mode.id} value={mode.id} title={t(tooltips.viewport[mode.tipKey])}>{mode.label}</option>)}
              </select>
            </label>
            <span className="h-4 w-px bg-[var(--szm-border)]" />
            <ToolButton label="Run" icon={<Play size={13} />} variant="primary" aria-label="RUN" aria-keyshortcuts="Alt+R" disabled={simulationRunning} onClick={onRunSimulation} />
            <ToolButton
              label={simulationPaused ? 'Resume' : 'Pause'}
              icon={simulationPaused ? <Play size={13} /> : <Pause size={13} />}
              variant="ghost"
              showLabel={false}
              disabled={!simulationRunning && !simulationPaused}
              onClick={simulationPaused ? onResumeSimulation : onPauseSimulation}
            />
            <ToolButton label="Reset simulation" icon={<RotateCcw size={13} />} variant="ghost" showLabel={false} onClick={onResetSimulation} />
          </>
        ) : (
          <span className="text-[11px] text-[var(--szm-text-muted)]">Select a tool from Design, Analyze, or Tools</span>
        )}

        <div className="ml-auto flex items-center gap-2">
          {libraryCount > 0 && <span className="whitespace-nowrap text-[10px] text-[var(--szm-text-muted)]">{libraryCount} library occurrence{libraryCount === 1 ? '' : 's'} placed</span>}
          <ToolButton
            label={isExporting ? 'Exporting…' : 'Export USD'}
            icon={<Download size={13} />}
            aria-label="EXPORT USD"
            disabled={isExporting || bodyParts.length === 0}
            title={bodyParts.length === 0 ? 'Load or build a part first — there is nothing to export' : 'Export the current scene as USD (.usda)'}
            onClick={() => void handleExportUSD()}
          />
          <ToolButton
            label="Analysis panel"
            icon={<PanelRight size={14} />}
            active={showAIPanel}
            variant="ghost"
            aria-label="PANEL"
            aria-pressed={showAIPanel}
            onClick={onToggleAIPanel}
          />
        </div>
      </div>
    </header>
  );
};
