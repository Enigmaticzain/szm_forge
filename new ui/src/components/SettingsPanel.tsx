import React, { useEffect, useState } from 'react';
import {
  Settings, X, Monitor, Cpu, Palette, Accessibility, Sun, Moon,
  Keyboard, LayoutGrid,
  Play, Pause, RotateCcw,
} from 'lucide-react';
import { useTheme } from '../store/ThemeContext';
import { formatUiBuild } from '../buildInfo';
import { useTooltips } from '../store/TooltipContext';
import { useWorkspacePresets } from '../store/useWorkspacePresets';
import { useForgeStore } from '../store/ForgeStoreContext';
import { ToolButton } from './ui/ToolButton';

interface Props {
  isOpen: boolean;
  onClose: () => void;
}

type SettingsTab = 'appearance' | 'display' | 'accessibility' | 'solver' | 'shortcuts' | 'workspaces';

const tabs: { id: SettingsTab; label: string; icon: React.ReactNode }[] = [
  { id: 'appearance', label: 'Appearance', icon: <Palette size={15} /> },
  { id: 'display', label: 'Display', icon: <Monitor size={15} /> },
  { id: 'accessibility', label: 'Accessibility', icon: <Accessibility size={15} /> },
  { id: 'solver', label: 'Solver state', icon: <Cpu size={15} /> },
  { id: 'shortcuts', label: 'Shortcuts', icon: <Keyboard size={15} /> },
  { id: 'workspaces', label: 'Workspaces', icon: <LayoutGrid size={15} /> },
];

const Toggle: React.FC<{ enabled: boolean; onChange: () => void; label: string }> = ({ enabled, onChange, label }) => (
  <button type="button" role="switch" aria-checked={enabled} aria-label={label} onClick={onChange} className="szm-switch" data-enabled={enabled}>
    <span className="szm-switch-thumb" />
  </button>
);

const SettingRow: React.FC<{ label: string; description?: string; control: React.ReactNode }> = ({ label, description, control }) => (
  <div className="flex items-center justify-between gap-4 border-b border-[var(--szm-border)] py-3 last:border-b-0">
    <div className="min-w-0"><div className="text-[12px] font-medium text-[var(--szm-text)]">{label}</div>{description && <p className="mt-1 text-[11px] leading-relaxed text-[var(--szm-text-muted)]">{description}</p>}</div>
    <div className="flex flex-shrink-0 items-center">{control}</div>
  </div>
);

export const SettingsPanel: React.FC<Props> = ({ isOpen, onClose }) => {
  const [activeTab, setActiveTab] = useState<SettingsTab>('appearance');
  const {
    colorMode, setColorMode,
    highContrast, setHighContrast, reducedMotion, setReducedMotion,
  } = useTheme();
  const { showTooltips, setShowTooltips } = useTooltips();
  const store = useForgeStore();
  const { presets, savePreset, deletePreset } = useWorkspacePresets();
  const [newWsName, setNewWsName] = useState('');

  useEffect(() => {
    if (!isOpen) return undefined;
    const handleEscape = (event: KeyboardEvent) => { if (event.key === 'Escape') onClose(); };
    document.addEventListener('keydown', handleEscape);
    return () => document.removeEventListener('keydown', handleEscape);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const saveCurrentPreset = () => {
    savePreset({
      name: newWsName.trim() || `Workspace ${presets.length + 1}`,
      workspace: store.workspace,
      renderMode: store.renderMode,
      leftPanelWidth: store.leftPanelWidth,
      rightPanelWidth: store.rightPanelWidth,
      timelineHeight: store.timelineHeight,
      showAIPanel: store.showAIPanel,
      showTimeline: store.showTimeline,
    });
    setNewWsName('');
    store.showToast('Workspace preset saved.');
  };

  const loadPreset = (preset: (typeof presets)[number]) => {
    store.setWorkspace(preset.workspace);
    store.setRenderMode(preset.renderMode);
    store.setLeftPanelWidth(preset.leftPanelWidth);
    store.setRightPanelWidth(preset.rightPanelWidth);
    store.setTimelineHeight(preset.timelineHeight);
    if (preset.showAIPanel !== store.showAIPanel) store.toggleAIPanel();
    if (preset.showTimeline !== store.showTimeline) store.toggleTimeline();
    store.showToast(`Loaded workspace: ${preset.name}`);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label="Settings">
      <button type="button" aria-label="Close settings backdrop" className="absolute inset-0 cursor-default bg-black/55" onClick={onClose} />
      <div className="relative flex h-[min(560px,calc(100vh-32px))] w-[min(780px,calc(100vw-32px))] overflow-hidden border border-[var(--szm-border-strong)] bg-[var(--szm-panel)]">
        <aside className="flex w-[190px] flex-shrink-0 flex-col border-r border-[var(--szm-border)] bg-[var(--szm-surface)]">
          <div className="flex min-h-12 items-center gap-2 border-b border-[var(--szm-border)] px-4"><Settings size={16} className="text-[var(--szm-accent)]" /><span className="text-[12px] font-semibold">Settings</span></div>
          <nav className="flex-1 space-y-0.5 overflow-y-auto p-2" aria-label="Settings sections">
            {tabs.map(tab => <button key={tab.id} type="button" onClick={() => setActiveTab(tab.id)} className={`flex min-h-9 w-full items-center gap-2 border-l-2 px-3 text-left text-[11px] ${activeTab === tab.id ? 'border-[var(--szm-accent)] bg-[var(--szm-accent-soft)] text-[var(--szm-accent)]' : 'border-transparent text-[var(--szm-text-dim)] hover:bg-[var(--szm-surface-raised)] hover:text-[var(--szm-text)]'}`}>{tab.icon}{tab.label}</button>)}
          </nav>
          <div className="border-t border-[var(--szm-border)] p-3 font-mono text-[9px] leading-relaxed text-[var(--szm-text-muted)]" data-testid="settings-build-identity">SZM Forge {formatUiBuild()}</div>
        </aside>

        <section className="flex min-w-0 flex-1 flex-col">
          <header className="flex min-h-12 items-center justify-between border-b border-[var(--szm-border)] px-4">
            <h2 className="m-0 text-[13px] font-semibold">{tabs.find(tab => tab.id === activeTab)?.label}</h2>
            <button type="button" onClick={onClose} aria-label="Close settings" className="p-1.5 text-[var(--szm-text-muted)] hover:text-[var(--szm-text)]"><X size={16} /></button>
          </header>
          <div className="min-h-0 flex-1 overflow-y-auto p-4">
            {activeTab === 'appearance' && (
              <div className="space-y-5">
                <section><h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[var(--szm-text-dim)]">Color palette</h3><p className="mb-3 text-[11px] leading-relaxed text-[var(--szm-text-muted)]">One project-aware workbench with two palettes. The legacy demo dashboard is not a supported theme.</p><div className="grid gap-2 sm:grid-cols-2">
                  <ToolButton label="Dark graphite" icon={<Moon size={14} />} active={colorMode === 'dark'} onClick={() => setColorMode('dark')} />
                  <ToolButton label="Light porcelain" icon={<Sun size={14} />} active={colorMode === 'light'} onClick={() => setColorMode('light')} />
                </div><p className="mt-2 text-[11px] leading-relaxed text-[var(--szm-text-muted)]">Both palettes use the same SZM tokens across workspaces and dialogs.</p></section>
              </div>
            )}

            {activeTab === 'display' && (
              <section><h3 className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--szm-text-dim)]">Viewport and panels</h3>
                <SettingRow label="Engineering grid" description="Show the metric grid in the 3D viewport." control={<Toggle label="Engineering grid" enabled={store.showViewportGrid} onChange={store.toggleViewportGrid} />} />
                <SettingRow label="Render mode" description="Choose the active viewport visualization." control={<select aria-label="Settings render mode" value={store.renderMode} onChange={event => store.setRenderMode(event.target.value as typeof store.renderMode)} className="h-8 border border-[var(--szm-border)] bg-[var(--szm-surface-raised)] px-2 text-[11px]"><option value="shaded">Shaded</option><option value="wireframe">Wireframe</option><option value="xray">X-ray</option><option value="thermal">Thermal</option><option value="stress">Stress</option><option value="electrical">Electrical</option><option value="raytraced">Raytraced</option></select>} />
                <SettingRow label="Analysis panel" description="Show or hide the right-hand analysis dock." control={<Toggle label="Analysis panel" enabled={store.showAIPanel} onChange={store.toggleAIPanel} />} />
                <SettingRow label="Session timeline" description="Show real session events along the bottom edge." control={<Toggle label="Session timeline" enabled={store.showTimeline} onChange={store.toggleTimeline} />} />
              </section>
            )}

            {activeTab === 'accessibility' && (
              <section><h3 className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--szm-text-dim)]">Readability and motion</h3>
                <SettingRow label="High contrast" description="Strengthen text and border contrast in both palettes." control={<Toggle label="High contrast" enabled={highContrast} onChange={() => setHighContrast(!highContrast)} />} />
                <SettingRow label="Reduced motion" description="Disable non-essential transitions and viewport animation." control={<Toggle label="Reduced motion" enabled={reducedMotion} onChange={() => setReducedMotion(!reducedMotion)} />} />
                <SettingRow label="Tooltips" description="Show contextual help on supported controls." control={<Toggle label="Tooltips" enabled={showTooltips} onChange={() => setShowTooltips(!showTooltips)} />} />
                <p className="mt-4 text-[11px] leading-relaxed text-[var(--szm-text-muted)]">Keyboard focus is always visible. Shortcuts are listed in the Shortcuts section.</p>
              </section>
            )}

            {activeTab === 'solver' && (
              <section><h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[var(--szm-text-dim)]">Current local run</h3><div className="border border-[var(--szm-border)] bg-[var(--szm-surface)] p-3">
                <div className="flex items-center justify-between text-[12px]"><span className="text-[var(--szm-text-muted)]">Status</span><span className="font-mono capitalize">{store.simulationStatus}</span></div>
                <div className="mt-3 h-1.5 bg-[var(--szm-border)]"><div className="h-full bg-[var(--szm-accent)]" style={{ width: `${Math.max(0, Math.min(100, store.solverProgress))}%` }} /></div>
                <div className="mt-1 text-right font-mono text-[10px] text-[var(--szm-text-muted)]">{store.solverProgress}%</div>
                <div className="mt-3 flex flex-wrap gap-2">
                  <ToolButton label={store.simulationPaused ? 'Resume' : 'Pause'} icon={store.simulationPaused ? <Play size={13} /> : <Pause size={13} />} disabled={store.simulationStatus === 'idle' || store.simulationStatus === 'complete'} onClick={store.simulationPaused ? store.resumeSimulation : store.pauseSimulation} />
                  <ToolButton label="Reset" icon={<RotateCcw size={13} />} onClick={store.resetSimulation} />
                </div>
                <p className="mt-3 text-[11px] leading-relaxed text-[var(--szm-text-muted)]">Solver settings belong to the active analysis workflow; no unsupported global tolerances are shown here.</p>
              </div></section>
            )}

            {activeTab === 'shortcuts' && (
              <section><h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[var(--szm-text-dim)]">Available shortcuts</h3><div className="space-y-1">
                {[
                  ['Save project', 'Ctrl / Cmd + S'], ['Import geometry', 'Alt + I'], ['Run simulation', 'Alt + R'], ['Engineering workspace', 'Alt + 1'], ['Geometry studio', 'Alt + 2'], ['Simulation workspace', 'Alt + 3'],
                ].map(([action, keys]) => <div key={action} className="flex items-center justify-between border-b border-[var(--szm-border)] py-2 text-[11px]"><span>{action}</span><kbd className="border border-[var(--szm-border)] bg-[var(--szm-surface-raised)] px-2 py-1 font-mono text-[10px] text-[var(--szm-accent)]">{keys}</kbd></div>)}
              </div></section>
            )}

            {activeTab === 'workspaces' && (
              <div className="space-y-4">
                <section><h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[var(--szm-text-dim)]">Save current layout</h3><div className="flex gap-2"><input aria-label="Workspace preset name" value={newWsName} onChange={event => setNewWsName(event.target.value)} onKeyDown={event => { if (event.key === 'Enter') saveCurrentPreset(); }} placeholder={`Workspace ${presets.length + 1}`} className="min-w-0 flex-1 border border-[var(--szm-border)] bg-[var(--szm-surface-raised)] px-3 py-2 text-[11px]" /><ToolButton label="Save" variant="primary" onClick={saveCurrentPreset} /></div></section>
                <section><h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[var(--szm-text-dim)]">Saved presets</h3>{presets.length === 0 ? <p className="text-[11px] text-[var(--szm-text-muted)]">No presets saved yet.</p> : <div className="space-y-1">{presets.map(preset => <div key={preset.id} className="flex items-center justify-between gap-2 border-b border-[var(--szm-border)] py-2"><div className="min-w-0"><div className="truncate text-[11px] font-medium">{preset.name}</div><div className="mt-1 font-mono text-[10px] text-[var(--szm-text-muted)]">{preset.workspace} · {preset.renderMode}</div></div><div className="flex gap-1"><ToolButton label="Load" className="!min-h-7 !px-2 !text-[10px]" onClick={() => loadPreset(preset)} /><button type="button" aria-label={`Delete ${preset.name}`} className="p-1.5 text-[var(--szm-text-muted)] hover:text-[var(--szm-danger)]" onClick={() => deletePreset(preset.id)}><X size={13} /></button></div></div>)}</div>}</section>
              </div>
            )}

          </div>
        </section>
      </div>
    </div>
  );
};
