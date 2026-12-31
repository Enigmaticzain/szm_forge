import React, { useMemo, useRef, useState } from 'react';
import { BarChart3, Download, Maximize2 } from 'lucide-react';
import { useProject } from '../store/ProjectContext';
import { useBackend } from '../store/BackendContext';
import { ToolButton } from './ui/ToolButton';

type ResultType = 'stress' | 'displacement' | 'strain' | 'temperature' | 'factor-of-safety';

interface Props { visible: boolean }

interface ResultRow {
  id: string;
  name: string;
  source: string;
  stress: number | null;
  temperature: number | null;
  status: string;
}

const resultTypes: { id: ResultType; label: string; unit: string }[] = [
  { id: 'stress', label: 'Von Mises Stress', unit: 'MPa' },
  { id: 'displacement', label: 'Total Displacement', unit: 'mm' },
  { id: 'strain', label: 'Equivalent Strain', unit: 'mm/mm' },
  { id: 'temperature', label: 'Temperature', unit: '°C' },
  { id: 'factor-of-safety', label: 'Safety Factor', unit: '' },
];

function downloadBlob(blob: Blob, fileName: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = fileName;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function statistics(values: number[]): { min: number; max: number; average: number; stdDev: number } | null {
  if (values.length === 0) return null;
  const average = values.reduce((sum, value) => sum + value, 0) / values.length;
  const variance = values.reduce((sum, value) => sum + (value - average) ** 2, 0) / values.length;
  return { min: Math.min(...values), max: Math.max(...values), average, stdDev: Math.sqrt(variance) };
}

/** Real project/backend results; unavailable quantities remain explicit empty states. */
export const ResultsViewer: React.FC<Props> = ({ visible }) => {
  const { project, parts } = useProject();
  const { simulation } = useBackend();
  const [activeResult, setActiveResult] = useState<ResultType>('stress');
  const [showLegend, setShowLegend] = useState(true);
  const rootRef = useRef<HTMLDivElement>(null);

  const rows = useMemo<ResultRow[]>(() => [
    ...parts.map((part, index) => ({
      id: `project-${index}`,
      name: part.name,
      source: 'Local project',
      stress: typeof part.stress_MPa === 'number' && Number.isFinite(part.stress_MPa) ? part.stress_MPa : null,
      temperature: null,
      status: part.status,
    })),
    ...(simulation?.components ?? []).map((component, index) => ({
      id: `backend-${index}`,
      name: component.name,
      source: 'Backend snapshot',
      stress: Number.isFinite(component.stress_MPa) ? component.stress_MPa : null,
      temperature: Number.isFinite(component.temperature_C) ? component.temperature_C : null,
      status: component.status,
    })),
  ], [parts, simulation]);

  if (!visible) return null;

  const metadata = resultTypes.find(item => item.id === activeResult)!;
  const valueFor = (row: ResultRow): number | null => {
    if (activeResult === 'stress') return row.stress;
    if (activeResult === 'temperature') return row.temperature;
    return null;
  };
  const resultRows = rows.map(row => ({ ...row, value: valueFor(row) })).filter((row): row is ResultRow & { value: number } => row.value !== null);
  const values = resultRows.map(row => row.value);
  const stats = statistics(values);
  const maxValue = stats?.max ?? 1;

  const exportCsv = () => {
    if (resultRows.length === 0) return;
    const escape = (value: unknown) => `"${String(value ?? '').replace(/"/g, '""')}"`;
    const lines = [
      ['source', 'component', 'metric', 'value', 'unit', 'status'].map(escape).join(','),
      ...resultRows.map(row => [row.source, row.name, metadata.label, row.value, metadata.unit, row.status].map(escape).join(',')),
    ];
    downloadBlob(new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8' }), `${project?.projectName ?? 'szm-forge'}-${activeResult}.csv`);
  };

  const exportReport = () => {
    const report = {
      project: project?.projectName ?? null,
      generatedAt: new Date().toISOString(),
      metric: metadata.label,
      unit: metadata.unit,
      statistics: stats,
      rows: resultRows.map(row => ({ source: row.source, component: row.name, value: row.value, status: row.status })),
    };
    downloadBlob(new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' }), `${project?.projectName ?? 'szm-forge'}-results.json`);
  };

  const exportImage = () => {
    if (!stats || resultRows.length === 0) return;
    const canvas = document.createElement('canvas');
    canvas.width = 900;
    canvas.height = Math.max(240, 100 + resultRows.length * 44);
    const context = canvas.getContext('2d');
    if (!context) return;
    const styles = getComputedStyle(document.documentElement);
    context.fillStyle = styles.getPropertyValue('--szm-bg').trim() || '#121518';
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.fillStyle = styles.getPropertyValue('--szm-text').trim() || '#e8ebe9';
    context.font = '18px sans-serif';
    context.fillText(`${project?.projectName ?? 'SZM Forge'} — ${metadata.label}`, 24, 36);
    context.font = '14px monospace';
    resultRows.forEach((row, index) => {
      const y = 80 + index * 44;
      context.fillText(`${row.name}  ${row.value.toFixed(2)} ${metadata.unit}`, 24, y);
      context.fillStyle = styles.getPropertyValue('--szm-accent').trim() || '#dda16d';
      context.fillRect(420, y - 12, Math.max(2, (row.value / maxValue) * 400), 16);
      context.fillStyle = styles.getPropertyValue('--szm-text').trim() || '#e8ebe9';
    });
    canvas.toBlob(blob => { if (blob) downloadBlob(blob, `${project?.projectName ?? 'szm-forge'}-${activeResult}.png`); }, 'image/png');
  };

  return (
    <div ref={rootRef} className="flex h-full min-h-0 flex-col border-l border-[var(--szm-border)] bg-[var(--szm-panel)] text-[var(--szm-text)]">
      <header className="szm-panel-header"><BarChart3 size={13} /><span className="szm-panel-title">RESULTS VIEWER</span><span className="ml-auto font-mono text-[10px] text-[var(--szm-text-muted)]">{rows.length} source row(s)</span></header>
      <div className="border-b border-[var(--szm-border)] p-3">
        <label className="text-[11px] text-[var(--szm-text-muted)]" htmlFor="results-metric">Result quantity</label>
        <select id="results-metric" value={activeResult} onChange={event => setActiveResult(event.target.value as ResultType)} className="mt-1 h-8 w-full border border-[var(--szm-border)] bg-[var(--szm-surface-raised)] px-2 text-[11px]">
          {resultTypes.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
        </select>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto p-3">
        {resultRows.length === 0 ? (
          <div className="border border-dashed border-[var(--szm-border-strong)] p-5 text-center text-[11px] leading-relaxed text-[var(--szm-text-muted)]">No {metadata.label.toLowerCase()} values were returned for this project. No synthetic contour or statistics are shown.</div>
        ) : (
          <>
            <div className="mb-3 flex items-center justify-between"><span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--szm-text-dim)]">Returned values</span><button type="button" onClick={() => setShowLegend(value => !value)} className="text-[10px] text-[var(--szm-text-muted)] hover:text-[var(--szm-text)]">{showLegend ? 'Hide legend' : 'Show legend'}</button></div>
            {showLegend && stats && <div className="mb-3 border border-[var(--szm-border)] p-2 font-mono text-[10px] text-[var(--szm-text-muted)]"><div className="mb-1 h-2 bg-[var(--szm-accent)]" /><div className="flex justify-between"><span>min {stats.min.toFixed(3)} {metadata.unit}</span><span>max {stats.max.toFixed(3)} {metadata.unit}</span></div></div>}
            <div className="space-y-2">
              {resultRows.map(row => <div key={row.id} className="border border-[var(--szm-border)] bg-[var(--szm-surface)] p-2"><div className="flex items-start justify-between gap-2 text-[11px]"><span className="min-w-0 break-words">{row.name}<span className="ml-1 text-[9px] text-[var(--szm-text-muted)]">{row.source}</span></span><span className="flex-shrink-0 font-mono">{row.value.toFixed(3)} {metadata.unit}</span></div><div className="mt-2 h-1.5 bg-[var(--szm-border)]"><div className="h-full bg-[var(--szm-accent)]" style={{ width: `${Math.max(0, Math.min(100, (row.value / (maxValue || 1)) * 100))}%` }} /></div><div className="mt-1 text-[9px] uppercase text-[var(--szm-text-muted)]">{row.status}</div></div>)}
            </div>
            {stats && <div className="mt-4 grid grid-cols-2 gap-2 font-mono text-[10px]">{[['Minimum', stats.min], ['Maximum', stats.max], ['Average', stats.average], ['Std dev', stats.stdDev]].map(([label, value]) => <div key={label} className="border border-[var(--szm-border)] p-2"><div className="text-[var(--szm-text-muted)]">{label}</div><div className="mt-1 text-[12px] text-[var(--szm-text)]">{Number(value).toFixed(3)} {metadata.unit}</div></div>)}</div>}
          </>
        )}
      </div>

      <footer className="border-t border-[var(--szm-border)] p-3">
        <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[var(--szm-text-dim)]">Export returned data</div>
        <div className="flex flex-wrap gap-2">
          <ToolButton label="CSV" icon={<Download size={12} />} disabled={resultRows.length === 0} onClick={exportCsv} />
          <ToolButton label="PNG" icon={<Download size={12} />} disabled={!stats} onClick={exportImage} />
          <ToolButton label="JSON report" icon={<Download size={12} />} onClick={exportReport} />
          <ToolButton label="Fullscreen" icon={<Maximize2 size={12} />} showLabel={false} aria-label="Fullscreen results" onClick={() => void rootRef.current?.requestFullscreen?.()} />
        </div>
      </footer>
    </div>
  );
};
