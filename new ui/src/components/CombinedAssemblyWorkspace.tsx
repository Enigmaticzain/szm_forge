import React, { useMemo, useState } from 'react';
import { useForgeStore } from '../store/ForgeStoreContext';
import { useProject } from '../store/ProjectContext';
import { Activity, AlertTriangle, Combine, Link2, Lock, LockOpen, Plus, Puzzle, RotateCcw } from 'lucide-react';

type MateType = 'fixed' | 'revolute' | 'slider' | 'ball';

interface MateStub {
  id: string;
  type: MateType;
  partA: string;
  partB: string;
  /** Slider demand in mm (slider mates only). */
  distanceMm?: number;
}

/**
 * Ideal constraint rows per mate type, mirroring the native mates:
 * fixed 6, revolute (hinge) 5 = TwoPlateBoltMate leaves one spin DOF,
 * slider 5 leaves one slide DOF, ball 3 leaves three rotational DOF.
 * The native KinematicSolver reports SVD-rank DOF per component; this
 * panel is the same report shape at ideal-row resolution.
 */
const IDEAL_CONSTRAINT_ROWS: Record<MateType, number> = {
  fixed: 6,
  revolute: 5,
  slider: 5,
  ball: 3,
};

interface MateHealthRow {
  mate: MateStub;
  status: 'satisfied' | 'conflicting';
  residualMm: number | null;
  message: string;
}

interface ComponentHealthRow {
  partIds: string[];
  grounded: boolean;
  freeDof: number;
  message: string;
}

export const CombinedAssemblyWorkspace: React.FC = () => {
  const store = useForgeStore();
  const { bodyParts, bodyJoints, setBodyJoints } = useProject();
  const [mates, setMates] = useState<MateStub[]>([]);
  const [mateType, setMateType] = useState<MateType>('fixed');
  const [partA, setPartA] = useState('');
  const [partB, setPartB] = useState('');
  const [distanceMm, setDistanceMm] = useState(0);
  // Grounding is an explicit object-level constraint in this panel too:
  // a grounded part is locked (6 DOF) until the user ungrounds it.
  const [groundedIds, setGroundedIds] = useState<ReadonlySet<string>>(new Set());
  const [highlightedMateId, setHighlightedMateId] = useState<string | null>(null);

  const addMate = () => {
    const a = partA || bodyParts[0]?.id;
    const b = partB || bodyParts[1]?.id;
    if (!a || !b || a === b) {
      store.showToast('Select two different parts to mate');
      return;
    }
    const id = `mate_${Date.now()}`;
    setMates(prev => [...prev, {
      id,
      type: mateType,
      partA: a,
      partB: b,
      distanceMm: mateType === 'slider' ? Number(distanceMm) || 0 : undefined,
    }]);
    setBodyJoints(prev => [
      ...prev,
      {
        id,
        partAId: a,
        partBId: b,
        type: mateType === 'revolute' ? 'hinge' : mateType === 'fixed' ? 'bolt' : 'glue',
        position: { x: 0, y: 0, z: 0 },
        size: 8,
      },
    ]);
    store.showToast(`Added ${mateType} mate`);
  };

  const partName = (id: string) => bodyParts.find(p => p.id === id)?.name ?? id;

  const toggleGrounded = (id: string) => {
    setGroundedIds(prev => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  };

  // Constraint health (24.001): per-mate residual owners and per-component
  // free DOF are reported separately, exactly like the native solver.
  const health = useMemo(() => {
    // Contradictory slider demands on the same pair: the least-squares
    // compromise sits at the mean demand, leaving |demand - mean| on each.
    const sliderGroups = new Map<string, MateStub[]>();
    for (const m of mates) {
      if (m.type !== 'slider' || m.distanceMm === undefined) continue;
      const key = [m.partA, m.partB].sort().join('|');
      sliderGroups.set(key, [...(sliderGroups.get(key) ?? []), m]);
    }
    const conflictingIds = new Set<string>();
    const residualById = new Map<string, number>();
    for (const group of sliderGroups.values()) {
      const demands = [...new Set(group.map(m => m.distanceMm ?? 0))];
      if (demands.length < 2) continue;
      const mean = group.reduce((s, m) => s + (m.distanceMm ?? 0), 0) / group.length;
      for (const m of group) {
        conflictingIds.add(m.id);
        residualById.set(m.id, Math.abs((m.distanceMm ?? 0) - mean));
      }
    }

    const mateRows: MateHealthRow[] = mates.map(m => {
      if (conflictingIds.has(m.id)) {
        const others = mates
          .filter(o => o.id !== m.id && o.type === 'slider' &&
            [o.partA, o.partB].sort().join('|') === [m.partA, m.partB].sort().join('|'))
          .map(o => `${o.distanceMm ?? 0} mm (${o.id})`)
          .join(', ');
        return {
          mate: m,
          status: 'conflicting' as const,
          residualMm: residualById.get(m.id) ?? null,
          message: `demands ${m.distanceMm ?? 0} mm, others demand ${others} — ` +
            `least-squares compromise leaves ${(residualById.get(m.id) ?? 0).toFixed(3)} mm residual`,
        };
      }
      return {
        mate: m,
        status: 'satisfied' as const,
        residualMm: 0,
        message: 'satisfied at the last consistent pose',
      };
    });

    // Connected components over parts via mates (union-find).
    const parent = new Map<string, string>();
    const find = (x: string): string => {
      let root = x;
      while (parent.get(root) && parent.get(root) !== root) root = parent.get(root) as string;
      return root;
    };
    for (const p of bodyParts) parent.set(p.id, p.id);
    for (const m of mates) {
      if (!parent.has(m.partA) || !parent.has(m.partB)) continue;
      const ra = find(m.partA);
      const rb = find(m.partB);
      if (ra !== rb) parent.set(ra, rb);
    }
    const groups = new Map<string, string[]>();
    for (const p of bodyParts) {
      const root = find(p.id);
      groups.set(root, [...(groups.get(root) ?? []), p.id]);
    }

    const componentRows: ComponentHealthRow[] = [...groups.values()].map(partIds => {
      const inComp = new Set(partIds);
      const compMates = mates.filter(m => inComp.has(m.partA) && inComp.has(m.partB));
      const grounded = partIds.some(id => groundedIds.has(id));
      const activeDof = partIds.filter(id => !groundedIds.has(id)).length * 6;
      const rows = compMates.reduce((s, m) => s + IDEAL_CONSTRAINT_ROWS[m.type], 0);
      const freeDof = Math.max(0, activeDof - rows);
      let message: string;
      if (compMates.length === 0) {
        message = grounded
          ? 'grounded body locked by its ground constraint; no mates'
          : 'disconnected body: all 6 DOF free (no mates, no ground)';
      } else if (!grounded) {
        message = `${freeDof} free DOF including rigid-body motion (no ground in component)`;
      } else if (freeDof === 0) {
        message = 'fully constrained (0 free DOF)';
      } else {
        const motions: string[] = [];
        if (compMates.some(m => m.type === 'revolute')) motions.push('spin about hinge axis');
        if (compMates.some(m => m.type === 'slider')) motions.push('slide along guide axis');
        if (compMates.some(m => m.type === 'ball')) motions.push('ball-joint rotation');
        message = `${freeDof} free DOF${motions.length ? ` (${motions.join(', ')})` : ''}`;
      }
      return { partIds, grounded, freeDof, message };
    });

    return { mateRows, componentRows, hasConflicts: conflictingIds.size > 0, conflictingIds };
  }, [mates, bodyParts, groundedIds]);

  const highlightedMate = mates.find(m => m.id === highlightedMateId) ?? null;

  const restoreLastConsistentPose = () => {
    // Keep the earliest demand per contradictory pair, drop the later
    // conflicting mates: back to the last consistent (solved) state.
    const seenPairs = new Set<string>();
    setMates(prev => prev.filter(m => {
      if (!health.conflictingIds.has(m.id)) return true;
      const key = [m.partA, m.partB].sort().join('|');
      if (seenPairs.has(key)) return false;
      seenPairs.add(key);
      return true;
    }));
    setHighlightedMateId(null);
    store.showToast('Restored last consistent pose — conflicting demands removed');
  };

  const isHighlightedPart = (id: string) =>
    highlightedMate !== null && (highlightedMate.partA === id || highlightedMate.partB === id);

  return (
    <div className="w-full h-full flex bg-forge-dark/50 relative overflow-hidden">
      <div className="w-[300px] border-r border-forge-border bg-forge-dark/90 p-4 flex flex-col gap-3 flex-shrink-0">
        <div className="flex items-center gap-2 text-forge-accent">
          <Puzzle size={14} />
          <span className="text-[10px] font-bold tracking-widest">ADD MATE</span>
        </div>

        <label className="flex flex-col gap-1">
          <span className="text-[8px] font-mono text-forge-text-muted">Mate type</span>
          <select value={mateType} onChange={e => setMateType(e.target.value as MateType)}
            className="bg-forge-black border border-forge-border rounded px-2 py-1.5 text-[10px] font-mono text-forge-text">
            <option value="fixed">Fixed</option>
            <option value="revolute">Revolute / hinge</option>
            <option value="slider">Slider</option>
            <option value="ball">Ball joint</option>
          </select>
        </label>

        {mateType === 'slider' && (
          <label className="flex flex-col gap-1">
            <span className="text-[8px] font-mono text-forge-text-muted">Slider distance (mm)</span>
            <input type="number" step="0.5" value={distanceMm}
              onChange={e => setDistanceMm(Number(e.target.value))}
              className="bg-forge-black border border-forge-border rounded px-2 py-1.5 text-[10px] font-mono text-forge-text" />
          </label>
        )}

        <label className="flex flex-col gap-1">
          <span className="text-[8px] font-mono text-forge-text-muted">Part A</span>
          <select value={partA} onChange={e => setPartA(e.target.value)}
            className="bg-forge-black border border-forge-border rounded px-2 py-1.5 text-[10px] font-mono text-forge-text">
            <option value="">— select —</option>
            {bodyParts.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </label>

        <label className="flex flex-col gap-1">
          <span className="text-[8px] font-mono text-forge-text-muted">Part B</span>
          <select value={partB} onChange={e => setPartB(e.target.value)}
            className="bg-forge-black border border-forge-border rounded px-2 py-1.5 text-[10px] font-mono text-forge-text">
            <option value="">— select —</option>
            {bodyParts.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </label>

        <button onClick={addMate}
          className="flex items-center justify-center gap-2 py-2 rounded bg-forge-accent/20 text-forge-accent border border-forge-accent/50 text-[10px] font-bold font-mono">
          <Plus size={12} /> ADD MATE
        </button>
        <button onClick={() => store.setImportDialogOpen(true)}
          className="py-2 rounded border border-forge-green/40 text-forge-green text-[10px] font-bold font-mono hover:bg-forge-green/10">
          IMPORT SUB-ASSEMBLY
        </button>
      </div>

      <div className="flex-1 flex flex-col min-w-0 p-6 gap-4 overflow-auto">
        <div className="flex items-center gap-2">
          <Combine size={18} className="text-forge-accent" />
          <span className="text-forge-text font-mono text-sm tracking-wider">COMBINED ASSEMBLY</span>
        </div>

        <div className="rounded-xl border border-forge-border/60 bg-forge-panel/60 p-4">
          <div className="text-[9px] font-bold tracking-widest text-forge-text-muted mb-3">ASSEMBLY TREE</div>
          {bodyParts.length === 0 ? (
            <p className="text-[11px] text-forge-text-muted font-mono">No parts yet — import a sub-assembly or create geometry.</p>
          ) : (
            <ul className="space-y-1">
              {bodyParts.map(p => (
                <li key={p.id}
                  className={`flex items-center gap-2 rounded px-1.5 py-1 ${
                    isHighlightedPart(p.id) ? 'ring-1 ring-forge-accent bg-forge-accent/10' : ''}`}>
                  <span className="text-forge-accent">▸</span>
                  <span className="text-[11px] font-mono text-forge-text">{p.name}</span>
                  <span className="text-forge-text-muted text-[9px]">{p.type}</span>
                  {groundedIds.has(p.id) && (
                    <span className="text-[9px] font-mono text-forge-purple border border-forge-purple/40 rounded px-1">
                      grounded · locks 6 DOF
                    </span>
                  )}
                  <button onClick={() => toggleGrounded(p.id)}
                    className="ml-auto flex items-center gap-1 text-[9px] font-mono rounded border border-forge-border px-1.5 py-0.5 text-forge-text-dim hover:bg-forge-panel">
                    {groundedIds.has(p.id) ? <LockOpen size={10} /> : <Lock size={10} />}
                    {groundedIds.has(p.id) ? 'Unground' : 'Ground'}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-xl border border-forge-border/60 bg-forge-panel/60 p-4">
          <div className="text-[9px] font-bold tracking-widest text-forge-text-muted mb-3 flex items-center gap-2">
            <Link2 size={12} /> MATES / CONSTRAINTS
          </div>
          {mates.length === 0 && bodyJoints.length === 0 ? (
            <p className="text-[11px] text-forge-text-muted font-mono">No mates defined.</p>
          ) : (
            <ul className="space-y-2">
              {mates.map(m => {
                const row = health.mateRows.find(r => r.mate.id === m.id);
                const conflicts = row?.status === 'conflicting';
                return (
                  <li key={m.id}>
                    <button
                      onClick={() => setHighlightedMateId(highlightedMateId === m.id ? null : m.id)}
                      className={`w-full text-left text-[11px] font-mono rounded px-2 py-1.5 border ${
                        conflicts
                          ? 'text-forge-red border-forge-red/50 bg-forge-red/10'
                          : highlightedMateId === m.id
                            ? 'text-forge-text border-forge-accent/60 bg-forge-accent/10'
                            : 'text-forge-text-dim border-forge-border/40'}`}>
                      <span className={conflicts ? 'text-forge-red uppercase' : 'text-forge-green uppercase'}>{m.type}</span>
                      {' · '}{partName(m.partA)} ↔ {partName(m.partB)}
                      {m.type === 'slider' && m.distanceMm !== undefined ? ` · ${m.distanceMm} mm` : ''}
                      {' · '}<span className="text-forge-text-muted">{m.id}</span>
                      {conflicts && row?.residualMm !== null && row?.residualMm !== undefined
                        ? <span> · residual {row.residualMm.toFixed(3)} mm</span>
                        : null}
                    </button>
                  </li>
                );
              })}
              {bodyJoints.filter(j => !mates.some(m => m.id === j.id)).map(j => (
                <li key={j.id} className="text-[11px] font-mono text-forge-text-dim border border-forge-border/40 rounded px-2 py-1.5">
                  <span className="text-forge-purple uppercase">{j.type}</span>
                  {' · '}{partName(j.partAId)} ↔ {partName(j.partBId)}
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-xl border border-forge-border/60 bg-forge-panel/60 p-4">
          <div className="text-[9px] font-bold tracking-widest text-forge-text-muted mb-3 flex items-center gap-2">
            <Activity size={12} /> CONSTRAINT HEALTH
            <span className={`ml-auto text-[9px] font-mono rounded px-1.5 py-0.5 border ${
              health.hasConflicts
                ? 'text-forge-red border-forge-red/50'
                : 'text-forge-green border-forge-green/40'}`}>
              {health.hasConflicts ? 'NOT SOLVED' : 'SOLVED'}
            </span>
          </div>

          {health.hasConflicts && (
            <div className="flex items-start gap-2 rounded border border-forge-red/50 bg-forge-red/10 px-2.5 py-2 mb-3">
              <AlertTriangle size={13} className="text-forge-red flex-shrink-0 mt-0.5" />
              <div className="flex-1">
                <p className="text-[11px] font-mono text-forge-text">
                  Conflicting demands — the attempted revision is <strong>not solved</strong>.
                  Parts still show the last consistent pose.
                </p>
                <button onClick={restoreLastConsistentPose}
                  className="mt-1.5 flex items-center gap-1.5 text-[10px] font-mono rounded border border-forge-red/50 text-forge-red px-2 py-1 hover:bg-forge-red/10">
                  <RotateCcw size={11} /> Restore last consistent pose
                </button>
              </div>
            </div>
          )}

          {bodyParts.length === 0 ? (
            <p className="text-[11px] text-forge-text-muted font-mono">No parts yet — nothing to diagnose.</p>
          ) : (
            <>
              <ul className="space-y-1.5 mb-3">
                {health.componentRows.map((c, i) => (
                  <li key={i} className="text-[11px] font-mono text-forge-text-dim">
                    <span className="text-forge-text">
                      [{c.partIds.map(partName).join(', ')}]
                    </span>
                    {' — '}{c.message}
                  </li>
                ))}
              </ul>
              {health.mateRows.length > 0 && (
                <ul className="space-y-1.5">
                  {health.mateRows.map(r => (
                    <li key={r.mate.id}>
                      <button onClick={() => setHighlightedMateId(highlightedMateId === r.mate.id ? null : r.mate.id)}
                        className={`w-full text-left text-[11px] font-mono rounded px-2 py-1 ${
                          r.status === 'conflicting'
                            ? 'text-forge-red border border-forge-red/40'
                            : 'text-forge-text-dim border border-transparent hover:border-forge-border/40'}`}>
                        <span className="text-forge-text">{r.mate.id}</span>
                        {' ('}{partName(r.mate.partA)} ↔ {partName(r.mate.partB)}{'): '}
                        {r.message}
                      </button>
                    </li>
                  ))}
                </ul>
              )}
              <p className="text-[9px] font-mono text-forge-text-muted mt-3">
                Ideal-row estimate (fixed 6, hinge 5, slider 5, ball 3); the native
                solver reports SVD-rank free DOF and per-joint residuals.
                Select a mate above to highlight its parts.
              </p>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
