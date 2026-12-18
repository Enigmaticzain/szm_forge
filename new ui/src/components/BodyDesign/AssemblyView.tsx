import React, { useEffect, useMemo, useState } from 'react';
import {
  MousePointer2, Move, Crosshair,
  Link, Combine, Wrench, Shield, CheckCircle2, Box, Cylinder,
  Plus, Settings, RotateCw, Play, Square, Undo2, AlertTriangle,
} from 'lucide-react';
import { SceneObject } from './InteractivePartEditor';
import { InteractiveAssemblyEditor, isTwoPlateJoint, previewTwoPlateJoint, type DrilledPlate, type ThreadHand, type TwoPlateJoint } from './InteractiveAssemblyEditor';
import { Joint } from './BodyDesignLayout';

type CadDocument = {
  id: string; revision: number; unit: string; feature_report?: { needs_repair: boolean };
  spec: {
    kind: 'plate';
    extrusion: { feature_id: string; suppressed: boolean; thickness: number; profile: { points: number[][]; closed: boolean; holes: unknown[] } };
    history: { extrusion_id: string; features: Array<
      | { kind: 'center_datum'; id: string; inputs: string[] }
      | { kind: 'hole'; id: string; inputs: string[]; diameter_mm: number; suppressed: boolean; extent: string }
    > };
  } | {
    kind: 'assembly';
    items: Array<{ id: string; pattern?: unknown; x?: number; y?: number; z?: number; rx?: number; ry?: number; rz?: number;
      spec: { kind: string; length: number; width: number; height: number } }>;
    mounting?: { definition_id: string; count: number; mode: 'linear' | 'polar'; diameter_mm: number;
      x: number; y: number; suppressed: number[]; pitch_mm: number; radius_mm: number };
  };
};

/** Only a single active cut can be represented by this mating fixture. */
export function readCadBore(doc: CadDocument): DrilledPlate | null {
  if (!doc.id || doc.unit !== 'mm' || doc.feature_report?.needs_repair) return null;
  const identity = { documentId: doc.id, revision: doc.revision, spinDeg: 0 };
  const { spec } = doc;
  if (spec.kind === 'plate') {
    const { extrusion, history } = spec;
    const hole = history.features.find(f => f.kind === 'hole');
    const datum = history.features.find(f => f.kind === 'center_datum');
    if (!hole || !datum || hole.suppressed || hole.extent !== 'through_all' || extrusion.suppressed
        || history.extrusion_id !== extrusion.feature_id || datum.inputs[0] !== history.extrusion_id
        || hole.inputs[0] !== history.extrusion_id || hole.inputs[1] !== datum.id
        || !extrusion.profile.closed || extrusion.profile.holes.length) return null;
    // cad_service/plate.py places this datum at the rectangular profile's midplanes.
    const xs = extrusion.profile.points.map(p => p[0]), ys = extrusion.profile.points.map(p => p[1]);
    return { ...identity, featureId: hole.id, datumId: datum.id,
      widthMm: Math.max(...xs) - Math.min(...xs), heightMm: Math.max(...ys) - Math.min(...ys),
      thicknessMm: extrusion.thickness, xMm: 0, yMm: 0, diameterMm: hole.diameter_mm };
  }
  if (spec.kind !== 'assembly' || !spec.mounting || spec.items.length !== 1) return null;
  const mount = spec.mounting;
  const [stock] = spec.items;
  if (!stock.id || stock.spec.kind !== 'box' || stock.pattern || !mount.definition_id
      || [stock.x, stock.y, stock.z, stock.rx, stock.ry, stock.rz].some(v => (v ?? 0) !== 0)
      || !Number.isInteger(mount.count) || mount.count < 1 || mount.count > 64
      || !['linear', 'polar'].includes(mount.mode) || mount.diameter_mm !== 8) return null;
  // Keep the original one-based slot even if earlier slots were suppressed.
  const active = Array.from({ length: mount.count }, (_, k) => k).filter(k => !mount.suppressed.includes(k + 1));
  if (active.length !== 1) return null;
  const [k] = active;
  const angle = 2 * Math.PI * k / mount.count;
  const polar = mount.mode === 'polar';
  return { ...identity, featureId: mount.definition_id + '#' + (k + 1), datumId: stock.id,
    widthMm: stock.spec.length, heightMm: stock.spec.width, thicknessMm: stock.spec.height,
    xMm: mount.x + (polar ? mount.radius_mm * Math.cos(angle) : k * mount.pitch_mm),
    yMm: mount.y + (polar ? mount.radius_mm * Math.sin(angle) : 0),
    diameterMm: mount.diameter_mm + 1 }; // same clearance rule as cad_service._mount_items
}

const boreKey = (bore: DrilledPlate) => JSON.stringify([bore.documentId, bore.datumId, bore.featureId]);

export function checkMateSources(mate: TwoPlateJoint, sources: DrilledPlate[] | null) {
  if (!mate.holes?.base || !mate.holes?.moving) return 'Legacy pose · no verified CAD bores';
  if (!sources) return 'CAD unavailable · showing last accepted pose';
  for (const bore of [mate.holes.base, mate.holes.moving]) {
    const actual = sources.find(item => boreKey(item) === boreKey(bore));
    if (!actual) return 'Broken mate · bore suppressed or missing. Last pose retained.';
    if (actual.revision !== bore.revision) return 'CAD revision changed · review new pose before committing.';
  }
  return null;
}

const fasteningMethods = [
  { id: 'bolt', label: 'M8 bolt + washer + nut', icon: <Wrench size={12} /> },
  { id: 'glue', label: 'Adhesive / Glue', icon: <Link size={12} /> },
  { id: 'weld_tig', label: 'TIG Weld', icon: <Combine size={12} /> },
  { id: 'weld_mig', label: 'MIG Weld', icon: <Combine size={12} /> },
  { id: 'hinge', label: 'Hinge Joint', icon: <Settings size={12} /> },
  { id: 'motor', label: 'Rotary Motor', icon: <RotateCw size={12} /> },
];

interface Props {
  parts: SceneObject[];
  joints: Joint[];
  setJoints: React.Dispatch<React.SetStateAction<Joint[]>>;
}

const fmt = (value: number, digits = 3) => Number.isFinite(value) ? value.toFixed(digits) : '—';

/** Remove only the most recently committed supported plate mate. */
export function undoLastTwoPlateMate(joints: readonly Joint[]): Joint[] {
  let index = -1;
  for (let candidate = joints.length - 1; candidate >= 0; candidate -= 1) {
    if (isTwoPlateJoint(joints[candidate])) {
      index = candidate;
      break;
    }
  }
  return index < 0 ? [...joints] : joints.filter((_, jointIndex) => jointIndex !== index);
}

export const AssemblyView: React.FC<Props> = ({ parts, joints, setJoints }) => {
  const [activeFastener, setActiveFastener] = useState('bolt');
  const [selectedForJoint, setSelectedForJoint] = useState<string[]>([]);
  const [proposedPosition, setProposedPosition] = useState<{ x: number; y: number; z: number } | null>(null);
  const [isSimulating, setIsSimulating] = useState(false);
  const [nutHand, setNutHand] = useState<ThreadHand>('right');
  const [reverseAssemblyAxis, setReverseAssemblyAxis] = useState(false);
  const [genericJointSize, setGenericJointSize] = useState(8);

  const [sources, setSources] = useState<DrilledPlate[] | null>(null);
  const [refresh, setRefresh] = useState(0);
  const [loading, setLoading] = useState(true);
  const [links, setLinks] = useState<Record<string, { key: string; spinDeg: number }>>({});
  const [pending, setPending] = useState<TwoPlateJoint | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 8000);
    let active = true;
    fetch('/api/cad/documents', { signal: controller.signal, cache: 'no-store' })
      .then(async response => {
        if (!response.ok) throw new Error('CAD unavailable');
        const data: { documents: CadDocument[] } = await response.json();
        const bores = data.documents.map(readCadBore).filter((hole): hole is DrilledPlate => hole !== null);
        if (active) setSources(bores);
      })
      .catch(() => { if (active) setSources(null); })
      .finally(() => { window.clearTimeout(timeout); if (active) setLoading(false); });
    return () => { active = false; controller.abort(); window.clearTimeout(timeout); };
  }, [refresh]);

  const holes = useMemo(() => {
    const [base, moving] = selectedForJoint.map(id => {
      const link = links[id];
      const source = sources?.find(item => boreKey(item) === link?.key);
      return source && { ...source, spinDeg: link.spinDeg };
    });
    return base && moving ? { base, moving } : undefined;
  }, [links, sources, selectedForJoint]);
  const twoPlatePreview = useMemo(
    () => previewTwoPlateJoint(parts, selectedForJoint, joints, { nutHand, reverseAssemblyAxis, holes }),
    [parts, selectedForJoint, joints, nutHand, reverseAssemblyAxis, holes],
  );
  const lastTwoPlateMate = [...joints].reverse().find(isTwoPlateJoint);
  const refreshCad = () => {
    setLoading(true);
    setRefresh(value => value + 1);
  };

  // Re-read the actual sources on commit. A changed selection, direction,
  // revision or missing/suppressed bore invalidates the entire transaction.
  useEffect(() => {
    if (!pending || loading) return;
    setPending(null);
    if (activeFastener !== 'bolt' || !twoPlatePreview.canCommit
        || JSON.stringify(twoPlatePreview.joint) !== JSON.stringify(pending)) return;
    setJoints(previous => previous.some(joint => joint.id === pending.id)
      ? previous : [...previous, pending]);
    setSelectedForJoint([]);
    setProposedPosition(null);
    setReverseAssemblyAxis(false);
  }, [pending, loading, activeFastener, twoPlatePreview, setJoints]);

  const handleCreateJoint = () => {
    if (selectedForJoint.length !== 2) return;
    if (activeFastener === 'bolt') {
      if (loading || !twoPlatePreview.canCommit || !twoPlatePreview.joint) return;
      setPending(twoPlatePreview.joint);
      refreshCad();
      return;
    }

    if (!proposedPosition) return;
    const newJoint: Joint = {
      id: `joint:${activeFastener}:${encodeURIComponent(selectedForJoint[0])}:${encodeURIComponent(selectedForJoint[1])}`,
      partAId: selectedForJoint[0],
      partBId: selectedForJoint[1],
      type: activeFastener,
      size: genericJointSize,
      position: proposedPosition,
    };
    setJoints(previous => previous.some(joint => joint.id === newJoint.id)
      ? previous : [...previous, newJoint]);
    setSelectedForJoint([]);
    setProposedPosition(null);
  };

  const handleUndoMate = () => {
    if (!lastTwoPlateMate) return;
    setJoints(previous => undoLastTwoPlateMate(previous));
    if (lastTwoPlateMate.holes?.base && lastTwoPlateMate.holes.moving) {
      const { base, moving } = lastTwoPlateMate.holes;
      setLinks(previous => ({
        ...previous,
        [lastTwoPlateMate.partAId]: { key: boreKey(base), spinDeg: base.spinDeg },
        [lastTwoPlateMate.partBId]: { key: boreKey(moving), spinDeg: moving.spinDeg },
      }));
      setReverseAssemblyAxis(Object.values(lastTwoPlateMate.ports.baseHole.axis).some(v => v < 0));
    }
    setSelectedForJoint([]);
  };

  const selectedPairReady = selectedForJoint.length === 2;
  const selectedMethod = fasteningMethods.find(method => method.id === activeFastener);

  return (
    <div className="h-full w-full flex bg-forge-black relative">
      <div className="w-[260px] border-r border-forge-border bg-forge-dark/80 flex flex-col flex-shrink-0 z-10 p-3 overflow-y-auto">
        <h3 className="text-[10px] font-bold tracking-widest text-forge-text-dim mb-4 px-2">ASSEMBLY & FASTENING</h3>

        <div className="px-2 mb-4">
          <button
            onClick={() => setIsSimulating(value => !value)}
            className={`w-full flex items-center justify-center gap-2 py-2 rounded border transition-colors ${isSimulating
              ? 'bg-forge-accent/20 text-forge-accent border-forge-accent/40'
              : 'bg-forge-surface text-forge-text-muted hover:bg-forge-surface/50 hover:text-forge-text border-forge-border'}`}
          >
            {isSimulating ? <Square size={12} fill="currentColor" /> : <Play size={12} fill="currentColor" />}
            <span className="text-[10px] font-bold tracking-wider">{isSimulating ? 'STOP SIMULATION' : 'PLAY SIMULATION'}</span>
          </button>
        </div>

        <div className="space-y-4 mb-5">
          <div>
            <div className="text-[8px] font-mono text-forge-text-muted px-2 mb-2">TRANSFORM</div>
            <div className="flex bg-forge-surface/30 rounded p-1 gap-1">
              <button aria-label="Select parts" className="flex-1 py-1.5 rounded bg-forge-surface flex justify-center text-forge-accent border border-forge-border"><MousePointer2 size={12} /></button>
              <button aria-label="Move" className="flex-1 py-1.5 rounded hover:bg-forge-surface flex justify-center text-forge-text-muted"><Move size={12} /></button>
              <button aria-label="Mate ports" className="flex-1 py-1.5 rounded hover:bg-forge-surface flex justify-center text-forge-text-muted"><Crosshair size={12} /></button>
            </div>
          </div>

          <div>
            <div className="text-[8px] font-mono text-forge-text-muted px-2 mb-2">ATTACHMENT METHODS</div>
            <div className="space-y-1">
              {fasteningMethods.map(method => (
                <button
                  key={method.id}
                  onClick={() => setActiveFastener(method.id)}
                  className={`w-full flex items-center gap-2 px-3 py-2 rounded text-[10px] font-mono transition-colors ${activeFastener === method.id
                    ? 'bg-forge-accent/20 text-forge-accent border border-forge-accent/40'
                    : 'hover:bg-forge-surface/50 text-forge-text-dim border border-transparent'}`}
                >
                  {method.icon}
                  <span>{method.label}</span>
                  {activeFastener === method.id && <CheckCircle2 size={10} className="ml-auto text-forge-accent" />}
                </button>
              ))}
            </div>
          </div>

          {activeFastener === 'bolt' && <div className="space-y-1 text-[10px] text-forge-text-muted">
            <button type="button" onClick={refreshCad} disabled={loading} className="text-forge-accent">
              {loading ? 'Checking CAD bores…' : 'Refresh CAD bores'}
            </button>
            {!loading && !sources && <p role="alert">CAD service unavailable. Saved poses remain visible.</p>}
            {!loading && sources?.length === 0 && <p>Save a drilled plate or a single active M8 mounting hole in CAD first.</p>}
          </div>}
          {selectedPairReady && activeFastener === 'bolt' && (
            <section className="bg-forge-surface/20 border border-forge-border p-2 rounded space-y-3" aria-label="Two-plate mate preview">
              <div className="text-[8px] font-mono text-forge-text-muted">M8 × 1.25 / Ø9 mm CAD BORES</div>
              {selectedForJoint.map((id, index) => {
                const link = links[id] ?? { key: '', spinDeg: 0 };
                const label = index === 0 ? 'Grounded' : 'Moving';
                return <div key={id} className="text-[10px] space-y-1">
                  <label>{label} · {parts.find(part => part.id === id)?.name}
                    <select aria-label={label + ' CAD bore'} value={link.key}
                      className="w-full bg-forge-dark border border-forge-border rounded p-1"
                      onChange={e => setLinks({ ...links, [id]: { ...link, key: e.target.value } })}>
                      <option value="">Choose an active bore</option>
                      {sources?.map(item => <option key={boreKey(item)} value={boreKey(item)}>
                        {item.documentId.slice(0, 8)} · r{item.revision} · {item.featureId} · Ø{item.diameterMm} · {fmt(item.xMm, 2)}, {fmt(item.yMm, 2)} mm
                      </option>)}
                    </select>
                  </label>
                  <label className="flex items-center justify-between">In-plane spin (°)
                    <input aria-label={label + ' plate spin in degrees'} type="number" step="any" value={link.spinDeg}
                      className="w-16 bg-forge-dark border border-forge-border rounded p-1"
                      onChange={e => setLinks({ ...links, [id]: { ...link, spinDeg: Number(e.target.value) } })} />
                  </label>
                </div>;
              })}
              <label className="flex items-center justify-between gap-2 text-[9px] font-mono text-forge-text-muted">
                <span>Nut hand</span>
                <select
                  aria-label="Nut handedness"
                  value={nutHand}
                  onChange={event => setNutHand(event.target.value as ThreadHand)}
                  className="bg-forge-dark border border-forge-border rounded px-2 py-1 text-[9px] text-forge-text"
                >
                  <option value="right">Right-hand</option>
                  <option value="left">Left-hand</option>
                </select>
              </label>
              <label className="flex items-center gap-2 text-[9px] font-mono text-forge-text-muted">
                <input
                  aria-label="Reverse assembly axis"
                  type="checkbox"
                  checked={reverseAssemblyAxis}
                  onChange={event => setReverseAssemblyAxis(event.target.checked)}
                />
                Reverse complete assembly axis
              </label>

              <div aria-live="polite" role="status" className={`rounded border p-2 text-[9px] font-mono ${twoPlatePreview.canCommit
                ? 'border-forge-green/40 bg-forge-green/5 text-forge-text'
                : 'border-forge-red/40 bg-forge-red/5 text-forge-text'}`}>
                <div className="flex items-center gap-1 font-bold mb-1">
                  {twoPlatePreview.canCommit ? <Shield size={11} className="text-forge-green" /> : <AlertTriangle size={11} className="text-forge-red" />}
                  {twoPlatePreview.canCommit ? 'PREVIEW — NOT COMMITTED' : 'MATE BLOCKED'}
                </div>
                {twoPlatePreview.canCommit && twoPlatePreview.metrics ? (
                  <div className="space-y-1">
                    <div>Face gap: {fmt(twoPlatePreview.metrics.faceGapBeforeMm)} → {fmt(twoPlatePreview.metrics.faceGapAfterMm)} mm</div>
                    <div>Hole-axis offset: {fmt(twoPlatePreview.metrics.centerOffsetBeforeMm)} → {fmt(twoPlatePreview.metrics.centerOffsetAfterMm)} mm</div>
                    <div>Seating normals: anti-parallel; hole axes: aligned</div>
                    <div>Grounded base DOF: {twoPlatePreview.metrics.remainingDofBefore} → {twoPlatePreview.metrics.remainingDofAfter} (1 free spin about bolt axis; {twoPlatePreview.metrics.constraintRows} rows / rank {twoPlatePreview.metrics.estimatedRank})</div>
                    <div className="text-forge-text-muted">M8 RH thread / M8 RH nut compatible; nominal fit only.</div>
                    {twoPlatePreview.diagnostics.map(diagnostic => <div key={diagnostic} className="text-forge-text-muted">• {diagnostic}</div>)}
                  </div>
                ) : (
                  <ul className="space-y-1">
                    {twoPlatePreview.issues.map(issue => <li key={`${issue.code}:${issue.message}`}>• {issue.code}: {issue.message}</li>)}
                  </ul>
                )}
              </div>
              <button
                onClick={handleCreateJoint}
                disabled={loading || !twoPlatePreview.canCommit}
                className="w-full flex items-center justify-center gap-2 py-2 rounded bg-forge-accent/20 text-forge-accent hover:bg-forge-accent/30 border border-forge-accent/40 disabled:cursor-not-allowed disabled:opacity-40"
              >
                <Plus size={12} />
                <span className="text-[9px] font-mono font-bold">COMMIT TWO-PLATE MATE</span>
              </button>
            </section>
          )}

          {selectedPairReady && activeFastener !== 'bolt' && (
            <div className="bg-forge-surface/20 border border-forge-border p-2 rounded">
              <div className="text-[8px] font-mono text-forge-text-muted mb-2">PROPOSED JOINT</div>
              <div className="flex items-center justify-between mb-3">
                <span className="text-[9px] font-mono text-forge-text-muted">SIZE (MM)</span>
                <input
                  type="number" min="1" max="50" value={genericJointSize}
                  onChange={event => setGenericJointSize(Math.max(1, Number.parseInt(event.target.value, 10) || 8))}
                  className="w-16 bg-forge-dark border border-forge-border rounded px-1.5 py-0.5 text-[10px] font-mono text-forge-text text-right"
                />
              </div>
              <button
                onClick={handleCreateJoint}
                disabled={!proposedPosition}
                className="w-full flex items-center justify-center gap-2 py-1.5 rounded bg-forge-accent/20 text-forge-accent hover:bg-forge-accent/30 border border-forge-accent/40 disabled:opacity-40"
              >
                <Plus size={12} />
                <span className="text-[9px] font-mono font-bold">APPLY {selectedMethod?.label.toUpperCase()}</span>
              </button>
            </div>
          )}

          <div className="flex-1 overflow-hidden flex flex-col">
            <div className="text-[8px] font-mono text-forge-text-muted px-2 mb-2 mt-2">DESIGNED PARTS</div>
            <div className="space-y-2 overflow-y-auto pr-2 pb-2 max-h-[150px]">
              {parts.length === 0 ? (
                <div className="text-[9px] text-forge-text-muted italic px-2">No parts designed yet.</div>
              ) : parts.map(part => (
                <div key={part.id} className="px-3 py-2 border border-forge-border/60 bg-forge-surface/30 rounded flex items-center gap-2">
                  {part.type === 'box' || part.type === 'plate' ? <Box size={12} className="text-forge-text-muted" /> : <Cylinder size={12} className="text-forge-text-muted" />}
                  <span className="text-[10px] font-mono text-forge-text-dim truncate">{part.name}</span>
                </div>
              ))}
            </div>

            <div className="text-[8px] font-mono text-forge-text-muted px-2 mb-2 mt-3">APPLIED JOINTS</div>
            <div className="space-y-2 overflow-y-auto pr-2 pb-2 flex-1">
              {joints.length === 0 ? (
                <div className="text-[9px] text-forge-text-muted italic px-2">No joints committed.</div>
              ) : joints.map(joint => {
                const method = fasteningMethods.find(item => item.id === joint.type);
                const twoPlate = isTwoPlateJoint(joint);
                return (
                  <div key={joint.id} className="px-3 py-2 border border-forge-border/40 bg-forge-surface/10 rounded flex flex-col gap-1">
                    <div className="flex items-center gap-2">
                      {twoPlate ? <Wrench size={12} className="text-forge-accent" /> : method?.icon}
                      <span className="text-[10px] font-mono text-forge-text">{twoPlate ? 'M8 two-plate bolt set' : method?.label ?? joint.type}</span>
                      <span className="text-[8px] font-mono text-forge-text-muted ml-auto">{twoPlate ? '5 occurrences' : `${joint.size} mm`}</span>
                    </div>
                    {twoPlate && <div role="status" className="text-[9px] text-forge-text-muted">
                      {checkMateSources(joint, sources) ?? [joint.holes?.base.featureId, joint.holes?.moving.featureId].join(' ↔ ')}
                    </div>}
                    {twoPlate && <div className="text-[8px] font-mono text-forge-text-muted">{joint.occurrences.map(occurrence => occurrence.occurrenceId).join(' · ')}</div>}
                  </div>
                );
              })}
            </div>
          </div>

          {lastTwoPlateMate && (
            <button
              onClick={handleUndoMate}
              className="w-full flex items-center justify-center gap-2 py-2 rounded border border-forge-border text-forge-text-muted hover:text-forge-text hover:bg-forge-surface"
            >
              <Undo2 size={12} />
              <span className="text-[9px] font-mono font-bold">UNDO LAST TWO-PLATE MATE</span>
            </button>
          )}
        </div>
      </div>

      <div className="flex-1 flex flex-col relative overflow-hidden">
        <div className="absolute inset-0 z-10">
          <InteractiveAssemblyEditor
            parts={parts}
            activeFastener={activeFastener}
            joints={joints}
            selectedForJoint={selectedForJoint}
            setSelectedForJoint={setSelectedForJoint}
            proposedJointSize={genericJointSize}
            onProposedPositionChange={setProposedPosition}
            isSimulating={isSimulating}
            twoPlatePreview={twoPlatePreview}
          />
        </div>
        <div className="absolute inset-0 z-0 opacity-10 pointer-events-none" style={{
          backgroundImage: 'radial-gradient(circle at center, rgba(255,255,255,0.2) 1px, transparent 1px)',
          backgroundSize: '20px 20px',
          backgroundPosition: 'center center',
        }} />
        <div className="absolute top-4 right-4 bg-forge-panel border border-forge-border rounded p-3 z-20 shadow-lg min-w-[200px]">
          <div className="flex items-center gap-2 mb-2">
            <Shield size={12} className="text-forge-green" />
            <span className="text-[10px] font-bold tracking-widest text-forge-text-dim">ASSEMBLY STATUS</span>
          </div>
          <div className="flex justify-between items-center mb-1"><span className="text-[9px] font-mono text-forge-text-muted">Part occurrences</span><span className="text-[10px] font-mono font-bold text-forge-text">{parts.length}</span></div>
          <div className="flex justify-between items-center mb-1"><span className="text-[9px] font-mono text-forge-text-muted">Committed joints</span><span className="text-[10px] font-mono font-bold text-forge-text">{joints.length}</span></div>
        </div>
        <div className="absolute bottom-4 left-4 min-h-[32px] bg-forge-panel border border-forge-border rounded flex items-center px-4 py-2 justify-between z-20 shadow-lg">
          <div className="flex items-center gap-4">
            <span className="text-[9px] font-mono text-forge-text-muted">
              {activeFastener === 'bolt'
                ? selectedPairReady ? 'PREVIEW MATE; COMMIT ONLY AFTER ALL PORT CHECKS PASS' : 'SELECT BASE PLATE, THEN MOVING PLATE'
                : selectedPairReady ? 'DRAG THE JOINT MARKER, THEN APPLY' : 'SELECT 2 PARTS TO CREATE JOINT'}
            </span>
            <span className="text-[9px] font-mono text-forge-accent">METHOD: {selectedMethod?.label.toUpperCase()}</span>
          </div>
        </div>
      </div>
    </div>
  );
};
