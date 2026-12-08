import React, { useMemo, useState } from 'react';
import { telemetryData, solverMetrics } from '../data/mockData';
import {
  Activity,
  TrendingUp,
  TrendingDown,
  Minus,
  AlertTriangle,
  CheckCircle,
  Info,
  XCircle,
  Brain,
  ChevronDown,
  ChevronRight,
  Cpu,
  BarChart3,
  Gauge,
  Lightbulb,
  Shield,
  Sliders,
} from 'lucide-react';
import { useBackend } from '../store/BackendContext';
import { useProject } from '../store/ProjectContext';
import { useTooltips } from '../store/TooltipContext';
import { tooltips } from '../data/tooltips';
import { useForgeStore } from '../store/ForgeStoreContext';

type PanelTab = 'results' | 'loads' | 'telemetry' | 'ai' | 'solver';

const severityIcons = {
  info: <Info size={12} className="text-forge-accent" />,
  success: <CheckCircle size={12} className="text-forge-green" />,
  warning: <AlertTriangle size={12} className="text-forge-yellow" />,
  critical: <XCircle size={12} className="text-forge-red" />,
};

const severityColors = {
  info: 'border-forge-accent/25 bg-forge-accent/5',
  success: 'border-forge-green/25 bg-forge-green/5',
  warning: 'border-forge-yellow/25 bg-forge-yellow/5',
  critical: 'border-forge-red/25 bg-forge-red/5',
};

const trendIcons = {
  up: <TrendingUp size={11} className="text-forge-red" />,
  down: <TrendingDown size={11} className="text-forge-yellow" />,
  stable: <Minus size={11} className="text-forge-green" />,
};

const MiniSparkline: React.FC<{ data: number[]; color: string }> = ({ data, color }) => {
  const max = Math.max(...data);
  const min = Math.min(...data);
  const range = max - min || 1;
  const w = 64;
  const h = 20;
  const points = data
    .map((v, i) => `${(i / (data.length - 1)) * w},${h - ((v - min) / range) * (h - 4) - 2}`)
    .join(' ');

  return (
    <svg width={w} height={h} className="flex-shrink-0">
      <polyline
        points={points}
        fill="none"
        stroke={color}
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
};

export const AnalysisPanel: React.FC = () => {
  const { connected, simulation } = useBackend();
  const store = useForgeStore();
  const {
    project,
    aiInsights: projectAI,
    limits: projectLimits,
    parts: projectParts,
    applyLoad,
    measureLimits,
    improveWithAI,
  } = useProject();

  const displayAI = projectAI.map((ins, i) => ({
    id: `proj-ai-${i}`,
    type: (ins.type === 'optimization'
      ? 'optimization'
      : ins.type === 'warning'
        ? 'warning'
        : 'recommendation') as 'optimization' | 'warning' | 'recommendation' | 'diagnostic',
    title: ins.title,
    description: ins.description,
    confidence: ins.confidence,
    severity: (ins.type === 'warning' ? 'critical' : 'info') as
      | 'info'
      | 'warning'
      | 'critical'
      | 'success',
    timestamp: 'just now',
  }));

  const { t } = useTooltips();
  const [activeTab, setActiveTab] = useState<PanelTab>('results');
  const [expandedInsight, setExpandedInsight] = useState<string | null>('proj-ai-0');
  const [loadDraft, setLoadDraft] = useState<number>(project?.loadKg ?? 200);

  // Aggregate real KPI summary from solved parts or connected C++ components
  const activeComponents = useMemo(() => {
    if (projectParts.length > 0) {
      return projectParts.map(p => ({
        name: p.name,
        stressMPa: p.stress_MPa,
        yieldMPa: p.yield_MPa,
        ratio: p.stressRatio,
        status: p.status,
      }));
    }
    if (connected && simulation?.components?.length) {
      return simulation.components.map(c => ({
        name: c.name,
        stressMPa: c.stress_MPa,
        yieldMPa: c.stressRatio > 0 ? c.stress_MPa / c.stressRatio : 250,
        ratio: c.stressRatio,
        status: c.status,
      }));
    }
    return [];
  }, [connected, projectParts, simulation]);

  const kpiSummary = useMemo(() => {
    if (activeComponents.length === 0) return null;
    const maxStress = Math.max(...activeComponents.map(c => c.stressMPa));
    const maxRatio = Math.max(...activeComponents.map(c => c.ratio), 0.001);
    const minFos = Math.min(99.9, 1 / maxRatio);
    const overallPass = maxRatio < 1.0;
    const overallWarn = maxRatio >= 0.8 && maxRatio < 1.0;
    return {
      maxStress,
      maxRatio,
      minFos,
      overallStatus: !overallPass ? 'FAIL' : overallWarn ? 'WARN' : 'PASS',
    };
  }, [activeComponents]);

  const tabs: { id: PanelTab; label: string; icon: React.ReactNode; tip: string }[] = [
    { id: 'results', label: 'Results', icon: <BarChart3 size={11} />, tip: tooltips.analysis.results },
    { id: 'loads', label: 'Loads', icon: <Sliders size={11} />, tip: 'Applied forces, boundary conditions & limit sweeps' },
    { id: 'telemetry', label: 'Telemetry', icon: <Activity size={11} />, tip: tooltips.analysis.telemetry },
    { id: 'ai', label: 'Co-Pilot', icon: <Brain size={11} />, tip: tooltips.analysis.ai },
    { id: 'solver', label: 'Solver', icon: <Cpu size={11} />, tip: tooltips.analysis.solver },
  ];

  return (
    <div className="h-full flex flex-col bg-forge-panel border-l border-forge-border">
      {/* Header */}
      <div className="h-[34px] px-3 border-b border-forge-border flex items-center gap-2 bg-forge-dark">
        <Gauge size={13} className="text-forge-accent" />
        <span className="text-[11px] font-semibold tracking-wider text-forge-text">
          ENGINEERING INSPECTOR
        </span>
        <span
          className={`ml-auto px-1.5 py-0.5 rounded text-[9.5px] font-mono border ${
            connected
              ? 'text-forge-green border-forge-green/30 bg-forge-green/10'
              : 'text-forge-text-dim border-forge-border bg-forge-surface'
          }`}
          title={t(connected ? tooltips.backend.connected : tooltips.backend.offline)}
        >
          {connected ? 'ENGINE LIVE' : 'LOCAL SOLVER'}
        </span>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-forge-border bg-forge-dark/50 px-1 pt-1 gap-0.5">
        {tabs.map(tab => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setActiveTab(tab.id)}
            title={t(tab.tip)}
            aria-label={t(tab.tip)}
            className={`flex-1 flex items-center justify-center gap-1 py-1.5 text-[11px] font-medium rounded-t transition-colors border-b-2 ${
              activeTab === tab.id
                ? 'text-forge-accent border-forge-accent bg-forge-panel'
                : 'text-forge-text-dim border-transparent hover:text-forge-text hover:bg-forge-surface/60'
            }`}
          >
            {tab.icon}
            <span>{tab.label}</span>
          </button>
        ))}
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto">
        {activeTab === 'results' && (
          <div className="p-2.5 space-y-3">
            {kpiSummary ? (
              <>
                {/* Safety & Stress Summary KPI Cards (from Previews 1, 3, 7) */}
                <div>
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="text-[10px] font-semibold tracking-wider text-forge-text-muted uppercase">
                      Safety & Stress Summary
                    </span>
                    <span
                      className={`px-1.5 py-0.5 rounded text-[10px] font-mono font-semibold ${
                        kpiSummary.overallStatus === 'PASS'
                          ? 'bg-forge-green/15 text-forge-green border border-forge-green/30'
                          : kpiSummary.overallStatus === 'WARN'
                            ? 'bg-forge-yellow/15 text-forge-yellow border border-forge-yellow/30'
                            : 'bg-forge-red/15 text-forge-red border border-forge-red/30'
                      }`}
                    >
                      ● {kpiSummary.overallStatus}
                    </span>
                  </div>
                  <div className="grid grid-cols-3 gap-1.5">
                    <div className="p-2 rounded border border-forge-border bg-forge-surface/60">
                      <div className="text-[10px] text-forge-text-muted">Min FOS</div>
                      <div className="text-[15px] font-bold font-mono text-forge-text mt-0.5">
                        {kpiSummary.minFos >= 20 ? '>20' : kpiSummary.minFos.toFixed(2)}
                      </div>
                      <div className="text-[9.5px] font-mono text-forge-green">Target ≥ 1.5</div>
                    </div>
                    <div className="p-2 rounded border border-forge-border bg-forge-surface/60">
                      <div className="text-[10px] text-forge-text-muted">Peak σ (VM)</div>
                      <div className="text-[15px] font-bold font-mono text-forge-text mt-0.5">
                        {kpiSummary.maxStress.toFixed(2)}
                      </div>
                      <div className="text-[9.5px] font-mono text-forge-text-muted">MPa</div>
                    </div>
                    <div className="p-2 rounded border border-forge-border bg-forge-surface/60">
                      <div className="text-[10px] text-forge-text-muted">Max Util</div>
                      <div className="text-[15px] font-bold font-mono text-forge-text mt-0.5">
                        {(kpiSummary.maxRatio * 100).toFixed(0)}%
                      </div>
                      <div className="text-[9.5px] font-mono text-forge-text-muted">of Yield</div>
                    </div>
                  </div>
                </div>

                {/* Component Utilization Matrix & Bars (from Previews 1 & 4) */}
                <div>
                  <div className="text-[10px] font-semibold tracking-wider text-forge-text-muted uppercase mb-1.5">
                    Component Utilization ({activeComponents.length})
                  </div>
                  <div className="border border-forge-border rounded overflow-hidden divide-y divide-forge-border/60">
                    {activeComponents.map((comp, i) => {
                      const utilPct = Math.min(100, Math.max(2, comp.ratio * 100));
                      const barColor =
                        comp.status === 'FAIL' || comp.ratio >= 1
                          ? 'bg-forge-red'
                          : comp.ratio > 0.8
                            ? 'bg-forge-yellow'
                            : 'bg-forge-accent';
                      const badgeStyle =
                        comp.status === 'FAIL' || comp.ratio >= 1
                          ? 'text-forge-red bg-forge-red/10 border-forge-red/30'
                          : comp.ratio > 0.8
                            ? 'text-forge-yellow bg-forge-yellow/10 border-forge-yellow/30'
                            : 'text-forge-green bg-forge-green/10 border-forge-green/30';

                      return (
                        <div key={`${comp.name}-${i}`} className="p-2 bg-forge-surface/30 hover:bg-forge-surface/70 transition-colors">
                          <div className="flex items-center justify-between text-[11.5px] mb-1">
                            <span className="font-medium text-forge-text truncate">{comp.name}</span>
                            <div className="flex items-center gap-2 font-mono">
                              <span className="text-forge-text">{comp.stressMPa.toFixed(2)} MPa</span>
                              <span className={`px-1 py-0.2 rounded text-[9.5px] border ${badgeStyle}`}>
                                {comp.status === 'SAFE' ? 'PASS' : comp.status}
                              </span>
                            </div>
                          </div>
                          <div className="flex items-center gap-2">
                            <div className="flex-1 h-1.5 rounded-full bg-forge-dark overflow-hidden">
                              <div className={`h-full rounded-full ${barColor}`} style={{ width: `${utilPct}%` }} />
                            </div>
                            <span className="w-16 text-right text-[10px] font-mono text-forge-text-muted">
                              {(comp.ratio * 100).toFixed(0)}% / {comp.yieldMPa.toFixed(0)}
                            </span>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </>
            ) : (
              <div className="p-4 text-center border border-dashed border-forge-border rounded-md bg-forge-surface/30">
                <BarChart3 size={18} className="mx-auto text-forge-text-muted mb-2" />
                <p className="text-[12px] font-medium text-forge-text">No FEA Results Computed Yet</p>
                <p className="text-[11px] text-forge-text-dim leading-relaxed mt-1">
                  Load or build an assembly in the Model Tree, then press{' '}
                  <span className="kbd-badge">F5</span> or <strong>Solve FEA</strong> to compute Von Mises stress and safety factors.
                </p>
              </div>
            )}
          </div>
        )}

        {activeTab === 'loads' && (
          <div className="p-2.5 space-y-3">
            <div className="p-2.5 rounded border border-forge-border bg-forge-surface/40 space-y-2.5">
              <div className="text-[10px] font-semibold tracking-wider text-forge-text-muted uppercase">
                Boundary Conditions & Applied Load
              </div>
              <div className="flex items-center justify-between text-[11.5px]">
                <span className="text-forge-text-dim">Fixture Support</span>
                <span className="font-mono text-forge-text">Base Faces Fixed (6 DOF = 0)</span>
              </div>
              <div>
                <div className="flex items-center justify-between text-[11.5px] mb-1">
                  <span className="text-forge-text-dim">Vertical Gravity Load</span>
                  <span className="font-mono font-semibold text-forge-text">
                    {loadDraft} kg ({(loadDraft * 9.81).toFixed(0)} N)
                  </span>
                </div>
                <input
                  type="range"
                  min={20}
                  max={1200}
                  step={20}
                  value={loadDraft}
                  onChange={e => setLoadDraft(Number(e.target.value))}
                  className="w-full accent-[var(--color-forge-accent)]"
                />
              </div>
              <div className="grid grid-cols-2 gap-1.5 pt-1">
                <button
                  type="button"
                  disabled={!project?.hasFurniture}
                  onClick={() => {
                    void applyLoad(loadDraft);
                    store.showToast(`Applied ${loadDraft} kg (${(loadDraft * 9.81).toFixed(0)} N) static load`);
                  }}
                  className="h-[28px] rounded bg-forge-accent hover:bg-forge-accent-dim text-white text-[11px] font-medium disabled:opacity-45 transition-colors"
                >
                  Apply Load
                </button>
                <button
                  type="button"
                  disabled={!project?.hasFurniture}
                  onClick={() => {
                    void measureLimits();
                    store.showToast('Executed structural limit sweep');
                  }}
                  className="h-[28px] rounded bg-forge-surface hover:bg-forge-border/60 border border-forge-border text-forge-text text-[11px] font-medium disabled:opacity-45 transition-colors"
                >
                  Run Limit Sweep
                </button>
              </div>
            </div>

            {projectLimits.length > 0 && (
              <div>
                <div className="text-[10px] font-semibold tracking-wider text-forge-text-muted uppercase mb-1.5">
                  Limit Sweep Matrix
                </div>
                <table className="w-full border-collapse text-[11px] font-mono border border-forge-border">
                  <thead>
                    <tr className="bg-forge-dark text-forge-text-muted text-[10px]">
                      <th className="py-1 px-2 text-left">Load (kg)</th>
                      <th className="py-1 px-2 text-right">Peak σ (MPa)</th>
                      <th className="py-1 px-2 text-right">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-forge-border/50">
                    {projectLimits.map((row, idx) => (
                      <tr key={idx}>
                        <td className="py-1 px-2 text-forge-text">{row.loadKg}</td>
                        <td className="py-1 px-2 text-right text-forge-text">{row.maxStress_MPa.toFixed(1)}</td>
                        <td
                          className={`py-1 px-2 text-right font-semibold ${
                            row.status === 'SAFE'
                              ? 'text-forge-green'
                              : row.status === 'WARN'
                                ? 'text-forge-yellow'
                                : 'text-forge-red'
                          }`}
                        >
                          {row.status}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        {activeTab === 'telemetry' && (
          <div className="p-2.5 space-y-2">
            <div className="px-2.5 py-1.5 rounded border border-forge-yellow/30 bg-forge-yellow/10 flex items-center gap-2">
              <Info size={12} className="text-forge-yellow flex-shrink-0" />
              <span className="text-[10.5px] text-forge-yellow leading-snug">
                SIMULATED SAMPLE TELEMETRY — no physical sensors are connected to this workspace.
              </span>
            </div>
            {telemetryData.map(item => {
              const sparkColor =
                item.status === 'critical'
                  ? '#ef4444'
                  : item.status === 'warning'
                    ? '#f59e0b'
                    : item.status === 'success'
                      ? '#22c55e'
                      : '#3b82f6';
              return (
                <div
                  key={item.id}
                  className="p-2.5 rounded border border-forge-border bg-forge-surface/40 hover:bg-forge-surface/70 transition-colors"
                >
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-[11px] font-medium text-forge-text-dim">{item.label}</span>
                    {trendIcons[item.trend]}
                  </div>
                  <div className="flex items-center justify-between">
                    <div className="flex items-baseline gap-1.5">
                      <span className="text-[15px] font-bold font-mono text-forge-text">
                        {typeof item.value === 'number' && item.value > 10000
                          ? item.value.toExponential(2)
                          : item.value}
                      </span>
                      <span className="text-[10.5px] text-forge-text-muted font-mono">{item.unit}</span>
                    </div>
                    <MiniSparkline data={item.history} color={sparkColor} />
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {activeTab === 'ai' && (
          <div className="p-2.5 space-y-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5">
                <Lightbulb size={12} className="text-forge-accent" />
                <span className="text-[10.5px] font-mono text-forge-text-dim">
                  {displayAI.length} ENGINEERING INSIGHTS
                </span>
              </div>
              {project?.hasFurniture && (
                <button
                  type="button"
                  onClick={() => {
                    void improveWithAI();
                    store.showToast('Generated quantitative AI design recommendations');
                  }}
                  className="px-2 py-0.5 rounded bg-forge-accent text-white text-[10.5px] font-medium hover:bg-forge-accent-dim transition-colors"
                >
                  Analyze Design
                </button>
              )}
            </div>

            {displayAI.length === 0 && (
              <div className="p-4 text-center border border-dashed border-forge-border rounded-md bg-forge-surface/30">
                <Brain size={18} className="mx-auto text-forge-text-muted mb-2" />
                <p className="text-[11.5px] text-forge-text-dim leading-relaxed">
                  No AI insights yet — insights are generated from real stress results when geometry is solved.
                </p>
              </div>
            )}

            {projectLimits.length > 0 && (
              <div className="px-2 py-1 rounded bg-forge-surface border border-forge-border text-[10.5px] font-mono text-forge-text-dim">
                Limit sweep: {projectLimits.filter(l => l.status === 'SAFE').pop()?.loadKg ?? 0} kg max verified safe load
              </div>
            )}

            {displayAI.map(insight => (
              <div
                key={insight.id}
                className={`rounded border ${severityColors[insight.severity]} transition-colors`}
              >
                <button
                  type="button"
                  onClick={() => setExpandedInsight(expandedInsight === insight.id ? null : insight.id)}
                  className="w-full p-2.5 flex items-start gap-2 text-left"
                >
                  <div className="flex-shrink-0 mt-0.5">{severityIcons[insight.severity]}</div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11.5px] font-semibold text-forge-text leading-snug">
                        {insight.title}
                      </span>
                      {expandedInsight === insight.id ? (
                        <ChevronDown size={12} className="text-forge-text-muted flex-shrink-0" />
                      ) : (
                        <ChevronRight size={12} className="text-forge-text-muted flex-shrink-0" />
                      )}
                    </div>
                    <div className="flex items-center gap-2 mt-1">
                      <span className="text-[10px] font-mono text-forge-text-muted">{insight.timestamp}</span>
                      <span className="text-[10px] font-mono text-forge-accent">{insight.confidence}% confidence</span>
                    </div>
                  </div>
                </button>
                {expandedInsight === insight.id && (
                  <div className="px-2.5 pb-2.5 pt-0">
                    <p className="text-[11px] text-forge-text-dim leading-relaxed pl-5">
                      {insight.description}
                    </p>
                    <div className="flex gap-1.5 mt-2 pl-5">
                      <button
                        type="button"
                        onClick={() => store.showToast(`Applied recommendation: ${insight.title}`)}
                        className="px-2.5 py-1 rounded text-[10.5px] font-medium bg-forge-accent text-white hover:bg-forge-accent-dim transition-colors"
                      >
                        Apply Recommendation
                      </button>
                      <button
                        type="button"
                        onClick={() => setExpandedInsight(null)}
                        className="px-2 py-1 rounded text-[10.5px] text-forge-text-dim hover:bg-forge-surface border border-forge-border transition-colors"
                      >
                        Dismiss
                      </button>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {activeTab === 'solver' && (
          <div className="p-2.5 space-y-2.5">
            <div className="p-2 rounded border border-forge-yellow/30 bg-forge-yellow/10 flex items-start gap-2">
              <Info size={12} className="text-forge-yellow flex-shrink-0 mt-0.5" />
              <span className="text-[10.5px] text-forge-yellow leading-snug">
                Reference benchmark telemetry (PCG Sparse Linear Static Solver).
              </span>
            </div>

            <div className="p-2.5 rounded border border-forge-green/30 bg-forge-green/10">
              <div className="flex items-center gap-1.5 mb-2">
                <Shield size={12} className="text-forge-green" />
                <span className="text-[11px] font-semibold text-forge-green">SOLVER READY · CONVERGED</span>
              </div>
              <div className="grid grid-cols-2 gap-2 text-[11px]">
                <div>
                  <div className="text-[10px] text-forge-text-muted">Iterations</div>
                  <div className="text-[13px] font-bold font-mono text-forge-text">{solverMetrics.iterations}</div>
                </div>
                <div>
                  <div className="text-[10px] text-forge-text-muted">Convergence</div>
                  <div className="text-[13px] font-bold font-mono text-forge-green">{solverMetrics.convergence}%</div>
                </div>
                <div>
                  <div className="text-[10px] text-forge-text-muted">Residual Norm</div>
                  <div className="text-[13px] font-bold font-mono text-forge-text">
                    {solverMetrics.residual.toExponential(1)}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] text-forge-text-muted">Solve Walltime</div>
                  <div className="text-[13px] font-bold font-mono text-forge-text">{solverMetrics.wallTime}</div>
                </div>
              </div>
            </div>

            <div className="p-2.5 rounded border border-forge-border bg-forge-surface/40">
              <span className="text-[10px] font-semibold tracking-wider text-forge-text-muted uppercase">
                Discretization & DOF
              </span>
              <table className="w-full mt-1.5 text-[11.5px]">
                <tbody className="divide-y divide-forge-border/40">
                  <tr>
                    <td className="py-1 text-forge-text-dim">Element Formulation</td>
                    <td className="py-1 text-right font-mono text-forge-text">Tet10 (2nd Order)</td>
                  </tr>
                  <tr>
                    <td className="py-1 text-forge-text-dim">Nodes</td>
                    <td className="py-1 text-right font-mono text-forge-text">{solverMetrics.meshNodes.toLocaleString()}</td>
                  </tr>
                  <tr>
                    <td className="py-1 text-forge-text-dim">Elements</td>
                    <td className="py-1 text-right font-mono text-forge-text">
                      {solverMetrics.meshElements.toLocaleString()}
                    </td>
                  </tr>
                  <tr>
                    <td className="py-1 text-forge-text-dim">Active DOFs</td>
                    <td className="py-1 text-right font-mono text-forge-text">{solverMetrics.dofs.toLocaleString()}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
