import React, { useEffect, useState } from 'react';
import {
  Box, Scale, Play, FolderPlus, Loader2, Armchair, GripVertical,
} from 'lucide-react';
import { useProject } from '../store/ProjectContext';
import { useTooltips } from '../store/TooltipContext';
import { HelpHint } from './ui/HelpHint';
import { analysisStatusLabel, materialOptions, parseLoadSamples, validLoadSamples, type FurnitureType } from '../workshop/furnitureEngine';
const FURNITURE_TYPES: { id: FurnitureType; label: string; icon: React.ReactNode }[] = [
  { id: 'table', label: 'Table', icon: <Box size={11} /> },
  { id: 'chair', label: 'Chair', icon: <Armchair size={11} /> },
  { id: 'ladder', label: 'Ladder', icon: <GripVertical size={11} /> },
];

/**
 * Step-by-step workshop — each button is one user action (no hidden bootstrap).
 */
interface FurnitureWorkshopPanelProps {
  onFurnitureBuilt?: () => void;
}

export const FurnitureWorkshopPanel: React.FC<FurnitureWorkshopPanelProps> = ({ onFurnitureBuilt }) => {
  const {
    project,
    parts,
    members,
    limits,
    aiInsights,
    loading,
    error,
    furnitureType,
    setFurnitureType,
    newProject,
    buildFurniture,
    applyLoad,
    measureLimits,
    previewLoad,
    lastAction,
  } = useProject();
  const { t } = useTooltips();

  const [materialId, setMaterialId] = useState('');
  const [loadKg, setLoadKg] = useState<number | null>(null);
  const [sampleLoads, setSampleLoads] = useState('');
  const [stepDone, setStepDone] = useState(0);

  useEffect(() => {
    if (project?.materialId !== undefined) setMaterialId(project.materialId);
    if (project?.loadKg !== undefined) setLoadKg(project.loadKg > 0 ? project.loadKg : null);
  }, [project?.materialId, project?.loadKg]);

  const onPickType = (type: FurnitureType) => {
    setFurnitureType(type);
    setLoadKg(null);
  };
  const parsedSampleLoads = parseLoadSamples(sampleLoads);
  const samplesValid = validLoadSamples(parsedSampleLoads);

  const statusColor = (s: string) =>
    s === 'ABOVE_YIELD' || s === 'FAIL'
      ? 'text-forge-red'
      : s === 'REVIEW_REQUIRED' || s === 'WARN'
        ? 'text-forge-yellow'
        : 'text-forge-text-muted';

  if (project?.furnitureType === 'motor') {
    return (
      <div className="border-t border-forge-border bg-forge-panel/80 p-3 flex flex-col gap-2" aria-label="Motor project state">
        <div className="flex items-center gap-2">
          <Box size={12} className="text-forge-accent" />
          <span className="text-[9px] font-semibold tracking-widest text-forge-text-dim">MOTOR ASSEMBLY</span>
        </div>
        <p className="text-[9px] font-mono text-forge-text-muted">
          Authored speed: {project.motorRpm !== undefined ? `${project.motorRpm.toLocaleString()} RPM` : 'not recorded'}
        </p>
        <p className="text-[9px] leading-relaxed text-forge-yellow">
          Structural stress, yield and utilization are unavailable for this motor assembly. No structural load or limit sweep is inferred.
        </p>
        {parts.length > 0 && <div className="space-y-1">
          {parts.map((part, index) => <div key={`${part.name}-${index}`} className="flex justify-between gap-2 text-[8px] font-mono">
            <span>{part.name}</span><span className="text-forge-text-muted">Not analyzed</span>
          </div>)}
        </div>}
      </div>
    );
  }

  return (
    <div className="border-t border-forge-border bg-forge-panel/80 p-3 flex flex-col gap-2 max-h-[360px] overflow-y-auto custom-scrollbar">
      <div className="flex items-center gap-2">
        <Box size={12} className="text-forge-accent" />
        <span className="text-[9px] font-semibold tracking-widest text-forge-text-dim">
          FURNITURE WORKSHOP
        </span>
        <HelpHint text="New project → pick furniture → material → build → apply load → limits. Limit rows are sampled approximate calculations, not safe-load certification." />
        {loading && <Loader2 size={12} className="animate-spin text-forge-accent ml-auto" />}
      </div>

      {lastAction && (
        <p className="text-[8px] font-mono text-forge-accent/80 border-l-2 border-forge-accent pl-2">
          {lastAction}
        </p>
      )}
      {error && <p className="text-[8px] font-mono text-forge-yellow">{error}</p>}

      <div className="flex gap-1">
        {FURNITURE_TYPES.map(ft => (
          <button
            key={ft.id}
            type="button"
            onClick={() => onPickType(ft.id)}
            className={`flex-1 flex items-center justify-center gap-1 py-1.5 rounded text-[8px] font-mono border ${
              furnitureType === ft.id
                ? 'border-forge-accent bg-forge-accent/15 text-forge-accent'
                : 'border-forge-border text-forge-text-muted hover:border-forge-accent/30'
            }`}
          >
            {ft.icon}
            {ft.label}
          </button>
        ))}
      </div>

      <select
        className="w-full bg-forge-dark border border-forge-border rounded px-2 py-1 text-[9px] font-mono text-forge-text"
        value={materialId}
        onChange={e => setMaterialId(e.target.value)}
        title={t('Material for all structural members')}
      >
        <option value="">Select material (required)</option>
        {materialOptions().map(m => (
          <option key={m.id} value={m.id}>
            {m.label} — unverified bundled data
          </option>
        ))}
      </select>

      <label className="text-[8px] font-mono text-forge-text-muted">
        Load ({furnitureType === 'ladder' ? 'climber' : 'on top'}) — {loadKg === null ? 'not set' : `${loadKg} kg`}
      </label>
      <input
        aria-label="Structural load (kg)"
        type="number"
        min="0.1"
        step="any"
        value={loadKg ?? ''}
        onChange={e => {
          const raw = e.target.value;
          const next = raw === '' ? null : Number(raw);
          setLoadKg(next);
          if (project?.hasFurniture && next !== null && next > 0 && materialId) previewLoad(next);
        }}
        className="w-full bg-forge-dark border border-forge-border rounded px-2 py-1 text-[9px] font-mono text-forge-text"
      />
      <label className="text-[8px] font-mono text-forge-text-muted">
        Limit sample loads (kg, comma-separated)
        <input
          aria-label="Limit sample loads (kg)"
          type="text"
          value={sampleLoads}
          onChange={event => setSampleLoads(event.target.value)}
          placeholder="e.g. 100, 200, 400"
          className="mt-1 w-full bg-forge-dark border border-forge-border rounded px-2 py-1 text-[9px] font-mono text-forge-text"
        />
      </label>
      {project?.hasFurniture && (
        <p className="text-[7px] font-mono text-forge-text-muted">
          Drag load to see stress update live in the 3D view (Stress mode recommended).
        </p>
      )}

      <div className="grid grid-cols-2 gap-1">
        <button
          type="button"
          disabled={loading}
          onClick={async () => {
            await newProject(`${furnitureType.charAt(0).toUpperCase()}${furnitureType.slice(1)} Study`);
            setStepDone(1);
          }}
          className="flex items-center justify-center gap-1 px-2 py-1.5 rounded text-[8px] font-mono border border-forge-border hover:border-forge-accent/40"
        >
          <FolderPlus size={10} /> 1. NEW PROJECT
        </button>
        <button
          type="button"
          disabled={loading || !materialId || loadKg === null || loadKg <= 0}
          onClick={async () => {
            if (loadKg === null) return;
            const built = await buildFurniture(materialId, loadKg);
            if (built) {
              onFurnitureBuilt?.();
              setStepDone(2);
            }
          }}
          className="flex items-center justify-center gap-1 px-2 py-1.5 rounded text-[8px] font-mono border border-forge-border hover:border-forge-accent/40"
        >
          <Box size={10} /> 2. BUILD
        </button>
        <button
          type="button"
          disabled={loading || !project?.hasFurniture || !materialId || loadKg === null || loadKg <= 0}
          onClick={async () => {
            if (loadKg === null) return;
            const applied = await applyLoad(loadKg);
            if (applied) setStepDone(3);
          }}
          className="flex items-center justify-center gap-1 px-2 py-1.5 rounded text-[8px] font-mono border border-forge-border hover:border-forge-accent/40"
        >
          <Scale size={10} /> 3. APPLY LOAD
        </button>
        <button
          type="button"
          disabled={loading || !project?.hasFurniture || !materialId || !samplesValid}
          onClick={async () => {
            const measured = await measureLimits(parsedSampleLoads);
            if (measured) setStepDone(4);
          }}
          className="flex items-center justify-center gap-1 px-2 py-1.5 rounded text-[8px] font-mono border border-forge-yellow/40 text-forge-yellow"
        >
          <Play size={10} /> 4. LIMITS
        </button>
      </div>

      <p className="text-[8px] leading-relaxed text-forge-text-muted">
        AI improvement is unavailable without a configured, validated remote service. Offline calculations are labeled approximate and are not safety certification.
      </p>

      {stepDone > 0 && (
        <p className="text-[7px] font-mono text-forge-text-muted">
          Tip: switch render mode to <strong className="text-forge-accent">Stress</strong> in the toolbar; use{' '}
          <strong className="text-forge-accent">LIMITS</strong> for a sampled sweep, not a safe-load certificate.
        </p>
      )}

      {project?.hasFurniture && parts.length > 0 && (
        <div className="space-y-0.5">
          {parts.map(p => (
            <div key={p.name} className="flex justify-between text-[8px] font-mono">
              <span className="text-forge-text-dim">{p.name}</span>
              <span className={statusColor(p.status)}>
                {p.stressRatio === null ? 'Not analyzed' : `${(p.stressRatio * 100).toFixed(0)}% · ${analysisStatusLabel(p.status, p.stressRatio)}`}
              </span>
            </div>
          ))}
        </div>
      )}

      {project?.hasFurniture && parts.length === 0 && members.length > 0 && (
        <div className="space-y-0.5">
          {members.map(m => (
            <div key={m.id} className="flex justify-between text-[8px] font-mono">
              <span className="text-forge-text-dim">{m.name}</span>
              <span className="text-forge-text-muted">Not solved</span>
            </div>
          ))}
        </div>
      )}

      {limits.length > 0 && (
        <div className="border-t border-forge-border/40 pt-1">
          <span className="text-[8px] font-mono text-forge-text-muted">Limit sweep</span>
          {limits.slice(0, 4).map(row => (
            <div key={row.loadKg} className="flex justify-between text-[8px] font-mono">
              <span>{row.loadKg} kg</span>
              <span className={statusColor(row.status)}>{(row.worstUtilization * 100).toFixed(0)}% · {analysisStatusLabel(row.status, row.worstUtilization)}</span>
            </div>
          ))}
        </div>
      )}

      {aiInsights.length > 0 && (
        <p className="text-[8px] text-forge-purple line-clamp-2" data-testid="ai-insight">
          Local analysis: {aiInsights[0].title}
        </p>
      )}
    </div>
  );
};
