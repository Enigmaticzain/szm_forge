import React from 'react';
import {
  Box,
  PenTool,
  Combine,
  Cpu,
  Factory,
  CircuitBoard,
  Layers,
  Brain,
  LayoutGrid,
  Settings,
  Sun,
  Moon,
  Command,
  TestTube,
} from 'lucide-react';
import { WorkspaceMode } from '../types';
import { useForgeStore } from '../store/ForgeStoreContext';
import { useTheme } from '../store/ThemeContext';

interface RailItem {
  id: WorkspaceMode;
  label: string;
  shortcut: string;
  icon: React.ReactNode;
  matchIds?: WorkspaceMode[];
}

const RAIL_ITEMS: RailItem[] = [
  {
    id: 'engineering',
    label: 'CAD Workbench & Model Tree',
    shortcut: '1',
    icon: <Box size={16} strokeWidth={1.8} />,
  },
  {
    id: 'geometry',
    label: 'Parametric Sketch & Geometry',
    shortcut: '2',
    icon: <PenTool size={16} strokeWidth={1.8} />,
    matchIds: ['geometry', 'components', 'text-to-cad'],
  },
  {
    id: 'mechanical',
    label: 'Mechanical & Assembly Mates',
    shortcut: '3',
    icon: <Combine size={16} strokeWidth={1.8} />,
    matchIds: ['mechanical', 'combined-assembly'],
  },
  {
    id: 'simulation',
    label: 'Multiphysics FEA Simulation',
    shortcut: '4',
    icon: <Cpu size={16} strokeWidth={1.8} />,
  },
  {
    id: 'testing-lab',
    label: 'Stress & Thermal Testing Lab',
    shortcut: '5',
    icon: <TestTube size={16} strokeWidth={1.8} />,
  },
  {
    id: 'manufacturing',
    label: 'CAM Toolpaths & Manufacturing',
    shortcut: '6',
    icon: <Factory size={16} strokeWidth={1.8} />,
  },
  {
    id: 'circuit-design',
    label: 'Mechatronics & Electro-Thermal',
    shortcut: '7',
    icon: <CircuitBoard size={16} strokeWidth={1.8} />,
    matchIds: ['circuit-design', 'chemistry-lab', 'optics', 'robotics'],
  },
  {
    id: 'digital-twin',
    label: 'Live Digital Twin & Telemetry',
    shortcut: '8',
    icon: <Layers size={16} strokeWidth={1.8} />,
    matchIds: ['digital-twin', 'fleet-command'],
  },
  {
    id: 'ai-assistant',
    label: 'Engineering AI Co-Pilot',
    shortcut: '9',
    icon: <Brain size={16} strokeWidth={1.8} />,
    matchIds: ['ai-assistant', 'knowledge-base', 'node-programming'],
  },
  {
    id: 'command-center',
    label: 'System Overview & Command Center',
    shortcut: '0',
    icon: <LayoutGrid size={16} strokeWidth={1.8} />,
  },
];

interface Props {
  onOpenSettings: () => void;
}

export const ActivityRail: React.FC<Props> = ({ onOpenSettings }) => {
  const { workspace, setWorkspace, setCommandPaletteOpen } = useForgeStore();
  const { colorScheme, toggleColorScheme } = useTheme();

  return (
    <aside
      aria-label="Engineering Workspaces"
      className="w-[40px] flex-shrink-0 bg-forge-dark border-r border-forge-border flex flex-col items-center py-1.5 justify-between select-none z-40"
    >
      <div className="flex flex-col items-center gap-0.5 w-full px-1">
        {RAIL_ITEMS.map(item => {
          const isActive = item.matchIds
            ? item.matchIds.includes(workspace)
            : workspace === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setWorkspace(item.id)}
              title={`${item.label} [Alt+${item.shortcut}]`}
              aria-label={item.label}
              className={`relative w-8 h-8 rounded flex items-center justify-center transition-colors ${
                isActive
                  ? 'bg-forge-accent/15 text-forge-accent'
                  : 'text-forge-text-muted hover:text-forge-text hover:bg-forge-surface'
              }`}
            >
              {isActive && (
                <span className="absolute left-0 top-1.5 bottom-1.5 w-[2.5px] rounded-r bg-forge-accent" />
              )}
              {item.icon}
            </button>
          );
        })}
      </div>

      <div className="flex flex-col items-center gap-1 w-full px-1 pt-2 border-t border-forge-border/70">
        <button
          type="button"
          onClick={() => setCommandPaletteOpen(true)}
          title="Command Palette [Ctrl+K]"
          aria-label="Open Command Palette"
          className="w-8 h-8 rounded flex items-center justify-center text-forge-text-muted hover:text-forge-text hover:bg-forge-surface transition-colors"
        >
          <Command size={15} strokeWidth={1.8} />
        </button>

        <button
          type="button"
          onClick={toggleColorScheme}
          title={
            colorScheme === 'slate'
              ? 'Switch to Precision Daylight (Light Mode) [Alt+T]'
              : 'Switch to Workstation Slate (Dark Mode) [Alt+T]'
          }
          aria-label="Toggle Light/Dark Engineering Theme"
          className="w-8 h-8 rounded flex items-center justify-center text-forge-text-muted hover:text-forge-text hover:bg-forge-surface transition-colors"
        >
          {colorScheme === 'slate' ? <Sun size={15} strokeWidth={1.8} /> : <Moon size={15} strokeWidth={1.8} />}
        </button>

        <button
          type="button"
          onClick={onOpenSettings}
          title="Workstation Settings"
          aria-label="Workstation Settings"
          className="w-8 h-8 rounded flex items-center justify-center text-forge-text-muted hover:text-forge-text hover:bg-forge-surface transition-colors"
        >
          <Settings size={15} strokeWidth={1.8} />
        </button>
      </div>
    </aside>
  );
};
