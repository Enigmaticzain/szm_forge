import React, { useEffect, useState } from 'react';
import {
  Box, Scale, Play, FolderPlus, Loader2, Link2, Plus, Trash2,
  Columns, Minus, Square,
} from 'lucide-react';
import { useProject } from '../store/ProjectContext';
import { HelpHint } from './ui/HelpHint';
import type { MemberKind, AttachEnd } from '../workshop/structuralAssembly';
import { materialCatalog } from '../workshop/structuralAssembly';
import { analysisStatusLabel, parseLoadSamples, validLoadSamples } from '../workshop/furnitureEngine';
import { Code8LibraryPanel } from './Code8LibraryPanel';

const KINDS: { id: MemberKind; label: string; icon: React.ReactNode }[] = [
  { id: 'beam', label: 'Beam', icon: <Columns size={11} /> },
  { id: 'rod', label: 'Rod', icon: <Minus size={11} /> },
  { id: 'plate', label: 'Plate', icon: <Square size={11} /> },
  { id: 'block', label: 'Block', icon: <Box size={11} /> },
];

const PRESETS = ['table', 'chair', 'ladder'] as const;

export const StructuralWorkshopPanel: React.FC<{ onBuilt?: () => void }> = ({ onBuilt }) => {
  const {
    project,
    parts,
    limits,
    aiInsights,
    loading,
    error,
    lastAction,
    members,
    selectedMemberId,
    setSelectedMemberId,
    newProject,
    loadPreset,
    addMember,
    removeMember,
    updateSelectedMember,
    solveAssembly,
    applyLoad,
    measureLimits,
    previewLoad,
  } = useProject();

  const [tab, setTab] = useState<'kit' | 'presets' | 'code8'>('kit');
  const [materialId, setMaterialId] = useState('');
  const [loadKg, setLoadKg] = useState<number | null>(null);
  const [sampleLoads, setSampleLoads] = useState('');
  const [kind, setKind] = useState<MemberKind>('beam');
  const [length, setLength] = useState(0.75);
  const [width, setWidth] = useState(0.08);
  const [height, setHeight] = useState(0.08);
  const [attachTo, setAttachTo] = useState<string>('');
  const [attachEnd, setAttachEnd] = useState<AttachEnd>('end');

  const selected = members.find(m => m.id === selectedMemberId);

  useEffect(() => {
    if (project?.materialId !== undefined) setMaterialId(project.materialId);
    if (project?.loadKg !== undefined) setLoadKg(project.loadKg > 0 ? project.loadKg : null);
  }, [project?.materialId, project?.loadKg]);

  const parsedSampleLoads = parseLoadSamples(sampleLoads);
  const samplesValid = validLoadSamples(parsedSampleLoads);

  useEffect(() => {
    if (selected) {
      setKind(selected.kind);
      setLength(selected.length);
      setWidth(selected.width);
      setHeight(selected.height);
      setAttachTo(selected.attachTo ?? '');
      setAttachEnd(selected.attachEnd);
    }
  }, [selectedMemberId, selected]);

  const statusColor = (s: string) =>
    s === 'ABOVE_YIELD' || s === 'FAIL'
      ? 'text-forge-red'
      : s === 'REVIEW_REQUIRED' || s === 'WARN'
        ? 'text-forge-yellow'
        : 'text-forge-text-muted';

  return (
    <div className="border-t border-forge-border bg-forge-panel/80 p-3 flex flex-col gap-2 max-h-[420px] overflow-y-auto custom-scrollbar">
      <div className="flex items-center gap-2">
        <Box size={12} className="text-forge-accent" />
        <span className="text-[9px] font-semibold tracking-widest text-forge-text-dim">
          STRUCTURAL KIT
        </span>
        <HelpHint text="Add beams, rods, plates, blocks — resize, attach end-to-end, solve with beam bending + von Mises stress." />
        {loading && <Loader2 size={12} className="animate-spin text-forge-accent ml-auto" />}
      </div>

      <div className="flex gap-1">
        {(['kit', 'presets', 'code8'] as const).map(tid => (
          <button
            key={tid}
            type="button"
            onClick={() => setTab(tid)}
            className={`flex-1 py-1 rounded text-[8px] font-mono border ${
              tab === tid ? 'border-forge-accent text-forge-accent bg-forge-accent/10' : 'border-forge-border text-forge-text-muted'
            }`}
          >
            {tid === 'kit' ? 'KIT' : tid === 'presets' ? 'PRESETS' : 'FEA LIB'}
          </button>
        ))}
      </div>

      {lastAction && (
        <p className="text-[8px] font-mono text-forge-accent/80 border-l-2 border-forge-accent pl-2">{lastAction}</p>
      )}
      {error && <p className="text-[8px] font-mono text-forge-yellow">{error}</p>}

      {tab === 'code8' ? (
        <Code8LibraryPanel />
      ) : tab === 'presets' ? (
        <div className="flex gap-1 flex-wrap">
          {PRESETS.map(p => (
            <button
              key={p}
              type="button"
              disabled={loading || !materialId || loadKg === null || loadKg <= 0}
              onClick={async () => {
                if (loadKg === null) return;
                await loadPreset(p, materialId, loadKg);
                onBuilt?.();
              }}
              className="flex-1 min-w-[70px] py-1.5 rounded text-[8px] font-mono border border-forge-border hover:border-forge-accent/40 capitalize"
            >
              {p}
            </button>
          ))}
        </div>
      ) : (
        <>
          <div className="flex gap-1 flex-wrap">
            {KINDS.map(k => (
              <button
                key={k.id}
                type="button"
                onClick={() => setKind(k.id)}
                className={`flex items-center gap-1 px-2 py-1 rounded text-[8px] font-mono border ${
                  kind === k.id ? 'border-forge-accent bg-forge-accent/15 text-forge-accent' : 'border-forge-border text-forge-text-muted'
                }`}
              >
                {k.icon}
                {k.label}
              </button>
            ))}
          </div>

          <div className="grid grid-cols-3 gap-1">
            <label className="text-[7px] font-mono text-forge-text-muted">
              L (m)
              <input type="number" step={0.01} min={0.01} value={length} onChange={e => setLength(+e.target.value)} className="w-full mt-0.5 bg-forge-dark border border-forge-border rounded px-1 py-0.5 text-[9px]" />
            </label>
            <label className="text-[7px] font-mono text-forge-text-muted">
              W (m)
              <input type="number" step={0.01} min={0.01} value={width} onChange={e => setWidth(+e.target.value)} className="w-full mt-0.5 bg-forge-dark border border-forge-border rounded px-1 py-0.5 text-[9px]" />
            </label>
            <label className="text-[7px] font-mono text-forge-text-muted">
              {kind === 'rod' ? 'Ø' : 'H'} (m)
              <input type="number" step={0.01} min={0.01} value={height} onChange={e => setHeight(+e.target.value)} className="w-full mt-0.5 bg-forge-dark border border-forge-border rounded px-1 py-0.5 text-[9px]" />
            </label>
          </div>

          <div className="flex gap-1">
            <select
              className="flex-1 bg-forge-dark border border-forge-border rounded px-2 py-1 text-[8px] font-mono"
              value={attachTo}
              onChange={e => setAttachTo(e.target.value)}
            >
              <option value="">— root (ground) —</option>
              {members.map(m => (
                <option key={m.id} value={m.id}>
                  Attach to {m.name}
                </option>
              ))}
            </select>
            <select
              className="w-20 bg-forge-dark border border-forge-border rounded px-1 py-1 text-[8px] font-mono"
              value={attachEnd}
              onChange={e => setAttachEnd(e.target.value as AttachEnd)}
            >
              <option value="end">end</option>
              <option value="start">start</option>
              <option value="top">top</option>
              <option value="side">side</option>
            </select>
          </div>

          <div className="flex gap-1">
            <button
              type="button"
              disabled={loading}
              onClick={() => {
                addMember(kind, { length, width, height: kind === 'rod' ? width : height }, materialId, attachTo || null, attachEnd);
                onBuilt?.();
              }}
              className="flex-1 flex items-center justify-center gap-1 py-1.5 rounded text-[8px] font-mono border border-forge-accent/40 text-forge-accent"
            >
              <Plus size={10} /> ADD
            </button>
            {selected && (
              <>
                <button
                  type="button"
                  onClick={() =>
                    updateSelectedMember({ length, width, height: kind === 'rod' ? width : height, kind, materialId })
                  }
                  className="flex-1 py-1.5 rounded text-[8px] font-mono border border-forge-border"
                >
                  UPDATE
                </button>
                <button
                  type="button"
                  onClick={() => removeMember(selected.id)}
                  className="px-2 py-1.5 rounded text-[8px] border border-forge-red/40 text-forge-red"
                >
                  <Trash2 size={10} />
                </button>
              </>
            )}
          </div>

          {members.length > 0 && (
            <ul className="max-h-16 overflow-y-auto space-y-0.5 border border-forge-border/40 rounded p-1">
              {members.map(m => (
                <li key={m.id}>
                  <button
                    type="button"
                    onClick={() => setSelectedMemberId(m.id)}
                    className={`w-full text-left text-[8px] font-mono px-1 py-0.5 rounded ${
                      selectedMemberId === m.id ? 'bg-forge-accent/20 text-forge-accent' : 'text-forge-text-muted hover:bg-forge-surface'
                    }`}
                  >
                    <Link2 size={8} className="inline mr-1" />
                    {m.name} ({m.kind}) {m.length.toFixed(2)}m
                  </button>
                </li>
              ))}
            </ul>
          )}
        </>
      )}

      <select
        className="w-full bg-forge-dark border border-forge-border rounded px-2 py-1 text-[9px] font-mono"
        value={materialId}
        onChange={e => setMaterialId(e.target.value)}
      >
        <option value="">Select material (required for solve)</option>
        {materialCatalog().map(m => (
          <option key={m.id} value={m.id}>
            {m.label} — unverified bundled data
          </option>
        ))}
      </select>

      <label className="text-[8px] font-mono text-forge-text-muted">
        Load — {loadKg === null ? 'not set' : `${loadKg} kg`}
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
          if (members.length && next !== null && next > 0 && materialId) previewLoad(next);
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
          placeholder="Enter explicit positive sample loads"
          className="mt-1 w-full bg-forge-dark border border-forge-border rounded px-2 py-1 text-[9px] font-mono text-forge-text"
        />
      </label>

      <div className="grid grid-cols-2 gap-1">
        <button
          type="button"
          disabled={loading}
          onClick={() => newProject('Structural Assembly')}
          className="flex items-center justify-center gap-1 py-1.5 rounded text-[8px] font-mono border border-forge-border"
        >
          <FolderPlus size={10} /> NEW
        </button>
        <button
          type="button"
          disabled={loading || !members.length || !materialId || loadKg === null || loadKg <= 0}
          onClick={async () => {
            if (loadKg === null) return;
            const solved = await solveAssembly(materialId, loadKg);
            if (solved) onBuilt?.();
          }}
          className="flex items-center justify-center gap-1 py-1.5 rounded text-[8px] font-mono border border-forge-border"
        >
          <Box size={10} /> SOLVE
        </button>
        <button
          type="button"
          disabled={loading || !members.length || !materialId || loadKg === null || loadKg <= 0}
          onClick={() => { if (loadKg !== null) void applyLoad(loadKg); }}
          className="flex items-center justify-center gap-1 py-1.5 rounded text-[8px] font-mono border border-forge-border"
        >
          <Scale size={10} /> LOAD
        </button>
        <button
          type="button"
          disabled={loading || !members.length || !materialId || !samplesValid}
          onClick={() => { void measureLimits(parsedSampleLoads); }}
          className="flex items-center justify-center gap-1 py-1.5 rounded text-[8px] font-mono border border-forge-yellow/40 text-forge-yellow"
        >
          <Play size={10} /> LIMITS
        </button>
      </div>

      <p className="text-[8px] leading-relaxed text-forge-text-muted">
        AI improvement requires a configured, validated remote service. Offline results are approximate calculations, not safety certification.
      </p>

      {parts.length > 0 && (
        <div className="space-y-0.5 max-h-20 overflow-y-auto">
          {parts.map(p => (
            <div key={p.name} className="flex justify-between text-[8px] font-mono">
              <span className="text-forge-text-dim">{p.name}</span>
              <span className={statusColor(p.status)}>{p.stressRatio === null ? 'Not analyzed' : `${(p.stressRatio * 100).toFixed(0)}% · ${analysisStatusLabel(p.status, p.stressRatio)}`}</span>
            </div>
          ))}
        </div>
      )}

      {limits.length > 0 && (
        <div className="border-t border-forge-border/40 pt-1">
          <span className="text-[8px] font-mono text-forge-text-muted">Limit sweep</span>
          {limits.slice(0, 3).map(row => (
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
