import React, { useMemo, useState } from 'react';
import { AlertTriangle, Download, Factory, Package, Ruler, Settings } from 'lucide-react';
import { exportGCode, validateDFM } from '../services/forgeApi';
import { useForgeStore } from '../store/ForgeStoreContext';
import { useProject } from '../store/ProjectContext';
import { ToolButton } from './ui/ToolButton';

interface BoundsMm { x: number; y: number; z: number }

function downloadText(text: string, fileName: string): void {
  const url = URL.createObjectURL(new Blob([text], { type: 'text/plain' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = fileName;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** Manufacturing view driven by the active project, never a sample assembly. */
export const ManufacturingDashboard: React.FC = () => {
  const store = useForgeStore();
  const { project, occurrences, bomRows, inspect } = useProject();
  const [dfmResults, setDfmResults] = useState<any[]>([]);
  const [dfmError, setDfmError] = useState<string | null>(null);
  const [gcode, setGcode] = useState<string | null>(null);
  const [busy, setBusy] = useState<'dfm' | 'gcode' | null>(null);

  const bounds = useMemo<BoundsMm | null>(() => {
    const reports = occurrences.map(occurrence => inspect({ occurrenceId: occurrence.occurrenceId })).filter(Boolean);
    if (reports.length === 0) return null;
    const min = { x: Infinity, y: Infinity, z: Infinity };
    const max = { x: -Infinity, y: -Infinity, z: -Infinity };
    reports.forEach(report => {
      for (const axis of ['x', 'y', 'z'] as const) {
        min[axis] = Math.min(min[axis], report!.world.min[axis]);
        max[axis] = Math.max(max[axis], report!.world.max[axis]);
      }
    });
    return { x: (max.x - min.x) * 1000, y: (max.y - min.y) * 1000, z: (max.z - min.z) * 1000 };
  }, [occurrences, inspect]);

  const projectName = project?.projectName ?? 'Untitled project';

  const runDfm = async () => {
    if (!bounds) {
      setDfmError('Load geometry before requesting DFM checks.');
      return;
    }
    setBusy('dfm');
    setDfmError(null);
    try {
      const data = await validateDFM(projectName, { bounds_mm: bounds, occurrence_count: occurrences.length }, 'CNC');
      if (!data?.checks) throw new Error('DFM service returned no checks.');
      setDfmResults(data.checks);
      store.showToast(`DFM returned ${data.checks.length} check(s) for the active project.`);
    } catch (error) {
      setDfmResults([]);
      setDfmError(error instanceof Error ? error.message : String(error));
      store.showToast(`DFM unavailable: ${error instanceof Error ? error.message : String(error)}`, 'error');
    } finally {
      setBusy(null);
    }
  };

  const runGcode = async () => {
    if (!bounds) {
      store.showToast('Load geometry before requesting G-code.', 'error');
      return;
    }
    setBusy('gcode');
    try {
      const data = await exportGCode(projectName, { length_mm: bounds.x, width_mm: bounds.y, height_mm: bounds.z });
      if (!data?.gcode) throw new Error('G-code service returned no program.');
      setGcode(data.gcode);
      store.showToast('G-code returned for the active project bounds.');
    } catch (error) {
      setGcode(null);
      store.showToast(`G-code export unavailable: ${error instanceof Error ? error.message : String(error)}`, 'error');
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="h-full overflow-y-auto bg-[var(--szm-bg)] p-4 text-[var(--szm-text)]">
      <header className="mb-4 flex flex-wrap items-end justify-between gap-3 border-b border-[var(--szm-border)] pb-3">
        <div><h1 className="m-0 flex items-center gap-2 text-[16px] font-semibold"><Factory size={17} className="text-[var(--szm-accent)]" />Manufacturing intelligence</h1><p className="mt-1 text-[11px] text-[var(--szm-text-muted)]">{projectName} · active project data</p></div>
        <div className="flex gap-4 font-mono text-[10px] text-[var(--szm-text-muted)]"><span>OCCURRENCES {occurrences.length}</span><span>BOM ROWS {bomRows.length}</span></div>
      </header>

      <div className="mb-4 flex items-start gap-2 border border-[var(--szm-warning)] bg-[var(--szm-accent-soft)] p-3 text-[11px] leading-relaxed text-[var(--szm-warning)]"><AlertTriangle size={13} className="mt-0.5 flex-shrink-0" /><p className="m-0">BOM volumes and bounds are labeled offline estimates; mass is shown only when a valid density or revision-matched CAD result is available. DFM, tolerance, and toolpath results appear only when the manufacturing service returns them.</p></div>

      <section className="mb-4 border border-[var(--szm-border)] bg-[var(--szm-panel)]" aria-label="Project bill of materials">
        <div className="flex items-center gap-2 border-b border-[var(--szm-border)] p-3"><Package size={14} className="text-[var(--szm-accent)]" /><h2 className="m-0 text-[12px] font-semibold">Bill of materials</h2><span className="ml-auto font-mono text-[10px] text-[var(--szm-text-muted)]">OFFLINE ESTIMATES</span></div>
        {bomRows.length === 0 ? <p className="p-5 text-center text-[11px] text-[var(--szm-text-muted)]">No BOM rows yet. Add geometry or assembly occurrences to the active project.</p> : <div className="overflow-x-auto"><table className="w-full text-left text-[11px]"><thead><tr className="border-b border-[var(--szm-border)] font-mono text-[10px] text-[var(--szm-text-muted)]"><th className="p-2 font-medium">Part</th><th className="p-2 font-medium">Material</th><th className="p-2 font-medium">Qty</th><th className="p-2 font-medium">Unit mass</th><th className="p-2 font-medium">Total mass</th></tr></thead><tbody>{bomRows.map(row => <tr key={row.bomRowId} className="border-b border-[var(--szm-border)] last:border-b-0"><td className="p-2">{row.label}</td><td className="p-2 font-mono">{row.materialName}</td><td className="p-2 font-mono">{row.quantity}</td><td className="p-2 font-mono">{row.unitMassKg === null ? 'Unavailable' : `${row.unitMassKg.toFixed(4)} kg`}</td><td className="p-2 font-mono">{row.totalMassKg === null ? 'Unavailable' : `${row.totalMassKg.toFixed(4)} kg`}</td></tr>)}</tbody></table></div>}
      </section>

      <div className="grid gap-4 xl:grid-cols-2">
        <section className="border border-[var(--szm-border)] bg-[var(--szm-panel)] p-4" aria-label="DFM analysis">
          <h2 className="m-0 flex items-center gap-2 text-[12px] font-semibold"><Settings size={14} className="text-[var(--szm-accent)]" />DFM analysis</h2>
          <p className="mt-2 text-[11px] leading-relaxed text-[var(--szm-text-muted)]">Bounds: {bounds ? `${bounds.x.toFixed(2)} × ${bounds.y.toFixed(2)} × ${bounds.z.toFixed(2)} mm` : 'No geometry loaded'}</p>
          <ToolButton label={busy === 'dfm' ? 'Validating…' : 'Validate DFM'} icon={<Settings size={13} />} variant="primary" className="mt-3" disabled={busy !== null || !bounds} onClick={() => void runDfm()} />
          {dfmError && <p role="alert" className="mt-3 text-[11px] leading-relaxed text-[var(--szm-danger)]">{dfmError}</p>}
          {dfmResults.length > 0 && <div className="mt-3 space-y-2">{dfmResults.map((item, index) => <div key={index} className="flex items-start justify-between gap-2 border-b border-[var(--szm-border)] py-2 text-[11px]"><span>{item.check ?? `Check ${index + 1}`}</span><span className="text-right font-mono">{item.value ?? '—'} <strong>{item.result ?? 'REPORTED'}</strong></span></div>)}</div>}
        </section>

        <section className="border border-[var(--szm-border)] bg-[var(--szm-panel)] p-4" aria-label="G-code generation">
          <h2 className="m-0 flex items-center gap-2 text-[12px] font-semibold"><Ruler size={14} className="text-[var(--szm-info)]" />G-code generation</h2>
          <p className="mt-2 text-[11px] leading-relaxed text-[var(--szm-text-muted)]">The service receives the active project’s estimated world bounds. No sample component ID or tolerance is substituted.</p>
          <ToolButton label={busy === 'gcode' ? 'Generating…' : 'Generate G-code'} icon={<Ruler size={13} />} className="mt-3" disabled={busy !== null || !bounds} onClick={() => void runGcode()} />
          {gcode && <div className="mt-3"><pre className="max-h-56 overflow-auto border border-[var(--szm-border)] bg-[var(--szm-surface)] p-2 font-mono text-[10px]">{gcode}</pre><ToolButton label="Download G-code" icon={<Download size={13} />} className="mt-2" onClick={() => downloadText(gcode, `${projectName.replace(/[^a-zA-Z0-9_-]+/g, '-')}.nc`)} /></div>}
        </section>
      </div>

      <section className="mt-4 border border-dashed border-[var(--szm-border-strong)] p-4 text-[11px] leading-relaxed text-[var(--szm-text-muted)]"><strong className="text-[var(--szm-text-dim)]">Not available yet:</strong> production scheduling, procurement status, tolerance-stack margins, and cost estimates are not inferred from geometry. They require their own authored inputs or service results.</section>
    </div>
  );
};
