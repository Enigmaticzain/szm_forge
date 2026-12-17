import React, { useMemo, useState } from 'react';
import {
  MousePointer2, Move, Crosshair,
  Link, Combine, Wrench, Shield, CheckCircle2, Box, Cylinder,
  Plus, Settings, RotateCw, Play, Square, Undo2, AlertTriangle,
} from 'lucide-react';
import { SceneObject } from './InteractivePartEditor';
import { InteractiveAssemblyEditor, isTwoPlateJoint, previewTwoPlateJoint, ThreadHand } from './InteractiveAssemblyEditor';
import { Joint } from './BodyDesignLayout';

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

  const twoPlatePreview = useMemo(
    () => previewTwoPlateJoint(parts, selectedForJoint, joints, { nutHand, reverseAssemblyAxis }),
    [parts, selectedForJoint, joints, nutHand, reverseAssemblyAxis],
  );
  const lastTwoPlateMate = [...joints].reverse().find(isTwoPlateJoint);

  const handleCreateJoint = () => {
    if (selectedForJoint.length !== 2) return;
    if (activeFastener === 'bolt') {
      if (!twoPlatePreview.canCommit || !twoPlatePreview.joint) return;
      const candidate = twoPlatePreview.joint;
      // One project-state write records the entire mate transaction, including
      // the stable plate/bolt/washer/nut occurrence ids. No preview state leaks.
      setJoints(previous => previous.some(joint => joint.id === candidate.id)
        ? previous : [...previous, candidate]);
      setSelectedForJoint([]);
      setProposedPosition(null);
      setReverseAssemblyAxis(false);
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

          {selectedPairReady && activeFastener === 'bolt' && (
            <section className="bg-forge-surface/20 border border-forge-border p-2 rounded space-y-3" aria-label="Two-plate mate preview">
              <div className="text-[8px] font-mono text-forge-text-muted">M8 × 1.25 / Ø9 mm CENTERED CLEARANCE PORTS</div>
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
                disabled={!twoPlatePreview.canCommit}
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
