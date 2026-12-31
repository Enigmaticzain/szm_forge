import React, { useMemo, useState } from 'react';
import {
  Activity, AlertTriangle, CheckCircle, Info, XCircle,
  Brain, ChevronDown, ChevronRight, Cpu, BarChart3, Gauge, Shield,
} from 'lucide-react';
import { useBackend } from '../store/BackendContext';
import { useProject } from '../store/ProjectContext';
import { useForgeStore } from '../store/ForgeStoreContext';
import { useTooltips } from '../store/TooltipContext';
import { tooltips } from '../data/tooltips';
import { PanelHeader } from './ui/PanelHeader';
import { analysisStatusLabel } from '../workshop/furnitureEngine';

type PanelTab = 'results' | 'telemetry' | 'ai' | 'solver';

const severityIcons = {
  info: <Info size={12} className="text-[var(--szm-info)]" />,
  success: <CheckCircle size={12} className="text-[var(--szm-success)]" />,
  warning: <AlertTriangle size={12} className="text-[var(--szm-warning)]" />,
  critical: <XCircle size={12} className="text-[var(--szm-danger)]" />,
};

const severityColors = {
  info: 'border-[var(--szm-border)] bg-[var(--szm-surface)]',
  success: 'border-[var(--szm-border)] bg-[var(--szm-surface)]',
  warning: 'border-[var(--szm-warning)] bg-[var(--szm-accent-soft)]',
  critical: 'border-[var(--szm-danger)] bg-[var(--szm-accent-soft)]',
};

function EmptyState({ icon, title, children }: { icon: React.ReactNode; title: string; children: React.ReactNode }) {
  return (
    <div className="m-3 border border-dashed border-[var(--szm-border-strong)] p-4 text-center">
      <div className="mx-auto mb-2 flex w-fit text-[var(--szm-text-muted)]">{icon}</div>
      <p className="text-[11px] font-medium text-[var(--szm-text-dim)]">{title}</p>
      <div className="mt-1 text-[11px] leading-relaxed text-[var(--szm-text-muted)]">{children}</div>
    </div>
  );
}

export const AnalysisPanel: React.FC = () => {
  const { simulation, remoteEnabled, remoteReachable, remoteDetail, offline } = useBackend();
  const { aiInsights: projectAI, limits: projectLimits, parts: projectParts } = useProject();
  const { simulationStatus, solverProgress } = useForgeStore();
  const { t } = useTooltips();
  const [activeTab, setActiveTab] = useState<PanelTab>('results');
  const [expandedInsight, setExpandedInsight] = useState<string | null>(null);

  const remoteComponents = useMemo(() => simulation?.components ?? [], [simulation]);
  const displayAI = useMemo(() => projectAI.map((insight, index) => ({
    id: `project-insight-${index}`,
    title: insight.title,
    description: insight.description,
    severity: insight.type === 'warning' ? 'critical' as const : 'info' as const,
    type: insight.type,
  })), [projectAI]);

  const tabs: { id: PanelTab; label: string; icon: React.ReactNode; tip: string }[] = [
    { id: 'results', label: 'Results', icon: <BarChart3 size={12} />, tip: tooltips.analysis.results },
    { id: 'telemetry', label: 'Telemetry', icon: <Activity size={12} />, tip: tooltips.analysis.telemetry },
    { id: 'ai', label: 'Insights', icon: <Brain size={12} />, tip: tooltips.analysis.ai },
    { id: 'solver', label: 'Solver', icon: <Cpu size={12} />, tip: tooltips.analysis.solver },
  ];

  const connectionLabel = !remoteEnabled || offline
    ? 'LOCAL ONLY'
    : remoteReachable ? 'REMOTE LIVE' : 'REMOTE UNAVAILABLE';

  return (
    <section className="szm-panel flex h-full min-h-0 flex-col" aria-label="Analysis panel">
      <PanelHeader
        title="Analysis"
        icon={<Gauge size={14} />}
        actions={<span className={`text-[10px] font-mono ${remoteReachable ? 'text-[var(--szm-success)]' : 'text-[var(--szm-text-muted)]'}`} title={remoteDetail}>{connectionLabel}</span>}
      />
      <div className="flex border-b border-[var(--szm-border)]" role="tablist" aria-label="Analysis views">
        {tabs.map(tab => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={activeTab === tab.id}
            onClick={() => setActiveTab(tab.id)}
            title={t(tab.tip)}
            className={`flex min-h-9 flex-1 items-center justify-center gap-1.5 border-b-2 px-1 text-[11px] font-medium ${activeTab === tab.id ? 'border-[var(--szm-accent)] bg-[var(--szm-accent-soft)] text-[var(--szm-accent)]' : 'border-transparent text-[var(--szm-text-muted)] hover:bg-[var(--szm-surface-raised)] hover:text-[var(--szm-text)]'}`}
          >
            {tab.icon}{tab.label}
          </button>
        ))}
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto" role="tabpanel">
        {activeTab === 'results' && (
          <div className="space-y-2 p-2">
            {projectParts.map((component, index) => {
              const ratio = typeof component.stressRatio === 'number' && Number.isFinite(component.stressRatio) ? component.stressRatio : null;
              const stress = typeof component.stress_MPa === 'number' && Number.isFinite(component.stress_MPa) ? component.stress_MPa : null;
              const yieldStrength = typeof component.yield_MPa === 'number' && Number.isFinite(component.yield_MPa) ? component.yield_MPa : null;
              const status = component.status === 'UNAVAILABLE' || ratio === null
                ? 'info'
                : ratio >= 1 || component.status === 'ABOVE_YIELD' || component.status === 'FAIL'
                  ? 'critical'
                  : ratio >= 0.8 || component.status === 'REVIEW_REQUIRED' || component.status === 'WARN'
                    ? 'warning'
                    : 'info';
              return (
                <article key={`project-${component.name}-${index}`} className={`border p-2.5 ${severityColors[status]}`}>
                  <div className="mb-1 flex items-center gap-1.5">
                    {severityIcons[status]}<span className="truncate text-[11px] font-medium text-[var(--szm-text-dim)]">{component.name}</span>
                  </div>
                  <div className="font-mono text-[14px] font-semibold text-[var(--szm-text)]">{stress === null ? 'Analysis unavailable' : <>{stress.toFixed(2)} <span className="text-[11px] font-normal">MPa</span></>}</div>
                  <p className="mt-1 text-[10px] text-[var(--szm-text-muted)]">Yield {yieldStrength === null ? '—' : `${yieldStrength.toFixed(0)} MPa`} · utilization {ratio === null ? '—' : `${(ratio * 100).toFixed(0)}%`} · {analysisStatusLabel(component.status, ratio)}</p>
                </article>
              );
            })}
            {remoteComponents.map((component, index) => {
              const status = component.stressRatio >= 1 || component.status === 'ABOVE_YIELD' || component.status === 'FAIL'
                ? 'critical'
                : component.stressRatio >= 0.8 || component.status === 'REVIEW_REQUIRED' || component.status === 'WARN'
                  ? 'warning'
                  : 'info';
              return (
                <article key={`remote-${component.name}-${index}`} className={`border p-2.5 ${severityColors[status]}`}>
                  <div className="mb-1 flex items-center gap-1.5">{severityIcons[status]}<span className="truncate text-[11px] font-medium text-[var(--szm-text-dim)]">{component.name}</span></div>
                  <div className="font-mono text-[14px] font-semibold text-[var(--szm-text)]">{component.stress_MPa.toFixed(2)} <span className="text-[11px] font-normal">MPa</span></div>
                  <p className="mt-1 text-[10px] text-[var(--szm-text-muted)]">{component.temperature_C.toFixed(1)} °C · ratio {component.stressRatio.toFixed(2)} · {analysisStatusLabel(component.status, component.stressRatio)}</p>
                </article>
              );
            })}
            {projectParts.length === 0 && remoteComponents.length === 0 && (
              <EmptyState icon={<BarChart3 size={18} />} title="No analysis results">
                Run a supported analysis to populate this panel with results from the active project or backend.
              </EmptyState>
            )}
          </div>
        )}

        {activeTab === 'telemetry' && (
          <div className="p-2">
            {!offline && remoteReachable && remoteComponents.length > 0 ? (
              <>
                <div className="mb-2 flex items-center justify-between px-1 text-[10px] text-[var(--szm-text-muted)]">
                  <span>Current backend snapshot</span><span>t = {simulation?.simTime ?? 0}s</span>
                </div>
                {remoteComponents.flatMap(component => [
                  { id: `${component.name}-stress`, label: `${component.name} · stress`, value: component.stress_MPa.toFixed(2), unit: 'MPa', tone: component.stressRatio > 0.8 ? 'warning' : 'info' },
                  { id: `${component.name}-temp`, label: `${component.name} · temperature`, value: component.temperature_C.toFixed(1), unit: '°C', tone: component.tempRatio > 0.8 ? 'warning' : 'info' },
                ]).map(row => (
                  <div key={row.id} className="mb-1 flex items-center justify-between border border-[var(--szm-border)] bg-[var(--szm-surface)] px-2.5 py-2">
                    <div><div className="text-[11px] text-[var(--szm-text-dim)]">{row.label}</div><div className="mt-0.5 text-[10px] text-[var(--szm-text-muted)]">Current solver value · no history stored</div></div>
                    <div className="text-right font-mono text-[13px] text-[var(--szm-text)]">{row.value} <span className="text-[10px] text-[var(--szm-text-muted)]">{row.unit}</span></div>
                  </div>
                ))}
              </>
            ) : (
              <EmptyState icon={<Activity size={18} />} title="No telemetry stream">
                Connect a backend with simulation output or a registered telemetry source. No sample sensor data is shown.
              </EmptyState>
            )}
          </div>
        )}

        {activeTab === 'ai' && (
          <div className="p-2">
            <div className="mb-2 px-1 text-[10px] leading-relaxed text-[var(--szm-text-muted)]">Project-provided insights have no calibrated confidence claim. Verify their source and evidence before changing geometry.</div>
            {displayAI.length === 0 ? (
              <EmptyState icon={<Brain size={18} />} title="No project insights">Insights appear after a real project analysis produces reviewable findings.</EmptyState>
            ) : displayAI.map(insight => (
              <article key={insight.id} className={`mb-2 border ${severityColors[insight.severity]}`}>
                <button type="button" onClick={() => setExpandedInsight(expandedInsight === insight.id ? null : insight.id)} className="flex w-full items-start gap-2 p-2.5 text-left" aria-expanded={expandedInsight === insight.id}>
                  <span className="mt-0.5 flex-shrink-0">{severityIcons[insight.severity]}</span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-[11px] font-semibold leading-snug text-[var(--szm-text)]">{insight.title}</span>
                    <span className="mt-1 block text-[10px] text-[var(--szm-text-muted)]">Source not calibrated · {insight.type}</span>
                  </span>
                  {expandedInsight === insight.id ? <ChevronDown size={12} className="flex-shrink-0 text-[var(--szm-text-muted)]" /> : <ChevronRight size={12} className="flex-shrink-0 text-[var(--szm-text-muted)]" />}
                </button>
                {expandedInsight === insight.id && <p className="border-t border-[var(--szm-border)] px-3 py-2 text-[11px] leading-relaxed text-[var(--szm-text-dim)]">{insight.description}</p>}
              </article>
            ))}
            {projectLimits.length > 0 && <div className="px-2 py-1 text-[10px] leading-relaxed text-[var(--szm-text-muted)]">Sampled approximate calculations only. These rows do not establish a safe operating load or a safety case.</div>}
          </div>
        )}

        {activeTab === 'solver' && (
          <div className="space-y-2 p-2">
            <div className="border border-[var(--szm-border)] bg-[var(--szm-surface)] p-3">
              <div className="flex items-center gap-2"><Shield size={13} className="text-[var(--szm-info)]" /><span className="text-[11px] font-semibold text-[var(--szm-text)]">Local run state</span></div>
              <div className="mt-2 flex items-center justify-between text-[11px]"><span className="text-[var(--szm-text-muted)]">Status</span><span className="font-mono text-[var(--szm-text)]">{simulationStatus}</span></div>
              <div className="mt-2 h-1.5 overflow-hidden bg-[var(--szm-border)]"><div className="h-full bg-[var(--szm-accent)]" style={{ width: `${Math.max(0, Math.min(100, solverProgress))}%` }} /></div>
              <div className="mt-1 text-right font-mono text-[10px] text-[var(--szm-text-muted)]">{solverProgress}%</div>
            </div>
            <div className="border border-[var(--szm-border)] bg-[var(--szm-surface)] p-3">
              <div className="flex items-center gap-2"><Cpu size={13} className="text-[var(--szm-info)]" /><span className="text-[11px] font-semibold text-[var(--szm-text)]">Backend snapshot</span></div>
              {simulation ? (
                <div className="mt-2 space-y-1 text-[11px]">
                  <div className="flex justify-between"><span className="text-[var(--szm-text-muted)]">Components</span><span className="font-mono">{simulation.componentCount}</span></div>
                  <div className="flex justify-between"><span className="text-[var(--szm-text-muted)]">Simulation time</span><span className="font-mono">{simulation.simTime}s</span></div>
                </div>
              ) : <p className="mt-2 text-[11px] leading-relaxed text-[var(--szm-text-muted)]">No backend metrics are available. Iteration, residual and resource values are not fabricated.</p>}
            </div>
          </div>
        )}
      </div>
    </section>
  );
};
