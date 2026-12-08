import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Search,
  Box,
  PenTool,
  Combine,
  Cpu,
  Factory,
  CircuitBoard,
  Layers,
  Brain,
  Eye,
  Grid3x3,
  Thermometer,
  Activity,
  Scissors,
  Play,
  Download,
  Import,
  Sun,
  Moon,
  Columns,
  PanelLeft,
  PanelRight,
  Sliders,
  TestTube,
  Wand2,
  GitMerge,
  BookMarked,
  Radio,
  LayoutGrid,
} from 'lucide-react';
import { useForgeStore } from '../store/ForgeStoreContext';
import { useTheme } from '../store/ThemeContext';
import { useProject } from '../store/ProjectContext';

interface CommandItem {
  id: string;
  category: 'Workspace' | 'CAD & Modeling' | 'Simulation & View' | 'System & Export';
  label: string;
  shortcut?: string;
  keywords: string;
  icon: React.ReactNode;
  action: () => void;
}

interface Props {
  isOpen: boolean;
  onClose: () => void;
  onRunSimulation: () => void;
  onExportUSD: () => void;
  onOpenSettings: () => void;
}

export const CommandPalette: React.FC<Props> = ({
  isOpen,
  onClose,
  onRunSimulation,
  onExportUSD,
  onOpenSettings,
}) => {
  const store = useForgeStore();
  const { colorScheme, toggleColorScheme } = useTheme();
  const { loadPreset } = useProject();
  const [query, setQuery] = useState('');
  const [selectedIndex, setSelectedIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  const commands: CommandItem[] = useMemo(
    () => [
      // Simulation & View
      {
        id: 'run-fea',
        category: 'Simulation & View',
        label: 'Solve FEA / Structural Analysis',
        shortcut: 'F5',
        keywords: 'solve run fea stress simulation structural',
        icon: <Play size={14} className="text-forge-accent" />,
        action: () => onRunSimulation(),
      },
      {
        id: 'view-shaded',
        category: 'Simulation & View',
        label: 'Render Mode: Shaded + CAD Edges',
        shortcut: 'V',
        keywords: 'shaded solid edges cad view render',
        icon: <Eye size={14} />,
        action: () => store.setRenderMode('shaded'),
      },
      {
        id: 'view-wireframe',
        category: 'Simulation & View',
        label: 'Render Mode: Wireframe Mesh',
        shortcut: 'W',
        keywords: 'wireframe mesh lines view',
        icon: <Grid3x3 size={14} />,
        action: () => store.setRenderMode('wireframe'),
      },
      {
        id: 'view-stress',
        category: 'Simulation & View',
        label: 'Probe Peak Stress / Von Mises Contour',
        shortcut: 'P',
        keywords: 'probe max peak stress von mises contour fea',
        icon: <Activity size={14} className="text-forge-orange" />,
        action: () => store.setRenderMode('stress'),
      },
      {
        id: 'view-thermal',
        category: 'Simulation & View',
        label: 'Probe Steady-State Thermal Contour (°C)',
        shortcut: 'T',
        keywords: 'probe temperature thermal heat contour',
        icon: <Thermometer size={14} className="text-forge-red" />,
        action: () => store.setRenderMode('thermal'),
      },
      {
        id: 'view-section',
        category: 'Simulation & View',
        label: 'Toggle X-Ray / Section Transparency',
        shortcut: 'X',
        keywords: 'section cut xray internal transparency',
        icon: <Scissors size={14} />,
        action: () => store.setRenderMode(store.renderMode === 'xray' ? 'shaded' : 'xray'),
      },
      {
        id: 'compare-split',
        category: 'Simulation & View',
        label: 'Toggle Split Compare View (Stress vs Thermal)',
        shortcut: 'Ctrl+D',
        keywords: 'compare split dual viewport load case side by side',
        icon: <Columns size={14} className="text-forge-accent" />,
        action: () => {
          store.toggleCompareMode();
          if (!store.compareMode) {
            store.setWorkspace('engineering');
          }
        },
      },
      // CAD & Modeling
      {
        id: 'import-cad',
        category: 'CAD & Modeling',
        label: 'Import STEP / STL / DXF CAD File',
        shortcut: 'Ctrl+I',
        keywords: 'import open step stp stl dxf cad brep',
        icon: <Import size={14} className="text-forge-green" />,
        action: () => store.setImportDialogOpen(true),
      },
      {
        id: 'preset-table',
        category: 'CAD & Modeling',
        label: 'Load Parametric Steel Table Assembly (200 kg)',
        keywords: 'preset table structural steel build sample',
        icon: <Box size={14} />,
        action: () => {
          void loadPreset('table', 'MAT-STEEL-STRUCT', 200);
          store.setWorkspace('engineering');
          store.showToast('Loaded Structural Steel Table Assembly (200 kg)');
        },
      },
      {
        id: 'preset-ladder',
        category: 'CAD & Modeling',
        label: 'Load Parametric Aluminum Ladder Assembly (120 kg)',
        keywords: 'preset ladder aluminum build sample',
        icon: <Box size={14} />,
        action: () => {
          void loadPreset('ladder', 'MAT-AL-6061', 120);
          store.setWorkspace('engineering');
          store.showToast('Loaded Al 6061-T6 Ladder Assembly (120 kg)');
        },
      },
      // Workspaces
      {
        id: 'ws-engineering',
        category: 'Workspace',
        label: 'Go to CAD Workbench & Model Tree',
        shortcut: 'Alt+1',
        keywords: 'cad workbench engineering model tree viewport',
        icon: <Box size={14} />,
        action: () => store.setWorkspace('engineering'),
      },
      {
        id: 'ws-geometry',
        category: 'Workspace',
        label: 'Go to Parametric Sketch & Direct Solid Modeling',
        shortcut: 'Alt+2',
        keywords: 'sketch geometry extrude revolve fillet solid 2d',
        icon: <PenTool size={14} />,
        action: () => store.setWorkspace('geometry'),
      },
      {
        id: 'ws-mechanical',
        category: 'Workspace',
        label: 'Go to Mechanical Gear Train & Structural Workshop',
        shortcut: 'Alt+3',
        keywords: 'mechanical gear assembly furniture workshop',
        icon: <Combine size={14} />,
        action: () => store.setWorkspace('mechanical'),
      },
      {
        id: 'ws-assembly',
        category: 'Workspace',
        label: 'Go to Multi-Body Assembly & Kinematic Mates',
        keywords: 'combined assembly mates joints kinematics clash',
        icon: <Combine size={14} />,
        action: () => store.setWorkspace('combined-assembly'),
      },
      {
        id: 'ws-simulation',
        category: 'Workspace',
        label: 'Go to Multiphysics FEA Simulation Engine',
        shortcut: 'Alt+4',
        keywords: 'simulation fea thermal modal cfd convergence',
        icon: <Cpu size={14} />,
        action: () => store.setWorkspace('simulation'),
      },
      {
        id: 'ws-testing',
        category: 'Workspace',
        label: 'Go to Component Stress & Thermal Testing Lab',
        shortcut: 'Alt+5',
        keywords: 'testing lab stress thermal bench',
        icon: <TestTube size={14} />,
        action: () => store.setWorkspace('testing-lab'),
      },
      {
        id: 'ws-manufacturing',
        category: 'Workspace',
        label: 'Go to CAM Toolpaths & CNC Manufacturing',
        shortcut: 'Alt+6',
        keywords: 'manufacturing cam cnc gcode toolpath dfm',
        icon: <Factory size={14} />,
        action: () => store.setWorkspace('manufacturing'),
      },
      {
        id: 'ws-circuit',
        category: 'Workspace',
        label: 'Go to Mechatronics & Electrical Circuit Lab',
        shortcut: 'Alt+7',
        keywords: 'electrical circuit pcb spice motor mechatronics',
        icon: <CircuitBoard size={14} />,
        action: () => store.setWorkspace('circuit-design'),
      },
      {
        id: 'ws-twin',
        category: 'Workspace',
        label: 'Go to Live Digital Twin Telemetry',
        shortcut: 'Alt+8',
        keywords: 'digital twin sensors live telemetry',
        icon: <Layers size={14} />,
        action: () => store.setWorkspace('digital-twin'),
      },
      {
        id: 'ws-ai',
        category: 'Workspace',
        label: 'Go to Engineering AI Co-Pilot & Trade Studies',
        shortcut: 'Alt+9',
        keywords: 'ai copilot assistant generative optimization',
        icon: <Brain size={14} />,
        action: () => store.setWorkspace('ai-assistant'),
      },
      {
        id: 'ws-text-cad',
        category: 'Workspace',
        label: 'Go to Text-to-CAD Parametric Generator',
        keywords: 'text to cad generative prompt part',
        icon: <Wand2 size={14} />,
        action: () => store.setWorkspace('text-to-cad'),
      },
      {
        id: 'ws-node',
        category: 'Workspace',
        label: 'Go to Visual Node Logic & Automation',
        keywords: 'node programming visual graph rules',
        icon: <GitMerge size={14} />,
        action: () => store.setWorkspace('node-programming'),
      },
      {
        id: 'ws-knowledge',
        category: 'Workspace',
        label: 'Go to Engineering Standards & Knowledge Base',
        keywords: 'knowledge base standards iso materials',
        icon: <BookMarked size={14} />,
        action: () => store.setWorkspace('knowledge-base'),
      },
      {
        id: 'ws-fleet',
        category: 'Workspace',
        label: 'Go to Fleet Command & Machine Telemetry',
        keywords: 'fleet command machines factory',
        icon: <Radio size={14} />,
        action: () => store.setWorkspace('fleet-command'),
      },
      {
        id: 'ws-cmd',
        category: 'Workspace',
        label: 'Go to System Overview & Command Center',
        shortcut: 'Alt+0',
        keywords: 'command center overview home status',
        icon: <LayoutGrid size={14} />,
        action: () => store.setWorkspace('command-center'),
      },
      // System & Export
      {
        id: 'export-usd',
        category: 'System & Export',
        label: 'Export Current Scene as OpenUSD (.usda)',
        shortcut: 'Ctrl+E',
        keywords: 'export save usd usda omniverse scene',
        icon: <Download size={14} />,
        action: () => onExportUSD(),
      },
      {
        id: 'toggle-theme',
        category: 'System & Export',
        label:
          colorScheme === 'slate'
            ? 'Switch Theme → Precision Daylight (Light Mode)'
            : 'Switch Theme → Workstation Slate (Dark Mode)',
        shortcut: 'Alt+T',
        keywords: 'theme light dark daylight slate color eye strain',
        icon: colorScheme === 'slate' ? <Sun size={14} /> : <Moon size={14} />,
        action: () => toggleColorScheme(),
      },
      {
        id: 'toggle-left-dock',
        category: 'System & Export',
        label: 'Toggle Left Model Tree Dock',
        shortcut: '[',
        keywords: 'left dock panel tree hide show maximize',
        icon: <PanelLeft size={14} />,
        action: () => store.toggleLeftPanel(),
      },
      {
        id: 'toggle-right-dock',
        category: 'System & Export',
        label: 'Toggle Right Engineering Inspector Dock',
        shortcut: ']',
        keywords: 'right dock panel inspector results hide show',
        icon: <PanelRight size={14} />,
        action: () => store.toggleAIPanel(),
      },
      {
        id: 'cycle-units',
        category: 'System & Export',
        label: `Cycle Engineering Units (Current: ${store.unitSystem})`,
        keywords: 'units mm m inch metric imperial',
        icon: <Sliders size={14} />,
        action: () => store.cycleUnitSystem(),
      },
      {
        id: 'open-settings',
        category: 'System & Export',
        label: 'Open Workstation Preferences & Shortcuts',
        shortcut: 'Ctrl+,',
        keywords: 'settings preferences shortcuts solver appearance',
        icon: <Sliders size={14} />,
        action: () => onOpenSettings(),
      },
    ],
    [colorScheme, loadPreset, onExportUSD, onOpenSettings, onRunSimulation, store, toggleColorScheme],
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return commands;
    return commands.filter(
      cmd =>
        cmd.label.toLowerCase().includes(q) ||
        cmd.category.toLowerCase().includes(q) ||
        cmd.keywords.includes(q),
    );
  }, [commands, query]);

  useEffect(() => {
    if (isOpen) {
      setQuery('');
      setSelectedIndex(0);
      requestAnimationFrame(() => inputRef.current?.focus());
    }
  }, [isOpen]);

  useEffect(() => {
    setSelectedIndex(0);
  }, [query]);

  if (!isOpen) return null;

  const executeItem = (item: CommandItem | undefined) => {
    if (!item) return;
    onClose();
    item.action();
  };

  return (
    <div
      className="fixed inset-0 z-[250] bg-black/50 flex items-start justify-center pt-[11vh] px-4"
      onClick={onClose}
    >
      <div
        className="w-full max-w-[580px] bg-forge-panel border border-forge-border rounded-lg shadow-2xl overflow-hidden animate-fade-in"
        onClick={e => e.stopPropagation()}
      >
        {/* Search Input Header */}
        <div className="flex items-center gap-2.5 px-3.5 py-2.5 border-b border-forge-border bg-forge-dark">
          <Search size={15} className="text-forge-accent flex-shrink-0" />
          <input
            ref={inputRef}
            value={query}
            onChange={e => setQuery(e.target.value)}
            onKeyDown={e => {
              if (e.key === 'ArrowDown') {
                e.preventDefault();
                setSelectedIndex(i => (filtered.length ? (i + 1) % filtered.length : 0));
              } else if (e.key === 'ArrowUp') {
                e.preventDefault();
                setSelectedIndex(i => (filtered.length ? (i - 1 + filtered.length) % filtered.length : 0));
              } else if (e.key === 'Enter') {
                e.preventDefault();
                executeItem(filtered[selectedIndex]);
              } else if (e.key === 'Escape') {
                e.preventDefault();
                onClose();
              }
            }}
            placeholder="Type a command, workspace, CAD feature, or render mode..."
            className="flex-1 bg-transparent text-[13px] text-forge-text placeholder-forge-text-muted outline-none"
          />
          <span className="kbd-badge">ESC</span>
        </div>

        {/* Filtered Command List */}
        <div className="max-h-[360px] overflow-y-auto py-1.5">
          {filtered.length === 0 ? (
            <div className="px-4 py-8 text-center text-xs text-forge-text-muted">
              No matching engineering commands for "{query}".
            </div>
          ) : (
            filtered.map((item, idx) => {
              const isSelected = idx === selectedIndex;
              return (
                <button
                  key={item.id}
                  type="button"
                  onMouseEnter={() => setSelectedIndex(idx)}
                  onClick={() => executeItem(item)}
                  className={`w-full flex items-center gap-3 px-3.5 py-2 text-left transition-colors ${
                    isSelected
                      ? 'bg-forge-accent/15 text-forge-text border-l-2 border-forge-accent'
                      : 'text-forge-text-dim hover:bg-forge-surface border-l-2 border-transparent'
                  }`}
                >
                  <span className={isSelected ? 'text-forge-accent' : 'text-forge-text-muted'}>
                    {item.icon}
                  </span>
                  <div className="flex-1 min-w-0">
                    <div className="text-[12px] font-medium truncate text-forge-text">{item.label}</div>
                    <div className="text-[10px] text-forge-text-muted">{item.category}</div>
                  </div>
                  {item.shortcut && <span className="kbd-badge">{item.shortcut}</span>}
                </button>
              );
            })
          )}
        </div>

        {/* Footer Hint */}
        <div className="px-3.5 py-1.5 border-t border-forge-border bg-forge-dark flex items-center justify-between text-[10px] text-forge-text-muted font-mono">
          <span>↑↓ Navigate · ↵ Execute · ESC Close</span>
          <span>SZM Forge Pro Quick Dispatch</span>
        </div>
      </div>
    </div>
  );
};
